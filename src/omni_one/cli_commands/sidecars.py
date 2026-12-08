"""Pure-sidecar CLI commands (`prove`, `digest`, `ledger`, `diff`, `audit-packet`, `fx`, `sentinel`, `notify`, `fee-audit`, `portfolio`, `runway`, `cohorts`, `tax-season`, `pricing`, `landed-cost`, `dead-stock`, `ad-roas`, `cfo`, `subscriptions`, `nexus`, `payouts`, `chargebacks`, `statements`, `rebalance`, `ar-aging`, `promo-audit`, `budget-variance`, `suppliers`, `payroll`, `shipping-audit`, `cap-table`, `intercompany`)."""
from __future__ import annotations

import csv
import json
import math
from pathlib import Path
from typing import Annotated, Any

import typer
from rich.table import Table

from omni_one.cli_commands.common import (
    _build_demo_close_bundle_mem,
    _load_close_and_proof,
    _load_close_json_cli,
    _load_or_demo_close,
    _print_table,
    _resolve_folder,
    _seller_mods,
    console,
)


def prove(
    close_dir: str | None = typer.Argument(None, help="Close bundle directory containing proof.json"),
    claim: str = typer.Option("kpi:true_profit", "--claim", help="Claim ID to disclose (e.g. kpi:true_profit, kpi:gmv)"),
    demo: bool = typer.Option(False, "--demo", help="Generate proof from deterministic demo close"),
    seed: int = typer.Option(42, "--seed"),
    list_claims: bool = typer.Option(False, "--list-claims", help="List all available claim IDs in the proof"),
    out: str = typer.Option("./proof_cert", "--out", help="Output prefix (writes <out>.json + <out>.html)"),
    html: bool = typer.Option(True, "--html/--no-html", help="Also write standalone offline-verifying HTML certificate card"),
    recipient: str = typer.Option("", "--recipient", help="Optional recipient label (lender, landlord, CPA)"),
    verify_path: str | None = typer.Option(None, "--verify", help="Verify an existing selective-disclosure claim JSON file"),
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


def digest(
    close_dir: str | None = typer.Option(None, "--close-dir", help="Existing close bundle directory"),
    folder: str | None = typer.Option(None, "--folder", help="Shop folder to close and render"),
    demo: bool = typer.Option(False, "--demo", help="Render Morning Brief from deterministic demo close"),
    seed: int = typer.Option(42, "--seed"),
    shop: str = typer.Option("our shop", "--shop"),
    locale: str = typer.Option("en", "--locale"),
    sales_tax: float = typer.Option(0.0, "--sales-tax", help="Sales tax escrow rate % (0..25)"),
    income_tax: float = typer.Option(25.0, "--income-tax", help="Income tax reserve rate % (0..60)"),
    cash_on_hand: float | None = typer.Option(None, "--cash-on-hand", help="Current bank cash balance (USD)"),
    out: str = typer.Option("./morning_brief.html", "--out", help="Output HTML file path"),
):
    """DIGEST: render a zero-CDN, print-ready Morning Brief HTML with inline SVG charts & Tax Vault."""
    from omni_one.infra.store import atomic_write_text
    from omni_one.packs.action_checklist import ActionChecklist
    from omni_one.packs.digest_html import render_morning_brief_html
    from omni_one.packs.tax_cash_reserve import compute_tax_cash_reserve

    proof_obj: dict[str, Any] | None = None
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


def ledger(
    close_path: str | None = typer.Argument(
        None, help="Close bundle directory (containing close.json) or close.json file path"
    ),
    demo: bool = typer.Option(False, "--demo", help="Build journal from deterministic golden demo close"),
    fmt: str = typer.Option(
        "summary", "--format", help="Output format: summary|qbo|xero|beancount|json|all"
    ),
    income_tax: float = typer.Option(25.0, "--income-tax", help="Estimated income tax reserve % (0..60)"),
    sales_tax: float = typer.Option(0.0, "--sales-tax", help="Sales tax escrow rate % (0..25)"),
    no_tax: bool = typer.Option(False, "--no-tax", help="Omit Tax Reserve Vault double-entry lines"),
    out: str | None = typer.Option(
        None, "--out", help="Output directory to write all 4 files (JSON, QBO CSV, Xero CSV, Beancount)"
    ),
    seed: int = typer.Option(42, "--seed", help="Seed for deterministic demo close"),
    shop: str | None = typer.Option(None, "--shop", help="Optional shop display name override"),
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
    close_a: str | None = typer.Argument(None, help="Baseline close directory or close.json path"),
    close_b: str | None = typer.Argument(None, help="Comparison close directory or close.json path"),
    demo: bool = typer.Option(False, "--demo", help="Diff deterministic 2-day VCP-chained demo close pair"),
    fmt: str = typer.Option("terminal", "--format", help="Output format: terminal|markdown|json"),
    out: str | None = typer.Option(None, "--out", help="Optional output file path"),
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
    folder: str | None = typer.Option(None, help="Seller data folder"),
    demo: bool = typer.Option(False, "--demo", help="Run on the golden demo shop"),
    seed: int = typer.Option(42, help="Demo seed"),
    shop: str = typer.Option("our shop", help="Shop name"),
    out: str | None = typer.Option(None, "--out", help="Output directory for extracted packet"),
    zip_out: str | None = typer.Option(None, "--zip", help="Output path for deterministic .zip packet"),
    claim: str = typer.Option("kpi:true_profit", "--claim", help="Selective-disclosure claim_id"),
    income_tax_rate: float = typer.Option(25.0, "--tax-rate", help="Estimated income tax reserve %"),
    verify: str | None = typer.Option(None, "--verify", help="Verify an existing audit packet folder or .zip"),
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
    folder: str | None = typer.Option(None, help="Seller data folder"),
    demo: bool = typer.Option(False, "--demo", help="Run on the golden demo shop"),
    seed: int = typer.Option(42, help="Demo seed"),
    shop: str = typer.Option("our shop", help="Shop name"),
    base: str = typer.Option("USD", "--base", help="Target reporting currency (e.g. USD, EUR, GBP, JPY)"),
    source: str = typer.Option("USD", "--from", help="Source currency for uniform close conversion"),
    components: str | None = typer.Option(
        None,
        "--components",
        help="Per-component currencies, e.g. gmv=EUR,fees=EUR,shipping=GBP,cogs=CNY",
    ),
    rates_file: str | None = typer.Option(None, "--rates-file", help="Offline JSON or CSV FX rates file"),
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

    component_currencies: dict[str, str] | None = None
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

    rates_override: dict[str, str] | None = None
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


def sentinel_command(
    shop: str = typer.Option("our shop", "--shop", help="Shop display name"),
    demo: bool = typer.Option(False, "--demo", help="Analyze deterministic VCP-chained demo close series"),
    days: int = typer.Option(14, "--days", help="Number of demo days to generate when using --demo"),
    seed: int = typer.Option(42, "--seed", help="Deterministic seed for demo series"),
    no_drift: bool = typer.Option(
        False, "--no-drift", help="Disable injected late-period fee/COGS drift in demo series"
    ),
    series_json: str | None = typer.Option(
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
    folder: str | None = typer.Option(None, "--folder", help="Seller data folder"),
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
    out: str | None = typer.Option(None, "--out", help="Optional output file path"),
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

    sentinel_report: dict[str, Any] | None = None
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
    folder: str | None = typer.Option(None, "--folder", help="Seller data folder with order/payout CSVs"),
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

    verification: dict[str, Any] | None = None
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
    folder: str | None = typer.Option(
        None, "--folder", help="Seller data folder to simulate cash runway for"
    ),
    demo: bool = typer.Option(
        False, "--demo", help="Run built-in working-capital squeeze demo scenario"
    ),
    seed: int = typer.Option(42, "--seed", help="Deterministic demo seed"),
    shop: str = typer.Option("our shop", "--shop", help="Shop display name"),
    opening_cash: float | None = typer.Option(
        None,
        "--opening-cash",
        help="Opening bank cash in USD (defaults to $850 on demo, $2500 on folder)",
    ),
    horizon: int = typer.Option(30, "--horizon", help="Forecast horizon in days (1..365)"),
    payout_lag: int | None = typer.Option(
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


def cohorts_command(
    folder: str | None = typer.Option(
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


def tax_season_command(
    folder: str | None = typer.Option(
        None, "--folder", help="Seller data folder to reconcile for 1099-K / Schedule C"
    ),
    demo: bool = typer.Option(
        False, "--demo", help="Reconcile built-in 12-month demo 1099-K / Schedule C dataset"
    ),
    seed: int = typer.Option(42, "--seed", help="Deterministic demo seed"),
    shop: str = typer.Option("our shop", "--shop", help="Shop display name"),
    tax_year: int = typer.Option(2026, "--tax-year", help="IRS tax year (>= 2000)"),
    form_1099k: float | None = typer.Option(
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
    vault_balance: float | None = typer.Option(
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


def pricing_command(
    folder: str | None = typer.Option(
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
    freight: float | None = typer.Option(
        None, "--freight", help="Inbound freight cost in USD (overrides demo $420)"
    ),
    brokerage: float | None = typer.Option(
        None, "--brokerage", help="Customs brokerage fee in USD (overrides demo $145)"
    ),
    insurance: float | None = typer.Option(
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
    folder: str | None = typer.Option(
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
    margin_pct: float | None = typer.Option(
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


def cfo_command(
    folder: str | None = typer.Option(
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
    html_out: str | None = typer.Option(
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

    verification: dict[str, Any] | None = None
    if verify:
        verification = verify_cfo_brief(brief)

    written_html_path: str | None = None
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


def _load_records_file(raw_path: str, *, kind: str) -> list[dict[str, Any]] | dict[str, Any]:
    """Load a JSON (list/dict) or CSV records file for sidecar CLI commands."""
    fp = Path(raw_path).expanduser()
    if not fp.exists() or not fp.is_file():
        raise ValueError(f"{kind} file not found: {fp}")
    if fp.suffix.lower() == ".csv":
        with fp.open("r", encoding="utf-8", newline="") as fh:
            reader = csv.DictReader(fh)
            rows: list[dict[str, Any]] = []
            for row in reader:
                cleaned: dict[str, Any] = {}
                for k, v in row.items():
                    if k is None:
                        continue
                    key = k.strip()
                    val = v.strip() if isinstance(v, str) else v
                    cleaned[key] = None if val == "" else val
                rows.append(cleaned)
        return rows
    try:
        parsed = json.loads(fp.read_text(encoding="utf-8"))
    except Exception as exc:
        raise ValueError(f"Invalid {kind} JSON file {fp}: {exc}") from exc
    if not isinstance(parsed, (list, dict)):
        raise ValueError(f"{kind} JSON file must contain a JSON array or object: {fp}")
    return parsed


def subscriptions_command(
    demo: bool = typer.Option(
        True,
        "--demo/--no-demo",
        help="Analyze built-in 15-account DTC subscription ledger across 3 plan tiers",
    ),
    seed: int = typer.Option(42, "--seed", help="Deterministic demo seed"),
    file: str | None = typer.Option(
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
    file: str | None = typer.Option(
        None,
        "--file",
        help="Path to JSON or CSV file containing multi-state order records",
    ),
    registered: Annotated[
        list[str] | None,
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

    registered_states: list[str] | None = None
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
    file: str | None = typer.Option(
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
    file: str | None = typer.Option(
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
    file: str | None = typer.Option(
        None,
        "--file",
        help="Path to JSON file containing accounting period_data",
    ),
    shop: str = typer.Option("our shop", "--shop", help="Shop display name"),
    html_out: str | None = typer.Option(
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
        shop_arg: str | None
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

        written_html_path: str | None = None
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


def rebalance_command(
    demo: bool = typer.Option(
        True,
        "--demo/--no-demo",
        help="Plan transfers for built-in 4-warehouse x 4-SKU demo network",
    ),
    seed: int = typer.Option(42, "--seed", help="Deterministic demo seed"),
    file: str | None = typer.Option(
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


def ar_aging_command(
    demo: bool = typer.Option(
        True,
        "--demo/--no-demo",
        help="Audit built-in 6-account, 10-invoice B2B wholesale AR demo ledger",
    ),
    seed: int = typer.Option(42, "--seed", help="Deterministic demo seed"),
    file: str | None = typer.Option(
        None,
        "--file",
        help='Path to JSON file ({"accounts": [...], "invoices": [...]} or invoice list) or CSV',
    ),
    as_of: str | None = typer.Option(
        None,
        "--as-of",
        help="Valuation date in ISO format YYYY-MM-DD (overrides ledger as_of_date)",
    ),
    credit_sales: float | None = typer.Option(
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
    file: str | None = typer.Option(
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


def budget_variance_command(
    demo: bool = typer.Option(
        True,
        "--demo/--no-demo",
        help="Analyze built-in FY 2026 YTD Q3 DTC operating budget & 4-SKU price/volume demo",
    ),
    seed: int = typer.Option(42, "--seed", help="Deterministic demo seed"),
    file: str | None = typer.Option(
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
        shop_arg: str | None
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
    file: str | None = typer.Option(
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


def _normalize_bool_csv_cell(value: Any) -> Any:
    """Convert standard CSV boolean strings (`true`/`false`/`1`/`0`/`yes`/`no`) without masking invalid strings."""
    if not isinstance(value, str):
        return value
    low = value.strip().lower()
    if low in {"true", "1", "yes"}:
        return True
    if low in {"false", "0", "no"}:
        return False
    return value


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
    file: str | None = typer.Option(
        None,
        "--file",
        help='Path to JSON file ({"employees": [...]} or employee list) or CSV of employees',
    ),
    net_revenue: float | None = typer.Option(
        None,
        "--net-revenue",
        help="Optional period net revenue (USD >= 0) for Payroll % of Revenue & Rev/FTE",
    ),
    gross_profit: float | None = typer.Option(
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
        shop_arg: str | None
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
    file: str | None = typer.Option(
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


def _load_json_object_file(path: str, *, kind: str) -> dict[str, Any]:
    """Load a JSON object file for CLI input, raising clean ValueError on missing/invalid content."""
    p = Path(path).expanduser()
    if not p.exists() or not p.is_file():
        raise ValueError(f"{kind} file not found: {p}")
    try:
        raw = json.loads(p.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise ValueError(f"Invalid {kind} JSON in {p}: {exc}") from exc
    if not isinstance(raw, dict):
        raise ValueError(f"{kind} JSON file must contain a JSON object: {p}")
    return raw


def cap_table_command(
    demo: bool = typer.Option(
        True,
        "--demo/--no-demo",
        help="Simulate built-in Series A cap table (2 YC Post-Money SAFEs, Bridge Note & Option Pool Shuffle)",
    ),
    input_file: str | None = typer.Option(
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
    pre_money: float | None = typer.Option(
        None,
        "--pre-money",
        help="Override pre-money valuation in USD (> 0)",
    ),
    new_money: float | None = typer.Option(
        None,
        "--new-money",
        help="Override new money invested in USD (>= 0)",
    ),
    pool_pct: float | None = typer.Option(
        None,
        "--pool-pct",
        help="Override target post-closing unallocated option pool % (0 <= pct < 100)",
    ),
    liq_multiple: float | None = typer.Option(
        None,
        "--liq-multiple",
        help="Override liquidation preference multiple (>= 0, e.g. 1.0, 2.0)",
    ),
    participating: bool | None = typer.Option(
        None,
        "--participating/--non-participating",
        help="Override participating preferred (double-dip) liquidation preference",
    ),
    exits: str | None = typer.Option(
        None,
        "--exits",
        help="Optional comma-separated exit valuations in USD (e.g. '8000000,20000000,50000000')",
    ),
    seed: int = typer.Option(42, "--seed", help="Deterministic demo seed"),
    json_out: bool = typer.Option(False, "--json", help="Emit machine-readable JSON"),
    markdown: bool = typer.Option(False, "--markdown", help="Render GFM Markdown report"),
    out: str | None = typer.Option(
        None,
        "--out",
        help="Optional output file path to write JSON, Markdown, or terminal report",
    ),
) -> None:
    """CAP-TABLE: startup cap table, SAFE/note dilution, option-pool shuffle & 0c exit waterfall ($0)."""
    from decimal import Decimal

    from omni_one.infra.store import atomic_write_text
    from omni_one.packs.cap_table import (
        format_cap_table_markdown,
        simulate_cap_table,
    )
    from omni_one.sdk.ops_sidecars import _render_cap_table_terminal

    _ = seed
    try:
        exits_list: list[float | Decimal] | None = None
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

    if json_out:
        rendered = json.dumps(report, indent=2, sort_keys=True, default=str) + "\n"
    elif markdown:
        rendered = str(report.get("rendered_markdown") or format_cap_table_markdown(report))
    else:
        rendered = _render_cap_table_terminal(report)

    if out:
        out_path = atomic_write_text(Path(out).expanduser(), rendered)
        if json_out:
            typer.echo(rendered, nl=False)
        else:
            console.print(f"[green]wrote {out_path}[/green]")
        return
    typer.echo(rendered, nl=False)


def intercompany_command(
    demo: bool = typer.Option(
        True,
        "--demo/--no-demo",
        help="Consolidate built-in 3-entity holding group (US-OPCO USD, UK-SUBCO GBP, IP-HOLDCO USD)",
    ),
    input_file: str | None = typer.Option(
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
    out: str | None = typer.Option(
        None,
        "--out",
        help="Optional output file path to write JSON, Markdown, or terminal report",
    ),
) -> None:
    """INTERCOMPANY: multi-entity ASC 830 FX translation, ASC 810 eliminations & 5-way 0c consolidation ($0)."""
    from omni_one.infra.store import atomic_write_text
    from omni_one.packs.intercompany_consolidation import (
        consolidate_intercompany,
        format_intercompany_markdown,
    )
    from omni_one.sdk.ops_sidecars import _render_intercompany_terminal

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

    if json_out:
        rendered = json.dumps(report, indent=2, sort_keys=True, default=str) + "\n"
    elif markdown:
        rendered = str(report.get("rendered_markdown") or format_intercompany_markdown(report))
    else:
        rendered = _render_intercompany_terminal(report)

    if out:
        out_path = atomic_write_text(Path(out).expanduser(), rendered)
        if json_out:
            typer.echo(rendered, nl=False)
        else:
            console.print(f"[green]wrote {out_path}[/green]")
        return
    typer.echo(rendered, nl=False)


def debt_covenants_command(
    demo: bool = typer.Option(
        True,
        "--demo/--no-demo",
        help="Audit built-in 4-facility corporate debt portfolio (Term Loan, SOFR Revolver, Shopify Capital RBF, ASC 842 Lease)",
    ),
    input_file: str | None = typer.Option(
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
    out: str | None = typer.Option(
        None,
        "--out",
        help="Optional output file path to write JSON, Markdown, or terminal report",
    ),
) -> None:
    """DEBT-COVENANTS: exact 0c debt amortization, bank covenants, RBF APR & SOFR rate-shock stress ($0)."""
    from omni_one.infra.store import atomic_write_text
    from omni_one.packs.debt_covenants import (
        audit_debt_covenants,
        format_debt_covenants_markdown,
    )
    from omni_one.sdk.ops_sidecars import _render_debt_covenants_terminal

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

    if json_out:
        rendered = json.dumps(report, indent=2, sort_keys=True, default=str) + "\n"
    elif markdown:
        rendered = str(report.get("rendered_markdown") or format_debt_covenants_markdown(report))
    else:
        rendered = _render_debt_covenants_terminal(report)

    if out:
        out_path = atomic_write_text(Path(out).expanduser(), rendered)
        if json_out:
            typer.echo(rendered, nl=False)
        else:
            console.print(f"[green]wrote {out_path}[/green]")
        return
    typer.echo(rendered, nl=False)


def rev_rec_command(
    demo: bool = typer.Option(
        True,
        "--demo/--no-demo",
        help="Run built-in 4-contract ASC 606 multi-element deferred revenue waterfall (report_period 2026-12)",
    ),
    input_file: str | None = typer.Option(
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
    out: str | None = typer.Option(
        None,
        "--out",
        help="Optional output file path to write JSON, Markdown, or terminal report",
    ),
) -> None:
    """REV-REC: ASC 606 Hamilton SSP allocation, deferred revenue waterfall & ST/LT liability split ($0)."""
    from omni_one.infra.store import atomic_write_text
    from omni_one.packs.rev_rec import (
        format_rev_rec_markdown,
        run_rev_rec_waterfall,
    )
    from omni_one.sdk.ops_sidecars import _render_rev_rec_terminal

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

    if json_out:
        rendered = json.dumps(report, indent=2, sort_keys=True, default=str) + "\n"
    elif markdown:
        rendered = str(report.get("rendered_markdown") or format_rev_rec_markdown(report))
    else:
        rendered = _render_rev_rec_terminal(report)

    if out:
        out_path = atomic_write_text(Path(out).expanduser(), rendered)
        if json_out:
            typer.echo(rendered, nl=False)
        else:
            console.print(f"[green]wrote {out_path}[/green]")
        return
    typer.echo(rendered, nl=False)


def treasury_sweep_command(
    demo: bool = typer.Option(
        True,
        "--demo/--no-demo",
        help="Optimize built-in $1.45M multi-bank corporate cash portfolio & US T-Bill ladder",
    ),
    input_file: str | None = typer.Option(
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
    state_tax_pct: float | None = typer.Option(
        None,
        "--state-tax-pct",
        help="Optional marginal state income tax rate override % (e.g. 9.3 for CA Treasury state-tax exemption)",
    ),
    federal_tax_pct: float | None = typer.Option(
        None,
        "--federal-tax-pct",
        help="Optional marginal federal income tax rate override % (e.g. 24.0)",
    ),
    seed: int = typer.Option(42, "--seed", help="Deterministic demo seed"),
    json_out: bool = typer.Option(False, "--json", help="Emit machine-readable JSON"),
    markdown: bool = typer.Option(False, "--markdown", help="Render GFM Markdown report"),
    out: str | None = typer.Option(
        None,
        "--out",
        help="Optional output file path to write JSON, Markdown, or terminal report",
    ),
) -> None:
    """TREASURY-SWEEP: 0c FDIC $250k per-charter sweep, T+0 liquidity floor & ACT/360 US T-Bill ladder ($0)."""
    from omni_one.infra.store import atomic_write_text
    from omni_one.packs.treasury_sweep import (
        format_treasury_sweep_markdown,
        optimize_treasury_sweep,
    )
    from omni_one.sdk.ops_sidecars import _render_treasury_sweep_terminal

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

    if json_out:
        rendered = json.dumps(report, indent=2, sort_keys=True, default=str) + "\n"
    elif markdown:
        rendered = str(report.get("rendered_markdown") or format_treasury_sweep_markdown(report))
    else:
        rendered = _render_treasury_sweep_terminal(report)

    if out:
        out_path = atomic_write_text(Path(out).expanduser(), rendered)
        if json_out:
            typer.echo(rendered, nl=False)
        else:
            console.print(f"[green]wrote {out_path}[/green]")
        return
    typer.echo(rendered, nl=False)


def inventory_costing_command(
    demo: bool = typer.Option(
        True,
        "--demo/--no-demo",
        help="Audit built-in 3-SKU ASC 330 inventory costing fixture (FIFO / LIFO / WAC + LCNRV write-downs)",
    ),
    input_file: str | None = typer.Option(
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
    tax_rate_pct: float | None = typer.Option(
        None,
        "--tax-rate-pct",
        help="Optional marginal tax rate override % (0-100) for LIFO Reserve tax-shield math",
    ),
    seed: int = typer.Option(42, "--seed", help="Deterministic demo seed"),
    json_out: bool = typer.Option(False, "--json", help="Emit machine-readable JSON"),
    markdown: bool = typer.Option(False, "--markdown", help="Render GFM Markdown report"),
    out: str | None = typer.Option(
        None,
        "--out",
        help="Optional output file path to write JSON, Markdown, or terminal report",
    ),
) -> None:
    """INVENTORY-COSTING: ASC 330 perpetual FIFO/LIFO/WAC COGS, LIFO Reserve & LCNRV audit ($0)."""
    from omni_one.infra.store import atomic_write_text
    from omni_one.packs.inventory_costing import (
        audit_inventory_costing,
        format_inventory_costing_markdown,
    )
    from omni_one.sdk.ops_sidecars import _render_inventory_costing_terminal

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

    if json_out:
        rendered = json.dumps(report, indent=2, sort_keys=True, default=str) + "\n"
    elif markdown:
        rendered = str(report.get("rendered_markdown") or format_inventory_costing_markdown(report))
    else:
        rendered = _render_inventory_costing_terminal(report)

    if out:
        out_path = atomic_write_text(Path(out).expanduser(), rendered)
        if json_out:
            typer.echo(rendered, nl=False)
        else:
            console.print(f"[green]wrote {out_path}[/green]")
        return
    typer.echo(rendered, nl=False)


def tax_provision_command(
    demo: bool = typer.Option(
        True,
        "--demo/--no-demo",
        help="Compute built-in C-Corp ASC 740 tax provision, IRC §41 R&D credit & IRC §6655 safe-harbor fixture",
    ),
    input_file: str | None = typer.Option(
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
    federal_rate_pct: float | None = typer.Option(
        None,
        "--federal-rate-pct",
        help="Optional federal statutory corporate tax rate override % (0-100, default 21.0)",
    ),
    state_rate_pct: float | None = typer.Option(
        None,
        "--state-rate-pct",
        help="Optional blended state/local corporate tax rate override % (0-100)",
    ),
    seed: int = typer.Option(42, "--seed", help="Deterministic demo seed"),
    json_out: bool = typer.Option(False, "--json", help="Emit machine-readable JSON"),
    markdown: bool = typer.Option(False, "--markdown", help="Render GFM Markdown report"),
    out: str | None = typer.Option(
        None,
        "--out",
        help="Optional output file path to write JSON, Markdown, or terminal report",
    ),
) -> None:
    """TAX-PROVISION: ASC 740 Schedule M-1, DTA/DTL, ETR bridge, IRC §41 R&D credit & IRC §6655 safe harbor ($0)."""
    from omni_one.infra.store import atomic_write_text
    from omni_one.packs.tax_provision import (
        compute_tax_provision,
        format_tax_provision_markdown,
    )
    from omni_one.sdk.ops_sidecars import _render_tax_provision_terminal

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

    if json_out:
        rendered = json.dumps(report, indent=2, sort_keys=True, default=str) + "\n"
    elif markdown:
        rendered = str(report.get("rendered_markdown") or format_tax_provision_markdown(report))
    else:
        rendered = _render_tax_provision_terminal(report)

    if out:
        out_path = atomic_write_text(Path(out).expanduser(), rendered)
        if json_out:
            typer.echo(rendered, nl=False)
        else:
            console.print(f"[green]wrote {out_path}[/green]")
        return
    typer.echo(rendered, nl=False)


def board_pack_command(
    demo: bool = typer.Option(
        True,
        "--demo/--no-demo",
        help="Orchestrate all 8 canonical deterministic engines into a Merkle-of-Merkles Board Pack",
    ),
    input_file: str | None = typer.Option(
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
    html_out: str | None = typer.Option(
        None,
        "--html-out",
        help="Optional output path to write zero-CDN strict-CSP board_pack.html",
    ),
    seed: int = typer.Option(42, "--seed", help="Deterministic demo seed"),
    json_out: bool = typer.Option(False, "--json", help="Emit machine-readable JSON"),
    markdown: bool = typer.Option(False, "--markdown", help="Render GFM Markdown report"),
    out: str | None = typer.Option(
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
    from omni_one.sdk.ops_sidecars import _render_board_pack_terminal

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

        written_html_path: str | None = None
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


def register_sidecars(app: typer.Typer) -> None:
    """Register pure-sidecar CLI commands onto `app`."""
    app.command()(prove)
    app.command()(digest)
    app.command()(ledger)
    app.command()(diff)
    app.command(name="audit-packet")(audit_packet)
    app.command(name="fx")(fx_command)
    app.command(name="sentinel")(sentinel_command)
    app.command(name="notify")(notify_command)
    app.command(name="fee-audit")(fee_audit_command)
    app.command(name="portfolio")(portfolio_command)
    app.command(name="runway")(runway_command)
    app.command(name="cohorts")(cohorts_command)
    app.command(name="tax-season")(tax_season_command)
    app.command(name="pricing")(pricing_command)
    app.command(name="landed-cost")(landed_cost_command)
    app.command(name="dead-stock")(dead_stock_command)
    app.command(name="ad-roas")(ad_roas_command)
    app.command(name="cfo")(cfo_command)
    app.command(name="subscriptions")(subscriptions_command)
    app.command(name="nexus")(nexus_command)
    app.command(name="payouts")(payouts_command)
    app.command(name="chargebacks")(chargebacks_command)
    app.command(name="statements")(statements_command)
    app.command(name="rebalance")(rebalance_command)
    app.command(name="ar-aging")(ar_aging_command)
    app.command(name="promo-audit")(promo_audit_command)
    app.command(name="budget-variance")(budget_variance_command)
    app.command(name="suppliers")(suppliers_command)
    app.command(name="payroll")(payroll_command)
    app.command(name="shipping-audit")(shipping_audit_command)
    app.command(name="cap-table")(cap_table_command)
    app.command(name="intercompany")(intercompany_command)
    app.command(name="debt-covenants")(debt_covenants_command)
    app.command(name="rev-rec")(rev_rec_command)
    app.command(name="treasury-sweep")(treasury_sweep_command)
    app.command(name="inventory-costing")(inventory_costing_command)
    app.command(name="tax-provision")(tax_provision_command)
    app.command(name="board-pack")(board_pack_command)


__all__ = [
    "ad_roas_command",
    "ar_aging_command",
    "audit_packet",
    "board_pack_command",
    "budget_variance_command",
    "cap_table_command",
    "cfo_command",
    "chargebacks_command",
    "cohorts_command",
    "dead_stock_command",
    "debt_covenants_command",
    "diff",
    "digest",
    "fee_audit_command",
    "fx_command",
    "intercompany_command",
    "inventory_costing_command",
    "landed_cost_command",
    "ledger",
    "nexus_command",
    "notify_command",
    "payouts_command",
    "payroll_command",
    "portfolio_command",
    "pricing_command",
    "promo_audit_command",
    "prove",
    "rebalance_command",
    "register_sidecars",
    "rev_rec_command",
    "runway_command",
    "sentinel_command",
    "shipping_audit_command",
    "statements_command",
    "subscriptions_command",
    "suppliers_command",
    "tax_provision_command",
    "tax_season_command",
    "treasury_sweep_command",
]
