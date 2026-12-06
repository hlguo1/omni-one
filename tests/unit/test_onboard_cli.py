"""End-to-end CLI subprocess tests for Omni-One v2.1 adoption commands."""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

from omni_one.packs.seller_os import make_seller_demo_folder


def _cli_env(tmp_path: Path) -> dict[str, str]:
    data_dir = tmp_path / "omni_data"
    env = dict(os.environ)
    env.update(
        {
            "PYTHONPATH": "src",
            "SELLER_LLM": "mock",
            "SELLER_MAX_LLM_USD": "0.0",
            "OMNI_DATA_DIR": str(data_dir),
            "DUCKDB_PATH": str(data_dir / "omni.duckdb"),
        }
    )
    return env


def _run_cli(args: list[str], env: dict[str, str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, "-m", "omni_one.cli", *args],
        capture_output=True,
        text=True,
        env=env,
        check=False,
    )


def test_cli_onboard_non_interactive_demo(tmp_path: Path):
    """omni-one onboard --non-interactive --demo initializes workspace, verified close, HTML brief & checklist."""
    env = _cli_env(tmp_path)
    ws = tmp_path / "my_ws"
    proc = _run_cli(
        [
            "onboard",
            "--shop",
            "Onboard Shop",
            "--workspace",
            str(ws),
            "--demo",
            "--tax-rate",
            "25.0",
            "--non-interactive",
            "--mcp-client",
            "none",
        ],
        env,
    )
    assert proc.returncode == 0, proc.stderr + proc.stdout
    assert "VERIFIED" in proc.stdout
    cfg = json.loads((ws / "omni_workspace.json").read_text(encoding="utf-8"))
    assert cfg["shop"] == "Onboard Shop"
    assert (ws / "close_today" / "close.json").exists()
    assert (ws / "close_today" / "proof.json").exists()
    assert (ws / "close_today" / "morning_brief.html").exists()


def test_cli_prove_and_verify_tamper_detection(tmp_path: Path):
    """omni-one prove emits <out>.json + <out>.html and --verify passes authentic / rejects tampered."""
    env = _cli_env(tmp_path)
    cert_prefix = tmp_path / "profit_cert"

    p_list = _run_cli(["prove", "--demo", "--list-claims"], env)
    assert p_list.returncode == 0, p_list.stderr + p_list.stdout
    assert "kpi:true_profit" in p_list.stdout

    p_issue = _run_cli(
        [
            "prove",
            "--demo",
            "--claim",
            "kpi:true_profit",
            "--recipient",
            "First Bank",
            "--out",
            str(cert_prefix),
        ],
        env,
    )
    assert p_issue.returncode == 0, p_issue.stderr + p_issue.stdout
    cert_json = Path(f"{cert_prefix}.json")
    cert_html = Path(f"{cert_prefix}.html")
    assert cert_json.exists() and cert_html.exists()
    assert "OmniProofVerifier" in cert_html.read_text(encoding="utf-8")

    # Verify authentic disclosure -> exit 0
    p_ver = _run_cli(["prove", "--verify", str(cert_json)], env)
    assert p_ver.returncode == 0, p_ver.stderr + p_ver.stdout
    assert "VERIFIED" in p_ver.stdout

    # Tamper value -> exit non-zero
    disc = json.loads(cert_json.read_text(encoding="utf-8"))
    disc["claim"]["value"] = 99999.99
    tampered = tmp_path / "tampered.json"
    tampered.write_text(json.dumps(disc), encoding="utf-8")
    p_bad = _run_cli(["prove", "--verify", str(tampered)], env)
    assert p_bad.returncode == 1
    assert "TAMPERED" in p_bad.stdout or "FAILED" in p_bad.stdout


def test_cli_digest_demo_html(tmp_path: Path):
    """omni-one digest --demo writes standalone zero-CDN Morning Brief HTML."""
    env = _cli_env(tmp_path)
    out_html = tmp_path / "brief.html"
    proc = _run_cli(
        ["digest", "--demo", "--shop", "Digest Shop", "--sales-tax", "6.0", "--income-tax", "25.0", "--out", str(out_html)],
        env,
    )
    assert proc.returncode == 0, proc.stderr + proc.stdout
    assert out_html.exists()
    content = out_html.read_text(encoding="utf-8")
    assert "Omni-One Morning Brief" in content
    assert "Digest Shop" in content
    assert "https://" not in content


def test_cli_watch_once_idempotent(tmp_path: Path):
    """omni-one watch --once closes on first run and skips when unchanged on second run."""
    env = _cli_env(tmp_path)
    shop_dir = make_seller_demo_folder(tmp_path / "watch_shop", seed=42)
    out_dir = tmp_path / "watch_out"

    p1 = _run_cli(["watch", "--folder", str(shop_dir), "--out", str(out_dir), "--shop", "Watch Shop", "--once"], env)
    assert p1.returncode == 0, p1.stderr + p1.stdout
    assert "CLOSED" in p1.stdout
    assert (out_dir / "close.json").exists()
    assert (out_dir / "morning_brief.html").exists()

    p2 = _run_cli(["watch", "--folder", str(shop_dir), "--out", str(out_dir), "--shop", "Watch Shop", "--once"], env)
    assert p2.returncode == 0, p2.stderr + p2.stdout
    assert "UNCHANGED" in p2.stdout


def test_cli_checklist_and_done(tmp_path: Path):
    """omni-one checklist sync + list + done + undo + clear work end-to-end."""
    env = _cli_env(tmp_path)
    shop = "Checklist Shop"

    p_sync = _run_cli(["checklist", "sync", "--shop", shop, "--demo"], env)
    assert p_sync.returncode == 0, p_sync.stderr + p_sync.stdout
    assert "ACTION CHECKLIST" in p_sync.stdout

    # Read persisted checklist file to grab first exact item_id
    ck_dir = tmp_path / "omni_data" / "checklists"
    ck_files = list(ck_dir.glob("*.json"))
    assert len(ck_files) == 1
    first_id = json.loads(ck_files[0].read_text(encoding="utf-8"))["items"][0]["item_id"]

    p_done = _run_cli(["done", first_id, "--shop", shop, "--note", "shipped"], env)
    assert p_done.returncode == 0, p_done.stderr + p_done.stdout
    assert "DONE" in p_done.stdout

    p_undo = _run_cli(["checklist", "undo", "--shop", shop, "--item", first_id], env)
    assert p_undo.returncode == 0, p_undo.stderr + p_undo.stdout
    assert "REOPENED" in p_undo.stdout

    p_clear = _run_cli(["checklist", "clear", "--shop", shop], env)
    assert p_clear.returncode == 0, p_clear.stderr + p_clear.stdout


def test_cli_mcp_inspect_and_install_dry_run(tmp_path: Path):
    """omni-one mcp inspect passes all checks; mcp install print & dry-run cursor work cleanly."""
    env = _cli_env(tmp_path)

    p_insp = _run_cli(["mcp", "inspect"], env)
    assert p_insp.returncode == 0, p_insp.stderr + p_insp.stdout
    assert "MCP INSPECT PASS" in p_insp.stdout
    assert "24 tools" in p_insp.stdout

    p_print = _run_cli(["mcp", "install", "--client", "print"], env)
    assert p_print.returncode == 0, p_print.stderr + p_print.stdout
    snippet = json.loads(p_print.stdout)
    assert "omni-one" in snippet["mcpServers"]
    assert snippet["mcpServers"]["omni-one"]["args"] == ["-m", "omni_one.mcp_server"]

    cfg_path = tmp_path / "cursor_mcp.json"
    p_dry = _run_cli(
        ["mcp", "install", "--client", "cursor", "--config-path", str(cfg_path), "--dry-run"],
        env,
    )
    assert p_dry.returncode == 0, p_dry.stderr + p_dry.stdout
    assert "DRY-RUN" in p_dry.stdout
    assert not cfg_path.exists()
