"""
omni-one CLI — local-first, $0.
  omni-one onboard                 60-second workspace setup + verified first close + checklist
  omni-one close --demo            5-min Daily Close bundle (profit, reorders, replies, VCP proof, HTML brief)
  omni-one verify <dir>            cryptographically verify a VCP close bundle
  omni-one prove --demo            issue or verify a zero-PII selective-disclosure proof certificate
  omni-one ledger --demo           balanced double-entry general ledger & CPA exports (QBO/Xero/Beancount)
  omni-one diff --demo             cryptographic close diff & exact profit variance bridge
  omni-one audit-packet --demo     self-verifying CPA & SBA-lender audit packet (.zip / folder + verify.py)
  omni-one fx --demo --base EUR    multi-currency FX normalization, cross-border exposure & sensitivity
  omni-one sentinel --demo         longitudinal MAD/IQR/OLS Margin Sentinel early-warning drift & VCP audit
  omni-one notify --demo           deterministic Slack/Discord/Teams/Email close notification payloads
  omni-one fee-audit --demo        8-platform exact Decimal fee overcharge audit & dispute ticket generator
  omni-one portfolio --demo        multi-shop multi-currency consolidation with RFC-6962 Merkle root & ledger
  omni-one completion bash         dynamic shell completion script generator (bash|zsh|fish)
  omni-one version --json          version, MCP capability & VCP metadata
  omni-one digest --demo           generate standalone zero-CDN Morning Brief HTML
  omni-one watch --folder <dir>    watch shop folder and auto-close on debounced changes
  omni-one checklist [action]      persistent per-shop Action Done-List (list|sync|done|undo|clear)
  omni-one done <item_id>          mark a checklist item done
  omni-one mcp [serve|install|uninstall|inspect]   MCP JSON-RPC 2.0 server & desktop IDE setup
  omni-one simulate --demo         counterfactual What-If profit simulator + reorder optimizer
  omni-one history                 longitudinal close journal, streaks & supplier cost catalog
  omni-one doctor [--json]         environment + deps check
  omni-one demo                    Seller OS demo briefing (golden KPIs)
  omni-one briefing --demo         same, --folder /path --json out.json
  omni-one scenarios --demo        run 12 scenarios -> Workshop queue
  omni-one operations --demo       full loop: briefing+ontology+workshop+AIP+audit
  omni-one export --demo           briefing -> CSV KPIs + actions
  omni-one serve                   run API on :5003
  omni-one evaluate                500-record eval harness
"""
from __future__ import annotations

import contextlib
import json
import os
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import typer
from rich.console import Console
from rich.panel import Panel
from rich.table import Table

app = typer.Typer(add_completion=False, help="Omni-One — deterministic-first local intelligence ($0).")
mcp_app = typer.Typer(help="MCP server & client setup")
app.add_typer(mcp_app, name="mcp")
console = Console()


def _seller_mods():
    from omni_one.packs.seller_os import (
        build_seller_briefing,
        ingest_seller_folder,
        make_seller_demo_folder,
    )

    return ingest_seller_folder, build_seller_briefing, make_seller_demo_folder


def _resolve_folder(folder: str | None, demo: bool, seed: int) -> Path:
    _, _, make_demo = _seller_mods()
    if demo or not folder:
        tmp = Path(tempfile.mkdtemp(prefix="omni-seller-"))
        return make_demo(tmp / "seller_demo", seed=seed)
    p = Path(folder).expanduser()
    if not p.exists():
        console.print(f"[red]folder not found: {p}[/red]")
        raise typer.Exit(2)
    try:
        from omni_one.infra.security import resolve_seller_folder as _resolve

        return _resolve(str(p))
    except Exception:
        return p


def _build_demo_close_bundle_mem(
    *,
    seed: int = 42,
    shop: str = "our shop",
    locale: str = "en",
) -> tuple[dict[str, Any], dict[str, Any]]:
    """Build deterministic demo close + full VCP proof inside a self-cleaning temp dir."""
    from omni_one.core.proof import GENESIS_CHAIN, build_close_proof
    from omni_one.packs.seller_close import build_daily_close
    from omni_one.packs.seller_scenarios import run_all_scenarios

    ingest, build, make_demo = _seller_mods()
    with tempfile.TemporaryDirectory(prefix="omni-cli-demo-") as tmp:
        d = make_demo(Path(tmp) / "d", seed=seed)
        events, _ = ingest(d)
        c = build_daily_close(
            events,
            build(events),
            run_all_scenarios(events),
            shop=shop,
            locale=locale,
            source_folder=d,
        )
        prev = str(((c.get("proof") or {}).get("chain_prev")) or GENESIS_CHAIN)
        fp = build_close_proof(c, events=events, source_folder=d, chain_prev=prev)
        return c, fp


def _render_checklist_table(summary: dict[str, Any]) -> None:
    console.print(
        f"[bold]ACTION CHECKLIST[/bold] {summary['shop']} · "
        f"[yellow]{summary['open_count']} open[/yellow] · "
        f"[green]{summary['done_count']} done[/green] · "
        f"{summary['completion_pct']:.1f}% complete · "
        f"open impact=${summary['total_impact_open_usd']:.2f} · "
        f"retired=${summary['retired_impact_usd']:.2f}"
    )
    items = summary.get("items") or []
    if not items:
        console.print("  [dim]No checklist items. Run `omni-one checklist sync --demo` or `omni-one onboard`.[/dim]")
        return
    t = Table()
    t.add_column("item_id", no_wrap=True, overflow="ignore")
    t.add_column("status", no_wrap=True)
    t.add_column("prio", no_wrap=True)
    t.add_column("cat", no_wrap=True)
    t.add_column("impact", no_wrap=True)
    t.add_column("title")
    for it in items:
        st = str(it.get("status") or "open")
        st_lbl = "[green]done[/green]" if st == "done" else "[yellow]open[/yellow]"
        t.add_row(
            str(it.get("item_id") or ""),
            st_lbl,
            str(it.get("priority") or ""),
            str(it.get("category") or ""),
            f"${float(it.get('impact_usd') or 0.0):.2f}",
            str(it.get("title") or "")[:72],
        )
    console.print(t)


@app.command()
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
    smoke_bypassed: bool | None = None
    smoke_error: str | None = None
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
            "edition": "2.5.0",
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
    t = Table("check", "status")
    for k, v in rows:
        t.add_row(k, str(v)[:90])
    console.print(t)
    # quick pipeline smoke
    if smoke_ok:
        console.print(f"[green]pipeline smoke OK: {smoke_records} record(s), bypass={smoke_bypassed}[/green]")
    else:
        console.print(f"[yellow]pipeline smoke skipped: {smoke_error}[/yellow]")


@app.command(name="version")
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
        "edition": "2.5.0",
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


@app.command(name="completion")
def completion_command(
    shell: str = typer.Argument("bash", help="Shell: bash|zsh|fish"),
    install_hint_flag: bool = typer.Option(
        False, "--install-hint", help="Print 1-line copy-paste shell install snippet"
    ),
) -> None:
    """COMPLETION: generate dynamic shell completion scripts for bash, zsh, or fish."""
    from omni_one.packs.shell_completion import (
        collect_cli_commands,
        generate_completion_script,
        install_hint,
    )

    try:
        if install_hint_flag:
            typer.echo(install_hint(shell))
            return
        commands = collect_cli_commands(app)
        script = generate_completion_script(shell, commands=commands)
    except ValueError as exc:
        console.print(f"[red]{exc}[/red]")
        raise typer.Exit(code=1) from exc

    typer.echo(script, nl=False)


@app.command()
def demo(seed: int = 42):
    """Run Seller OS demo (golden KPIs) and print briefing."""
    briefing(folder=None, demo=True, seed=seed, json_out=None)


@app.command()
def briefing(
    folder: str | None = typer.Option(None),
    demo: bool = typer.Option(False),
    seed: int = 42,
    json_out: str | None = typer.Option(None, "--json"),
):
    """Build Seller briefing: true profit, stockout, alerts, draft."""
    ingest, build, _ = _seller_mods()
    p = _resolve_folder(folder, demo, seed)
    events, report = ingest(p)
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


@app.command()
def scenarios(folder: str | None = typer.Option(None), demo: bool = typer.Option(False), seed: int = 42):
    """Run 12 Seller scenarios -> ranked Workshop decisions."""
    ingest, _, _ = _seller_mods()
    p = _resolve_folder(folder, demo, seed)
    events, _ = ingest(p)
    from omni_one.packs.seller_scenarios import run_all_scenarios

    scen = run_all_scenarios(events)
    console.print(f"[bold]SCENARIOS[/bold] total={scen['total']} by={scen['by_scenario']}")
    for d in scen["decisions"][:15]:
        console.print(f"  [{d.get('severity', '?')}] {d.get('scenario_id')}: {d.get('title', '')[:100]}")
        if d.get("evidence"):
            console.print(f"    ↳ {str(d['evidence'][0])[:100]}")


@app.command()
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


@app.command()
def export(
    folder: str | None = typer.Option(None),
    demo: bool = typer.Option(False),
    seed: int = 42,
    out: str = "briefing.csv",
):
    """Export briefing KPIs + actions to CSV (for sheets/accounting)."""
    ingest, build, _ = _seller_mods()
    p = _resolve_folder(folder, demo, seed)
    events, _ = ingest(p)
    b = build(events)
    from omni_one.packs.seller_export import briefing_to_csv

    Path(out).write_text(briefing_to_csv(b))
    console.print(f"[green]wrote {out}[/green]")


@app.command()
def close(
    folder: str | None = typer.Option(None),
    demo: bool = typer.Option(False),
    seed: int = 42,
    out: str = typer.Option("./close_today"),
    shop: str = typer.Option("our shop"),
    locale: str = typer.Option("en", help="Reply/PO draft language: en|es|zh|fr|de (numbers never change)"),
    budget: float | None = typer.Option(None, "--budget", help="Optional cash budget (USD) for optimal reorder allocation"),
    remember: bool = typer.Option(False, "--remember", help="Record close into longitudinal DuckDB/JSON chain & supplier cost catalog"),
):
    """DAILY CLOSE: 5-min ritual — profit, SKU P&L, reorders+PO, replies, leaks, VCP proof -> bundle."""
    ingest, build, _ = _seller_mods()
    p = _resolve_folder(folder, demo, seed)
    events, _ = ingest(p)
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


@app.command()
def verify(
    close_dir: str = typer.Argument(..., help="Close bundle directory containing close.json + proof.json"),
    folder: str | None = typer.Option(None, "--folder", help="Optional raw source folder to verify file hashes + [file:line] citations"),
    recompute: bool = typer.Option(False, "--recompute", help="Re-run deterministic close on --folder and assert bit-for-bit parity"),
    prev_chain: str | None = typer.Option(None, "--prev-chain", help="Expected previous close chain_hash"),
):
    """VCP VERIFY: cryptographically verify a close bundle against its SHA-256 Merkle proof."""
    from omni_one.core.proof import verify_close_bundle

    res = verify_close_bundle(close_dir, source_folder=folder, expected_prev_chain=prev_chain, recompute=recompute)
    t = Table("check", "status", "detail")
    for ch in res.get("checks", []):
        mark = "[green]PASS[/green]" if ch["ok"] else "[red]FAIL[/red]"
        t.add_row(ch["name"], mark, str(ch["detail"])[:90])
    console.print(t)
    if res["verified"]:
        console.print(f"[bold green]{res['summary']}[/bold green]")
    else:
        console.print(f"[bold red]{res['summary']}[/bold red]")
        raise typer.Exit(1)


@app.command()
def simulate(
    folder: str | None = typer.Option(None),
    demo: bool = typer.Option(False),
    seed: int = 42,
    shop: str = typer.Option("our shop"),
    price_lift: float = typer.Option(5.0, "--price-lift", help="Price adjustment %"),
    cogs_cut: float = typer.Option(10.0, "--cogs-cut", help="Supplier COGS reduction %"),
    shift_direct: float = typer.Option(30.0, "--shift-direct", help="% marketplace volume shifted to direct checkout"),
    ship_recover: float = typer.Option(50.0, "--ship-recover", help="% shipping subsidy recovered"),
    elasticity: float = typer.Option(-0.5, "--elasticity", help="Price demand elasticity (<= 0)"),
    budget: float | None = typer.Option(None, "--budget", help="Working-capital cash cap (USD) for reorder optimizer"),
):
    """WHAT-IF SIMULATOR: deterministic counterfactual profit recovery & cash-constrained reorder plan."""
    ingest, build, _ = _seller_mods()
    p = _resolve_folder(folder, demo, seed)
    events, _ = ingest(p)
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


@app.command()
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
        t = Table("seq", "date", "GMV", "profit", "margin%", "at_risk", "health", "chain")
        for s in h["series"]:
            t.add_row(
                str(s["seq"]),
                s["date"],
                f"${s['gmv']:.2f}",
                f"${s['true_profit']:.2f}",
                f"{s['margin_pct']}%",
                f"${s['money_at_risk_usd']:.2f}",
                str(s["health_score"]),
                s["chain_hash"][:10],
            )
        console.print(t)
    if h["cost_catalog"]:
        console.print(f"  Persisted Supplier Cost Catalog: {len(h['cost_catalog'])} SKU(s) remembered")


@app.command()
def onboard(
    shop: str = typer.Option("our shop", "--shop", help="Your shop display name"),
    workspace: str = typer.Option("./omni_workspace", "--workspace", help="Workspace directory to initialize"),
    folder: str | None = typer.Option(None, "--folder", help="Existing folder with shop CSVs/DMs/invoices"),
    demo: bool = typer.Option(False, "--demo", help="Initialize with deterministic sample shop data"),
    locale: str = typer.Option("en", "--locale", help="Draft language: en|es|zh|fr|de"),
    tax_rate: float = typer.Option(25.0, "--tax-rate", help="Estimated income tax reserve % (default 25.0)"),
    budget: float | None = typer.Option(None, "--budget", help="Optional working-capital cap (USD) for reorders"),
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


@app.command()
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


@app.command()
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
    from omni_one.core.proof import GENESIS_CHAIN, build_close_proof
    from omni_one.infra.store import atomic_write_text
    from omni_one.packs.action_checklist import ActionChecklist
    from omni_one.packs.digest_html import render_morning_brief_html
    from omni_one.packs.seller_close import build_daily_close
    from omni_one.packs.seller_scenarios import run_all_scenarios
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
    elif folder and not demo:
        ingest, build, _ = _seller_mods()
        p = _resolve_folder(folder, False, seed)
        events, _ = ingest(p)
        c = build_daily_close(events, build(events), run_all_scenarios(events), shop=shop, locale=locale, source_folder=p)
        prev = str(((c.get("proof") or {}).get("chain_prev")) or GENESIS_CHAIN)
        proof_obj = build_close_proof(c, events=events, source_folder=p, chain_prev=prev)
    else:
        c, proof_obj = _build_demo_close_bundle_mem(seed=seed, shop=shop, locale=locale)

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


def _load_close_json_cli(raw_path: str) -> dict[str, Any]:
    """Load a close JSON dict from a close directory (containing close.json) or JSON file path."""
    p = Path(raw_path).expanduser()
    c_file = p / "close.json" if p.is_dir() else p
    if not c_file.exists() or not c_file.is_file():
        console.print(f"[red]close.json not found at {c_file}[/red]")
        raise typer.Exit(2)
    try:
        data = json.loads(c_file.read_text(encoding="utf-8"))
    except Exception as exc:
        console.print(f"[red]Invalid close JSON at {c_file}: {exc}[/red]")
        raise typer.Exit(2) from exc
    if not isinstance(data, dict):
        console.print(f"[red]Close JSON must be an object: {c_file}[/red]")
        raise typer.Exit(2)
    return data


@app.command()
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
    t = Table("code", "account", "debit", "credit", "memo", "citation")
    for entry in journal.get("entries") or []:
        deb = f"${entry['debit_usd']:,.2f}" if entry.get("debit_cents", 0) else ""
        cred = f"${entry['credit_usd']:,.2f}" if entry.get("credit_cents", 0) else ""
        t.add_row(
            str(entry.get("account_code") or ""),
            str(entry.get("account_name") or ""),
            deb,
            cred,
            str(entry.get("memo") or "")[:52],
            str(entry.get("citation") or ""),
        )
    console.print(t)
    console.print(
        f"  VCP Anchor: digest=[cyan]{str(anchor.get('close_digest') or '')[:16]}[/cyan] · "
        f"root=[cyan]{str(anchor.get('evidence_root') or '')[:16]}[/cyan] · "
        f"tax_entries={journal['tax_entries_included']}"
    )


@app.command()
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


@app.command(name="audit-packet")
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
    from omni_one.core.proof import GENESIS_CHAIN, build_close_proof
    from omni_one.packs.audit_packet import (
        build_audit_packet,
        render_audit_packet_terminal,
        verify_audit_packet,
    )
    from omni_one.packs.seller_close import build_daily_close
    from omni_one.packs.seller_scenarios import run_all_scenarios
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

    if folder and not demo:
        ingest, build, _ = _seller_mods()
        p = _resolve_folder(folder, False, seed)
        events, _ = ingest(p)
        c = build_daily_close(
            events,
            build(events),
            run_all_scenarios(events),
            shop=shop,
            source_folder=p,
        )
        prev = str(((c.get("proof") or {}).get("chain_prev")) or GENESIS_CHAIN)
        fp = build_close_proof(c, events=events, source_folder=p, chain_prev=prev)
    else:
        c, fp = _build_demo_close_bundle_mem(seed=seed, shop=shop)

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


@app.command(name="fx")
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
    from omni_one.packs.seller_close import build_daily_close
    from omni_one.packs.seller_scenarios import run_all_scenarios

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

    if folder and not demo:
        ingest, build, _ = _seller_mods()
        p = _resolve_folder(folder, False, seed)
        events, _ = ingest(p)
        c = build_daily_close(
            events,
            build(events),
            run_all_scenarios(events),
            shop=shop,
            source_folder=p,
        )
    else:
        c, _ = _build_demo_close_bundle_mem(seed=seed, shop=shop)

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


@app.command(name="sentinel")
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


@app.command(name="notify")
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
    from omni_one.core.proof import GENESIS_CHAIN, build_close_proof
    from omni_one.infra.store import atomic_write_text
    from omni_one.packs.close_memory import CloseMemory
    from omni_one.packs.margin_sentinel import (
        analyze_margin_sentinel,
        make_demo_sentinel_series,
    )
    from omni_one.packs.notify_formats import SUPPORTED_CHANNELS, build_notification_payload
    from omni_one.packs.seller_close import build_daily_close
    from omni_one.packs.seller_scenarios import run_all_scenarios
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

    if folder and not demo:
        ingest, build, _ = _seller_mods()
        p = _resolve_folder(folder, False, seed)
        events, _ = ingest(p)
        c = build_daily_close(
            events,
            build(events),
            run_all_scenarios(events),
            shop=shop,
            source_folder=p,
        )
        prev = str(((c.get("proof") or {}).get("chain_prev")) or GENESIS_CHAIN)
        fp = build_close_proof(c, events=events, source_folder=p, chain_prev=prev)
    else:
        c, fp = _build_demo_close_bundle_mem(seed=seed, shop=shop)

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


@app.command(name="fee-audit")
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


@app.command(name="portfolio")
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


@app.command()
def watch(
    folder: str = typer.Option(..., "--folder", help="Local shop folder to watch"),
    out: str = typer.Option("./closes", "--out", help="Output directory for verified close bundles"),
    shop: str = typer.Option("our shop", "--shop"),
    locale: str = typer.Option("en", "--locale"),
    budget: float | None = typer.Option(None, "--budget"),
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


@app.command()
def checklist(
    action: str = typer.Argument("list", help="Action: list|sync|done|undo|clear"),
    shop: str = typer.Option("our shop", "--shop"),
    item: str | None = typer.Option(None, "--item", help="Item ID or prefix (for done|undo)"),
    note: str = typer.Option("", "--note", help="Completion note (for done)"),
    from_close: str | None = typer.Option(None, "--from-close", help="Close directory or close.json path (for sync)"),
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
        close_obj: dict[str, Any] | None = None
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


@app.command()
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


# ---- MCP sub-app (`omni-one mcp ...`) -----------------------------------

@mcp_app.command("serve")
def mcp_serve():
    """Run Omni-One MCP JSON-RPC 2.0 server over stdio."""
    from omni_one.mcp_server import serve_stdio

    serve_stdio()


@mcp_app.command("install")
def mcp_install(
    client: str = typer.Option("print", "--client", help="Client: claude|claude-code|cursor|windsurf|print"),
    dry_run: bool = typer.Option(False, "--dry-run", help="Preview diff without modifying disk"),
    project: bool = typer.Option(False, "--project", help="Write project-local config (claude-code/cursor/windsurf)"),
    config_path: str | None = typer.Option(None, "--config-path", help="Explicit config JSON file path"),
    name: str = typer.Option("omni-one", "--name", help="Server key name under mcpServers"),
    data_dir: str | None = typer.Option(None, "--data-dir", help="Optional OMNI_DATA_DIR env override"),
    allowed_root: str | None = typer.Option(None, "--allowed-root", help="Optional ALLOWED_ROOT env override"),
):
    """Safely install Omni-One's MCP server into Claude Desktop, Claude Code, Cursor, or Windsurf."""
    from omni_one.packs.mcp_install import install_mcp_config

    try:
        res = install_mcp_config(
            client,
            server_name=name,
            dry_run=dry_run,
            project=project,
            config_path=config_path,
            data_dir=data_dir,
            allowed_root=allowed_root,
        )
    except ValueError as exc:
        console.print(f"[red]{exc}[/red]")
        raise typer.Exit(2) from exc

    if res["client"] == "print":
        typer.echo(res["snippet_json"])
        return

    status = "DRY-RUN" if res["dry_run"] else res["action"].upper()
    console.print(
        f"[bold green]MCP {status}[/bold green] client={res['client']} · server={res['server_name']} · "
        f"config={res['config_path']}"
    )
    if res.get("backup_path"):
        console.print(f"  Backup created: {res['backup_path']}")
    if res.get("diff"):
        console.print(res["diff"])


@mcp_app.command("uninstall")
def mcp_uninstall(
    client: str = typer.Option(..., "--client", help="Client: claude|claude-code|cursor|windsurf"),
    name: str = typer.Option("omni-one", "--name", help="Server key name under mcpServers"),
    dry_run: bool = typer.Option(False, "--dry-run", help="Preview removal without modifying disk"),
    project: bool = typer.Option(False, "--project", help="Target project-local config"),
    config_path: str | None = typer.Option(None, "--config-path", help="Explicit config JSON file path"),
):
    """Safely remove Omni-One's MCP server entry from a client's config."""
    from omni_one.packs.mcp_install import uninstall_mcp_config

    try:
        res = uninstall_mcp_config(
            client,
            server_name=name,
            dry_run=dry_run,
            project=project,
            config_path=config_path,
        )
    except ValueError as exc:
        console.print(f"[red]{exc}[/red]")
        raise typer.Exit(2) from exc

    console.print(
        f"[bold]MCP UNINSTALL[/bold] action={res['action']} · removed={res['removed']} · "
        f"written={res['written']} · config={res['config_path']}"
    )
    if res.get("backup_path"):
        console.print(f"  Backup created: {res['backup_path']}")
    if res.get("diff"):
        console.print(res["diff"])


@mcp_app.command("inspect")
def mcp_inspect() -> None:
    """Run an in-process MCP JSON-RPC 2.0 health & capability handshake check."""
    from omni_one.mcp_server import MCP_PROTOCOL_VERSION, TOOLS, handle_message

    checks: list[tuple[str, bool, str]] = []

    init = handle_message(
        {
            "jsonrpc": "2.0",
            "id": 1,
            "method": "initialize",
            "params": {"protocolVersion": MCP_PROTOCOL_VERSION, "clientInfo": {"name": "omni-inspect", "version": "2.5.0"}},
        }
    )
    init_res = (init or {}).get("result") or {}
    checks.append(
        (
            "initialize",
            init_res.get("protocolVersion") == MCP_PROTOCOL_VERSION
            and (init_res.get("serverInfo") or {}).get("name") == "omni-one"
            and (init_res.get("serverInfo") or {}).get("version") == "2.5.0",
            f"protocol={init_res.get('protocolVersion')} server={(init_res.get('serverInfo') or {}).get('version')}",
        )
    )

    ping = handle_message({"jsonrpc": "2.0", "id": 2, "method": "ping"})
    checks.append(("ping", (ping or {}).get("result") == {}, "pong {}"))

    tl = handle_message({"jsonrpc": "2.0", "id": 3, "method": "tools/list"})
    tools = ((tl or {}).get("result") or {}).get("tools") or []
    checks.append(("tools/list", len(tools) == len(TOOLS) == 32, f"{len(tools)} tools"))

    rl = handle_message({"jsonrpc": "2.0", "id": 4, "method": "resources/list"})
    resources = ((rl or {}).get("result") or {}).get("resources") or []
    checks.append(("resources/list", len(resources) == 9, f"{len(resources)} concrete resources"))

    rt = handle_message({"jsonrpc": "2.0", "id": 5, "method": "resources/templates/list"})
    templates = ((rt or {}).get("result") or {}).get("resourceTemplates") or []
    checks.append(("resources/templates/list", len(templates) == 2, f"{len(templates)} URI templates"))

    pl = handle_message({"jsonrpc": "2.0", "id": 6, "method": "prompts/list"})
    prompts = ((pl or {}).get("result") or {}).get("prompts") or []
    checks.append(("prompts/list", len(prompts) == 4, f"{len(prompts)} grounded prompts"))

    vc = handle_message(
        {
            "jsonrpc": "2.0",
            "id": 7,
            "method": "tools/call",
            "params": {"name": "verify_close", "arguments": {"seed": 42}},
        }
    )
    vc_res = (vc or {}).get("result") or {}
    vc_data = vc_res.get("structuredContent") or {}
    checks.append(
        (
            "tools/call:verify_close",
            vc_res.get("isError") is False and vc_data.get("verified") is True,
            str(vc_data.get("summary") or "failed")[:70],
        )
    )

    pc = handle_message(
        {
            "jsonrpc": "2.0",
            "id": 8,
            "method": "tools/call",
            "params": {"name": "prove_claim", "arguments": {"claim_id": "kpi:true_profit", "demo": True}},
        }
    )
    pc_res = (pc or {}).get("result") or {}
    pc_data = pc_res.get("structuredContent") or {}
    checks.append(
        (
            "tools/call:prove_claim",
            pc_res.get("isError") is False
            and pc_data.get("verified") is True
            and (pc_data.get("claim") or {}).get("claim_id") == "kpi:true_profit",
            f"claim=kpi:true_profit value={(pc_data.get('claim') or {}).get('value')} depth={len(pc_data.get('merkle_path') or [])}",
        )
    )

    t = Table("check", "status", "detail")
    for cname, ok, detail in checks:
        t.add_row(cname, "[green]PASS[/green]" if ok else "[red]FAIL[/red]", detail)
    console.print(t)

    if all(ok for _, ok, _ in checks):
        console.print(f"[bold green]MCP INSPECT PASS ({len(checks)}/{len(checks)} checks)[/bold green]")
    else:
        failed = [cname for cname, ok, _ in checks if not ok]
        console.print(f"[bold red]MCP INSPECT FAIL: {', '.join(failed)}[/bold red]")
        raise typer.Exit(1)


# ---- Additional close packs & server commands ---------------------------

@app.command(name="pipeline-close")
def pipeline_close(out: str = typer.Option("./pipeline_close"), seed: int = 42):
    """PIPELINE CLOSE: evidence + cost + verdict bundle for any records ($0, mock LLM)."""
    from omni_one.packs.pipeline_close import DEMO_RECORDS, build_pipeline_close, write_close_bundle

    c = build_pipeline_close(DEMO_RECORDS(seed))
    paths = write_close_bundle(c, out)
    console.print(f"[bold]PIPELINE CLOSE[/bold] — {c['kpis']} verdict={c['verdict']}")
    for t in c["do_today"]:
        console.print(f"  • {t}")
    console.print(f"[green]wrote {len(paths)} files -> {out}/[/green]")


@app.command(name="vision-close")
def vision_close(out: str = typer.Option("./vision_close")):
    """VISION CLOSE: photo -> OCR + numbers + COGS + evidence bundle ($0, offline)."""
    from omni_one.packs.vision_close import build_vision_close, make_demo_image, write_close_bundle

    c = build_vision_close(make_demo_image("receipt"), filename="demo_receipt.png")
    paths = write_close_bundle(c, out)
    console.print(f"[bold]VISION CLOSE[/bold] — verdict={c['verdict']} numbers={len(c['numbers'])}")
    for t in c["do_today"]:
        console.print(f"  • {t}")
    console.print(f"[green]wrote {len(paths)} files -> {out}/[/green]")


@app.command(name="micro-close")
def micro_close(
    folder: str | None = typer.Option(None),
    demo: bool = typer.Option(True),
    seed: int = 42,
    out: str = typer.Option("./micro_close"),
    shop: str = typer.Option("Maya's Tacos"),
    locale: str = typer.Option("en", help="Draft language: en|es (numbers never change)"),
):
    """MICRO CLOSE: taco-shop daily ritual — revenue, buys, win-backs, vendor SMS ($0)."""
    from omni_one.packs._labs.micro_biz import build_briefing, ingest_folder, make_demo_folder
    from omni_one.packs.micro_close import build_micro_close, write_close_bundle

    use_demo = demo or not folder
    if use_demo:
        with tempfile.TemporaryDirectory() as tmp:
            d = make_demo_folder(Path(tmp) / "m", seed=seed)
            events, _ = ingest_folder(d)
            c = build_micro_close(events, build_briefing(events), shop=shop, locale=locale)
    else:
        events, _ = ingest_folder(Path(str(folder)).expanduser())
        c = build_micro_close(events, build_briefing(events), shop=shop, locale=locale)
    paths = write_close_bundle(c, out)
    console.print(f"[bold]MICRO CLOSE[/bold] — {c['headline']}")
    for t in c["do_today"]:
        console.print(f"  • {t}")
    console.print(f"[green]wrote {len(paths)} files -> {out}/[/green]")


@app.command(name="revops-close")
def revops_close(n: int = typer.Option(20), seed: int = 42, out: str = typer.Option("./revops_close")):
    """REVOPS CLOSE: pipeline review — tiers, churn $, call sheet ($0, seeded)."""
    from omni_one.packs.revops_close import build_revops_close, write_close_bundle

    c = build_revops_close(None, n=n, seed=seed)
    paths = write_close_bundle(c, out)
    console.print(f"[bold]REVOPS CLOSE[/bold] — {c['headline']}")
    for t in c["do_today"]:
        console.print(f"  • {t}")
    console.print(f"[green]wrote {len(paths)} files -> {out}/[/green]")


@app.command(name="ops-close")
def ops_close(
    demo: bool = typer.Option(True),
    seed: int = 42,
    out: str = typer.Option("./ops_close"),
    namespace: str = typer.Option("ops-daily"),
):
    """OPS CLOSE: full methodology loop bundle — foundry→ontology→workshop→AIP→audit ($0)."""
    from omni_one.packs.ops_close import build_ops_close, write_close_bundle
    from omni_one.packs.seller_os import (
        build_seller_briefing,
        ingest_seller_folder,
        make_seller_demo_folder,
    )
    from omni_one.packs.seller_scenarios import run_all_scenarios

    with tempfile.TemporaryDirectory() as tmp:
        d = make_seller_demo_folder(Path(tmp) / "d", seed=seed)
        events, _ = ingest_seller_folder(d)
        b, scen = build_seller_briefing(events), run_all_scenarios(events)
        c = build_ops_close(events, b, scen, namespace=namespace)
    paths = write_close_bundle(c, out)
    console.print(f"[bold]OPS CLOSE[/bold] — {c['headline']}")
    for t in c["do_today"]:
        console.print(f"  • {t}")
    console.print(f"[green]wrote {len(paths)} files -> {out}/[/green]")


@app.command(name="returns-close")
def returns_close(seed: int = typer.Option(42), out: str = typer.Option("./returns_close")):
    """RETURNS CLOSE: refund leaks + restock + reply drafts ($0, seeded)."""
    from omni_one.packs.returns_close import DEMO_RETURNS, build_returns_close, write_close_bundle

    c = build_returns_close(DEMO_RETURNS(seed))
    paths = write_close_bundle(c, out)
    console.print(f"[bold]RETURNS CLOSE[/bold] — {c['headline']}")
    for t in c["do_today"]:
        console.print(f"  • {t}")
    console.print(f"[green]wrote {len(paths)} files -> {out}/[/green]")


@app.command(name="cashflow-close")
def cashflow_close(seed: int = typer.Option(42), out: str = typer.Option("./cashflow_close")):
    """CASHFLOW CLOSE: payouts in, bills out, runway ($0, seeded)."""
    from omni_one.packs.cashflow_close import build_cashflow_close, write_close_bundle

    c = build_cashflow_close(None, None, seed=seed)
    paths = write_close_bundle(c, out)
    console.print(f"[bold]CASHFLOW CLOSE[/bold] — {c['headline']}")
    for t in c["do_today"]:
        console.print(f"  • {t}")
    console.print(f"[green]wrote {len(paths)} files -> {out}/[/green]")


@app.command(name="reputation-close")
def reputation_close(
    seed: int = typer.Option(42),
    out: str = typer.Option("./reputation_close"),
    shop: str = typer.Option("our shop"),
):
    """REPUTATION CLOSE: reply queue + star repair ($0, seeded)."""
    from omni_one.packs.reputation_close import DEMO_REVIEWS, build_reputation_close, write_close_bundle

    c = build_reputation_close(DEMO_REVIEWS(seed), seed=seed, shop=shop)
    paths = write_close_bundle(c, out)
    console.print(f"[bold]REPUTATION CLOSE[/bold] — {c['headline']}")
    for t in c["do_today"]:
        console.print(f"  • {t}")
    console.print(f"[green]wrote {len(paths)} files -> {out}/[/green]")


@app.command(name="forecast-close")
def forecast_close(seed: int = typer.Option(42), out: str = typer.Option("./forecast_close")):
    """FORECAST CLOSE: stockout dates + safety stock + PO ($0, seeded)."""
    from omni_one.packs.forecast_close import DEMO_SKUS, build_forecast_close, write_close_bundle

    c = build_forecast_close(DEMO_SKUS(seed), seed=seed)
    paths = write_close_bundle(c, out)
    console.print(f"[bold]FORECAST CLOSE[/bold] — {c['headline']}")
    for t in c["do_today"]:
        console.print(f"  • {t}")
    console.print(f"[green]wrote {len(paths)} files -> {out}/[/green]")


@app.command(name="rollup-close")
def rollup_close(seed: int = typer.Option(42), out: str = typer.Option("./rollup_close")):
    """ROLLUP CLOSE: portfolio ranking + cross-shop plays ($0, seeded)."""
    from omni_one.packs.rollup_close import DEMO_SHOPS, build_rollup_close, write_close_bundle

    c = build_rollup_close(DEMO_SHOPS(seed), seed=seed)
    paths = write_close_bundle(c, out)
    console.print(f"[bold]ROLLUP CLOSE[/bold] — {c['headline']}")
    for t in c["do_today"]:
        console.print(f"  • {t}")
    console.print(f"[green]wrote {len(paths)} files -> {out}/[/green]")


@app.command(name="auto")
def auto(
    folder: str | None = typer.Option(None),
    out: str = typer.Option("./auto_today"),
    seed: int = typer.Option(42),
    shop: str = typer.Option("our shop"),
    deep: bool = typer.Option(False, help="Also run the methodology audit bundle"),
):
    """AUTO: sniff the folder, run the right closes, say why. No folder = demo showcase."""
    from omni_one.packs.auto_close import run_auto

    s = run_auto(folder, out=out, seed=seed, shop=shop, deep=deep)
    console.print(f"[bold]AUTO CLOSE[/bold] {s['folder']} — ran {len(s['ran'])}/{len(s['plan'])}")
    for item in s["plan"]:
        mark = "green" if item["close"] in s["ran"] else "red"
        console.print(f"  [{mark}]✓ {item['close']}[/{mark}]: {item['reason']} [{item['evidence']}]")
    for k in s["ran"]:
        console.print(f"  → {k}: {s['headlines'].get(k, '?')}")
    console.print(f"[green]wrote auto.json + AUTO.txt -> {out}/[/green]")


@app.command()
def serve(port: int = 5003, host: str = "0.0.0.0"):
    """Run the FastAPI server (engine + Seller OS)."""
    import uvicorn

    from omni_one.api.fastapi_app import create_omni_one_app

    console.print(f"[bold]serving omni-one on {host}:{port} ($0)[/bold] docs: http://{host}:{port}/api/docs")
    uvicorn.run(create_omni_one_app(), host=host, port=port)


@app.command()
def evaluate(n: int = 500):
    """Run deterministic eval harness (bypass rate, cost, latency)."""
    from omni_one.core.eval_harness import benchmark

    res = benchmark(n=n, seed=42)
    console.print_json(json.dumps(res["pipeline_metrics"], indent=2, default=str)[:2000])


def main():
    app()


if __name__ == "__main__":
    main()
