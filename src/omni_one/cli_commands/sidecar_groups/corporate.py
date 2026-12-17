"""Corporate finance, VCP proof, ledger, tax & FP&A CLI sidecar commands (`prove`, `ledger`, `diff`, `audit-packet`, `fx`, `portfolio`, `runway`, `tax-season`, `cfo`, `subscriptions`, `nexus`, `payouts`, `chargebacks`, `statements`, `ar-aging`, `budget-variance`, `payroll`)."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Optional, Annotated, Any

import typer
from rich.table import Table

from omni_one.cli_commands.common import (
    _build_demo_close_bundle_mem,
    _load_close_and_proof,
    _load_close_json_cli,
    _load_or_demo_close,
    _print_table,
    console,
)
from omni_one.cli_commands.sidecar_groups.common import (
    _load_records_file,
    _normalize_bool_csv_cell,
)


def prove(
    close_dir: Optional[str ] = typer.Argument(None, help="Close bundle directory containing proof.json"),
    claim: str = typer.Option("kpi:true_profit", "--claim", help="Claim ID to disclose (e.g. kpi:true_profit, kpi:gmv)"),
    demo: bool = typer.Option(False, "--demo", help="Generate proof from deterministic demo close"),
    seed: int = typer.Option(42, "--seed"),
    list_claims: bool = typer.Option(False, "--list-claims", help="List all available claim IDs in the proof"),
    out: str = typer.Option("./proof_cert", "--out", help="Output prefix (writes <out>.json + <out>.html)"),
    html: bool = typer.Option(True, "--html/--no-html", help="Also write standalone offline-verifying HTML certificate card"),
    recipient: str = typer.Option("", "--recipient", help="Optional recipient label (lender, landlord, CPA)"),
    verify_path: Optional[str ] = typer.Option(None, "--verify", help="Verify an existing selective-disclosure claim JSON file"),
):
    """PROVE: issue or offline-verify a zero-PII VCP selective-disclosure proof certificate."""
    from omni_one.core.proof import build_close_proof, verify_claim_disclosure
    from omni_one.infra.store import atomic_write_json, atomic_write_text
    from omni_one.packs.proof_card import (
        build_selective_disclosure,
        list_available_claims,
        render_proof_certificate_html,
    )

    if verify_path:
        vp = Path(verify_path).expanduser()
        if not vp.exists():
            console.print(f"[red]Disclosure file not found: {vp}[/red]")
            raise typer.Exit(2)
        try:
            disclosure = json.loads(vp.read_text(encoding="utf-8"))
        except Exception as exc:
            console.print(f"[red]Invalid disclosure JSON: {exc}[/red]")
            raise typer.Exit(1) from exc
        res = verify_claim_disclosure(disclosure)
        if res["verified"]:
            console.print(
                f"[bold green]VERIFIED[/bold green] claim={res.get('claim_id')} · "
                f"leaf_ok={res['leaf_hash_ok']} · merkle_ok={res['merkle_inclusion_ok']} · "
                f"root={str(res.get('evidence_root') or '')[:16]}"
            )
            return
        console.print(
            f"[bold red]TAMPERED / FAILED[/bold red] claim={res.get('claim_id')} · "
            f"leaf_ok={res['leaf_hash_ok']} · merkle_ok={res['merkle_inclusion_ok']}"
        )
        raise typer.Exit(1)

    if close_dir and not demo:
        cdir = Path(close_dir).expanduser()
        p_file = cdir / "proof.json"
        c_file = cdir / "close.json"
        if p_file.exists():
            proof_obj = json.loads(p_file.read_text(encoding="utf-8"))
        elif c_file.exists():
            proof_obj = build_close_proof(json.loads(c_file.read_text(encoding="utf-8")))
        else:
            console.print(f"[red]Neither proof.json nor close.json found in {cdir}[/red]")
            raise typer.Exit(2)
    else:
        _, proof_obj = _build_demo_close_bundle_mem(seed=seed)

    if list_claims:
        claims = list_available_claims(proof_obj)
        t = Table()
        t.add_column("claim_id", no_wrap=True, overflow="ignore")
        t.add_column("kind", no_wrap=True)
        t.add_column("metric")
        t.add_column("value")
        t.add_column("citation")
        for c_item in claims:
            t.add_row(
                c_item["claim_id"],
                c_item["kind"],
                c_item["metric"],
                str(c_item["value"])[:40],
                c_item["citation"][:40],
            )
        console.print(t)
        console.print(f"[bold]{len(claims)} claims[/bold] · evidence_root={str(proof_obj.get('evidence_root', ''))[:16]}")
        return

    try:
        disclosure = build_selective_disclosure(proof_obj, claim, recipient=recipient)
    except KeyError as exc:
        avail = [c_item["claim_id"] for c_item in list_available_claims(proof_obj)[:10]]
        console.print(f"[red]{exc}[/red] (sample claims: {', '.join(avail)})")
        raise typer.Exit(2) from exc

    out_p = Path(out).expanduser()
    if out_p.suffix.lower() == ".json":
        json_path = out_p
        html_path = out_p.with_suffix(".html")
    elif out_p.suffix.lower() == ".html":
        html_path = out_p
        json_path = out_p.with_suffix(".json")
    else:
        json_path = Path(f"{out_p}.json")
        html_path = Path(f"{out_p}.html")

    atomic_write_json(json_path, disclosure)
    written = [str(json_path)]
    if html:
        cert_html = render_proof_certificate_html(disclosure)
        atomic_write_text(html_path, cert_html)
        written.append(str(html_path))

    console.print(
        f"[bold green]PROOF ISSUED[/bold green] claim=[cyan]{claim}[/cyan] · "
        f"value={disclosure['claim'].get('value')} · verified={disclosure['verified']} · "
        f"merkle_depth={len(disclosure['merkle_path'])}"
    )
    console.print(f"[green]wrote {', '.join(written)}[/green]")


def ledger(
    close_path: Optional[str ] = typer.Argument(
        None, help="Close bundle directory (containing close.json) or close.json file path"
    ),
    demo: bool = typer.Option(False, "--demo", help="Build journal from deterministic golden demo close"),
    fmt: str = typer.Option(
        "summary", "--format", help="Output format: summary|qbo|xero|beancount|json|all"
    ),
    income_tax: float = typer.Option(25.0, "--income-tax", help="Estimated income tax reserve % (0..60)"),
    sales_tax: float = typer.Option(0.0, "--sales-tax", help="Sales tax escrow rate % (0..25)"),
    no_tax: bool = typer.Option(False, "--no-tax", help="Omit Tax Reserve Vault double-entry lines"),
    out: Optional[str ] = typer.Option(
        None, "--out", help="Output directory to write all 4 files (JSON, QBO CSV, Xero CSV, Beancount)"
    ),
    seed: int = typer.Option(42, "--seed", help="Seed for deterministic demo close"),
    shop: Optional[str ] = typer.Option(None, "--shop", help="Optional shop display name override"),
):
    """LEDGER: penny-exact balanced double-entry general ledger & CPA exports (QBO, Xero, Beancount)."""
    from omni_one.packs.accounting_ledger import (
        build_double_entry_journal,
        journal_to_beancount,
        journal_to_qbo_csv,
        journal_to_xero_csv,
        write_ledger_exports,
    )
    from omni_one.packs.tax_cash_reserve import compute_tax_cash_reserve

    fmt_norm = (fmt or "summary").strip().lower()
    if fmt_norm not in {"summary", "qbo", "xero", "beancount", "json", "all"}:
        console.print(
            f"[red]Unsupported --format {fmt!r}. Use summary|qbo|xero|beancount|json|all.[/red]"
        )
        raise typer.Exit(2)

    if close_path and not demo:
        close_obj = _load_close_json_cli(close_path)
    else:
        close_obj, _ = _build_demo_close_bundle_mem(seed=seed, shop=shop or "our shop")

    include_tax = not no_tax
    tax_res = (
        compute_tax_cash_reserve(
            close_obj,
            sales_tax_rate_pct=sales_tax,
            income_tax_rate_pct=income_tax,
        )
        if include_tax
        else None
    )
    journal = build_double_entry_journal(
        close_obj,
        tax_reserve=tax_res,
        shop=shop or "",
        include_tax_entries=include_tax,
    )

    if out or fmt_norm == "all":
        target_dir = Path(out).expanduser() if out else Path("./ledger_exports")
        written = write_ledger_exports(journal, target_dir)
        console.print(
            f"[bold green]DOUBLE-ENTRY LEDGER[/bold green] {journal['journal_id']} · "
            f"{journal['shop']} ({journal['date']}) · balanced={journal['balanced']} · "
            f"debits=${journal['total_debits_usd']:,.2f} · credits=${journal['total_credits_usd']:,.2f} · "
            f"{journal['entry_count']} entries"
        )
        console.print(f"[green]wrote {len(written)} files -> {target_dir}[/green] {written}")
        return

    if fmt_norm == "qbo":
        typer.echo(journal_to_qbo_csv(journal), nl=False)
        return
    if fmt_norm == "xero":
        typer.echo(journal_to_xero_csv(journal), nl=False)
        return
    if fmt_norm == "beancount":
        typer.echo(journal_to_beancount(journal), nl=False)
        return
    if fmt_norm == "json":
        typer.echo(json.dumps(journal, indent=2, default=str))
        return

    anchor = journal.get("vcp_anchor") or {}
    console.print(
        f"[bold]DOUBLE-ENTRY LEDGER[/bold] {journal['journal_id']} · {journal['shop']} ({journal['date']}) · "
        f"[bold green]BALANCED={journal['balanced']}[/bold green] · "
        f"Debits=${journal['total_debits_usd']:,.2f} · Credits=${journal['total_credits_usd']:,.2f}"
    )
    rows = []
    for entry in journal.get("entries") or []:
        deb = f"${entry['debit_usd']:,.2f}" if entry.get("debit_cents", 0) else ""
        cred = f"${entry['credit_usd']:,.2f}" if entry.get("credit_cents", 0) else ""
        rows.append(
            (
                str(entry.get("account_code") or ""),
                str(entry.get("account_name") or ""),
                deb,
                cred,
                str(entry.get("memo") or "")[:52],
                str(entry.get("citation") or ""),
            )
        )
    _print_table(("code", "account", "debit", "credit", "memo", "citation"), rows)
    console.print(
        f"  VCP Anchor: digest=[cyan]{str(anchor.get('close_digest') or '')[:16]}[/cyan] · "
        f"root=[cyan]{str(anchor.get('evidence_root') or '')[:16]}[/cyan] · "
        f"tax_entries={journal['tax_entries_included']}"
    )


def diff(
    close_a: Optional[str ] = typer.Argument(None, help="Baseline close directory or close.json path"),
    close_b: Optional[str ] = typer.Argument(None, help="Comparison close directory or close.json path"),
    demo: bool = typer.Option(False, "--demo", help="Diff deterministic 2-day VCP-chained demo close pair"),
    fmt: str = typer.Option("terminal", "--format", help="Output format: terminal|markdown|json"),
    out: Optional[str ] = typer.Option(None, "--out", help="Optional output file path"),
):
    """DIFF: cryptographic close diff — exact profit variance bridge, SKU movers & VCP chain audit."""
    from omni_one.infra.store import atomic_write_text
    from omni_one.packs.close_diff import (
        diff_closes,
        make_demo_diff_pair,
        render_diff_markdown,
        render_diff_terminal,
    )

    fmt_norm = (fmt or "terminal").strip().lower()
    if fmt_norm not in {"terminal", "markdown", "json"}:
        console.print(f"[red]Unsupported --format {fmt!r}. Use terminal|markdown|json.[/red]")
        raise typer.Exit(2)

    if demo or (close_a is None and close_b is None):
        ca, cb = make_demo_diff_pair()
    elif close_a is not None and close_b is not None:
        ca = _load_close_json_cli(close_a)
        cb = _load_close_json_cli(close_b)
    else:
        console.print("[red]Provide both close_a and close_b, or pass --demo.[/red]")
        raise typer.Exit(2)

    diff_res = diff_closes(ca, cb)
    if fmt_norm == "terminal":
        rendered = render_diff_terminal(diff_res)
    elif fmt_norm == "markdown":
        rendered = render_diff_markdown(diff_res)
    else:
        rendered = json.dumps(diff_res, indent=2, default=str) + "\n"

    if out:
        out_path = atomic_write_text(Path(out).expanduser(), rendered)
        console.print(f"[green]wrote {out_path}[/green] · {diff_res['headline']}")
        return
    typer.echo(rendered, nl=False)


def audit_packet(
    folder: Optional[str ] = typer.Option(None, help="Seller data folder"),
    demo: bool = typer.Option(False, "--demo", help="Run on the golden demo shop"),
    seed: int = typer.Option(42, help="Demo seed"),
    shop: str = typer.Option("our shop", help="Shop name"),
    out: Optional[str ] = typer.Option(None, "--out", help="Output directory for extracted packet"),
    zip_out: Optional[str ] = typer.Option(None, "--zip", help="Output path for deterministic .zip packet"),
    claim: str = typer.Option("kpi:true_profit", "--claim", help="Selective-disclosure claim_id"),
    income_tax_rate: float = typer.Option(25.0, "--tax-rate", help="Estimated income tax reserve %"),
    verify: Optional[str ] = typer.Option(None, "--verify", help="Verify an existing audit packet folder or .zip"),
    json_out: bool = typer.Option(False, "--json", help="Emit machine-readable JSON"),
) -> None:
    """AUDIT PACKET: build or offline-verify a self-verifying CPA & SBA-lender audit packet."""
    from omni_one.packs.audit_packet import (
        build_audit_packet,
        render_audit_packet_terminal,
        verify_audit_packet,
    )
    from omni_one.packs.tax_cash_reserve import compute_tax_cash_reserve

    if verify:
        res = verify_audit_packet(Path(verify).expanduser())
        if json_out:
            typer.echo(json.dumps(res, indent=2, sort_keys=True, default=str))
        else:
            typer.echo(render_audit_packet_terminal(res), nl=False)
        if not res.get("verified"):
            raise typer.Exit(code=1)
        return

    c, fp = _load_close_and_proof(folder=folder, demo=demo, seed=seed, shop=shop)

    tax_res = compute_tax_cash_reserve(c, income_tax_rate_pct=income_tax_rate)
    out_path = Path(out).expanduser() if out else None
    zip_path = Path(zip_out).expanduser() if zip_out else None
    res = build_audit_packet(
        c,
        fp,
        tax_reserve=tax_res,
        disclosure_claim_id=claim,
        shop=shop,
        out_dir=out_path,
        write_zip=bool(zip_path),
        zip_path=zip_path,
    )
    if json_out:
        typer.echo(json.dumps(res, indent=2, sort_keys=True, default=str))
    else:
        typer.echo(render_audit_packet_terminal(res), nl=False)


def fx_command(
    folder: Optional[str ] = typer.Option(None, help="Seller data folder"),
    demo: bool = typer.Option(False, "--demo", help="Run on the golden demo shop"),
    seed: int = typer.Option(42, help="Demo seed"),
    shop: str = typer.Option("our shop", help="Shop name"),
    base: str = typer.Option("USD", "--base", help="Target reporting currency (e.g. USD, EUR, GBP, JPY)"),
    source: str = typer.Option("USD", "--from", help="Source currency for uniform close conversion"),
    components: Optional[str ] = typer.Option(
        None,
        "--components",
        help="Per-component currencies, e.g. gmv=EUR,fees=EUR,shipping=GBP,cogs=CNY",
    ),
    rates_file: Optional[str ] = typer.Option(None, "--rates-file", help="Offline JSON or CSV FX rates file"),
    markdown: bool = typer.Option(False, "--markdown", help="Render GFM Markdown report"),
    json_out: bool = typer.Option(False, "--json", help="Emit machine-readable JSON"),
) -> None:
    """FX: multi-currency P&L normalization, cross-border exposure & sensitivity matrix ($0, exact Decimal)."""
    from omni_one.packs.fx_normalize import (
        load_fx_rates_file,
        normalize_close_currency,
        render_fx_markdown,
        render_fx_terminal,
    )

    component_currencies: Optional[dict[str, str] ] = None
    if components is not None and components.strip():
        parsed_components: dict[str, str] = {}
        for raw_pair in components.split(","):
            pair = raw_pair.strip()
            if not pair:
                continue
            if "=" not in pair:
                console.print(
                    f"[red]Invalid --components entry {pair!r}. Expected key=CCY (e.g. gmv=EUR,cogs=CNY).[/red]"
                )
                raise typer.Exit(code=1)
            k, v = pair.split("=", 1)
            k_clean = k.strip().lower()
            v_clean = v.strip().upper()
            if not k_clean or not v_clean:
                console.print(
                    f"[red]Invalid --components entry {pair!r}. Expected key=CCY (e.g. gmv=EUR,cogs=CNY).[/red]"
                )
                raise typer.Exit(code=1)
            parsed_components[k_clean] = v_clean
        component_currencies = parsed_components or None

    rates_override: Optional[dict[str, str] ] = None
    rates_source = "default_static_table"
    if rates_file:
        rf_path = Path(rates_file).expanduser()
        if not rf_path.exists() or not rf_path.is_file():
            console.print(f"[red]FX rates file not found: {rf_path}[/red]")
            raise typer.Exit(code=1)
        try:
            rates_override = load_fx_rates_file(rf_path)
        except (OSError, ValueError) as exc:
            console.print(f"[red]Invalid FX rates file {rf_path}: {exc}[/red]")
            raise typer.Exit(code=1) from exc
        rates_source = f"file:{rf_path.name}"

    c = _load_or_demo_close(folder=folder, demo=demo, seed=seed, shop=shop)

    try:
        report = normalize_close_currency(
            c,
            base_currency=base,
            source_currency=source,
            component_currencies=component_currencies,
            rates=rates_override,
            rates_source=rates_source,
        )
    except ValueError as exc:
        console.print(f"[red]{exc}[/red]")
        raise typer.Exit(code=1) from exc

    if json_out:
        typer.echo(json.dumps(report, indent=2, sort_keys=True, default=str))
    elif markdown:
        typer.echo(render_fx_markdown(report), nl=False)
    else:
        typer.echo(render_fx_terminal(report), nl=False)


def portfolio_command(
    demo: bool = typer.Option(
        True,
        "--demo/--no-demo",
        help="Consolidate deterministic 3-shop cross-border demo portfolio (USD/EUR/GBP)",
    ),
    seed: int = typer.Option(42, "--seed", help="Deterministic demo seed"),
    base: str = typer.Option("USD", "--base", help="Target reporting base currency (e.g. USD, EUR, GBP, JPY)"),
    name: str = typer.Option("Consolidated Portfolio", "--name", help="Portfolio display name"),
    no_ledger: bool = typer.Option(False, "--no-ledger", help="Omit consolidated double-entry ledger"),
    verify: bool = typer.Option(
        False,
        "--verify",
        help="Verify RFC-6962 portfolio Merkle root, P&L identity & ledger (exits 1 if tampered)",
    ),
    markdown: bool = typer.Option(False, "--markdown", help="Render GFM Markdown report"),
    json_out: bool = typer.Option(False, "--json", help="Emit machine-readable JSON"),
) -> None:
    """PORTFOLIO: multi-shop multi-currency consolidation with RFC-6962 portfolio Merkle root & ledger ($0)."""
    from omni_one.packs.portfolio_consolidator import (
        consolidate_portfolio,
        make_demo_portfolio,
        render_portfolio_markdown,
        render_portfolio_terminal,
        verify_portfolio_rollup,
    )

    shops = make_demo_portfolio(seed=seed) if demo else []
    try:
        report = consolidate_portfolio(
            shops,
            base_currency=base,
            include_ledger=not no_ledger,
            portfolio_name=name,
        )
    except ValueError as exc:
        console.print(f"[red]{exc}[/red]")
        raise typer.Exit(code=1) from exc

    verification: Optional[dict[str, Any] ] = None
    if verify:
        verification = verify_portfolio_rollup(report)

    if json_out:
        out_payload: dict[str, Any] = dict(report)
        if verification is not None:
            out_payload["verification"] = verification
        typer.echo(json.dumps(out_payload, indent=2, sort_keys=True, default=str))
    elif markdown:
        typer.echo(render_portfolio_markdown(report), nl=False)
        if verification is not None:
            typer.echo(f"\n> **Verification**: `{verification['summary']}`\n", nl=False)
    else:
        typer.echo(render_portfolio_terminal(report), nl=False)
        if verification is not None:
            typer.echo(f"VERIFICATION: {verification['summary']}")

    if verification is not None and not verification.get("verified"):
        raise typer.Exit(code=1)


def runway_command(
    folder: Optional[str ] = typer.Option(
        None, "--folder", help="Seller data folder to simulate cash runway for"
    ),
    demo: bool = typer.Option(
        False, "--demo", help="Run built-in working-capital squeeze demo scenario"
    ),
    seed: int = typer.Option(42, "--seed", help="Deterministic demo seed"),
    shop: str = typer.Option("our shop", "--shop", help="Shop display name"),
    opening_cash: Optional[float ] = typer.Option(
        None,
        "--opening-cash",
        help="Opening bank cash in USD (defaults to $850 on demo, $2500 on folder)",
    ),
    horizon: int = typer.Option(30, "--horizon", help="Forecast horizon in days (1..365)"),
    payout_lag: Optional[int ] = typer.Option(
        None,
        "--payout-lag",
        help="Marketplace payout settlement lag in days (defaults to 3d on demo, 2d on folder)",
    ),
    terms: str = typer.Option(
        "NET0", "--terms", help="Supplier payment terms: NET0|SPLIT_50_50|NET15|NET30"
    ),
    safety_buffer: float = typer.Option(
        500.0, "--safety-buffer", help="Minimum operating cash safety floor in USD"
    ),
    markdown: bool = typer.Option(False, "--markdown", help="Render GFM Markdown report"),
    json_out: bool = typer.Option(False, "--json", help="Emit machine-readable JSON"),
) -> None:
    """RUNWAY: working-capital cash-flow runway, payout lag & supplier terms what-if planner ($0)."""
    from omni_one.packs.cash_runway import (
        make_demo_runway_scenario,
        render_runway_markdown,
        render_runway_terminal,
        simulate_cash_runway,
    )

    try:
        if folder and not demo:
            close_obj = _load_or_demo_close(folder=folder, demo=False, seed=seed, shop=shop)
            report = simulate_cash_runway(
                close_obj,
                opening_cash_usd=2500.0 if opening_cash is None else opening_cash,
                horizon_days=horizon,
                payout_lag_days=2 if payout_lag is None else payout_lag,
                supplier_terms=terms,
                safety_buffer_usd=safety_buffer,
                shop=shop,
            )
        else:
            scenario = make_demo_runway_scenario(seed=seed, shop=shop)
            if opening_cash is not None:
                scenario["opening_cash_usd"] = opening_cash
            scenario["horizon_days"] = horizon
            if payout_lag is not None:
                scenario["payout_lag_days"] = payout_lag
            scenario["supplier_terms"] = terms
            scenario["safety_buffer_usd"] = safety_buffer
            report = simulate_cash_runway(**scenario)
    except ValueError as exc:
        console.print(f"[red]{exc}[/red]")
        raise typer.Exit(code=1) from exc

    if json_out:
        typer.echo(json.dumps(report, indent=2, sort_keys=True, default=str))
    elif markdown:
        typer.echo(render_runway_markdown(report), nl=False)
    else:
        typer.echo(render_runway_terminal(report), nl=False)


def tax_season_command(
    folder: Optional[str ] = typer.Option(
        None, "--folder", help="Seller data folder to reconcile for 1099-K / Schedule C"
    ),
    demo: bool = typer.Option(
        False, "--demo", help="Reconcile built-in 12-month demo 1099-K / Schedule C dataset"
    ),
    seed: int = typer.Option(42, "--seed", help="Deterministic demo seed"),
    shop: str = typer.Option("our shop", "--shop", help="Shop display name"),
    tax_year: int = typer.Option(2026, "--tax-year", help="IRS tax year (>= 2000)"),
    form_1099k: Optional[float ] = typer.Option(
        None, "--form-1099k", help="Optional reported Form 1099-K Box 1a gross receipts (USD)"
    ),
    federal_pct: float = typer.Option(
        22.0, "--federal-pct", help="Federal marginal income tax rate % (0..60)"
    ),
    state_pct: float = typer.Option(
        5.0, "--state-pct", help="State income tax rate % (0..25)"
    ),
    home_office: float = typer.Option(
        0.0, "--home-office", help="Schedule C Line 30 home office deduction (USD)"
    ),
    vault_balance: Optional[float ] = typer.Option(
        None, "--vault-balance", help="Current Tax Reserve Vault balance (USD)"
    ),
    csv_out: bool = typer.Option(
        False, "--csv", help="Emit CPA-importable Schedule C + Form 1040-ES CSV"
    ),
    markdown: bool = typer.Option(False, "--markdown", help="Render GFM Markdown report"),
    json_out: bool = typer.Option(False, "--json", help="Emit machine-readable JSON"),
) -> None:
    """TAX-SEASON: exact integer-cent IRS 1099-K <-> Schedule C reconciliation & Form 1040-ES vouchers ($0)."""
    from omni_one.packs.tax_season import (
        make_demo_tax_season_inputs,
        reconcile_1099k_schedule_c,
        render_tax_season_markdown,
        render_tax_season_terminal,
        schedule_c_to_csv,
    )

    try:
        if folder and not demo:
            close_obj = _load_or_demo_close(folder=folder, demo=False, seed=seed, shop=shop)
            report = reconcile_1099k_schedule_c(
                close_obj,
                form_1099k_gross_usd=form_1099k,
                tax_year=tax_year,
                home_office_usd=home_office,
                federal_marginal_pct=federal_pct,
                state_tax_pct=state_pct,
                tax_vault_balance_usd=0.0 if vault_balance is None else vault_balance,
                shop=shop,
            )
        else:
            inputs = make_demo_tax_season_inputs(seed=seed, shop=shop)
            inputs["tax_year"] = tax_year
            inputs["federal_marginal_pct"] = federal_pct
            inputs["state_tax_pct"] = state_pct
            if form_1099k is not None:
                inputs["form_1099k_gross_usd"] = form_1099k
            if home_office != 0.0:
                inputs["home_office_usd"] = home_office
            if vault_balance is not None:
                inputs["tax_vault_balance_usd"] = vault_balance
            report = reconcile_1099k_schedule_c(**inputs)
    except ValueError as exc:
        console.print(f"[red]{exc}[/red]")
        raise typer.Exit(code=1) from exc

    if json_out:
        typer.echo(json.dumps(report, indent=2, sort_keys=True, default=str))
    elif csv_out:
        typer.echo(schedule_c_to_csv(report), nl=False)
    elif markdown:
        typer.echo(render_tax_season_markdown(report), nl=False)
    else:
        typer.echo(render_tax_season_terminal(report), nl=False)


def cfo_command(
    folder: Optional[str ] = typer.Option(
        None, "--folder", help="Seller data folder to orchestrate Autonomous CFO Brief for"
    ),
    demo: bool = typer.Option(
        False,
        "--demo",
        help="Orchestrate 10-engine Autonomous CFO Decision Brief on deterministic demo shop",
    ),
    seed: int = typer.Option(42, "--seed", help="Deterministic demo seed"),
    shop: str = typer.Option("our shop", "--shop", help="Shop display name"),
    opening_cash: float = typer.Option(
        850.0, "--opening-cash", help="Opening operating cash balance in USD"
    ),
    tax_rate: float = typer.Option(
        25.0, "--tax-rate", help="Estimated income tax reserve rate % (0..60)"
    ),
    verify: bool = typer.Option(
        False,
        "--verify",
        help="Run verify_cfo_brief cryptographic Merkle & conservation verification (exits 1 if tampered)",
    ),
    html_out: Optional[str ] = typer.Option(
        None,
        "--html-out",
        help="Optional output file path to write zero-CDN strict-CSP cfo_brief.html",
    ),
    markdown: bool = typer.Option(False, "--markdown", help="Render GFM Markdown CFO Decision Brief"),
    json_out: bool = typer.Option(False, "--json", help="Emit machine-readable JSON"),
) -> None:
    """CFO: 10-engine Autonomous CFO Decision Brief with RFC-6962 Merkle seal & executive HTML pack ($0)."""
    from omni_one.infra.store import atomic_write_text
    from omni_one.packs.cfo_orchestrator import (
        build_cfo_brief,
        render_cfo_brief_html,
        render_cfo_brief_markdown,
        render_cfo_brief_terminal,
        verify_cfo_brief,
    )

    try:
        if folder and not demo:
            close_obj, proof_obj = _load_close_and_proof(
                folder=folder,
                demo=False,
                seed=seed,
                shop=shop,
            )
            brief = build_cfo_brief(
                close=close_obj,
                proof=proof_obj,
                demo=False,
                seed=seed,
                shop=shop,
                opening_cash_usd=opening_cash,
                income_tax_rate_pct=tax_rate,
            )
        else:
            brief = build_cfo_brief(
                demo=True,
                seed=seed,
                shop=shop,
                opening_cash_usd=opening_cash,
                income_tax_rate_pct=tax_rate,
            )
    except ValueError as exc:
        console.print(f"[red]{exc}[/red]")
        raise typer.Exit(code=1) from exc

    verification: Optional[dict[str, Any] ] = None
    if verify:
        verification = verify_cfo_brief(brief)

    written_html_path: Optional[str ] = None
    if html_out:
        target = Path(html_out).expanduser()
        if target.exists() and target.is_dir():
            target = target / "cfo_brief.html"
        html_doc = render_cfo_brief_html(brief)
        written_html_path = atomic_write_text(target, html_doc)

    if json_out:
        out_payload: dict[str, Any] = dict(brief)
        if verification is not None:
            out_payload["verification"] = verification
        if written_html_path is not None:
            out_payload["html_out"] = written_html_path
        typer.echo(json.dumps(out_payload, indent=2, sort_keys=True, default=str))
    elif markdown:
        typer.echo(render_cfo_brief_markdown(brief), nl=False)
        if verification is not None:
            typer.echo(f"\n> **Verification**: `{verification['summary']}`\n", nl=False)
        if written_html_path is not None:
            typer.echo(f"\n> **HTML Brief**: `{written_html_path}`\n", nl=False)
    else:
        typer.echo(render_cfo_brief_terminal(brief), nl=False)
        if verification is not None:
            typer.echo(f"VERIFICATION: {verification['summary']}")
        if written_html_path is not None:
            typer.echo(f"HTML BRIEF: {written_html_path}")

    if verification is not None and not verification.get("verified"):
        raise typer.Exit(code=1)


def subscriptions_command(
    demo: bool = typer.Option(
        True,
        "--demo/--no-demo",
        help="Analyze built-in 15-account DTC subscription ledger across 3 plan tiers",
    ),
    seed: int = typer.Option(42, "--seed", help="Deterministic demo seed"),
    file: Optional[str ] = typer.Option(
        None,
        "--file",
        help="Path to JSON or CSV file containing subscription records",
    ),
    gross_margin: float = typer.Option(
        65.0,
        "--gross-margin",
        help="Gross margin % used for implied LTV calculation (0 < gm <= 100)",
    ),
    period: str = typer.Option(
        "2026-11",
        "--period",
        help="Reporting period label (e.g. 2026-11)",
    ),
    shop: str = typer.Option("our shop", "--shop", help="Shop display name"),
    markdown: bool = typer.Option(False, "--markdown", help="Render GFM Markdown report"),
    json_out: bool = typer.Option(False, "--json", help="Emit machine-readable JSON"),
) -> None:
    """SUBSCRIPTIONS: exact integer-cent MRR/ARR waterfall, NRR/GRR, Quick Ratio & dunning recovery ($0)."""
    from omni_one.packs.subscription_metrics import (
        analyze_subscriptions,
        make_demo_subscription_ledger,
        render_subscriptions_markdown,
        render_subscriptions_terminal,
    )

    try:
        records: list[dict[str, Any]] | dict[str, Any]
        if file:
            records = _load_records_file(file, kind="Subscriptions")
        elif demo:
            records = make_demo_subscription_ledger(seed=seed, shop=shop)
        else:
            raise ValueError(
                "Pass --demo or --file PATH to analyze subscription records."
            )
        report = analyze_subscriptions(
            records,
            gross_margin_pct=gross_margin,
            period_label=period,
            shop=shop,
        )
    except (OSError, ValueError) as exc:
        console.print(f"[red]{exc}[/red]")
        raise typer.Exit(code=1) from exc

    if json_out:
        typer.echo(json.dumps(report, indent=2, sort_keys=True, default=str))
    elif markdown:
        typer.echo(render_subscriptions_markdown(report), nl=False)
    else:
        typer.echo(render_subscriptions_terminal(report), nl=False)


def nexus_command(
    demo: bool = typer.Option(
        True,
        "--demo/--no-demo",
        help="Audit built-in trailing-12-month multi-state US order demo",
    ),
    seed: int = typer.Option(42, "--seed", help="Deterministic demo seed"),
    file: Optional[str ] = typer.Option(
        None,
        "--file",
        help="Path to JSON or CSV file containing multi-state order records",
    ),
    registered: Annotated[
        Optional[list[str] ],
        typer.Option(
            "--registered",
            help="Registered US state codes/names (comma-separated or repeatable, e.g. --registered NY,CA)",
        ),
    ] = None,
    approaching: float = typer.Option(
        80.0,
        "--approaching",
        help="Approaching-threshold warning % (0 < pct < 100)",
    ),
    shop: str = typer.Option("our shop", "--shop", help="Shop display name"),
    markdown: bool = typer.Option(False, "--markdown", help="Render GFM Markdown report"),
    json_out: bool = typer.Option(False, "--json", help="Emit machine-readable JSON"),
) -> None:
    """NEXUS: US 50-state (+DC) Wayfair economic sales-tax nexus monitor & exposure shield ($0)."""
    from omni_one.packs.nexus_monitor import (
        audit_economic_nexus,
        make_demo_nexus_orders,
        render_nexus_markdown,
        render_nexus_terminal,
    )

    registered_states: Optional[list[str] ] = None
    if registered:
        parsed_states: list[str] = []
        for entry in registered:
            for token in str(entry).split(","):
                cleaned = token.strip()
                if cleaned:
                    parsed_states.append(cleaned)
        if parsed_states:
            registered_states = parsed_states

    try:
        orders: list[dict[str, Any]] | dict[str, Any]
        if file:
            orders = _load_records_file(file, kind="Orders")
        elif demo:
            orders = make_demo_nexus_orders(seed=seed, shop=shop)
        else:
            raise ValueError(
                "Pass --demo or --file PATH to audit US economic nexus."
            )
        report = audit_economic_nexus(
            orders,
            registered_states=registered_states,
            approaching_pct=approaching,
            shop=shop,
        )
    except (OSError, ValueError) as exc:
        console.print(f"[red]{exc}[/red]")
        raise typer.Exit(code=1) from exc

    if json_out:
        typer.echo(json.dumps(report, indent=2, sort_keys=True, default=str))
    elif markdown:
        typer.echo(render_nexus_markdown(report), nl=False)
    else:
        typer.echo(render_nexus_terminal(report), nl=False)


def payouts_command(
    demo: bool = typer.Option(
        True,
        "--demo/--no-demo",
        help="Reconcile built-in 4-processor demo settlement & bank-deposit dataset",
    ),
    seed: int = typer.Option(42, "--seed", help="Deterministic demo seed"),
    file: Optional[str ] = typer.Option(
        None,
        "--file",
        help='Path to JSON file ({"batches": [...], "bank_deposits": [...]} or batch list) or CSV',
    ),
    shop: str = typer.Option("our shop", "--shop", help="Shop display name"),
    markdown: bool = typer.Option(False, "--markdown", help="Render GFM Markdown report"),
    json_out: bool = typer.Option(False, "--json", help="Emit machine-readable JSON"),
) -> None:
    """PAYOUTS: exact integer-cent multi-processor settlement & bank-deposit reconciliation ($0)."""
    from omni_one.packs.payout_reconciler import (
        make_demo_payout_dataset,
        reconcile_payouts,
        render_payouts_markdown,
        render_payouts_terminal,
    )

    try:
        data: list[dict[str, Any]] | dict[str, Any]
        if file:
            data = _load_records_file(file, kind="Payouts")
        elif demo:
            data = make_demo_payout_dataset(seed=seed, shop=shop)
        else:
            raise ValueError(
                "Pass --demo or --file PATH to reconcile processor payouts."
            )
        report = reconcile_payouts(data, shop=shop)
    except (OSError, ValueError) as exc:
        console.print(f"[red]{exc}[/red]")
        raise typer.Exit(code=1) from exc

    if json_out:
        typer.echo(json.dumps(report, indent=2, sort_keys=True, default=str))
    elif markdown:
        typer.echo(render_payouts_markdown(report), nl=False)
    else:
        typer.echo(render_payouts_terminal(report), nl=False)


def chargebacks_command(
    demo: bool = typer.Option(
        True,
        "--demo/--no-demo",
        help="Audit built-in 350-order Visa VAMP / Mastercard ECP & return-fraud demo",
    ),
    seed: int = typer.Option(42, "--seed", help="Deterministic demo seed"),
    file: Optional[str ] = typer.Option(
        None,
        "--file",
        help="Path to JSON or CSV file containing order, return, and chargeback events",
    ),
    dispute_fee: float = typer.Option(
        15.0,
        "--dispute-fee",
        help="Non-refundable card-network dispute fee per chargeback in USD (>= 0)",
    ),
    salt: str = typer.Option(
        "omni-one-v32",
        "--salt",
        help="Salt for salted SHA-256 customer PII pseudonymization",
    ),
    shop: str = typer.Option("our shop", "--shop", help="Shop display name"),
    markdown: bool = typer.Option(False, "--markdown", help="Render GFM Markdown report"),
    json_out: bool = typer.Option(False, "--json", help="Emit machine-readable JSON"),
) -> None:
    """CHARGEBACKS: Visa VAMP / Mastercard ECP chargeback & privacy-safe return-fraud shield ($0)."""
    from omni_one.packs.chargeback_shield import (
        audit_chargeback_shield,
        make_demo_chargeback_events,
        render_chargeback_markdown,
        render_chargeback_terminal,
    )

    try:
        events: list[dict[str, Any]] | dict[str, Any]
        if file:
            events = _load_records_file(file, kind="Chargeback events")
        elif demo:
            events = make_demo_chargeback_events(seed=seed, shop=shop)
        else:
            raise ValueError(
                "Pass --demo or --file PATH to audit chargebacks and return fraud."
            )
        report = audit_chargeback_shield(
            events,
            dispute_fee_usd=dispute_fee,
            salt=salt,
            shop=shop,
        )
    except (OSError, ValueError) as exc:
        console.print(f"[red]{exc}[/red]")
        raise typer.Exit(code=1) from exc

    if json_out:
        typer.echo(json.dumps(report, indent=2, sort_keys=True, default=str))
    elif markdown:
        typer.echo(render_chargeback_markdown(report), nl=False)
    else:
        typer.echo(render_chargeback_terminal(report), nl=False)


def statements_command(
    demo: bool = typer.Option(
        True,
        "--demo/--no-demo",
        help="Build built-in Q3 2026 DTC brand GAAP 3-statement financial package",
    ),
    seed: int = typer.Option(42, "--seed", help="Deterministic demo seed"),
    file: Optional[str ] = typer.Option(
        None,
        "--file",
        help="Path to JSON file containing accounting period_data",
    ),
    shop: str = typer.Option("our shop", "--shop", help="Shop display name"),
    html_out: Optional[str ] = typer.Option(
        None,
        "--html-out",
        help="Optional output path to write zero-CDN strict-CSP statements.html lender pack",
    ),
    markdown: bool = typer.Option(False, "--markdown", help="Render GFM Markdown report"),
    json_out: bool = typer.Option(False, "--json", help="Emit machine-readable JSON"),
) -> None:
    """STATEMENTS: exact-cent GAAP 3-statement package (P&L, Cash Flow, Balance Sheet, 4-way 0c tie-out) ($0)."""
    from omni_one.infra.store import atomic_write_text
    from omni_one.packs.financial_statements import (
        build_financial_statements,
        make_demo_financial_period,
        render_financial_statements_html,
        render_financial_statements_markdown,
        render_financial_statements_terminal,
    )

    try:
        period_data: dict[str, Any]
        shop_arg: Optional[str ]
        if file:
            loaded = _load_records_file(file, kind="Financial period")
            if not isinstance(loaded, dict):
                raise ValueError(
                    f"Financial period file must contain a JSON object: {Path(file).expanduser()}"
                )
            period_data = loaded
            shop_arg = shop if shop != "our shop" else None
        elif demo:
            period_data = make_demo_financial_period(seed=seed, shop=shop)
            shop_arg = shop
        else:
            raise ValueError(
                "Pass --demo or --file PATH to build GAAP 3-statement financials."
            )

        report = build_financial_statements(
            period_data,
            include_html=False,
            shop=shop_arg,
        )

        written_html_path: Optional[str ] = None
        if html_out:
            target = Path(html_out).expanduser()
            if target.exists() and target.is_dir():
                target = target / "statements.html"
            html_doc = render_financial_statements_html(report)
            written_html_path = atomic_write_text(target, html_doc)
    except (OSError, ValueError) as exc:
        console.print(f"[red]{exc}[/red]")
        raise typer.Exit(code=1) from exc

    if json_out:
        out_payload: dict[str, Any] = dict(report)
        if written_html_path is not None:
            out_payload["html_out"] = written_html_path
        typer.echo(json.dumps(out_payload, indent=2, sort_keys=True, default=str))
    elif markdown:
        typer.echo(render_financial_statements_markdown(report), nl=False)
        if written_html_path is not None:
            typer.echo(f"\n> **HTML Lender Pack**: `{written_html_path}`\n", nl=False)
    else:
        typer.echo(render_financial_statements_terminal(report), nl=False)
        if written_html_path is not None:
            typer.echo(f"HTML LENDER PACK: {written_html_path}")


def ar_aging_command(
    demo: bool = typer.Option(
        True,
        "--demo/--no-demo",
        help="Audit built-in 6-account, 10-invoice B2B wholesale AR demo ledger",
    ),
    seed: int = typer.Option(42, "--seed", help="Deterministic demo seed"),
    file: Optional[str ] = typer.Option(
        None,
        "--file",
        help='Path to JSON file ({"accounts": [...], "invoices": [...]} or invoice list) or CSV',
    ),
    as_of: Optional[str ] = typer.Option(
        None,
        "--as-of",
        help="Valuation date in ISO format YYYY-MM-DD (overrides ledger as_of_date)",
    ),
    credit_sales: Optional[float ] = typer.Option(
        None,
        "--credit-sales",
        help="Period credit sales in USD for DSO calculation (>= 0)",
    ),
    period_days: int = typer.Option(
        30,
        "--period-days",
        help="DSO measurement window in days (>= 1)",
    ),
    shop: str = typer.Option("our shop", "--shop", help="Shop display name"),
    markdown: bool = typer.Option(False, "--markdown", help="Render GFM Markdown report"),
    json_out: bool = typer.Option(False, "--json", help="Emit machine-readable JSON"),
) -> None:
    """AR-AGING: B2B wholesale AR aging, DSO, ASC 326 CECL allowance & automated credit-hold shield ($0)."""
    from omni_one.packs.ar_aging import (
        audit_ar_aging,
        make_demo_ar_ledger,
        render_ar_aging_markdown,
        render_ar_aging_terminal,
    )

    try:
        ledger_data: list[dict[str, Any]] | dict[str, Any]
        if file:
            ledger_data = _load_records_file(file, kind="AR ledger")
        elif demo:
            ledger_data = make_demo_ar_ledger(seed=seed, shop=shop)
        else:
            raise ValueError(
                "Pass --demo or --file PATH to audit B2B wholesale AR aging."
            )
        report = audit_ar_aging(
            ledger_data,
            as_of_date=as_of,
            period_credit_sales_usd=credit_sales,
            period_days=period_days,
            shop=shop,
        )
    except (OSError, ValueError) as exc:
        console.print(f"[red]{exc}[/red]")
        raise typer.Exit(code=1) from exc

    if json_out:
        typer.echo(json.dumps(report, indent=2, sort_keys=True, default=str))
    elif markdown:
        typer.echo(render_ar_aging_markdown(report), nl=False)
    else:
        typer.echo(render_ar_aging_terminal(report), nl=False)


def budget_variance_command(
    demo: bool = typer.Option(
        True,
        "--demo/--no-demo",
        help="Analyze built-in FY 2026 YTD Q3 DTC operating budget & 4-SKU price/volume demo",
    ),
    seed: int = typer.Option(42, "--seed", help="Deterministic demo seed"),
    file: Optional[str ] = typer.Option(
        None,
        "--file",
        help='Path to JSON file ({"lines": [...], "sku_pv": [...]}) or CSV of P&L budget lines',
    ),
    threshold: float = typer.Option(
        5.0,
        "--threshold",
        help="Materiality variance threshold % (>= 0)",
    ),
    shop: str = typer.Option("our shop", "--shop", help="Shop display name"),
    markdown: bool = typer.Option(False, "--markdown", help="Render GFM Markdown report"),
    json_out: bool = typer.Option(False, "--json", help="Emit machine-readable JSON"),
) -> None:
    """BUDGET-VARIANCE: FP&A operating Budget-vs-Actuals, SKU Price/Volume & FY reforecast ($0)."""
    from omni_one.packs.budget_variance import (
        analyze_budget_variance,
        make_demo_budget_plan,
        render_budget_markdown,
        render_budget_terminal,
    )

    try:
        plan_data: dict[str, Any]
        shop_arg: Optional[str ]
        if file:
            loaded = _load_records_file(file, kind="Budget plan")
            plan_data = loaded if isinstance(loaded, dict) else {"lines": loaded}
            shop_arg = shop if shop != "our shop" else None
        elif demo:
            plan_data = make_demo_budget_plan(seed=seed, shop=shop)
            shop_arg = shop
        else:
            raise ValueError(
                "Pass --demo or --file PATH to analyze FP&A operating budget variance."
            )
        report = analyze_budget_variance(
            plan_data,
            material_threshold_pct=threshold,
            shop=shop_arg,
        )
    except (OSError, ValueError) as exc:
        console.print(f"[red]{exc}[/red]")
        raise typer.Exit(code=1) from exc

    if json_out:
        typer.echo(json.dumps(report, indent=2, sort_keys=True, default=str))
    elif markdown:
        typer.echo(render_budget_markdown(report), nl=False)
    else:
        typer.echo(render_budget_terminal(report), nl=False)


def _normalize_payroll_csv_rows(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Convert CSV string flags (`is_direct_labor`) to booleans without masking invalid inputs."""
    normalized: list[dict[str, Any]] = []
    for row in rows:
        item = dict(row)
        if "is_direct_labor" in item and item["is_direct_labor"] is not None:
            item["is_direct_labor"] = _normalize_bool_csv_cell(item["is_direct_labor"])
        normalized.append(item)
    return normalized


def payroll_command(
    demo: bool = typer.Option(
        True,
        "--demo/--no-demo",
        help="Audit built-in 6-employee monthly payroll burden, commissions & LER demo",
    ),
    seed: int = typer.Option(42, "--seed", help="Deterministic demo seed"),
    file: Optional[str ] = typer.Option(
        None,
        "--file",
        help='Path to JSON file ({"employees": [...]} or employee list) or CSV of employees',
    ),
    net_revenue: Optional[float ] = typer.Option(
        None,
        "--net-revenue",
        help="Optional period net revenue (USD >= 0) for Payroll % of Revenue & Rev/FTE",
    ),
    gross_profit: Optional[float ] = typer.Option(
        None,
        "--gross-profit",
        help="Optional period gross profit (USD) for Labor Efficiency Ratio (LER)",
    ),
    shop: str = typer.Option("our shop", "--shop", help="Shop display name"),
    markdown: bool = typer.Option(False, "--markdown", help="Render GFM Markdown report"),
    json_out: bool = typer.Option(False, "--json", help="Emit machine-readable JSON"),
) -> None:
    """PAYROLL: employer payroll burden, wage-capped taxes, marginal commissions, LER & accrual journal ($0)."""
    from omni_one.packs.payroll_burden import (
        audit_payroll_burden,
        make_demo_payroll_roster,
        render_payroll_markdown,
        render_payroll_terminal,
    )

    try:
        roster_data: dict[str, Any] | list[dict[str, Any]]
        shop_arg: Optional[str ]
        if file:
            loaded = _load_records_file(file, kind="Payroll roster")
            if isinstance(loaded, list) and Path(file).expanduser().suffix.lower() == ".csv":
                roster_data = _normalize_payroll_csv_rows(loaded)
            else:
                roster_data = loaded
            shop_arg = shop if shop != "our shop" else None
        elif demo:
            roster_data = make_demo_payroll_roster(seed=seed, shop=shop)
            shop_arg = shop
        else:
            raise ValueError(
                "Pass --demo or --file PATH to audit employer payroll burden and commissions."
            )
        report = audit_payroll_burden(
            roster_data,
            net_revenue_usd=net_revenue,
            gross_profit_usd=gross_profit,
            shop=shop_arg,
        )
    except (OSError, ValueError) as exc:
        console.print(f"[red]{exc}[/red]")
        raise typer.Exit(code=1) from exc

    if json_out:
        typer.echo(json.dumps(report, indent=2, sort_keys=True, default=str))
    elif markdown:
        typer.echo(render_payroll_markdown(report), nl=False)
    else:
        typer.echo(render_payroll_terminal(report), nl=False)


def register_corporate_sidecars(app: typer.Typer) -> None:
    """Register corporate finance, proof, tax & accounting CLI commands onto `app`."""
    app.command()(prove)
    app.command()(ledger)
    app.command()(diff)
    app.command(name="audit-packet")(audit_packet)
    app.command(name="fx")(fx_command)
    app.command(name="portfolio")(portfolio_command)
    app.command(name="runway")(runway_command)
    app.command(name="tax-season")(tax_season_command)
    app.command(name="cfo")(cfo_command)
    app.command(name="subscriptions")(subscriptions_command)
    app.command(name="nexus")(nexus_command)
    app.command(name="payouts")(payouts_command)
    app.command(name="chargebacks")(chargebacks_command)
    app.command(name="statements")(statements_command)
    app.command(name="ar-aging")(ar_aging_command)
    app.command(name="budget-variance")(budget_variance_command)
    app.command(name="payroll")(payroll_command)


__all__ = [
    "_normalize_payroll_csv_rows",
    "ar_aging_command",
    "audit_packet",
    "budget_variance_command",
    "cfo_command",
    "chargebacks_command",
    "diff",
    "fx_command",
    "ledger",
    "nexus_command",
    "payouts_command",
    "payroll_command",
    "portfolio_command",
    "prove",
    "register_corporate_sidecars",
    "runway_command",
    "statements_command",
    "subscriptions_command",
    "tax_season_command",
]
