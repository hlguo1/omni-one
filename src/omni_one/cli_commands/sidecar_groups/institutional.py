"""Institutional corporate finance, GAAP compliance, board governance & DCF valuation CLI commands (v3.7-v4.1)."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Optional, Any

import typer

from omni_one.cli_commands.common import console
from omni_one.cli_commands.sidecar_groups.common import (
    _emit_formatted_cli_report,
    _load_json_object_file,
)


def cap_table_command(
    demo: bool = typer.Option(
        True,
        "--demo/--no-demo",
        help="Simulate built-in Series A cap table (2 YC Post-Money SAFEs, Bridge Note & Option Pool Shuffle)",
    ),
    input_file: Optional[str ] = typer.Option(
        None,
        "--input",
        "--file",
        help="Path to JSON file containing a cap_table_payload object",
    ),
    shop_name: str = typer.Option(
        "our shop",
        "--shop-name",
        "--shop",
        help="Company / shop display name",
    ),
    round_name: str = typer.Option(
        "Series A",
        "--round-name",
        help="Priced financing round name (default 'Series A')",
    ),
    pre_money: Optional[float ] = typer.Option(
        None,
        "--pre-money",
        help="Override pre-money valuation in USD (> 0)",
    ),
    new_money: Optional[float ] = typer.Option(
        None,
        "--new-money",
        help="Override new money invested in USD (>= 0)",
    ),
    pool_pct: Optional[float ] = typer.Option(
        None,
        "--pool-pct",
        help="Override target post-closing unallocated option pool % (0 <= pct < 100)",
    ),
    liq_multiple: Optional[float ] = typer.Option(
        None,
        "--liq-multiple",
        help="Override liquidation preference multiple (>= 0, e.g. 1.0, 2.0)",
    ),
    participating: Optional[bool ] = typer.Option(
        None,
        "--participating/--non-participating",
        help="Override participating preferred (double-dip) liquidation preference",
    ),
    exits: Optional[str ] = typer.Option(
        None,
        "--exits",
        help="Optional comma-separated exit valuations in USD (e.g. '8000000,20000000,50000000')",
    ),
    seed: int = typer.Option(42, "--seed", help="Deterministic demo seed"),
    json_out: bool = typer.Option(False, "--json", help="Emit machine-readable JSON"),
    markdown: bool = typer.Option(False, "--markdown", help="Render GFM Markdown report"),
    out: Optional[str ] = typer.Option(
        None,
        "--out",
        help="Optional output file path to write JSON, Markdown, or terminal report",
    ),
) -> None:
    """CAP-TABLE: startup cap table, SAFE/note dilution, option-pool shuffle & 0c exit waterfall ($0)."""
    from decimal import Decimal

    from omni_one.packs.cap_table import format_cap_table_markdown, simulate_cap_table
    from omni_one.sdk.renderers import _render_cap_table_terminal

    _ = seed
    try:
        exits_list: list[float | Optional[Decimal] ] = None
        if exits is not None:
            raw_tokens = [tok.strip() for tok in exits.split(",") if tok.strip()]
            if not raw_tokens:
                raise ValueError("--exits must contain at least one numeric valuation")
            exits_list = []
            for tok in raw_tokens:
                try:
                    exits_list.append(float(tok))
                except ValueError as exc:
                    raise ValueError(f"Invalid --exits value {tok!r}: expected number") from exc

        if input_file:
            payload = _load_json_object_file(input_file, kind="Cap table payload")
            report = simulate_cap_table(
                payload,
                demo=False,
                shop_name=shop_name,
                round_name=round_name,
                pre_money_valuation_usd=pre_money,
                new_money_usd=new_money,
                target_option_pool_pct=pool_pct,
                exit_valuations_usd=exits_list,
                liquidation_preference_multiple=liq_multiple,
                participating_preferred=participating,
            )
        elif demo:
            report = simulate_cap_table(
                None,
                demo=True,
                shop_name=shop_name,
                round_name=round_name,
                pre_money_valuation_usd=pre_money,
                new_money_usd=new_money,
                target_option_pool_pct=pool_pct,
                exit_valuations_usd=exits_list,
                liquidation_preference_multiple=liq_multiple,
                participating_preferred=participating,
            )
        else:
            raise ValueError(
                "Pass --demo or --input PATH to simulate a cap table, SAFE conversions & exit waterfall."
            )
    except (OSError, ValueError) as exc:
        console.print(f"[red]{exc}[/red]")
        raise typer.Exit(code=1) from exc

    _emit_formatted_cli_report(
        report,
        json_out=json_out,
        markdown=markdown,
        out=out,
        format_markdown_fn=format_cap_table_markdown,
        render_terminal_fn=_render_cap_table_terminal,
    )


def intercompany_command(
    demo: bool = typer.Option(
        True,
        "--demo/--no-demo",
        help="Consolidate built-in 3-entity holding group (US-OPCO USD, UK-SUBCO GBP, IP-HOLDCO USD)",
    ),
    input_file: Optional[str ] = typer.Option(
        None,
        "--input",
        "--file",
        help="Path to JSON file containing a consolidation_payload object",
    ),
    group_name: str = typer.Option(
        "Omni-One Holdings Inc.",
        "--group-name",
        help="Holding group display name",
    ),
    currency: str = typer.Option(
        "USD",
        "--currency",
        "--reporting-currency",
        help="Reporting currency ISO-4217 code (default 'USD')",
    ),
    period: str = typer.Option(
        "2026-Q4",
        "--period",
        help="Consolidation reporting period label (default '2026-Q4')",
    ),
    seed: int = typer.Option(42, "--seed", help="Deterministic demo seed"),
    json_out: bool = typer.Option(False, "--json", help="Emit machine-readable JSON"),
    markdown: bool = typer.Option(False, "--markdown", help="Render GFM Markdown report"),
    out: Optional[str ] = typer.Option(
        None,
        "--out",
        help="Optional output file path to write JSON, Markdown, or terminal report",
    ),
) -> None:
    """INTERCOMPANY: multi-entity ASC 830 FX translation, ASC 810 eliminations & 5-way 0c consolidation ($0)."""
    from omni_one.packs.intercompany_consolidation import (
        consolidate_intercompany,
        format_intercompany_markdown,
    )
    from omni_one.sdk.renderers import _render_intercompany_terminal

    _ = seed
    try:
        if input_file:
            payload = _load_json_object_file(input_file, kind="Intercompany consolidation payload")
            report = consolidate_intercompany(
                payload,
                demo=False,
                group_name=group_name,
                reporting_currency=currency,
                period=period,
            )
        elif demo:
            report = consolidate_intercompany(
                None,
                demo=True,
                group_name=group_name,
                reporting_currency=currency,
                period=period,
            )
        else:
            raise ValueError(
                "Pass --demo or --input PATH to run multi-entity ASC 830 intercompany consolidation."
            )
    except (OSError, ValueError) as exc:
        console.print(f"[red]{exc}[/red]")
        raise typer.Exit(code=1) from exc

    _emit_formatted_cli_report(
        report,
        json_out=json_out,
        markdown=markdown,
        out=out,
        format_markdown_fn=format_intercompany_markdown,
        render_terminal_fn=_render_intercompany_terminal,
    )


def debt_covenants_command(
    demo: bool = typer.Option(
        True,
        "--demo/--no-demo",
        help="Audit built-in 4-facility corporate debt portfolio (Term Loan, SOFR Revolver, Shopify Capital RBF, ASC 842 Lease)",
    ),
    input_file: Optional[str ] = typer.Option(
        None,
        "--input",
        "--file",
        help="Path to JSON file containing a debt_payload object",
    ),
    shop_name: str = typer.Option(
        "our shop",
        "--shop-name",
        "--shop",
        help="Shop or borrower display name",
    ),
    period: str = typer.Option(
        "2026-Q4",
        "--period",
        help="Reporting period label (default '2026-Q4')",
    ),
    sofr_shock_bps: int = typer.Option(
        0,
        "--sofr-shock-bps",
        help="SOFR interest-rate shock in basis points (e.g. 0, 100, 200, 300)",
    ),
    seed: int = typer.Option(42, "--seed", help="Deterministic demo seed"),
    json_out: bool = typer.Option(False, "--json", help="Emit machine-readable JSON"),
    markdown: bool = typer.Option(False, "--markdown", help="Render GFM Markdown report"),
    out: Optional[str ] = typer.Option(
        None,
        "--out",
        help="Optional output file path to write JSON, Markdown, or terminal report",
    ),
) -> None:
    """DEBT-COVENANTS: exact 0c debt amortization, bank covenants, RBF APR & SOFR rate-shock stress ($0)."""
    from omni_one.packs.debt_covenants import (
        audit_debt_covenants,
        format_debt_covenants_markdown,
    )
    from omni_one.sdk.renderers import _render_debt_covenants_terminal

    _ = seed
    try:
        if input_file:
            payload = _load_json_object_file(input_file, kind="Debt covenants payload")
            report = audit_debt_covenants(
                payload,
                demo=False,
                shop_name=shop_name,
                period=period,
                sofr_shock_bps=sofr_shock_bps,
            )
        elif demo:
            report = audit_debt_covenants(
                None,
                demo=True,
                shop_name=shop_name,
                period=period,
                sofr_shock_bps=sofr_shock_bps,
            )
        else:
            raise ValueError(
                "Pass --demo or --input PATH to run debt schedule, covenant compliance & SOFR stress audit."
            )
    except (OSError, ValueError) as exc:
        console.print(f"[red]{exc}[/red]")
        raise typer.Exit(code=1) from exc

    _emit_formatted_cli_report(
        report,
        json_out=json_out,
        markdown=markdown,
        out=out,
        format_markdown_fn=format_debt_covenants_markdown,
        render_terminal_fn=_render_debt_covenants_terminal,
    )


def rev_rec_command(
    demo: bool = typer.Option(
        True,
        "--demo/--no-demo",
        help="Run built-in 4-contract ASC 606 multi-element deferred revenue waterfall (report_period 2026-12)",
    ),
    input_file: Optional[str ] = typer.Option(
        None,
        "--input",
        "--file",
        help="Path to JSON file containing a rev_rec_payload object",
    ),
    shop_name: str = typer.Option(
        "our shop",
        "--shop-name",
        "--shop",
        help="Shop or entity display name",
    ),
    report_period: str = typer.Option(
        "2026-12",
        "--report-period",
        "--period",
        help="Reporting month in YYYY-MM format (default '2026-12')",
    ),
    seed: int = typer.Option(42, "--seed", help="Deterministic demo seed"),
    json_out: bool = typer.Option(False, "--json", help="Emit machine-readable JSON"),
    markdown: bool = typer.Option(False, "--markdown", help="Render GFM Markdown report"),
    out: Optional[str ] = typer.Option(
        None,
        "--out",
        help="Optional output file path to write JSON, Markdown, or terminal report",
    ),
) -> None:
    """REV-REC: ASC 606 Hamilton SSP allocation, deferred revenue waterfall & ST/LT liability split ($0)."""
    from omni_one.packs.rev_rec import format_rev_rec_markdown, run_rev_rec_waterfall
    from omni_one.sdk.renderers import _render_rev_rec_terminal

    _ = seed
    try:
        if input_file:
            payload = _load_json_object_file(input_file, kind="ASC 606 rev-rec payload")
            report = run_rev_rec_waterfall(
                payload,
                demo=False,
                shop_name=shop_name,
                report_period=report_period,
            )
        elif demo:
            report = run_rev_rec_waterfall(
                None,
                demo=True,
                shop_name=shop_name,
                report_period=report_period,
            )
        else:
            raise ValueError(
                "Pass --demo or --input PATH to run ASC 606 deferred revenue waterfall."
            )
    except (OSError, ValueError) as exc:
        console.print(f"[red]{exc}[/red]")
        raise typer.Exit(code=1) from exc

    _emit_formatted_cli_report(
        report,
        json_out=json_out,
        markdown=markdown,
        out=out,
        format_markdown_fn=format_rev_rec_markdown,
        render_terminal_fn=_render_rev_rec_terminal,
    )


def treasury_sweep_command(
    demo: bool = typer.Option(
        True,
        "--demo/--no-demo",
        help="Optimize built-in $1.45M multi-bank corporate cash portfolio & US T-Bill ladder",
    ),
    input_file: Optional[str ] = typer.Option(
        None,
        "--input",
        "--file",
        help="Path to JSON file containing a treasury_payload object",
    ),
    shop_name: str = typer.Option(
        "our shop",
        "--shop-name",
        "--shop",
        help="Shop or company display name",
    ),
    as_of_date: str = typer.Option(
        "2026-12-07",
        "--as-of-date",
        help="Valuation and transfer settlement date in YYYY-MM-DD format (default '2026-12-07')",
    ),
    state_tax_pct: Optional[float ] = typer.Option(
        None,
        "--state-tax-pct",
        help="Optional marginal state income tax rate override % (e.g. 9.3 for CA Treasury state-tax exemption)",
    ),
    federal_tax_pct: Optional[float ] = typer.Option(
        None,
        "--federal-tax-pct",
        help="Optional marginal federal income tax rate override % (e.g. 24.0)",
    ),
    seed: int = typer.Option(42, "--seed", help="Deterministic demo seed"),
    json_out: bool = typer.Option(False, "--json", help="Emit machine-readable JSON"),
    markdown: bool = typer.Option(False, "--markdown", help="Render GFM Markdown report"),
    out: Optional[str ] = typer.Option(
        None,
        "--out",
        help="Optional output file path to write JSON, Markdown, or terminal report",
    ),
) -> None:
    """TREASURY-SWEEP: 0c FDIC $250k per-charter sweep, T+0 liquidity floor & ACT/360 US T-Bill ladder ($0)."""
    from omni_one.packs.treasury_sweep import (
        format_treasury_sweep_markdown,
        optimize_treasury_sweep,
    )
    from omni_one.sdk.renderers import _render_treasury_sweep_terminal

    _ = seed
    try:
        if input_file:
            payload = _load_json_object_file(input_file, kind="Treasury sweep payload")
            report = optimize_treasury_sweep(
                payload,
                demo=False,
                shop_name=shop_name,
                as_of_date=as_of_date,
                state_tax_rate_pct=state_tax_pct,
                federal_tax_rate_pct=federal_tax_pct,
            )
        elif demo:
            report = optimize_treasury_sweep(
                None,
                demo=True,
                shop_name=shop_name,
                as_of_date=as_of_date,
                state_tax_rate_pct=state_tax_pct,
                federal_tax_rate_pct=federal_tax_pct,
            )
        else:
            raise ValueError(
                "Pass --demo or --input PATH to run corporate treasury FDIC sweep & T-Bill ladder optimizer."
            )
    except (OSError, ValueError) as exc:
        console.print(f"[red]{exc}[/red]")
        raise typer.Exit(code=1) from exc

    _emit_formatted_cli_report(
        report,
        json_out=json_out,
        markdown=markdown,
        out=out,
        format_markdown_fn=format_treasury_sweep_markdown,
        render_terminal_fn=_render_treasury_sweep_terminal,
    )


def inventory_costing_command(
    demo: bool = typer.Option(
        True,
        "--demo/--no-demo",
        help="Audit built-in 3-SKU ASC 330 inventory costing fixture (FIFO / LIFO / WAC + LCNRV write-downs)",
    ),
    input_file: Optional[str ] = typer.Option(
        None,
        "--input",
        "--file",
        help="Path to JSON file containing a costing_payload object",
    ),
    shop_name: str = typer.Option(
        "our shop",
        "--shop-name",
        "--shop",
        help="Shop or entity display name",
    ),
    period: str = typer.Option(
        "2026-Q4",
        "--period",
        help="Reporting period label (default '2026-Q4')",
    ),
    method: str = typer.Option(
        "FIFO",
        "--method",
        help="Active cost-flow reporting method: FIFO|LIFO|WEIGHTED_AVERAGE",
    ),
    tax_rate_pct: Optional[float ] = typer.Option(
        None,
        "--tax-rate-pct",
        help="Optional marginal tax rate override % (0-100) for LIFO Reserve tax-shield math",
    ),
    seed: int = typer.Option(42, "--seed", help="Deterministic demo seed"),
    json_out: bool = typer.Option(False, "--json", help="Emit machine-readable JSON"),
    markdown: bool = typer.Option(False, "--markdown", help="Render GFM Markdown report"),
    out: Optional[str ] = typer.Option(
        None,
        "--out",
        help="Optional output file path to write JSON, Markdown, or terminal report",
    ),
) -> None:
    """INVENTORY-COSTING: ASC 330 perpetual FIFO/LIFO/WAC COGS, LIFO Reserve & LCNRV audit ($0)."""
    from omni_one.packs.inventory_costing import (
        audit_inventory_costing,
        format_inventory_costing_markdown,
    )
    from omni_one.sdk.renderers import _render_inventory_costing_terminal

    _ = seed
    try:
        if input_file:
            payload = _load_json_object_file(input_file, kind="ASC 330 inventory costing payload")
            report = audit_inventory_costing(
                payload,
                demo=False,
                shop_name=shop_name,
                period=period,
                reporting_method=method,
                marginal_tax_rate_pct=tax_rate_pct,
            )
        elif demo:
            report = audit_inventory_costing(
                None,
                demo=True,
                shop_name=shop_name,
                period=period,
                reporting_method=method,
                marginal_tax_rate_pct=tax_rate_pct,
            )
        else:
            raise ValueError(
                "Pass --demo or --input PATH to run ASC 330 perpetual inventory costing & LCNRV audit."
            )
    except (OSError, ValueError) as exc:
        console.print(f"[red]{exc}[/red]")
        raise typer.Exit(code=1) from exc

    _emit_formatted_cli_report(
        report,
        json_out=json_out,
        markdown=markdown,
        out=out,
        format_markdown_fn=format_inventory_costing_markdown,
        render_terminal_fn=_render_inventory_costing_terminal,
    )


def tax_provision_command(
    demo: bool = typer.Option(
        True,
        "--demo/--no-demo",
        help="Compute built-in C-Corp ASC 740 tax provision, IRC §41 R&D credit & IRC §6655 safe-harbor fixture",
    ),
    input_file: Optional[str ] = typer.Option(
        None,
        "--input",
        "--file",
        help="Path to JSON file containing a tax_payload object",
    ),
    shop_name: str = typer.Option(
        "our shop",
        "--shop-name",
        "--shop",
        help="Shop or corporation display name",
    ),
    tax_year: int = typer.Option(
        2026,
        "--tax-year",
        help="Corporate tax year (1900-2999, default 2026)",
    ),
    federal_rate_pct: Optional[float ] = typer.Option(
        None,
        "--federal-rate-pct",
        help="Optional federal statutory corporate tax rate override % (0-100, default 21.0)",
    ),
    state_rate_pct: Optional[float ] = typer.Option(
        None,
        "--state-rate-pct",
        help="Optional blended state/local corporate tax rate override % (0-100)",
    ),
    seed: int = typer.Option(42, "--seed", help="Deterministic demo seed"),
    json_out: bool = typer.Option(False, "--json", help="Emit machine-readable JSON"),
    markdown: bool = typer.Option(False, "--markdown", help="Render GFM Markdown report"),
    out: Optional[str ] = typer.Option(
        None,
        "--out",
        help="Optional output file path to write JSON, Markdown, or terminal report",
    ),
) -> None:
    """TAX-PROVISION: ASC 740 Schedule M-1, DTA/DTL, ETR bridge, IRC §41 R&D credit & IRC §6655 safe harbor ($0)."""
    from omni_one.packs.tax_provision import (
        compute_tax_provision,
        format_tax_provision_markdown,
    )
    from omni_one.sdk.renderers import _render_tax_provision_terminal

    _ = seed
    try:
        if input_file:
            payload = _load_json_object_file(input_file, kind="ASC 740 tax provision payload")
            report = compute_tax_provision(
                payload,
                demo=False,
                shop_name=shop_name,
                tax_year=tax_year,
                federal_rate_pct=federal_rate_pct,
                state_rate_pct=state_rate_pct,
            )
        elif demo:
            report = compute_tax_provision(
                None,
                demo=True,
                shop_name=shop_name,
                tax_year=tax_year,
                federal_rate_pct=federal_rate_pct,
                state_rate_pct=state_rate_pct,
            )
        else:
            raise ValueError(
                "Pass --demo or --input PATH to compute ASC 740 corporate tax provision."
            )
    except (OSError, ValueError) as exc:
        console.print(f"[red]{exc}[/red]")
        raise typer.Exit(code=1) from exc

    _emit_formatted_cli_report(
        report,
        json_out=json_out,
        markdown=markdown,
        out=out,
        format_markdown_fn=format_tax_provision_markdown,
        render_terminal_fn=_render_tax_provision_terminal,
    )


def board_pack_command(
    demo: bool = typer.Option(
        True,
        "--demo/--no-demo",
        help="Orchestrate all 8 canonical deterministic engines into a Merkle-of-Merkles Board Pack",
    ),
    input_file: Optional[str ] = typer.Option(
        None,
        "--input",
        "--file",
        help="Path to JSON file containing a board_payload object",
    ),
    company_name: str = typer.Option(
        "Omni-One Holdings Inc.",
        "--company-name",
        help="Company or holding group display name",
    ),
    quarter: str = typer.Option(
        "2026-Q4",
        "--quarter",
        help="Board reporting quarter label (default '2026-Q4')",
    ),
    prepared_for: str = typer.Option(
        "Board of Directors & Institutional Investors",
        "--prepared-for",
        help="Board packet recipient header",
    ),
    include_html: bool = typer.Option(
        True,
        "--include-html/--no-html",
        help="Include zero-CDN strict-CSP printable HTML executive packet in output (default True)",
    ),
    html_out: Optional[str ] = typer.Option(
        None,
        "--html-out",
        help="Optional output path to write zero-CDN strict-CSP board_pack.html",
    ),
    seed: int = typer.Option(42, "--seed", help="Deterministic demo seed"),
    json_out: bool = typer.Option(False, "--json", help="Emit machine-readable JSON"),
    markdown: bool = typer.Option(False, "--markdown", help="Render GFM Markdown report"),
    out: Optional[str ] = typer.Option(
        None,
        "--out",
        help="Optional output file path to write JSON, Markdown, or terminal report",
    ),
) -> None:
    """BOARD-PACK: 8-engine Merkle-of-Merkles Board Pack, 100-pt governance rubric & strict-CSP HTML ($0)."""
    from omni_one.infra.store import atomic_write_text
    from omni_one.packs.board_pack import (
        format_board_pack_markdown,
        generate_board_pack,
        render_board_pack_html,
    )
    from omni_one.sdk.renderers import _render_board_pack_terminal

    _ = seed
    try:
        if input_file:
            payload = _load_json_object_file(input_file, kind="Board Pack payload")
            report = generate_board_pack(
                payload,
                demo=False,
                company_name=company_name,
                quarter=quarter,
                prepared_for=prepared_for,
                include_html=include_html,
            )
        elif demo:
            report = generate_board_pack(
                None,
                demo=True,
                company_name=company_name,
                quarter=quarter,
                prepared_for=prepared_for,
                include_html=include_html,
            )
        else:
            raise ValueError(
                "Pass --demo or --input PATH to generate 8-engine Merkle-of-Merkles Board Pack."
            )

        written_html_path: Optional[str ] = None
        if html_out:
            target = Path(html_out).expanduser()
            if target.exists() and target.is_dir():
                target = target / "board_pack.html"
            html_doc = str(report.get("rendered_html") or render_board_pack_html(report))
            written_html_path = atomic_write_text(target, html_doc)
    except (OSError, ValueError) as exc:
        console.print(f"[red]{exc}[/red]")
        raise typer.Exit(code=1) from exc

    if json_out:
        out_payload: dict[str, Any] = dict(report)
        if written_html_path is not None:
            out_payload["html_out"] = written_html_path
        rendered = json.dumps(out_payload, indent=2, sort_keys=True, default=str) + "\n"
    elif markdown:
        rendered = str(report.get("rendered_markdown") or format_board_pack_markdown(report))
        if written_html_path is not None:
            rendered += f"\n> **HTML Board Packet**: `{written_html_path}`\n"
    else:
        rendered = _render_board_pack_terminal(report)
        if written_html_path is not None:
            rendered += f"HTML BOARD PACKET: {written_html_path}\n"

    if out:
        out_path = atomic_write_text(Path(out).expanduser(), rendered)
        if json_out:
            typer.echo(rendered, nl=False)
        else:
            console.print(f"[green]wrote {out_path}[/green]")
            if written_html_path is not None:
                console.print(f"[green]wrote {written_html_path}[/green]")
        return
    typer.echo(rendered, nl=False)


def lease_accounting_command(
    demo: bool = typer.Option(
        True,
        "--demo/--no-demo",
        help="Audit built-in 3-lease ASC 842 / IFRS 16 portfolio (Operating + Finance, free rent & escalations)",
    ),
    input_file: Optional[str ] = typer.Option(
        None,
        "--input",
        "--file",
        help="Path to JSON file containing a lease_payload object",
    ),
    shop_name: str = typer.Option(
        "our shop",
        "--shop-name",
        "--shop",
        help="Shop or company display name",
    ),
    as_of_period: str = typer.Option(
        "2026-12",
        "--as-of-period",
        help="Reporting period label (default '2026-12')",
    ),
    report_month_index: int = typer.Option(
        1,
        "--report-month-index",
        help="1-indexed active lease month for period expense & ending balance sheet snapshot (default 1)",
    ),
    seed: int = typer.Option(42, "--seed", help="Deterministic demo seed"),
    json_out: bool = typer.Option(False, "--json", help="Emit machine-readable JSON"),
    markdown: bool = typer.Option(False, "--markdown", help="Render GFM Markdown report"),
    out: Optional[str ] = typer.Option(
        None,
        "--out",
        help="Optional output file path to write JSON, Markdown, or terminal report",
    ),
) -> None:
    """LEASE-ACCOUNTING: ASC 842 / IFRS 16 ROU asset, lease liability, maturity footnote & CPA journal ($0)."""
    from omni_one.packs.lease_accounting import (
        audit_leases,
        format_lease_accounting_markdown,
    )
    from omni_one.sdk.renderers import _render_lease_accounting_terminal

    _ = seed
    try:
        if input_file:
            payload = _load_json_object_file(input_file, kind="ASC 842 lease accounting payload")
            report = audit_leases(
                payload,
                demo=False,
                shop_name=shop_name,
                as_of_period=as_of_period,
                report_month_index=report_month_index,
            )
        elif demo:
            report = audit_leases(
                None,
                demo=True,
                shop_name=shop_name,
                as_of_period=as_of_period,
                report_month_index=report_month_index,
            )
        else:
            raise ValueError(
                "Pass --demo or --input PATH to run ASC 842 / IFRS 16 lease accounting audit."
            )
    except (OSError, ValueError) as exc:
        console.print(f"[red]{exc}[/red]")
        raise typer.Exit(code=1) from exc

    _emit_formatted_cli_report(
        report,
        json_out=json_out,
        markdown=markdown,
        out=out,
        format_markdown_fn=format_lease_accounting_markdown,
        render_terminal_fn=_render_lease_accounting_terminal,
    )


def valuation_command(
    demo: bool = typer.Option(
        True,
        "--demo/--no-demo",
        help="Run built-in 5-year CAPM/WACC DCF, 5x5 sensitivity matrix & Comps Football Field valuation",
    ),
    input_file: Optional[str ] = typer.Option(
        None,
        "--input",
        "--file",
        help="Path to JSON file containing a valuation_payload object",
    ),
    company_name: str = typer.Option(
        "Omni-One Holdings Inc.",
        "--company-name",
        help="Company or holding group display name",
    ),
    valuation_date: str = typer.Option(
        "2026-12-31",
        "--valuation-date",
        help="ISO YYYY-MM-DD valuation date (default '2026-12-31')",
    ),
    wacc_pct: Optional[float ] = typer.Option(
        None,
        "--wacc-pct",
        help="Optional explicit WACC override in percent (0 < wacc <= 100, must exceed terminal growth)",
    ),
    terminal_growth_pct: Optional[float ] = typer.Option(
        None,
        "--terminal-growth-pct",
        help="Optional Gordon Growth perpetuity rate override in percent (>= 0, strictly < WACC)",
    ),
    exit_multiple: Optional[float ] = typer.Option(
        None,
        "--exit-multiple",
        help="Optional terminal Year-5 Exit EBITDA multiple override (e.g. 9.0)",
    ),
    seed: int = typer.Option(42, "--seed", help="Deterministic demo seed"),
    json_out: bool = typer.Option(False, "--json", help="Emit machine-readable JSON"),
    markdown: bool = typer.Option(False, "--markdown", help="Render GFM Markdown report"),
    out: Optional[str ] = typer.Option(
        None,
        "--out",
        help="Optional output file path to write JSON, Markdown, or terminal report",
    ),
) -> None:
    """VALUATION: 5-year CAPM/WACC DCF, 5x5 sensitivity matrix, Rule-of-40 & Football Field comps ($0)."""
    from omni_one.packs.valuation_engine import format_valuation_markdown, run_valuation
    from omni_one.sdk.renderers import _render_valuation_terminal

    _ = seed
    try:
        if input_file:
            payload = _load_json_object_file(input_file, kind="M&A & DCF valuation payload")
            report = run_valuation(
                payload,
                demo=False,
                company_name=company_name,
                valuation_date=valuation_date,
                wacc_override_pct=wacc_pct,
                terminal_growth_pct=terminal_growth_pct,
                exit_ebitda_multiple=exit_multiple,
            )
        elif demo:
            report = run_valuation(
                None,
                demo=True,
                company_name=company_name,
                valuation_date=valuation_date,
                wacc_override_pct=wacc_pct,
                terminal_growth_pct=terminal_growth_pct,
                exit_ebitda_multiple=exit_multiple,
            )
        else:
            raise ValueError(
                "Pass --demo or --input PATH to run 5-year CAPM/WACC DCF & Comps valuation."
            )
    except (OSError, ValueError) as exc:
        console.print(f"[red]{exc}[/red]")
        raise typer.Exit(code=1) from exc

    _emit_formatted_cli_report(
        report,
        json_out=json_out,
        markdown=markdown,
        out=out,
        format_markdown_fn=format_valuation_markdown,
        render_terminal_fn=_render_valuation_terminal,
    )


def register_institutional_sidecars(app: typer.Typer) -> None:
    """Register v3.7-v4.1 institutional finance CLI commands onto `app`."""
    app.command(name="cap-table")(cap_table_command)
    app.command(name="intercompany")(intercompany_command)
    app.command(name="debt-covenants")(debt_covenants_command)
    app.command(name="rev-rec")(rev_rec_command)
    app.command(name="treasury-sweep")(treasury_sweep_command)
    app.command(name="inventory-costing")(inventory_costing_command)
    app.command(name="tax-provision")(tax_provision_command)
    app.command(name="board-pack")(board_pack_command)
    app.command(name="lease-accounting")(lease_accounting_command)
    app.command(name="valuation")(valuation_command)


__all__ = [
    "board_pack_command",
    "cap_table_command",
    "debt_covenants_command",
    "intercompany_command",
    "inventory_costing_command",
    "lease_accounting_command",
    "register_institutional_sidecars",
    "rev_rec_command",
    "tax_provision_command",
    "treasury_sweep_command",
    "valuation_command",
]
