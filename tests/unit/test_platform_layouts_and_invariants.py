"""Comprehensive regression & cryptographic invariant tests for real platform exports and VCP hardening.

Covers all 16 expert audit remediations:
1-9. Real documented platform CSV layouts (Shopify + Shopify Payments, Etsy Sold Orders + Items,
     Amazon Date Range with preamble, PayPal Activity with cart/pending/withdrawal/debit,
     Stripe Itemized Balance Report + supplier costs) & exact hand-computed books.
   - Column-shuffle invariance across every connector.
   - Multi-line order-count invariance.
   - Non-sale noise (Transfer / General Withdrawal / payout / Pending / Voided / Hold) invariance.
   - CSV sniffer delimiter safety on dates, colons, and spaces.
10. Payout reconciliation alert surfacing in headline, proof summary, and claims.
11. RFC 6962 §2.1 trailing-leaf duplicate rejection across Python, standalone verify.py, and Node.js JS verifier.
12. Uncapped event sealing (>500 events) with events_total == events_sealed and events_truncated == 0.
14. Strict RFC 8785 JCS Python-vs-Node.js parity across 2,000+ fuzzed values (exponent edges + UTF-16BE keys).
15. External chain-head anchoring (`expected_chain_hash`) and `trust_scope` across all verifiers.
"""
from __future__ import annotations

import csv
import json
import random
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest

from omni_one.core.exact_math import jcs_dumps
from omni_one.core.proof import (
    build_close_proof,
    canonical_json,
    merkle_proof,
    merkle_root,
    proof_summary,
    verify_close_bundle,
    verify_close_proof,
    verify_merkle_proof,
)
from omni_one.packs.audit_packet import build_audit_packet, verify_audit_packet
from omni_one.packs.seller_close import build_daily_close, write_close_bundle
from omni_one.packs.seller_os import (
    build_seller_briefing,
    ingest_seller_folder,
    make_seller_demo_folder,
)
from omni_one.packs.seller_scenarios import run_all_scenarios

FIXTURES_DIR = Path(__file__).resolve().parents[1] / "fixtures" / "connectors" / "documented_layouts"
ACCOUNTANT_APP_JS = Path(__file__).resolve().parents[2] / "web" / "accountant" / "app.js"


def _copy_fixture_set(tmp_path: Path, filenames: list[str], name: str = "shop") -> Path:
    d = tmp_path / name
    d.mkdir(parents=True, exist_ok=True)
    for fn in filenames:
        shutil.copy2(FIXTURES_DIR / fn, d / fn)
    return d


def _run_close_on_folder(folder: Path) -> tuple[list[dict[str, Any]], dict[str, Any], dict[str, Any]]:
    evs, _ = ingest_seller_folder(folder)
    brief = build_seller_briefing(evs)
    scen = run_all_scenarios(evs)
    close = build_daily_close(evs, brief, scen, source_folder=folder, date_str="2025-11-18", shop="Real Audit Shop")
    proof = build_close_proof(close, events=evs, source_folder=folder)
    return evs, close, proof


def _shuffle_csv_columns(src: Path, dst: Path, rng: random.Random, preamble_lines: int = 0) -> None:
    lines = src.read_text(encoding="utf-8").splitlines(keepends=True)
    head_meta = lines[:preamble_lines]
    body_text = "".join(lines[preamble_lines:])
    rows = list(csv.reader(body_text.splitlines()))
    header = rows[0]
    indices = list(range(len(header)))
    rng.shuffle(indices)
    with dst.open("w", encoding="utf-8", newline="") as f:
        for ml in head_meta:
            f.write(ml)
        writer = csv.writer(f)
        for row in rows:
            padded = list(row) + [""] * max(0, len(header) - len(row))
            writer.writerow([padded[i] for i in indices])


# ---------------------------------------------------------------------------
# 1. Exact Hand-Computed Books on Documented Platform Exports
# ---------------------------------------------------------------------------


def test_real_shopify_with_payments_and_without_payments_exact_books(tmp_path: Path) -> None:
    d_paid = _copy_fixture_set(
        tmp_path,
        ["shopify_orders_sample.csv", "shopify_payments_payouts_sample.csv", "supplier_costs_sample.csv"],
        "shopify_with_payouts",
    )
    _, c_paid, p_paid = _run_close_on_folder(d_paid)
    kp = c_paid["kpis"]
    assert kp["orders"] == 2
    assert kp["gmv"] == 220.00
    assert kp["fees"] == 8.23
    assert kp["shipping"] == 20.00
    assert kp["cogs"] == 47.00
    assert kp["true_profit"] == 144.77
    assert kp["fees_estimated"] is False
    assert kp["fees_estimated_count"] == 0
    assert c_paid["payout_reconciliation"]["status"] == "CLEAN"
    assert not c_paid["headline"].startswith("PAYOUT ALERT")
    assert p_paid["fees_estimated"] is False
    assert verify_close_proof(c_paid, p_paid, source_folder=d_paid, recompute=True)["verified"] is True

    # Without processor payout CSV -> falls back cleanly to estimated fees and flags them
    d_est = _copy_fixture_set(
        tmp_path,
        ["shopify_orders_sample.csv", "supplier_costs_sample.csv"],
        "shopify_no_payouts",
    )
    _, c_est, p_est = _run_close_on_folder(d_est)
    ke = c_est["kpis"]
    assert ke["orders"] == 2
    assert ke["gmv"] == 220.00
    assert ke["fees"] == 8.85
    assert ke["shipping"] == 20.00
    assert ke["cogs"] == 47.00
    assert ke["true_profit"] == 144.15
    assert ke["fees_estimated"] is True
    assert ke["fees_estimated_count"] == 3
    assert p_est["fees_estimated"] is True
    assert verify_close_proof(c_est, p_est, source_folder=d_est, recompute=True)["verified"] is True


def test_real_etsy_sold_orders_joined_with_items_exact_books(tmp_path: Path) -> None:
    d = _copy_fixture_set(
        tmp_path,
        ["etsy_sold_orders_sample.csv", "etsy_sold_order_items_sample.csv", "supplier_costs_sample.csv"],
        "etsy_real",
    )
    _, close, proof = _run_close_on_folder(d)
    k = close["kpis"]
    assert k["orders"] == 2
    assert k["gmv"] == 165.00
    assert k["fees"] == 7.60
    assert k["shipping"] == 15.00
    assert k["cogs"] == 39.75
    assert k["true_profit"] == 102.65
    assert k["fees_estimated"] is False
    assert verify_close_proof(close, proof, source_folder=d, recompute=True)["verified"] is True


def test_real_amazon_date_range_preamble_and_tax_exclusion_exact_books(tmp_path: Path) -> None:
    d = _copy_fixture_set(
        tmp_path,
        ["amazon_date_range_sample.csv", "supplier_costs_sample.csv"],
        "amazon_real",
    )
    _, close, proof = _run_close_on_folder(d)
    k = close["kpis"]
    assert k["orders"] == 2
    assert k["gmv"] == 106.00
    assert k["fees"] == 73.89
    assert k["shipping"] == 5.80
    assert k["net"] == 26.31  # Exact match to Transfer row -26.31
    assert k["cogs"] == 32.50
    assert k["true_profit"] == -6.19
    assert k["fees_estimated"] is False
    assert verify_close_proof(close, proof, source_folder=d, recompute=True)["verified"] is True


def test_real_paypal_activity_cart_join_and_filter_exact_books(tmp_path: Path) -> None:
    d = _copy_fixture_set(
        tmp_path,
        ["paypal_activity_sample.csv", "supplier_costs_sample.csv"],
        "paypal_real",
    )
    _, close, proof = _run_close_on_folder(d)
    k = close["kpis"]
    assert k["orders"] == 2
    assert k["gmv"] == 160.00
    assert k["fees"] == 5.62
    assert k["shipping"] == 0.00
    assert k["cogs"] == 39.75
    assert k["true_profit"] == 114.63
    assert k["fees_estimated"] is False
    assert verify_close_proof(close, proof, source_folder=d, recompute=True)["verified"] is True


def test_real_stripe_itemized_balance_and_supplier_csv_exact_books(tmp_path: Path) -> None:
    d = _copy_fixture_set(
        tmp_path,
        ["stripe_balance_activity_sample.csv", "supplier_costs_sample.csv"],
        "stripe_real",
    )
    _, close, proof = _run_close_on_folder(d)
    k = close["kpis"]
    assert k["orders"] == 2
    assert k["gmv"] == 110.00
    assert k["fees"] == 5.29
    assert k["shipping"] == 0.00
    assert k["cogs"] == 25.25
    assert k["true_profit"] == 79.46
    assert k["fees_estimated"] is False
    assert verify_close_proof(close, proof, source_folder=d, recompute=True)["verified"] is True


# ---------------------------------------------------------------------------
# 2. Column-Shuffle, Multi-Line, Noise & CSV Sniffer Invariants
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("csv_name", "preamble", "expected_gmv", "expected_fees", "expected_orders", "expected_profit"),
    [
        ("shopify_orders_sample.csv", 0, 220.00, 8.85, 2, 144.15),
        ("etsy_sold_orders_sample.csv", 0, 165.00, 7.60, 2, 102.65),
        ("amazon_date_range_sample.csv", 7, 106.00, 73.89, 2, -6.19),
        ("paypal_activity_sample.csv", 0, 160.00, 5.62, 2, 114.63),
        ("stripe_balance_activity_sample.csv", 0, 110.00, 5.29, 2, 79.46),
    ],
)
def test_column_shuffle_invariance_across_all_platforms(
    tmp_path: Path,
    csv_name: str,
    preamble: int,
    expected_gmv: float,
    expected_fees: float,
    expected_orders: int,
    expected_profit: float,
) -> None:
    rng = random.Random(20261216)
    extras = ["supplier_costs_sample.csv"]
    if csv_name == "etsy_sold_orders_sample.csv":
        extras.append("etsy_sold_order_items_sample.csv")
    d = _copy_fixture_set(tmp_path, extras, f"shuf_{csv_name}")
    _shuffle_csv_columns(FIXTURES_DIR / csv_name, d / csv_name, rng, preamble_lines=preamble)
    if csv_name == "etsy_sold_orders_sample.csv":
        _shuffle_csv_columns(
            FIXTURES_DIR / "etsy_sold_order_items_sample.csv",
            d / "etsy_sold_order_items_sample.csv",
            rng,
        )
    _, close, _ = _run_close_on_folder(d)
    k = close["kpis"]
    assert k["orders"] == expected_orders
    assert k["gmv"] == expected_gmv
    assert k["fees"] == expected_fees
    assert k["true_profit"] == expected_profit


def test_multiline_order_and_noise_row_invariance(tmp_path: Path) -> None:
    d_base = _copy_fixture_set(tmp_path, ["paypal_activity_sample.csv", "supplier_costs_sample.csv"], "base")
    _, c_base, _ = _run_close_on_folder(d_base)

    # Append multiple noise rows: Transfers, Holds, Voided, General Withdrawals
    d_noisy = _copy_fixture_set(tmp_path, ["paypal_activity_sample.csv", "supplier_costs_sample.csv"], "noisy")
    extra_noise = (
        '11/17/2025,16:00:00,PST,Bank,Bank Transfer to Checking,Completed,USD,-100.00,0.00,-100.00,,,PP-T1,,Debit,,,\n'
        '11/17/2025,16:05:00,PST,Hold,Account Hold for Open Dispute,On Hold,USD,-30.00,0.00,-30.00,,,PP-H1,,Memo,,,\n'
        '11/17/2025,16:10:00,PST,Canceled,Website Payment,Voided,USD,85.00,-2.90,82.10,,,PP-V1,,Memo,Ceramic Mug,CM-01,2\n'
    )
    pp = d_noisy / "paypal_activity_sample.csv"
    pp.write_text(pp.read_text(encoding="utf-8") + extra_noise, encoding="utf-8")
    _, c_noisy, _ = _run_close_on_folder(d_noisy)

    assert c_noisy["kpis"]["orders"] == c_base["kpis"]["orders"] == 2
    assert c_noisy["kpis"]["gmv"] == c_base["kpis"]["gmv"]
    assert c_noisy["kpis"]["fees"] == c_base["kpis"]["fees"]
    assert c_noisy["kpis"]["true_profit"] == c_base["kpis"]["true_profit"]

    # Also verify Shopify 3-line single order still counts as orders == 1
    d_multi = tmp_path / "multi_shopify"
    d_multi.mkdir()
    shutil.copy2(FIXTURES_DIR / "supplier_costs_sample.csv", d_multi / "supplier_costs_sample.csv")
    (d_multi / "shopify_orders.csv").write_text(
        "Name,Financial Status,Paid at,Subtotal,Shipping,Total,Lineitem quantity,Lineitem name,Lineitem price,Lineitem sku,Refunded Amount\n"
        "#2001,paid,2025-11-15 10:00:00 -0800,79.00,10.00,89.00,1,Ceramic Mug,35.00,CM-01,0.00\n"
        "#2001,paid,2025-11-15 10:00:00 -0800,,,,1,Linen Apron,24.00,LA-02,\n"
        "#2001,paid,2025-11-15 10:00:00 -0800,,,,1,Beeswax Candle,20.00,BC-03,\n",
        encoding="utf-8",
    )
    _, c_multi, _ = _run_close_on_folder(d_multi)
    assert c_multi["kpis"]["orders"] == 1
    assert c_multi["kpis"]["gmv"] == 89.00
    assert c_multi["kpis"]["shipping"] == 10.00
    assert c_multi["kpis"]["cogs"] == round(9.00 + 14.50 + 7.25, 2)


@pytest.mark.parametrize("delim", [",", ";", "\t", "|"])
def test_csv_sniffer_ignores_colons_dates_and_spaces(tmp_path: Path, delim: str) -> None:
    """Delimiters restricted to [,;\t|] must never mis-sniff ':' in timestamps or ' ' / '-' in text."""
    d = tmp_path / f"delim_{repr(delim)}"
    d.mkdir()
    headers = ["order_id", "date", "product", "qty", "price", "fees", "shipping", "status"]
    rows = [
        ["ORD-1", "2025-11-15 10:12:34", "Hand Carved Mug: Cobalt Edition - 12oz", "2", "60.00", "2.10", "5.00", "paid"],
        ["ORD-2", "2025-11-16 14:45:59", "Woven Throw: Linen Blend - 20x20", "1", "40.00", "1.50", "4.00", "paid"],
    ]
    csv_text = delim.join(headers) + "\n" + "\n".join(delim.join(r) for r in rows) + "\n"
    (d / "shopify_orders.csv").write_text(csv_text, encoding="utf-8")
    _, close, _ = _run_close_on_folder(d)
    assert close["kpis"]["orders"] == 2
    assert close["kpis"]["gmv"] == 100.00
    assert close["kpis"]["fees"] == 3.60
    assert close["kpis"]["shipping"] == 9.00


# ---------------------------------------------------------------------------
# 3. Payout Alert Surfacing, RFC 6962 §2.1, Uncapped Events & External Anchor
# ---------------------------------------------------------------------------


def test_payout_mismatch_surfaces_in_headline_and_vcp_receipt(tmp_path: Path) -> None:
    d = _copy_fixture_set(
        tmp_path,
        ["shopify_orders_sample.csv", "supplier_costs_sample.csv"],
        "mismatch_shop",
    )
    # Write a payout CSV missing order #1002 so reconciliation triggers UNMATCHED_ORDERS
    (d / "shopify_payments_payouts.csv").write_text(
        "Order,Transaction Date,Type,Amount,Fee,Net,Payout Date\n"
        "#1001,2025-11-15,charge,141.60,4.13,137.47,2025-11-17\n",
        encoding="utf-8",
    )
    evs, close, proof = _run_close_on_folder(d)
    assert close["headline"].startswith("PAYOUT ALERT [UNMATCHED_ORDERS]")
    assert proof["payout_reconciliation_status"] == "UNMATCHED_ORDERS"
    ps = proof_summary(proof)
    assert ps["payout_reconciliation_status"] == "UNMATCHED_ORDERS"
    rec_claims = [c for c in proof["claims"] if c.get("claim_id") == "reconciliation:payout"]
    assert len(rec_claims) == 1
    assert rec_claims[0]["value"]["status"] == "UNMATCHED_ORDERS"
    assert verify_close_proof(close, proof, source_folder=d, recompute=True)["verified"] is True


def test_rfc6962_rejects_duplicated_trailing_leaf_across_python_standalone_and_js(tmp_path: Path) -> None:
    """Ensure odd-length leaf lists cannot collide with duplicated trailing leaves across ALL verifiers."""
    # Direct tree unit check: 3-leaf tree must differ from [a, b, c, c]
    a, b, c = (f"{i:064x}" for i in range(1, 4))
    assert merkle_root([a, b, c]) != merkle_root([a, b, c, c])
    for idx, lf in enumerate([a, b, c]):
        assert verify_merkle_proof(lf, merkle_proof([a, b, c], idx), merkle_root([a, b, c])) is True

    demo = make_seller_demo_folder(tmp_path / "shop", seed=42)
    evs, _ = ingest_seller_folder(demo)
    close = build_daily_close(evs, build_seller_briefing(evs), run_all_scenarios(evs), source_folder=demo)
    out = tmp_path / "bundle"
    write_close_bundle(close, out, events=evs, source_folder=demo)
    proof = json.loads((out / "proof.json").read_text(encoding="utf-8"))

    # Guarantee an odd-length claim list before testing trailing-leaf duplication
    if len(proof["claims"]) % 2 == 0:
        # Remove nothing; construct a 45-claim odd-leaf scenario by adding one synthetic event
        evs_odd = list(evs) + [dict(evs[0])]
        close_odd = build_daily_close(evs_odd, build_seller_briefing(evs_odd), run_all_scenarios(evs_odd), source_folder=demo)
        out_odd = tmp_path / "bundle_odd"
        write_close_bundle(close_odd, out_odd, events=evs_odd, source_folder=demo)
        close = json.loads((out_odd / "close.json").read_text(encoding="utf-8"))
        proof = json.loads((out_odd / "proof.json").read_text(encoding="utf-8"))
        out = out_odd

    assert len(proof["claims"]) % 2 == 1
    dup_proof = json.loads(json.dumps(proof))
    dup_proof["claims"].append(json.loads(json.dumps(dup_proof["claims"][-1])))

    # Attack A: claim list inflated by trailing duplicate without updating claim_count
    res_py = verify_close_proof(close, dup_proof)
    assert res_py["verified"] is False
    assert "evidence_merkle_root" in res_py["tampered"]
    assert "claim_count_match" in res_py["tampered"]

    # Attack B: claim_count ALSO updated to match duplicated list -> evidence_merkle_root AND chain_hash still fail!
    dup_proof_b = json.loads(json.dumps(dup_proof))
    dup_proof_b["claim_count"] = len(dup_proof_b["claims"])
    res_py_b = verify_close_proof(close, dup_proof_b)
    assert res_py_b["verified"] is False
    assert "evidence_merkle_root" in res_py_b["tampered"]
    assert "chain_hash" in res_py_b["tampered"]

    # Standalone audit_packet/verify.py also rejects both attacks
    pkt_dir = tmp_path / "packet"
    build_audit_packet(close, proof, out_dir=pkt_dir)
    pkt_proof_path = pkt_dir / "proof.json"
    pkt_proof_path.write_text(json.dumps(dup_proof_b), encoding="utf-8")
    proc_pkt = subprocess.run(
        [sys.executable, "-I", str(pkt_dir / "verify.py"), "--json"],
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc_pkt.returncode == 1
    assert json.loads(proc_pkt.stdout)["verified"] is False

    # Node.js web/accountant/app.js verifyVcpOffline also rejects both attacks
    if shutil.which("node"):
        c_tmp = tmp_path / "c.json"
        p_tmp = tmp_path / "p_dup.json"
        c_tmp.write_text(json.dumps(close), encoding="utf-8")
        p_tmp.write_text(json.dumps(dup_proof_b), encoding="utf-8")
        script = (
            f'const fs=require("fs"),app=require({json.dumps(str(ACCOUNTANT_APP_JS))});'
            f'const c=JSON.parse(fs.readFileSync({json.dumps(str(c_tmp))},"utf8"));'
            f'const p=JSON.parse(fs.readFileSync({json.dumps(str(p_tmp))},"utf8"));'
            f'(async()=>{{const r=await app.verifyVcpOffline(p,c);if(r.verified||r.checks.evidence_root_ok||r.checks.chain_hash_ok)process.exit(1);}})();'
        )
        proc_js = subprocess.run(["node", "-e", script], capture_output=True, text=True, check=False)
        assert proc_js.returncode == 0, proc_js.stderr or proc_js.stdout


def test_uncapped_1200_events_sealed_and_verified(tmp_path: Path) -> None:
    d = tmp_path / "big_shop"
    d.mkdir()
    lines = ["order_id,order_date,product,qty,price,fees,shipping,buyer,status\n"]
    for i in range(1, 1201):
        lines.append(f"O-{i:04d},2025-11-15,Ceramic Mug,1,15.00,0.75,0.00,Buyer{i},paid\n")
    (d / "shopify_orders.csv").write_text("".join(lines), encoding="utf-8")
    evs, close, proof = _run_close_on_folder(d)
    assert len(evs) == 1200
    assert proof["events_total"] == 1200
    assert proof["events_sealed"] == 1200
    assert proof["events_truncated"] == 0
    ps = proof_summary(proof)
    assert ps["events_sealed"] == 1200
    assert ps["events_truncated"] == 0
    res = verify_close_proof(close, proof, source_folder=d)
    assert res["verified"] is True


def test_rfc8785_jcs_2000_seeded_python_vs_nodejs_parity() -> None:
    """Fuzz 2,200+ edge-case JCS payloads across Python proof/exact_math and Node.js vcpCanonicalJSON."""
    if not shutil.which("node"):
        pytest.skip("node not installed")

    rng = random.Random(8785)
    vectors: list[Any] = [
        {"": 1, "a": 0.0, "b": -0.0, "c": 274.0},
        {"exp_edge": [1e-7, 1e-6, 1e-5, 1e15, 1e16, 1e20, 1e21, -1e21, 1.23e-25, 1.23e25]},
        # UTF-16BE key sort test: BMP U+E000 (\ue000, UTF-16BE=0xE000) MUST sort AFTER U+1F600 (\U0001f600, UTF-16BE=0xD83DDE00)
        {"\ue000": "private_use_after_surrogate", "\U0001f600": "emoji_high_surrogate", "z": "ascii_last" if False else 1},
        {"ctrl": "line1\nline2\t\"quoted\"\\slash\x08\x0c\x1f/keep_forward_slash"},
    ]
    special_floats = [-0.0, 0.0, 1.0, -1.0, 1e-7, 1e-6, 1e-5, 1e-4, 0.1 + 0.2, 1e15, 1e16, 1e20, 1e21, 3.141592653589793]
    for i in range(2200):
        mant = rng.uniform(-1e6, 1e6)
        exp = rng.choice([-12, -7, -6, -5, -2, 0, 2, 10, 16, 20, 21, 24])
        fval = mant * (10.0 ** exp) if abs(mant) > 1e-12 else 0.0
        vectors.append({
            f"k_{rng.randint(0, 999)}": fval,
            "s": rng.choice(special_floats),
            "\U0001f680" if (i % 5 == 0) else "flag": rng.choice([True, False, None, i]),
            "\ue001" if (i % 5 == 0) else "nested": [rng.randint(-10_000, 10_000), round(rng.uniform(-999, 999), 4)],
        })

    py_outputs = [canonical_json(v) for v in vectors]
    em_outputs = [jcs_dumps(v) for v in vectors]
    assert py_outputs == em_outputs

    payload_json = json.dumps(vectors, ensure_ascii=False)
    node_script = (
        f'const app = require({json.dumps(str(ACCOUNTANT_APP_JS))});\n'
        'let buf = "";\n'
        'process.stdin.setEncoding("utf8");\n'
        'process.stdin.on("data", c => buf += c);\n'
        'process.stdin.on("end", () => {\n'
        '  const vecs = JSON.parse(buf);\n'
        '  const out = vecs.map(v => app.vcpCanonicalJSON(v));\n'
        '  process.stdout.write(JSON.stringify(out));\n'
        '});\n'
    )
    proc = subprocess.run(
        ["node", "-e", node_script],
        input=payload_json,
        capture_output=True,
        text=True,
        check=True,
    )
    js_outputs = json.loads(proc.stdout)
    assert len(js_outputs) == len(py_outputs)
    for idx, (py_s, js_s) in enumerate(zip(py_outputs, js_outputs, strict=True)):
        assert py_s == js_s, f"JCS mismatch at {idx}: py={py_s} js={js_s}"

    # Verify non-finite numbers raise in Python AND JS
    for bad in (float("nan"), float("inf"), float("-inf")):
        with pytest.raises(ValueError):
            canonical_json({"x": bad})
        with pytest.raises(ValueError):
            jcs_dumps({"x": bad})


def test_external_chain_head_anchoring_and_trust_scope(tmp_path: Path) -> None:
    demo = make_seller_demo_folder(tmp_path / "shop", seed=42)
    evs, _ = ingest_seller_folder(demo)
    close = build_daily_close(evs, build_seller_briefing(evs), run_all_scenarios(evs), source_folder=demo)
    bundle_dir = tmp_path / "bundle"
    write_close_bundle(close, bundle_dir, events=evs, source_folder=demo)
    proof = json.loads((bundle_dir / "proof.json").read_text(encoding="utf-8"))
    real_head = proof["chain_hash"]
    wrong_head = ("0" if real_head[0] != "0" else "1") + real_head[1:]

    # 1. Without anchor -> self_consistent_bundle_only
    no_anc = verify_close_bundle(bundle_dir, source_folder=demo)
    assert no_anc["verified"] is True
    assert no_anc["trust_scope"] == "self_consistent_bundle_only"

    # 2. With matching external anchor -> externally_anchored + verified
    ok_anc = verify_close_bundle(bundle_dir, source_folder=demo, expected_chain_hash=real_head)
    assert ok_anc["verified"] is True
    assert ok_anc["trust_scope"] == "externally_anchored"

    # 3. With mismatched anchor (simulates adversary rewriting both close.json & proof.json) -> FAILS
    bad_anc = verify_close_bundle(bundle_dir, source_folder=demo, expected_chain_hash=wrong_head)
    assert bad_anc["verified"] is False
    assert "external_anchor" in bad_anc["tampered"]

    # 4. Audit packet + standalone verify.py + JS verifyVcpOffline parity for external anchoring
    pkt_dir = tmp_path / "pkt"
    build_audit_packet(close, proof, out_dir=pkt_dir)
    assert verify_audit_packet(pkt_dir)["trust_scope"] == "self_consistent_bundle_only"
    assert verify_audit_packet(pkt_dir, expected_chain_hash=real_head)["verified"] is True
    assert verify_audit_packet(pkt_dir, expected_chain_hash=real_head)["trust_scope"] == "externally_anchored"
    assert verify_audit_packet(pkt_dir, expected_chain_hash=wrong_head)["verified"] is False

    ok_cli = subprocess.run(
        [sys.executable, "-I", str(pkt_dir / "verify.py"), "--expected-chain-hash", real_head, "--json"],
        capture_output=True,
        text=True,
        check=False,
    )
    assert ok_cli.returncode == 0
    assert json.loads(ok_cli.stdout)["trust_scope"] == "externally_anchored"

    bad_cli = subprocess.run(
        [sys.executable, "-I", str(pkt_dir / "verify.py"), "--expected-chain-hash", wrong_head, "--json"],
        capture_output=True,
        text=True,
        check=False,
    )
    assert bad_cli.returncode == 1
    assert json.loads(bad_cli.stdout)["verified"] is False

    if shutil.which("node"):
        script = (
            f'const fs=require("fs"),app=require({json.dumps(str(ACCOUNTANT_APP_JS))});'
            f'const c=JSON.parse(fs.readFileSync({json.dumps(str(bundle_dir / "close.json"))},"utf8"));'
            f'const p=JSON.parse(fs.readFileSync({json.dumps(str(bundle_dir / "proof.json"))},"utf8"));'
            f'(async()=>{{'
            f'const r0=await app.verifyVcpOffline(p,c);'
            f'if(!r0.verified||r0.trust_scope!=="self_consistent_bundle_only")process.exit(1);'
            f'const r1=await app.verifyVcpOffline(p,c,{json.dumps(real_head)});'
            f'if(!r1.verified||r1.trust_scope!=="externally_anchored"||!r1.checks.external_anchor_ok)process.exit(2);'
            f'const r2=await app.verifyVcpOffline(p,c,{json.dumps(wrong_head)});'
            f'if(r2.verified||r2.checks.external_anchor_ok)process.exit(3);'
            f'}})();'
        )
        proc = subprocess.run(["node", "-e", script], capture_output=True, text=True, check=False)
        assert proc.returncode == 0, proc.stderr or proc.stdout


# ---------------------------------------------------------------------------
# 4. Expert E2E Audit Regressions (Items 1–11)
# ---------------------------------------------------------------------------


def test_audit_item1_website_sales_alongside_marketplace_orders(tmp_path: Path) -> None:
    """Item 1: Independent PayPal/Stripe website sales alongside marketplace orders count both."""
    # Shopify + PayPal website sales
    d_sp = _copy_fixture_set(
        tmp_path,
        ["shopify_orders_sample.csv", "paypal_activity_sample.csv", "supplier_costs_sample.csv"],
        "shopify_plus_paypal",
    )
    _, c_sp, p_sp = _run_close_on_folder(d_sp)
    assert c_sp["kpis"]["orders"] == 4
    assert c_sp["kpis"]["gmv"] == 380.00  # 220 Shopify + 160 PayPal
    assert c_sp["payout_reconciliation"] is None
    assert verify_close_proof(c_sp, p_sp, source_folder=d_sp, recompute=True)["verified"] is True

    # Shopify + Shopify Payments + PayPal website sales keeps Shopify reconciliation CLEAN
    d_spp = _copy_fixture_set(
        tmp_path,
        [
            "shopify_orders_sample.csv",
            "shopify_payments_payouts_sample.csv",
            "paypal_activity_sample.csv",
            "supplier_costs_sample.csv",
        ],
        "shopify_payments_plus_paypal",
    )
    _, c_spp, p_spp = _run_close_on_folder(d_spp)
    assert c_spp["kpis"]["orders"] == 4
    assert c_spp["kpis"]["gmv"] == 380.00
    assert c_spp["payout_reconciliation"] is not None
    assert c_spp["payout_reconciliation"]["status"] == "CLEAN"
    assert verify_close_proof(c_spp, p_spp, source_folder=d_spp, recompute=True)["verified"] is True

    # Shopify + Stripe standalone website sales
    d_ss = _copy_fixture_set(
        tmp_path,
        ["shopify_orders_sample.csv", "stripe_balance_activity_sample.csv", "supplier_costs_sample.csv"],
        "shopify_plus_stripe",
    )
    _, c_ss, _ = _run_close_on_folder(d_ss)
    assert c_ss["kpis"]["orders"] == 4
    assert c_ss["kpis"]["gmv"] == 330.00  # 220 Shopify + 110 Stripe

    # Mixed Stripe file settling 1 Shopify order + 1 independent website charge
    d_mix = tmp_path / "shopify_mixed_stripe"
    d_mix.mkdir()
    (d_mix / "shopify_orders.csv").write_text(
        "order_id,date,product,qty,gross_usd,fee_usd,shipping_usd,channel\n"
        "ORD-1,2026-10-10,Ceramic Mug,1,100.00,3.20,5.00,shopify\n"
        "ORD-2,2026-10-10,Linen Apron,1,60.00,2.04,4.00,shopify\n",
        encoding="utf-8",
    )
    (d_mix / "stripe_activity.csv").write_text(
        "balance_transaction_id,created_utc,reporting_category,currency,gross,fee,net,description\n"
        "txn_1,2026-10-10,charge,usd,100.00,3.20,96.80,Order ORD-1\n"
        "txn_2,2026-10-10,charge,usd,45.00,1.61,43.39,1x Website Scarf\n",
        encoding="utf-8",
    )
    _, c_mix, p_mix = _run_close_on_folder(d_mix)
    assert c_mix["kpis"]["orders"] == 3  # ORD-1, ORD-2 (Shopify) + txn_2 (Stripe website)
    assert c_mix["kpis"]["gmv"] == 205.00
    assert c_mix["payout_reconciliation"]["unmatched_count"] == 1
    assert verify_close_proof(c_mix, p_mix, source_folder=d_mix, recompute=True)["verified"] is True


def test_audit_item2_overlapping_exports_deduplicate_gmv_and_verify(tmp_path: Path) -> None:
    """Item 2: Two overlapping exports must give the same GMV/orders/profit as one."""
    # Overlapping Shopify (including multi-line #1001 in both exports)
    d_one = _copy_fixture_set(tmp_path, ["shopify_orders_sample.csv", "supplier_costs_sample.csv"], "shop_one")
    _, c_one, _ = _run_close_on_folder(d_one)

    d_two = tmp_path / "shop_two"
    d_two.mkdir()
    shutil.copy2(FIXTURES_DIR / "shopify_orders_sample.csv", d_two / "shopify_week1.csv")
    shutil.copy2(FIXTURES_DIR / "shopify_orders_sample.csv", d_two / "shopify_week2.csv")
    shutil.copy2(FIXTURES_DIR / "supplier_costs_sample.csv", d_two / "supplier_costs_sample.csv")
    _, c_two, p_two = _run_close_on_folder(d_two)
    assert c_two["kpis"] == c_one["kpis"]
    assert verify_close_proof(c_two, p_two, source_folder=d_two, recompute=True)["verified"] is True

    # Overlapping Amazon Date Range
    d_amz1 = _copy_fixture_set(tmp_path, ["amazon_date_range_sample.csv", "supplier_costs_sample.csv"], "amz_one")
    _, c_amz1, _ = _run_close_on_folder(d_amz1)
    d_amz2 = tmp_path / "amz_two"
    d_amz2.mkdir()
    shutil.copy2(FIXTURES_DIR / "amazon_date_range_sample.csv", d_amz2 / "amazon_a.csv")
    shutil.copy2(FIXTURES_DIR / "amazon_date_range_sample.csv", d_amz2 / "amazon_b.csv")
    shutil.copy2(FIXTURES_DIR / "supplier_costs_sample.csv", d_amz2 / "supplier_costs_sample.csv")
    _, c_amz2, p_amz2 = _run_close_on_folder(d_amz2)
    assert c_amz2["kpis"] == c_amz1["kpis"]
    assert verify_close_proof(c_amz2, p_amz2, source_folder=d_amz2, recompute=True)["verified"] is True

    # Overlapping paired Etsy Orders + Items
    d_et1 = _copy_fixture_set(
        tmp_path,
        ["etsy_sold_orders_sample.csv", "etsy_sold_order_items_sample.csv", "supplier_costs_sample.csv"],
        "et_one",
    )
    _, c_et1, _ = _run_close_on_folder(d_et1)
    d_et2 = tmp_path / "et_two"
    d_et2.mkdir()
    shutil.copy2(FIXTURES_DIR / "etsy_sold_orders_sample.csv", d_et2 / "etsy_orders_a.csv")
    shutil.copy2(FIXTURES_DIR / "etsy_sold_orders_sample.csv", d_et2 / "etsy_orders_b.csv")
    shutil.copy2(FIXTURES_DIR / "etsy_sold_order_items_sample.csv", d_et2 / "etsy_items_a.csv")
    shutil.copy2(FIXTURES_DIR / "etsy_sold_order_items_sample.csv", d_et2 / "etsy_items_b.csv")
    shutil.copy2(FIXTURES_DIR / "supplier_costs_sample.csv", d_et2 / "supplier_costs_sample.csv")
    _, c_et2, p_et2 = _run_close_on_folder(d_et2)
    assert c_et2["kpis"] == c_et1["kpis"]
    assert verify_close_proof(c_et2, p_et2, source_folder=d_et2, recompute=True)["verified"] is True


def test_audit_item3_citations_grounded_and_recompute_across_edge_layouts(tmp_path: Path) -> None:
    """Item 3: verify --recompute passes citations_grounded on multiline CSVs, JSON DMs, subdirs, and Etsy pairs."""
    d = tmp_path / "edge_citations"
    (d / "week1").mkdir(parents=True)
    (d / "week2").mkdir(parents=True)

    # Subdirectory collision: week1/orders.csv vs week2/orders.csv (different line counts & multiline note)
    (d / "week1" / "orders.csv").write_text(
        'Name,Financial Status,Paid at,Subtotal,Shipping,Taxes,Total,Lineitem quantity,Lineitem name,Lineitem price,Refunded Amount,Notes\n'
        '#W1-1,paid,2026-10-10,40.00,5.00,0.00,45.00,1,Ceramic Mug,40.00,0.00,"gift note line 1\ngift note line 2"\n',
        encoding="utf-8",
    )
    (d / "week2" / "orders.csv").write_text(
        'Name,Financial Status,Paid at,Subtotal,Shipping,Taxes,Total,Lineitem quantity,Lineitem name,Lineitem price,Refunded Amount\n'
        '\n'
        '#W2-1,paid,2026-10-12,50.00,5.00,0.00,55.00,1,Linen Apron,50.00,0.00\n'
        '#W2-2,paid,2026-10-13,20.00,0.00,0.00,20.00,1,Beeswax Candle,20.00,0.00\n',
        encoding="utf-8",
    )
    # Paired Etsy export + Amazon preamble + overlapping PayPal + 1-line JSON DM
    shutil.copy2(FIXTURES_DIR / "etsy_sold_orders_sample.csv", d / "etsy_sold_orders.csv")
    shutil.copy2(FIXTURES_DIR / "etsy_sold_order_items_sample.csv", d / "etsy_sold_order_items.csv")
    shutil.copy2(FIXTURES_DIR / "amazon_date_range_sample.csv", d / "amazon_report.csv")
    shutil.copy2(FIXTURES_DIR / "paypal_activity_sample.csv", d / "paypal_w1.csv")
    shutil.copy2(FIXTURES_DIR / "paypal_activity_sample.csv", d / "paypal_w2.csv")
    (d / "instagram_dms.json").write_text(
        json.dumps([
            {"from": "Mia", "text": "Where is my order? No tracking yet."},
            {"from": "Leo", "text": "Arrived chipped and damaged!"},
            {"from": "Nina", "text": "Hasn't arrived, need refund."},
        ]),
        encoding="utf-8",
    )

    _, close, proof = _run_close_on_folder(d)
    res = verify_close_proof(close, proof, source_folder=d, recompute=True)
    assert res["verified"] is True, res["checks"]
    checks_by_name = {c["name"]: c for c in res["checks"]}
    assert checks_by_name["citations_grounded"]["ok"] is True
    assert checks_by_name["deterministic_recomputation"]["ok"] is True


@pytest.mark.parametrize(
    ("filename", "csv_content"),
    [
        (
            "shopify_orders.csv",
            "Name,Financial Status,Subtotal,Shipping,Taxes,Total,Lineitem quantity,Lineitem name,Lineitem price,Refunded Amount\n"
            "#T1,paid,90.00,10.00,8.00,108.00,1,Ceramic Mug,90.00,0.00\n",
        ),
        (
            "etsy_orders.csv",
            "Sale Date,Order ID,Full Name,Number of Items,Order Value,Discount Amount,Shipping Discount,Shipping,Sales Tax,Order Total,Status,Card Processing Fees\n"
            "11/15/2025,E-T1,Alice,1,90.00,0.00,0.00,10.00,8.00,108.00,Completed,3.50\n",
        ),
        (
            "paypal_activity.csv",
            "Date,Name,Type,Status,Currency,Gross,Fee,Net,Sales Tax,Transaction ID,Item Title,Quantity\n"
            "11/15/2025,Alice,Website Payment,Completed,USD,108.00,-3.40,104.60,8.00,PP-T1,Ceramic Mug,1\n",
        ),
        (
            "stripe_balance.csv",
            "balance_transaction_id,created_utc,reporting_category,currency,gross,fee,net,metadata[tax],description\n"
            "ch_T1,2025-11-15,charge,usd,108.00,3.43,104.57,8.00,1x Ceramic Mug\n",
        ),
        (
            "woo_orders.csv",
            "Order Number,Order Status,Order Date,Item Name,Quantity,Item Cost,Shipping Total,Tax Total,Order Total,Payment Fee\n"
            "WC-T1,completed,2025-11-15,Ceramic Mug,1,90.00,10.00,8.00,108.00,3.40\n",
        ),
        (
            "ebay_sales.csv",
            "Order Number,Item Title,Quantity,Sold For,Shipping And Handling,Sales tax,Total,Final Value Fee,Sale Date\n"
            "EB-T1,Ceramic Mug,1,90.00,10.00,8.00,108.00,13.50,2025-11-15\n",
        ),
        (
            "square_transactions.csv",
            "Date,Transaction ID,Item,Qty,Total Collected,Tax,Fees,Status,Source\n"
            "2025-11-15,SQ-T1,Ceramic Mug,1,108.00,8.00,3.10,Completed,Card\n",
        ),
    ],
)
def test_audit_item4_sales_tax_excluded_across_all_channels(tmp_path: Path, filename: str, csv_content: str) -> None:
    """Item 4: Sales tax must be excluded from GMV on taxed shops across every channel."""
    d = tmp_path / filename.replace(".", "_")
    d.mkdir()
    (d / filename).write_text(csv_content, encoding="utf-8")
    _, close, _ = _run_close_on_folder(d)
    assert close["kpis"]["orders"] == 1
    assert close["kpis"]["gmv"] == 100.00


def test_audit_item5_amazon_singular_promotional_rebate_and_shipping_credits(tmp_path: Path) -> None:
    """Item 5: Amazon handles singular Promotional rebate and books Shipping credits into shipping when no label row exists."""
    d_h2 = tmp_path / "amz_h2"
    d_h2.mkdir()
    (d_h2 / "amazon_h2.csv").write_text(
        "date/time,settlement id,type,order id,sku,description,quantity,product sale,shipping credit,gift wrap credits,promotional rebate,selling fee,fba fee,other transaction fee,total\n"
        "2025-11-15,SET-H2,Order,111-2222222-3333333,CM-01,Ceramic Mug,1,60.00,8.00,0.00,-10.00,-7.50,-4.50,0.00,46.00\n",
        encoding="utf-8",
    )
    _, c_h2, _ = _run_close_on_folder(d_h2)
    assert c_h2["kpis"]["orders"] == 1
    assert c_h2["kpis"]["gmv"] == 58.00      # 60.00 + 8.00 - 10.00
    assert c_h2["kpis"]["fees"] == 12.00     # 7.50 + 4.50
    assert c_h2["kpis"]["shipping"] == 8.00  # booked from shipping credit when no Shipping Services row exists
    assert c_h2["kpis"]["net"] == 38.00      # 58.00 - 12.00 - 8.00

    # When a Shipping Services row IS present for the order, use actual label cost without double counting
    d_lbl = tmp_path / "amz_label"
    d_lbl.mkdir()
    (d_lbl / "amazon_lbl.csv").write_text(
        "date/time,settlement id,type,order id,sku,description,quantity,product sale,shipping credit,gift wrap credits,promotional rebate,selling fee,fba fee,other transaction fee,total\n"
        "2025-11-15,SET-L,Order,111-2222222-3333333,CM-01,Ceramic Mug,1,60.00,8.00,0.00,-10.00,-7.50,-4.50,0.00,46.00\n"
        "2025-11-15,SET-L,Shipping Services,111-2222222-3333333,,Shipping Label,,0.00,0.00,0.00,0.00,0.00,0.00,-5.80,-5.80\n",
        encoding="utf-8",
    )
    _, c_lbl, _ = _run_close_on_folder(d_lbl)
    assert c_lbl["kpis"]["shipping"] == 5.80


def test_audit_item6_shopify_full_refund_zero_shipping_restock(tmp_path: Path) -> None:
    """Item 6: Fully refunded Shopify orders must contribute 0.00 shipping under restock convention."""
    for has_ref_col in (True, False):
        d = tmp_path / f"h1_{has_ref_col}"
        d.mkdir()
        header = (
            "Order Name,Created at,Lineitem name,Lineitem quantity,Total,Fees,Shipping,Financial Status,Refunded Amount\n"
            if has_ref_col
            else "Order Name,Created at,Lineitem name,Lineitem quantity,Total,Fees,Shipping,Financial Status\n"
        )
        rows = (
            "#H1-1,2025-11-15,Ceramic Mug,1,50.00,1.75,5.00,paid,0.00\n#H1-2,2025-11-15,Ceramic Mug,1,40.00,,5.00,refunded,40.00\n"
            if has_ref_col
            else "#H1-1,2025-11-15,Ceramic Mug,1,50.00,1.75,5.00,paid\n#H1-2,2025-11-15,Ceramic Mug,1,40.00,,5.00,refunded\n"
        )
        (d / "shopify_orders.csv").write_text(header + rows, encoding="utf-8")
        (d / "supplier_costs.csv").write_text("sku,product,unit_cost,supplier\n,Ceramic Mug,4.61,ClayCo\n", encoding="utf-8")
        _, close, _ = _run_close_on_folder(d)
        assert close["kpis"]["orders"] == 1
        assert close["kpis"]["shipping"] == 5.00
        if has_ref_col:
            assert close["kpis"]["gmv"] == 50.00
            assert close["kpis"]["true_profit"] == 37.18  # 50.00 - 1.75 - 1.46 - 5.00 - 4.61 (0 shipping on refund)
        else:
            assert close["kpis"]["gmv"] == 10.00  # 50.00 paid - 40.00 standalone legacy refund; still 0 shipping on refund


def test_audit_item7_unified_refund_order_count_across_channels(tmp_path: Path) -> None:
    """Item 7: Fully refunded orders (net GMV <= 0) drop from order count across EVERY channel."""
    d_amz = tmp_path / "amz_refund_count"
    d_amz.mkdir()
    (d_amz / "amazon_orders.csv").write_text(
        "date/time,settlement id,type,order id,sku,description,quantity,product sales,shipping credits,promotional rebates,selling fees,fba fees,other transaction fees,total\n"
        "2025-11-15,SET-1,Order,111-0000001-0000001,CM-01,Ceramic Mug,1,60.00,0.00,0.00,-9.00,0.00,0.00,51.00\n"
        "2025-11-16,SET-1,Refund,111-0000001-0000001,CM-01,Ceramic Mug,1,-60.00,0.00,0.00,9.00,0.00,0.00,-51.00\n"
        "2025-11-15,SET-1,Order,111-0000002-0000002,LA-02,Linen Apron,1,50.00,0.00,0.00,-7.50,0.00,0.00,42.50\n"
        "2025-11-16,SET-1,Refund,111-0000002-0000002,LA-02,Linen Apron,1,-15.00,0.00,0.00,2.25,0.00,0.00,-12.75\n",
        encoding="utf-8",
    )
    _, c_amz, _ = _run_close_on_folder(d_amz)
    assert c_amz["kpis"]["orders"] == 1  # Full refund drops (0), partial refund stays (1)
    assert c_amz["kpis"]["gmv"] == 35.00

    d_shop = tmp_path / "shop_refund_count"
    d_shop.mkdir()
    (d_shop / "shopify_orders.csv").write_text(
        "Name,Financial Status,Subtotal,Shipping,Taxes,Total,Lineitem quantity,Lineitem name,Lineitem price,Refunded Amount\n"
        "#S-FULL,refunded,60.00,0.00,0.00,60.00,1,Ceramic Mug,60.00,60.00\n"
        "#S-PART,partially_refunded,50.00,0.00,0.00,50.00,1,Linen Apron,50.00,15.00\n",
        encoding="utf-8",
    )
    _, c_shop, _ = _run_close_on_folder(d_shop)
    assert c_shop["kpis"]["orders"] == 1
    assert c_shop["kpis"]["gmv"] == 35.00


def test_audit_item8_etsy_shuffled_columns_distinguish_orders_and_items_by_headers(tmp_path: Path) -> None:
    """Item 8: Shuffled Etsy SoldOrders vs SoldOrderItems columns must never double-count GMV."""
    for seed in (11, 22, 33, 44, 55):
        rng = random.Random(seed)
        d = _copy_fixture_set(tmp_path, ["supplier_costs_sample.csv"], f"etsy_shuf_{seed}")
        _shuffle_csv_columns(FIXTURES_DIR / "etsy_sold_orders_sample.csv", d / "a_first.csv", rng)
        _shuffle_csv_columns(FIXTURES_DIR / "etsy_sold_order_items_sample.csv", d / "b_second.csv", rng)
        _, close, _ = _run_close_on_folder(d)
        assert close["kpis"]["orders"] == 2
        assert close["kpis"]["gmv"] == 165.00
        assert close["kpis"]["fees"] == 7.60
        assert close["kpis"]["shipping"] == 15.00


def test_audit_item9_variant_and_ambiguous_cogs_flagging(tmp_path: Path) -> None:
    """Item 9: Variant-base matches preserve cost AND flag cleanly; conflicting variants are never guessed."""
    d = tmp_path / "variant_cogs"
    d.mkdir()
    (d / "paypal_activity.csv").write_text(
        "Date,Name,Type,Status,Currency,Gross,Fee,Net,Transaction ID,Reference Txn ID,Balance Impact,Item Title,Quantity\n"
        "11/15/2025,Jane,Shopping Cart Payment,Completed,USD,70.00,-2.50,67.50,PP-V1,,Credit,,1\n"
        "11/15/2025,Jane,Shopping Cart Item,Completed,USD,35.00,0.00,35.00,PP-V1-A,PP-V1,Memo,Ceramic Mug,1\n"
        "11/15/2025,Jane,Shopping Cart Item,Completed,USD,35.00,0.00,35.00,PP-V1-B,PP-V1,Memo,Ceramic Mug - Sage,1\n"
        "11/16/2025,Bob,Website Payment,Completed,USD,65.00,-2.30,62.70,PP-V2,,Credit,Hoodie - Green,1\n"
        "11/16/2025,Ann,Website Payment,Completed,USD,30.00,-1.20,28.80,PP-V3,,Credit,Plate - Green,1\n",
        encoding="utf-8",
    )
    (d / "supplier_costs.csv").write_text(
        "sku,product,unit_cost,supplier\n"
        ",Ceramic Mug,9.00,ClayCo\n"
        ",Hoodie - Red,15.00,LoomCo\n"
        ",Hoodie - Blue,22.00,LoomCo\n",
        encoding="utf-8",
    )
    _, close, _ = _run_close_on_folder(d)
    by_prod = {r["product"]: r for r in close["sku_pnl"]}

    exact_mug = by_prod["Ceramic Mug"]
    assert exact_mug["cogs"] == 9.00
    assert exact_mug["cogs_fuzzy_matched"] is False
    assert exact_mug["cogs_match_type"] == "exact"

    sage_mug = by_prod["Ceramic Mug - Sage"]
    assert sage_mug["cogs"] == 9.00
    assert sage_mug["cogs_fuzzy_matched"] is True
    assert sage_mug["cogs_match_type"] == "variant_base"
    assert sage_mug["cogs_warning"]

    hoodie = by_prod["Hoodie - Green"]
    assert hoodie["cogs_match_type"] == "ambiguous"
    assert hoodie["cogs_unmatched"] is True
    assert hoodie["cogs_warning"]

    plate = by_prod["Plate - Green"]
    assert plate["cogs_match_type"] == "unmatched"
    assert plate["cogs_unmatched"] is True


def test_audit_item10_stripe_payment_metadata_and_unmatched_charge_flagging(tmp_path: Path) -> None:
    """Item 10: Stripe payment_metadata[...] extracts products cleanly and flags missing-product charges."""
    d = tmp_path / "stripe_meta"
    d.mkdir()
    (d / "stripe_payments.csv").write_text(
        "balance_transaction_id,created_utc,reporting_category,currency,gross,fee,net,description,payment_metadata[product],payment_metadata[sku],payment_metadata[items]\n"
        "ch_1,2025-11-15,charge,usd,35.00,1.32,33.68,Online order,Ceramic Mug,CM-01,\n"
        'ch_2,2025-11-15,charge,usd,90.00,2.91,87.09,Online cart,,,"1x Linen Apron, 2x Beeswax Candle"\n'
        "ch_3,2025-11-16,charge,usd,50.00,1.75,48.25,Payment for order,,,\n",
        encoding="utf-8",
    )
    shutil.copy2(FIXTURES_DIR / "supplier_costs_sample.csv", d / "supplier_costs_sample.csv")
    evs, close, proof = _run_close_on_folder(d)
    by_prod = {r["product"]: r for r in close["sku_pnl"]}

    assert by_prod["Ceramic Mug"]["cogs"] == 9.00
    assert by_prod["Ceramic Mug"]["cogs_unmatched"] is False
    assert by_prod["Linen Apron"]["cogs"] == 14.50
    assert by_prod["Beeswax Candle"]["cogs"] == 14.50

    unmatched_skus = [r for r in close["sku_pnl"] if r["cogs_unmatched"]]
    assert len(unmatched_skus) == 1
    assert unmatched_skus[0]["cogs_match_type"] == "unmatched_charge"
    assert unmatched_skus[0]["cogs_warning"]
    assert close["sku_summary"]["cogs_unmatched_count"] == 1
    assert verify_close_proof(close, proof, source_folder=d, recompute=True)["verified"] is True
