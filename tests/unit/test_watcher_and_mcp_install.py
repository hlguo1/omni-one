"""Unit tests for Folder Watcher (watcher.py), MCP Installer (mcp_install.py), and LocalStore snapshots/retries."""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import pytest

from omni_one.infra.store import LocalStore
from omni_one.packs.close_memory import CloseMemory
from omni_one.packs.mcp_install import (
    CLIENT_CHOICES,
    build_mcp_server_entry,
    install_mcp_config,
    resolve_client_config_path,
    uninstall_mcp_config,
)
from omni_one.packs.seller_close import build_daily_close
from omni_one.packs.seller_os import build_seller_briefing, ingest_seller_folder, make_seller_demo_folder
from omni_one.packs.seller_scenarios import run_all_scenarios
from omni_one.packs.watcher import (
    compute_folder_state_hash,
    run_watch_once,
    validate_watch_paths,
    watch_folder,
)

# ---------------------------------------------------------------------------
# LocalStore: lock-free snapshots + DuckDB transient lock retry
# ---------------------------------------------------------------------------


def test_store_latest_close_snapshots_and_list_shops(tmp_path: Path):
    data_dir = tmp_path / "data"
    store = LocalStore(data_root=data_dir, duckdb_path=data_dir / "omni.duckdb")

    demo = make_seller_demo_folder(tmp_path / "shop", seed=42)
    evs, _ = ingest_seller_folder(demo)
    close = build_daily_close(
        evs,
        build_seller_briefing(evs),
        run_all_scenarios(evs),
        shop="Harbor Goods",
        source_folder=demo,
        remember=True,
        memory_store=store,
    )
    assert close["memory"]["seq"] == 1

    # CloseMemory.record_close automatically saved the lock-free snapshot
    loaded = store.load_latest_close("Harbor Goods")
    assert loaded is not None
    assert loaded["close"]["kpis"]["true_profit"] == 169.09
    assert loaded["proof"] is not None
    assert loaded["proof"]["close_digest"] == close["proof"]["close_digest"]

    # Missing shop returns None
    assert store.load_latest_close("No Such Shop") is None

    # Second shop saved directly without history
    snap = store.save_latest_close("Solo Snapshot Co", close, proof=None)
    assert Path(snap["close_path"]).exists()
    assert snap["proof_path"] is None

    shops = store.list_latest_shops()
    by_name = {s["shop"]: s for s in shops}
    assert "Harbor Goods" in by_name
    assert by_name["Harbor Goods"]["has_latest"] is True
    assert by_name["Harbor Goods"]["close_history"]["count"] == 1
    assert by_name["Harbor Goods"]["close_history"]["latest_seq"] == 1
    assert "Solo Snapshot Co" in by_name
    assert by_name["Solo Snapshot Co"]["close_history"]["count"] == 0

    # Verify CloseMemory.record_close never breaks if save_latest_close raises
    def _boom(*_a, **_kw):
        raise OSError("disk temporarily unavailable")

    store.save_latest_close = _boom  # type: ignore[method-assign]
    mem = CloseMemory(store=store)
    rec = mem.record_close("Harbor Goods", close)
    assert rec["seq"] == 2


def test_store_duck_write_retries_transient_lock_contention(tmp_path: Path):
    data_dir = tmp_path / "data_retry"
    store = LocalStore(data_root=data_dir, duckdb_path=data_dir / "omni.duckdb")
    attempts = {"n": 0}

    def _flaky() -> str:
        attempts["n"] += 1
        if attempts["n"] < 3:
            raise RuntimeError("IO Error: Could not set lock on file: Conflicting lock")
        return "ok"

    assert store._duck_write(_flaky, retries=3, base_delay=0.001) == "ok"
    assert attempts["n"] == 3

    # Non-lock errors fail immediately without unnecessary retries
    non_lock_attempts = {"n": 0}

    def _syntax_err() -> None:
        non_lock_attempts["n"] += 1
        raise ValueError("syntax error")

    with pytest.raises(ValueError, match="syntax error"):
        store._duck_write(_syntax_err, retries=3, base_delay=0.001)
    assert non_lock_attempts["n"] == 1


# ---------------------------------------------------------------------------
# Watcher tests
# ---------------------------------------------------------------------------


def test_watcher_run_once_change_no_change_and_temp_file_ignore(tmp_path: Path):
    watch_dir = make_seller_demo_folder(tmp_path / "inbox", seed=42)
    out_dir = tmp_path / "out_bundle"
    data_dir = tmp_path / "data"
    store = LocalStore(data_root=data_dir, duckdb_path=data_dir / "omni.duckdb")

    # 1. First pass runs full close + writes morning_brief.html + saves latest snapshot
    r1 = run_watch_once(watch_dir, out_dir, shop="Watch Shop", store=store)
    assert r1["status"] == "closed"
    assert r1["changed"] is True
    assert r1["kpis"]["true_profit"] == 169.09
    assert (out_dir / "close.json").exists()
    assert (out_dir / "proof.json").exists()
    assert (out_dir / "morning_brief.html").exists()
    assert store.load_latest_close("Watch Shop") is not None

    # 2. Second pass with no changes skips cleanly
    r2 = run_watch_once(watch_dir, out_dir, shop="Watch Shop", store=store)
    assert r2["status"] == "unchanged"
    assert r2["changed"] is False
    assert r2["state_hash"] == r1["state_hash"]

    # 3. Dropping temp/partial/dot/Office/pycache files MUST NOT change hash or trigger close
    (watch_dir / ".DS_Store").write_text("junk", encoding="utf-8")
    (watch_dir / "orders.csv.tmp").write_text("partial", encoding="utf-8")
    (watch_dir / "orders.csv.part").write_text("partial", encoding="utf-8")
    (watch_dir / "orders.csv.crdownload").write_text("partial", encoding="utf-8")
    (watch_dir / "orders.csv.download").write_text("partial", encoding="utf-8")
    (watch_dir / "~$inventory.xlsx").write_text("lock", encoding="utf-8")
    (watch_dir / "__pycache__").mkdir()
    (watch_dir / "__pycache__" / "mod.cpython-312.pyc").write_bytes(b"\x00\x01")
    (watch_dir / ".hidden_dir").mkdir()
    (watch_dir / ".hidden_dir" / "secret.csv").write_text("a,b\n1,2\n", encoding="utf-8")

    # Escaping symlink outside watch_dir MUST be ignored
    outside = tmp_path / "outside_secret.txt"
    outside.write_text("outside data", encoding="utf-8")
    os.symlink(outside, watch_dir / "escape_link.txt")

    h_after_noise, files_after_noise = compute_folder_state_hash(watch_dir)
    assert h_after_noise == r1["state_hash"]
    assert "escape_link.txt" not in files_after_noise
    assert not any(f.endswith((".tmp", ".part", ".crdownload", ".download")) for f in files_after_noise)

    r3 = run_watch_once(watch_dir, out_dir, shop="Watch Shop", store=store)
    assert r3["status"] == "unchanged"
    assert r3["changed"] is False

    # 4. Modifying a real file triggers a fresh close
    orders_file = watch_dir / "shopify_orders.csv"
    orders_file.write_text(
        orders_file.read_text(encoding="utf-8") + "\n# updated note\n",
        encoding="utf-8",
    )
    r4 = run_watch_once(watch_dir, out_dir, shop="Watch Shop", store=store)
    assert r4["status"] == "closed"
    assert r4["changed"] is True
    assert r4["state_hash"] != r1["state_hash"]


def test_watcher_validate_paths_rejects_loops_and_system_roots(tmp_path: Path):
    watch_dir = tmp_path / "inbox"
    watch_dir.mkdir()

    # out_dir inside watch_dir -> infinite close loop rejected
    with pytest.raises(ValueError, match="infinite close loop"):
        validate_watch_paths(watch_dir, watch_dir / "out")

    # out_dir == watch_dir -> rejected
    with pytest.raises(ValueError, match="infinite close loop"):
        validate_watch_paths(watch_dir, watch_dir)

    # Blocked system roots -> rejected
    safe_out = tmp_path / "safe_out"
    for bad in ("/", "/etc", "/proc", "/sys", "/root"):
        with pytest.raises(ValueError):
            validate_watch_paths(Path(bad), safe_out)
    with pytest.raises(ValueError):
        validate_watch_paths(watch_dir, Path("/etc/omni_out"))


def test_watch_folder_debounced_cycles_and_keyboard_interrupt(tmp_path: Path):
    watch_dir = make_seller_demo_folder(tmp_path / "inbox", seed=42)
    out_dir = tmp_path / "out"
    data_dir = tmp_path / "data"
    store = LocalStore(data_root=data_dir, duckdb_path=data_dir / "omni.duckdb")

    seen: list[str] = []
    summary = watch_folder(
        watch_dir,
        out_dir,
        shop="Loop Shop",
        poll_interval_sec=0.0,
        debounce_sec=0.01,
        max_cycles=2,
        store=store,
        on_cycle=lambda r: seen.append(r["status"]),
    )
    assert summary["cycles"] == 2
    assert summary["closes_run"] == 1
    assert summary["skips"] == 1
    assert seen == ["closed", "unchanged"]

    # KeyboardInterrupt stops cleanly
    def _interrupt(_res: dict) -> None:
        raise KeyboardInterrupt

    summary_kb = watch_folder(
        watch_dir,
        out_dir,
        shop="Loop Shop",
        poll_interval_sec=0.0,
        debounce_sec=0.0,
        max_cycles=10,
        store=store,
        on_cycle=_interrupt,
    )
    assert summary_kb["stopped_by"] == "keyboard_interrupt"
    assert summary_kb["cycles"] == 1


# ---------------------------------------------------------------------------
# MCP Installer / Uninstaller tests
# ---------------------------------------------------------------------------


def test_mcp_resolve_paths_and_server_entry(tmp_path: Path):
    assert CLIENT_CHOICES == ("claude", "claude-code", "cursor", "windsurf", "print")
    home = tmp_path / "home"
    cwd = tmp_path / "proj"

    assert resolve_client_config_path("claude", platform_name="darwin", home=home) == (
        home / "Library" / "Application Support" / "Claude" / "claude_desktop_config.json"
    )
    assert resolve_client_config_path("claude", platform_name="win32", home=home) == (
        home / "AppData" / "Roaming" / "Claude" / "claude_desktop_config.json"
    )
    assert resolve_client_config_path("claude", platform_name="linux", home=home) == (
        home / ".config" / "Claude" / "claude_desktop_config.json"
    )
    assert resolve_client_config_path("claude-code", project=False, home=home) == home / ".claude.json"
    assert resolve_client_config_path("claude-code", project=True, cwd=cwd) == cwd / ".mcp.json"
    assert resolve_client_config_path("cursor", project=False, home=home) == home / ".cursor" / "mcp.json"
    assert resolve_client_config_path("cursor", project=True, cwd=cwd) == cwd / ".cursor" / "mcp.json"
    assert resolve_client_config_path("windsurf", project=False, home=home) == (
        home / ".codeium" / "windsurf" / "mcp_config.json"
    )
    assert resolve_client_config_path("windsurf", project=True, cwd=cwd) == (
        cwd / ".windsurf" / "mcp_config.json"
    )

    with pytest.raises(ValueError):
        resolve_client_config_path("unknown-ide")
    with pytest.raises(ValueError):
        resolve_client_config_path("print")

    entry = build_mcp_server_entry(
        data_dir=str(tmp_path / "omni_data"),
        allowed_root=str(tmp_path / "inbox"),
    )
    assert entry["command"] == os.path.abspath(sys.executable)
    assert entry["args"] == ["-m", "omni_one.mcp_server"]
    assert "PYTHONPATH" in entry["env"]
    assert entry["env"]["PYTHONPATH"].endswith("src")
    assert entry["env"]["OMNI_DATA_DIR"] == str((tmp_path / "omni_data").resolve())
    assert entry["env"]["ALLOWED_ROOT"] == str((tmp_path / "inbox").resolve())


def test_mcp_install_merge_preserve_backup_dry_run_corrupt_refusal_and_uninstall(tmp_path: Path):
    # 1. Print client produces snippet without touching disk
    printed = install_mcp_config("print")
    assert printed["written"] is False
    assert printed["config_path"] is None
    assert "omni-one" in printed["snippet"]["mcpServers"]
    assert printed["entry"]["command"] == os.path.abspath(sys.executable)

    # 2. Existing config with unrelated keys & servers
    cfg_path = tmp_path / "claude_desktop_config.json"
    original_data = {
        "theme": "dark",
        "globalShortcut": "Cmd+Shift+O",
        "mcpServers": {
            "filesystem": {"command": "npx", "args": ["-y", "@modelcontextprotocol/server-filesystem"]}
        },
    }
    original_raw = json.dumps(original_data, indent=2)
    cfg_path.write_text(original_raw, encoding="utf-8")

    # 3. dry_run=True returns diff/preview with ZERO disk writes and ZERO backup files
    dry = install_mcp_config("claude", config_path=cfg_path, dry_run=True)
    assert dry["written"] is False
    assert dry["dry_run"] is True
    assert dry["backup_path"] is None
    assert "omni-one" in dry["diff"]
    assert cfg_path.read_text(encoding="utf-8") == original_raw
    assert list(tmp_path.glob("*.bak.*")) == []

    # 4. Real install merges ONLY mcpServers["omni-one"], preserves everything else, creates .bak backup
    inst = install_mcp_config("claude", config_path=cfg_path)
    assert inst["written"] is True
    assert inst["action"] == "install"
    assert inst["backup_path"] is not None
    bak = Path(inst["backup_path"])
    assert bak.exists()
    assert ".bak." in bak.name
    assert bak.read_text(encoding="utf-8") == original_raw

    after = json.loads(cfg_path.read_text(encoding="utf-8"))
    assert after["theme"] == "dark"
    assert after["globalShortcut"] == "Cmd+Shift+O"
    assert after["mcpServers"]["filesystem"] == original_data["mcpServers"]["filesystem"]
    assert after["mcpServers"]["omni-one"]["command"] == os.path.abspath(sys.executable)
    assert after["mcpServers"]["omni-one"]["args"] == ["-m", "omni_one.mcp_server"]

    # 5. Uninstall removes ONLY omni-one, creates backup, preserves filesystem & unrelated keys
    uninst = uninstall_mcp_config("claude", config_path=cfg_path)
    assert uninst["removed"] is True
    assert uninst["written"] is True
    assert uninst["backup_path"] is not None
    assert Path(uninst["backup_path"]).exists()

    post_uninst = json.loads(cfg_path.read_text(encoding="utf-8"))
    assert "omni-one" not in post_uninst["mcpServers"]
    assert post_uninst["mcpServers"]["filesystem"] == original_data["mcpServers"]["filesystem"]
    assert post_uninst["theme"] == "dark"

    # Uninstalling again reports not_installed without rewriting
    uninst2 = uninstall_mcp_config("claude", config_path=cfg_path)
    assert uninst2["removed"] is False
    assert uninst2["action"] == "not_installed"

    # 6. Malformed JSON fails closed (ValueError) and NEVER wipes/modifies the user's file!
    corrupt_path = tmp_path / "corrupt.json"
    corrupt_raw = '{"mcpServers": { "broken": '
    corrupt_path.write_text(corrupt_raw, encoding="utf-8")
    with pytest.raises(ValueError, match="malformed JSON"):
        install_mcp_config("cursor", config_path=corrupt_path)
    assert corrupt_path.read_text(encoding="utf-8") == corrupt_raw

    # Non-dict JSON also fails closed
    list_path = tmp_path / "list.json"
    list_path.write_text("[1, 2, 3]", encoding="utf-8")
    with pytest.raises(ValueError, match="top-level JSON must be an object"):
        install_mcp_config("cursor", config_path=list_path)
    assert list_path.read_text(encoding="utf-8") == "[1, 2, 3]"
