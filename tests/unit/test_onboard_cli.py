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
    """omni-one mcp inspect passes all 8 checks; mcp install print & dry-run cursor work cleanly."""
    env = _cli_env(tmp_path)

    p_insp = _run_cli(["mcp", "inspect"], env)
    assert p_insp.returncode == 0, p_insp.stderr + p_insp.stdout
    assert "MCP INSPECT PASS (8/8 checks)" in p_insp.stdout
    assert "server=4.1.0" in p_insp.stdout
    assert "62 tools" in p_insp.stdout
    assert "39 concrete resources" in p_insp.stdout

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


def test_cli_ledger_demo_formats_and_out_dir(tmp_path: Path):
    """omni-one ledger supports summary, qbo, xero, beancount, json, --no-tax, --out, and close dir."""
    env = _cli_env(tmp_path)

    # 1) Beancount output
    p_bc = _run_cli(["ledger", "--demo", "--format", "beancount"], env)
    assert p_bc.returncode == 0, p_bc.stderr + p_bc.stdout
    assert "open Assets:MarketplaceClearing USD" in p_bc.stdout
    assert "balanced: TRUE" in p_bc.stdout

    # 2) QBO and Xero CSV outputs
    p_qbo = _run_cli(["ledger", "--demo", "--format", "qbo"], env)
    assert p_qbo.returncode == 0, p_qbo.stderr + p_qbo.stdout
    assert "JournalNo,JournalDate,AccountName,Debits,Credits,Description,Name" in p_qbo.stdout

    p_xero = _run_cli(["ledger", "--demo", "--format", "xero", "--sales-tax", "6.0"], env)
    assert p_xero.returncode == 0, p_xero.stderr + p_xero.stdout
    assert "*Narration,*Date,Description,*AccountCode,*TaxRate,*Amount" in p_xero.stdout

    # 3) JSON output with --no-tax
    p_json = _run_cli(["ledger", "--demo", "--format", "json", "--no-tax"], env)
    assert p_json.returncode == 0, p_json.stderr + p_json.stdout
    journal = json.loads(p_json.stdout)
    assert journal["balanced"] is True
    assert journal["tax_entries_included"] is False
    assert journal["total_debits_cents"] == journal["total_credits_cents"] > 0

    # 4) Summary output
    p_sum = _run_cli(["ledger", "--demo"], env)
    assert p_sum.returncode == 0, p_sum.stderr + p_sum.stdout
    assert "BALANCED=True" in p_sum.stdout

    # 5) Write all 4 files via --out
    out_dir = tmp_path / "ledger_out"
    p_out = _run_cli(["ledger", "--demo", "--income-tax", "25.0", "--out", str(out_dir)], env)
    assert p_out.returncode == 0, p_out.stderr + p_out.stdout
    for fname in ("ledger_journal.json", "qbo_journal.csv", "xero_journal.csv", "close.beancount"):
        assert (out_dir / fname).exists(), f"missing {fname}"

    # 6) Run ledger directly against a real close bundle directory
    close_dir = tmp_path / "close_bundle"
    p_close = _run_cli(["close", "--demo", "--out", str(close_dir)], env)
    assert p_close.returncode == 0, p_close.stderr + p_close.stdout
    p_from_dir = _run_cli(["ledger", str(close_dir), "--format", "json"], env)
    assert p_from_dir.returncode == 0, p_from_dir.stderr + p_from_dir.stdout
    j_from_dir = json.loads(p_from_dir.stdout)
    assert j_from_dir["balanced"] is True
    assert j_from_dir["tax_entries_included"] is True


def test_cli_diff_demo_and_files(tmp_path: Path):
    """omni-one diff supports --demo (terminal/markdown/json), --out, and explicit close file pairs."""
    env = _cli_env(tmp_path)

    p_term = _run_cli(["diff", "--demo"], env)
    assert p_term.returncode == 0, p_term.stderr + p_term.stdout
    assert "PROFIT VARIANCE BRIDGE" in p_term.stdout
    assert "CHAIN_INTACT" in p_term.stdout

    md_out = tmp_path / "diff_report.md"
    p_md = _run_cli(["diff", "--demo", "--format", "markdown", "--out", str(md_out)], env)
    assert p_md.returncode == 0, p_md.stderr + p_md.stdout
    assert md_out.exists()
    md_text = md_out.read_text(encoding="utf-8")
    assert "## Omni-One Close Diff" in md_text
    assert "CHAIN_INTACT" in md_text

    p_json = _run_cli(["diff", "--demo", "--format", "json"], env)
    assert p_json.returncode == 0, p_json.stderr + p_json.stdout
    diff_obj = json.loads(p_json.stdout)
    assert diff_obj["vcp_chain"]["chain_intact"] is True
    assert diff_obj["profit_bridge"]["bridge_residual_usd"] == 0.0

    # Explicit two close.json files
    from omni_one.packs.close_diff import make_demo_diff_pair

    day1, day2 = make_demo_diff_pair()
    f1 = tmp_path / "day1.json"
    f2 = tmp_path / "day2.json"
    f1.write_text(json.dumps(day1), encoding="utf-8")
    f2.write_text(json.dumps(day2), encoding="utf-8")

    p_pair = _run_cli(["diff", str(f1), str(f2), "--format", "json"], env)
    assert p_pair.returncode == 0, p_pair.stderr + p_pair.stdout
    pair_obj = json.loads(p_pair.stdout)
    assert pair_obj["vcp_chain"]["chain_status"] == "CHAIN_INTACT"
    assert pair_obj["profit_bridge"]["true_profit_delta_usd"] == diff_obj["profit_bridge"]["true_profit_delta_usd"]


def test_cli_audit_packet_build_verify_and_isolated_script(tmp_path: Path):
    """omni-one audit-packet builds folder+zip, verifies zip/folder, passes isolated verify.py, and rejects tamper."""
    env = _cli_env(tmp_path)
    pkt_dir = tmp_path / "cli_audit"
    pkt_zip = tmp_path / "cli_audit.zip"

    # 1) Build both folder + deterministic zip with JSON output
    p_build = _run_cli(
        [
            "audit-packet",
            "--demo",
            "--shop",
            "Audit CLI Shop",
            "--out",
            str(pkt_dir),
            "--zip",
            str(pkt_zip),
            "--json",
        ],
        env,
    )
    assert p_build.returncode == 0, p_build.stderr + p_build.stdout
    meta = json.loads(p_build.stdout)
    assert meta["shop"] == "Audit CLI Shop"
    assert meta["packet_merkle_root"]
    assert meta["ledger_summary"]["balanced"] is True
    assert pkt_dir.is_dir() and (pkt_dir / "verify.py").is_file()
    assert pkt_zip.is_file()

    # 2) Verify .zip via CLI
    p_ver_zip = _run_cli(["audit-packet", "--verify", str(pkt_zip)], env)
    assert p_ver_zip.returncode == 0, p_ver_zip.stderr + p_ver_zip.stdout
    assert "VERIFIED" in p_ver_zip.stdout

    # 3) Verify extracted folder via standalone isolated Python (-I, zero omni_one imports)
    p_iso = subprocess.run(
        [sys.executable, "-I", str(pkt_dir / "verify.py"), "--json"],
        capture_output=True,
        text=True,
        check=False,
    )
    assert p_iso.returncode == 0, p_iso.stderr + p_iso.stdout
    iso_report = json.loads(p_iso.stdout)
    assert iso_report["verified"] is True
    assert iso_report["packet_merkle_root"] == meta["packet_merkle_root"]

    # 4) Tamper one byte in close.csv -> both CLI verify and standalone verify.py fail with exit 1
    csv_path = pkt_dir / "close.csv"
    csv_path.write_text(csv_path.read_text(encoding="utf-8") + "\ntampered,1\n", encoding="utf-8")
    p_bad = _run_cli(["audit-packet", "--verify", str(pkt_dir), "--json"], env)
    assert p_bad.returncode == 1
    bad_report = json.loads(p_bad.stdout)
    assert bad_report["verified"] is False
    assert "close.csv" in bad_report["tampered_files"]


def test_cli_fx_uniform_components_markdown_json_and_errors(tmp_path: Path):
    """omni-one fx supports uniform EUR, --components, --markdown, --json, --rates-file, and exits 1 on bad currency."""
    env = _cli_env(tmp_path)

    # 1) Uniform EUR terminal report
    p_eur = _run_cli(["fx", "--demo", "--base", "EUR"], env)
    assert p_eur.returncode == 0, p_eur.stderr + p_eur.stdout
    assert "NORMALIZED P&L (EUR)" in p_eur.stdout
    assert "VERIFIED" in p_eur.stdout

    # 2) Cross-border --components + --json
    p_mix = _run_cli(
        [
            "fx",
            "--demo",
            "--base",
            "USD",
            "--components",
            "gmv=EUR,fees=EUR,shipping=GBP,cogs=CNY",
            "--json",
        ],
        env,
    )
    assert p_mix.returncode == 0, p_mix.stderr + p_mix.stdout
    mix = json.loads(p_mix.stdout)
    assert mix["mode"] == "mixed_cross_border"
    assert mix["identity_verified"] is True
    assert set(mix["exposure"]["non_base_currencies"]) == {"CNY", "EUR", "GBP"}

    # 3) GFM Markdown output (including zero-decimal JPY)
    p_md = _run_cli(["fx", "--demo", "--base", "JPY", "--markdown"], env)
    assert p_md.returncode == 0, p_md.stderr + p_md.stdout
    assert "## Omni-One Multi-Currency FX Normalization" in p_md.stdout
    assert "`JPY`" in p_md.stdout

    # 4) Custom offline --rates-file
    rates_path = tmp_path / "custom_rates.json"
    rates_path.write_text(json.dumps({"EUR": "1.12", "GBP": "1.30"}), encoding="utf-8")
    p_rates = _run_cli(
        ["fx", "--demo", "--base", "EUR", "--rates-file", str(rates_path), "--json"],
        env,
    )
    assert p_rates.returncode == 0, p_rates.stderr + p_rates.stdout
    r_obj = json.loads(p_rates.stdout)
    assert r_obj["rates_source"] == "file:custom_rates.json"
    assert r_obj["identity_verified"] is True

    # 5) Invalid currency -> friendly error & exit 1
    p_bad = _run_cli(["fx", "--demo", "--base", "INVALID"], env)
    assert p_bad.returncode == 1


def test_cli_sentinel_demo_no_drift_series_json_markdown_and_errors(tmp_path: Path):
    """omni-one sentinel supports --demo, --no-drift, --days, --series-json, --markdown, --json, and error exits."""
    from omni_one.packs.margin_sentinel import make_demo_sentinel_series

    env = _cli_env(tmp_path)

    # 1) Demo terminal output with injected drift
    p_term = _run_cli(["sentinel", "--demo", "--shop", "CLI Sentinel Shop"], env)
    assert p_term.returncode == 0, p_term.stderr + p_term.stdout
    assert "OMNI-ONE MARGIN SENTINEL" in p_term.stdout
    assert "CLI Sentinel Shop" in p_term.stdout
    assert "Intact: True" in p_term.stdout

    # 2) Demo --no-drift --json -> HEALTHY, 0 alerts
    p_ok = _run_cli(["sentinel", "--demo", "--no-drift", "--days", "10", "--json"], env)
    assert p_ok.returncode == 0, p_ok.stderr + p_ok.stdout
    ok_obj = json.loads(p_ok.stdout)
    assert ok_obj["schema_version"] == "sentinel-1.0"
    assert ok_obj["observations"] == 10
    assert ok_obj["status"] == "HEALTHY"
    assert ok_obj["alerts"] == []

    # 3) Demo --markdown
    p_md = _run_cli(["sentinel", "--demo", "--markdown"], env)
    assert p_md.returncode == 0, p_md.stderr + p_md.stdout
    assert "## Omni-One Margin Sentinel" in p_md.stdout
    assert "### Early-Warning Alerts" in p_md.stdout

    # 4) Custom --series-json file
    series_path = tmp_path / "series.json"
    series_path.write_text(
        json.dumps(make_demo_sentinel_series(seed=9, days=7, shop="JSON File Shop", inject_drift=True)),
        encoding="utf-8",
    )
    p_file = _run_cli(["sentinel", "--series-json", str(series_path), "--json"], env)
    assert p_file.returncode == 0, p_file.stderr + p_file.stdout
    file_obj = json.loads(p_file.stdout)
    assert file_obj["observations"] == 7
    assert file_obj["shop"] == "JSON File Shop"
    assert file_obj["vcp_chain"]["chain_intact"] is True

    # 5) Invalid --days and missing --series-json -> exit 1
    assert _run_cli(["sentinel", "--demo", "--days", "0"], env).returncode == 1
    assert _run_cli(["sentinel", "--series-json", str(tmp_path / "missing.json")], env).returncode == 1


def test_cli_notify_all_channels_sentinel_out_html_only_and_errors(tmp_path: Path):
    """omni-one notify formats slack/discord/teams/email, supports --include-sentinel, --out, --html-only, and exits 1 on bad channel."""
    env = _cli_env(tmp_path)

    # 1) Slack JSON to stdout
    p_slack = _run_cli(["notify", "--demo", "--channel", "slack", "--shop", "CLI Notify Shop"], env)
    assert p_slack.returncode == 0, p_slack.stderr + p_slack.stdout
    slack_obj = json.loads(p_slack.stdout)
    assert slack_obj["channel"] == "slack"
    assert slack_obj["schema_version"] == "notify-1.0"
    assert "CLI Notify Shop" in slack_obj["text"]
    assert len(slack_obj["blocks"]) >= 3

    # 2) Discord with --include-sentinel
    p_disc = _run_cli(["notify", "--demo", "--channel", "discord", "--include-sentinel"], env)
    assert p_disc.returncode == 0, p_disc.stderr + p_disc.stdout
    disc_obj = json.loads(p_disc.stdout)
    assert disc_obj["channel"] == "discord"
    assert "[SENTINEL" in disc_obj["content"]
    assert any("Margin Sentinel" in f["name"] for f in disc_obj["embeds"][0]["fields"])

    # 3) Teams written via --out
    teams_out = tmp_path / "teams_card.json"
    p_teams = _run_cli(
        ["notify", "--demo", "--channel", "teams", "--tax-rate", "20.0", "--out", str(teams_out)],
        env,
    )
    assert p_teams.returncode == 0, p_teams.stderr + p_teams.stdout
    assert teams_out.is_file()
    teams_obj = json.loads(teams_out.read_text(encoding="utf-8"))
    assert teams_obj["channel"] == "teams"
    assert teams_obj["attachments"][0]["content"]["type"] == "AdaptiveCard"

    # 4) Email --html-only
    p_html = _run_cli(["notify", "--demo", "--channel", "email", "--html-only"], env)
    assert p_html.returncode == 0, p_html.stderr + p_html.stdout
    assert p_html.stdout.startswith("<!DOCTYPE html>")
    assert "https://" not in p_html.stdout

    # 5) Unsupported channel and invalid --html-only combo -> exit 1
    p_bad_ch = _run_cli(["notify", "--demo", "--channel", "sms"], env)
    assert p_bad_ch.returncode == 1
    p_bad_html = _run_cli(["notify", "--demo", "--channel", "slack", "--html-only"], env)
    assert p_bad_html.returncode == 1


def test_cli_fee_audit_demo_folder_tickets_markdown_json_and_errors(tmp_path: Path):
    """omni-one fee-audit supports --demo, --folder, --tickets, --markdown, --json, and exits 1 on bad params."""
    env = _cli_env(tmp_path)

    # 1) Demo terminal output
    p_term = _run_cli(["fee-audit", "--demo", "--shop", "CLI Fee Shop"], env)
    assert p_term.returncode == 0, p_term.stderr + p_term.stdout
    assert "OMNI-ONE MARKETPLACE FEE AUDITOR" in p_term.stdout
    assert "CLI Fee Shop" in p_term.stdout
    assert "OVERCHARGED" in p_term.stdout

    # 2) Demo --json with custom period-days
    p_json = _run_cli(["fee-audit", "--demo", "--period-days", "7", "--json"], env)
    assert p_json.returncode == 0, p_json.stderr + p_json.stdout
    obj = json.loads(p_json.stdout)
    assert obj["schema_version"] == "fee-audit-1.0"
    assert obj["period_days"] == 7
    assert obj["total_overcharge_usd"] > 0
    assert {"etsy", "stripe"} <= set(obj["dispute_tickets"])

    # 3) --tickets copy-paste mode
    p_tix = _run_cli(["fee-audit", "--demo", "--tickets"], env)
    assert p_tix.returncode == 0, p_tix.stderr + p_tix.stdout
    assert "DISPUTE TICKET" in p_tix.stdout
    assert "Subject: Fee Overcharge Dispute" in p_tix.stdout

    # 4) --markdown mode
    p_md = _run_cli(["fee-audit", "--demo", "--markdown"], env)
    assert p_md.returncode == 0, p_md.stderr + p_md.stdout
    assert "## Omni-One Marketplace Fee Audit" in p_md.stdout

    # 5) Real --folder mode
    shop_dir = make_seller_demo_folder(tmp_path / "fee_cli_shop", seed=42)
    p_dir = _run_cli(["fee-audit", "--folder", str(shop_dir), "--json"], env)
    assert p_dir.returncode == 0, p_dir.stderr + p_dir.stdout
    assert json.loads(p_dir.stdout)["orders_audited"] > 0

    # 6) Invalid params -> exit 1
    assert _run_cli(["fee-audit", "--demo", "--period-days", "0"], env).returncode == 1
    assert _run_cli(["fee-audit", "--demo", "--tolerance-usd", "-1"], env).returncode == 1
    assert _run_cli(["fee-audit", "--demo", "--tolerance-bps", "-5"], env).returncode == 1


def test_cli_portfolio_demo_base_verify_no_ledger_markdown_json_and_errors(tmp_path: Path):
    """omni-one portfolio supports --demo, --base EUR, --verify, --no-ledger, --markdown, --json, and error exits."""
    env = _cli_env(tmp_path)

    # 1) Demo EUR with --verify (terminal)
    p_term = _run_cli(
        ["portfolio", "--demo", "--base", "EUR", "--name", "CLI Euro Group", "--verify"],
        env,
    )
    assert p_term.returncode == 0, p_term.stderr + p_term.stdout
    assert "OMNI-ONE MULTI-SHOP PORTFOLIO CONSOLIDATION" in p_term.stdout
    assert "CLI Euro Group" in p_term.stdout
    assert "VERIFICATION: VERIFIED" in p_term.stdout

    # 2) Demo --json --verify --no-ledger
    p_json = _run_cli(
        ["portfolio", "--demo", "--base", "USD", "--no-ledger", "--verify", "--json"],
        env,
    )
    assert p_json.returncode == 0, p_json.stderr + p_json.stdout
    obj = json.loads(p_json.stdout)
    assert obj["schema_version"] == "portfolio-1.0"
    assert obj["shop_count"] == 3
    assert obj["identity_verified"] is True
    assert obj["consolidated_ledger"] is None
    assert len(obj["portfolio_merkle_root"]) == 64
    assert obj["verification"]["verified"] is True

    # 3) Demo --markdown --verify
    p_md = _run_cli(["portfolio", "--demo", "--base", "GBP", "--markdown", "--verify"], env)
    assert p_md.returncode == 0, p_md.stderr + p_md.stdout
    assert "## Omni-One Multi-Shop Portfolio Consolidation" in p_md.stdout
    assert "VERIFIED" in p_md.stdout

    # 4) Invalid base currency -> exit 1
    assert _run_cli(["portfolio", "--demo", "--base", "NOPE"], env).returncode == 1


def test_cli_completion_shells_install_hint_and_errors(tmp_path: Path):
    """omni-one completion generates bash/zsh/fish scripts, --install-hint, and exits 1 on bad shell."""
    env = _cli_env(tmp_path)

    for sh, marker in (
        ("bash", "complete -F _omni_one_completions omni-one"),
        ("zsh", "#compdef omni-one"),
        ("fish", "complete -c omni-one -f"),
    ):
        p = _run_cli(["completion", sh], env)
        assert p.returncode == 0, p.stderr + p.stdout
        assert marker in p.stdout
        assert "fee-audit" in p.stdout
        assert "portfolio" in p.stdout
        assert "runway" in p.stdout
        assert "cohorts" in p.stdout
        assert "tax-season" in p.stdout
        assert "pricing" in p.stdout
        assert "landed-cost" in p.stdout
        assert "dead-stock" in p.stdout
        assert "ad-roas" in p.stdout
        assert "cfo" in p.stdout
        assert "subscriptions" in p.stdout
        assert "nexus" in p.stdout
        assert "statements" in p.stdout
        assert "rebalance" in p.stdout
        assert "ar-aging" in p.stdout
        assert "promo-audit" in p.stdout
        assert "budget-variance" in p.stdout
        assert "suppliers" in p.stdout
        assert "payroll" in p.stdout
        assert "shipping-audit" in p.stdout
        assert "cap-table" in p.stdout
        assert "intercompany" in p.stdout
        assert "debt-covenants" in p.stdout
        assert "rev-rec" in p.stdout
        assert "completion" in p.stdout
        assert "version" in p.stdout

        p_hint = _run_cli(["completion", sh, "--install-hint"], env)
        assert p_hint.returncode == 0, p_hint.stderr + p_hint.stdout
        assert f"completion {sh}" in p_hint.stdout

    p_bad = _run_cli(["completion", "tcsh"], env)
    assert p_bad.returncode == 1


def test_cli_version_plain_and_json_and_doctor_json(tmp_path: Path):
    """omni-one version (plain + --json) and omni-one doctor (rich table + --json) emit accurate v4.1 metadata."""
    env = _cli_env(tmp_path)

    # 1) version plain 1-line summary
    p_ver = _run_cli(["version"], env)
    assert p_ver.returncode == 0, p_ver.stderr + p_ver.stdout
    lines = [ln for ln in p_ver.stdout.strip().splitlines() if ln.strip()]
    assert len(lines) == 1
    assert "4.1.0" in lines[0]
    assert "62 tools" in lines[0]

    # 2) version --json
    p_ver_json = _run_cli(["version", "--json"], env)
    assert p_ver_json.returncode == 0, p_ver_json.stderr + p_ver_json.stdout
    v = json.loads(p_ver_json.stdout)
    assert v["edition"] == "4.1.0"
    assert v["mcp_version"] == "4.1.0"
    assert v["mcp_tools"] == 62
    assert v["mcp_resources"] == 41
    assert v["vcp_version"] == "vcp-1.0"
    assert v["closes"] == 12
    assert isinstance(v["package_version"], str) and v["package_version"]
    assert isinstance(v["python"], str) and v["python"]
    assert isinstance(v["platform"], str) and v["platform"]

    # 3) doctor plain rich output preserved
    p_doc = _run_cli(["doctor"], env)
    assert p_doc.returncode == 0, p_doc.stderr + p_doc.stdout
    assert "omni-one doctor" in p_doc.stdout
    assert "pipeline smoke" in p_doc.stdout

    # 4) doctor --json emits machine-readable JSON diagnostics
    p_doc_json = _run_cli(["doctor", "--json"], env)
    assert p_doc_json.returncode == 0, p_doc_json.stderr + p_doc_json.stdout
    d = json.loads(p_doc_json.stdout)
    assert d["edition"] == "4.1.0"
    assert isinstance(d["python"], str) and d["python"]
    assert isinstance(d["dependencies"], dict) and "fastapi" in d["dependencies"]
    assert d["pipeline_smoke"]["ok"] is True
    assert d["pipeline_smoke"]["llm_bypassed"] is True
    assert isinstance(d["checks"], list) and len(d["checks"]) >= 6


def test_cli_runway_demo_terms_folder_markdown_json_and_errors(tmp_path: Path):
    """omni-one runway supports --demo, --terms, --folder, --markdown, --json, and exits 1 on invalid terms/horizon."""
    env = _cli_env(tmp_path)

    # 1) Demo terminal output
    p_term = _run_cli(["runway", "--demo", "--shop", "CLI Runway Shop"], env)
    assert p_term.returncode == 0, p_term.stderr + p_term.stdout
    assert "OMNI-ONE WORKING-CAPITAL CASH RUNWAY" in p_term.stdout
    assert "CLI Runway Shop" in p_term.stdout
    assert "SQUEEZE_RISK" in p_term.stdout

    # 2) Demo --terms NET15 --json -> COMFORTABLE & conservation_verified
    p_json = _run_cli(
        [
            "runway",
            "--demo",
            "--terms",
            "NET15",
            "--horizon",
            "45",
            "--payout-lag",
            "3",
            "--safety-buffer",
            "500",
            "--json",
        ],
        env,
    )
    assert p_json.returncode == 0, p_json.stderr + p_json.stdout
    obj = json.loads(p_json.stdout)
    assert obj["schema_version"] == "runway-1.0"
    assert obj["conservation_verified"] is True
    assert obj["supplier_terms"] == "NET15"
    assert obj["horizon_days"] == 45
    assert obj["status"] == "COMFORTABLE"
    assert obj["max_safe_owner_draw_today_usd"] > 0

    # 3) Demo --markdown
    p_md = _run_cli(["runway", "--demo", "--terms", "SPLIT_50_50", "--markdown"], env)
    assert p_md.returncode == 0, p_md.stderr + p_md.stdout
    assert "## Omni-One Working-Capital Cash Runway" in p_md.stdout
    assert "SPLIT_50_50" in p_md.stdout

    # 4) Real --folder mode (defaults to opening_cash=$2500)
    shop_dir = make_seller_demo_folder(tmp_path / "runway_cli_shop", seed=42)
    p_dir = _run_cli(["runway", "--folder", str(shop_dir), "--json"], env)
    assert p_dir.returncode == 0, p_dir.stderr + p_dir.stdout
    dir_obj = json.loads(p_dir.stdout)
    assert dir_obj["conservation_verified"] is True
    assert dir_obj["opening_cash_usd"] == 2500.0

    # 5) Invalid --terms and invalid --horizon -> exit 1 with friendly error
    assert _run_cli(["runway", "--demo", "--terms", "NET99"], env).returncode == 1
    assert _run_cli(["runway", "--demo", "--horizon", "0"], env).returncode == 1
    assert _run_cli(["runway", "--demo", "--horizon", "999"], env).returncode == 1
    assert _run_cli(["runway", "--demo", "--payout-lag", "-1"], env).returncode == 1


def test_cli_cohorts_demo_folder_pii_markdown_json_and_errors(tmp_path: Path):
    """omni-one cohorts supports --demo, --folder, --cac, --markdown, --json, guarantees zero PII, and exits 1 on bad flags."""
    env = _cli_env(tmp_path)

    # 1) Demo terminal output (zero PII)
    p_term = _run_cli(["cohorts", "--demo", "--shop", "CLI Cohort Shop"], env)
    assert p_term.returncode == 0, p_term.stderr + p_term.stdout
    assert "OMNI-ONE COHORT RETENTION & RFM/LTV ENGINE" in p_term.stdout
    assert "CLI Cohort Shop" in p_term.stdout
    assert "PII REDACTED" in p_term.stdout
    assert "@example.com" not in p_term.stdout

    # 2) Demo --json with custom --cac and --cogs-fallback-pct
    p_json = _run_cli(
        ["cohorts", "--demo", "--cac", "20.0", "--cogs-fallback-pct", "28.0", "--json"],
        env,
    )
    assert p_json.returncode == 0, p_json.stderr + p_json.stdout
    assert "@example.com" not in p_json.stdout
    obj = json.loads(p_json.stdout)
    assert obj["schema_version"] == "cohort-ltv-1.0"
    assert obj["pii_redacted"] is True
    assert obj["total_customers"] == 36
    assert obj["total_orders"] == 75
    assert obj["cac_usd"] == 20.0
    assert obj["cogs_fallback_pct"] == 28.0
    assert len(obj["segments"]) == 6

    # 3) Demo --markdown
    p_md = _run_cli(["cohorts", "--demo", "--markdown"], env)
    assert p_md.returncode == 0, p_md.stderr + p_md.stdout
    assert "## Omni-One Cohort Retention & RFM/LTV Report" in p_md.stdout
    assert "@example.com" not in p_md.stdout

    # 4) Real --folder mode
    shop_dir = make_seller_demo_folder(tmp_path / "cohorts_cli_shop", seed=42)
    p_dir = _run_cli(["cohorts", "--folder", str(shop_dir), "--json"], env)
    assert p_dir.returncode == 0, p_dir.stderr + p_dir.stdout
    dir_obj = json.loads(p_dir.stdout)
    assert dir_obj["pii_redacted"] is True
    assert dir_obj["total_orders"] > 0

    # 5) Invalid --cac and --cogs-fallback-pct -> exit 1
    assert _run_cli(["cohorts", "--demo", "--cac", "-1"], env).returncode == 1
    assert _run_cli(["cohorts", "--demo", "--cogs-fallback-pct", "150"], env).returncode == 1


def test_cli_tax_season_demo_flags_csv_markdown_json_folder_and_errors(tmp_path: Path):
    """omni-one tax-season supports --demo, --folder, tax/1099k/vault flags, --csv, --markdown, --json, and exits 1 on ValueError."""
    env = _cli_env(tmp_path)

    # 1) Demo terminal output
    p_term = _run_cli(["tax-season", "--demo", "--shop", "CLI Tax Shop"], env)
    assert p_term.returncode == 0, p_term.stderr + p_term.stdout
    assert "OMNI-ONE TAX-SEASON ENGINE" in p_term.stdout
    assert "CLI Tax Shop" in p_term.stdout
    assert "VERIFIED" in p_term.stdout

    # 2) Demo --json with custom flags
    p_json = _run_cli(
        [
            "tax-season",
            "--demo",
            "--tax-year",
            "2027",
            "--form-1099k",
            "200000",
            "--federal-pct",
            "24.0",
            "--state-pct",
            "6.0",
            "--home-office",
            "1800.0",
            "--vault-balance",
            "30000.0",
            "--json",
        ],
        env,
    )
    assert p_json.returncode == 0, p_json.stderr + p_json.stdout
    obj = json.loads(p_json.stdout)
    assert obj["schema_version"] == "tax-season-1.0"
    assert obj["reconciliation_verified"] is True
    assert obj["tax_year"] == 2027
    assert obj["variance_status"] == "OVERREPORTED_1099K_REVIEW"
    assert obj["schedule_c"]["line_30_home_office_usd"] == 1800.0
    assert len(obj["quarterly_vouchers"]) == 4

    # 3) Demo --csv (CPA-importable Schedule C CSV)
    p_csv = _run_cli(["tax-season", "--demo", "--csv"], env)
    assert p_csv.returncode == 0, p_csv.stderr + p_csv.stdout
    assert "Section,Form,Line,Description,AmountUSD" in p_csv.stdout
    assert "Line 31" in p_csv.stdout

    # 4) Demo --markdown
    p_md = _run_cli(["tax-season", "--demo", "--markdown"], env)
    assert p_md.returncode == 0, p_md.stderr + p_md.stdout
    assert "## Omni-One Tax-Season Packet" in p_md.stdout

    # 5) Real --folder mode
    shop_dir = make_seller_demo_folder(tmp_path / "tax_cli_shop", seed=42)
    p_dir = _run_cli(["tax-season", "--folder", str(shop_dir), "--json"], env)
    assert p_dir.returncode == 0, p_dir.stderr + p_dir.stdout
    dir_obj = json.loads(p_dir.stdout)
    assert dir_obj["reconciliation_verified"] is True
    assert dir_obj["closes_count"] == 1

    # 6) Friendly exit 1 on ValueError
    assert _run_cli(["tax-season", "--demo", "--tax-year", "1995"], env).returncode == 1
    assert _run_cli(["tax-season", "--demo", "--federal-pct", "90"], env).returncode == 1
    assert _run_cli(["tax-season", "--demo", "--state-pct", "-5"], env).returncode == 1
    assert _run_cli(["tax-season", "--demo", "--home-office", "-100"], env).returncode == 1


def test_cli_pricing_demo_flags_markdown_json_folder_and_errors(tmp_path: Path):
    """omni-one pricing supports --demo, --folder, margin/elasticity/bundle flags, --markdown, --json, and exits 1 on ValueError."""
    env = _cli_env(tmp_path)

    # 1) Demo terminal output
    p_term = _run_cli(["pricing", "--demo", "--shop", "CLI Pricing Shop"], env)
    assert p_term.returncode == 0, p_term.stderr + p_term.stdout
    assert "OMNI-ONE UNIT-ECONOMICS PRICING & BUNDLE OPTIMIZER" in p_term.stdout
    assert "CLI Pricing Shop" in p_term.stdout

    # 2) Demo --json with custom flags
    p_json = _run_cli(
        [
            "pricing",
            "--demo",
            "--target-margin",
            "60.0",
            "--min-floor",
            "30.0",
            "--elasticity",
            "-1.45",
            "--bundle2-discount",
            "10.0",
            "--bundle3-discount",
            "15.0",
            "--json",
        ],
        env,
    )
    assert p_json.returncode == 0, p_json.stderr + p_json.stdout
    obj = json.loads(p_json.stdout)
    assert obj["schema_version"] == "pricing-1.0"
    assert obj["sku_count"] >= 4
    assert obj["projected_30d_profit_lift_usd"] >= 0
    assert obj["parameters"]["target_margin_pct"] == 60.0
    assert obj["parameters"]["default_elasticity"] == -1.45
    assert obj["parameters"]["bundle_2pack_discount_pct"] == 10.0
    assert obj["parameters"]["bundle_3pack_discount_pct"] == 15.0

    # 3) Demo --markdown
    p_md = _run_cli(["pricing", "--demo", "--markdown"], env)
    assert p_md.returncode == 0, p_md.stderr + p_md.stdout
    assert "## Omni-One Unit-Economics Pricing & Bundle Optimizer" in p_md.stdout

    # 4) Real --folder mode
    shop_dir = make_seller_demo_folder(tmp_path / "pricing_cli_shop", seed=42)
    p_dir = _run_cli(["pricing", "--folder", str(shop_dir), "--json"], env)
    assert p_dir.returncode == 0, p_dir.stderr + p_dir.stdout
    dir_obj = json.loads(p_dir.stdout)
    assert dir_obj["sku_count"] >= 4

    # 5) Friendly exit 1 on ValueError
    assert _run_cli(["pricing", "--demo", "--elasticity", "-0.5"], env).returncode == 1
    assert _run_cli(["pricing", "--demo", "--target-margin", "99"], env).returncode == 1
    assert _run_cli(["pricing", "--demo", "--min-floor", "-5"], env).returncode == 1
    assert _run_cli(["pricing", "--demo", "--bundle2-discount", "95"], env).returncode == 1


def test_cli_landed_cost_demo_bases_overrides_markdown_json_and_errors(tmp_path: Path):
    """omni-one landed-cost supports default/--demo, --basis, freight/brokerage/insurance/margin/fee flags, --markdown, --json & exit 1 on ValueError."""
    env = _cli_env(tmp_path)

    # 1) Demo terminal output (default demo=True works with or without --demo)
    p_term = _run_cli(["landed-cost", "--demo", "--shop", "CLI Landed Shop"], env)
    assert p_term.returncode == 0, p_term.stderr + p_term.stdout
    assert "OMNI-ONE LANDED-COST & TARIFF MARGIN SHIELD" in p_term.stdout
    assert "CLI Landed Shop" in p_term.stdout
    assert "VERIFIED (0c residual)" in p_term.stdout

    # 2) Demo --json with custom flags (weight basis + freight/brokerage/insurance overrides)
    p_json = _run_cli(
        [
            "landed-cost",
            "--demo",
            "--basis",
            "weight",
            "--freight",
            "550.0",
            "--brokerage",
            "180.0",
            "--insurance",
            "75.0",
            "--target-margin",
            "55.0",
            "--fee-rate",
            "9.0",
            "--json",
        ],
        env,
    )
    assert p_json.returncode == 0, p_json.stderr + p_json.stdout
    obj = json.loads(p_json.stdout)
    assert obj["schema_version"] == "landed-cost-1.0"
    assert obj["allocation_basis"] == "weight"
    assert obj["apportionment_verified"] is True
    assert obj["apportionment_residual_cents"] == 0
    assert obj["shared_cost_breakdown"]["freight_usd"] == 550.0
    assert obj["shared_cost_breakdown"]["brokerage_usd"] == 180.0
    assert obj["shared_cost_breakdown"]["insurance_usd"] == 75.0
    assert obj["parameters"]["target_margin_pct"] == 55.0
    assert obj["parameters"]["fee_rate_pct"] == 9.0
    assert len(obj["tariff_stress_tests"]) == 4

    # 3) Demo --markdown
    p_md = _run_cli(["landed-cost", "--demo", "--basis", "volume", "--markdown"], env)
    assert p_md.returncode == 0, p_md.stderr + p_md.stdout
    assert "## Omni-One Landed-Cost & Tariff Margin Shield" in p_md.stdout
    assert "`volume`" in p_md.stdout

    # 4) Friendly exit 1 on ValueError
    assert _run_cli(["landed-cost", "--demo", "--basis", "bogus"], env).returncode == 1
    assert _run_cli(["landed-cost", "--demo", "--freight", "-10"], env).returncode == 1
    assert _run_cli(["landed-cost", "--demo", "--target-margin", "95"], env).returncode == 1
    assert _run_cli(["landed-cost", "--demo", "--fee-rate", "60"], env).returncode == 1


def test_cli_dead_stock_demo_flags_folder_markdown_json_and_errors(tmp_path: Path):
    """omni-one dead-stock supports --demo, --folder, carrying/fee/shipping/horizon flags, --markdown, --json & exit 1 on ValueError."""
    env = _cli_env(tmp_path)

    # 1) Demo terminal output
    p_term = _run_cli(["dead-stock", "--demo", "--shop", "CLI DeadStock Shop"], env)
    assert p_term.returncode == 0, p_term.stderr + p_term.stdout
    assert "OMNI-ONE DEAD-STOCK, CARRYING-COST & LIQUIDATION PLANNER" in p_term.stdout
    assert "CLI DeadStock Shop" in p_term.stdout
    assert "VERIFIED" in p_term.stdout

    # 2) Demo --json with custom flags
    p_json = _run_cli(
        [
            "dead-stock",
            "--demo",
            "--carrying-pct",
            "3.0",
            "--fee-rate",
            "9.5",
            "--shipping",
            "5.25",
            "--horizon-months",
            "9",
            "--json",
        ],
        env,
    )
    assert p_json.returncode == 0, p_json.stderr + p_json.stdout
    obj = json.loads(p_json.stdout)
    assert obj["schema_version"] == "dead-stock-1.0"
    assert obj["capital_conservation_verified"] is True
    assert obj["sku_count"] == 6
    assert obj["dead_and_slow_capital_usd"] > 0
    assert obj["parameters"]["monthly_carrying_cost_pct"] == 3.0
    assert obj["parameters"]["fee_rate_pct"] == 9.5
    assert obj["parameters"]["shipping_per_unit_usd"] == 5.25
    assert obj["parameters"]["holding_horizon_months"] == 9

    # 3) Demo --markdown
    p_md = _run_cli(["dead-stock", "--demo", "--markdown"], env)
    assert p_md.returncode == 0, p_md.stderr + p_md.stdout
    assert "## Omni-One Dead-Stock, Carrying-Cost & Liquidation Planner" in p_md.stdout

    # 4) Real --folder mode
    shop_dir = make_seller_demo_folder(tmp_path / "dead_stock_cli_shop", seed=42)
    p_dir = _run_cli(["dead-stock", "--folder", str(shop_dir), "--json"], env)
    assert p_dir.returncode == 0, p_dir.stderr + p_dir.stdout
    dir_obj = json.loads(p_dir.stdout)
    assert dir_obj["capital_conservation_verified"] is True
    assert dir_obj["sku_count"] >= 1

    # 5) Friendly exit 1 on ValueError
    assert _run_cli(["dead-stock", "--demo", "--carrying-pct", "40"], env).returncode == 1
    assert _run_cli(["dead-stock", "--demo", "--fee-rate", "60"], env).returncode == 1
    assert _run_cli(["dead-stock", "--demo", "--shipping", "-1"], env).returncode == 1
    assert _run_cli(["dead-stock", "--demo", "--horizon-months", "0"], env).returncode == 1


def test_cli_ad_roas_demo_flags_markdown_json_and_errors(tmp_path: Path):
    """omni-one ad-roas supports default/--demo, --margin-pct, --target-profit-pct, --period-days, --markdown, --json & exit 1 on ValueError."""
    env = _cli_env(tmp_path)

    # 1) Demo terminal output
    p_term = _run_cli(["ad-roas", "--demo", "--shop", "CLI AdRoas Shop"], env)
    assert p_term.returncode == 0, p_term.stderr + p_term.stdout
    assert "OMNI-ONE AD-SPEND POAS & STOP-LOSS REALLOCATOR" in p_term.stdout
    assert "CLI AdRoas Shop" in p_term.stdout
    assert "VERIFIED (0c drift)" in p_term.stdout

    # 2) Demo --json with custom flags
    p_json = _run_cli(
        [
            "ad-roas",
            "--demo",
            "--margin-pct",
            "60.0",
            "--target-profit-pct",
            "12.0",
            "--period-days",
            "14",
            "--json",
        ],
        env,
    )
    assert p_json.returncode == 0, p_json.stderr + p_json.stdout
    obj = json.loads(p_json.stdout)
    assert obj["schema_version"] == "ad-roas-1.0"
    assert obj["budget_conservation_verified"] is True
    assert obj["contribution_margin_pct"] == 60.0
    assert obj["contribution_margin_source"] == "explicit"
    assert obj["target_profit_margin_pct"] == 12.0
    assert obj["period_days"] == 14
    assert obj["campaign_count"] == 6
    assert obj["projected_30d_profit_lift_usd"] > 0

    # 3) Demo --markdown
    p_md = _run_cli(["ad-roas", "--demo", "--markdown"], env)
    assert p_md.returncode == 0, p_md.stderr + p_md.stdout
    assert "## Omni-One Ad-Spend POAS & Stop-Loss Reallocator" in p_md.stdout

    # 4) Friendly exit 1 on ValueError / --no-demo
    assert _run_cli(["ad-roas", "--no-demo"], env).returncode == 1
    assert _run_cli(["ad-roas", "--demo", "--margin-pct", "0"], env).returncode == 1
    assert _run_cli(["ad-roas", "--demo", "--margin-pct", "120"], env).returncode == 1
    assert _run_cli(["ad-roas", "--demo", "--target-profit-pct", "60"], env).returncode == 1
    assert _run_cli(["ad-roas", "--demo", "--period-days", "0"], env).returncode == 1


def test_cli_cfo_demo_verify_html_out_folder_markdown_json_and_errors(tmp_path: Path):
    """omni-one cfo supports --demo, --folder, --verify (exits 1 if tampered), --html-out, --markdown, --json & exit 1 on ValueError."""
    from typer.testing import CliRunner

    import omni_one.cli as cli_mod
    import omni_one.packs.cfo_orchestrator as cfo_mod

    env = _cli_env(tmp_path)

    # 1) Demo terminal output with --verify and --html-out
    html_file = tmp_path / "cfo_brief.html"
    p_term = _run_cli(
        [
            "cfo",
            "--demo",
            "--shop",
            "CLI CFO Shop",
            "--verify",
            "--html-out",
            str(html_file),
        ],
        env,
    )
    assert p_term.returncode == 0, p_term.stderr + p_term.stdout
    assert "OMNI-ONE AUTONOMOUS CFO DECISION BRIEF" in p_term.stdout
    assert "CLI CFO Shop" in p_term.stdout
    assert "VERIFICATION: VERIFIED" in p_term.stdout
    assert html_file.is_file()
    html_text = html_file.read_text(encoding="utf-8")
    assert "<!DOCTYPE html>" in html_text
    assert cfo_mod.CFO_HTML_CSP in html_text
    assert "CLI CFO Shop" in html_text
    assert "https://" not in html_text and "http://" not in html_text

    # 2) Demo --json with custom --opening-cash, --tax-rate, --verify
    p_json = _run_cli(
        [
            "cfo",
            "--demo",
            "--opening-cash",
            "1200.0",
            "--tax-rate",
            "22.0",
            "--verify",
            "--json",
        ],
        env,
    )
    assert p_json.returncode == 0, p_json.stderr + p_json.stdout
    obj = json.loads(p_json.stdout)
    assert obj["schema_version"] == "cfo-brief-1.0"
    assert obj["engine_count"] == 10
    assert obj["impact_conservation_verified"] is True
    assert len(obj["cfo_brief_merkle_root"]) == 64
    assert obj["verification"]["verified"] is True

    # 3) Demo --markdown --verify
    p_md = _run_cli(["cfo", "--demo", "--markdown", "--verify"], env)
    assert p_md.returncode == 0, p_md.stderr + p_md.stdout
    assert "## Omni-One Autonomous CFO Decision Brief" in p_md.stdout
    assert "VERIFIED" in p_md.stdout

    # 4) Real --folder mode
    shop_dir = make_seller_demo_folder(tmp_path / "cfo_cli_shop", seed=42)
    p_dir = _run_cli(["cfo", "--folder", str(shop_dir), "--verify", "--json"], env)
    assert p_dir.returncode == 0, p_dir.stderr + p_dir.stdout
    dir_obj = json.loads(p_dir.stdout)
    assert dir_obj["engine_count"] == 10
    assert dir_obj["impact_conservation_verified"] is True
    assert dir_obj["verification"]["verified"] is True

    # 5) Friendly exit 1 on ValueError (non-finite opening cash)
    assert _run_cli(["cfo", "--demo", "--opening-cash", "nan"], env).returncode == 1

    # 6) --verify exits 1 if tamper is detected
    runner = CliRunner()
    orig_verify = cfo_mod.verify_cfo_brief
    try:
        cfo_mod.verify_cfo_brief = lambda _brief: {  # type: ignore[assignment]
            "verified": False,
            "summary": "TAMPERED / FAILED (cfo_brief_merkle_root)",
            "failed_checks": ["cfo_brief_merkle_root"],
            "checks": [],
        }
        res_tampered = runner.invoke(cli_mod.app, ["cfo", "--demo", "--verify"])
        assert res_tampered.exit_code == 1
        assert "TAMPERED" in res_tampered.stdout
    finally:
        cfo_mod.verify_cfo_brief = orig_verify


def test_cli_subscriptions_demo_file_flags_markdown_json_and_errors(tmp_path: Path):
    """omni-one subscriptions supports --demo, --file (JSON & CSV), --gross-margin, --period, --shop, --markdown, --json & error exits."""
    env = _cli_env(tmp_path)

    # 1) Demo terminal output
    p_term = _run_cli(["subscriptions", "--demo", "--shop", "CLI Subs Shop"], env)
    assert p_term.returncode == 0, p_term.stderr + p_term.stdout
    assert "OMNI-ONE SUBSCRIPTION & RECURRING REVENUE ENGINE" in p_term.stdout
    assert "CLI Subs Shop" in p_term.stdout
    assert "VERIFIED (0c drift)" in p_term.stdout

    # 2) Demo --json with custom --gross-margin and --period
    p_json = _run_cli(
        [
            "subscriptions",
            "--demo",
            "--gross-margin",
            "72.0",
            "--period",
            "2026-12",
            "--shop",
            "JSON Subs Shop",
            "--json",
        ],
        env,
    )
    assert p_json.returncode == 0, p_json.stderr + p_json.stdout
    obj = json.loads(p_json.stdout)
    assert obj["schema_version"] == "subscriptions-1.0"
    assert obj["shop"] == "JSON Subs Shop"
    assert obj["period_label"] == "2026-12"
    assert obj["gross_margin_pct"] == 72.0
    assert obj["mrr_conservation_verified"] is True
    assert obj["ending_mrr_usd"] == 1066.0
    assert obj["arr_usd"] == 12792.0
    assert len(obj["dunning_recovery_queue"]) == 3

    # 3) Demo --markdown
    p_md = _run_cli(["subscriptions", "--demo", "--markdown"], env)
    assert p_md.returncode == 0, p_md.stderr + p_md.stdout
    assert "## Omni-One Subscription & Recurring Revenue Engine" in p_md.stdout
    assert "### MRR Waterfall" in p_md.stdout

    # 4) Custom --file (JSON & CSV)
    subs_json = tmp_path / "subs.json"
    subs_json.write_text(
        json.dumps(
            [
                {
                    "subscriber_id": "S-10",
                    "plan": "Roaster ($59/mo)",
                    "status": "NEW",
                    "prev_mrr_usd": 0.0,
                    "curr_mrr_usd": 59.0,
                    "citation": "[subs.json:1]",
                },
                {
                    "subscriber_id": "S-11",
                    "plan": "Studio ($149/mo)",
                    "status": "DUNNING",
                    "prev_mrr_usd": 149.0,
                    "curr_mrr_usd": 149.0,
                    "failed_payment_attempts": 2,
                    "days_past_due": 6,
                    "citation": "[subs.json:2]",
                },
            ]
        ),
        encoding="utf-8",
    )
    p_file = _run_cli(["subscriptions", "--file", str(subs_json), "--json"], env)
    assert p_file.returncode == 0, p_file.stderr + p_file.stdout
    fobj = json.loads(p_file.stdout)
    assert fobj["mrr_conservation_verified"] is True
    assert fobj["ending_mrr_usd"] == 208.0
    assert fobj["dunning_subscribers"] == 1

    subs_csv = tmp_path / "subs.csv"
    subs_csv.write_text(
        "subscriber_id,plan,status,prev_mrr_usd,curr_mrr_usd,failed_payment_attempts,days_past_due\n"
        "C-1,Pro,ACTIVE,99.00,99.00,0,0\n",
        encoding="utf-8",
    )
    p_csv = _run_cli(["subscriptions", "--file", str(subs_csv), "--json"], env)
    assert p_csv.returncode == 0, p_csv.stderr + p_csv.stdout
    assert json.loads(p_csv.stdout)["ending_mrr_usd"] == 99.0

    # 5) Friendly exit 1 on errors
    assert _run_cli(["subscriptions", "--no-demo"], env).returncode == 1
    assert _run_cli(["subscriptions", "--demo", "--gross-margin", "0"], env).returncode == 1
    assert _run_cli(["subscriptions", "--demo", "--gross-margin", "120"], env).returncode == 1
    assert _run_cli(["subscriptions", "--file", str(tmp_path / "missing.json")], env).returncode == 1


def test_cli_nexus_demo_file_registered_flags_markdown_json_and_errors(tmp_path: Path):
    """omni-one nexus supports --demo, --file, comma-separated & repeatable --registered, --approaching, --markdown, --json & error exits."""
    env = _cli_env(tmp_path)

    # 1) Demo terminal output
    p_term = _run_cli(["nexus", "--demo", "--shop", "CLI Nexus Shop"], env)
    assert p_term.returncode == 0, p_term.stderr + p_term.stdout
    assert "OMNI-ONE US 50-STATE (+DC) ECONOMIC NEXUS MONITOR" in p_term.stdout
    assert "CLI Nexus Shop" in p_term.stdout
    assert "VERIFIED (0c residual)" in p_term.stdout

    # 2) Demo --json with comma-separated --registered NY,CA and --approaching 85
    p_comma = _run_cli(
        [
            "nexus",
            "--demo",
            "--registered",
            "NY,CA",
            "--approaching",
            "85.0",
            "--shop",
            "Comma Nexus Shop",
            "--json",
        ],
        env,
    )
    assert p_comma.returncode == 0, p_comma.stderr + p_comma.stdout
    obj = json.loads(p_comma.stdout)
    assert obj["schema_version"] == "nexus-1.0"
    assert obj["shop"] == "Comma Nexus Shop"
    assert obj["jurisdiction_count"] == 51
    assert obj["sales_conservation_verified"] is True
    assert set(obj["registered_states"]) == {"CA", "NY"}
    assert obj["triggered_states"] == ["FL", "GA"]
    assert obj["approaching_states"] == ["WA"]

    # 3) Repeatable --registered FL --registered GA suppresses all triggered exposure
    p_rep = _run_cli(
        ["nexus", "--demo", "--registered", "FL", "--registered", "GA", "--json"],
        env,
    )
    assert p_rep.returncode == 0, p_rep.stderr + p_rep.stdout
    rep_obj = json.loads(p_rep.stdout)
    assert rep_obj["triggered_states"] == []
    assert rep_obj["total_estimated_exposure_usd"] == 0.0
    assert set(rep_obj["registered_states"]) == {"FL", "GA"}

    # 4) Demo --markdown
    p_md = _run_cli(["nexus", "--demo", "--markdown"], env)
    assert p_md.returncode == 0, p_md.stderr + p_md.stdout
    assert "## Omni-One US 50-State (+DC) Economic Nexus Monitor" in p_md.stdout
    assert "### 2. Prioritized Registration Queue" in p_md.stdout

    # 5) Custom --file (JSON & CSV)
    orders_json = tmp_path / "orders.json"
    orders_json.write_text(
        json.dumps(
            [
                {"order_id": "O-1", "state": "TX", "gross_sales_usd": 510000.0, "order_count": 400},
                {"order_id": "O-2", "state": "DE", "gross_sales_usd": 200000.0, "order_count": 250},
            ]
        ),
        encoding="utf-8",
    )
    p_file = _run_cli(["nexus", "--file", str(orders_json), "--json"], env)
    assert p_file.returncode == 0, p_file.stderr + p_file.stdout
    fobj = json.loads(p_file.stdout)
    assert fobj["sales_conservation_verified"] is True
    assert fobj["triggered_states"] == ["TX"]
    assert fobj["exempt_states"] == ["DE"]

    orders_csv = tmp_path / "orders.csv"
    orders_csv.write_text(
        "order_id,state,gross_sales_usd,order_count\n"
        "C-1,FL,125000.00,150\n",
        encoding="utf-8",
    )
    p_csv = _run_cli(["nexus", "--file", str(orders_csv), "--json"], env)
    assert p_csv.returncode == 0, p_csv.stderr + p_csv.stdout
    assert json.loads(p_csv.stdout)["triggered_states"] == ["FL"]

    # 6) Friendly exit 1 on errors
    assert _run_cli(["nexus", "--no-demo"], env).returncode == 1
    assert _run_cli(["nexus", "--demo", "--approaching", "0"], env).returncode == 1
    assert _run_cli(["nexus", "--demo", "--approaching", "100"], env).returncode == 1
    assert _run_cli(["nexus", "--file", str(tmp_path / "missing.json")], env).returncode == 1


def test_cli_payouts_demo_file_flags_markdown_json_and_errors(tmp_path: Path):
    """omni-one payouts supports --demo, --file (JSON wrapper & list), --shop, --markdown, --json & error exits."""
    env = _cli_env(tmp_path)

    # 1) Demo terminal output
    p_term = _run_cli(["payouts", "--demo", "--shop", "CLI Payouts Shop"], env)
    assert p_term.returncode == 0, p_term.stderr + p_term.stdout
    assert "OMNI-ONE MULTI-PROCESSOR PAYOUT & BANK SETTLEMENT RECONCILER" in p_term.stdout
    assert "CLI Payouts Shop" in p_term.stdout
    assert "VERIFIED (0c drift)" in p_term.stdout

    # 2) Demo --json
    p_json = _run_cli(["payouts", "--demo", "--seed", "42", "--shop", "JSON Payouts Shop", "--json"], env)
    assert p_json.returncode == 0, p_json.stderr + p_json.stdout
    obj = json.loads(p_json.stdout)
    assert obj["schema_version"] == "payouts-1.0"
    assert obj["shop"] == "JSON Payouts Shop"
    assert obj["status"] == "DISCREPANCY_FOUND"
    assert obj["batch_count"] == 5
    assert obj["deposit_count"] == 5
    assert obj["total_expected_payout_usd"] == 19595.56
    assert obj["reconciliation_conservation_verified"] is True
    assert obj["clearing_journal_balanced"] is True

    # 3) Demo --markdown
    p_md = _run_cli(["payouts", "--demo", "--markdown"], env)
    assert p_md.returncode == 0, p_md.stderr + p_md.stdout
    assert "## Omni-One Multi-Processor Payout & Bank Settlement Reconciler" in p_md.stdout
    assert "### 5. Balanced CPA Clearing-Account Journal Tie-Out" in p_md.stdout

    # 4) Custom --file (JSON wrapper dict {"batches":..., "bank_deposits":...} and plain list)
    wrapper_json = tmp_path / "payouts_wrapper.json"
    wrapper_json.write_text(
        json.dumps(
            {
                "batches": [
                    {
                        "payout_id": "PAY-CLI-1",
                        "processor": "shopify_payments",
                        "gross_sales_usd": 1200.0,
                        "processor_fees_usd": 38.4,
                        "citation": "[payouts.json:1]",
                    }
                ],
                "bank_deposits": [
                    {
                        "deposit_id": "DEP-CLI-1",
                        "payout_id": "PAY-CLI-1",
                        "processor": "shopify_payments",
                        "amount_usd": 1161.6,
                        "citation": "[bank.json:1]",
                    }
                ],
            }
        ),
        encoding="utf-8",
    )
    p_wrap = _run_cli(["payouts", "--file", str(wrapper_json), "--json"], env)
    assert p_wrap.returncode == 0, p_wrap.stderr + p_wrap.stdout
    wobj = json.loads(p_wrap.stdout)
    assert wobj["status"] == "RECONCILED"
    assert wobj["net_variance_cents"] == 0
    assert wobj["reconciliation_conservation_verified"] is True
    assert wobj["clearing_journal_balanced"] is True

    list_json = tmp_path / "payouts_list.json"
    list_json.write_text(
        json.dumps(
            [
                {
                    "payout_id": "PAY-CLI-2",
                    "processor": "stripe",
                    "gross_sales_usd": 500.0,
                    "processor_fees_usd": 15.0,
                }
            ]
        ),
        encoding="utf-8",
    )
    p_list = _run_cli(["payouts", "--file", str(list_json), "--json"], env)
    assert p_list.returncode == 0, p_list.stderr + p_list.stdout
    lobj = json.loads(p_list.stdout)
    assert lobj["status"] == "IN_TRANSIT_ONLY"
    assert lobj["total_in_transit_usd"] == 485.0

    # 5) Friendly exit 1 on errors
    assert _run_cli(["payouts", "--no-demo"], env).returncode == 1
    assert _run_cli(["payouts", "--file", str(tmp_path / "missing.json")], env).returncode == 1


def test_cli_chargebacks_demo_file_flags_markdown_json_and_errors(tmp_path: Path):
    """omni-one chargebacks supports --demo, --file (JSON & CSV), --dispute-fee, --salt, --shop, --markdown, --json & error exits."""
    env = _cli_env(tmp_path)

    # 1) Demo terminal output (zero raw PII)
    p_term = _run_cli(["chargebacks", "--demo", "--shop", "CLI Shield Shop"], env)
    assert p_term.returncode == 0, p_term.stderr + p_term.stdout
    assert "OMNI-ONE CHARGEBACK VAMP/ECP & RETURN-FRAUD SHIELD" in p_term.stdout
    assert "CLI Shield Shop" in p_term.stdout
    assert "PII REDACTED" in p_term.stdout
    assert "serial.buyer@example.com" not in p_term.stdout

    # 2) Demo --json with custom --dispute-fee and --salt
    p_json = _run_cli(
        [
            "chargebacks",
            "--demo",
            "--dispute-fee",
            "25.0",
            "--salt",
            "cli-custom-salt",
            "--shop",
            "JSON Shield Shop",
            "--json",
        ],
        env,
    )
    assert p_json.returncode == 0, p_json.stderr + p_json.stdout
    obj = json.loads(p_json.stdout)
    assert obj["schema_version"] == "chargeback-1.0"
    assert obj["shop"] == "JSON Shield Shop"
    assert obj["overall_status"] == "NETWORK_BREACH"
    assert obj["visa_vamp_status"] == "BREACH"
    assert obj["mastercard_ecp_status"] == "BREACH"
    assert obj["dispute_fee_usd"] == 25.0
    assert obj["loss_conservation_verified"] is True
    assert obj["pii_redacted"] is True
    assert "serial.buyer@example.com" not in p_json.stdout

    # 3) Demo --markdown
    p_md = _run_cli(["chargebacks", "--demo", "--markdown"], env)
    assert p_md.returncode == 0, p_md.stderr + p_md.stdout
    assert "## Omni-One Chargeback VAMP/ECP & Return-Fraud Defense Shield" in p_md.stdout
    assert "### Evidence-Grounded Representment Queue" in p_md.stdout
    assert "serial.buyer@example.com" not in p_md.stdout

    # 4) Custom --file (JSON & CSV)
    cb_json = tmp_path / "chargebacks.json"
    cb_json.write_text(
        json.dumps(
            [
                {"event_id": "O-1", "event_type": "ORDER", "order_count": 100, "amount_usd": 5000.0, "sku": "SKU-1"},
                {
                    "event_id": "CB-1",
                    "event_type": "CHARGEBACK",
                    "amount_usd": 80.0,
                    "sku": "SKU-1",
                    "customer_email": "cli.secret@private.example",
                    "reason_code": "product_not_received",
                    "dispute_status": "OPEN",
                    "has_delivery_proof": True,
                },
            ]
        ),
        encoding="utf-8",
    )
    p_file = _run_cli(["chargebacks", "--file", str(cb_json), "--json"], env)
    assert p_file.returncode == 0, p_file.stderr + p_file.stdout
    fobj = json.loads(p_file.stdout)
    assert fobj["loss_conservation_verified"] is True
    assert fobj["pii_redacted"] is True
    assert fobj["dispute_rate_bps"] == 100
    assert fobj["mastercard_ecp_status"] == "BREACH"
    assert "cli.secret@private.example" not in p_file.stdout

    cb_csv = tmp_path / "chargebacks.csv"
    cb_csv.write_text(
        "event_id,event_type,order_count,amount_usd,sku,customer_email,reason_code,dispute_status\n"
        "O-1,ORDER,200,10000.00,SKU-2,,,\n"
        "CB-1,CHARGEBACK,1,75.00,SKU-2,csv.secret@private.example,fraudulent,OPEN\n",
        encoding="utf-8",
    )
    p_csv = _run_cli(["chargebacks", "--file", str(cb_csv), "--json"], env)
    assert p_csv.returncode == 0, p_csv.stderr + p_csv.stdout
    cobj = json.loads(p_csv.stdout)
    assert cobj["visa_vamp_status"] == "COMPLIANT"
    assert cobj["pii_redacted"] is True
    assert "csv.secret@private.example" not in p_csv.stdout

    # 5) Friendly exit 1 on errors
    assert _run_cli(["chargebacks", "--no-demo"], env).returncode == 1
    assert _run_cli(["chargebacks", "--demo", "--dispute-fee", "-5"], env).returncode == 1
    assert _run_cli(["chargebacks", "--file", str(tmp_path / "missing.json")], env).returncode == 1


def test_cli_statements_demo_file_html_out_markdown_json_and_errors(tmp_path: Path):
    """omni-one statements supports --demo, --file JSON, --shop, --html-out, --markdown, --json, facade parity & error exits."""
    import omni_one.cli as cli_facade
    import omni_one.cli_commands as cli_cmds

    assert cli_facade.statements_command is cli_cmds.statements_command
    env = _cli_env(tmp_path)

    # 1) Demo terminal output
    p_term = _run_cli(["statements", "--demo", "--shop", "CLI GAAP Brand"], env)
    assert p_term.returncode == 0, p_term.stderr + p_term.stdout
    assert "OMNI-ONE GAAP 3-STATEMENT FINANCIAL PACKAGE" in p_term.stdout
    assert "CLI GAAP Brand" in p_term.stdout
    assert "VERIFIED" in p_term.stdout

    # 2) Demo --json + --html-out (zero-CDN strict-CSP HTML lender pack)
    html_target = tmp_path / "lender_statements.html"
    p_json = _run_cli(
        [
            "statements",
            "--demo",
            "--seed",
            "42",
            "--shop",
            "JSON GAAP Brand",
            "--html-out",
            str(html_target),
            "--json",
        ],
        env,
    )
    assert p_json.returncode == 0, p_json.stderr + p_json.stdout
    obj = json.loads(p_json.stdout)
    assert obj["schema_version"] == "statements-1.0"
    assert obj["shop"] == "JSON GAAP Brand"
    assert obj["three_statement_tied_out"] is True
    assert obj["balance_sheet_balanced"] is True
    assert obj["income_statement"]["net_income_usd"] == 56627.6
    assert obj["html_out"] == str(html_target)
    assert html_target.exists()
    html_text = html_target.read_text(encoding="utf-8")
    assert "<!DOCTYPE html>" in html_text
    assert "default-src 'none'; style-src 'unsafe-inline'; img-src data:;" in html_text
    assert "<script" not in html_text.lower()
    assert "https://" not in html_text

    # 3) Demo --markdown
    p_md = _run_cli(["statements", "--demo", "--markdown"], env)
    assert p_md.returncode == 0, p_md.stderr + p_md.stdout
    assert "## Omni-One GAAP 3-Statement Financial Package" in p_md.stdout

    # 4) Custom balanced --file JSON
    custom_json = tmp_path / "period.json"
    custom_json.write_text(
        json.dumps(
            {
                "shop": "File GAAP Co",
                "period_label": "2026-Q4",
                "as_of_date": "2026-12-31",
                "opening_balance_sheet": {
                    "cash_usd": 40000.0,
                    "contributed_capital_usd": 40000.0,
                },
                "income_activity": {
                    "gross_revenue_usd": 20000.0,
                    "cogs_usd": 8000.0,
                    "income_tax_rate_pct": 25.0,
                },
            }
        ),
        encoding="utf-8",
    )
    p_file = _run_cli(["statements", "--file", str(custom_json), "--json"], env)
    assert p_file.returncode == 0, p_file.stderr + p_file.stdout
    fobj = json.loads(p_file.stdout)
    assert fobj["shop"] == "File GAAP Co"
    assert fobj["income_statement"]["net_income_usd"] == 9000.0
    assert fobj["three_statement_tied_out"] is True

    # 5) Friendly exit 1 on errors (including unbalanced opening balance sheet)
    bad_json = tmp_path / "unbalanced.json"
    bad_json.write_text(
        json.dumps({"opening_balance_sheet": {"cash_usd": 100.0, "contributed_capital_usd": 50.0}}),
        encoding="utf-8",
    )
    assert _run_cli(["statements", "--no-demo"], env).returncode == 1
    assert _run_cli(["statements", "--file", str(bad_json)], env).returncode == 1
    assert _run_cli(["statements", "--file", str(tmp_path / "missing.json")], env).returncode == 1


def test_cli_rebalance_demo_file_flags_markdown_json_and_errors(tmp_path: Path):
    """omni-one rebalance supports --demo, --file JSON, tuning flags, --shop, --markdown, --json, facade parity & error exits."""
    import omni_one.cli as cli_facade
    import omni_one.cli_commands as cli_cmds

    assert cli_facade.rebalance_command is cli_cmds.rebalance_command
    env = _cli_env(tmp_path)

    # 1) Demo terminal output
    p_term = _run_cli(["rebalance", "--demo", "--shop", "CLI Rebalance Shop"], env)
    assert p_term.returncode == 0, p_term.stderr + p_term.stdout
    assert "OMNI-ONE MULTI-WAREHOUSE INVENTORY REBALANCER" in p_term.stdout
    assert "CLI Rebalance Shop" in p_term.stdout
    assert "REBALANCE_RECOMMENDED" in p_term.stdout

    # 2) Demo --json with custom flags
    p_json = _run_cli(
        [
            "rebalance",
            "--demo",
            "--seed",
            "42",
            "--service-level",
            "0.98",
            "--target-days",
            "25",
            "--min-donor-days",
            "30",
            "--default-lane-cost",
            "2.0",
            "--shop",
            "JSON Rebalance Shop",
            "--json",
        ],
        env,
    )
    assert p_json.returncode == 0, p_json.stderr + p_json.stdout
    obj = json.loads(p_json.stdout)
    assert obj["schema_version"] == "rebalance-1.0"
    assert obj["shop"] == "JSON Rebalance Shop"
    assert obj["service_level"] == 0.98
    assert obj["z_score"] == 2.05
    assert obj["target_cover_days"] == 25
    assert obj["min_donor_cover_days"] == 30
    assert obj["default_lane_cost_usd"] == 2.0
    assert obj["unit_conservation_verified"] is True
    assert obj["financial_conservation_verified"] is True

    # 3) Demo --markdown
    p_md = _run_cli(["rebalance", "--demo", "--markdown"], env)
    assert p_md.returncode == 0, p_md.stderr + p_md.stdout
    assert "## Omni-One Multi-Warehouse Inventory Rebalancer" in p_md.stdout

    # 4) Custom --file JSON (wrapper dict with nodes + lanes)
    net_json = tmp_path / "network.json"
    net_json.write_text(
        json.dumps(
            {
                "shop": "File Warehouse Co",
                "nodes": [
                    {
                        "node_id": "WH-A",
                        "sku": "SKU-1",
                        "on_hand": 500,
                        "daily_demand": 5.0,
                        "daily_std_dev": 1.0,
                        "lead_time_days": 7,
                        "unit_price_usd": 35.0,
                        "unit_cost_usd": 10.0,
                    },
                    {
                        "node_id": "WH-B",
                        "sku": "SKU-1",
                        "on_hand": 10,
                        "daily_demand": 10.0,
                        "daily_std_dev": 2.0,
                        "lead_time_days": 7,
                        "unit_price_usd": 35.0,
                        "unit_cost_usd": 10.0,
                    },
                ],
                "lanes": [
                    {"from_node": "WH-A", "to_node": "WH-B", "unit_transfer_cost_usd": 1.40, "transit_days": 2}
                ],
            }
        ),
        encoding="utf-8",
    )
    p_file = _run_cli(["rebalance", "--file", str(net_json), "--json"], env)
    assert p_file.returncode == 0, p_file.stderr + p_file.stdout
    fobj = json.loads(p_file.stdout)
    assert fobj["shop"] == "File Warehouse Co"
    assert fobj["unit_conservation_verified"] is True
    assert fobj["financial_conservation_verified"] is True
    assert fobj["transfer_count"] == 1

    # 5) Friendly exit 1 on errors
    assert _run_cli(["rebalance", "--no-demo"], env).returncode == 1
    assert _run_cli(["rebalance", "--demo", "--target-days", "40", "--min-donor-days", "30"], env).returncode == 1
    assert _run_cli(["rebalance", "--demo", "--service-level", "1.5"], env).returncode == 1
    assert _run_cli(["rebalance", "--file", str(tmp_path / "missing.json")], env).returncode == 1


def test_cli_ar_aging_demo_file_flags_markdown_json_and_errors(tmp_path: Path):
    """omni-one ar-aging supports --demo, --file (JSON & CSV), --as-of/--credit-sales/--period-days, --markdown, --json, facade parity & error exits."""
    import omni_one.cli as cli_facade
    import omni_one.cli_commands as cli_cmds

    assert cli_facade.ar_aging_command is cli_cmds.ar_aging_command
    env = _cli_env(tmp_path)

    # 1) Demo terminal output
    p_term = _run_cli(["ar-aging", "--demo", "--shop", "CLI Wholesale Co"], env)
    assert p_term.returncode == 0, p_term.stderr + p_term.stdout
    assert "OMNI-ONE B2B WHOLESALE AR AGING, DSO & CECL CREDIT SHIELD" in p_term.stdout
    assert "CLI Wholesale Co" in p_term.stdout
    assert "CREDIT_RISK_ALERT" in p_term.stdout

    # 2) Demo --json with custom --as-of, --credit-sales, --period-days
    p_json = _run_cli(
        [
            "ar-aging",
            "--demo",
            "--seed",
            "42",
            "--as-of",
            "2026-11-20",
            "--credit-sales",
            "51800.0",
            "--period-days",
            "30",
            "--shop",
            "JSON Wholesale Co",
            "--json",
        ],
        env,
    )
    assert p_json.returncode == 0, p_json.stderr + p_json.stdout
    obj = json.loads(p_json.stdout)
    assert obj["schema_version"] == "ar_aging-1.0"
    assert obj["shop"] == "JSON Wholesale Co"
    assert obj["as_of_date"] == "2026-11-20"
    assert obj["total_open_ar_usd"] == 51800.0
    assert obj["dso_days"] == 30.0
    assert obj["ar_conservation_verified"] is True
    assert obj["allowance_conservation_verified"] is True

    # 3) Demo --markdown
    p_md = _run_cli(["ar-aging", "--demo", "--markdown"], env)
    assert p_md.returncode == 0, p_md.stderr + p_md.stdout
    assert "## Omni-One B2B Wholesale AR Aging, DSO & CECL Credit Shield" in p_md.stdout

    # 4) Custom --file JSON (structured ledger) & CSV (flat invoices)
    ar_json = tmp_path / "ar_ledger.json"
    ar_json.write_text(
        json.dumps(
            {
                "shop": "File Wholesale Co",
                "as_of_date": "2026-11-15",
                "period_credit_sales_usd": 10000.0,
                "period_days": 30,
                "accounts": [
                    {
                        "account_id": "ACC-1",
                        "account_name": "Beacon Retail",
                        "credit_limit_usd": 4000.0,
                        "terms": "NET30",
                    }
                ],
                "invoices": [
                    {
                        "invoice_id": "INV-900",
                        "account_id": "ACC-1",
                        "issue_date": "2026-06-01",
                        "due_date": "2026-07-01",
                        "amount_usd": 5000.0,
                        "paid_usd": 0.0,
                        "citation": "[ar.json:1]",
                    }
                ],
            }
        ),
        encoding="utf-8",
    )
    p_file = _run_cli(["ar-aging", "--file", str(ar_json), "--json"], env)
    assert p_file.returncode == 0, p_file.stderr + p_file.stdout
    fobj = json.loads(p_file.stdout)
    assert fobj["shop"] == "File Wholesale Co"
    assert fobj["total_open_ar_usd"] == 5000.0
    assert fobj["dso_days"] == 15.0
    assert fobj["blocked_account_count"] == 1
    assert fobj["ar_conservation_verified"] is True
    assert fobj["allowance_conservation_verified"] is True

    ar_csv = tmp_path / "ar_invoices.csv"
    ar_csv.write_text(
        "invoice_id,account_id,account_name,issue_date,due_date,amount_usd,paid_usd\n"
        "INV-CSV-1,ACC-CSV,CSV Buyer,2026-10-01,2026-10-31,1200.00,200.00\n",
        encoding="utf-8",
    )
    p_csv = _run_cli(
        ["ar-aging", "--file", str(ar_csv), "--as-of", "2026-11-15", "--credit-sales", "3000", "--json"],
        env,
    )
    assert p_csv.returncode == 0, p_csv.stderr + p_csv.stdout
    cobj = json.loads(p_csv.stdout)
    assert cobj["total_open_ar_usd"] == 1000.0
    assert cobj["dso_days"] == 10.0
    assert cobj["ar_conservation_verified"] is True

    # 5) Friendly exit 1 on errors
    assert _run_cli(["ar-aging", "--no-demo"], env).returncode == 1
    assert _run_cli(["ar-aging", "--demo", "--as-of", "2026-02-30"], env).returncode == 1
    assert _run_cli(["ar-aging", "--demo", "--period-days", "0"], env).returncode == 1
    assert _run_cli(["ar-aging", "--demo", "--credit-sales", "-5"], env).returncode == 1
    assert _run_cli(["ar-aging", "--file", str(tmp_path / "missing.json")], env).returncode == 1


def test_cli_promo_audit_demo_file_flags_markdown_json_and_errors(tmp_path: Path):
    """omni-one promo-audit supports --demo, --file (JSON & CSV), policy flags, --markdown, --json, facade parity & error exits."""
    import omni_one.cli as cli_facade
    import omni_one.cli_commands as cli_cmds

    assert cli_facade.promo_audit_command is cli_cmds.promo_audit_command
    env = _cli_env(tmp_path)

    # 1) Demo terminal output
    p_term = _run_cli(["promo-audit", "--demo", "--shop", "CLI Promo Co"], env)
    assert p_term.returncode == 0, p_term.stderr + p_term.stdout
    assert "OMNI-ONE PROMO, COUPON & DISCOUNT-STACKING MARGIN AUDITOR" in p_term.stdout
    assert "CLI Promo Co" in p_term.stdout
    assert "MARGIN_BLEED_ALERT" in p_term.stdout

    # 2) Demo --json with custom --max-cap, --min-margin, --leak-threshold, --period-days
    p_json = _run_cli(
        [
            "promo-audit",
            "--demo",
            "--seed",
            "42",
            "--max-cap",
            "20.0",
            "--min-margin",
            "18.0",
            "--leak-threshold",
            "4",
            "--period-days",
            "14",
            "--shop",
            "JSON Promo Co",
            "--json",
        ],
        env,
    )
    assert p_json.returncode == 0, p_json.stderr + p_json.stdout
    obj = json.loads(p_json.stdout)
    assert obj["schema_version"] == "promo-1.0"
    assert obj["shop"] == "JSON Promo Co"
    assert obj["max_discount_cap_pct"] == 20.0
    assert obj["min_margin_floor_pct"] == 18.0
    assert obj["leak_usage_threshold"] == 4
    assert obj["period_days"] == 14
    assert obj["discount_conservation_verified"] is True
    assert obj["profit_conservation_verified"] is True

    # 3) Demo --markdown
    p_md = _run_cli(["promo-audit", "--demo", "--markdown"], env)
    assert p_md.returncode == 0, p_md.stderr + p_md.stdout
    assert "## Omni-One Promo, Coupon & Discount-Stacking Margin Auditor" in p_md.stdout

    # 4) Custom --file JSON & CSV
    promo_json = tmp_path / "promo_orders.json"
    promo_json.write_text(
        json.dumps(
            {
                "shop": "File Promo Co",
                "restricted_codes": ["VIP50"],
                "orders": [
                    {
                        "order_id": "ORD-1",
                        "gross_price_usd": 100.0,
                        "discount_usd": 50.0,
                        "cogs_usd": 45.0,
                        "shipping_usd": 8.0,
                        "fee_usd": 2.0,
                        "promo_codes": ["VIP50"],
                    },
                    {
                        "order_id": "ORD-2",
                        "gross_price_usd": 100.0,
                        "discount_usd": 50.0,
                        "cogs_usd": 45.0,
                        "shipping_usd": 8.0,
                        "fee_usd": 2.0,
                        "promo_codes": ["VIP50"],
                    },
                ],
            }
        ),
        encoding="utf-8",
    )
    p_file = _run_cli(["promo-audit", "--file", str(promo_json), "--leak-threshold", "2", "--json"], env)
    assert p_file.returncode == 0, p_file.stderr + p_file.stdout
    fobj = json.loads(p_file.stdout)
    assert fobj["shop"] == "File Promo Co"
    assert fobj["discount_conservation_verified"] is True
    assert fobj["profit_conservation_verified"] is True
    assert "LEAKED_CODE_SPIKE" in fobj["by_code"][0]["flags"]

    promo_csv = tmp_path / "promo_orders.csv"
    promo_csv.write_text(
        "order_id,gross_price_usd,discount_usd,cogs_usd,shipping_usd,fee_usd,promo_codes,is_restricted\n"
        'ORD-C1,100.00,35.00,55.00,8.00,3.00,"WELCOME15,BUNDLE20",false\n'
        "ORD-C2,100.00,40.00,55.00,8.00,3.00,VIP40,true\n",
        encoding="utf-8",
    )
    p_csv = _run_cli(["promo-audit", "--file", str(promo_csv), "--leak-threshold", "1", "--json"], env)
    assert p_csv.returncode == 0, p_csv.stderr + p_csv.stdout
    cobj = json.loads(p_csv.stdout)
    assert cobj["total_orders"] == 2
    assert cobj["stacked_order_count"] == 1
    assert cobj["discount_conservation_verified"] is True
    assert cobj["profit_conservation_verified"] is True

    # 5) Friendly exit 1 on errors
    assert _run_cli(["promo-audit", "--no-demo"], env).returncode == 1
    assert _run_cli(["promo-audit", "--demo", "--max-cap", "120"], env).returncode == 1
    assert _run_cli(["promo-audit", "--demo", "--min-margin", "-1"], env).returncode == 1
    assert _run_cli(["promo-audit", "--demo", "--leak-threshold", "0"], env).returncode == 1
    assert _run_cli(["promo-audit", "--demo", "--period-days", "0"], env).returncode == 1
    assert _run_cli(["promo-audit", "--file", str(tmp_path / "missing.json")], env).returncode == 1


def test_cli_budget_variance_demo_file_flags_markdown_json_and_errors(tmp_path: Path):
    """omni-one budget-variance supports --demo, --file (JSON & CSV), --threshold, --markdown, --json, facade parity & error exits."""
    import omni_one.cli as cli_facade
    import omni_one.cli_commands as cli_cmds

    assert cli_facade.budget_variance_command is cli_cmds.budget_variance_command
    env = _cli_env(tmp_path)

    # 1) Demo terminal output
    p_term = _run_cli(["budget-variance", "--demo", "--shop", "CLI FP&A Co"], env)
    assert p_term.returncode == 0, p_term.stderr + p_term.stdout
    assert "OMNI-ONE FP&A BUDGET-VS-ACTUALS & PRICE/VOLUME ENGINE" in p_term.stdout
    assert "CLI FP&A Co" in p_term.stdout
    assert "BUDGET_OVERRUN_ALERT" in p_term.stdout

    # 2) Demo --json with custom --threshold
    p_json = _run_cli(
        [
            "budget-variance",
            "--demo",
            "--seed",
            "42",
            "--threshold",
            "10.0",
            "--shop",
            "JSON FP&A Co",
            "--json",
        ],
        env,
    )
    assert p_json.returncode == 0, p_json.stderr + p_json.stdout
    obj = json.loads(p_json.stdout)
    assert obj["schema_version"] == "budget-1.0"
    assert obj["shop"] == "JSON FP&A Co"
    assert obj["material_threshold_pct"] == 10.0
    assert obj["line_count"] == 8
    assert obj["sku_count"] == 4
    assert obj["net_income_variance_usd"] == -15420.4
    assert obj["full_year_reforecast_net_income_usd"] == 154971.6
    assert obj["variance_conservation_verified"] is True
    assert obj["pv_conservation_verified"] is True
    assert obj["reforecast_conservation_verified"] is True

    # 3) Demo --markdown
    p_md = _run_cli(["budget-variance", "--demo", "--markdown"], env)
    assert p_md.returncode == 0, p_md.stderr + p_md.stdout
    assert "## Omni-One FP&A Operating Budget-vs-Actuals & Price/Volume Variance" in p_md.stdout

    # 4) Custom --file JSON (structured plan_data) & CSV (P&L lines)
    bv_json = tmp_path / "budget_plan.json"
    bv_json.write_text(
        json.dumps(
            {
                "shop": "File FP&A Co",
                "fiscal_year": 2026,
                "period_label": "2026-YTD-Q3",
                "lines": [
                    {
                        "line_id": "REV-1",
                        "name": "Net Revenue",
                        "kind": "REVENUE",
                        "category": "REVENUE",
                        "ytd_budget_usd": 100000.0,
                        "ytd_actual_usd": 112000.0,
                        "remaining_budget_usd": 40000.0,
                    },
                    {
                        "line_id": "EXP-1",
                        "name": "COGS",
                        "kind": "EXPENSE",
                        "category": "COGS",
                        "ytd_budget_usd": 40000.0,
                        "ytd_actual_usd": 41000.0,
                        "remaining_budget_usd": 16000.0,
                    },
                ],
                "sku_pv": [
                    {
                        "sku": "SKU-1",
                        "name": "Tote",
                        "budget_units": 2000,
                        "actual_units": 2240,
                        "budget_price_usd": 50.0,
                        "actual_price_usd": 50.0,
                    }
                ],
            }
        ),
        encoding="utf-8",
    )
    p_file = _run_cli(["budget-variance", "--file", str(bv_json), "--json"], env)
    assert p_file.returncode == 0, p_file.stderr + p_file.stdout
    fobj = json.loads(p_file.stdout)
    assert fobj["shop"] == "File FP&A Co"
    assert fobj["status"] == "BEATING_PLAN"
    assert fobj["net_income_variance_usd"] == 11000.0
    assert fobj["variance_conservation_verified"] is True
    assert fobj["pv_conservation_verified"] is True
    assert fobj["reforecast_conservation_verified"] is True

    bv_csv = tmp_path / "budget_lines.csv"
    bv_csv.write_text(
        "line_id,name,kind,category,ytd_budget_usd,ytd_actual_usd,remaining_budget_usd\n"
        "REV-1,Sales,REVENUE,REVENUE,50000.00,55000.00,10000.00\n"
        "EXP-1,OpEx,EXPENSE,OPEX,20000.00,19000.00,5000.00\n",
        encoding="utf-8",
    )
    p_csv = _run_cli(["budget-variance", "--file", str(bv_csv), "--shop", "CSV FP&A Co", "--json"], env)
    assert p_csv.returncode == 0, p_csv.stderr + p_csv.stdout
    cobj = json.loads(p_csv.stdout)
    assert cobj["shop"] == "CSV FP&A Co"
    assert cobj["net_income_variance_usd"] == 6000.0
    assert cobj["variance_conservation_verified"] is True

    # 5) Friendly exit 1 on errors
    assert _run_cli(["budget-variance", "--no-demo"], env).returncode == 1
    assert _run_cli(["budget-variance", "--demo", "--threshold", "-2"], env).returncode == 1
    assert _run_cli(["budget-variance", "--file", str(tmp_path / "missing.json")], env).returncode == 1


def test_cli_suppliers_demo_file_flags_markdown_json_and_errors(tmp_path: Path):
    """omni-one suppliers supports --demo, --file (JSON & CSV), SLA/creep flags, --markdown, --json, facade parity & error exits."""
    import omni_one.cli as cli_facade
    import omni_one.cli_commands as cli_cmds

    assert cli_facade.suppliers_command is cli_cmds.suppliers_command
    env = _cli_env(tmp_path)

    # 1) Demo terminal output
    p_term = _run_cli(["suppliers", "--demo", "--shop", "CLI Procurement Co"], env)
    assert p_term.returncode == 0, p_term.stderr + p_term.stdout
    assert "OMNI-ONE SUPPLIER OTIF SCORECARD & UNIT COST-CREEP AUDITOR" in p_term.stdout
    assert "CLI Procurement Co" in p_term.stdout
    assert "SUPPLY_RISK_ALERT" in p_term.stdout

    # 2) Demo --json with custom --creep-bps, --otif-floor, --defect-ceiling
    p_json = _run_cli(
        [
            "suppliers",
            "--demo",
            "--seed",
            "42",
            "--creep-bps",
            "250",
            "--otif-floor",
            "92.0",
            "--defect-ceiling",
            "1.5",
            "--shop",
            "JSON Procurement Co",
            "--json",
        ],
        env,
    )
    assert p_json.returncode == 0, p_json.stderr + p_json.stdout
    obj = json.loads(p_json.stdout)
    assert obj["schema_version"] == "supplier-1.0"
    assert obj["shop"] == "JSON Procurement Co"
    assert obj["creep_alert_bps"] == 250
    assert obj["otif_floor_pct"] == 92.0
    assert obj["defect_ceiling_pct"] == 1.5
    assert obj["po_count"] == 14
    assert obj["supplier_count"] == 4
    assert obj["total_recoverable_usd"] == 2145.4
    assert obj["creep_conservation_verified"] is True
    assert obj["score_conservation_verified"] is True

    # 3) Demo --markdown
    p_md = _run_cli(["suppliers", "--demo", "--markdown"], env)
    assert p_md.returncode == 0, p_md.stderr + p_md.stdout
    assert "## Omni-One Supplier OTIF Scorecard & Cost-Creep Auditor" in p_md.stdout

    # 4) Custom --file JSON & CSV
    sup_json = tmp_path / "supplier_pos.json"
    sup_json.write_text(
        json.dumps(
            {
                "shop": "File Procurement Co",
                "pos": [
                    {
                        "po_id": "PO-F1",
                        "supplier_id": "SUP-1",
                        "supplier_name": "Star Vendor",
                        "sku": "SKU-1",
                        "ordered_qty": 200,
                        "received_qty": 200,
                        "defect_qty": 0,
                        "promised_lead_days": 10,
                        "actual_lead_days": 9,
                        "contract_unit_cost_usd": 10.0,
                        "actual_unit_cost_usd": 10.8,
                    }
                ],
            }
        ),
        encoding="utf-8",
    )
    p_file = _run_cli(["suppliers", "--file", str(sup_json), "--json"], env)
    assert p_file.returncode == 0, p_file.stderr + p_file.stdout
    fobj = json.loads(p_file.stdout)
    assert fobj["shop"] == "File Procurement Co"
    assert fobj["total_overcharge_usd"] == 160.0
    assert fobj["creep_conservation_verified"] is True
    assert fobj["score_conservation_verified"] is True
    assert fobj["suppliers"][0]["verdict"] == "NEGOTIATE_REBATE"

    sup_csv = tmp_path / "supplier_pos.csv"
    sup_csv.write_text(
        "po_id,supplier_id,supplier_name,sku,ordered_qty,received_qty,defect_qty,promised_lead_days,actual_lead_days,contract_unit_cost_usd,actual_unit_cost_usd\n"
        "PO-C1,SUP-CSV,CSV Mill,SKU-CSV,100,100,,10,10,5.00,5.00\n",
        encoding="utf-8",
    )
    p_csv = _run_cli(["suppliers", "--file", str(sup_csv), "--json"], env)
    assert p_csv.returncode == 0, p_csv.stderr + p_csv.stdout
    cobj = json.loads(p_csv.stdout)
    assert cobj["po_count"] == 1
    assert cobj["suppliers"][0]["score"] == 100
    assert cobj["suppliers"][0]["grade"] == "A"
    assert cobj["creep_conservation_verified"] is True

    # 5) Friendly exit 1 on errors
    assert _run_cli(["suppliers", "--no-demo"], env).returncode == 1
    assert _run_cli(["suppliers", "--demo", "--creep-bps", "-10"], env).returncode == 1
    assert _run_cli(["suppliers", "--demo", "--otif-floor", "120"], env).returncode == 1
    assert _run_cli(["suppliers", "--demo", "--defect-ceiling", "-1"], env).returncode == 1
    assert _run_cli(["suppliers", "--file", str(tmp_path / "missing.json")], env).returncode == 1


def test_cli_payroll_demo_file_flags_markdown_json_and_errors(tmp_path: Path):
    """omni-one payroll supports --demo, --file (JSON & CSV), --net-revenue, --gross-profit, --markdown, --json, facade parity & error exits."""
    import omni_one.cli as cli_facade
    import omni_one.cli_commands as cli_cmds

    assert cli_facade.payroll_command is cli_cmds.payroll_command
    env = _cli_env(tmp_path)

    # 1) Demo terminal output
    p_term = _run_cli(["payroll", "--demo", "--shop", "CLI Payroll Co"], env)
    assert p_term.returncode == 0, p_term.stderr + p_term.stdout
    assert "OMNI-ONE EMPLOYER PAYROLL BURDEN, COMMISSIONS & LER ENGINE" in p_term.stdout
    assert "CLI Payroll Co" in p_term.stdout
    assert "LABOR_RATIO_ALERT" in p_term.stdout

    # 2) Demo --json with custom --net-revenue & --gross-profit
    p_json = _run_cli(
        [
            "payroll",
            "--demo",
            "--seed",
            "42",
            "--net-revenue",
            "250000",
            "--gross-profit",
            "150000",
            "--shop",
            "JSON Payroll Co",
            "--json",
        ],
        env,
    )
    assert p_json.returncode == 0, p_json.stderr + p_json.stdout
    obj = json.loads(p_json.stdout)
    assert obj["schema_version"] == "payroll-1.0"
    assert obj["shop"] == "JSON Payroll Co"
    assert obj["status"] == "HEALTHY"
    assert obj["employee_count"] == 6
    assert obj["net_revenue_usd"] == 250000.0
    assert obj["gross_profit_usd"] == 150000.0
    assert obj["total_fully_loaded_usd"] == 42543.86
    assert obj["payroll_conservation_verified"] is True
    assert obj["journal_balanced"] is True

    # 3) Demo --markdown
    p_md = _run_cli(["payroll", "--demo", "--markdown"], env)
    assert p_md.returncode == 0, p_md.stderr + p_md.stdout
    assert "## Omni-One Employer Payroll Burden, Tiered Commissions & LER Engine" in p_md.stdout

    # 4) Custom --file JSON & CSV
    pay_json = tmp_path / "payroll_roster.json"
    pay_json.write_text(
        json.dumps(
            {
                "shop": "File Payroll Co",
                "period_label": "2026-12",
                "net_revenue_usd": 100000.0,
                "gross_profit_usd": 62000.0,
                "employees": [
                    {
                        "employee_id": "EMP-F1",
                        "name": "Dana Fox",
                        "department": "FULFILLMENT",
                        "fte": 1.0,
                        "is_direct_labor": True,
                        "base_pay_usd": 4000.0,
                        "overtime_pay_usd": 500.0,
                        "benefits_match_usd": 300.0,
                        "ytd_wages_prior_usd": 20000.0,
                    }
                ],
            }
        ),
        encoding="utf-8",
    )
    p_file = _run_cli(["payroll", "--file", str(pay_json), "--json"], env)
    assert p_file.returncode == 0, p_file.stderr + p_file.stdout
    fobj = json.loads(p_file.stdout)
    assert fobj["shop"] == "File Payroll Co"
    assert fobj["employee_count"] == 1
    assert fobj["direct_labor_headcount"] == 1
    assert fobj["payroll_conservation_verified"] is True
    assert fobj["journal_balanced"] is True

    pay_csv = tmp_path / "payroll_roster.csv"
    pay_csv.write_text(
        "employee_id,name,role,department,fte,is_direct_labor,base_pay_usd,overtime_pay_usd,gross_sales_usd,refund_clawback_usd,benefits_match_usd,ytd_wages_prior_usd\n"
        "EMP-C1,Samira Cho,Packer,FULFILLMENT,1.0,true,3500.00,200.00,,,250.00,15000.00\n",
        encoding="utf-8",
    )
    p_csv = _run_cli(
        ["payroll", "--file", str(pay_csv), "--net-revenue", "50000", "--gross-profit", "30000", "--json"],
        env,
    )
    assert p_csv.returncode == 0, p_csv.stderr + p_csv.stdout
    cobj = json.loads(p_csv.stdout)
    assert cobj["employee_count"] == 1
    assert cobj["direct_labor_headcount"] == 1
    assert cobj["payroll_conservation_verified"] is True
    assert cobj["journal_balanced"] is True

    # 5) Friendly exit 1 on errors
    assert _run_cli(["payroll", "--no-demo"], env).returncode == 1
    assert _run_cli(["payroll", "--demo", "--net-revenue", "-100"], env).returncode == 1
    assert _run_cli(["payroll", "--file", str(tmp_path / "missing.json")], env).returncode == 1


def test_cli_shipping_audit_demo_file_flags_markdown_json_and_errors(tmp_path: Path):
    """omni-one shipping-audit supports --demo, --file (JSON & CSV), --dim-divisor, --markdown, --json, facade parity & error exits."""
    import omni_one.cli as cli_facade
    import omni_one.cli_commands as cli_cmds

    assert cli_facade.shipping_audit_command is cli_cmds.shipping_audit_command
    env = _cli_env(tmp_path)

    # 1) Demo terminal output
    p_term = _run_cli(["shipping-audit", "--demo", "--shop", "CLI Shipping Co"], env)
    assert p_term.returncode == 0, p_term.stderr + p_term.stdout
    assert "OMNI-ONE SHIPPING CARRIER, DIM-WEIGHT & GSR AUDITOR" in p_term.stdout
    assert "CLI Shipping Co" in p_term.stdout
    assert "RECOVERY_ALERT" in p_term.stdout

    # 2) Demo --json with custom --dim-divisor
    p_json = _run_cli(
        [
            "shipping-audit",
            "--demo",
            "--seed",
            "42",
            "--dim-divisor",
            "166",
            "--shop",
            "JSON Shipping Co",
            "--json",
        ],
        env,
    )
    assert p_json.returncode == 0, p_json.stderr + p_json.stdout
    obj = json.loads(p_json.stdout)
    assert obj["schema_version"] == "shipping-1.0"
    assert obj["shop"] == "JSON Shipping Co"
    assert obj["dim_divisor"] == 166
    assert obj["shipment_count"] == 16
    assert obj["carrier_count"] == 4
    assert obj["total_billed_usd"] == 537.0
    assert obj["shipping_conservation_verified"] is True
    assert obj["shipping_conservation_residual_cents"] == 0

    # 3) Demo --markdown
    p_md = _run_cli(["shipping-audit", "--demo", "--markdown"], env)
    assert p_md.returncode == 0, p_md.stderr + p_md.stdout
    assert "## Omni-One Shipping Carrier Invoice, DIM-Weight & GSR Auditor" in p_md.stdout

    # 4) Custom --file JSON & CSV
    ship_json = tmp_path / "shipments.json"
    ship_json.write_text(
        json.dumps(
            {
                "shop": "File Shipping Co",
                "shipments": [
                    {
                        "shipment_id": "SHP-F1",
                        "tracking_number": "1ZFILE001",
                        "carrier": "UPS",
                        "service": "UPS Next Day Air",
                        "actual_weight_lbs": 2.0,
                        "length_in": 12,
                        "width_in": 10,
                        "height_in": 6,
                        "billed_usd": 48.0,
                        "is_guaranteed_service": True,
                        "delivered_late_minutes": 90,
                    }
                ],
            }
        ),
        encoding="utf-8",
    )
    p_file = _run_cli(["shipping-audit", "--file", str(ship_json), "--json"], env)
    assert p_file.returncode == 0, p_file.stderr + p_file.stdout
    fobj = json.loads(p_file.stdout)
    assert fobj["shop"] == "File Shipping Co"
    assert fobj["shipment_count"] == 1
    assert fobj["total_claimable_refund_usd"] == 48.0
    assert fobj["shipping_conservation_verified"] is True

    ship_csv = tmp_path / "shipments.csv"
    ship_csv.write_text(
        "shipment_id,tracking_number,carrier,service,actual_weight_lbs,length_in,width_in,height_in,billed_usd,is_guaranteed_service,delivered_late_minutes,is_duplicate_charge,rightsized_cost_usd\n"
        "SHP-C1,1ZCSV0001,UPS,UPS Ground,2.0,18,14,6,20.00,false,0,false,11.00\n",
        encoding="utf-8",
    )
    p_csv = _run_cli(["shipping-audit", "--file", str(ship_csv), "--json"], env)
    assert p_csv.returncode == 0, p_csv.stderr + p_csv.stdout
    cobj = json.loads(p_csv.stdout)
    assert cobj["shipment_count"] == 1
    assert cobj["total_optimization_savings_usd"] == 9.0
    assert cobj["shipping_conservation_verified"] is True

    # 5) Friendly exit 1 on errors
    assert _run_cli(["shipping-audit", "--no-demo"], env).returncode == 1
    assert _run_cli(["shipping-audit", "--demo", "--dim-divisor", "0"], env).returncode == 1
    assert _run_cli(["shipping-audit", "--file", str(tmp_path / "missing.json")], env).returncode == 1


def test_cli_cap_table_demo_input_flags_markdown_json_out_and_errors(tmp_path: Path):
    """omni-one cap-table supports --demo, --input JSON, round flags, --participating, --markdown, --json, --out, facade parity & error exits."""
    import omni_one.cli as cli_facade
    import omni_one.cli_commands as cli_cmds
    from omni_one.packs.cap_table import demo_cap_table_payload

    assert cli_facade.cap_table_command is cli_cmds.cap_table_command
    env = _cli_env(tmp_path)

    # 1) Demo terminal output
    p_term = _run_cli(["cap-table", "--demo", "--shop-name", "CLI Startup Co"], env)
    assert p_term.returncode == 0, p_term.stderr + p_term.stdout
    assert "OMNI-ONE CAP TABLE, SAFE/NOTE DILUTION & EXIT WATERFALL" in p_term.stdout
    assert "CLI Startup Co" in p_term.stdout
    assert "CONTROL_ALERT" in p_term.stdout
    assert "VERIFIED" in p_term.stdout

    # 2) Demo --json with custom round flags + --participating + --out
    json_out_path = tmp_path / "cap_table_out.json"
    p_json = _run_cli(
        [
            "cap-table",
            "--demo",
            "--shop-name",
            "JSON Startup Co",
            "--round-name",
            "Series A-Prime",
            "--pre-money",
            "16000000",
            "--new-money",
            "4000000",
            "--pool-pct",
            "12.0",
            "--participating",
            "--json",
            "--out",
            str(json_out_path),
        ],
        env,
    )
    assert p_json.returncode == 0, p_json.stderr + p_json.stdout
    obj = json.loads(p_json.stdout)
    assert json_out_path.is_file()
    assert json.loads(json_out_path.read_text(encoding="utf-8")) == obj
    assert obj["schema_version"] == "captable-1.0"
    assert obj["shop_name"] == "JSON Startup Co"
    assert obj["round_name"] == "Series A-Prime"
    assert obj["round_terms"]["pre_money_valuation_usd"] == 16_000_000.0
    assert obj["round_terms"]["new_money_usd"] == 4_000_000.0
    assert obj["round_terms"]["post_money_valuation_usd"] == 20_000_000.0
    assert obj["round_terms"]["target_option_pool_pct"] == 12.0
    assert obj["round_terms"]["participating_preferred"] is True
    assert obj["share_conservation_verified"] is True
    assert obj["ownership_conservation_verified"] is True
    assert obj["exit_conservation_verified"] is True
    assert len(obj["cap_table_merkle_root"]) == 64

    # 3) Demo --markdown + --out
    md_out_path = tmp_path / "cap_table_report.md"
    p_md_out = _run_cli(["cap-table", "--demo", "--markdown", "--out", str(md_out_path)], env)
    assert p_md_out.returncode == 0, p_md_out.stderr + p_md_out.stdout
    assert md_out_path.is_file()
    md_text = md_out_path.read_text(encoding="utf-8")
    assert "## Omni-One Cap Table, SAFE/Note Dilution & Exit Waterfall" in md_text

    p_md = _run_cli(["cap-table", "--demo", "--markdown"], env)
    assert p_md.returncode == 0, p_md.stderr + p_md.stdout
    assert "## Omni-One Cap Table, SAFE/Note Dilution & Exit Waterfall" in p_md.stdout

    # 4) Custom --input JSON file
    custom_payload = demo_cap_table_payload()
    custom_payload["shop_name"] = "File Equity Inc."
    custom_payload["round_name"] = "Series Seed"
    custom_payload["safes"] = []
    custom_payload["convertible_notes"] = []
    ct_json = tmp_path / "cap_table_input.json"
    ct_json.write_text(json.dumps(custom_payload), encoding="utf-8")
    p_file = _run_cli(["cap-table", "--input", str(ct_json), "--json"], env)
    assert p_file.returncode == 0, p_file.stderr + p_file.stdout
    fobj = json.loads(p_file.stdout)
    assert fobj["shop_name"] == "File Equity Inc."
    assert fobj["round_name"] == "Series Seed"
    assert fobj["instrument_conversions"] == []
    assert fobj["share_conservation_verified"] is True
    assert fobj["ownership_conservation_verified"] is True
    assert fobj["exit_conservation_verified"] is True

    # 5) Friendly exit 1 on errors
    assert _run_cli(["cap-table", "--no-demo"], env).returncode == 1
    assert _run_cli(["cap-table", "--demo", "--pre-money", "-5"], env).returncode == 1
    assert _run_cli(["cap-table", "--demo", "--pool-pct", "100"], env).returncode == 1
    assert _run_cli(["cap-table", "--input", str(tmp_path / "missing.json")], env).returncode == 1


def test_cli_intercompany_demo_input_flags_markdown_json_out_and_errors(tmp_path: Path):
    """omni-one intercompany supports --demo, --input JSON, --group-name, --currency, --period, --markdown, --json, --out, facade parity & error exits."""
    import omni_one.cli as cli_facade
    import omni_one.cli_commands as cli_cmds
    from omni_one.packs.intercompany_consolidation import demo_intercompany_payload

    assert cli_facade.intercompany_command is cli_cmds.intercompany_command
    env = _cli_env(tmp_path)

    # 1) Demo terminal output
    p_term = _run_cli(["intercompany", "--demo", "--group-name", "CLI Holdings Group"], env)
    assert p_term.returncode == 0, p_term.stderr + p_term.stdout
    assert "OMNI-ONE MULTI-ENTITY INTERCOMPANY & ASC 830 FX CONSOLIDATION" in p_term.stdout
    assert "CLI Holdings Group" in p_term.stdout
    assert "RECONCILIATION_ACTION_NEEDED" in p_term.stdout

    # 2) Demo --json with custom --group-name, --currency, --period, --out
    json_out_path = tmp_path / "interco_out.json"
    p_json = _run_cli(
        [
            "intercompany",
            "--demo",
            "--group-name",
            "JSON Holdings Corp",
            "--currency",
            "USD",
            "--period",
            "2026-FY",
            "--json",
            "--out",
            str(json_out_path),
        ],
        env,
    )
    assert p_json.returncode == 0, p_json.stderr + p_json.stdout
    obj = json.loads(p_json.stdout)
    assert json_out_path.is_file()
    assert json.loads(json_out_path.read_text(encoding="utf-8")) == obj
    assert obj["schema_version"] == "interco-1.0"
    assert obj["group_name"] == "JSON Holdings Corp"
    assert obj["reporting_currency"] == "USD"
    assert obj["period"] == "2026-FY"
    assert obj["entity_count"] == 3
    assert obj["all_entities_balanced"] is True
    assert obj["eliminations_balanced"] is True
    assert obj["consolidated_balanced"] is True
    assert obj["consolidation_conservation_verified"] is True
    assert obj["cta_conservation_verified"] is True
    assert obj["consolidated_income_statement"]["total_revenue_usd"] == 503_800.0
    assert obj["consolidated_balance_sheet"]["total_assets_usd"] == 762_800.0
    assert len(obj["consolidation_merkle_root"]) == 64

    # 3) Demo --markdown + --out
    md_out_path = tmp_path / "interco_report.md"
    p_md_out = _run_cli(["intercompany", "--demo", "--markdown", "--out", str(md_out_path)], env)
    assert p_md_out.returncode == 0, p_md_out.stderr + p_md_out.stdout
    assert md_out_path.is_file()
    assert "## Omni-One Multi-Entity Intercompany Consolidation" in md_out_path.read_text(encoding="utf-8")

    p_md = _run_cli(["intercompany", "--demo", "--markdown"], env)
    assert p_md.returncode == 0, p_md.stderr + p_md.stdout
    assert "## Omni-One Multi-Entity Intercompany Consolidation" in p_md.stdout

    # 4) Custom --input JSON file (clean balanced consolidation)
    clean_payload = demo_intercompany_payload()
    clean_payload["group_name"] = "File Global Holdings"
    clean_payload["period"] = "2027-Q1"
    clean_payload["intercompany_pairs"][2]["buyer_amount_local"] = 9500.0
    ic_json = tmp_path / "interco_input.json"
    ic_json.write_text(json.dumps(clean_payload), encoding="utf-8")
    p_file = _run_cli(["intercompany", "--input", str(ic_json), "--json"], env)
    assert p_file.returncode == 0, p_file.stderr + p_file.stdout
    fobj = json.loads(p_file.stdout)
    assert fobj["group_name"] == "File Global Holdings"
    assert fobj["period"] == "2027-Q1"
    assert fobj["status"] == "CONSOLIDATED_CLEAN"
    assert fobj["mismatches"] == []
    assert fobj["consolidated_balanced"] is True
    assert fobj["consolidation_conservation_verified"] is True

    # 5) Friendly exit 1 on errors
    assert _run_cli(["intercompany", "--no-demo"], env).returncode == 1
    bad_json = tmp_path / "bad_interco.json"
    bad_json.write_text(json.dumps({"entities": []}), encoding="utf-8")
    assert _run_cli(["intercompany", "--input", str(bad_json)], env).returncode == 1
    assert _run_cli(["intercompany", "--input", str(tmp_path / "missing.json")], env).returncode == 1


def test_cli_debt_covenants_demo_input_flags_markdown_json_out_and_errors(tmp_path: Path):
    """omni-one debt-covenants supports --demo, --input JSON, --shop-name, --period, --sofr-shock-bps, --markdown, --json, --out, facade parity & error exits."""
    import omni_one.cli as cli_facade
    import omni_one.cli_commands as cli_cmds
    from omni_one.packs.debt_covenants import demo_debt_covenants_payload

    assert cli_facade.debt_covenants_command is cli_cmds.debt_covenants_command
    env = _cli_env(tmp_path)

    # 1) Demo terminal output
    p_term = _run_cli(["debt-covenants", "--demo", "--shop-name", "CLI Treasury Co"], env)
    assert p_term.returncode == 0, p_term.stderr + p_term.stdout
    assert "OMNI-ONE DEBT SCHEDULE, CREDIT FACILITIES & BANK COVENANTS" in p_term.stdout
    assert "CLI Treasury Co" in p_term.stdout
    assert "COVENANT_BREACH" in p_term.stdout
    assert "VERIFIED" in p_term.stdout

    # 2) Demo --json with --shop-name, --period, --sofr-shock-bps, --out
    json_out_path = tmp_path / "debt_out.json"
    p_json = _run_cli(
        [
            "debt-covenants",
            "--demo",
            "--shop-name",
            "JSON Treasury Corp",
            "--period",
            "2026-FY",
            "--sofr-shock-bps",
            "200",
            "--json",
            "--out",
            str(json_out_path),
        ],
        env,
    )
    assert p_json.returncode == 0, p_json.stderr + p_json.stdout
    obj = json.loads(p_json.stdout)
    assert json_out_path.is_file()
    assert json.loads(json_out_path.read_text(encoding="utf-8")) == obj
    assert obj["schema_version"] == "debt-1.0"
    assert obj["shop_name"] == "JSON Treasury Corp"
    assert obj["period"] == "2026-FY"
    assert obj["sofr_shock_bps"] == 200
    assert obj["portfolio_summary"]["total_debt_usd"] == 1_180_000.0
    assert obj["portfolio_summary"]["effective_sofr_pct"] == 6.75
    assert obj["amortization_conservation_verified"] is True
    assert obj["debt_service_conservation_verified"] is True
    assert obj["journal_balanced"] is True
    assert len(obj["debt_merkle_root"]) == 64

    # 3) Demo --markdown + --out
    md_out_path = tmp_path / "debt_report.md"
    p_md_out = _run_cli(["debt-covenants", "--demo", "--markdown", "--out", str(md_out_path)], env)
    assert p_md_out.returncode == 0, p_md_out.stderr + p_md_out.stdout
    assert md_out_path.is_file()
    assert "## Omni-One Debt Schedule, Credit Facilities & Bank Covenants" in md_out_path.read_text(
        encoding="utf-8"
    )

    p_md = _run_cli(["debt-covenants", "--demo", "--markdown"], env)
    assert p_md.returncode == 0, p_md.stderr + p_md.stdout
    assert "## Omni-One Debt Schedule, Credit Facilities & Bank Covenants" in p_md.stdout

    # 4) Custom --input JSON file (compliant single-facility portfolio)
    custom_payload = demo_debt_covenants_payload()
    custom_payload["shop_name"] = "File Compliant Borrowers"
    custom_payload["period"] = "2027-Q1"
    custom_payload["financial_metrics"]["ebitda_usd"] = 900_000.0
    custom_payload["facilities"] = [custom_payload["facilities"][0]]
    dc_json = tmp_path / "debt_input.json"
    dc_json.write_text(json.dumps(custom_payload), encoding="utf-8")
    p_file = _run_cli(["debt-covenants", "--input", str(dc_json), "--json"], env)
    assert p_file.returncode == 0, p_file.stderr + p_file.stdout
    fobj = json.loads(p_file.stdout)
    assert fobj["shop_name"] == "File Compliant Borrowers"
    assert fobj["period"] == "2027-Q1"
    assert fobj["status"] == "COMPLIANT"
    assert fobj["portfolio_summary"]["facility_count"] == 1
    assert fobj["amortization_conservation_verified"] is True
    assert fobj["debt_service_conservation_verified"] is True
    assert fobj["journal_balanced"] is True

    # 5) Friendly exit 1 on errors
    assert _run_cli(["debt-covenants", "--no-demo"], env).returncode == 1
    assert _run_cli(["debt-covenants", "--demo", "--sofr-shock-bps", "50000"], env).returncode == 1
    bad_json = tmp_path / "bad_debt.json"
    bad_json.write_text(json.dumps({"facilities": [{"facility_type": "INVALID"}]}), encoding="utf-8")
    assert _run_cli(["debt-covenants", "--input", str(bad_json)], env).returncode == 1
    assert _run_cli(["debt-covenants", "--input", str(tmp_path / "missing.json")], env).returncode == 1


def test_cli_rev_rec_demo_input_flags_markdown_json_out_and_errors(tmp_path: Path):
    """omni-one rev-rec supports --demo, --input JSON, --shop-name, --report-period, --markdown, --json, --out, facade parity & error exits."""
    import omni_one.cli as cli_facade
    import omni_one.cli_commands as cli_cmds
    from omni_one.packs.rev_rec import demo_rev_rec_payload

    assert cli_facade.rev_rec_command is cli_cmds.rev_rec_command
    env = _cli_env(tmp_path)

    # 1) Demo terminal output
    p_term = _run_cli(["rev-rec", "--demo", "--shop-name", "CLI SaaS Co"], env)
    assert p_term.returncode == 0, p_term.stderr + p_term.stdout
    assert "OMNI-ONE ASC 606 DEFERRED REVENUE WATERFALL" in p_term.stdout
    assert "CLI SaaS Co" in p_term.stdout
    assert "AUDIT_READY" in p_term.stdout
    assert "VERIFIED" in p_term.stdout

    # 2) Demo --json with --shop-name, --report-period, --out
    json_out_path = tmp_path / "rev_rec_out.json"
    p_json = _run_cli(
        [
            "rev-rec",
            "--demo",
            "--shop-name",
            "JSON SaaS Corp",
            "--report-period",
            "2026-12",
            "--json",
            "--out",
            str(json_out_path),
        ],
        env,
    )
    assert p_json.returncode == 0, p_json.stderr + p_json.stdout
    obj = json.loads(p_json.stdout)
    assert json_out_path.is_file()
    assert json.loads(json_out_path.read_text(encoding="utf-8")) == obj
    assert obj["schema_version"] == "revrec-1.0"
    assert obj["shop_name"] == "JSON SaaS Corp"
    assert obj["report_period"] == "2026-12"
    assert obj["status"] == "AUDIT_READY"
    assert obj["period_summary"]["ending_deferred_usd"] == 80_400.0
    assert obj["period_summary"]["short_term_deferred_usd"] == 60_400.0
    assert obj["period_summary"]["long_term_deferred_usd"] == 20_000.0
    assert obj["ssp_conservation_verified"] is True
    assert obj["recognition_conservation_verified"] is True
    assert obj["rollforward_conservation_verified"] is True
    assert obj["liability_split_verified"] is True
    assert obj["journal_balanced"] is True
    assert len(obj["revrec_merkle_root"]) == 64

    # 3) Demo --markdown + --out
    md_out_path = tmp_path / "rev_rec_report.md"
    p_md_out = _run_cli(["rev-rec", "--demo", "--markdown", "--out", str(md_out_path)], env)
    assert p_md_out.returncode == 0, p_md_out.stderr + p_md_out.stdout
    assert md_out_path.is_file()
    assert "## Omni-One ASC 606 Deferred Revenue Waterfall & Contract Recognition" in md_out_path.read_text(
        encoding="utf-8"
    )

    p_md = _run_cli(["rev-rec", "--demo", "--markdown"], env)
    assert p_md.returncode == 0, p_md.stderr + p_md.stdout
    assert "## Omni-One ASC 606 Deferred Revenue Waterfall & Contract Recognition" in p_md.stdout

    # 4) Custom --input JSON file
    custom_payload = demo_rev_rec_payload()
    custom_payload["shop_name"] = "File RevRec Corp"
    custom_payload["report_period"] = "2027-01"
    custom_payload["contracts"] = [custom_payload["contracts"][0]]
    rr_json = tmp_path / "rev_rec_input.json"
    rr_json.write_text(json.dumps(custom_payload), encoding="utf-8")
    p_file = _run_cli(["rev-rec", "--input", str(rr_json), "--json"], env)
    assert p_file.returncode == 0, p_file.stderr + p_file.stdout
    fobj = json.loads(p_file.stdout)
    assert fobj["shop_name"] == "File RevRec Corp"
    assert fobj["report_period"] == "2027-01"
    assert fobj["period_summary"]["contract_count"] == 1
    assert fobj["ssp_conservation_verified"] is True
    assert fobj["recognition_conservation_verified"] is True
    assert fobj["rollforward_conservation_verified"] is True
    assert fobj["liability_split_verified"] is True
    assert fobj["journal_balanced"] is True

    # 5) Friendly exit 1 on errors
    assert _run_cli(["rev-rec", "--no-demo"], env).returncode == 1
    assert _run_cli(["rev-rec", "--demo", "--report-period", "2026-13"], env).returncode == 1
    bad_json = tmp_path / "bad_rev_rec.json"
    bad_json.write_text(json.dumps({"contracts": "not-a-list"}), encoding="utf-8")
    assert _run_cli(["rev-rec", "--input", str(bad_json)], env).returncode == 1
    assert _run_cli(["rev-rec", "--input", str(tmp_path / "missing.json")], env).returncode == 1


def test_cli_treasury_sweep_demo_input_flags_markdown_json_out_and_errors(tmp_path: Path):
    """omni-one treasury-sweep supports --demo, --input JSON, --shop-name, --as-of-date, --state-tax-pct, --federal-tax-pct, --markdown, --json, --out, completion, facade parity & error exits."""
    import omni_one.cli as cli_facade
    import omni_one.cli_commands as cli_cmds
    from omni_one.packs.treasury_sweep import demo_treasury_sweep_payload

    assert cli_facade.treasury_sweep_command is cli_cmds.treasury_sweep_command
    env = _cli_env(tmp_path)

    # 1) Demo terminal output
    p_term = _run_cli(["treasury-sweep", "--demo", "--shop-name", "CLI Treasury Co"], env)
    assert p_term.returncode == 0, p_term.stderr + p_term.stdout
    assert "OMNI-ONE CORPORATE TREASURY, FDIC SWEEP & T-BILL LADDER" in p_term.stdout
    assert "CLI Treasury Co" in p_term.stdout
    assert "FDIC_RISK_CRITICAL" in p_term.stdout
    assert "VERIFIED" in p_term.stdout

    # 2) Demo --json with --shop-name, --as-of-date, --state-tax-pct, --federal-tax-pct, --out
    json_out_path = tmp_path / "treasury_out.json"
    p_json = _run_cli(
        [
            "treasury-sweep",
            "--demo",
            "--shop-name",
            "JSON Treasury Corp",
            "--as-of-date",
            "2026-12-07",
            "--state-tax-pct",
            "9.3",
            "--federal-tax-pct",
            "24.0",
            "--json",
            "--out",
            str(json_out_path),
        ],
        env,
    )
    assert p_json.returncode == 0, p_json.stderr + p_json.stdout
    obj = json.loads(p_json.stdout)
    assert json_out_path.is_file()
    assert json.loads(json_out_path.read_text(encoding="utf-8")) == obj
    assert obj["schema_version"] == "treasury-1.0"
    assert obj["shop_name"] == "JSON Treasury Corp"
    assert obj["as_of_date"] == "2026-12-07"
    assert obj["status"] == "FDIC_RISK_CRITICAL"
    assert obj["pre_sweep_summary"]["total_cash_usd"] == 1_450_000.0
    assert obj["post_sweep_summary"]["uninsured_exposure_usd"] == 0.0
    assert obj["sweep_conservation_verified"] is True
    assert obj["transfer_conservation_verified"] is True
    assert obj["fdic_compliance_verified"] is True
    assert obj["liquidity_floor_verified"] is True
    assert obj["journal_balanced"] is True
    assert len(obj["treasury_merkle_root"]) == 64

    # 3) Demo --markdown + --out
    md_out_path = tmp_path / "treasury_report.md"
    p_md_out = _run_cli(["treasury-sweep", "--demo", "--markdown", "--out", str(md_out_path)], env)
    assert p_md_out.returncode == 0, p_md_out.stderr + p_md_out.stdout
    assert md_out_path.is_file()
    assert "## Omni-One Corporate Treasury, FDIC Sweep & T-Bill Yield Ladder" in md_out_path.read_text(
        encoding="utf-8"
    )

    p_md = _run_cli(["treasury-sweep", "--demo", "--markdown"], env)
    assert p_md.returncode == 0, p_md.stderr + p_md.stdout
    assert "## Omni-One Corporate Treasury, FDIC Sweep & T-Bill Yield Ladder" in p_md.stdout

    # 4) Custom --input JSON file
    custom_payload = demo_treasury_sweep_payload()
    custom_payload["shop_name"] = "File Treasury Corp"
    custom_payload["as_of_date"] = "2027-01-15"
    custom_payload["accounts"] = [custom_payload["accounts"][2]]
    ts_json = tmp_path / "treasury_input.json"
    ts_json.write_text(json.dumps(custom_payload), encoding="utf-8")
    p_file = _run_cli(["treasury-sweep", "--input", str(ts_json), "--json"], env)
    assert p_file.returncode == 0, p_file.stderr + p_file.stdout
    fobj = json.loads(p_file.stdout)
    assert fobj["shop_name"] == "File Treasury Corp"
    assert fobj["as_of_date"] == "2027-01-15"
    assert fobj["pre_sweep_summary"]["total_cash_usd"] == 150_000.0
    assert fobj["sweep_conservation_verified"] is True
    assert fobj["fdic_compliance_verified"] is True
    assert fobj["journal_balanced"] is True

    # 5) Dynamic completion scripts include both v3.9 commands
    for sh in ("bash", "zsh", "fish"):
        p_comp = _run_cli(["completion", sh], env)
        assert p_comp.returncode == 0, p_comp.stderr + p_comp.stdout
        assert "treasury-sweep" in p_comp.stdout
        assert "inventory-costing" in p_comp.stdout

    # 6) Friendly exit 1 on errors
    assert _run_cli(["treasury-sweep", "--no-demo"], env).returncode == 1
    assert _run_cli(["treasury-sweep", "--demo", "--as-of-date", "2026-13-45"], env).returncode == 1
    assert _run_cli(["treasury-sweep", "--demo", "--state-tax-pct", "-5"], env).returncode == 1
    bad_json = tmp_path / "bad_treasury.json"
    bad_json.write_text(json.dumps({"accounts": "not-a-list"}), encoding="utf-8")
    assert _run_cli(["treasury-sweep", "--input", str(bad_json)], env).returncode == 1
    assert _run_cli(["treasury-sweep", "--input", str(tmp_path / "missing.json")], env).returncode == 1


def test_cli_inventory_costing_demo_input_flags_markdown_json_out_and_errors(tmp_path: Path):
    """omni-one inventory-costing supports --demo, --input JSON, --shop-name, --period, --method, --tax-rate-pct, --markdown, --json, --out, facade parity & error exits."""
    import omni_one.cli as cli_facade
    import omni_one.cli_commands as cli_cmds
    from omni_one.packs.inventory_costing import demo_inventory_costing_payload

    assert cli_facade.inventory_costing_command is cli_cmds.inventory_costing_command
    env = _cli_env(tmp_path)

    # 1) Demo terminal output
    p_term = _run_cli(["inventory-costing", "--demo", "--shop-name", "CLI Coffee Co"], env)
    assert p_term.returncode == 0, p_term.stderr + p_term.stdout
    assert "OMNI-ONE ASC 330 INVENTORY VALUATION & COGS AUDIT" in p_term.stdout
    assert "CLI Coffee Co" in p_term.stdout
    assert "WRITEDOWN_ACTION_REQUIRED" in p_term.stdout
    assert "VERIFIED" in p_term.stdout

    # 2) Demo --json with --shop-name, --period, --method LIFO, --tax-rate-pct, --out
    json_out_path = tmp_path / "invcost_out.json"
    p_json = _run_cli(
        [
            "inventory-costing",
            "--demo",
            "--shop-name",
            "JSON Coffee Corp",
            "--period",
            "2026-Q4",
            "--method",
            "LIFO",
            "--tax-rate-pct",
            "30.0",
            "--json",
            "--out",
            str(json_out_path),
        ],
        env,
    )
    assert p_json.returncode == 0, p_json.stderr + p_json.stdout
    obj = json.loads(p_json.stdout)
    assert json_out_path.is_file()
    assert json.loads(json_out_path.read_text(encoding="utf-8")) == obj
    assert obj["schema_version"] == "invcost-1.0"
    assert obj["shop_name"] == "JSON Coffee Corp"
    assert obj["period"] == "2026-Q4"
    assert obj["reporting_method"] == "LIFO"
    assert obj["reporting_summary"]["cogs_usd"] == 25_595.0
    assert obj["reporting_summary"]["lcnrv_writedown_usd"] == 800.0
    assert obj["lifo_reserve_usd"] == 1_895.0
    assert obj["lifo_tax_shield_usd"] == 568.5
    assert obj["gafs_conservation_verified"] is True
    assert obj["unit_conservation_verified"] is True
    assert obj["lifo_reserve_verified"] is True
    assert obj["lcnrv_conservation_verified"] is True
    assert obj["journal_balanced"] is True
    assert len(obj["invcost_merkle_root"]) == 64

    # 3) Demo --markdown + --out
    md_out_path = tmp_path / "invcost_report.md"
    p_md_out = _run_cli(["inventory-costing", "--demo", "--markdown", "--out", str(md_out_path)], env)
    assert p_md_out.returncode == 0, p_md_out.stderr + p_md_out.stdout
    assert md_out_path.is_file()
    assert "## Omni-One ASC 330 Inventory Valuation & COGS Cost-Flow Audit" in md_out_path.read_text(
        encoding="utf-8"
    )

    p_md = _run_cli(["inventory-costing", "--demo", "--markdown"], env)
    assert p_md.returncode == 0, p_md.stderr + p_md.stdout
    assert "## Omni-One ASC 330 Inventory Valuation & COGS Cost-Flow Audit" in p_md.stdout

    # 4) Custom --input JSON file
    custom_payload = demo_inventory_costing_payload()
    custom_payload["shop_name"] = "File Coffee Corp"
    custom_payload["period"] = "2027-Q1"
    custom_payload["skus"] = [custom_payload["skus"][0]]
    ic_json = tmp_path / "invcost_input.json"
    ic_json.write_text(json.dumps(custom_payload), encoding="utf-8")
    p_file = _run_cli(
        ["inventory-costing", "--input", str(ic_json), "--method", "WEIGHTED_AVERAGE", "--json"],
        env,
    )
    assert p_file.returncode == 0, p_file.stderr + p_file.stdout
    fobj = json.loads(p_file.stdout)
    assert fobj["shop_name"] == "File Coffee Corp"
    assert fobj["period"] == "2027-Q1"
    assert fobj["reporting_method"] == "WEIGHTED_AVERAGE"
    assert fobj["reporting_summary"]["sku_count"] == 1
    assert fobj["gafs_conservation_verified"] is True
    assert fobj["unit_conservation_verified"] is True
    assert fobj["lifo_reserve_verified"] is True
    assert fobj["lcnrv_conservation_verified"] is True
    assert fobj["journal_balanced"] is True

    # 5) Friendly exit 1 on errors
    assert _run_cli(["inventory-costing", "--no-demo"], env).returncode == 1
    assert _run_cli(["inventory-costing", "--demo", "--method", "BOGUS"], env).returncode == 1
    assert _run_cli(["inventory-costing", "--demo", "--tax-rate-pct", "150"], env).returncode == 1
    bad_json = tmp_path / "bad_invcost.json"
    bad_json.write_text(json.dumps({"skus": "not-a-list"}), encoding="utf-8")
    assert _run_cli(["inventory-costing", "--input", str(bad_json)], env).returncode == 1
    assert _run_cli(["inventory-costing", "--input", str(tmp_path / "missing.json")], env).returncode == 1


def test_cli_tax_provision_demo_input_flags_markdown_json_out_and_errors(tmp_path: Path):
    """omni-one tax-provision supports --demo, --input JSON, --shop-name, --tax-year, --federal-rate-pct, --state-rate-pct, --markdown, --json, --out, completion, facade parity & error exits."""
    import omni_one.cli as cli_facade
    import omni_one.cli_commands as cli_cmds
    from omni_one.packs.tax_provision import demo_tax_provision_payload

    assert cli_facade.tax_provision_command is cli_cmds.tax_provision_command
    env = _cli_env(tmp_path)

    # 1) Demo terminal output
    p_term = _run_cli(["tax-provision", "--demo", "--shop-name", "CLI Tax Corp"], env)
    assert p_term.returncode == 0, p_term.stderr + p_term.stdout
    assert "OMNI-ONE ASC 740 CORPORATE TAX PROVISION & R&D CREDIT" in p_term.stdout
    assert "CLI Tax Corp" in p_term.stdout
    assert "ESTIMATED_PAYMENT_DUE" in p_term.stdout
    assert "VERIFIED" in p_term.stdout

    # 2) Demo --json with --shop-name, --tax-year, --federal-rate-pct, --state-rate-pct, --out
    json_out_path = tmp_path / "tax_provision_out.json"
    p_json = _run_cli(
        [
            "tax-provision",
            "--demo",
            "--shop-name",
            "JSON Tax Corp",
            "--tax-year",
            "2026",
            "--federal-rate-pct",
            "21.0",
            "--state-rate-pct",
            "6.5",
            "--json",
            "--out",
            str(json_out_path),
        ],
        env,
    )
    assert p_json.returncode == 0, p_json.stderr + p_json.stdout
    obj = json.loads(p_json.stdout)
    assert json_out_path.is_file()
    assert json.loads(json_out_path.read_text(encoding="utf-8")) == obj
    assert obj["schema_version"] == "taxprov-1.0"
    assert obj["shop_name"] == "JSON Tax Corp"
    assert obj["tax_year"] == 2026
    assert obj["status"] == "ESTIMATED_PAYMENT_DUE"
    assert obj["m1_bridge_verified"] is True
    assert obj["provision_conservation_verified"] is True
    assert obj["etr_reconciliation_verified"] is True
    assert obj["quarterly_schedule_verified"] is True
    assert obj["journal_balanced"] is True
    assert obj["provision_summary"]["total_tax_provision_usd"] == 188_267.75
    assert obj["provision_summary"]["effective_tax_rate_pct"] == 22.15
    assert len(obj["taxprov_merkle_root"]) == 64

    # 3) Demo --markdown + --out
    md_out_path = tmp_path / "tax_provision_report.md"
    p_md_out = _run_cli(["tax-provision", "--demo", "--markdown", "--out", str(md_out_path)], env)
    assert p_md_out.returncode == 0, p_md_out.stderr + p_md_out.stdout
    assert md_out_path.is_file()
    assert "## Omni-One ASC 740 Corporate Tax Provision" in md_out_path.read_text(encoding="utf-8")

    p_md = _run_cli(["tax-provision", "--demo", "--markdown"], env)
    assert p_md.returncode == 0, p_md.stderr + p_md.stdout
    assert "## Omni-One ASC 740 Corporate Tax Provision" in p_md.stdout

    # 4) Custom --input JSON file
    custom_payload = demo_tax_provision_payload()
    custom_payload["shop_name"] = "File Tax Corp"
    custom_payload["tax_year"] = 2027
    custom_payload["pre_tax_book_income_usd"] = 600_000.0
    tp_json = tmp_path / "tax_provision_input.json"
    tp_json.write_text(json.dumps(custom_payload), encoding="utf-8")
    p_file = _run_cli(["tax-provision", "--input", str(tp_json), "--json"], env)
    assert p_file.returncode == 0, p_file.stderr + p_file.stdout
    fobj = json.loads(p_file.stdout)
    assert fobj["shop_name"] == "File Tax Corp"
    assert fobj["tax_year"] == 2027
    assert fobj["provision_summary"]["pre_tax_book_income_usd"] == 600_000.0
    assert fobj["m1_bridge_verified"] is True
    assert fobj["provision_conservation_verified"] is True
    assert fobj["etr_reconciliation_verified"] is True
    assert fobj["quarterly_schedule_verified"] is True
    assert fobj["journal_balanced"] is True

    # 5) Dynamic completion scripts include both v4.0 commands
    for sh in ("bash", "zsh", "fish"):
        p_comp = _run_cli(["completion", sh], env)
        assert p_comp.returncode == 0, p_comp.stderr + p_comp.stdout
        assert "tax-provision" in p_comp.stdout
        assert "board-pack" in p_comp.stdout

    # 6) Friendly exit 1 on errors
    assert _run_cli(["tax-provision", "--no-demo"], env).returncode == 1
    assert _run_cli(["tax-provision", "--demo", "--tax-year", "1800"], env).returncode == 1
    assert _run_cli(["tax-provision", "--demo", "--federal-rate-pct", "150"], env).returncode == 1
    assert _run_cli(["tax-provision", "--demo", "--state-rate-pct", "-5"], env).returncode == 1
    bad_json = tmp_path / "bad_tax.json"
    bad_json.write_text(json.dumps({"pre_tax_book_income_usd": "bad"}), encoding="utf-8")
    assert _run_cli(["tax-provision", "--input", str(bad_json)], env).returncode == 1
    assert _run_cli(["tax-provision", "--input", str(tmp_path / "missing.json")], env).returncode == 1


def test_cli_board_pack_demo_input_flags_html_markdown_json_out_and_errors(tmp_path: Path):
    """omni-one board-pack supports --demo, --input JSON, --company-name, --quarter, --prepared-for, --include-html/--no-html, --html-out, --markdown, --json, --out, facade parity & error exits."""
    import omni_one.cli as cli_facade
    import omni_one.cli_commands as cli_cmds
    from omni_one.packs.board_pack import (
        demo_board_pack_payload,
        verify_board_pack_merkle_chain,
    )

    assert cli_facade.board_pack_command is cli_cmds.board_pack_command
    env = _cli_env(tmp_path)

    # 1) Demo terminal output + --html-out
    html_out_path = tmp_path / "cli_board_pack.html"
    p_term = _run_cli(
        [
            "board-pack",
            "--demo",
            "--company-name",
            "CLI Board Holdings",
            "--quarter",
            "2026-Q4",
            "--html-out",
            str(html_out_path),
        ],
        env,
    )
    assert p_term.returncode == 0, p_term.stderr + p_term.stdout
    assert "OMNI-ONE 8-ENGINE BOARD PACK & MERKLE-OF-MERKLES GOVERNANCE" in p_term.stdout
    assert "CLI Board Holdings" in p_term.stdout
    assert "Grade: D (63/100)" in p_term.stdout
    assert html_out_path.is_file()
    html_text = html_out_path.read_text(encoding="utf-8")
    assert "default-src 'none'" in html_text
    assert "CLI Board Holdings" in html_text

    # 2) Demo --json with --company-name, --quarter, --prepared-for, --include-html, --out
    json_out_path = tmp_path / "board_pack_out.json"
    p_json = _run_cli(
        [
            "board-pack",
            "--demo",
            "--company-name",
            "JSON Board Corp",
            "--quarter",
            "2026-Q4",
            "--prepared-for",
            "Audit Committee",
            "--include-html",
            "--json",
            "--out",
            str(json_out_path),
        ],
        env,
    )
    assert p_json.returncode == 0, p_json.stderr + p_json.stdout
    obj = json.loads(p_json.stdout)
    assert json_out_path.is_file()
    assert json.loads(json_out_path.read_text(encoding="utf-8")) == obj
    assert obj["schema_version"] == "boardpack-1.0"
    assert obj["company_name"] == "JSON Board Corp"
    assert obj["quarter"] == "2026-Q4"
    assert obj["prepared_for"] == "Audit Committee"
    assert obj["pillar_count"] == 8
    assert obj["governance_score"] == 63
    assert obj["governance_grade"] == "D"
    assert obj["all_subengines_verified"] is True
    assert obj["merkle_chain_verified"] is True
    assert obj["governance_score_valid"] is True
    assert obj["strict_csp_html_verified"] is True
    assert len(obj["board_pack_merkle_root"]) == 64
    assert verify_board_pack_merkle_chain(obj)["verified"] is True

    # 3) --no-html omits rendered_html
    p_nohtml = _run_cli(["board-pack", "--demo", "--no-html", "--json"], env)
    assert p_nohtml.returncode == 0, p_nohtml.stderr + p_nohtml.stdout
    nh = json.loads(p_nohtml.stdout)
    assert nh["rendered_html"] == ""
    assert nh["merkle_chain_verified"] is True

    # 4) Demo --markdown + --out
    md_out_path = tmp_path / "board_pack_report.md"
    p_md_out = _run_cli(["board-pack", "--demo", "--markdown", "--out", str(md_out_path)], env)
    assert p_md_out.returncode == 0, p_md_out.stderr + p_md_out.stdout
    assert md_out_path.is_file()
    assert "## Omni-One Executive Board Pack" in md_out_path.read_text(encoding="utf-8")

    p_md = _run_cli(["board-pack", "--demo", "--markdown"], env)
    assert p_md.returncode == 0, p_md.stderr + p_md.stdout
    assert "## Omni-One Executive Board Pack" in p_md.stdout

    # 5) Custom --input JSON file
    custom_payload = demo_board_pack_payload()
    custom_payload["company_name"] = "File Board Corp"
    custom_payload["quarter"] = "2027-Q1"
    custom_payload["engine_inputs"]["treasury_sweep"]["accounts"] = [
        custom_payload["engine_inputs"]["treasury_sweep"]["accounts"][2]
    ]
    bp_json = tmp_path / "board_pack_input.json"
    bp_json.write_text(json.dumps(custom_payload), encoding="utf-8")
    p_file = _run_cli(["board-pack", "--input", str(bp_json), "--no-html", "--json"], env)
    assert p_file.returncode == 0, p_file.stderr + p_file.stdout
    fobj = json.loads(p_file.stdout)
    assert fobj["company_name"] == "File Board Corp"
    assert fobj["quarter"] == "2027-Q1"
    assert fobj["executive_kpis"]["treasury_total_cash_usd"] == 150_000.0
    assert fobj["all_subengines_verified"] is True
    assert fobj["merkle_chain_verified"] is True

    # 6) Friendly exit 1 on errors
    assert _run_cli(["board-pack", "--no-demo"], env).returncode == 1
    assert _run_cli(["board-pack", "--demo", "--quarter", "   "], env).returncode == 1
    bad_json = tmp_path / "bad_board.json"
    bad_json.write_text(json.dumps({"engine_inputs": {"bogus_engine": {}}}), encoding="utf-8")
    assert _run_cli(["board-pack", "--input", str(bad_json)], env).returncode == 1
    assert _run_cli(["board-pack", "--input", str(tmp_path / "missing.json")], env).returncode == 1


def test_cli_lease_accounting_demo_input_flags_markdown_json_out_and_errors(tmp_path: Path):
    """omni-one lease-accounting supports --demo, --input JSON, --shop-name, --as-of-period, --report-month-index, --markdown, --json, --out, completion, facade parity & error exits."""
    import omni_one.cli as cli_facade
    import omni_one.cli_commands as cli_cmds
    from omni_one.packs.lease_accounting import demo_lease_accounting_payload

    assert cli_facade.lease_accounting_command is cli_cmds.lease_accounting_command
    env = _cli_env(tmp_path)

    # 1) Demo terminal output
    p_term = _run_cli(["lease-accounting", "--demo", "--shop-name", "CLI Lease Corp"], env)
    assert p_term.returncode == 0, p_term.stderr + p_term.stdout
    assert "OMNI-ONE ASC 842 / IFRS 16 LEASE ACCOUNTING & FOOTNOTE AUDIT" in p_term.stdout
    assert "CLI Lease Corp" in p_term.stdout
    assert "ASC842_COMPLIANT" in p_term.stdout
    assert "VERIFIED" in p_term.stdout

    # 2) Demo --json with --shop-name, --as-of-period, --report-month-index, --out
    json_out_path = tmp_path / "lease_accounting_out.json"
    p_json = _run_cli(
        [
            "lease-accounting",
            "--demo",
            "--shop-name",
            "JSON Lease Corp",
            "--as-of-period",
            "2026-12",
            "--report-month-index",
            "1",
            "--json",
            "--out",
            str(json_out_path),
        ],
        env,
    )
    assert p_json.returncode == 0, p_json.stderr + p_json.stdout
    obj = json.loads(p_json.stdout)
    assert json_out_path.is_file()
    assert json.loads(json_out_path.read_text(encoding="utf-8")) == obj
    assert obj["schema_version"] == "lease842-1.0"
    assert obj["shop_name"] == "JSON Lease Corp"
    assert obj["as_of_period"] == "2026-12"
    assert obj["report_month_index"] == 1
    assert obj["status"] == "ASC842_COMPLIANT"
    assert obj["liability_conservation_verified"] is True
    assert obj["rou_conservation_verified"] is True
    assert obj["straight_line_verified"] is True
    assert obj["maturity_tieout_verified"] is True
    assert obj["liability_split_verified"] is True
    assert obj["journal_balanced"] is True
    assert obj["portfolio_summary"]["total_initial_lease_liability_usd"] == 673_584.19
    assert obj["portfolio_summary"]["total_initial_rou_asset_usd"] == 677_584.19
    assert len(obj["lease842_merkle_root"]) == 64

    # 3) Demo --markdown + --out
    md_out_path = tmp_path / "lease_accounting_report.md"
    p_md_out = _run_cli(["lease-accounting", "--demo", "--markdown", "--out", str(md_out_path)], env)
    assert p_md_out.returncode == 0, p_md_out.stderr + p_md_out.stdout
    assert md_out_path.is_file()
    assert "## Omni-One ASC 842 / IFRS 16 Lease Accounting" in md_out_path.read_text(encoding="utf-8")

    p_md = _run_cli(["lease-accounting", "--demo", "--markdown"], env)
    assert p_md.returncode == 0, p_md.stderr + p_md.stdout
    assert "## Omni-One ASC 842 / IFRS 16 Lease Accounting" in p_md.stdout

    # 4) Custom --input JSON file
    custom_payload = demo_lease_accounting_payload()
    custom_payload["shop_name"] = "File Lease Corp"
    custom_payload["as_of_period"] = "2027-03"
    custom_payload["leases"] = [custom_payload["leases"][2]]
    la_json = tmp_path / "lease_input.json"
    la_json.write_text(json.dumps(custom_payload), encoding="utf-8")
    p_file = _run_cli(["lease-accounting", "--input", str(la_json), "--report-month-index", "6", "--json"], env)
    assert p_file.returncode == 0, p_file.stderr + p_file.stdout
    fobj = json.loads(p_file.stdout)
    assert fobj["shop_name"] == "File Lease Corp"
    assert fobj["as_of_period"] == "2027-03"
    assert fobj["report_month_index"] == 6
    assert fobj["portfolio_summary"]["lease_count"] == 1
    assert fobj["liability_conservation_verified"] is True
    assert fobj["rou_conservation_verified"] is True
    assert fobj["journal_balanced"] is True

    # 5) Dynamic completion scripts include both v4.1 commands
    for sh in ("bash", "zsh", "fish"):
        p_comp = _run_cli(["completion", sh], env)
        assert p_comp.returncode == 0, p_comp.stderr + p_comp.stdout
        assert "lease-accounting" in p_comp.stdout
        assert "valuation" in p_comp.stdout

    # 6) Friendly exit 1 on errors
    assert _run_cli(["lease-accounting", "--no-demo"], env).returncode == 1
    assert _run_cli(["lease-accounting", "--demo", "--report-month-index", "0"], env).returncode == 1
    assert _run_cli(["lease-accounting", "--demo", "--report-month-index", "99"], env).returncode == 1
    bad_json = tmp_path / "bad_lease.json"
    bad_json.write_text(json.dumps({"leases": "not-a-list"}), encoding="utf-8")
    assert _run_cli(["lease-accounting", "--input", str(bad_json)], env).returncode == 1
    assert _run_cli(["lease-accounting", "--input", str(tmp_path / "missing.json")], env).returncode == 1


def test_cli_valuation_demo_input_flags_markdown_json_out_and_errors(tmp_path: Path):
    """omni-one valuation supports --demo, --input JSON, --company-name, --valuation-date, --wacc-pct, --terminal-growth-pct, --exit-multiple, --markdown, --json, --out, facade parity & error exits."""
    import omni_one.cli as cli_facade
    import omni_one.cli_commands as cli_cmds
    from omni_one.packs.valuation_engine import demo_valuation_payload

    assert cli_facade.valuation_command is cli_cmds.valuation_command
    env = _cli_env(tmp_path)

    # 1) Demo terminal output
    p_term = _run_cli(["valuation", "--demo", "--company-name", "CLI Val Holdings"], env)
    assert p_term.returncode == 0, p_term.stderr + p_term.stdout
    assert "OMNI-ONE 5-YEAR CAPM/WACC DCF & COMPS VALUATION ENGINE" in p_term.stdout
    assert "CLI Val Holdings" in p_term.stdout
    assert "TERMINAL_VALUE_HEAVY" in p_term.stdout
    assert "VERIFIED" in p_term.stdout

    # 2) Demo --json with --company-name, --valuation-date, --wacc-pct, --terminal-growth-pct, --exit-multiple, --out
    json_out_path = tmp_path / "valuation_out.json"
    p_json = _run_cli(
        [
            "valuation",
            "--demo",
            "--company-name",
            "JSON Val Corp",
            "--valuation-date",
            "2026-12-31",
            "--wacc-pct",
            "13.0",
            "--terminal-growth-pct",
            "2.5",
            "--exit-multiple",
            "8.5",
            "--json",
            "--out",
            str(json_out_path),
        ],
        env,
    )
    assert p_json.returncode == 0, p_json.stderr + p_json.stdout
    obj = json.loads(p_json.stdout)
    assert json_out_path.is_file()
    assert json.loads(json_out_path.read_text(encoding="utf-8")) == obj
    assert obj["schema_version"] == "valuation-1.0"
    assert obj["company_name"] == "JSON Val Corp"
    assert obj["valuation_date"] == "2026-12-31"
    assert obj["wacc_breakdown"]["wacc_override_applied"] is True
    assert obj["wacc_breakdown"]["wacc_pct"] == 13.0
    assert obj["dcf_summary"]["terminal_growth_pct"] == 2.5
    assert obj["dcf_summary"]["exit_ebitda_multiple"] == 8.5
    assert obj["ufcf_conservation_verified"] is True
    assert obj["dcf_conservation_verified"] is True
    assert obj["ev_bridge_verified"] is True
    assert obj["sensitivity_monotonicity_verified"] is True
    assert len(obj["valuation_merkle_root"]) == 64

    # 3) Demo --markdown + --out
    md_out_path = tmp_path / "valuation_report.md"
    p_md_out = _run_cli(["valuation", "--demo", "--markdown", "--out", str(md_out_path)], env)
    assert p_md_out.returncode == 0, p_md_out.stderr + p_md_out.stdout
    assert md_out_path.is_file()
    assert "## Omni-One M&A & Fundraising Valuation Report" in md_out_path.read_text(encoding="utf-8")

    p_md = _run_cli(["valuation", "--demo", "--markdown"], env)
    assert p_md.returncode == 0, p_md.stderr + p_md.stdout
    assert "## Omni-One M&A & Fundraising Valuation Report" in p_md.stdout

    # 4) Custom --input JSON file
    custom_payload = demo_valuation_payload()
    custom_payload["company_name"] = "File Val Corp"
    custom_payload["valuation_date"] = "2027-06-30"
    custom_payload["ev_bridge"]["total_debt_usd"] = 0.0
    vl_json = tmp_path / "valuation_input.json"
    vl_json.write_text(json.dumps(custom_payload), encoding="utf-8")
    p_file = _run_cli(["valuation", "--input", str(vl_json), "--json"], env)
    assert p_file.returncode == 0, p_file.stderr + p_file.stdout
    fobj = json.loads(p_file.stdout)
    assert fobj["company_name"] == "File Val Corp"
    assert fobj["valuation_date"] == "2027-06-30"
    assert fobj["dcf_summary"]["total_debt_usd"] == 0.0
    assert fobj["ufcf_conservation_verified"] is True
    assert fobj["dcf_conservation_verified"] is True
    assert fobj["ev_bridge_verified"] is True
    assert fobj["sensitivity_monotonicity_verified"] is True

    # 5) Friendly exit 1 on errors
    assert _run_cli(["valuation", "--no-demo"], env).returncode == 1
    assert _run_cli(["valuation", "--demo", "--valuation-date", "not-a-date"], env).returncode == 1
    assert _run_cli(["valuation", "--demo", "--wacc-pct", "2.0", "--terminal-growth-pct", "3.0"], env).returncode == 1
    assert _run_cli(["valuation", "--demo", "--exit-multiple", "-1.0"], env).returncode == 1
    bad_json = tmp_path / "bad_valuation.json"
    bad_json.write_text(json.dumps({"projections": "not-a-list"}), encoding="utf-8")
    assert _run_cli(["valuation", "--input", str(bad_json)], env).returncode == 1
    assert _run_cli(["valuation", "--input", str(tmp_path / "missing.json")], env).returncode == 1





