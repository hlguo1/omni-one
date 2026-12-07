"""Unit tests for Self-Verifying CPA & SBA-Lender Audit Packet (audit_packet.py)."""
from __future__ import annotations

import ast
import base64
import copy
import json
import os
import subprocess
import sys
import time
import zipfile
from datetime import date
from pathlib import Path
from typing import Any

from omni_one.core.proof import (
    build_close_proof,
    canonical_json,
    compute_close_digest,
    hash_leaf,
    merkle_root,
    sha256_bytes,
)
from omni_one.packs.audit_packet import (
    PACKET_VERSION,
    build_audit_packet,
    build_audit_packet_zip_bytes,
    render_audit_packet_terminal,
    render_standalone_verifier_py,
    verify_audit_packet,
)
from omni_one.packs.seller_close import build_daily_close
from omni_one.packs.seller_os import (
    build_seller_briefing,
    ingest_seller_folder,
    make_seller_demo_folder,
)
from omni_one.packs.seller_scenarios import run_all_scenarios
from omni_one.packs.tax_cash_reserve import compute_tax_cash_reserve

_EXPECTED_CONTENT_FILES = [
    "VERIFY_README.txt",
    "certificate.html",
    "close.csv",
    "close.json",
    "disclosure_proof.json",
    "ledger/close.beancount",
    "ledger/journal.json",
    "ledger/qbo_journal.csv",
    "ledger/xero_journal.csv",
    "morning_brief.html",
    "proof.json",
    "verify.py",
]


def _make_demo_inputs(
    tmp_path: Path,
    *,
    shop: str = "Maya Craft Studio",
    date_str: str = "2026-10-10",
) -> tuple[dict[str, Any], dict[str, Any], dict[str, Any]]:
    demo_dir = make_seller_demo_folder(tmp_path / "shop_demo", seed=42)
    events, _ = ingest_seller_folder(demo_dir)
    close = build_daily_close(
        events,
        build_seller_briefing(events),
        run_all_scenarios(events),
        date_str=date_str,
        shop=shop,
        source_folder=demo_dir,
    )
    proof = build_close_proof(close, events=events, source_folder=demo_dir)
    tax = compute_tax_cash_reserve(
        close,
        sales_tax_rate_pct=8.25,
        income_tax_rate_pct=25.0,
        cash_on_hand_usd=500.0,
        today=date(2026, 10, 10),
    )
    return close, proof, tax


def _run_standalone_verifier(
    packet_dir: Path,
    *,
    as_json: bool = True,
    isolated: bool = True,
) -> subprocess.CompletedProcess[str]:
    cmd = [sys.executable]
    if isolated:
        cmd.append("-I")
    cmd.append(str(packet_dir / "verify.py"))
    if as_json:
        cmd.append("--json")
    clean_env = {"PATH": os.environ.get("PATH", ""), "PYTHONPATH": ""}
    return subprocess.run(
        cmd,
        env=clean_env,
        cwd=str(packet_dir),
        capture_output=True,
        text=True,
        check=False,
    )


def _rewrite_manifest_hashes_and_merkle(packet_dir: Path) -> None:
    """Simulate a sophisticated attacker who also recalculates manifest.json hashes & Merkle root."""
    manifest_path = packet_dir / "manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    updated_files = []
    for entry in manifest["files"]:
        rel = entry["path"]
        raw = (packet_dir / rel).read_bytes()
        updated_files.append(
            {
                "path": rel,
                "bytes": len(raw),
                "sha256": sha256_bytes(raw),
            }
        )
    updated_files.sort(key=lambda e: e["path"])
    manifest["files"] = updated_files
    manifest["packet_merkle_root"] = merkle_root(
        [hash_leaf(canonical_json(e)) for e in updated_files]
    )
    manifest_path.write_text(
        json.dumps(manifest, indent=2, sort_keys=True, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )


def test_build_audit_packet_folder_and_zip_contents(tmp_path: Path):
    close, proof, tax = _make_demo_inputs(tmp_path)
    out_dir = tmp_path / "audit_packet"
    zip_file = tmp_path / "audit_packet.zip"

    res = build_audit_packet(
        close,
        proof,
        tax_reserve=tax,
        out_dir=out_dir,
        write_zip=True,
        zip_path=zip_file,
    )

    assert res["packet_version"] == PACKET_VERSION
    assert res["shop"] == "Maya Craft Studio"
    assert res["date"] == "2026-10-10"
    assert res["disclosure_claim_id"] == "kpi:true_profit"
    assert res["file_count"] == len(_EXPECTED_CONTENT_FILES)
    assert res["deterministic"] is True
    assert res["offline"] is True
    assert res["free"] is True
    assert res["out_dir"] == str(out_dir)
    assert res["zip_path"] == str(zip_file)
    assert res["zip_sha256"] == sha256_bytes(zip_file.read_bytes())
    assert res["zip_size_bytes"] == zip_file.stat().st_size

    # Exact files present in folder
    for rel in [*_EXPECTED_CONTENT_FILES, "manifest.json"]:
        assert (out_dir / rel).is_file(), f"missing {rel}"

    manifest = json.loads((out_dir / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["packet_version"] == PACKET_VERSION
    assert [f["path"] for f in manifest["files"]] == sorted(_EXPECTED_CONTENT_FILES)
    assert manifest["vcp"]["close_digest"] == proof["close_digest"]
    assert manifest["vcp"]["evidence_root"] == proof["evidence_root"]
    assert manifest["vcp"]["inputs_root"] == proof["inputs_root"]
    assert manifest["vcp"]["chain_hash"] == proof["chain_hash"]
    assert manifest["ledger_summary"]["balanced"] is True
    assert manifest["ledger_summary"]["total_debits_cents"] == manifest["ledger_summary"]["total_credits_cents"]
    assert manifest["ledger_summary"]["entry_count"] == 10  # 6 operating + 4 tax vault

    # close.json accounting digest matches proof.json
    saved_close = json.loads((out_dir / "close.json").read_text(encoding="utf-8"))
    assert compute_close_digest(saved_close) == proof["close_digest"]

    # ZIP deterministic metadata: sorted entries, fixed timestamp, Unix permissions
    with zipfile.ZipFile(zip_file, "r") as zf:
        infos = zf.infolist()
        names = [i.filename for i in infos]
        assert names == sorted([*_EXPECTED_CONTENT_FILES, "manifest.json"])
        for info in infos:
            assert info.date_time == (2025, 1, 1, 0, 0, 0)
            perms = (info.external_attr >> 16) & 0o777
            expected_perms = 0o755 if info.filename == "verify.py" else 0o644
            assert perms == expected_perms

    # Both folder and ZIP pass library verification
    ver_dir = verify_audit_packet(out_dir)
    assert ver_dir["verified"] is True
    assert ver_dir["target_kind"] == "directory"
    assert ver_dir["packet_version"] == PACKET_VERSION
    assert ver_dir["packet_merkle_root"] == res["packet_merkle_root"]
    assert ver_dir["tampered_files"] == []
    assert ver_dir["missing_files"] == []
    assert ver_dir["unexpected_files"] == []
    assert all(c["ok"] for c in ver_dir["checks"])

    ver_zip = verify_audit_packet(zip_file)
    assert ver_zip["verified"] is True
    assert ver_zip["target_kind"] == "zip"
    assert ver_zip["packet_merkle_root"] == res["packet_merkle_root"]
    assert ver_zip["tampered_files"] == []
    assert ver_zip["missing_files"] == []
    assert all(c["ok"] for c in ver_zip["checks"])


def test_deterministic_reproducibility_folder_zip_and_memory_helper(tmp_path: Path):
    close, proof, tax = _make_demo_inputs(tmp_path)

    res1 = build_audit_packet(
        close,
        proof,
        tax_reserve=tax,
        out_dir=tmp_path / "run_1",
        write_zip=True,
        include_zip_b64=True,
    )
    # Pause slightly to prove wall-clock time never leaks into disclosure/brief/zip bytes
    time.sleep(0.02)
    res2 = build_audit_packet(
        close,
        proof,
        tax_reserve=tax,
        out_dir=tmp_path / "run_2",
        write_zip=True,
    )
    mem_zip_bytes, mem_meta = build_audit_packet_zip_bytes(close, proof, tax_reserve=tax)

    assert res1["packet_merkle_root"] == res2["packet_merkle_root"] == mem_meta["packet_merkle_root"]
    assert res1["manifest_sha256"] == res2["manifest_sha256"] == mem_meta["manifest_sha256"]
    assert res1["zip_sha256"] == res2["zip_sha256"] == mem_meta["zip_sha256"]

    zip1_bytes = Path(res1["zip_path"]).read_bytes()
    zip2_bytes = Path(res2["zip_path"]).read_bytes()
    assert zip1_bytes == zip2_bytes == mem_zip_bytes
    assert base64.b64decode(res1["zip_bytes_b64"]) == mem_zip_bytes


def test_standalone_verify_py_isolated_execution_and_stdlib_only(tmp_path: Path):
    close, proof, tax = _make_demo_inputs(tmp_path)
    out_dir = tmp_path / "isolated_packet"
    build_audit_packet(close, proof, tax_reserve=tax, out_dir=out_dir)

    verify_py_path = out_dir / "verify.py"
    src = verify_py_path.read_text(encoding="utf-8")
    assert src == render_standalone_verifier_py()

    # Zero omni_one dependency (and string never appears in standalone script)
    assert "omni_one" not in src

    # AST import audit: strictly Python stdlib only
    tree = ast.parse(src)
    imported_modules: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                imported_modules.add(alias.name.split(".")[0])
        elif isinstance(node, ast.ImportFrom) and node.module:
            imported_modules.add(node.module.split(".")[0])
    assert imported_modules <= {"__future__", "argparse", "hashlib", "json", "pathlib", "sys"}

    # Execute isolated (`python3 -I verify.py --json`) with empty PYTHONPATH
    proc_json = _run_standalone_verifier(out_dir, as_json=True, isolated=True)
    assert proc_json.returncode == 0, f"stderr={proc_json.stderr}\nstdout={proc_json.stdout}"
    payload = json.loads(proc_json.stdout)
    assert payload["verified"] is True
    assert payload["packet_version"] == PACKET_VERSION
    assert payload["tampered_files"] == []
    assert payload["missing_files"] == []
    assert payload["unexpected_files"] == []
    assert all(c["ok"] for c in payload["checks"])

    # Also test without -I and with clean env + human-readable mode
    proc_human = _run_standalone_verifier(out_dir, as_json=False, isolated=False)
    assert proc_human.returncode == 0
    assert "PASS" in proc_human.stdout
    assert "VERIFIED" in proc_human.stdout


def test_tamper_1_penny_in_qbo_journal_csv(tmp_path: Path):
    close, proof, tax = _make_demo_inputs(tmp_path)
    out_dir = tmp_path / "tamper_qbo"
    build_audit_packet(close, proof, tax_reserve=tax, out_dir=out_dir)

    qbo_path = out_dir / "ledger" / "qbo_journal.csv"
    orig = qbo_path.read_text(encoding="utf-8")
    assert "274.00" in orig
    qbo_path.write_text(orig.replace("274.00", "274.01", 1), encoding="utf-8")

    ver = verify_audit_packet(out_dir)
    assert ver["verified"] is False
    assert "ledger/qbo_journal.csv" in ver["tampered_files"]

    proc = _run_standalone_verifier(out_dir, as_json=True)
    assert proc.returncode == 1
    rep = json.loads(proc.stdout)
    assert rep["verified"] is False
    assert "ledger/qbo_journal.csv" in rep["tampered_files"]


def test_tamper_2_true_profit_in_close_json_even_with_rewritten_manifest(tmp_path: Path):
    close, proof, tax = _make_demo_inputs(tmp_path)
    out_dir = tmp_path / "tamper_close"
    build_audit_packet(close, proof, tax_reserve=tax, out_dir=out_dir)

    close_path = out_dir / "close.json"
    tampered_close = json.loads(close_path.read_text(encoding="utf-8"))
    tampered_close["kpis"]["true_profit"] = round(float(tampered_close["kpis"]["true_profit"]) + 1.0, 2)
    close_path.write_text(
        json.dumps(tampered_close, indent=2, sort_keys=True, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )

    # First check: raw tamper fails both manifest_files AND close_digest
    ver_raw = verify_audit_packet(out_dir)
    assert ver_raw["verified"] is False
    assert "close.json" in ver_raw["tampered_files"]
    failed_raw = {c["name"] for c in ver_raw["checks"] if not c["ok"]}
    assert "close_digest" in failed_raw

    proc_raw = _run_standalone_verifier(out_dir, as_json=True)
    assert proc_raw.returncode == 1
    assert json.loads(proc_raw.stdout)["verified"] is False

    # Second check: even if attacker rewrites manifest.json SHA-256 + packet_merkle_root,
    # close_digest mismatch STILL catches the $1 profit forgery!
    _rewrite_manifest_hashes_and_merkle(out_dir)

    ver_rewritten = verify_audit_packet(out_dir)
    assert ver_rewritten["verified"] is False
    failed_rewritten = {c["name"] for c in ver_rewritten["checks"] if not c["ok"]}
    assert "close_digest" in failed_rewritten

    proc_rewritten = _run_standalone_verifier(out_dir, as_json=True)
    assert proc_rewritten.returncode == 1
    rep = json.loads(proc_rewritten.stdout)
    assert rep["verified"] is False
    assert "close_digest" in {c["name"] for c in rep["checks"] if not c["ok"]}


def test_tamper_3_disclosure_proof_claim_value(tmp_path: Path):
    close, proof, tax = _make_demo_inputs(tmp_path)
    out_dir = tmp_path / "tamper_disclosure"
    build_audit_packet(close, proof, tax_reserve=tax, out_dir=out_dir)

    disc_path = out_dir / "disclosure_proof.json"
    disc = json.loads(disc_path.read_text(encoding="utf-8"))
    disc["claim"]["value"] = round(float(disc["claim"]["value"]) + 1.0, 2)
    disc_path.write_text(
        json.dumps(disc, indent=2, sort_keys=True, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )

    # Raw tamper caught
    ver = verify_audit_packet(out_dir)
    assert ver["verified"] is False
    assert "disclosure_proof.json" in ver["tampered_files"]
    assert "disclosure_merkle_proof" in {c["name"] for c in ver["checks"] if not c["ok"]}

    proc = _run_standalone_verifier(out_dir, as_json=True)
    assert proc.returncode == 1
    assert json.loads(proc.stdout)["verified"] is False

    # Even if manifest hashes are forged, Merkle inclusion proof still fails
    _rewrite_manifest_hashes_and_merkle(out_dir)
    ver2 = verify_audit_packet(out_dir)
    assert ver2["verified"] is False
    assert "disclosure_merkle_proof" in {c["name"] for c in ver2["checks"] if not c["ok"]}

    proc2 = _run_standalone_verifier(out_dir, as_json=True)
    assert proc2.returncode == 1
    rep2 = json.loads(proc2.stdout)
    assert rep2["verified"] is False
    assert "disclosure_merkle_proof" in {c["name"] for c in rep2["checks"] if not c["ok"]}


def test_tamper_4_journal_debit_cents_imbalance(tmp_path: Path):
    close, proof, tax = _make_demo_inputs(tmp_path)
    out_dir = tmp_path / "tamper_ledger"
    build_audit_packet(close, proof, tax_reserve=tax, out_dir=out_dir)

    journal_path = out_dir / "ledger" / "journal.json"
    journal = json.loads(journal_path.read_text(encoding="utf-8"))
    # Tamper first debit entry by +100 cents while keeping `balanced: true`
    for entry in journal["entries"]:
        if entry["debit_cents"] > 0:
            entry["debit_cents"] += 100
            entry["debit_usd"] = round(entry["debit_cents"] / 100.0, 2)
            break
    journal["balanced"] = True
    journal_path.write_text(
        json.dumps(journal, indent=2, sort_keys=True, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )

    ver = verify_audit_packet(out_dir)
    assert ver["verified"] is False
    assert "ledger/journal.json" in ver["tampered_files"]
    assert "ledger_double_entry_balance" in {c["name"] for c in ver["checks"] if not c["ok"]}

    proc = _run_standalone_verifier(out_dir, as_json=True)
    assert proc.returncode == 1
    assert json.loads(proc.stdout)["verified"] is False

    # Even with forged manifest hashes, double-entry recomputation catches imbalance
    _rewrite_manifest_hashes_and_merkle(out_dir)
    ver2 = verify_audit_packet(out_dir)
    assert ver2["verified"] is False
    assert "ledger_double_entry_balance" in {c["name"] for c in ver2["checks"] if not c["ok"]}

    proc2 = _run_standalone_verifier(out_dir, as_json=True)
    assert proc2.returncode == 1
    rep2 = json.loads(proc2.stdout)
    assert rep2["verified"] is False
    assert "ledger_double_entry_balance" in {c["name"] for c in rep2["checks"] if not c["ok"]}


def test_tamper_5_deleted_certificate_html(tmp_path: Path):
    close, proof, tax = _make_demo_inputs(tmp_path)
    out_dir = tmp_path / "tamper_delete"
    build_audit_packet(close, proof, tax_reserve=tax, out_dir=out_dir)

    (out_dir / "certificate.html").unlink()

    ver = verify_audit_packet(out_dir)
    assert ver["verified"] is False
    assert "certificate.html" in ver["missing_files"]

    proc = _run_standalone_verifier(out_dir, as_json=True)
    assert proc.returncode == 1
    rep = json.loads(proc.stdout)
    assert rep["verified"] is False
    assert "certificate.html" in rep["missing_files"]


def test_tamper_unexpected_extra_file_detected(tmp_path: Path):
    close, proof, tax = _make_demo_inputs(tmp_path)
    out_dir = tmp_path / "tamper_extra"
    build_audit_packet(close, proof, tax_reserve=tax, out_dir=out_dir)

    (out_dir / "injected_invoice.txt").write_text("forged $9999", encoding="utf-8")

    ver = verify_audit_packet(out_dir)
    assert ver["verified"] is False
    assert "injected_invoice.txt" in ver["unexpected_files"]

    proc = _run_standalone_verifier(out_dir, as_json=True)
    assert proc.returncode == 1
    rep = json.loads(proc.stdout)
    assert rep["verified"] is False
    assert "injected_invoice.txt" in rep["unexpected_files"]


def test_pure_sidecar_never_mutates_inputs(tmp_path: Path):
    close, proof, tax = _make_demo_inputs(tmp_path)
    # Attach a large `full_proof` key to verify close.json excludes it without mutating `close`
    close["full_proof"] = copy.deepcopy(proof)

    close_before = copy.deepcopy(close)
    proof_before = copy.deepcopy(proof)
    tax_before = copy.deepcopy(tax)

    out_dir = tmp_path / "non_mutating"
    build_audit_packet(
        close,
        proof,
        tax_reserve=tax,
        shop="Override Shop Display",
        out_dir=out_dir,
        write_zip=True,
    )
    build_audit_packet_zip_bytes(close, proof, tax_reserve=tax)

    assert close == close_before
    assert proof == proof_before
    assert tax == tax_before

    saved_close = json.loads((out_dir / "close.json").read_text(encoding="utf-8"))
    assert "full_proof" not in saved_close
    assert verify_audit_packet(out_dir)["verified"] is True


def test_disclosure_claim_fallback_and_no_tax_reserve(tmp_path: Path):
    close, proof, _ = _make_demo_inputs(tmp_path)
    out_dir = tmp_path / "fallback_packet"

    res = build_audit_packet(
        close,
        proof,
        tax_reserve=None,
        disclosure_claim_id="kpi:nonexistent_metric",
        out_dir=out_dir,
        write_zip=True,
    )

    first_claim_id = proof["claims"][0]["claim_id"]
    assert res["disclosure_claim_id"] == first_claim_id
    assert res["ledger_summary"]["balanced"] is True
    assert res["ledger_summary"]["entry_count"] == 6  # operating entries only

    assert verify_audit_packet(out_dir)["verified"] is True
    assert verify_audit_packet(Path(res["zip_path"]))["verified"] is True
    assert _run_standalone_verifier(out_dir, as_json=True).returncode == 0


def test_zip_tamper_and_zip_slip_guard(tmp_path: Path):
    close, proof, tax = _make_demo_inputs(tmp_path)
    zip_path = tmp_path / "valid.zip"
    build_audit_packet(close, proof, tax_reserve=tax, zip_path=zip_path)
    assert verify_audit_packet(zip_path)["verified"] is True

    # Tamper 1 entry inside a ZIP archive
    tampered_zip = tmp_path / "tampered.zip"
    with zipfile.ZipFile(zip_path, "r") as zin, zipfile.ZipFile(tampered_zip, "w") as zout:
        for info in zin.infolist():
            data = zin.read(info)
            if info.filename == "ledger/qbo_journal.csv":
                data = data.replace(b"274.00", b"274.01", 1)
            zout.writestr(info, data)

    ver_tampered = verify_audit_packet(tampered_zip)
    assert ver_tampered["verified"] is False
    assert "ledger/qbo_journal.csv" in ver_tampered["tampered_files"]

    # Zip-slip archive MUST be rejected safely without extracting
    evil_zip = tmp_path / "zip_slip.zip"
    with zipfile.ZipFile(evil_zip, "w") as zf:
        zf.writestr("../escape.txt", "pwned")
        zf.writestr("manifest.json", "{}")

    ver_evil = verify_audit_packet(evil_zip)
    assert ver_evil["verified"] is False
    assert any(c["name"] == "zip_path_safety" and not c["ok"] for c in ver_evil["checks"])
    assert not (tmp_path / "escape.txt").exists()


def test_terminal_renderer_and_invalid_targets(tmp_path: Path):
    close, proof, tax = _make_demo_inputs(tmp_path)
    out_dir = tmp_path / "term_packet"
    built = build_audit_packet(close, proof, tax_reserve=tax, out_dir=out_dir, write_zip=True)

    term_build = render_audit_packet_terminal(built)
    assert "OMNI-ONE SELF-VERIFYING AUDIT PACKET" in term_build
    assert "Maya Craft Studio" in term_build
    assert built["packet_merkle_root"] in term_build
    assert "python3 verify.py" in term_build

    verified = verify_audit_packet(out_dir)
    term_verify = render_audit_packet_terminal(verified)
    assert "OMNI-ONE AUDIT PACKET VERIFICATION" in term_verify
    assert "PASS" in term_verify
    assert "[PASS]" in term_verify

    # Missing path & unsupported file return clean failure dicts
    missing_res = verify_audit_packet(tmp_path / "does_not_exist")
    assert missing_res["verified"] is False
    assert missing_res["target_kind"] == "missing"

    txt_file = tmp_path / "plain.txt"
    txt_file.write_text("hello", encoding="utf-8")
    invalid_res = verify_audit_packet(txt_file)
    assert invalid_res["verified"] is False
    assert invalid_res["target_kind"] == "invalid"


def test_unzip_and_run_standalone_verifier_and_in_memory_modes(tmp_path: Path):
    close, proof, tax = _make_demo_inputs(tmp_path)

    # Pure in-memory build (no disk writes)
    mem_only = build_audit_packet(close, proof, tax_reserve=tax)
    assert mem_only["out_dir"] is None
    assert mem_only["zip_path"] is None
    assert mem_only["zip_sha256"] is None
    assert mem_only["file_count"] == len(_EXPECTED_CONTENT_FILES)

    # Write ZIP only (no out_dir), then unzip and execute extracted verify.py with --dir from another cwd
    zip_only_path = tmp_path / "ship_to_cpa.zip"
    built = build_audit_packet(close, proof, tax_reserve=tax, zip_path=zip_only_path)
    assert built["out_dir"] is None
    assert built["zip_path"] == str(zip_only_path)
    assert built["packet_merkle_root"] == mem_only["packet_merkle_root"]

    unzipped_dir = tmp_path / "cpa_unzipped"
    with zipfile.ZipFile(zip_only_path, "r") as zf:
        zf.extractall(unzipped_dir)

    proc = subprocess.run(
        [sys.executable, "-I", str(unzipped_dir / "verify.py"), "--dir", str(unzipped_dir), "--json"],
        env={"PATH": os.environ.get("PATH", ""), "PYTHONPATH": ""},
        cwd=str(tmp_path),
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0, f"stderr={proc.stderr}\nstdout={proc.stdout}"
    rep = json.loads(proc.stdout)
    assert rep["verified"] is True
    assert rep["packet_merkle_root"] == built["packet_merkle_root"]

