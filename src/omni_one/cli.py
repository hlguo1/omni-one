"""
Omni-One CLI — local-first, $0 backward-compatible facade over `omni_one.cli_commands`.

Command modules registered onto `app`:
  - `omni_one.cli_commands.core_ops`: doctor, version, completion, demo, briefing, scenarios,
    operations, export, close, verify, simulate, history, onboard, watch, checklist, done,
    serve, evaluate
  - `omni_one.cli_commands.sidecars`: prove, digest, ledger, diff, audit-packet, fx,
    sentinel, notify, fee-audit, portfolio, runway, cohorts
  - `omni_one.cli_commands.mcp_cli`: `mcp` sub-app (serve, install, uninstall, inspect)
  - `omni_one.cli_commands.closes`: pipeline-close, vision-close, micro-close, revops-close,
    ops-close, returns-close, cashflow-close, reputation-close, forecast-close, rollup-close, auto
"""
from __future__ import annotations

import typer

from omni_one.cli_commands import (
    _build_demo_close_bundle_mem,
    _load_close_and_proof,
    _load_close_json_cli,
    _load_events_or_demo,
    _load_or_demo_close,
    _print_table,
    _render_checklist_table,
    _resolve_folder,
    _seller_mods,
    audit_packet,
    auto,
    briefing,
    cashflow_close,
    checklist,
    close,
    cohorts_command,
    completion_command,
    console,
    demo,
    diff,
    digest,
    doctor,
    done,
    evaluate,
    export,
    fee_audit_command,
    forecast_close,
    fx_command,
    history,
    ledger,
    mcp_app,
    mcp_inspect,
    mcp_install,
    mcp_serve,
    mcp_uninstall,
    micro_close,
    notify_command,
    onboard,
    operations,
    ops_close,
    pipeline_close,
    portfolio_command,
    prove,
    register_all_commands,
    reputation_close,
    returns_close,
    revops_close,
    rollup_close,
    runway_command,
    scenarios,
    sentinel_command,
    serve,
    simulate,
    verify,
    version_command,
    vision_close,
    watch,
)

app = typer.Typer(add_completion=False, help="Omni-One — deterministic-first local intelligence ($0).")
register_all_commands(app)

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
    "app",
    "audit_packet",
    "auto",
    "briefing",
    "cashflow_close",
    "checklist",
    "close",
    "cohorts_command",
    "completion_command",
    "console",
    "demo",
    "diff",
    "digest",
    "doctor",
    "done",
    "evaluate",
    "export",
    "fee_audit_command",
    "forecast_close",
    "fx_command",
    "history",
    "ledger",
    "main",
    "mcp_app",
    "mcp_inspect",
    "mcp_install",
    "mcp_serve",
    "mcp_uninstall",
    "micro_close",
    "notify_command",
    "onboard",
    "operations",
    "ops_close",
    "pipeline_close",
    "portfolio_command",
    "prove",
    "register_all_commands",
    "reputation_close",
    "returns_close",
    "revops_close",
    "rollup_close",
    "runway_command",
    "scenarios",
    "sentinel_command",
    "serve",
    "simulate",
    "verify",
    "version_command",
    "vision_close",
    "watch",
]


def main() -> None:
    app()


if __name__ == "__main__":
    main()
