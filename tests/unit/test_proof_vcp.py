"""Unit tests for Verifiable Close Protocol (VCP v1) — core/proof.py."""
from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest

from omni_one.core.proof import (
    GENESIS_CHAIN,
    VCP_VERSION,
    build_close_proof,
    canonical_json,
    compute_close_digest,
    hash_leaf,
    hash_node,
    merkle_proof,
    merkle_root,
    prove_claim,
    verify_claim_disclosure,
    verify_close_bundle,
    verify_close_proof,
    verify_merkle_proof,
)
from omni_one.packs.seller_close import build_daily_close, write_close_bundle
from omni_one.packs.seller_os import build_seller_briefing, ingest_seller_folder, make_seller_demo_folder
from omni_one.packs.seller_scenarios import run_all_scenarios


def test_jcs_canonical_json_number_normalization():
    """RFC-8785 JCS normalization ensures whole floats hash identically across Python & JS."""
    assert canonical_json({"b": 274.0, "a": -0.0, "c": 16.71}) == '{"a":0,"b":274,"c":16.71}'
    assert canonical_json({"x": 100.0}) == canonical_json({"x": 100})
    assert canonical_json({"flag": True, "none": None}) == '{"flag":true,"none":null}'


def test_merkle_tree_domain_separation_and_odd_leaves():
    """RFC-6962 domain separation and odd-leaf Merkle inclusion proofs."""
    leaves = [hash_leaf(f"claim-{i}") for i in range(5)]
    root = merkle_root(leaves)
    assert len(root) == 64

    # Domain separation: hash_leaf != hash_node on raw bytes
    assert hash_leaf(bytes.fromhex(leaves[0]) + bytes.fromhex(leaves[1])) != hash_node(leaves[0], leaves[1])

    # Every leaf verifies against root; tampering any leaf or sibling breaks proof
    for idx, lf in enumerate(leaves):
        path = merkle_proof(leaves, idx)
        assert verify_merkle_proof(lf, path, root) is True
        assert verify_merkle_proof(hash_leaf("tampered"), path, root) is False
        if path:
            bad_path = [dict(step) for step in path]
            bad_path[0]["hash"] = "0" * 64
            assert verify_merkle_proof(lf, bad_path, root) is False

    # Empty & single-leaf edge cases
    assert len(merkle_root([])) == 64
    single = [hash_leaf("only")]
    assert merkle_root(single) == single[0]
    assert verify_merkle_proof(single[0], merkle_proof(single, 0), single[0]) is True


def test_selective_disclosure_claim_proof(tmp_path: Path):
    """Prove a single KPI (true_profit) against evidence_root without exposing customer DMs."""
    demo = make_seller_demo_folder(tmp_path / "shop", seed=42)
    evs, _ = ingest_seller_folder(demo)
    close = build_daily_close(evs, build_seller_briefing(evs), run_all_scenarios(evs), source_folder=demo)
    proof = build_close_proof(close, events=evs, source_folder=demo)

    disclosure = prove_claim(proof, "kpi:true_profit")
    assert disclosure["claim"]["value"] == 169.09
    assert "reply_queue" not in disclosure
    res = verify_claim_disclosure(disclosure)
    assert res["verified"] is True
    assert res["leaf_hash_ok"] is True
    assert res["merkle_inclusion_ok"] is True

    # Tamper the disclosed claim value by $1 -> must fail
    tampered = json.loads(json.dumps(disclosure))
    tampered["claim"]["value"] = 170.09
    bad = verify_claim_disclosure(tampered)
    assert bad["verified"] is False
    assert bad["leaf_hash_ok"] is False

    # Unknown claim raises KeyError
    with pytest.raises(KeyError):
        prove_claim(proof, "kpi:nonexistent_metric")


def _check_map(res: dict) -> dict[str, bool]:
    return {c["name"]: bool(c["ok"]) for c in res.get("checks", [])}


def test_full_bundle_verification_and_recompute_parity(tmp_path: Path):
    """write_close_bundle writes proof.json; verify_close_bundle verifies files, citations & recompute."""
    demo = make_seller_demo_folder(tmp_path / "shop", seed=42)
    out = tmp_path / "out"
    evs, _ = ingest_seller_folder(demo)
    close = build_daily_close(evs, build_seller_briefing(evs), run_all_scenarios(evs), source_folder=demo)
    paths = write_close_bundle(close, out, events=evs, source_folder=demo)

    assert "proof.json" in paths and Path(paths["proof.json"]).exists()
    assert "sku_pnl.csv" in paths and Path(paths["sku_pnl.csv"]).exists()

    res = verify_close_bundle(out, source_folder=demo, expected_prev_chain=GENESIS_CHAIN, recompute=True)
    cm = _check_map(res)
    assert res["verified"] is True, res
    assert res["vcp_version"] == VCP_VERSION
    assert cm["close_digest"] is True
    assert cm["evidence_merkle_root"] is True
    assert cm["inputs_merkle_root"] is True
    assert cm["chain_hash"] is True
    assert cm["source_files_unchanged"] is True
    assert cm["citations_grounded"] is True
    assert cm["deterministic_recomputation"] is True


def test_tamper_detection_all_vectors(tmp_path: Path):
    """Mutating close.json, raw CSV, citation line, or chain_prev must fail verification."""
    demo = make_seller_demo_folder(tmp_path / "shop", seed=42)
    out = tmp_path / "out"
    evs, _ = ingest_seller_folder(demo)
    close = build_daily_close(evs, build_seller_briefing(evs), run_all_scenarios(evs), source_folder=demo)
    write_close_bundle(close, out, events=evs, source_folder=demo)

    # 1. Tamper close.json true_profit by $0.01
    c_path = out / "close.json"
    orig_close_txt = c_path.read_text(encoding="utf-8")
    tampered_c = json.loads(orig_close_txt)
    tampered_c["kpis"]["true_profit"] = 169.10
    c_path.write_text(json.dumps(tampered_c), encoding="utf-8")
    r1 = verify_close_bundle(out, source_folder=demo)
    assert r1["verified"] is False
    assert _check_map(r1)["close_digest"] is False
    c_path.write_text(orig_close_txt, encoding="utf-8")

    # 2. Tamper one byte in raw shopify_orders.csv
    orders_csv = demo / "shopify_orders.csv"
    orig_csv = orders_csv.read_text(encoding="utf-8")
    orders_csv.write_text(orig_csv + "\n", encoding="utf-8")
    r2 = verify_close_bundle(out, source_folder=demo)
    assert r2["verified"] is False
    assert _check_map(r2)["source_files_unchanged"] is False
    orders_csv.write_text(orig_csv, encoding="utf-8")

    # 3. Wrong expected_prev_chain
    r3 = verify_close_bundle(out, source_folder=demo, expected_prev_chain="f" * 64)
    assert r3["verified"] is False
    assert _check_map(r3)["chain_continuity"] is False

    # 4. Out-of-range citation line in proof claims
    p_path = out / "proof.json"
    tampered_p = json.loads(p_path.read_text(encoding="utf-8"))
    for cl in tampered_p["claims"]:
        if cl.get("source_file") and cl.get("line"):
            cl["line"] = 99999
            break
    r4 = verify_close_proof(json.loads(orig_close_txt), tampered_p, source_folder=demo)
    assert r4["verified"] is False
    cm4 = _check_map(r4)
    assert cm4["evidence_merkle_root"] is False
    assert cm4["citations_grounded"] is False


def test_close_digest_ignores_volatile_fields(tmp_path: Path):
    """Re-running same data on a different date or with embedded proof keeps identical close_digest."""
    demo = make_seller_demo_folder(tmp_path / "shop", seed=42)
    evs, _ = ingest_seller_folder(demo)
    c1 = build_daily_close(evs, build_seller_briefing(evs), run_all_scenarios(evs), source_folder=demo)
    c2 = json.loads(json.dumps(c1))
    c2["date"] = "2099-01-01"
    c2["full_proof"] = {"extra": "ignored"}
    assert compute_close_digest(c1) == compute_close_digest(c2)


def test_python_to_accountant_js_offline_verifier_parity(tmp_path: Path):
    """Verify bit-for-bit SHA-256 parity between Python core/proof.py and web/accountant/app.js."""
    if not shutil.which("node"):
        pytest.skip("node not installed")
    demo = make_seller_demo_folder(tmp_path / "shop", seed=42)
    evs, _ = ingest_seller_folder(demo)
    close = build_daily_close(evs, build_seller_briefing(evs), run_all_scenarios(evs), source_folder=demo)
    proof = build_close_proof(close, events=evs, source_folder=demo)
    c_file = tmp_path / "close.json"
    p_file = tmp_path / "proof.json"
    c_file.write_text(json.dumps(close), encoding="utf-8")
    p_file.write_text(json.dumps(proof), encoding="utf-8")

    app_js = Path(__file__).resolve().parents[2] / "web" / "accountant" / "app.js"
    script = (
        f'const fs=require("fs");'
        f'const app=require({json.dumps(str(app_js))});'
        f'const c=JSON.parse(fs.readFileSync({json.dumps(str(c_file))},"utf8"));'
        f'const p=JSON.parse(fs.readFileSync({json.dumps(str(p_file))},"utf8"));'
        f'(async()=>{{'
        f'const ok=await app.verifyVcpOffline(p,c);'
        f'if(!ok.verified||!ok.checks.close_digest_ok||!ok.checks.evidence_root_ok||!ok.checks.inputs_root_ok||!ok.checks.chain_hash_ok)process.exit(1);'
        f'c.kpis.true_profit+=0.01;'
        f'const bad=await app.verifyVcpOffline(p,c);'
        f'if(bad.verified||bad.checks.close_digest_ok)process.exit(2);'
        f'}})();'
    )
    proc = subprocess.run(["node", "-e", script], capture_output=True, text=True, check=False)
    assert proc.returncode == 0, proc.stderr or proc.stdout
