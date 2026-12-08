"""Commerce & storefront operational MCP tools (sentinel, notify, fee-audit, cohorts, pricing, landed-cost, dead-stock, ad-ROAS, rebalance, promo-audit, suppliers, shipping-audit)."""
from __future__ import annotations

import math
from collections.abc import Callable
from typing import Any

from omni_one.mcp.common import _load_or_build_close_and_proof
from omni_one.mcp.tool_modules.common import (
    _SUPPORTED_ALLOCATION_BASES,
    _SUPPORTED_NOTIFY_CHANNELS,
)


def tool_margin_sentinel(args: dict[str, Any]) -> dict[str, Any]:
    """Analyze a longitudinal close series for margin drift, cost creep, and VCP chain integrity."""
    from omni_one.packs.close_memory import CloseMemory
    from omni_one.packs.margin_sentinel import (
        analyze_margin_sentinel,
        make_demo_sentinel_series,
        render_sentinel_markdown,
        render_sentinel_terminal,
    )

    shop = str(args.get("shop") or "our shop")
    raw_min_hist = args.get("min_history", 3)
    if isinstance(raw_min_hist, bool):
        raise ValueError("min_history must be an integer >= 1")
    min_history = int(raw_min_hist if raw_min_hist is not None else 3)
    if min_history < 1:
        raise ValueError("min_history must be >= 1")

    raw_series = args.get("series") if "series" in args else args.get("history")
    series: list[dict[str, Any]]
    if raw_series is not None:
        if not isinstance(raw_series, list) or not all(isinstance(item, dict) for item in raw_series):
            raise ValueError("series must be a list of close or history dicts")
        series = raw_series
    else:
        raw_days = args.get("days", 14)
        if isinstance(raw_days, bool):
            raise ValueError("days must be an integer >= 1")
        days = int(raw_days if raw_days is not None else 14)
        if days < 1:
            raise ValueError("days must be >= 1")
        raw_seed = args.get("seed", 42)
        if isinstance(raw_seed, bool):
            raise ValueError("seed must be an integer")
        seed = int(raw_seed if raw_seed is not None else 42)
        inject_drift = bool(args.get("inject_drift", True))
        demo_flag = args.get("demo")
        if demo_flag is True:
            series = make_demo_sentinel_series(
                seed=seed,
                days=days,
                shop=shop,
                inject_drift=inject_drift,
            )
        elif demo_flag is False:
            series = list(CloseMemory().get_history(shop=shop, limit=60).get("series") or [])
        else:
            hist_series = list(CloseMemory().get_history(shop=shop, limit=60).get("series") or [])
            if hist_series:
                series = hist_series
            else:
                series = make_demo_sentinel_series(
                    seed=seed,
                    days=days,
                    shop=shop,
                    inject_drift=inject_drift,
                )

    report = analyze_margin_sentinel(series, shop=shop, min_history=min_history)
    fmt = str(args.get("format") or "json").strip().lower()
    if fmt == "json":
        return report
    if fmt == "markdown":
        out = dict(report)
        out["format"] = fmt
        out["content"] = render_sentinel_markdown(report)
        return out
    if fmt == "terminal":
        out = dict(report)
        out["format"] = fmt
        out["content"] = render_sentinel_terminal(report)
        return out
    raise ValueError(f"Unsupported sentinel format {fmt!r}. Use json|markdown|terminal.")

def tool_notify_payload(args: dict[str, Any]) -> dict[str, Any]:
    """Build a deterministic Slack, Discord, Microsoft Teams, or Email notification payload."""
    from omni_one.packs.close_memory import CloseMemory
    from omni_one.packs.margin_sentinel import (
        analyze_margin_sentinel,
        make_demo_sentinel_series,
    )
    from omni_one.packs.notify_formats import build_notification_payload
    from omni_one.packs.tax_cash_reserve import compute_tax_cash_reserve

    channel = str(args.get("channel") if args.get("channel") is not None else "slack")
    close_obj, proof_obj = _load_or_build_close_and_proof(args)
    shop_override = str(args["shop"]).strip() if args.get("shop") else None
    eff_shop = shop_override or str(close_obj.get("shop") or "our shop")

    tax_reserve: dict[str, Any] | None = None
    if isinstance(args.get("tax_reserve"), dict):
        tax_reserve = args["tax_reserve"]
    elif bool(args.get("include_tax_reserve", True)):
        sales_tax = float(args.get("sales_tax_rate_pct", 0.0) or 0.0)
        income_tax = float(
            args["income_tax_rate_pct"] if args.get("income_tax_rate_pct") is not None else 25.0
        )
        tax_reserve = compute_tax_cash_reserve(
            close_obj,
            sales_tax_rate_pct=sales_tax,
            income_tax_rate_pct=income_tax,
        )

    sentinel_obj: dict[str, Any] | None = None
    if isinstance(args.get("sentinel"), dict):
        sentinel_obj = args["sentinel"]
    elif bool(args.get("include_sentinel", False)):
        if args.get("demo") is False:
            s_series = list(CloseMemory().get_history(shop=eff_shop, limit=60).get("series") or [])
        else:
            s_series = make_demo_sentinel_series(
                seed=int(args.get("seed", 42) if args.get("seed") is not None else 42),
                days=int(args.get("days", 14) if args.get("days") is not None else 14),
                shop=eff_shop,
                inject_drift=bool(args.get("inject_drift", True)),
            )
        sentinel_obj = analyze_margin_sentinel(s_series, shop=eff_shop)

    return build_notification_payload(
        close_obj,
        channel=channel,
        tax_reserve=tax_reserve,
        proof=proof_obj,
        sentinel=sentinel_obj,
        shop=shop_override,
    )

def tool_fee_audit(args: dict[str, Any]) -> dict[str, Any]:
    """Audit marketplace & payment-processor fees against published/custom schedules and draft dispute tickets."""
    from omni_one.infra.security import resolve_seller_folder
    from omni_one.packs.fee_auditor import (
        audit_marketplace_fees,
        make_demo_fee_audit_events,
        render_fee_audit_markdown,
        render_fee_audit_terminal,
    )
    from omni_one.packs.seller_os import ingest_seller_folder

    shop = str(args.get("shop") or "our shop")

    raw_seed = args.get("seed", 42)
    if isinstance(raw_seed, bool):
        raise ValueError("seed must be an integer")
    seed = int(raw_seed if raw_seed is not None else 42)

    raw_tol_usd = args.get("tolerance_usd", 0.05)
    if isinstance(raw_tol_usd, bool):
        raise ValueError("tolerance_usd must be a non-negative number")
    tolerance_usd = float(raw_tol_usd if raw_tol_usd is not None else 0.05)
    if tolerance_usd < 0:
        raise ValueError("tolerance_usd must be >= 0")

    raw_tol_bps = args.get("tolerance_bps", 25)
    if isinstance(raw_tol_bps, bool):
        raise ValueError("tolerance_bps must be a non-negative integer")
    tolerance_bps = int(raw_tol_bps if raw_tol_bps is not None else 25)
    if tolerance_bps < 0:
        raise ValueError("tolerance_bps must be >= 0")

    raw_period_days = args.get("period_days", 1)
    if isinstance(raw_period_days, bool):
        raise ValueError("period_days must be an integer >= 1")
    period_days = int(raw_period_days if raw_period_days is not None else 1)
    if period_days < 1:
        raise ValueError("period_days must be >= 1")

    schedules = args.get("schedules")
    if schedules is not None and not isinstance(schedules, dict):
        raise ValueError("schedules must be a dict mapping channel names to schedule dicts")

    data: list[dict[str, Any]] | dict[str, Any]
    if "events" in args and args["events"] is not None:
        raw_events = args["events"]
        if not isinstance(raw_events, list) or not all(isinstance(item, dict) for item in raw_events):
            raise ValueError("events must be a list of event dicts")
        data = raw_events
    elif "close" in args and args["close"] is not None:
        raw_close = args["close"]
        if not isinstance(raw_close, dict):
            raise ValueError("close must be a dict")
        data = raw_close
    elif args.get("folder"):
        safe_folder = resolve_seller_folder(str(args["folder"]))
        events, _ = ingest_seller_folder(safe_folder)
        data = events
    elif args.get("demo", True):
        data = make_demo_fee_audit_events(seed=seed, shop=shop)
    else:
        raise ValueError("Provide events, close, folder, or set demo=True.")

    report = audit_marketplace_fees(
        data,
        schedules=schedules,
        tolerance_usd=tolerance_usd,
        tolerance_bps=tolerance_bps,
        period_days=period_days,
        shop=shop,
    )

    fmt = str(args.get("format") or "json").strip().lower()
    if fmt == "json":
        return report
    if fmt == "markdown":
        out = dict(report)
        out["format"] = fmt
        out["content"] = render_fee_audit_markdown(report)
        return out
    if fmt == "terminal":
        out = dict(report)
        out["format"] = fmt
        out["content"] = render_fee_audit_terminal(report)
        return out
    raise ValueError(f"Unsupported fee_audit format {fmt!r}. Use json|markdown|terminal.")

def tool_cohort_ltv(args: dict[str, Any]) -> dict[str, Any]:
    """Analyze privacy-safe (zero-PII) customer cohort retention, 6-segment RFM, LTV:CAC, and win-back queue."""
    from omni_one.infra.security import resolve_seller_folder
    from omni_one.packs.cohort_ltv import (
        analyze_customer_cohorts,
        make_demo_cohort_events,
        render_cohort_markdown,
        render_cohort_terminal,
    )
    from omni_one.packs.seller_os import ingest_seller_folder

    shop = str(args.get("shop") or "our shop")

    raw_seed = args.get("seed", 42)
    if isinstance(raw_seed, bool):
        raise ValueError("seed must be an integer")
    seed = int(raw_seed if raw_seed is not None else 42)

    raw_cac = args.get("cac_usd", 18.0)
    if isinstance(raw_cac, bool):
        raise ValueError("cac_usd must be a non-negative finite number")
    cac_usd = float(raw_cac if raw_cac is not None else 18.0)
    if not math.isfinite(cac_usd) or cac_usd < 0:
        raise ValueError("cac_usd must be a non-negative finite number")

    raw_cogs_pct = args.get("cogs_fallback_pct", 30.0)
    if isinstance(raw_cogs_pct, bool):
        raise ValueError("cogs_fallback_pct must be between 0 and 100")
    cogs_fallback_pct = float(raw_cogs_pct if raw_cogs_pct is not None else 30.0)
    if not math.isfinite(cogs_fallback_pct) or not (0.0 <= cogs_fallback_pct <= 100.0):
        raise ValueError("cogs_fallback_pct must be between 0 and 100")

    raw_ref_date = args.get("reference_date")
    if raw_ref_date is not None and not isinstance(raw_ref_date, str):
        raise ValueError("reference_date must be an ISO date string or None")
    reference_date: str | None = raw_ref_date.strip() if isinstance(raw_ref_date, str) and raw_ref_date.strip() else None

    events: list[dict[str, Any]]
    if "events" in args and args["events"] is not None:
        raw_events = args["events"]
        if not isinstance(raw_events, list) or not all(isinstance(item, dict) for item in raw_events):
            raise ValueError("events must be a list of event dicts")
        events = raw_events
    elif args.get("folder"):
        safe_folder = resolve_seller_folder(str(args["folder"]))
        events, _ = ingest_seller_folder(safe_folder)
    elif args.get("demo", True):
        events = make_demo_cohort_events(seed=seed, shop=shop)
    else:
        raise ValueError("Provide events, folder, or set demo=True.")

    report = analyze_customer_cohorts(
        events,
        cac_usd=cac_usd,
        reference_date=reference_date,
        cogs_fallback_pct=cogs_fallback_pct,
        shop=shop,
    )

    fmt = str(args.get("format") or "json").strip().lower()
    if fmt == "json":
        return report
    if fmt == "markdown":
        out = dict(report)
        out["format"] = fmt
        out["content"] = render_cohort_markdown(report)
        return out
    if fmt == "terminal":
        out = dict(report)
        out["format"] = fmt
        out["content"] = render_cohort_terminal(report)
        return out
    raise ValueError(f"Unsupported cohort_ltv format {fmt!r}. Use json|markdown|terminal.")

def tool_pricing_optimizer(args: dict[str, Any]) -> dict[str, Any]:
    """Compute exact-Decimal break-even floors, elasticity-optimal SKU charm prices, and 2-pack/3-pack bundle lifts."""
    from omni_one.packs.pricing_optimizer import (
        optimize_sku_pricing,
        render_pricing_markdown,
        render_pricing_terminal,
    )

    raw_seed = args.get("seed", 42)
    if isinstance(raw_seed, bool):
        raise ValueError("seed must be an integer")
    int(raw_seed if raw_seed is not None else 42)

    if "close" in args and args["close"] is not None:
        raw_close = args["close"]
        if not isinstance(raw_close, dict):
            raise ValueError("close must be a dict")
        close_obj = raw_close
    else:
        close_obj, _ = _load_or_build_close_and_proof(args)

    shop_override = str(args["shop"]).strip() if args.get("shop") else None
    target_margin_pct = args["target_margin_pct"] if args.get("target_margin_pct") is not None else 55.0
    min_margin_floor_pct = (
        args["min_margin_floor_pct"] if args.get("min_margin_floor_pct") is not None else 25.0
    )
    default_elasticity = (
        args["default_elasticity"] if args.get("default_elasticity") is not None else -1.35
    )
    elasticity_by_sku = args.get("elasticity_by_sku")
    max_price_increase_pct = (
        args["max_price_increase_pct"] if args.get("max_price_increase_pct") is not None else 20.0
    )
    max_price_cut_pct = (
        args["max_price_cut_pct"] if args.get("max_price_cut_pct") is not None else 15.0
    )
    fixed_tx_fee_usd = args["fixed_tx_fee_usd"] if args.get("fixed_tx_fee_usd") is not None else 0.30
    bundle_2pack_discount_pct = (
        args["bundle_2pack_discount_pct"] if args.get("bundle_2pack_discount_pct") is not None else 8.0
    )
    bundle_3pack_discount_pct = (
        args["bundle_3pack_discount_pct"] if args.get("bundle_3pack_discount_pct") is not None else 12.0
    )

    report = optimize_sku_pricing(
        close_obj,
        target_margin_pct=target_margin_pct,
        min_margin_floor_pct=min_margin_floor_pct,
        default_elasticity=default_elasticity,
        elasticity_by_sku=elasticity_by_sku,
        max_price_increase_pct=max_price_increase_pct,
        max_price_cut_pct=max_price_cut_pct,
        fixed_tx_fee_usd=fixed_tx_fee_usd,
        bundle_2pack_discount_pct=bundle_2pack_discount_pct,
        bundle_3pack_discount_pct=bundle_3pack_discount_pct,
        shop=shop_override,
    )

    fmt = str(args.get("format") or "json").strip().lower()
    if fmt == "json":
        return report
    if fmt == "markdown":
        out = dict(report)
        rendered = render_pricing_markdown(report)
        out["format"] = fmt
        out["content"] = rendered
        out["rendered"] = rendered
        return out
    if fmt == "terminal":
        out = dict(report)
        rendered = render_pricing_terminal(report)
        out["format"] = fmt
        out["content"] = rendered
        out["rendered"] = rendered
        return out
    raise ValueError(f"Unsupported pricing_optimizer format {fmt!r}. Use json|markdown|terminal.")

def tool_landed_cost(args: dict[str, Any]) -> dict[str, Any]:
    """Compute Hamilton largest-remainder exact-cent landed costs, margin illusion (bps), and tariff stress tests."""
    from omni_one.packs.landed_cost import (
        compute_landed_costs,
        make_demo_landed_shipment,
        render_landed_cost_markdown,
        render_landed_cost_terminal,
    )

    raw_seed = args.get("seed", 42)
    if isinstance(raw_seed, bool):
        raise ValueError("seed must be an integer")
    seed = int(raw_seed if raw_seed is not None else 42)

    shop = str(args.get("shop") or "our shop")
    is_demo = False
    demo_inputs: dict[str, Any] = {}
    items_data: list[dict[str, Any]]

    if "items" in args and args["items"] is not None:
        raw_items = args["items"]
        if not isinstance(raw_items, list) or not all(isinstance(item, dict) for item in raw_items):
            raise ValueError("items must be a list of item dicts")
        items_data = raw_items
    elif args.get("demo", True):
        demo_inputs = make_demo_landed_shipment(seed=seed, shop=shop)
        items_data = demo_inputs["items"]
        is_demo = True
    else:
        raise ValueError("Provide items or set demo=True.")

    freight_usd = (
        args["freight_usd"]
        if args.get("freight_usd") is not None
        else (demo_inputs["freight_usd"] if is_demo else 0.0)
    )
    insurance_usd = (
        args["insurance_usd"]
        if args.get("insurance_usd") is not None
        else (demo_inputs["insurance_usd"] if is_demo else 0.0)
    )
    brokerage_usd = (
        args["brokerage_usd"]
        if args.get("brokerage_usd") is not None
        else (demo_inputs["brokerage_usd"] if is_demo else 0.0)
    )
    packaging_usd = (
        args["packaging_usd"]
        if args.get("packaging_usd") is not None
        else (demo_inputs["packaging_usd"] if is_demo else 0.0)
    )
    receiving_3pl_usd = (
        args["receiving_3pl_usd"]
        if args.get("receiving_3pl_usd") is not None
        else (demo_inputs["receiving_3pl_usd"] if is_demo else 0.0)
    )
    allocation_basis = (
        args["allocation_basis"]
        if args.get("allocation_basis") is not None
        else (demo_inputs["allocation_basis"] if is_demo else "value")
    )
    tariff_shock_pcts = (
        args["tariff_shock_pcts"]
        if args.get("tariff_shock_pcts") is not None
        else (demo_inputs["tariff_shock_pcts"] if is_demo else (0.0, 10.0, 25.0, 50.0))
    )
    target_margin_pct = (
        args["target_margin_pct"]
        if args.get("target_margin_pct") is not None
        else (demo_inputs["target_margin_pct"] if is_demo else 50.0)
    )
    fee_rate_pct = (
        args["fee_rate_pct"]
        if args.get("fee_rate_pct") is not None
        else (demo_inputs["fee_rate_pct"] if is_demo else 8.5)
    )
    raw_shipment_id = args.get("shipment_id")
    if raw_shipment_id is not None and str(raw_shipment_id).strip():
        shipment_id = str(raw_shipment_id)
    else:
        shipment_id = str(demo_inputs["shipment_id"]) if is_demo else "SHIP-001"

    report = compute_landed_costs(
        items_data,
        freight_usd=freight_usd,
        insurance_usd=insurance_usd,
        brokerage_usd=brokerage_usd,
        packaging_usd=packaging_usd,
        receiving_3pl_usd=receiving_3pl_usd,
        allocation_basis=allocation_basis,
        tariff_shock_pcts=tariff_shock_pcts,
        target_margin_pct=target_margin_pct,
        fee_rate_pct=fee_rate_pct,
        shipment_id=shipment_id,
        shop=shop,
    )

    fmt = str(args.get("format") or "json").strip().lower()
    if fmt == "json":
        return report
    if fmt == "markdown":
        out = dict(report)
        rendered = render_landed_cost_markdown(report)
        out["format"] = fmt
        out["content"] = rendered
        out["rendered"] = rendered
        return out
    if fmt == "terminal":
        out = dict(report)
        rendered = render_landed_cost_terminal(report)
        out["format"] = fmt
        out["content"] = rendered
        out["rendered"] = rendered
        return out
    raise ValueError(f"Unsupported landed_cost format {fmt!r}. Use json|markdown|terminal.")

def tool_dead_stock(args: dict[str, Any]) -> dict[str, Any]:
    """Audit inventory dead-stock aging, carrying-cost bleed, GMROI, and 5-tier cash-positive liquidation ladder."""
    from omni_one.packs.dead_stock import (
        analyze_dead_stock,
        make_demo_dead_stock_items,
        render_dead_stock_markdown,
        render_dead_stock_terminal,
    )

    raw_seed = args.get("seed", 42)
    if isinstance(raw_seed, bool):
        raise ValueError("seed must be an integer")
    seed = int(raw_seed if raw_seed is not None else 42)

    shop = str(args.get("shop") or "our shop")
    data: list[dict[str, Any]] | dict[str, Any]

    raw_inv_key: str | None = None
    for cand_key in ("inventory_items", "items", "inventory"):
        if cand_key in args and args[cand_key] is not None:
            raw_inv_key = cand_key
            break

    if raw_inv_key is not None:
        raw_items = args[raw_inv_key]
        if not isinstance(raw_items, list) or not all(isinstance(item, dict) for item in raw_items):
            raise ValueError(f"{raw_inv_key} must be a list of inventory item dicts")
        data = raw_items
    elif "close" in args and args["close"] is not None:
        raw_close = args["close"]
        if not isinstance(raw_close, dict):
            raise ValueError("close must be a dict")
        data = raw_close
    elif args.get("folder") or args.get("close_dir"):
        close_obj, _ = _load_or_build_close_and_proof(args)
        data = close_obj
    elif args.get("demo", True):
        data = make_demo_dead_stock_items(seed=seed, shop=shop)
    else:
        raise ValueError("Provide inventory_items, items, close, close_dir, folder, or set demo=True.")

    monthly_carrying_cost_pct = (
        args["monthly_carrying_cost_pct"]
        if args.get("monthly_carrying_cost_pct") is not None
        else 2.0
    )
    fee_rate_pct = args["fee_rate_pct"] if args.get("fee_rate_pct") is not None else 8.5
    shipping_per_unit_usd = (
        args["shipping_per_unit_usd"] if args.get("shipping_per_unit_usd") is not None else 4.50
    )
    holding_horizon_months = (
        args["holding_horizon_months"] if args.get("holding_horizon_months") is not None else 6
    )
    markdown_tiers_pct = (
        args["markdown_tiers_pct"]
        if args.get("markdown_tiers_pct") is not None
        else (0.0, 15.0, 25.0, 40.0, 60.0)
    )

    report = analyze_dead_stock(
        data,
        monthly_carrying_cost_pct=monthly_carrying_cost_pct,
        fee_rate_pct=fee_rate_pct,
        shipping_per_unit_usd=shipping_per_unit_usd,
        holding_horizon_months=holding_horizon_months,
        markdown_tiers_pct=markdown_tiers_pct,
        shop=shop,
    )

    fmt = str(args.get("format") or "json").strip().lower()
    if fmt == "json":
        return report
    if fmt == "markdown":
        out = dict(report)
        rendered = render_dead_stock_markdown(report)
        out["format"] = fmt
        out["content"] = rendered
        out["rendered"] = rendered
        return out
    if fmt == "terminal":
        out = dict(report)
        rendered = render_dead_stock_terminal(report)
        out["format"] = fmt
        out["content"] = rendered
        out["rendered"] = rendered
        return out
    raise ValueError(f"Unsupported dead_stock format {fmt!r}. Use json|markdown|terminal.")

def tool_ad_roas(args: dict[str, Any]) -> dict[str, Any]:
    """Analyze multi-channel ad-spend POAS, break-even ROAS & zero-sum Hamilton stop-loss reallocation."""
    from omni_one.packs.ad_roas import (
        analyze_ad_roas,
        make_demo_ad_campaigns,
        render_ad_roas_markdown,
        render_ad_roas_terminal,
    )

    raw_seed = args.get("seed", 42)
    if isinstance(raw_seed, bool):
        raise ValueError("seed must be an integer")
    seed = int(raw_seed if raw_seed is not None else 42)

    fmt = str(args.get("format") or "json").strip().lower()
    if fmt not in {"json", "markdown", "terminal"}:
        raise ValueError(f"Unsupported ad_roas format {fmt!r}. Use json|markdown|terminal.")

    shop = str(args.get("shop") or "our shop")
    campaigns_data: list[dict[str, Any]]
    if "campaigns" in args and args["campaigns"] is not None:
        raw_campaigns = args["campaigns"]
        if not isinstance(raw_campaigns, list) or not all(
            isinstance(item, dict) for item in raw_campaigns
        ):
            raise ValueError("campaigns must be a list of campaign dicts")
        campaigns_data = raw_campaigns
    elif args.get("demo", True):
        campaigns_data = make_demo_ad_campaigns(seed=seed, shop=shop)
    else:
        raise ValueError("Provide campaigns or set demo=True.")

    close_obj: dict[str, Any] | None = None
    if "close" in args and args["close"] is not None:
        raw_close = args["close"]
        if not isinstance(raw_close, dict):
            raise ValueError("close must be a dict")
        close_obj = raw_close
    elif args.get("folder") or args.get("close_dir"):
        close_obj, _ = _load_or_build_close_and_proof(args)

    contribution_margin_pct = args.get("contribution_margin_pct")
    target_profit_margin_pct = (
        args["target_profit_margin_pct"]
        if args.get("target_profit_margin_pct") is not None
        else 15.0
    )
    period_days = args["period_days"] if args.get("period_days") is not None else 7

    report = analyze_ad_roas(
        campaigns_data,
        contribution_margin_pct=contribution_margin_pct,
        close=close_obj,
        target_profit_margin_pct=target_profit_margin_pct,
        period_days=period_days,
        shop=shop,
    )

    if fmt == "json":
        return report
    out = dict(report)
    rendered = (
        render_ad_roas_markdown(report)
        if fmt == "markdown"
        else render_ad_roas_terminal(report)
    )
    out["format"] = fmt
    out["content"] = rendered
    out["rendered"] = rendered
    return out

def tool_rebalance(args: dict[str, Any]) -> dict[str, Any]:
    """Compute statistical safety stock, ROP, and ROI-positive inter-warehouse transfer orders."""
    from omni_one.packs.warehouse_rebalancer import (
        make_demo_warehouse_network,
        plan_warehouse_rebalance,
        render_rebalance_markdown,
        render_rebalance_terminal,
    )

    raw_seed = args.get("seed", 42)
    if isinstance(raw_seed, bool):
        raise ValueError("seed must be an integer")
    seed = int(raw_seed if raw_seed is not None else 42)

    fmt = str(args.get("format") or "json").strip().lower()
    if fmt not in {"json", "markdown", "terminal"}:
        raise ValueError(f"Unsupported rebalance format {fmt!r}. Use json|markdown|terminal.")

    shop = str(args.get("shop") or "our shop")
    service_level = args["service_level"] if args.get("service_level") is not None else 0.95
    target_cover_days = (
        args["target_cover_days"] if args.get("target_cover_days") is not None else 30
    )
    min_donor_cover_days = (
        args["min_donor_cover_days"] if args.get("min_donor_cover_days") is not None else 35
    )
    default_lane_cost_usd = (
        args["default_lane_cost_usd"] if args.get("default_lane_cost_usd") is not None else 2.50
    )

    lanes_data: list[dict[str, Any]] | None = None
    if "lanes" in args and args["lanes"] is not None:
        raw_lanes = args["lanes"]
        if not isinstance(raw_lanes, list) or not all(isinstance(it, dict) for it in raw_lanes):
            raise ValueError("lanes must be a list of lane dicts")
        lanes_data = raw_lanes

    network_data: dict[str, Any] | list[dict[str, Any]]
    if "network_data" in args and args["network_data"] is not None:
        raw_nd = args["network_data"]
        if isinstance(raw_nd, list):
            if not all(isinstance(it, dict) for it in raw_nd):
                raise ValueError("network_data list must contain node-SKU dicts")
            network_data = (
                {"nodes": raw_nd, "lanes": lanes_data} if lanes_data is not None else raw_nd
            )
        elif isinstance(raw_nd, dict):
            if lanes_data is not None and "lanes" not in raw_nd:
                network_data = {**raw_nd, "lanes": lanes_data}
            else:
                network_data = raw_nd
        else:
            raise ValueError("network_data must be a dict or a list of node-SKU dicts")
    elif "nodes" in args and args["nodes"] is not None:
        raw_nodes = args["nodes"]
        if not isinstance(raw_nodes, list) or not all(isinstance(it, dict) for it in raw_nodes):
            raise ValueError("nodes must be a list of node-SKU dicts")
        network_data = {"nodes": raw_nodes, "lanes": lanes_data or []}
    elif "cells" in args and args["cells"] is not None:
        raw_cells = args["cells"]
        if not isinstance(raw_cells, list) or not all(isinstance(it, dict) for it in raw_cells):
            raise ValueError("cells must be a list of node-SKU dicts")
        network_data = {"nodes": raw_cells, "lanes": lanes_data or []}
    elif args.get("demo", True):
        network_data = make_demo_warehouse_network(seed=seed, shop=shop)
    else:
        raise ValueError("Provide network_data, nodes, or set demo=True.")

    report = plan_warehouse_rebalance(
        network_data,
        service_level=service_level,
        target_cover_days=target_cover_days,
        min_donor_cover_days=min_donor_cover_days,
        default_lane_cost_usd=default_lane_cost_usd,
        shop=shop,
    )

    if fmt == "json":
        return report
    out = dict(report)
    rendered = (
        render_rebalance_markdown(report) if fmt == "markdown" else render_rebalance_terminal(report)
    )
    out["format"] = fmt
    out["content"] = rendered
    out["rendered"] = rendered
    return out

def tool_promo_audit(args: dict[str, Any]) -> dict[str, Any]:
    """Audit promo codes, leaked coupons & discount-stacking margin erosion with exact Hamilton apportionment."""
    from omni_one.packs.promo_auditor import (
        audit_promo_margins,
        make_demo_promo_orders,
        render_promo_markdown,
        render_promo_terminal,
    )

    raw_seed = args.get("seed", 42)
    if isinstance(raw_seed, bool):
        raise ValueError("seed must be an integer")
    seed = int(raw_seed if raw_seed is not None else 42)

    fmt = str(args.get("format") or "json").strip().lower()
    if fmt not in {"json", "markdown", "terminal"}:
        raise ValueError(f"Unsupported promo_audit format {fmt!r}. Use json|markdown|terminal.")

    shop = str(args.get("shop") or "our shop")
    max_discount_cap_pct = (
        args["max_discount_cap_pct"] if args.get("max_discount_cap_pct") is not None else 25.0
    )
    min_margin_floor_pct = (
        args["min_margin_floor_pct"] if args.get("min_margin_floor_pct") is not None else 15.0
    )
    leak_usage_threshold = (
        args["leak_usage_threshold"] if args.get("leak_usage_threshold") is not None else 5
    )
    period_days = args["period_days"] if args.get("period_days") is not None else 7

    orders_data: list[dict[str, Any]] | dict[str, Any]
    if "orders" in args and args["orders"] is not None:
        raw_orders = args["orders"]
        if isinstance(raw_orders, list):
            if not all(isinstance(it, dict) for it in raw_orders):
                raise ValueError("orders must be a list of order dicts")
            orders_data = raw_orders
        elif isinstance(raw_orders, dict):
            orders_data = raw_orders
        else:
            raise ValueError("orders must be a list of order dicts or a wrapper dict")
    elif args.get("demo", True):
        orders_data = make_demo_promo_orders(seed=seed, shop=shop)
    else:
        raise ValueError("Provide orders or set demo=True.")

    report = audit_promo_margins(
        orders_data,
        max_discount_cap_pct=max_discount_cap_pct,
        min_margin_floor_pct=min_margin_floor_pct,
        leak_usage_threshold=leak_usage_threshold,
        period_days=period_days,
        shop=shop,
    )

    if fmt == "json":
        return report
    out = dict(report)
    rendered = render_promo_markdown(report) if fmt == "markdown" else render_promo_terminal(report)
    out["format"] = fmt
    out["content"] = rendered
    out["rendered"] = rendered
    return out

def tool_suppliers(args: dict[str, Any]) -> dict[str, Any]:
    """Audit supplier OTIF, fill rate, defect rates & unit cost creep with 100-pt scorecard and 0c conservation."""
    from omni_one.packs.supplier_scorecard import (
        audit_supplier_scorecards,
        make_demo_supplier_pos,
        render_supplier_markdown,
        render_supplier_terminal,
    )

    raw_seed = args.get("seed", 42)
    if isinstance(raw_seed, bool):
        raise ValueError("seed must be an integer")
    seed = int(raw_seed if raw_seed is not None else 42)

    fmt = str(args.get("format") or "json").strip().lower()
    if fmt not in {"json", "markdown", "terminal"}:
        raise ValueError(f"Unsupported suppliers format {fmt!r}. Use json|markdown|terminal.")

    shop = str(args.get("shop") or "our shop")
    creep_alert_bps = args["creep_alert_bps"] if args.get("creep_alert_bps") is not None else 300
    otif_floor_pct = args["otif_floor_pct"] if args.get("otif_floor_pct") is not None else 90.0
    defect_ceiling_pct = (
        args["defect_ceiling_pct"] if args.get("defect_ceiling_pct") is not None else 2.0
    )

    pos_data: list[dict[str, Any]] | dict[str, Any]
    if "pos" in args and args["pos"] is not None:
        raw_pos = args["pos"]
        if isinstance(raw_pos, list):
            if not all(isinstance(it, dict) for it in raw_pos):
                raise ValueError("pos must be a list of PO dicts")
            pos_data = raw_pos
        elif isinstance(raw_pos, dict):
            pos_data = raw_pos
        else:
            raise ValueError("pos must be a list of PO dicts or a wrapper dict")
    elif "purchase_orders" in args and args["purchase_orders"] is not None:
        raw_po_list = args["purchase_orders"]
        if isinstance(raw_po_list, list):
            if not all(isinstance(it, dict) for it in raw_po_list):
                raise ValueError("purchase_orders must be a list of PO dicts")
            pos_data = raw_po_list
        elif isinstance(raw_po_list, dict):
            pos_data = raw_po_list
        else:
            raise ValueError("purchase_orders must be a list of PO dicts or a wrapper dict")
    elif args.get("demo", True):
        pos_data = make_demo_supplier_pos(seed=seed, shop=shop)
    else:
        raise ValueError("Provide pos, purchase_orders, or set demo=True.")

    report = audit_supplier_scorecards(
        pos_data,
        creep_alert_bps=creep_alert_bps,
        otif_floor_pct=otif_floor_pct,
        defect_ceiling_pct=defect_ceiling_pct,
        shop=shop,
    )

    if fmt == "json":
        return report
    out = dict(report)
    rendered = (
        render_supplier_markdown(report) if fmt == "markdown" else render_supplier_terminal(report)
    )
    out["format"] = fmt
    out["content"] = rendered
    out["rendered"] = rendered
    return out

def tool_shipping_audit(args: dict[str, Any]) -> dict[str, Any]:
    """Audit parcel shipping invoices for GSR late deliveries, duplicates, surcharges, DIM traps & rate-shop overpays."""
    from omni_one.packs.shipping_auditor import (
        DEFAULT_DIM_DIVISOR,
        audit_shipping_invoices,
        make_demo_shipping_invoices,
        render_shipping_markdown,
        render_shipping_terminal,
    )

    raw_seed = args.get("seed", 42)
    if isinstance(raw_seed, bool):
        raise ValueError("seed must be an integer")
    seed = int(raw_seed if raw_seed is not None else 42)

    fmt = str(args.get("format") or "json").strip().lower()
    if fmt not in {"json", "markdown", "terminal"}:
        raise ValueError(
            f"Unsupported shipping_audit format {fmt!r}. Use json|markdown|terminal."
        )

    shop = str(args.get("shop") or "our shop")
    dim_divisor = args["dim_divisor"] if args.get("dim_divisor") is not None else DEFAULT_DIM_DIVISOR

    ship_data: list[dict[str, Any]] | dict[str, Any]
    if "shipments" in args and args["shipments"] is not None:
        raw_ships = args["shipments"]
        if isinstance(raw_ships, list):
            if not all(isinstance(it, dict) for it in raw_ships):
                raise ValueError("shipments must be a list of shipment dicts")
            ship_data = raw_ships
        elif isinstance(raw_ships, dict):
            ship_data = raw_ships
        else:
            raise ValueError("shipments must be a list of shipment dicts or a wrapper dict")
    elif "invoices" in args and args["invoices"] is not None:
        raw_invs = args["invoices"]
        if isinstance(raw_invs, list):
            if not all(isinstance(it, dict) for it in raw_invs):
                raise ValueError("invoices must be a list of shipment dicts")
            ship_data = raw_invs
        elif isinstance(raw_invs, dict):
            ship_data = raw_invs
        else:
            raise ValueError("invoices must be a list of shipment dicts or a wrapper dict")
    elif args.get("demo", True):
        ship_data = make_demo_shipping_invoices(seed=seed, shop=shop)
    else:
        raise ValueError("Provide shipments, invoices, or set demo=True.")

    report = audit_shipping_invoices(
        ship_data,
        dim_divisor=dim_divisor,
        shop=shop,
    )

    if fmt == "json":
        return report
    out = dict(report)
    rendered = (
        render_shipping_markdown(report) if fmt == "markdown" else render_shipping_terminal(report)
    )
    out["format"] = fmt
    out["content"] = rendered
    out["rendered"] = rendered
    return out


OPS_TOOLS: dict[str, Callable[[dict[str, Any]], dict[str, Any]]] = {
    "margin_sentinel": tool_margin_sentinel,
    "notify_payload": tool_notify_payload,
    "fee_audit": tool_fee_audit,
    "cohort_ltv": tool_cohort_ltv,
    "pricing_optimizer": tool_pricing_optimizer,
    "landed_cost": tool_landed_cost,
    "dead_stock": tool_dead_stock,
    "ad_roas": tool_ad_roas,
    "rebalance": tool_rebalance,
    "promo_audit": tool_promo_audit,
    "suppliers": tool_suppliers,
    "shipping_audit": tool_shipping_audit,
}

OPS_TOOL_SCHEMAS: dict[str, dict[str, Any]] = {
    "margin_sentinel": {
        "description": "Run longitudinal MAD/IQR/OLS Margin Sentinel early-warning drift analysis (margin erosion, fee/shipping/COGS creep, GMV velocity drop, risk exposure surge) with non-overlapping 30-day dollar drag estimates and VCP cryptographic hash-chain audit.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "series": {
                    "type": "array",
                    "items": {"type": "object"},
                    "description": "Optional chronological list of Daily Close or CloseMemory history dicts to analyze",
                },
                "shop": {"type": "string", "default": "our shop"},
                "demo": {
                    "type": "boolean",
                    "description": "If true, analyze deterministic demo series; if false, analyze persisted CloseMemory history only; if omitted, uses persisted history when available else demo fallback",
                },
                "seed": {"type": "integer", "default": 42},
                "days": {"type": "integer", "default": 14, "description": "Number of demo days to synthesize (>= 1)"},
                "inject_drift": {
                    "type": "boolean",
                    "default": True,
                    "description": "When generating demo series, inject silent late-period fee & COGS creep",
                },
                "min_history": {
                    "type": "integer",
                    "default": 3,
                    "description": "Minimum close observations required before anomaly detectors activate",
                },
                "format": {
                    "type": "string",
                    "enum": ["json", "markdown", "terminal"],
                    "default": "json",
                },
            },
        },
    },
    "notify_payload": {
        "description": "Format an Omni-One Daily Close into a deterministic, zero-network webhook or digest payload for Slack Block Kit, Discord Embeds, Microsoft Teams AdaptiveCard v1.4, or Email (inline-CSS HTML + plain text) with verbatim [file:line] citations and VCP proof anchors.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "channel": {
                    "type": "string",
                    "enum": _SUPPORTED_NOTIFY_CHANNELS,
                    "default": "slack",
                    "description": "Target notification channel: slack | discord | teams | email",
                },
                "demo": {"type": "boolean", "default": True},
                "folder": {"type": "string", "description": "Local shop folder inside allowed inbox or /tmp"},
                "close_dir": {"type": "string", "description": "Optional close bundle directory containing close.json + proof.json"},
                "close": {"type": "object", "description": "Optional in-memory Daily Close dict"},
                "proof": {"type": "object", "description": "Optional in-memory VCP proof dict"},
                "shop": {"type": "string", "default": "our shop"},
                "locale": {"type": "string", "enum": ["en", "es", "zh", "fr", "de"], "default": "en"},
                "seed": {"type": "integer", "default": 42},
                "include_tax_reserve": {
                    "type": "boolean",
                    "default": True,
                    "description": "Compute and attach deterministic Tax & Cash Reserve Vault summary",
                },
                "income_tax_rate_pct": {"type": "number", "default": 25.0},
                "sales_tax_rate_pct": {"type": "number", "default": 0.0},
                "tax_reserve": {"type": "object", "description": "Optional precomputed Tax Reserve Vault dict"},
                "sentinel": {"type": "object", "description": "Optional Margin Sentinel report dict to embed as an alert banner"},
                "include_sentinel": {
                    "type": "boolean",
                    "default": False,
                    "description": "If true and sentinel is omitted, compute and attach Margin Sentinel early-warning alerts",
                },
            },
        },
    },
    "fee_audit": {
        "description": "Audit marketplace and payment-processor fees across 8 platforms (Shopify, Etsy, Amazon, Stripe, PayPal, Square, TikTok, eBay) using exact Decimal math, surfacing recoverable 30-day/annual leakage and copy-paste dispute tickets anchored to [file:line] citations.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "demo": {"type": "boolean", "default": True},
                "seed": {"type": "integer", "default": 42},
                "shop": {"type": "string", "default": "our shop"},
                "folder": {"type": "string", "description": "Local shop folder inside allowed inbox or /tmp"},
                "events": {
                    "type": "array",
                    "items": {"type": "object"},
                    "description": "Optional list of Seller OS order/payout event dicts",
                },
                "close": {"type": "object", "description": "Optional sealed Daily Close dict fallback"},
                "schedules": {
                    "type": "object",
                    "description": "Optional custom fee schedule overrides mapping channel -> {rate_pct, fixed_usd, label, notes}",
                },
                "tolerance_usd": {
                    "type": "number",
                    "default": 0.05,
                    "description": "Minimum USD overcharge per order required to flag an overcharge",
                },
                "tolerance_bps": {
                    "type": "integer",
                    "default": 25,
                    "description": "Minimum excess basis points required to flag an overcharge",
                },
                "period_days": {
                    "type": "integer",
                    "default": 1,
                    "description": "Period length in days for 30-day and annual recovery projections",
                },
                "format": {
                    "type": "string",
                    "enum": ["json", "markdown", "terminal"],
                    "default": "json",
                },
            },
        },
    },
    "cohort_ltv": {
        "description": "Run privacy-safe (zero-PII, SHA-256 pseudonymized cust_<12hex>) customer cohort retention analysis, repeat-purchase rate, exact gross-profit LTV:CAC & payback orders, 6-segment RFM partitioning, and cited win-back priority queue preserving verbatim [file:line] citations.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "demo": {"type": "boolean", "default": True},
                "seed": {"type": "integer", "default": 42},
                "shop": {"type": "string", "default": "our shop"},
                "folder": {"type": "string", "description": "Local shop folder inside allowed inbox or /tmp"},
                "events": {
                    "type": "array",
                    "items": {"type": "object"},
                    "description": "Optional list of Seller OS order event dicts",
                },
                "cac_usd": {
                    "type": "number",
                    "default": 18.0,
                    "description": "Customer Acquisition Cost in USD for LTV:CAC & payback calculation",
                },
                "reference_date": {
                    "type": ["string", "null"],
                    "description": "Optional ISO reference date (YYYY-MM-DD) for recency calculation (defaults to max order date)",
                },
                "cogs_fallback_pct": {
                    "type": "number",
                    "default": 30.0,
                    "description": "Fallback COGS % of GMV when order rows omit explicit COGS/unit_cost (0..100)",
                },
                "format": {
                    "type": "string",
                    "enum": ["json", "markdown", "terminal"],
                    "default": "json",
                },
            },
        },
    },
    "pricing_optimizer": {
        "description": "Run exact-Decimal unit-economics SKU pricing & shipping-amortized bundle optimization: break-even floors, minimum margin floors, target-margin prices, constant-elasticity optimal charm prices (.99/.95/.00) within safe guardrails, and 2-pack/3-pack bundle profit lifts preserving verbatim [file:line] citations.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "demo": {"type": "boolean", "default": True},
                "seed": {"type": "integer", "default": 42},
                "shop": {"type": "string", "default": "our shop"},
                "folder": {"type": "string", "description": "Local shop folder inside allowed inbox or /tmp"},
                "close_dir": {"type": "string", "description": "Optional close bundle directory containing close.json"},
                "close": {"type": "object", "description": "Optional in-memory Daily Close dict (with sku_pnl or kpis)"},
                "target_margin_pct": {
                    "type": "number",
                    "default": 55.0,
                    "description": "Target net contribution margin % (0 < target < 95)",
                },
                "min_margin_floor_pct": {
                    "type": "number",
                    "default": 25.0,
                    "description": "Minimum acceptable contribution margin floor % (0 <= floor < 95)",
                },
                "default_elasticity": {
                    "type": "number",
                    "default": -1.35,
                    "description": "Default constant price elasticity of demand (must be strictly < -1.0)",
                },
                "elasticity_by_sku": {
                    "type": "object",
                    "description": "Optional per-SKU elasticity overrides mapping SKU/product name -> float (< -1.0)",
                },
                "max_price_increase_pct": {
                    "type": "number",
                    "default": 20.0,
                    "description": "Maximum allowed single-step price increase % (>= 0)",
                },
                "max_price_cut_pct": {
                    "type": "number",
                    "default": 15.0,
                    "description": "Maximum allowed single-step price cut % (0 <= cut < 90)",
                },
                "fixed_tx_fee_usd": {
                    "type": "number",
                    "default": 0.30,
                    "description": "Fixed per-order payment processor fee in USD (>= 0)",
                },
                "bundle_2pack_discount_pct": {
                    "type": "number",
                    "default": 8.0,
                    "description": "Discount % off 2x optimal unit price for shipping-amortized 2-pack bundles (0..90)",
                },
                "bundle_3pack_discount_pct": {
                    "type": "number",
                    "default": 12.0,
                    "description": "Discount % off 3x optimal unit price for shipping-amortized 3-pack bundles (0..90)",
                },
                "format": {
                    "type": "string",
                    "enum": ["json", "markdown", "terminal"],
                    "default": "json",
                },
            },
        },
    },
    "landed_cost": {
        "description": "Compute penny-exact per-SKU landed costs using Hamilton largest-remainder integer-cent apportionment across value/weight/units/volume (0c residual), quantify naive-vs-true margin illusion (bps), run customs/tariff shock stress tests with exact margin-defending retail prices, and emit a CloseMemory cost_catalog_patch with [landed:<shipment_id>:<sku>] citations.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "demo": {"type": "boolean", "default": True},
                "seed": {"type": "integer", "default": 42},
                "shop": {"type": "string", "default": "our shop"},
                "items": {
                    "type": "array",
                    "items": {"type": "object"},
                    "description": "Optional shipment line items ([{sku?, product, units, factory_unit_cost_usd, retail_price_usd, category?, weight_kg?, volume_cbm?, tariff_pct?, citation?}])",
                },
                "freight_usd": {
                    "type": "number",
                    "description": "Shared inbound freight cost in USD (>= 0; defaults to $420 on demo, $0 on custom items)",
                },
                "insurance_usd": {
                    "type": "number",
                    "description": "Shared marine/transit insurance cost in USD (>= 0; defaults to $65 on demo, $0 on custom items)",
                },
                "brokerage_usd": {
                    "type": "number",
                    "description": "Shared customs brokerage fee in USD (>= 0; defaults to $145 on demo, $0 on custom items)",
                },
                "packaging_usd": {
                    "type": "number",
                    "description": "Shared inbound packaging/palletizing cost in USD (>= 0; defaults to $110 on demo, $0 on custom items)",
                },
                "receiving_3pl_usd": {
                    "type": "number",
                    "description": "Shared 3PL warehouse receiving cost in USD (>= 0; defaults to $90 on demo, $0 on custom items)",
                },
                "allocation_basis": {
                    "type": "string",
                    "enum": _SUPPORTED_ALLOCATION_BASES,
                    "default": "value",
                    "description": "Hamilton apportionment weight basis: value | weight | units | volume",
                },
                "tariff_shock_pcts": {
                    "type": "array",
                    "items": {"type": "number"},
                    "description": "Tariff percentage-point shock scenarios to stress-test (default [0.0, 10.0, 25.0, 50.0])",
                },
                "target_margin_pct": {
                    "type": "number",
                    "default": 50.0,
                    "description": "Target landed margin % to defend (0 < target < 90)",
                },
                "fee_rate_pct": {
                    "type": "number",
                    "default": 8.5,
                    "description": "Marketplace & payment processing fee rate % (0 <= fee < 50)",
                },
                "shipment_id": {
                    "type": "string",
                    "description": "Optional shipment identifier for [landed:<shipment_id>:<sku>] provenance citations",
                },
                "format": {
                    "type": "string",
                    "enum": ["json", "markdown", "terminal"],
                    "default": "json",
                },
            },
        },
    },
    "dead_stock": {
        "description": "Audit inventory aging (FAST_MOVER/HEALTHY/OVERSTOCK/SLOW_MOVER/DEAD_STOCK), trapped working capital with exact integer-cent capital conservation, monthly/annual carrying-cost bleed, GMROI, cash-positive clearance floor, and 5-tier liquidation markdown ladders preserving verbatim [file:line] citations.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "demo": {"type": "boolean", "default": True},
                "seed": {"type": "integer", "default": 42},
                "shop": {"type": "string", "default": "our shop"},
                "inventory_items": {
                    "type": "array",
                    "items": {"type": "object"},
                    "description": "Optional list of inventory SKU dicts ([{sku?, product, on_hand, daily_velocity?, sold_7d?, unit_cogs_usd, retail_price_usd, supplier?, citation?}])",
                },
                "items": {
                    "type": "array",
                    "items": {"type": "object"},
                    "description": "Alias for inventory_items: list of inventory SKU dicts",
                },
                "close": {
                    "type": "object",
                    "description": "Optional in-memory Daily Close dict (merges sku_pnl + reorder_sheet)",
                },
                "close_dir": {
                    "type": "string",
                    "description": "Optional close bundle directory containing close.json inside allowed roots",
                },
                "folder": {
                    "type": "string",
                    "description": "Optional local shop folder inside allowed inbox or /tmp",
                },
                "monthly_carrying_cost_pct": {
                    "type": "number",
                    "default": 2.0,
                    "description": "Monthly inventory carrying cost % of trapped capital (0 <= rate <= 25)",
                },
                "fee_rate_pct": {
                    "type": "number",
                    "default": 8.5,
                    "description": "Marketplace & payment fee rate % on clearance sales (0 <= rate < 50)",
                },
                "shipping_per_unit_usd": {
                    "type": "number",
                    "default": 4.5,
                    "description": "Outbound fulfillment & shipping cost per unit in USD (>= 0)",
                },
                "holding_horizon_months": {
                    "type": "integer",
                    "default": 6,
                    "description": "Liquidation & carrying-cost avoidance horizon in months (1..36)",
                },
                "markdown_tiers_pct": {
                    "type": "array",
                    "items": {"type": "number"},
                    "description": "Markdown discount percentages to evaluate (default [0.0, 15.0, 25.0, 40.0, 60.0])",
                },
                "format": {
                    "type": "string",
                    "enum": ["json", "markdown", "terminal"],
                    "default": "json",
                },
            },
        },
    },
    "ad_roas": {
        "description": "Analyze multi-channel ad-spend POAS (Profit on Ad Spend), exact Break-Even ROAS, Target ROAS, 4-tier stop-loss verdicts (SCALE/OPTIMIZE/CAP_BUDGET/PAUSE_IMMEDIATELY), and zero-sum Hamilton largest-remainder budget reallocation with exact integer-cent budget conservation and verbatim [file:line] citations.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "demo": {"type": "boolean", "default": True},
                "seed": {"type": "integer", "default": 42},
                "shop": {"type": "string", "default": "our shop"},
                "campaigns": {
                    "type": "array",
                    "items": {"type": "object"},
                    "description": "Optional list of ad campaign dicts ([{campaign_id?, channel, name?, spend_usd, attributed_revenue_usd, orders?, clicks?, citation?}])",
                },
                "contribution_margin_pct": {
                    "type": ["number", "null"],
                    "description": "Explicit contribution margin % (0 < m <= 100); if omitted, derived from close or defaults to 55.0%",
                },
                "close": {
                    "type": "object",
                    "description": "Optional in-memory Daily Close dict to derive exact contribution margin % from KPIs",
                },
                "close_dir": {
                    "type": "string",
                    "description": "Optional close bundle directory containing close.json inside allowed roots",
                },
                "folder": {
                    "type": "string",
                    "description": "Optional local shop folder inside allowed inbox or /tmp to derive contribution margin %",
                },
                "target_profit_margin_pct": {
                    "type": "number",
                    "default": 15.0,
                    "description": "Target net profit margin % after ad spend (0 <= t < contribution_margin_pct)",
                },
                "period_days": {
                    "type": "integer",
                    "default": 7,
                    "description": "Measurement window in days (>= 1) for 30-day profit lift projection",
                },
                "format": {
                    "type": "string",
                    "enum": ["json", "markdown", "terminal"],
                    "default": "json",
                },
            },
        },
    },
    "rebalance": {
        "description": "Compute exact Decimal.sqrt() statistical safety stock, reorder points, cell health (CRITICAL_STOCKOUT/REORDER_NEEDED/HEALTHY/EXCESS_DONOR), and greedy minimum-cost positive-ROI inter-warehouse transfer orders asserting exact per-SKU unit conservation (unit_conservation_verified) and exact integer-cent financial conservation (financial_conservation_verified).",
        "inputSchema": {
            "type": "object",
            "properties": {
                "demo": {"type": "boolean", "default": True},
                "seed": {"type": "integer", "default": 42},
                "network_data": {
                    "type": ["object", "array"],
                    "description": "Optional warehouse network dict ({shop?, nodes: [...], lanes?: [...]}) or flat array of node-SKU inventory cell dicts",
                },
                "nodes": {
                    "type": "array",
                    "items": {"type": "object"},
                    "description": "Optional list of (node_id, sku) inventory cell dicts ([{node_id, region?, sku, sku_name?, on_hand, daily_demand, daily_std_dev?, lead_time_days?, unit_price_usd, unit_cost_usd, citation?}])",
                },
                "lanes": {
                    "type": "array",
                    "items": {"type": "object"},
                    "description": "Optional list of inter-warehouse shipping lane dicts ([{from_node, to_node, unit_transfer_cost_usd, transit_days?}])",
                },
                "service_level": {
                    "type": "number",
                    "default": 0.95,
                    "description": "Target cycle service level for statistical safety stock (0.90, 0.95, 0.98, 0.99 or within (0.5, 0.999))",
                },
                "target_cover_days": {
                    "type": "integer",
                    "default": 30,
                    "description": "Target post-transfer days of cover for deficit nodes (>= 1)",
                },
                "min_donor_cover_days": {
                    "type": "integer",
                    "default": 35,
                    "description": "Minimum days of cover a donor node must retain after shipping surplus (>= target_cover_days)",
                },
                "default_lane_cost_usd": {
                    "type": "number",
                    "default": 2.50,
                    "description": "Fallback per-unit inter-warehouse transfer cost in USD when no explicit lane is provided (>= 0)",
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
    "promo_audit": {
        "description": "Audit promo codes, leaked restricted VIP/staff coupons, and unguarded multi-code discount stacking using exact integer-cent Decimal unit economics and exact rational Hamilton Largest-Remainder apportionment asserting 0c conservation (discount_conservation_verified, profit_conservation_verified), per-code verdicts (NEGATIVE_MARGIN_BLEED/LEAKED_CODE_SPIKE/STACKING_ABUSE/BELOW_MARGIN_FLOOR/HEALTHY_GROWTH), and a prioritized remediation action queue preserving verbatim [orders:row] citations.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "demo": {"type": "boolean", "default": True},
                "seed": {"type": "integer", "default": 42},
                "orders": {
                    "type": ["array", "object"],
                    "description": "Optional list of order dicts ([{order_id?, gross_price_usd, discount_usd?, cogs_usd?, shipping_usd?, fee_usd?, promo_codes?, is_restricted?, citation?}]) or wrapper dict ({shop?, restricted_codes?: [...], orders: [...]})",
                },
                "max_discount_cap_pct": {
                    "type": "number",
                    "default": 25.0,
                    "description": "Maximum allowed effective discount cap % of gross price (0 <= cap <= 100)",
                },
                "min_margin_floor_pct": {
                    "type": "number",
                    "default": 15.0,
                    "description": "Minimum post-discount net margin floor % (0 <= floor <= 100)",
                },
                "leak_usage_threshold": {
                    "type": "integer",
                    "default": 5,
                    "description": "Minimum redemptions to flag a restricted promo code as LEAKED_CODE_SPIKE (>= 1)",
                },
                "period_days": {
                    "type": "integer",
                    "default": 7,
                    "description": "Audit window in days (>= 1) used for 30-day margin savings projection",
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
    "suppliers": {
        "description": "Audit supplier performance with a deterministic 100-point weighted OTIF/fill-rate/quality/cost-discipline scorecard (35/20/25/20 pts, grades A-F, verdicts DUAL_SOURCE_URGENT/NEGOTIATE_REBATE/AUDIT_QUALITY/MONITOR/PREFERRED_PARTNER) and exact integer-cent unit cost-creep & defect-loss accounting asserting 0c conservation (creep_conservation_verified, score_conservation_verified) plus a prioritized procurement remediation queue with verbatim [po:row] citations.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "demo": {"type": "boolean", "default": True},
                "seed": {"type": "integer", "default": 42},
                "pos": {
                    "type": ["array", "object"],
                    "description": "Optional list of purchase order dicts ([{po_id?, supplier_id, supplier_name?, sku?, ordered_qty, received_qty, defect_qty?, promised_lead_days, actual_lead_days, contract_unit_cost_usd, actual_unit_cost_usd, citation?}]) or wrapper dict ({shop?, pos: [...]})",
                },
                "purchase_orders": {
                    "type": ["array", "object"],
                    "description": "Alias for pos: optional list of purchase order dicts or wrapper dict",
                },
                "creep_alert_bps": {
                    "type": "integer",
                    "default": 300,
                    "description": "Unit cost-creep alert threshold in basis points (>= 0)",
                },
                "otif_floor_pct": {
                    "type": "number",
                    "default": 90.0,
                    "description": "Minimum acceptable supplier OTIF SLA floor % (0 <= pct <= 100)",
                },
                "defect_ceiling_pct": {
                    "type": "number",
                    "default": 2.0,
                    "description": "Maximum acceptable supplier defect rate ceiling % (0 <= pct <= 100)",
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
    "shipping_audit": {
        "description": "Audit parcel carrier invoices (UPS, FedEx, USPS, DHL) for Guaranteed Service Refund (GSR) late deliveries, duplicate billed tracking lines, erroneous accessorial surcharges, exact ROUND_CEILING dimensional-weight (DIM) traps (ceil(L*W*H/dim_divisor)), and rate-shopping overpays, asserting non-double-counted recovery bounds (claimable_refund + optimization_savings <= billed) and exact 0c integer-cent conservation (shipping_conservation_verified) with ready-to-file carrier claim tickets and verbatim [ship:row] citations.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "demo": {"type": "boolean", "default": True},
                "seed": {"type": "integer", "default": 42},
                "shipments": {
                    "type": ["array", "object"],
                    "description": "Optional list of parcel shipment dicts ([{shipment_id?, tracking_number?, carrier, service?, actual_weight_lbs, length_in, width_in, height_in, billed_usd, is_guaranteed_service?, delivered_late_minutes?, is_duplicate_charge?, disputed_surcharge_usd?, rightsized_cost_usd?, optimal_alt_carrier?, optimal_alt_cost_usd?, citation?}]) or wrapper dict ({shop?, shipments: [...]})",
                },
                "invoices": {
                    "type": ["array", "object"],
                    "description": "Alias for shipments: optional list of parcel shipment/invoice dicts or wrapper dict",
                },
                "dim_divisor": {
                    "type": "integer",
                    "default": 139,
                    "description": "Carrier DIM-weight divisor (positive integer, default 139)",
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
    "OPS_TOOLS",
    "OPS_TOOL_SCHEMAS",
    "tool_ad_roas",
    "tool_cohort_ltv",
    "tool_dead_stock",
    "tool_fee_audit",
    "tool_landed_cost",
    "tool_margin_sentinel",
    "tool_notify_payload",
    "tool_pricing_optimizer",
    "tool_promo_audit",
    "tool_rebalance",
    "tool_shipping_audit",
    "tool_suppliers",
]
