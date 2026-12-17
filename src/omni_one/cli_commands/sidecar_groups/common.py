"""Shared file-loading, CSV-normalization, and report-emission helpers for CLI sidecar command groups."""
from __future__ import annotations

import csv
import json
from collections.abc import Callable
from pathlib import Path
from typing import Optional, Any

import typer

from omni_one.cli_commands.common import console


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


def _emit_formatted_cli_report(
    report: dict[str, Any],
    *,
    json_out: bool,
    markdown: bool,
    out: Optional[str ],
    format_markdown_fn: Callable[[dict[str, Any]], str],
    render_terminal_fn: Callable[[dict[str, Any]], str],
) -> None:
    """Render JSON, GFM Markdown, or plain-text terminal summary and optionally write to `--out`."""
    from omni_one.infra.store import atomic_write_text

    if json_out:
        rendered = json.dumps(report, indent=2, sort_keys=True, default=str) + "\n"
    elif markdown:
        rendered = str(report.get("rendered_markdown") or format_markdown_fn(report))
    else:
        rendered = render_terminal_fn(report)

    if out:
        out_path = atomic_write_text(Path(out).expanduser(), rendered)
        if json_out:
            typer.echo(rendered, nl=False)
        else:
            console.print(f"[green]wrote {out_path}[/green]")
        return
    typer.echo(rendered, nl=False)


__all__ = [
    "_emit_formatted_cli_report",
    "_load_json_object_file",
    "_load_records_file",
    "_normalize_bool_csv_cell",
]
