"""
Safe Zero-Friction MCP Client Config Installer / Uninstaller.
=============================================================
Safely configures Claude Desktop, Claude Code, Cursor, or Windsurf to launch
Omni-One's local stdio MCP server (`python -m omni_one.mcp_server`).

Safety Guarantees:
- Uses `sys.executable` absolute path (preserves venv Python without symlink loss)
  and injects `PYTHONPATH` when running from a source checkout.
- Fails closed (`ValueError`) on malformed JSON — NEVER wipes or clobbers user configs.
- Deep-merges ONLY `mcpServers[server_name]`, preserving every unrelated key & server.
- Supports `dry_run=True` (preview/diff with zero disk writes) and `client="print"`.
- Creates timestamped `<file>.bak.<YYYYMMDDTHHMMSS>` backup before modifying existing files.
- Writes atomically via `atomic_write_json`.
"""
from __future__ import annotations

import copy
import difflib
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from omni_one.infra.store import atomic_write_bytes, atomic_write_json

CLIENT_CHOICES: tuple[str, ...] = ("claude", "claude-code", "cursor", "windsurf", "print")


def resolve_client_config_path(
    client: str,
    *,
    project: bool = False,
    platform_name: str | None = None,
    home: Path | None = None,
    cwd: Path | None = None,
) -> Path:
    """Resolve the target MCP JSON config file path for a supported desktop/IDE client."""
    c_norm = (client or "").strip().lower()
    if c_norm not in CLIENT_CHOICES:
        raise ValueError(f"Unsupported MCP client {client!r}. Choose from: {', '.join(CLIENT_CHOICES)}")
    if c_norm == "print":
        raise ValueError("Client 'print' outputs a JSON snippet and has no config file path.")

    plat = (platform_name or sys.platform).lower()
    h = Path(home).expanduser() if home is not None else Path.home()
    w = Path(cwd).expanduser() if cwd is not None else Path.cwd()

    if c_norm == "claude":
        if plat.startswith("darwin"):
            return h / "Library" / "Application Support" / "Claude" / "claude_desktop_config.json"
        if plat.startswith("win"):
            appdata = os.environ.get("APPDATA") if home is None else None
            base = Path(appdata) if appdata else (h / "AppData" / "Roaming")
            return base / "Claude" / "claude_desktop_config.json"
        return h / ".config" / "Claude" / "claude_desktop_config.json"

    if c_norm == "claude-code":
        return (w / ".mcp.json") if project else (h / ".claude.json")

    if c_norm == "cursor":
        return (w / ".cursor" / "mcp.json") if project else (h / ".cursor" / "mcp.json")

    # windsurf
    return (w / ".windsurf" / "mcp_config.json") if project else (h / ".codeium" / "windsurf" / "mcp_config.json")


def _detect_source_checkout_src() -> Path | None:
    """Return `<repo>/src` if this module is executing from a source checkout."""
    try:
        # src/omni_one/packs/mcp_install.py -> parents[2] == src
        src_dir = Path(__file__).resolve().parents[2]
        if src_dir.name == "src" and (src_dir / "omni_one" / "mcp_server.py").exists():
            return src_dir
    except Exception:
        pass
    return None


def build_mcp_server_entry(
    *,
    python_executable: str | None = None,
    repo_src: Path | None = None,
    data_dir: str | None = None,
    allowed_root: str | None = None,
) -> dict[str, Any]:
    """Build a portable `mcpServers` entry using absolute `sys.executable`."""
    # Preserve virtualenv symlink path via abspath rather than Path.resolve()
    py_exe = os.path.abspath(str(python_executable or sys.executable))
    env: dict[str, str] = {}

    src_path = Path(repo_src).expanduser().resolve() if repo_src is not None else _detect_source_checkout_src()
    if src_path is not None:
        env["PYTHONPATH"] = str(src_path)
    if data_dir:
        env["OMNI_DATA_DIR"] = str(Path(data_dir).expanduser().resolve())
    if allowed_root:
        env["ALLOWED_ROOT"] = str(Path(allowed_root).expanduser().resolve())

    entry: dict[str, Any] = {
        "command": py_exe,
        "args": ["-m", "omni_one.mcp_server"],
    }
    if env:
        entry["env"] = env
    return entry


def _read_existing_json_strict(path: Path) -> tuple[dict[str, Any], bytes]:
    """Read and strictly validate an existing JSON config file (fail closed on corruption)."""
    raw_bytes = path.read_bytes()
    try:
        text = raw_bytes.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise ValueError(f"Refusing to modify non-UTF-8 config file at {path}: {exc}") from exc
    try:
        parsed = json.loads(text)
    except json.JSONDecodeError as exc:
        raise ValueError(f"Refusing to modify malformed JSON config at {path}: {exc}") from exc
    if not isinstance(parsed, dict):
        raise ValueError(f"Refusing to modify config at {path}: top-level JSON must be an object.")
    servers = parsed.get("mcpServers")
    if servers is not None and not isinstance(servers, dict):
        raise ValueError(f"Refusing to modify config at {path}: 'mcpServers' must be a JSON object.")
    return parsed, raw_bytes


def _make_backup_path(target: Path) -> Path:
    ts = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S")
    cand = target.parent / f"{target.name}.bak.{ts}"
    counter = 1
    while cand.exists():
        cand = target.parent / f"{target.name}.bak.{ts}_{counter}"
        counter += 1
    return cand


def _unified_json_diff(before: dict[str, Any], after: dict[str, Any], filename: str) -> str:
    old_lines = json.dumps(before, indent=2).splitlines(keepends=True)
    new_lines = json.dumps(after, indent=2).splitlines(keepends=True)
    return "".join(
        difflib.unified_diff(
            old_lines,
            new_lines,
            fromfile=f"{filename} (before)",
            tofile=f"{filename} (after)",
        )
    )


def install_mcp_config(
    client: str,
    *,
    server_name: str = "omni-one",
    dry_run: bool = False,
    project: bool = False,
    config_path: Path | str | None = None,
    data_dir: str | None = None,
    allowed_root: str | None = None,
    python_executable: str | None = None,
    repo_src: Path | None = None,
) -> dict[str, Any]:
    """Install or update Omni-One's MCP server entry safely into a client config."""
    c_norm = (client or "").strip().lower()
    if c_norm not in CLIENT_CHOICES:
        raise ValueError(f"Unsupported MCP client {client!r}. Choose from: {', '.join(CLIENT_CHOICES)}")
    srv_name = (server_name or "omni-one").strip()
    if not srv_name:
        raise ValueError("server_name cannot be empty")

    entry = build_mcp_server_entry(
        python_executable=python_executable,
        repo_src=repo_src,
        data_dir=data_dir,
        allowed_root=allowed_root,
    )
    snippet = {"mcpServers": {srv_name: entry}}

    if c_norm == "print":
        return {
            "client": "print",
            "action": "print",
            "written": False,
            "dry_run": True,
            "server_name": srv_name,
            "config_path": None,
            "backup_path": None,
            "entry": entry,
            "snippet": snippet,
            "snippet_json": json.dumps(snippet, indent=2),
            "diff": "",
        }

    target = (
        Path(config_path).expanduser()
        if config_path is not None
        else resolve_client_config_path(c_norm, project=project)
    )

    existed = target.exists()
    existing: dict[str, Any] = {}
    raw_bytes = b""
    if existed:
        existing, raw_bytes = _read_existing_json_strict(target)

    merged = copy.deepcopy(existing)
    servers = merged.get("mcpServers")
    if servers is None:
        servers = {}
        merged["mcpServers"] = servers
    previous_entry = copy.deepcopy(servers.get(srv_name))
    servers[srv_name] = entry

    action = "update" if previous_entry is not None else "install"
    diff = _unified_json_diff(existing, merged, target.name)

    if dry_run:
        return {
            "client": c_norm,
            "action": action,
            "written": False,
            "dry_run": True,
            "server_name": srv_name,
            "config_path": str(target),
            "backup_path": None,
            "entry": entry,
            "previous_entry": previous_entry,
            "snippet": snippet,
            "merged": merged,
            "diff": diff,
        }

    backup_path: Path | None = None
    if existed:
        backup_path = _make_backup_path(target)
        atomic_write_bytes(backup_path, raw_bytes)

    atomic_write_json(target, merged)
    return {
        "client": c_norm,
        "action": action,
        "written": True,
        "dry_run": False,
        "server_name": srv_name,
        "config_path": str(target),
        "backup_path": str(backup_path) if backup_path is not None else None,
        "entry": entry,
        "previous_entry": previous_entry,
        "snippet": snippet,
        "diff": diff,
    }


def uninstall_mcp_config(
    client: str,
    *,
    server_name: str = "omni-one",
    dry_run: bool = False,
    project: bool = False,
    config_path: Path | str | None = None,
) -> dict[str, Any]:
    """Remove only `server_name` from a client's MCP JSON config with backup & atomic write."""
    c_norm = (client or "").strip().lower()
    if c_norm not in CLIENT_CHOICES:
        raise ValueError(f"Unsupported MCP client {client!r}. Choose from: {', '.join(CLIENT_CHOICES)}")
    if c_norm == "print" and config_path is None:
        raise ValueError("Cannot uninstall from 'print' client without an explicit config_path.")
    srv_name = (server_name or "omni-one").strip()
    if not srv_name:
        raise ValueError("server_name cannot be empty")

    target = (
        Path(config_path).expanduser()
        if config_path is not None
        else resolve_client_config_path(c_norm, project=project)
    )
    if not target.exists():
        return {
            "client": c_norm,
            "action": "not_found",
            "removed": False,
            "written": False,
            "dry_run": dry_run,
            "server_name": srv_name,
            "config_path": str(target),
            "backup_path": None,
            "diff": "",
        }

    existing, raw_bytes = _read_existing_json_strict(target)
    servers = existing.get("mcpServers") or {}
    if srv_name not in servers:
        return {
            "client": c_norm,
            "action": "not_installed",
            "removed": False,
            "written": False,
            "dry_run": dry_run,
            "server_name": srv_name,
            "config_path": str(target),
            "backup_path": None,
            "diff": "",
        }

    updated = copy.deepcopy(existing)
    removed_entry = updated["mcpServers"].pop(srv_name)
    diff = _unified_json_diff(existing, updated, target.name)

    if dry_run:
        return {
            "client": c_norm,
            "action": "uninstall",
            "removed": True,
            "written": False,
            "dry_run": True,
            "server_name": srv_name,
            "config_path": str(target),
            "backup_path": None,
            "removed_entry": removed_entry,
            "diff": diff,
        }

    backup_path = _make_backup_path(target)
    atomic_write_bytes(backup_path, raw_bytes)
    atomic_write_json(target, updated)
    return {
        "client": c_norm,
        "action": "uninstall",
        "removed": True,
        "written": True,
        "dry_run": False,
        "server_name": srv_name,
        "config_path": str(target),
        "backup_path": str(backup_path),
        "removed_entry": removed_entry,
        "diff": diff,
    }


__all__ = [
    "CLIENT_CHOICES",
    "resolve_client_config_path",
    "build_mcp_server_entry",
    "install_mcp_config",
    "uninstall_mcp_config",
]
