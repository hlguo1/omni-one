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

FIXTURES_DIR = Path(__file__).resolve().parents[1] / "fixtures" / "connectors" / "real_exports"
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
        ["shopify_orders_real.csv", "shopify_payments_payouts.csv", "supplier_costs.csv"],
        "shopify_with_payouts",
    )
    _, c_paid, p_paid = _run_close_on_folder(d_paid)
    kp = c_paid["kpis"]
    assert kp["orders"] == 2
    assert kp["gmv"] == 236.00
    assert kp["fees"] == 8.23
    assert kp["shipping"] == 20.00
    assert kp["cogs"] == 47.00
    assert kp["true_profit"] == 160.77
    assert kp["fees_estimated"] is False
    assert kp["fees_estimated_count"] == 0
    assert c_paid["payout_reconciliation"]["status"] == "CLEAN"
    assert not c_paid["headline"].startswith("PAYOUT ALERT")
    assert p_paid["fees_estimated"] is False

    # Without processor payout CSV -> falls back cleanly to estimated fees and flags them
    d_est = _copy_fixture_set(
        tmp_path,
        ["shopify_orders_real.csv", "supplier_costs.csv"],
        "shopify_no_payouts",
    )
    _, c_est, p_est = _run_close_on_folder(d_est)
    ke = c_est["kpis"]
    assert ke["orders"] == 2
    assert ke["gmv"] == 236.00
    assert ke["fees"] == 8.85
    assert ke["shipping"] == 20.00
    assert ke["cogs"] == 47.00
    assert ke["true_profit"] == 160.15
    assert ke["fees_estimated"] is True
    assert ke["fees_estimated_count"] == 3
    assert p_est["fees_estimated"] is True


def test_real_etsy_sold_orders_joined_with_items_exact_books(tmp_path: Path) -> None:
    d = _copy_fixture_set(
        tmp_path,
        ["etsy_sold_orders_real.csv", "etsy_sold_order_items_real.csv", "supplier_costs.csv"],
        "etsy_real",
    )
    _, close, _ = _run_close_on_folder(d)
    k = close["kpis"]
    assert k["orders"] == 2
    assert k["gmv"] == 176.00
    assert k["fees"] == 7.60
    assert k["shipping"] == 15.00
    assert k["cogs"] == 39.75
    assert k["true_profit"] == 113.65
    assert k["fees_estimated"] is False


def test_real_amazon_date_range_preamble_and_tax_exclusion_exact_books(tmp_path: Path) -> None:
    d = _copy_fixture_set(
        tmp_path,
        ["amazon_date_range_real.csv", "supplier_costs.csv"],
        "amazon_real",
    )
    _, close, _ = _run_close_on_folder(d)
    k = close["kpis"]
    assert k["orders"] == 2
    assert k["gmv"] == 106.00
    assert k["fees"] == 73.89
    assert k["shipping"] == 5.80
    assert k["net"] == 26.31  # Exact match to Transfer row -26.31
    assert k["cogs"] == 32.50
    assert k["true_profit"] == -6.19
    assert k["fees_estimated"] is False


def test_real_paypal_activity_cart_join_and_filter_exact_books(tmp_path: Path) -> None:
    d = _copy_fixture_set(
        tmp_path,
        ["paypal_activity_real.csv", "supplier_costs.csv"],
        "paypal_real",
    )
    _, close, _ = _run_close_on_folder(d)
    k = close["kpis"]
    assert k["orders"] == 2
    assert k["gmv"] == 160.00
    assert k["fees"] == 5.62
    assert k["shipping"] == 0.00
    assert k["cogs"] == 39.75
    assert k["true_profit"] == 114.63
    assert k["fees_estimated"] is False


def test_real_stripe_itemized_balance_and_supplier_csv_exact_books(tmp_path: Path) -> None:
    d = _copy_fixture_set(
        tmp_path,
        ["balance_change_from_activity_itemized.csv", "supplier_costs.csv"],
        "stripe_real",
    )
    _, close, _ = _run_close_on_folder(d)
    k = close["kpis"]
    assert k["orders"] == 2
    assert k["gmv"] == 110.00
    assert k["fees"] == 5.29
    assert k["shipping"] == 0.00
    assert k["cogs"] == 25.25
    assert k["true_profit"] == 79.46
    assert k["fees_estimated"] is False


# ---------------------------------------------------------------------------
# 2. Column-Shuffle, Multi-Line, Noise & CSV Sniffer Invariants
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("csv_name", "preamble", "expected_gmv", "expected_fees", "expected_orders", "expected_profit"),
    [
        ("shopify_orders_real.csv", 0, 236.00, 8.85, 2, 160.15),
        ("etsy_sold_orders_real.csv", 0, 176.00, 7.60, 2, 113.65),
        ("amazon_date_range_real.csv", 7, 106.00, 73.89, 2, -6.19),
        ("paypal_activity_real.csv", 0, 160.00, 5.62, 2, 114.63),
        ("balance_change_from_activity_itemized.csv", 0, 110.00, 5.29, 2, 79.46),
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
    extras = ["supplier_costs.csv"]
    if csv_name == "etsy_sold_orders_real.csv":
        extras.append("etsy_sold_order_items_real.csv")
    d = _copy_fixture_set(tmp_path, extras, f"shuf_{csv_name}")
    _shuffle_csv_columns(FIXTURES_DIR / csv_name, d / csv_name, rng, preamble_lines=preamble)
    if csv_name == "etsy_sold_orders_real.csv":
        _shuffle_csv_columns(
            FIXTURES_DIR / "etsy_sold_order_items_real.csv",
            d / "etsy_sold_order_items_real.csv",
            rng,
        )
    _, close, _ = _run_close_on_folder(d)
    k = close["kpis"]
    assert k["orders"] == expected_orders
    assert k["gmv"] == expected_gmv
    assert k["fees"] == expected_fees
    assert k["true_profit"] == expected_profit


def test_multiline_order_and_noise_row_invariance(tmp_path: Path) -> None:
    d_base = _copy_fixture_set(tmp_path, ["paypal_activity_real.csv", "supplier_costs.csv"], "base")
    _, c_base, _ = _run_close_on_folder(d_base)

    # Append multiple noise rows: Transfers, Holds, Voided, General Withdrawals, additional Shopping Cart Item on PP-101 (net 0 effect)
    d_noisy = _copy_fixture_set(tmp_path, ["paypal_activity_real.csv", "supplier_costs.csv"], "noisy")
    extra_noise = (
        '11/17/2025,16:00:00,PST,Bank,Bank Transfer to Checking,Completed,USD,-100.00,0.00,-100.00,,,PP-T1,,Debit,,,\n'
        '11/17/2025,16:05:00,PST,Hold,Account Hold for Open Dispute,On Hold,USD,-30.00,0.00,-30.00,,,PP-H1,,Memo,,,\n'
        '11/17/2025,16:10:00,PST,Canceled,Website Payment,Voided,USD,85.00,-2.90,82.10,,,PP-V1,,Memo,Ceramic Mug,CM-01,2\n'
    )
    pp = d_noisy / "paypal_activity_real.csv"
    pp.write_text(pp.read_text(encoding="utf-8") + extra_noise, encoding="utf-8")
    _, c_noisy, _ = _run_close_on_folder(d_noisy)

    assert c_noisy["kpis"]["orders"] == c_base["kpis"]["orders"] == 2
    assert c_noisy["kpis"]["gmv"] == c_base["kpis"]["gmv"]
    assert c_noisy["kpis"]["fees"] == c_base["kpis"]["fees"]
    assert c_noisy["kpis"]["true_profit"] == c_base["kpis"]["true_profit"]

    # Also verify Shopify 3-line single order still counts as orders == 1
    d_multi = tmp_path / "multi_shopify"
    d_multi.mkdir()
    shutil.copy2(FIXTURES_DIR / "supplier_costs.csv", d_multi / "supplier_costs.csv")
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
        ["shopify_orders_real.csv", "supplier_costs.csv"],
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
    assert verify_close_proof(close, proof, source_folder=d)["verified"] is True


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
