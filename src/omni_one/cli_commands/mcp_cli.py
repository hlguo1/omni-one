"""MCP CLI sub-application (`omni-one mcp serve|install|uninstall|inspect`)."""
from __future__ import annotations

from typing import Optional

import typer

from omni_one.cli_commands.common import _print_table, console

mcp_app = typer.Typer(help="MCP server & client setup")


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
    config_path: Optional[str ] = typer.Option(None, "--config-path", help="Explicit config JSON file path"),
    name: str = typer.Option("omni-one", "--name", help="Server key name under mcpServers"),
    data_dir: Optional[str ] = typer.Option(None, "--data-dir", help="Optional OMNI_DATA_DIR env override"),
    allowed_root: Optional[str ] = typer.Option(None, "--allowed-root", help="Optional ALLOWED_ROOT env override"),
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
    config_path: Optional[str ] = typer.Option(None, "--config-path", help="Explicit config JSON file path"),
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
            "params": {"protocolVersion": MCP_PROTOCOL_VERSION, "clientInfo": {"name": "omni-inspect", "version": "4.1.0"}},
        }
    )
    init_res = (init or {}).get("result") or {}
    checks.append(
        (
            "initialize",
            init_res.get("protocolVersion") == MCP_PROTOCOL_VERSION
            and (init_res.get("serverInfo") or {}).get("name") == "omni-one"
            and (init_res.get("serverInfo") or {}).get("version") == "4.1.0",
            f"protocol={init_res.get('protocolVersion')} server={(init_res.get('serverInfo') or {}).get('version')}",
        )
    )

    ping = handle_message({"jsonrpc": "2.0", "id": 2, "method": "ping"})
    checks.append(("ping", (ping or {}).get("result") == {}, "pong {}"))

    tl = handle_message({"jsonrpc": "2.0", "id": 3, "method": "tools/list"})
    tools = ((tl or {}).get("result") or {}).get("tools") or []
    checks.append(("tools/list", len(tools) == len(TOOLS) == 62, f"{len(tools)} tools"))

    rl = handle_message({"jsonrpc": "2.0", "id": 4, "method": "resources/list"})
    resources = ((rl or {}).get("result") or {}).get("resources") or []
    checks.append(("resources/list", len(resources) == 39, f"{len(resources)} concrete resources"))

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

    _print_table(
        ("check", "status", "detail"),
        [(cname, "[green]PASS[/green]" if ok else "[red]FAIL[/red]", detail) for cname, ok, detail in checks],
    )

    if all(ok for _, ok, _ in checks):
        console.print(f"[bold green]MCP INSPECT PASS ({len(checks)}/{len(checks)} checks)[/bold green]")
    else:
        failed = [cname for cname, ok, _ in checks if not ok]
        console.print(f"[bold red]MCP INSPECT FAIL: {', '.join(failed)}[/bold red]")
        raise typer.Exit(1)


def register_mcp_commands(app: typer.Typer) -> None:
    """Attach the `mcp` sub-application (`omni-one mcp ...`) onto `app`."""
    app.add_typer(mcp_app, name="mcp")


__all__ = [
    "mcp_app",
    "mcp_inspect",
    "mcp_install",
    "mcp_serve",
    "mcp_uninstall",
    "register_mcp_commands",
]
