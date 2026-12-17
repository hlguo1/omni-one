"""Core operational CLI commands for Omni-One (`doctor`, `version`, `completion`, `briefing`, `close`, `verify`, `simulate`, `history`, `onboard`, `watch`, `checklist`, `done`, `serve`, `evaluate`, etc.)."""
from __future__ import annotations

import contextlib
import json
import os
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional, Any

import typer
from rich.panel import Panel

from omni_one.cli_commands.common import (
    _build_demo_close_bundle_mem,
    _load_events_or_demo,
    _print_table,
    _render_checklist_table,
    _seller_mods,
    console,
)


def doctor(
    json_out: bool = typer.Option(False, "--json", help="Emit machine-readable JSON diagnostics"),
):
    """Check python, deps, OCR, folders."""
    import shutil

    py_ver = sys.version.split()[0]
    tesseract_path = shutil.which("tesseract")
    duckdb_path = os.getenv("DUCKDB_PATH", "./data/omni.duckdb")
    audit_path = os.getenv("AUDIT_PATH", "./data/audit.jsonl")

    rows: list[tuple[str, str]] = [
        ("python", py_ver),
        ("tesseract", tesseract_path or "MISSING (brew install tesseract / apt-get install tesseract-ocr)"),
        ("DUCKDB_PATH", duckdb_path),
        ("AUDIT_PATH", audit_path),
    ]
    deps: dict[str, str] = {}
    for mod in ["fastapi", "pandas", "duckdb", "PIL", "matplotlib", "sklearn"]:
        try:
            __import__(mod if mod != "PIL" else "PIL.Image")
            rows.append((f"dep:{mod}", "ok"))
            deps[mod] = "ok"
        except Exception as e:
            rows.append((f"dep:{mod}", f"MISSING: {e}"))
            deps[mod] = f"MISSING: {e}"

    smoke_ok = False
    smoke_records = 0
    smoke_bypassed: Optional[bool ] = None
    smoke_error: Optional[str ] = None
    try:
        from omni_one.core.cache import SemanticCache
        from omni_one.core.data_processing_pipeline import MultiLayerDataPipeline
        from omni_one.core.model_router import ModelRouter

        pipe = MultiLayerDataPipeline(model_router=ModelRouter(), cache=SemanticCache())
        res, _ = pipe.process_batch(
            [{"timestamp": "2024-01-01", "source": "doctor", "entity_id": "d1", "value": "hello", "metadata": {}}]
        )
        smoke_ok = True
        smoke_records = len(res)
        smoke_bypassed = bool(res[0].llm_bypassed)
    except Exception as e:
        smoke_error = str(e)

    if json_out:
        diag = {
            "ok": all(v == "ok" for v in deps.values()) and smoke_ok,
            "edition": "4.1.0",
            "python": py_ver,
            "tesseract": tesseract_path or "MISSING",
            "tesseract_available": bool(tesseract_path),
            "duckdb_path": duckdb_path,
            "audit_path": audit_path,
            "dependencies": deps,
            "pipeline_smoke": {
                "ok": smoke_ok,
                "records": smoke_records,
                "llm_bypassed": smoke_bypassed,
                "error": smoke_error,
            },
            "checks": [{"check": k, "status": v} for k, v in rows],
        }
        typer.echo(json.dumps(diag, indent=2, sort_keys=True))
        return

    console.print("[bold]omni-one doctor[/bold] ($0 local-first)")
    _print_table(("check", "status"), [(k, str(v)[:90]) for k, v in rows])
    # quick pipeline smoke
    if smoke_ok:
        console.print(f"[green]pipeline smoke OK: {smoke_records} record(s), bypass={smoke_bypassed}[/green]")
    else:
        console.print(f"[yellow]pipeline smoke skipped: {smoke_error}[/yellow]")


def version_command(
    json_out: bool = typer.Option(False, "--json", help="Emit machine-readable version metadata JSON"),
) -> None:
    """VERSION: print Omni-One edition, package, MCP, VCP, and runtime metadata."""
    import platform as _platform

    import omni_one
    from omni_one.core.proof import VCP_VERSION
    from omni_one.mcp_server import MCP_RESOURCE_TEMPLATES, MCP_RESOURCES, SERVER_INFO, TOOLS

    info: dict[str, Any] = {
        "package_version": str(getattr(omni_one, "__version__", "1.0.0")),
        "edition": "4.1.0",
        "mcp_version": str(SERVER_INFO["version"]),
        "mcp_tools": len(TOOLS),
        "mcp_resources": len(MCP_RESOURCES) + len(MCP_RESOURCE_TEMPLATES),
        "vcp_version": VCP_VERSION,
        "python": _platform.python_version(),
        "platform": _platform.platform(),
        "closes": 12,
    }
    if json_out:
        typer.echo(json.dumps(info, indent=2, sort_keys=True))
        return
    typer.echo(
        f"omni-one v{info['edition']} (pkg {info['package_version']}) | "
        f"MCP {info['mcp_version']} ({info['mcp_tools']} tools, {info['mcp_resources']} resources) | "
        f"{info['vcp_version']} | {info['closes']} closes | Python {info['python']}"
    )


def _run_completion(
    shell: str,
    install_hint_flag: bool,
    target_app: Optional[typer.Typer ] = None,
) -> None:
    from omni_one.packs.shell_completion import (
        collect_cli_commands,
        generate_completion_script,
        install_hint,
    )

    try:
        if install_hint_flag:
            typer.echo(install_hint(shell))
            return
        commands = collect_cli_commands(target_app)
        script = generate_completion_script(shell, commands=commands)
    except ValueError as exc:
        console.print(f"[red]{exc}[/red]")
        raise typer.Exit(code=1) from exc

    typer.echo(script, nl=False)


def completion_command(
    shell: str = typer.Argument("bash", help="Shell: bash|zsh|fish"),
    install_hint_flag: bool = typer.Option(
        False, "--install-hint", help="Print 1-line copy-paste shell install snippet"
    ),
) -> None:
    """COMPLETION: generate dynamic shell completion scripts for bash, zsh, or fish."""
    _run_completion(shell, install_hint_flag, target_app=None)


def demo(seed: int = 42):
    """Run Seller OS demo (golden KPIs) and print briefing."""
    briefing(folder=None, demo=True, seed=seed, json_out=None)


def briefing(
    folder: Optional[str ] = typer.Option(None),
    demo: bool = typer.Option(False),
    seed: int = 42,
    json_out: Optional[str ] = typer.Option(None, "--json"),
):
    """Build Seller briefing: true profit, stockout, alerts, draft."""
    _, build, _ = _seller_mods()
    events, report, _ = _load_events_or_demo(folder, demo, seed)
    b = build(events)
    k = b["kpis"]
    console.print(f"[bold]SELLER BRIEFING[/bold] {report}")
    console.print(
        f"GMV ${k['gmv']:.2f}  Fees ${k['fees']:.2f}  Net ${k['net']:.2f}  "
        f"True Profit ${k['true_profit']:.2f}  Margin {k['margin_pct']:.1f}%"
    )
    console.print(
        f"Orders {k['orders']}  Best {k['best_seller']['product']} ({k['best_seller']['qty']})  "
        f"At-risk {k['at_risk']}  Stockout {k['stockout_risk']}"
    )
    for a in b["alerts"]:
        console.print(f"  [{a['severity']}] {a['message']}")
    for i, act in enumerate(b["actions"], 1):
        console.print(f"  {i}. {act}")
    if json_out:
        Path(json_out).write_text(json.dumps(b, indent=2, default=str))
        console.print(f"[green]wrote {json_out}[/green]")


def scenarios(folder: Optional[str ] = typer.Option(None), demo: bool = typer.Option(False), seed: int = 42):
    """Run 12 Seller scenarios -> ranked Workshop decisions."""
    events, _, _ = _load_events_or_demo(folder, demo, seed)
    from omni_one.packs.seller_scenarios import run_all_scenarios

    scen = run_all_scenarios(events)
    console.print(f"[bold]SCENARIOS[/bold] total={scen['total']} by={scen['by_scenario']}")
    for d in scen["decisions"][:15]:
        console.print(f"  [{d.get('severity', '?')}] {d.get('scenario_id')}: {d.get('title', '')[:100]}")
        if d.get("evidence"):
            console.print(f"    ↳ {str(d['evidence'][0])[:100]}")


def operations(demo: bool = typer.Option(True), seed: int = 42):
    """Full methodology loop: briefing -> ontology -> workshop -> AIP -> audit."""
    from omni_one.engine.aip import AIPLogic
    from omni_one.engine.governance import AuditLog, ingest_ontology_edits, ingest_workshop
    from omni_one.engine.ontology import ObjectInstance, ObjectTypeDef, Ontology, PropertyDef
    from omni_one.engine.workshop import WorkshopApp
    from omni_one.packs.seller_os import (
        build_seller_briefing,
        ingest_seller_folder,
        make_seller_demo_folder,
    )

    with tempfile.TemporaryDirectory() as tmp:
        demo_folder = make_seller_demo_folder(Path(tmp) / "seller_demo", seed=seed)
        events, _ = ingest_seller_folder(demo_folder)
        b = build_seller_briefing(events)
        onto = Ontology("seller-ops")
        onto.define_object_type(
            ObjectTypeDef(
                api_name="Product",
                display_name="Product",
                primary_key="sku",
                title_property="name",
                properties=[
                    PropertyDef(name="sku", type="string", required=True),
                    PropertyDef(name="name", type="string", required=True),
                ],
            )
        )
        seen: set[str] = set()
        for prod in (b.get("chart", {}) or {}).get("data", {}).get("labels", [])[:6]:
            if prod in seen:
                continue
            seen.add(prod)
            sku = "".join(c for c in prod if c.isalnum())[:8] or f"P{len(seen)}"
            with contextlib.suppress(Exception):
                onto.create_object(
                    ObjectInstance(object_type="Product", primary_key=sku, properties={"sku": sku, "name": prod})
                )
        wapp = WorkshopApp(onto, "seller-daily")
        try:
            from omni_one.packs.seller_scenarios import run_all_scenarios, scenarios_to_workshop

            scen = run_all_scenarios(events)
            scenarios_to_workshop(scen, wapp)
        except Exception:
            wapp.build_seller_queue(b)
        _logic = AIPLogic(onto, "seller-ops")
        audit = AuditLog("seller-ops")
        ingest_workshop(audit, wapp)
        ingest_ontology_edits(audit, onto)
        console.print(f"KPIs={b['kpis']} workshop={wapp.stats()} audit={audit.stats()} verified={audit.verify()}")


def export(
    folder: Optional[str ] = typer.Option(None),
    demo: bool = typer.Option(False),
    seed: int = 42,
    out: str = "briefing.csv",
):
    """Export briefing KPIs + actions to CSV (for sheets/accounting)."""
    _, build, _ = _seller_mods()
    events, _, _ = _load_events_or_demo(folder, demo, seed)
    b = build(events)
    from omni_one.packs.seller_export import briefing_to_csv

    Path(out).write_text(briefing_to_csv(b))
    console.print(f"[green]wrote {out}[/green]")


def close(
    folder: Optional[str ] = typer.Option(None),
    demo: bool = typer.Option(False),
    seed: int = 42,
    out: str = typer.Option("./close_today"),
    shop: str = typer.Option("our shop"),
    locale: str = typer.Option("en", help="Reply/PO draft language: en|es|zh|fr|de (numbers never change)"),
    budget: Optional[float ] = typer.Option(None, "--budget", help="Optional cash budget (USD) for optimal reorder allocation"),
    remember: bool = typer.Option(False, "--remember", help="Record close into longitudinal DuckDB/JSON chain & supplier cost catalog"),
):
    """DAILY CLOSE: 5-min ritual — profit, SKU P&L, reorders+PO, replies, leaks, VCP proof -> bundle."""
    _, build, _ = _seller_mods()
    events, _, p = _load_events_or_demo(folder, demo, seed)
    b = build(events)
    from omni_one.packs.seller_close import build_daily_close, write_close_bundle
    from omni_one.packs.seller_scenarios import run_all_scenarios

    scen = run_all_scenarios(events)
    c = build_daily_close(
        events,
        b,
        scen,
        shop=shop,
        locale=locale,
        source_folder=p,
        cash_budget_usd=budget,
        remember=remember,
    )
    paths = write_close_bundle(c, out, events=events, source_folder=p)
    hs = c.get("health_score") or {}
    pf = c.get("proof") or {}
    pb = (c.get("profit_playbooks") or {}).get("top_play")
    console.print(f"[bold]DAILY CLOSE {c['date']}[/bold] — {c['headline']}")
    console.print(
        f"  Health: [bold]{hs.get('score', '—')}/100 ({hs.get('grade', '?')})[/bold] · "
        f"VCP Proof: digest=[cyan]{str(pf.get('close_digest', ''))[:12]}[/cyan] "
        f"root=[cyan]{str(pf.get('evidence_root', ''))[:12]}[/cyan] "
        f"claims={pf.get('claim_count', 0)}"
    )
    if pb:
        console.print(f"  Top profit lever: [green]+${pb['period_upside_usd']:.2f}/period[/green] — {pb['title']}")
    if c.get("memory") and (c["memory"].get("what_changed") or {}).get("summary"):
        console.print(
            f"  Memory: {c['memory']['what_changed']['summary']} "
            f"(streak={c['memory'].get('streak', {}).get('zero_risk_current', 0)}d)"
        )
    for t in c["do_today"]:
        console.print(f"  • {t}")
    console.print(f"[green]wrote {len(paths)} files -> {out}/[/green] {sorted(paths.values())}")


def verify(
    close_dir: str = typer.Argument(..., help="Close bundle directory containing close.json + proof.json"),
    folder: Optional[str ] = typer.Option(None, "--folder", help="Optional raw source folder to verify file hashes + [file:line] citations"),
    recompute: bool = typer.Option(False, "--recompute", help="Re-run deterministic close on --folder and assert bit-for-bit parity"),
    prev_chain: Optional[str ] = typer.Option(None, "--prev-chain", help="Expected previous close chain_hash"),
    expected_chain_hash: Optional[str ] = typer.Option(None, "--expected-chain-hash", help="External anchor chain_hash for independent tamper verification"),
):
    """VCP VERIFY: cryptographically verify a close bundle against its SHA-256 Merkle proof."""
    from omni_one.core.proof import verify_close_bundle

    res = verify_close_bundle(
        close_dir,
        source_folder=folder,
        expected_prev_chain=prev_chain,
        recompute=recompute,
        expected_chain_hash=expected_chain_hash,
    )
    _print_table(
        ("check", "status", "detail"),
        [
            (ch["name"], "[green]PASS[/green]" if ch["ok"] else "[red]FAIL[/red]", str(ch["detail"])[:90])
            for ch in res.get("checks", [])
        ],
    )
    if res.get("trust_scope"):
        console.print(f"  Trust scope: [cyan]{res['trust_scope']}[/cyan]")
    if res["verified"]:
        console.print(f"[bold green]{res['summary']}[/bold green]")
    else:
        console.print(f"[bold red]{res['summary']}[/bold red]")
        raise typer.Exit(1)


def simulate(
    folder: Optional[str ] = typer.Option(None),
    demo: bool = typer.Option(False),
    seed: int = 42,
    shop: str = typer.Option("our shop"),
    price_lift: float = typer.Option(5.0, "--price-lift", help="Price adjustment %"),
    cogs_cut: float = typer.Option(10.0, "--cogs-cut", help="Supplier COGS reduction %"),
    shift_direct: float = typer.Option(30.0, "--shift-direct", help="% marketplace volume shifted to direct checkout"),
    ship_recover: float = typer.Option(50.0, "--ship-recover", help="% shipping subsidy recovered"),
    elasticity: float = typer.Option(-0.5, "--elasticity", help="Price demand elasticity (<= 0)"),
    budget: Optional[float ] = typer.Option(None, "--budget", help="Working-capital cash cap (USD) for reorder optimizer"),
):
    """WHAT-IF SIMULATOR: deterministic counterfactual profit recovery & cash-constrained reorder plan."""
    _, build, _ = _seller_mods()
    events, _, p = _load_events_or_demo(folder, demo, seed)
    from omni_one.packs.seller_close import build_daily_close
    from omni_one.packs.seller_scenarios import run_all_scenarios
    from omni_one.packs.unit_economics import simulate_what_if

    c = build_daily_close(events, build(events), run_all_scenarios(events), shop=shop, source_folder=p)
    sim = simulate_what_if(
        events,
        c,
        price_change_pct=price_lift,
        cogs_reduction_pct=cogs_cut,
        channel_shift_to_direct_pct=shift_direct,
        shipping_recovery_pct=ship_recover,
        elasticity=elasticity,
        cash_budget_usd=budget,
    )
    b_, pr_, dl_ = sim["baseline"], sim["projected"], sim["deltas"]
    console.print(f"[bold]WHAT-IF PROFIT SIMULATOR[/bold] ({shop})")
    console.print(
        f"  Baseline Profit: ${b_['true_profit']:.2f} ({b_['margin_pct']}%)  →  "
        f"Projected: [bold green]${pr_['true_profit']:.2f} ({pr_['margin_pct']}%)[/bold green]  "
        f"(Δ {'+' if dl_['profit_delta_usd'] >= 0 else ''}${dl_['profit_delta_usd']:.2f}/period · "
        f"${dl_['annualized_profit_delta_usd']:,.2f}/yr)"
    )
    console.print(
        f"  Savings: fees=${dl_['fee_savings_usd']:.2f} · COGS=${dl_['cogs_savings_usd']:.2f} · "
        f"shipping=${dl_['shipping_savings_usd']:.2f} · complaint rescue=${dl_['rescued_risk_usd']:.2f}"
    )
    rp = sim["reorder_plan"]
    if rp["lines"]:
        console.print(
            f"  Reorder Plan: needed=${rp['total_needed_usd']:.2f} · allocated=${rp['allocated_usd']:.2f} · "
            f"protected profit=${rp['protected_profit_usd']:.2f} ({rp['blended_roi_multiple']}x ROI)"
        )


def history(shop: str = typer.Option("our shop"), limit: int = typer.Option(14)):
    """HISTORY: longitudinal close journal, margin trend, zero-risk streak & supplier cost catalog."""
    from omni_one.packs.close_memory import CloseMemory

    h = CloseMemory().get_history(shop=shop, limit=limit)
    console.print(
        f"[bold]CLOSE HISTORY[/bold] {h['shop']} · closes={h['total_closes']} · "
        f"chain_verified={h['chain']['verified']} · "
        f"zero_risk_streak={h['streak']['zero_risk_current']}d (best {h['streak']['zero_risk_best']}d) · "
        f"margin_trend={h['margin_trend']['direction']} ({h['margin_trend']['change_pts']:+.1f} pts)"
    )
    if h["series"]:
        _print_table(
            ("seq", "date", "GMV", "profit", "margin%", "at_risk", "health", "chain"),
            [
                (
                    str(s["seq"]),
                    s["date"],
                    f"${s['gmv']:.2f}",
                    f"${s['true_profit']:.2f}",
                    f"{s['margin_pct']}%",
                    f"${s['money_at_risk_usd']:.2f}",
                    str(s["health_score"]),
                    s["chain_hash"][:10],
                )
                for s in h["series"]
            ],
        )
    if h["cost_catalog"]:
        console.print(f"  Persisted Supplier Cost Catalog: {len(h['cost_catalog'])} SKU(s) remembered")


def onboard(
    shop: str = typer.Option("our shop", "--shop", help="Your shop display name"),
    workspace: str = typer.Option("./omni_workspace", "--workspace", help="Workspace directory to initialize"),
    folder: Optional[str ] = typer.Option(None, "--folder", help="Existing folder with shop CSVs/DMs/invoices"),
    demo: bool = typer.Option(False, "--demo", help="Initialize with deterministic sample shop data"),
    locale: str = typer.Option("en", "--locale", help="Draft language: en|es|zh|fr|de"),
    tax_rate: float = typer.Option(25.0, "--tax-rate", help="Estimated income tax reserve % (default 25.0)"),
    budget: Optional[float ] = typer.Option(None, "--budget", help="Optional working-capital cap (USD) for reorders"),
    non_interactive: bool = typer.Option(False, "--non-interactive", help="Skip prompts (CI / scripted safe)"),
    mcp_client: str = typer.Option("none", "--mcp-client", help="Optional MCP client setup: none|print|claude|claude-code|cursor|windsurf"),
):
    """ONBOARD: 60-second setup — workspace config, verified first close, Morning Brief HTML & checklist."""
    from omni_one.core.proof import verify_close_bundle
    from omni_one.infra.store import atomic_write_json
    from omni_one.packs.action_checklist import ActionChecklist
    from omni_one.packs.mcp_install import install_mcp_config
    from omni_one.packs.seller_close import build_daily_close, write_close_bundle
    from omni_one.packs.seller_scenarios import run_all_scenarios
    from omni_one.packs.tax_cash_reserve import compute_tax_cash_reserve

    interactive = sys.stdin.isatty() and not non_interactive
    if interactive:
        shop = str(typer.prompt("Shop name", default=shop))
        locale = str(typer.prompt("Draft locale (en|es|zh|fr|de)", default=locale))
        tax_rate = float(typer.prompt("Estimated income tax reserve %", default=tax_rate))

    ws = Path(workspace).expanduser().resolve()
    ws.mkdir(parents=True, exist_ok=True)
    closes_dir = ws / "close_today"

    ingest, build, make_demo = _seller_mods()
    if folder:
        src_dir = Path(folder).expanduser().resolve()
        if not src_dir.exists() or not src_dir.is_dir():
            console.print(f"[red]folder not found: {src_dir}[/red]")
            raise typer.Exit(2)
        used_demo = False
    else:
        src_dir = make_demo(ws / "sample_shop", seed=42)
        used_demo = True

    cfg_path = ws / "omni_workspace.json"
    workspace_cfg = {
        "schema_version": "2.1",
        "shop": shop,
        "locale": locale,
        "income_tax_rate_pct": float(tax_rate),
        "cash_budget_usd": budget,
        "source_folder": str(src_dir),
        "closes_dir": str(closes_dir),
        "demo": bool(demo or used_demo),
        "created_at": datetime.now(timezone.utc).isoformat(),
    }
    atomic_write_json(cfg_path, workspace_cfg)

    events, _ = ingest(src_dir)
    c = build_daily_close(
        events,
        build(events),
        run_all_scenarios(events),
        shop=shop,
        locale=locale,
        source_folder=src_dir,
        cash_budget_usd=budget,
        remember=True,
    )
    paths = write_close_bundle(c, closes_dir, events=events, source_folder=src_dir, include_html=True)
    v_res = verify_close_bundle(closes_dir, source_folder=src_dir, recompute=True)
    tax_res = compute_tax_cash_reserve(c, income_tax_rate_pct=tax_rate)
    ck_res = ActionChecklist().sync_from_close(shop, c, tax_reserve=tax_res)

    mcp_note = ""
    mc = (mcp_client or "none").strip().lower()
    if mc and mc != "none":
        try:
            m_res = install_mcp_config(mc)
            if mc == "print":
                mcp_note = "\nMCP snippet ready (`omni-one mcp install --client print`)"
            else:
                mcp_note = f"\nMCP installed for {mc}: {m_res.get('config_path')}"
        except ValueError as exc:
            console.print(f"[yellow]MCP setup skipped: {exc}[/yellow]")

    first_item = (ck_res.get("items") or [{}])[0].get("item_id", "<item_id>")
    v_badge = "[bold green]VERIFIED[/bold green]" if v_res.get("verified") else "[bold red]FAILED[/bold red]"
    body = (
        f"[bold]{shop}[/bold] · {c['headline']}\n"
        f"True Profit: [green]${c['kpis']['true_profit']:.2f}[/green] ({c['kpis']['margin_pct']:.1f}%) · "
        f"Safe to Spend: [cyan]${tax_res['safe_to_spend_from_period_usd']:.2f}[/cyan] · "
        f"Tax Vault: ${tax_res['total_tax_reserve_usd']:.2f}\n"
        f"VCP Proof (recompute=True): {v_badge} · {v_res.get('summary', '')}\n"
        f"Checklist: {ck_res['open_count']} open item(s) (${ck_res['total_impact_open_usd']:.2f} impact)\n"
        f"Workspace config: {cfg_path}\n"
        f"Morning Brief HTML: {paths.get('morning_brief.html', closes_dir / 'morning_brief.html')}{mcp_note}\n\n"
        f"[bold]Next steps:[/bold]\n"
        f"  1. Open Morning Brief: {paths.get('morning_brief.html')}\n"
        f"  2. Mark first action done: omni-one done {first_item} --shop \"{shop}\"\n"
        f"  3. Issue lender/CPA proof card: omni-one prove \"{closes_dir}\" --claim kpi:true_profit\n"
        f"  4. Connect Claude/Cursor MCP: omni-one mcp install --client claude"
    )
    console.print(Panel(body, title="Omni-One v2.1 Onboard Complete", border_style="green"))


def watch(
    folder: str = typer.Option(..., "--folder", help="Local shop folder to watch"),
    out: str = typer.Option("./closes", "--out", help="Output directory for verified close bundles"),
    shop: str = typer.Option("our shop", "--shop"),
    locale: str = typer.Option("en", "--locale"),
    budget: Optional[float ] = typer.Option(None, "--budget"),
    remember: bool = typer.Option(True, "--remember/--no-remember"),
    digest_html: bool = typer.Option(True, "--digest/--no-digest", help="Include morning_brief.html in close bundle"),
    interval: float = typer.Option(2.0, "--interval", help="Polling interval in seconds"),
    debounce: float = typer.Option(1.5, "--debounce", help="Debounce settlement window in seconds"),
    once: bool = typer.Option(False, "--once", help="Run a single change-detection pass and exit"),
):
    """WATCH: monitor a local shop folder and run verified Daily Close on debounced changes."""
    from omni_one.packs.watcher import run_watch_once, validate_watch_paths, watch_folder

    try:
        validate_watch_paths(folder, out)
    except ValueError as exc:
        console.print(f"[red]{exc}[/red]")
        raise typer.Exit(2) from exc

    if once:
        res = run_watch_once(
            folder,
            out,
            shop=shop,
            locale=locale,
            cash_budget_usd=budget,
            remember=remember,
            include_digest=digest_html,
        )
        if res.get("changed"):
            console.print(
                f"[bold green]CLOSED[/bold green] {shop} · {res.get('headline', '')} · "
                f"digest={str(res.get('close_digest', ''))[:12]} -> {res.get('out_dir')}"
            )
        else:
            console.print(
                f"[cyan]UNCHANGED[/cyan] {shop} · files={res.get('file_count', 0)} · "
                f"hash={str(res.get('state_hash', ''))[:12]}"
            )
        return

    def _on_cycle(cycle_res: dict[str, Any]) -> None:
        st = cycle_res.get("status", "?")
        if st == "closed":
            console.print(
                f"[green]CLOSED[/green] {shop} · {cycle_res.get('headline', '')} -> {cycle_res.get('out_dir')}"
            )
        elif st == "debouncing":
            console.print(f"[yellow]DEBOUNCING[/yellow] waiting for files in {folder} to settle…")

    console.print(f"[bold]WATCHING[/bold] {folder} -> {out} (interval={interval}s, debounce={debounce}s, Ctrl-C to stop)")
    summary = watch_folder(
        folder,
        out,
        shop=shop,
        locale=locale,
        cash_budget_usd=budget,
        remember=remember,
        include_digest=digest_html,
        poll_interval_sec=interval,
        debounce_sec=debounce,
        on_cycle=_on_cycle,
    )
    console.print(
        f"[bold]WATCH STOPPED[/bold] cycles={summary['cycles']} closes_run={summary['closes_run']} skips={summary['skips']}"
    )


def checklist(
    action: str = typer.Argument("list", help="Action: list|sync|done|undo|clear"),
    shop: str = typer.Option("our shop", "--shop"),
    item: Optional[str ] = typer.Option(None, "--item", help="Item ID or prefix (for done|undo)"),
    note: str = typer.Option("", "--note", help="Completion note (for done)"),
    from_close: Optional[str ] = typer.Option(None, "--from-close", help="Close directory or close.json path (for sync)"),
    demo: bool = typer.Option(False, "--demo", help="Sync from deterministic demo close"),
):
    """CHECKLIST: persistent per-shop Action Done-List (list|sync|done|undo|clear)."""
    from omni_one.infra.store import LocalStore
    from omni_one.packs.action_checklist import ActionChecklist
    from omni_one.packs.tax_cash_reserve import compute_tax_cash_reserve

    act = (action or "list").strip().lower()
    ck = ActionChecklist()

    if act == "list":
        _render_checklist_table(ck.list_items(shop))
        return

    if act == "sync":
        close_obj: Optional[dict[str, Any] ] = None
        if from_close:
            fp = Path(from_close).expanduser()
            c_file = fp / "close.json" if fp.is_dir() else fp
            if not c_file.exists():
                console.print(f"[red]close.json not found at {c_file}[/red]")
                raise typer.Exit(2)
            close_obj = json.loads(c_file.read_text(encoding="utf-8"))
        elif demo:
            close_obj, _ = _build_demo_close_bundle_mem(seed=42, shop=shop)
        else:
            latest = LocalStore().load_latest_close(shop)
            if latest and isinstance(latest.get("close"), dict):
                close_obj = latest["close"]
            else:
                console.print("[red]No persisted close found for this shop. Pass --demo or --from-close PATH.[/red]")
                raise typer.Exit(2)
        tax_res = compute_tax_cash_reserve(close_obj)
        summary = ck.sync_from_close(shop, close_obj, tax_reserve=tax_res)
        _render_checklist_table(summary)
        return

    if act == "done":
        if not item:
            console.print("[red]--item ITEM_ID is required for `checklist done`[/red]")
            raise typer.Exit(2)
        try:
            summary = ck.mark_done(shop, item, note=note)
        except (KeyError, ValueError) as exc:
            console.print(f"[red]{exc}[/red]")
            raise typer.Exit(2) from exc
        upd = summary.get("updated_item") or {}
        console.print(
            f"[bold green]DONE[/bold green] {upd.get('item_id')} — {upd.get('title')} "
            f"({summary['done_count']}/{summary['done_count'] + summary['open_count']}, "
            f"{summary['completion_pct']:.1f}% complete)"
        )
        return

    if act in ("undo", "open"):
        if not item:
            console.print("[red]--item ITEM_ID is required for `checklist undo`[/red]")
            raise typer.Exit(2)
        try:
            summary = ck.mark_open(shop, item)
        except (KeyError, ValueError) as exc:
            console.print(f"[red]{exc}[/red]")
            raise typer.Exit(2) from exc
        upd = summary.get("updated_item") or {}
        console.print(f"[yellow]REOPENED[/yellow] {upd.get('item_id')} — {upd.get('title')}")
        return

    if act == "clear":
        ck.clear(shop)
        console.print(f"[green]Cleared checklist for {shop}[/green]")
        return

    console.print(f"[red]Unsupported checklist action {action!r}. Use list|sync|done|undo|clear.[/red]")
    raise typer.Exit(2)


def done(
    item_id: str = typer.Argument(..., help="Checklist item ID (or unambiguous prefix) to mark done"),
    shop: str = typer.Option("our shop", "--shop"),
    note: str = typer.Option("", "--note", help="Optional completion note"),
):
    """DONE: mark a checklist action done in one command."""
    from omni_one.packs.action_checklist import ActionChecklist

    try:
        summary = ActionChecklist().mark_done(shop, item_id, note=note)
    except (KeyError, ValueError) as exc:
        console.print(f"[red]{exc}[/red]")
        raise typer.Exit(2) from exc
    upd = summary.get("updated_item") or {}
    console.print(
        f"[bold green]✓ DONE[/bold green] {upd.get('item_id')} — {upd.get('title')} · "
        f"{summary['completion_pct']:.1f}% complete · retired=${summary['retired_impact_usd']:.2f}"
    )


def serve(port: int = 5003, host: str = "0.0.0.0"):
    """Run the FastAPI server (engine + Seller OS)."""
    import uvicorn

    from omni_one.api.fastapi_app import create_omni_one_app

    console.print(f"[bold]serving omni-one on {host}:{port} ($0)[/bold] docs: http://{host}:{port}/api/docs")
    uvicorn.run(create_omni_one_app(), host=host, port=port)


def evaluate(n: int = 500):
    """Run deterministic eval harness (bypass rate, cost, latency)."""
    from omni_one.core.eval_harness import benchmark

    res = benchmark(n=n, seed=42)
    console.print_json(json.dumps(res["pipeline_metrics"], indent=2, default=str)[:2000])


def register_core_ops(app: typer.Typer) -> None:
    """Register core operations CLI commands onto `app`."""
    app.command()(doctor)
    app.command(name="version")(version_command)

    @app.command(name="completion")
    def _completion(
        shell: str = typer.Argument("bash", help="Shell: bash|zsh|fish"),
        install_hint_flag: bool = typer.Option(
            False, "--install-hint", help="Print 1-line copy-paste shell install snippet"
        ),
    ) -> None:
        """COMPLETION: generate dynamic shell completion scripts for bash, zsh, or fish."""
        _run_completion(shell, install_hint_flag, target_app=app)

    app.command()(demo)
    app.command()(briefing)
    app.command()(scenarios)
    app.command()(operations)
    app.command()(export)
    app.command()(close)
    app.command()(verify)
    app.command()(simulate)
    app.command()(history)
    app.command()(onboard)
    app.command()(watch)
    app.command()(checklist)
    app.command()(done)
    app.command()(serve)
    app.command()(evaluate)


__all__ = [
    "briefing",
    "checklist",
    "close",
    "completion_command",
    "demo",
    "doctor",
    "done",
    "evaluate",
    "export",
    "history",
    "onboard",
    "operations",
    "register_core_ops",
    "scenarios",
    "serve",
    "simulate",
    "verify",
    "version_command",
    "watch",
]
