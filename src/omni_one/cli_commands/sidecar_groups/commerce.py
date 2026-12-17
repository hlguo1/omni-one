"""Commerce & storefront operations CLI sidecar commands (`digest`, `sentinel`, `notify`, `fee-audit`, `cohorts`, `pricing`, `landed-cost`, `dead-stock`, `ad-roas`, `rebalance`, `promo-audit`, `suppliers`, `shipping-audit`)."""
from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Optional, Any

import typer

from omni_one.cli_commands.common import (
    _load_close_and_proof,
    _load_or_demo_close,
    _resolve_folder,
    _seller_mods,
    console,
)
from omni_one.cli_commands.sidecar_groups.common import (
    _load_records_file,
    _normalize_bool_csv_cell,
)


def digest(
    close_dir: Optional[str ] = typer.Option(None, "--close-dir", help="Existing close bundle directory"),
    folder: Optional[str ] = typer.Option(None, "--folder", help="Shop folder to close and render"),
    demo: bool = typer.Option(False, "--demo", help="Render Morning Brief from deterministic demo close"),
    seed: int = typer.Option(42, "--seed"),
    shop: str = typer.Option("our shop", "--shop"),
    locale: str = typer.Option("en", "--locale"),
    sales_tax: float = typer.Option(0.0, "--sales-tax", help="Sales tax escrow rate % (0..25)"),
    income_tax: float = typer.Option(25.0, "--income-tax", help="Income tax reserve rate % (0..60)"),
    cash_on_hand: Optional[float ] = typer.Option(None, "--cash-on-hand", help="Current bank cash balance (USD)"),
    out: str = typer.Option("./morning_brief.html", "--out", help="Output HTML file path"),
):
    """DIGEST: render a zero-CDN, print-ready Morning Brief HTML with inline SVG charts & Tax Vault."""
    from omni_one.infra.store import atomic_write_text
    from omni_one.packs.action_checklist import ActionChecklist
    from omni_one.packs.digest_html import render_morning_brief_html
    from omni_one.packs.tax_cash_reserve import compute_tax_cash_reserve

    proof_obj: Optional[dict[str, Any] ] = None
    if close_dir:
        cdir = Path(close_dir).expanduser()
        c_file = cdir / "close.json"
        if not c_file.exists():
            console.print(f"[red]close.json not found in {cdir}[/red]")
            raise typer.Exit(2)
        c = json.loads(c_file.read_text(encoding="utf-8"))
        p_file = cdir / "proof.json"
        if p_file.exists():
            proof_obj = json.loads(p_file.read_text(encoding="utf-8"))
    else:
        c, proof_obj = _load_close_and_proof(
            folder=folder,
            demo=demo,
            seed=seed,
            shop=shop,
            locale=locale,
        )

    shop_name = str(c.get("shop") or shop)
    tax_res = compute_tax_cash_reserve(
        c,
        sales_tax_rate_pct=sales_tax,
        income_tax_rate_pct=income_tax,
        cash_on_hand_usd=cash_on_hand,
    )
    ck = ActionChecklist().list_items(shop_name)
    html_str = render_morning_brief_html(
        c,
        tax_reserve=tax_res,
        checklist=ck if ck.get("items") else None,
        proof=proof_obj,
    )
    out_path = atomic_write_text(Path(out).expanduser(), html_str)
    console.print(
        f"[bold green]MORNING BRIEF[/bold green] {shop_name} · {c.get('headline', '')}\n"
        f"  Safe to Spend: ${tax_res['safe_to_spend_from_period_usd']:.2f} · "
        f"Tax Vault: ${tax_res['total_tax_reserve_usd']:.2f} ({tax_res['status']}) · "
        f"{len(html_str.encode('utf-8'))} bytes -> {out_path}"
    )


def sentinel_command(
    shop: str = typer.Option("our shop", "--shop", help="Shop display name"),
    demo: bool = typer.Option(False, "--demo", help="Analyze deterministic VCP-chained demo close series"),
    days: int = typer.Option(14, "--days", help="Number of demo days to generate when using --demo"),
    seed: int = typer.Option(42, "--seed", help="Deterministic seed for demo series"),
    no_drift: bool = typer.Option(
        False, "--no-drift", help="Disable injected late-period fee/COGS drift in demo series"
    ),
    series_json: Optional[str ] = typer.Option(
        None, "--series-json", help="Path to JSON file containing a list of close/history dicts"
    ),
    markdown: bool = typer.Option(False, "--markdown", help="Render GFM Markdown report"),
    json_out: bool = typer.Option(False, "--json", help="Emit machine-readable JSON"),
) -> None:
    """SENTINEL: longitudinal MAD/IQR/OLS margin-drift early warning & VCP chain audit ($0)."""
    from omni_one.packs.close_memory import CloseMemory
    from omni_one.packs.margin_sentinel import (
        analyze_margin_sentinel,
        make_demo_sentinel_series,
        render_sentinel_markdown,
        render_sentinel_terminal,
    )

    if days < 1:
        console.print("[red]--days must be >= 1[/red]")
        raise typer.Exit(code=1)

    series: list[dict[str, Any]]
    if series_json:
        sp = Path(series_json).expanduser()
        if not sp.exists() or not sp.is_file():
            console.print(f"[red]Series JSON file not found: {sp}[/red]")
            raise typer.Exit(code=1)
        try:
            raw_obj = json.loads(sp.read_text(encoding="utf-8"))
        except Exception as exc:
            console.print(f"[red]Invalid series JSON {sp}: {exc}[/red]")
            raise typer.Exit(code=1) from exc
        if isinstance(raw_obj, dict) and isinstance(raw_obj.get("series"), list):
            raw_list = raw_obj["series"]
        elif isinstance(raw_obj, list):
            raw_list = raw_obj
        else:
            console.print(f"[red]Series JSON must be a list of close/history objects: {sp}[/red]")
            raise typer.Exit(code=1)
        if not all(isinstance(item, dict) for item in raw_list):
            console.print(f"[red]Every entry in series JSON must be an object: {sp}[/red]")
            raise typer.Exit(code=1)
        series = raw_list
    elif demo:
        series = make_demo_sentinel_series(
            seed=seed,
            days=days,
            shop=shop,
            inject_drift=not no_drift,
        )
    else:
        series = list(CloseMemory().get_history(shop=shop, limit=60).get("series") or [])

    report = analyze_margin_sentinel(series, shop=shop)
    if json_out:
        typer.echo(json.dumps(report, indent=2, sort_keys=True, default=str))
    elif markdown:
        typer.echo(render_sentinel_markdown(report), nl=False)
    else:
        typer.echo(render_sentinel_terminal(report), nl=False)


def notify_command(
    folder: Optional[str ] = typer.Option(None, "--folder", help="Seller data folder"),
    demo: bool = typer.Option(False, "--demo", help="Build notification from deterministic golden demo shop"),
    seed: int = typer.Option(42, "--seed", help="Demo seed"),
    shop: str = typer.Option("our shop", "--shop", help="Shop display name"),
    channel: str = typer.Option(
        "slack", "--channel", help="Notification channel: slack|discord|teams|email"
    ),
    tax_rate: float = typer.Option(25.0, "--tax-rate", help="Estimated income tax reserve % (default 25.0)"),
    include_sentinel: bool = typer.Option(
        False, "--include-sentinel", help="Attach Margin Sentinel early-warning alerts"
    ),
    out: Optional[str ] = typer.Option(None, "--out", help="Optional output file path"),
    html_only: bool = typer.Option(
        False, "--html-only", help="For --channel email, emit raw inline-CSS HTML instead of JSON"
    ),
) -> None:
    """NOTIFY: format a Daily Close into Slack, Discord, MS Teams, or Email payloads ($0, offline)."""
    from omni_one.infra.store import atomic_write_text
    from omni_one.packs.close_memory import CloseMemory
    from omni_one.packs.margin_sentinel import (
        analyze_margin_sentinel,
        make_demo_sentinel_series,
    )
    from omni_one.packs.notify_formats import SUPPORTED_CHANNELS, build_notification_payload
    from omni_one.packs.tax_cash_reserve import compute_tax_cash_reserve

    norm_channel = (channel or "").strip().lower()
    if norm_channel not in SUPPORTED_CHANNELS:
        supported = ", ".join(SUPPORTED_CHANNELS)
        console.print(
            f"[red]Unsupported notification channel {channel!r}. Supported channels: {supported}[/red]"
        )
        raise typer.Exit(code=1)

    if html_only and norm_channel != "email":
        console.print("[red]--html-only is only supported with --channel email[/red]")
        raise typer.Exit(code=1)

    c, fp = _load_close_and_proof(folder=folder, demo=demo, seed=seed, shop=shop)

    tax_res = compute_tax_cash_reserve(c, income_tax_rate_pct=tax_rate)

    sentinel_report: Optional[dict[str, Any] ] = None
    if include_sentinel:
        if folder and not demo:
            hist_series = list(CloseMemory().get_history(shop=shop, limit=60).get("series") or [])
            sentinel_report = analyze_margin_sentinel(hist_series or [c], shop=shop)
        else:
            sentinel_report = analyze_margin_sentinel(
                make_demo_sentinel_series(seed=seed, days=14, shop=shop, inject_drift=True),
                shop=shop,
            )

    try:
        payload = build_notification_payload(
            c,
            channel=norm_channel,
            tax_reserve=tax_res,
            proof=fp,
            sentinel=sentinel_report,
            shop=shop,
        )
    except ValueError as exc:
        console.print(f"[red]{exc}[/red]")
        raise typer.Exit(code=1) from exc

    rendered = (
        str(payload.get("html_body") or "")
        if html_only
        else json.dumps(payload, indent=2, default=str) + "\n"
    )
    if out:
        out_path = atomic_write_text(Path(out).expanduser(), rendered)
        console.print(f"[green]wrote {norm_channel} notification payload -> {out_path}[/green]")
        return
    typer.echo(rendered, nl=False)


def fee_audit_command(
    folder: Optional[str ] = typer.Option(None, "--folder", help="Seller data folder with order/payout CSVs"),
    demo: bool = typer.Option(False, "--demo", help="Audit deterministic multi-channel demo fee stream"),
    seed: int = typer.Option(42, "--seed", help="Deterministic demo seed"),
    shop: str = typer.Option("our shop", "--shop", help="Shop display name"),
    period_days: int = typer.Option(
        1, "--period-days", help="Period length in days for 30-day and annual recovery projections"
    ),
    tolerance_usd: float = typer.Option(
        0.05, "--tolerance-usd", help="Minimum USD overcharge tolerance per order"
    ),
    tolerance_bps: int = typer.Option(
        25, "--tolerance-bps", help="Minimum excess basis-points tolerance"
    ),
    tickets: bool = typer.Option(False, "--tickets", help="Print copy-paste platform dispute tickets"),
    markdown: bool = typer.Option(False, "--markdown", help="Render GFM Markdown report"),
    json_out: bool = typer.Option(False, "--json", help="Emit machine-readable JSON"),
) -> None:
    """FEE-AUDIT: 8-platform exact Decimal marketplace fee overcharge audit & dispute ticket generator ($0)."""
    from omni_one.packs.fee_auditor import (
        audit_marketplace_fees,
        make_demo_fee_audit_events,
        render_fee_audit_markdown,
        render_fee_audit_terminal,
    )

    if period_days < 1:
        console.print("[red]--period-days must be >= 1[/red]")
        raise typer.Exit(code=1)
    if tolerance_usd < 0:
        console.print("[red]--tolerance-usd must be >= 0[/red]")
        raise typer.Exit(code=1)
    if tolerance_bps < 0:
        console.print("[red]--tolerance-bps must be >= 0[/red]")
        raise typer.Exit(code=1)

    if folder and not demo:
        ingest, _, _ = _seller_mods()
        p = _resolve_folder(folder, False, seed)
        events, _ = ingest(p)
    else:
        events = make_demo_fee_audit_events(seed=seed, shop=shop)

    report = audit_marketplace_fees(
        events,
        tolerance_usd=tolerance_usd,
        tolerance_bps=tolerance_bps,
        period_days=period_days,
        shop=shop,
    )

    if json_out:
        typer.echo(json.dumps(report, indent=2, sort_keys=True, default=str))
    elif tickets:
        dispute_tickets = report.get("dispute_tickets") or {}
        if not dispute_tickets:
            typer.echo("No dispute tickets generated (no fee overcharges above tolerance).")
            return
        blocks = [
            f"=== {ch.upper()} DISPUTE TICKET ===\n{dispute_tickets[ch]}"
            for ch in sorted(dispute_tickets.keys())
        ]
        typer.echo("\n\n".join(blocks))
    elif markdown:
        typer.echo(render_fee_audit_markdown(report), nl=False)
    else:
        typer.echo(render_fee_audit_terminal(report), nl=False)


def cohorts_command(
    folder: Optional[str ] = typer.Option(
        None, "--folder", help="Seller data folder with order CSVs"
    ),
    demo: bool = typer.Option(
        False, "--demo", help="Run built-in 4-month multi-channel demo cohort stream"
    ),
    seed: int = typer.Option(42, "--seed", help="Deterministic demo seed"),
    shop: str = typer.Option("our shop", "--shop", help="Shop display name"),
    cac: float = typer.Option(
        18.0, "--cac", help="Customer Acquisition Cost (USD) for LTV:CAC & payback"
    ),
    cogs_fallback_pct: float = typer.Option(
        30.0,
        "--cogs-fallback-pct",
        help="Fallback COGS % of GMV when order rows omit unit cost (0..100)",
    ),
    markdown: bool = typer.Option(False, "--markdown", help="Render GFM Markdown report"),
    json_out: bool = typer.Option(False, "--json", help="Emit machine-readable JSON"),
) -> None:
    """COHORTS: privacy-safe (zero-PII) customer cohort retention, RFM segmentation & LTV:CAC engine ($0)."""
    from omni_one.packs.cohort_ltv import (
        analyze_customer_cohorts,
        make_demo_cohort_events,
        render_cohort_markdown,
        render_cohort_terminal,
    )

    if not math.isfinite(cac) or cac < 0:
        console.print("[red]--cac must be a finite number >= 0[/red]")
        raise typer.Exit(code=1)
    if not math.isfinite(cogs_fallback_pct) or not (0.0 <= cogs_fallback_pct <= 100.0):
        console.print("[red]--cogs-fallback-pct must be between 0 and 100[/red]")
        raise typer.Exit(code=1)

    if folder and not demo:
        ingest, _, _ = _seller_mods()
        p = _resolve_folder(folder, False, seed)
        events, _ = ingest(p)
    else:
        events = make_demo_cohort_events(seed=seed, shop=shop)

    report = analyze_customer_cohorts(
        events,
        cac_usd=cac,
        cogs_fallback_pct=cogs_fallback_pct,
        shop=shop,
    )

    if json_out:
        typer.echo(json.dumps(report, indent=2, sort_keys=True, default=str))
    elif markdown:
        typer.echo(render_cohort_markdown(report), nl=False)
    else:
        typer.echo(render_cohort_terminal(report), nl=False)


def pricing_command(
    folder: Optional[str ] = typer.Option(
        None, "--folder", help="Seller data folder to optimize SKU pricing for"
    ),
    demo: bool = typer.Option(
        False, "--demo", help="Optimize SKU pricing on deterministic golden demo shop"
    ),
    seed: int = typer.Option(42, "--seed", help="Deterministic demo seed"),
    shop: str = typer.Option("our shop", "--shop", help="Shop display name"),
    target_margin: float = typer.Option(
        55.0, "--target-margin", help="Target net contribution margin % (0..95)"
    ),
    min_floor: float = typer.Option(
        25.0, "--min-floor", help="Minimum contribution margin floor % (0..95)"
    ),
    elasticity: float = typer.Option(
        -1.35, "--elasticity", help="Default constant price elasticity of demand (< -1.0)"
    ),
    bundle2_discount: float = typer.Option(
        8.0, "--bundle2-discount", help="2-pack shipping-amortized bundle discount % (0..90)"
    ),
    bundle3_discount: float = typer.Option(
        12.0, "--bundle3-discount", help="3-pack shipping-amortized bundle discount % (0..90)"
    ),
    markdown: bool = typer.Option(False, "--markdown", help="Render GFM Markdown report"),
    json_out: bool = typer.Option(False, "--json", help="Emit machine-readable JSON"),
) -> None:
    """PRICING: exact-Decimal SKU break-even floors, elasticity charm prices & 2-pack/3-pack bundle lifts ($0)."""
    from omni_one.packs.pricing_optimizer import (
        optimize_sku_pricing,
        render_pricing_markdown,
        render_pricing_terminal,
    )

    c = _load_or_demo_close(folder=folder, demo=demo, seed=seed, shop=shop)
    try:
        report = optimize_sku_pricing(
            c,
            target_margin_pct=target_margin,
            min_margin_floor_pct=min_floor,
            default_elasticity=elasticity,
            bundle_2pack_discount_pct=bundle2_discount,
            bundle_3pack_discount_pct=bundle3_discount,
            shop=shop,
        )
    except ValueError as exc:
        console.print(f"[red]{exc}[/red]")
        raise typer.Exit(code=1) from exc

    if json_out:
        typer.echo(json.dumps(report, indent=2, sort_keys=True, default=str))
    elif markdown:
        typer.echo(render_pricing_markdown(report), nl=False)
    else:
        typer.echo(render_pricing_terminal(report), nl=False)


def landed_cost_command(
    demo: bool = typer.Option(
        True,
        "--demo/--no-demo",
        help="Compute landed costs on built-in 4-SKU import shipment demo",
    ),
    seed: int = typer.Option(42, "--seed", help="Deterministic demo seed"),
    shop: str = typer.Option("our shop", "--shop", help="Shop display name"),
    basis: str = typer.Option(
        "value", "--basis", help="Allocation basis: value|weight|units|volume"
    ),
    freight: Optional[float ] = typer.Option(
        None, "--freight", help="Inbound freight cost in USD (overrides demo $420)"
    ),
    brokerage: Optional[float ] = typer.Option(
        None, "--brokerage", help="Customs brokerage fee in USD (overrides demo $145)"
    ),
    insurance: Optional[float ] = typer.Option(
        None, "--insurance", help="Marine/transit insurance in USD (overrides demo $65)"
    ),
    target_margin: float = typer.Option(
        50.0, "--target-margin", help="Target landed margin % to defend (0..90)"
    ),
    fee_rate: float = typer.Option(
        8.5, "--fee-rate", help="Marketplace/payment fee rate % (0..50)"
    ),
    markdown: bool = typer.Option(False, "--markdown", help="Render GFM Markdown report"),
    json_out: bool = typer.Option(False, "--json", help="Emit machine-readable JSON"),
) -> None:
    """LANDED-COST: Hamilton exact-cent shipment cost allocation, margin illusion & tariff stress shield ($0)."""
    from omni_one.packs.landed_cost import (
        compute_landed_costs,
        make_demo_landed_shipment,
        render_landed_cost_markdown,
        render_landed_cost_terminal,
    )

    try:
        if not demo:
            raise ValueError(
                "Pass --demo to run the built-in shipment demo (or use REST API / MCP for custom item lists)."
            )
        shipment = make_demo_landed_shipment(seed=seed, shop=shop)
        shipment["allocation_basis"] = basis
        if freight is not None:
            shipment["freight_usd"] = freight
        if brokerage is not None:
            shipment["brokerage_usd"] = brokerage
        if insurance is not None:
            shipment["insurance_usd"] = insurance
        shipment["target_margin_pct"] = target_margin
        shipment["fee_rate_pct"] = fee_rate
        report = compute_landed_costs(**shipment)
    except ValueError as exc:
        console.print(f"[red]{exc}[/red]")
        raise typer.Exit(code=1) from exc

    if json_out:
        typer.echo(json.dumps(report, indent=2, sort_keys=True, default=str))
    elif markdown:
        typer.echo(render_landed_cost_markdown(report), nl=False)
    else:
        typer.echo(render_landed_cost_terminal(report), nl=False)


def dead_stock_command(
    folder: Optional[str ] = typer.Option(
        None, "--folder", help="Seller data folder to audit inventory dead stock for"
    ),
    demo: bool = typer.Option(
        False, "--demo", help="Audit built-in 6-SKU demo inventory spanning all 5 aging buckets"
    ),
    seed: int = typer.Option(42, "--seed", help="Deterministic demo seed"),
    shop: str = typer.Option("our shop", "--shop", help="Shop display name"),
    carrying_pct: float = typer.Option(
        2.0, "--carrying-pct", help="Monthly inventory carrying cost % (0..25)"
    ),
    fee_rate: float = typer.Option(
        8.5, "--fee-rate", help="Marketplace/payment fee rate % (0..50)"
    ),
    shipping: float = typer.Option(
        4.50, "--shipping", help="Outbound shipping cost per unit in USD (>= 0)"
    ),
    horizon_months: int = typer.Option(
        6, "--horizon-months", help="Liquidation & carrying-cost horizon in months (1..36)"
    ),
    markdown: bool = typer.Option(False, "--markdown", help="Render GFM Markdown report"),
    json_out: bool = typer.Option(False, "--json", help="Emit machine-readable JSON"),
) -> None:
    """DEAD-STOCK: inventory aging, trapped working capital, carrying bleed & markdown liquidation ladder ($0)."""
    from omni_one.packs.dead_stock import (
        analyze_dead_stock,
        make_demo_dead_stock_items,
        render_dead_stock_markdown,
        render_dead_stock_terminal,
    )

    try:
        data: list[dict[str, Any]] | dict[str, Any]
        if folder and not demo:
            data = _load_or_demo_close(folder=folder, demo=False, seed=seed, shop=shop)
        else:
            data = make_demo_dead_stock_items(seed=seed, shop=shop)
        report = analyze_dead_stock(
            data,
            monthly_carrying_cost_pct=carrying_pct,
            fee_rate_pct=fee_rate,
            shipping_per_unit_usd=shipping,
            holding_horizon_months=horizon_months,
            shop=shop,
        )
    except ValueError as exc:
        console.print(f"[red]{exc}[/red]")
        raise typer.Exit(code=1) from exc

    if json_out:
        typer.echo(json.dumps(report, indent=2, sort_keys=True, default=str))
    elif markdown:
        typer.echo(render_dead_stock_markdown(report), nl=False)
    else:
        typer.echo(render_dead_stock_terminal(report), nl=False)


def ad_roas_command(
    demo: bool = typer.Option(
        True,
        "--demo/--no-demo",
        help="Analyze built-in 6-campaign multi-channel ad-spend demo spanning all 4 POAS verdicts",
    ),
    seed: int = typer.Option(42, "--seed", help="Deterministic demo seed"),
    shop: str = typer.Option("our shop", "--shop", help="Shop display name"),
    margin_pct: Optional[float ] = typer.Option(
        None,
        "--margin-pct",
        help="Explicit contribution margin % (0 < m <= 100; defaults to 55.0%)",
    ),
    target_profit_pct: float = typer.Option(
        15.0,
        "--target-profit-pct",
        help="Target net profit margin % after ad spend (0 <= t < margin)",
    ),
    period_days: int = typer.Option(
        7,
        "--period-days",
        help="Campaign measurement window in days (>= 1)",
    ),
    markdown: bool = typer.Option(False, "--markdown", help="Render GFM Markdown report"),
    json_out: bool = typer.Option(False, "--json", help="Emit machine-readable JSON"),
) -> None:
    """AD-ROAS: multi-channel POAS, break-even ROAS & zero-sum Hamilton stop-loss budget reallocator ($0)."""
    from omni_one.packs.ad_roas import (
        analyze_ad_roas,
        make_demo_ad_campaigns,
        render_ad_roas_markdown,
        render_ad_roas_terminal,
    )

    try:
        if not demo:
            raise ValueError(
                "Pass --demo to run the built-in multi-channel ad-spend demo "
                "(or use REST API / MCP / Python SDK for custom campaign lists)."
            )
        campaigns = make_demo_ad_campaigns(seed=seed, shop=shop)
        report = analyze_ad_roas(
            campaigns,
            contribution_margin_pct=margin_pct,
            target_profit_margin_pct=target_profit_pct,
            period_days=period_days,
            shop=shop,
        )
    except ValueError as exc:
        console.print(f"[red]{exc}[/red]")
        raise typer.Exit(code=1) from exc

    if json_out:
        typer.echo(json.dumps(report, indent=2, sort_keys=True, default=str))
    elif markdown:
        typer.echo(render_ad_roas_markdown(report), nl=False)
    else:
        typer.echo(render_ad_roas_terminal(report), nl=False)


def rebalance_command(
    demo: bool = typer.Option(
        True,
        "--demo/--no-demo",
        help="Plan transfers for built-in 4-warehouse x 4-SKU demo network",
    ),
    seed: int = typer.Option(42, "--seed", help="Deterministic demo seed"),
    file: Optional[str ] = typer.Option(
        None,
        "--file",
        help='Path to JSON file ({"nodes": [...], "lanes": [...]} or node-SKU list) or CSV',
    ),
    service_level: float = typer.Option(
        0.95,
        "--service-level",
        help="Target cycle service level for statistical safety stock (e.g. 0.90, 0.95, 0.98, 0.99)",
    ),
    target_days: int = typer.Option(
        30,
        "--target-days",
        help="Target post-transfer days of cover for deficit nodes (>= 1)",
    ),
    min_donor_days: int = typer.Option(
        35,
        "--min-donor-days",
        help="Minimum days of cover a donor node must retain (>= target-days)",
    ),
    default_lane_cost: float = typer.Option(
        2.50,
        "--default-lane-cost",
        help="Fallback per-unit transfer cost in USD when no explicit lane is defined (>= 0)",
    ),
    shop: str = typer.Option("our shop", "--shop", help="Shop display name"),
    markdown: bool = typer.Option(False, "--markdown", help="Render GFM Markdown report"),
    json_out: bool = typer.Option(False, "--json", help="Emit machine-readable JSON"),
) -> None:
    """REBALANCE: multi-warehouse statistical safety stock & positive-ROI inventory transfer planner ($0)."""
    from omni_one.packs.warehouse_rebalancer import (
        make_demo_warehouse_network,
        plan_warehouse_rebalance,
        render_rebalance_markdown,
        render_rebalance_terminal,
    )

    try:
        network_data: list[dict[str, Any]] | dict[str, Any]
        if file:
            network_data = _load_records_file(file, kind="Warehouse network")
        elif demo:
            network_data = make_demo_warehouse_network(seed=seed, shop=shop)
        else:
            raise ValueError(
                "Pass --demo or --file PATH to plan multi-warehouse inventory rebalancing."
            )
        report = plan_warehouse_rebalance(
            network_data,
            service_level=service_level,
            target_cover_days=target_days,
            min_donor_cover_days=min_donor_days,
            default_lane_cost_usd=default_lane_cost,
            shop=shop,
        )
    except (OSError, ValueError) as exc:
        console.print(f"[red]{exc}[/red]")
        raise typer.Exit(code=1) from exc

    if json_out:
        typer.echo(json.dumps(report, indent=2, sort_keys=True, default=str))
    elif markdown:
        typer.echo(render_rebalance_markdown(report), nl=False)
    else:
        typer.echo(render_rebalance_terminal(report), nl=False)


def _normalize_promo_csv_rows(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Coerce standard CSV string booleans in `is_restricted` while rejecting invalid strings."""
    normalized: list[dict[str, Any]] = []
    for row in rows:
        item = dict(row)
        raw_restr = item.get("is_restricted")
        if isinstance(raw_restr, str):
            low = raw_restr.strip().lower()
            if low in {"true", "1", "yes", "y"}:
                item["is_restricted"] = True
            elif low in {"false", "0", "no", "n"}:
                item["is_restricted"] = False
        normalized.append(item)
    return normalized


def promo_audit_command(
    demo: bool = typer.Option(
        True,
        "--demo/--no-demo",
        help="Audit built-in 19-order Q4 DTC promo & discount-stacking demo stream",
    ),
    seed: int = typer.Option(42, "--seed", help="Deterministic demo seed"),
    file: Optional[str ] = typer.Option(
        None,
        "--file",
        help='Path to JSON file ({"orders": [...]} or order list) or CSV',
    ),
    max_cap: float = typer.Option(
        25.0,
        "--max-cap",
        help="Maximum allowed effective discount cap % of gross price (0..100)",
    ),
    min_margin: float = typer.Option(
        15.0,
        "--min-margin",
        help="Minimum post-discount net margin floor % (0..100)",
    ),
    leak_threshold: int = typer.Option(
        5,
        "--leak-threshold",
        help="Minimum redemptions to flag a restricted code as leaked (>= 1)",
    ),
    period_days: int = typer.Option(
        7,
        "--period-days",
        help="Audit window in days for 30-day savings projection (>= 1)",
    ),
    shop: str = typer.Option("our shop", "--shop", help="Shop display name"),
    markdown: bool = typer.Option(False, "--markdown", help="Render GFM Markdown report"),
    json_out: bool = typer.Option(False, "--json", help="Emit machine-readable JSON"),
) -> None:
    """PROMO-AUDIT: promo code, leaked coupon & discount-stacking margin-erosion auditor ($0)."""
    from omni_one.packs.promo_auditor import (
        audit_promo_margins,
        make_demo_promo_orders,
        render_promo_markdown,
        render_promo_terminal,
    )

    try:
        orders_data: list[dict[str, Any]] | dict[str, Any]
        if file:
            loaded = _load_records_file(file, kind="Promo orders")
            if isinstance(loaded, list) and Path(file).expanduser().suffix.lower() == ".csv":
                orders_data = _normalize_promo_csv_rows(loaded)
            else:
                orders_data = loaded
        elif demo:
            orders_data = make_demo_promo_orders(seed=seed, shop=shop)
        else:
            raise ValueError(
                "Pass --demo or --file PATH to audit promo codes and discount stacking."
            )
        report = audit_promo_margins(
            orders_data,
            max_discount_cap_pct=max_cap,
            min_margin_floor_pct=min_margin,
            leak_usage_threshold=leak_threshold,
            period_days=period_days,
            shop=shop,
        )
    except (OSError, ValueError) as exc:
        console.print(f"[red]{exc}[/red]")
        raise typer.Exit(code=1) from exc

    if json_out:
        typer.echo(json.dumps(report, indent=2, sort_keys=True, default=str))
    elif markdown:
        typer.echo(render_promo_markdown(report), nl=False)
    else:
        typer.echo(render_promo_terminal(report), nl=False)


def _normalize_supplier_csv_rows(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Fill blank optional `defect_qty` cells from CSV imports with `0` without masking invalid values."""
    normalized: list[dict[str, Any]] = []
    for row in rows:
        item = dict(row)
        if "defect_qty" in item and item["defect_qty"] is None:
            item["defect_qty"] = 0
        normalized.append(item)
    return normalized


def suppliers_command(
    demo: bool = typer.Option(
        True,
        "--demo/--no-demo",
        help="Audit built-in 14-PO, 4-supplier OTIF scorecard & unit cost-creep demo",
    ),
    seed: int = typer.Option(42, "--seed", help="Deterministic demo seed"),
    file: Optional[str ] = typer.Option(
        None,
        "--file",
        help='Path to JSON file ({"pos": [...]} or PO list) or CSV of purchase orders',
    ),
    creep_bps: int = typer.Option(
        300,
        "--creep-bps",
        help="Unit cost-creep alert threshold in basis points (>= 0)",
    ),
    otif_floor: float = typer.Option(
        90.0,
        "--otif-floor",
        help="Minimum supplier OTIF SLA floor % (0..100)",
    ),
    defect_ceiling: float = typer.Option(
        2.0,
        "--defect-ceiling",
        help="Maximum supplier defect rate ceiling % (0..100)",
    ),
    shop: str = typer.Option("our shop", "--shop", help="Shop display name"),
    markdown: bool = typer.Option(False, "--markdown", help="Render GFM Markdown report"),
    json_out: bool = typer.Option(False, "--json", help="Emit machine-readable JSON"),
) -> None:
    """SUPPLIERS: 100-pt OTIF supplier scorecard, defect loss & unit cost-creep auditor ($0)."""
    from omni_one.packs.supplier_scorecard import (
        audit_supplier_scorecards,
        make_demo_supplier_pos,
        render_supplier_markdown,
        render_supplier_terminal,
    )

    try:
        pos_data: list[dict[str, Any]] | dict[str, Any]
        if file:
            loaded = _load_records_file(file, kind="Supplier purchase orders")
            if isinstance(loaded, list) and Path(file).expanduser().suffix.lower() == ".csv":
                pos_data = _normalize_supplier_csv_rows(loaded)
            else:
                pos_data = loaded
        elif demo:
            pos_data = make_demo_supplier_pos(seed=seed, shop=shop)
        else:
            raise ValueError(
                "Pass --demo or --file PATH to audit supplier OTIF scorecards and cost creep."
            )
        report = audit_supplier_scorecards(
            pos_data,
            creep_alert_bps=creep_bps,
            otif_floor_pct=otif_floor,
            defect_ceiling_pct=defect_ceiling,
            shop=shop,
        )
    except (OSError, ValueError) as exc:
        console.print(f"[red]{exc}[/red]")
        raise typer.Exit(code=1) from exc

    if json_out:
        typer.echo(json.dumps(report, indent=2, sort_keys=True, default=str))
    elif markdown:
        typer.echo(render_supplier_markdown(report), nl=False)
    else:
        typer.echo(render_supplier_terminal(report), nl=False)


def _normalize_shipping_csv_rows(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Convert CSV string flags (`is_guaranteed_service`, `is_duplicate_charge`) to booleans cleanly."""
    normalized: list[dict[str, Any]] = []
    for row in rows:
        item = dict(row)
        for flag_key in ("is_guaranteed_service", "is_duplicate_charge"):
            if flag_key in item and item[flag_key] is not None:
                item[flag_key] = _normalize_bool_csv_cell(item[flag_key])
        normalized.append(item)
    return normalized


def shipping_audit_command(
    demo: bool = typer.Option(
        True,
        "--demo/--no-demo",
        help="Audit built-in 16-shipment, 4-carrier (UPS/FedEx/USPS/DHL) DIM & GSR demo",
    ),
    seed: int = typer.Option(42, "--seed", help="Deterministic demo seed"),
    file: Optional[str ] = typer.Option(
        None,
        "--file",
        help='Path to JSON file ({"shipments": [...]} or shipment list) or CSV of parcel invoices',
    ),
    dim_divisor: int = typer.Option(
        139,
        "--dim-divisor",
        help="Carrier DIM-weight divisor (integer > 0, default 139)",
    ),
    shop: str = typer.Option("our shop", "--shop", help="Shop display name"),
    markdown: bool = typer.Option(False, "--markdown", help="Render GFM Markdown report"),
    json_out: bool = typer.Option(False, "--json", help="Emit machine-readable JSON"),
) -> None:
    """SHIPPING-AUDIT: parcel carrier DIM-weight, GSR late-delivery, duplicate & rate-shop auditor ($0)."""
    from omni_one.packs.shipping_auditor import (
        audit_shipping_invoices,
        make_demo_shipping_invoices,
        render_shipping_markdown,
        render_shipping_terminal,
    )

    try:
        ship_data: list[dict[str, Any]] | dict[str, Any]
        if file:
            loaded = _load_records_file(file, kind="Shipping invoices")
            if isinstance(loaded, list) and Path(file).expanduser().suffix.lower() == ".csv":
                ship_data = _normalize_shipping_csv_rows(loaded)
            else:
                ship_data = loaded
        elif demo:
            ship_data = make_demo_shipping_invoices(seed=seed, shop=shop)
        else:
            raise ValueError(
                "Pass --demo or --file PATH to audit parcel carrier shipping invoices."
            )
        report = audit_shipping_invoices(
            ship_data,
            dim_divisor=dim_divisor,
            shop=shop,
        )
    except (OSError, ValueError) as exc:
        console.print(f"[red]{exc}[/red]")
        raise typer.Exit(code=1) from exc

    if json_out:
        typer.echo(json.dumps(report, indent=2, sort_keys=True, default=str))
    elif markdown:
        typer.echo(render_shipping_markdown(report), nl=False)
    else:
        typer.echo(render_shipping_terminal(report), nl=False)


def register_commerce_sidecars(app: typer.Typer) -> None:
    """Register commerce & storefront operational CLI commands onto `app`."""
    app.command()(digest)
    app.command(name="sentinel")(sentinel_command)
    app.command(name="notify")(notify_command)
    app.command(name="fee-audit")(fee_audit_command)
    app.command(name="cohorts")(cohorts_command)
    app.command(name="pricing")(pricing_command)
    app.command(name="landed-cost")(landed_cost_command)
    app.command(name="dead-stock")(dead_stock_command)
    app.command(name="ad-roas")(ad_roas_command)
    app.command(name="rebalance")(rebalance_command)
    app.command(name="promo-audit")(promo_audit_command)
    app.command(name="suppliers")(suppliers_command)
    app.command(name="shipping-audit")(shipping_audit_command)


__all__ = [
    "_normalize_promo_csv_rows",
    "_normalize_shipping_csv_rows",
    "_normalize_supplier_csv_rows",
    "ad_roas_command",
    "cohorts_command",
    "dead_stock_command",
    "digest",
    "fee_audit_command",
    "landed_cost_command",
    "notify_command",
    "pricing_command",
    "promo_audit_command",
    "rebalance_command",
    "register_commerce_sidecars",
    "sentinel_command",
    "shipping_audit_command",
    "suppliers_command",
]
