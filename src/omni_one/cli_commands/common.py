"""Shared console, path resolution, close/proof loaders, and Rich table helpers for the Omni-One CLI."""
from __future__ import annotations

import json
import tempfile
from collections.abc import Sequence
from pathlib import Path
from typing import Optional, Any

import typer
from rich.console import Console
from rich.table import Table

console = Console()


def _seller_mods() -> tuple[Any, Any, Any]:
    from omni_one.packs.seller_os import (
        build_seller_briefing,
        ingest_seller_folder,
        make_seller_demo_folder,
    )

    return ingest_seller_folder, build_seller_briefing, make_seller_demo_folder


def _resolve_folder(folder: Optional[str ], demo: bool, seed: int) -> Path:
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


def _load_events_or_demo(
    folder: Optional[str ],
    demo: bool,
    seed: int = 42,
) -> tuple[list[Any], Any, Path]:
    """Ingest seller events from `folder` or a deterministic demo folder."""
    ingest, _, _ = _seller_mods()
    p = _resolve_folder(folder, demo, seed)
    events, report = ingest(p)
    return events, report, p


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


def _load_or_demo_close(
    *,
    folder: Optional[str ],
    demo: bool,
    seed: int = 42,
    shop: str = "our shop",
    locale: str = "en",
) -> dict[str, Any]:
    """Build a Daily Close from `folder` (when provided without `--demo`) or the deterministic demo shop."""
    if folder and not demo:
        from omni_one.packs.seller_close import build_daily_close
        from omni_one.packs.seller_scenarios import run_all_scenarios

        ingest, build, _ = _seller_mods()
        p = _resolve_folder(folder, False, seed)
        events, _ = ingest(p)
        return build_daily_close(
            events,
            build(events),
            run_all_scenarios(events),
            shop=shop,
            locale=locale,
            source_folder=p,
        )
    c, _ = _build_demo_close_bundle_mem(seed=seed, shop=shop, locale=locale)
    return c


def _load_close_and_proof(
    *,
    folder: Optional[str ],
    demo: bool,
    seed: int = 42,
    shop: str = "our shop",
    locale: str = "en",
) -> tuple[dict[str, Any], dict[str, Any]]:
    """Build a Daily Close and its full VCP proof from `folder` or the deterministic demo shop."""
    if folder and not demo:
        from omni_one.core.proof import GENESIS_CHAIN, build_close_proof
        from omni_one.packs.seller_close import build_daily_close
        from omni_one.packs.seller_scenarios import run_all_scenarios

        ingest, build, _ = _seller_mods()
        p = _resolve_folder(folder, False, seed)
        events, _ = ingest(p)
        c = build_daily_close(
            events,
            build(events),
            run_all_scenarios(events),
            shop=shop,
            locale=locale,
            source_folder=p,
        )
        prev = str(((c.get("proof") or {}).get("chain_prev")) or GENESIS_CHAIN)
        fp = build_close_proof(c, events=events, source_folder=p, chain_prev=prev)
        return c, fp
    return _build_demo_close_bundle_mem(seed=seed, shop=shop, locale=locale)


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


def _print_table(
    headers: Sequence[str],
    rows: Sequence[Sequence[str]],
    *,
    title: Optional[str ] = None,
) -> None:
    """Render and print a Rich table with the given column headers and rows."""
    t = Table(*headers) if title is None else Table(*headers, title=title)
    for row in rows:
        t.add_row(*row)
    console.print(t)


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
        console.print(
            "  [dim]No checklist items. Run `omni-one checklist sync --demo` or `omni-one onboard`.[/dim]"
        )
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


__all__ = [
    "_build_demo_close_bundle_mem",
    "_load_close_and_proof",
    "_load_close_json_cli",
    "_load_events_or_demo",
    "_load_or_demo_close",
    "_print_table",
    "_render_checklist_table",
    "_resolve_folder",
    "_seller_mods",
    "console",
]
