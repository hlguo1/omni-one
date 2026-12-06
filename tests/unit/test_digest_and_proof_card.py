"""Unit tests for Morning Brief HTML Digest (digest_html.py) & Selective-Disclosure Proof Card (proof_card.py)."""
from __future__ import annotations

import hashlib
import json
import re
import shutil
import subprocess
from datetime import date
from pathlib import Path

import pytest

from omni_one.core.proof import build_close_proof, verify_claim_disclosure, verify_close_bundle
from omni_one.packs.action_checklist import ActionChecklist
from omni_one.packs.digest_html import CSP_POLICY as DIGEST_CSP
from omni_one.packs.digest_html import render_morning_brief_html
from omni_one.packs.proof_card import CSP_POLICY as CERT_CSP
from omni_one.packs.proof_card import (
    build_selective_disclosure,
    list_available_claims,
    render_proof_certificate_html,
)
from omni_one.packs.seller_close import build_daily_close, write_close_bundle
from omni_one.packs.seller_os import build_seller_briefing, ingest_seller_folder, make_seller_demo_folder
from omni_one.packs.seller_scenarios import run_all_scenarios
from omni_one.packs.tax_cash_reserve import compute_tax_cash_reserve

_EXTERNAL_ASSET_RE = re.compile(
    r"""<(?:script|link|img|iframe|source)\b[^>]*\b(?:src|href)\s*=\s*["']https?://""",
    re.I,
)


def _build_demo(tmp_path: Path, shop: str = "Tote Studio"):
    d = make_seller_demo_folder(tmp_path / "shop", seed=42)
    evs, _ = ingest_seller_folder(d)
    close = build_daily_close(evs, build_seller_briefing(evs), run_all_scenarios(evs), shop=shop, source_folder=d)
    proof = build_close_proof(close, events=evs, source_folder=d)
    return d, evs, close, proof


def test_morning_brief_html_charts_csp_size_zero_cdn_and_bundle(tmp_path: Path):
    """Morning Brief renders 3 inline SVG charts, strict CSP, zero CDN, <55KB, and integrates cleanly into write_close_bundle."""
    demo, evs, close, proof = _build_demo(tmp_path)
    tax = compute_tax_cash_reserve(close, cash_on_hand_usd=250.0, today=date(2026, 4, 1))
    checklist = {
        "items": ActionChecklist.extract_items(close, tax_reserve=tax),
        "open_count": 4,
        "done_count": 1,
        "completion_pct": 20.0,
        "retired_impact_usd": 34.25,
    }

    doc = render_morning_brief_html(close, tax_reserve=tax, checklist=checklist, proof=proof)

    # Size budget & zero CDN / strict CSP
    assert len(doc.encode("utf-8")) < 55_000
    assert DIGEST_CSP in doc
    assert not _EXTERNAL_ASSET_RE.search(doc)
    assert "http://" not in doc and "https://" not in doc
    assert "@media print" in doc

    # 3 inline SVG charts present
    assert doc.count("<svg ") == 3
    assert "Operating Health Score" in doc
    assert "Waterfall" in doc
    assert "STOCKOUT EMERGENCY" in doc
    assert "STAR" in doc

    # Key cards & cryptographic footer
    assert "$274.00" in doc
    assert "$169.09" in doc
    assert "Move $42.27 to Tax Sub-Account today" in doc
    assert "mailto:?subject=" in doc
    assert proof["close_digest"] in doc
    assert proof["evidence_root"] in doc
    assert proof["chain_hash"] in doc
    assert "omni-one verify" in doc

    # write_close_bundle writes morning_brief.html as 8th file and still passes VCP verification!
    out = tmp_path / "bundle"
    paths = write_close_bundle(close, out, events=evs, source_folder=demo, full_proof=proof)
    assert "morning_brief.html" in paths
    assert Path(paths["morning_brief.html"]).exists()
    assert len(paths) == 8
    ver = verify_close_bundle(out, source_folder=demo, recompute=True)
    assert ver["verified"] is True

    # include_html=False skips morning_brief.html
    out_no_html = tmp_path / "bundle_no_html"
    paths_no_html = write_close_bundle(close, out_no_html, events=evs, source_folder=demo, include_html=False)
    assert "morning_brief.html" not in paths_no_html
    assert not (out_no_html / "morning_brief.html").exists()


def test_xss_injection_hardening_in_digest_and_proof_card(tmp_path: Path):
    """Malicious HTML/script/attribute/line-separator payloads must be 100% escaped in both HTML generators."""
    _, _, close, proof = _build_demo(tmp_path)
    xss_payload = '</script><script>alert("XSS")</script><img src=x onerror=alert(1)>'
    attr_payload = '" onmouseover="alert(2)" \u2028\u2029'

    # Inject XSS vectors into shop, headline, customer reply, reorder product, leak, and PO draft
    evil_close = json.loads(json.dumps(close))
    evil_close["shop"] = f"Evil {xss_payload}"
    evil_close["headline"] = f"Headline {attr_payload}"
    evil_close["reply_queue"][0]["customer"] = xss_payload
    evil_close["reply_queue"][0]["draft"] = f"Hi {xss_payload} {attr_payload}"
    evil_close["reorder_sheet"][0]["product"] = xss_payload
    evil_close["po_draft"] = f"PO {xss_payload} {attr_payload}"
    evil_close["money_leaks"] = [{"leak": xss_payload, "amount_usd": 12.34, "note": attr_payload, "evidence": xss_payload}]

    digest_html = render_morning_brief_html(evil_close, proof=proof)
    assert '<script>alert("XSS")</script>' not in digest_html
    assert "<img src=x onerror=alert(1)>" not in digest_html
    assert '" onmouseover="alert(2)"' not in digest_html
    assert "\u2028" not in digest_html
    assert "\u2029" not in digest_html
    assert "&lt;/script&gt;&lt;script&gt;alert(&quot;XSS&quot;)&lt;/script&gt;" in digest_html
    # JSON island must escape </script> as \u003c/script\u003e
    assert "\\u003c/script\\u003e" in digest_html

    # Proof certificate XSS test on recipient & shop
    evil_proof = json.loads(json.dumps(proof))
    evil_proof["shop"] = f"Shop {xss_payload}"
    disclosure = build_selective_disclosure(
        evil_proof,
        "kpi:true_profit",
        recipient=f"Bank {xss_payload} {attr_payload}",
    )
    cert_html = render_proof_certificate_html(disclosure)
    assert CERT_CSP in cert_html
    assert not _EXTERNAL_ASSET_RE.search(cert_html)
    assert "http://" not in cert_html and "https://" not in cert_html
    assert '<script>alert("XSS")</script>' not in cert_html
    assert "<img src=x onerror=alert(1)>" not in cert_html
    assert "\u2028" not in cert_html
    assert "\u2029" not in cert_html
    assert "\\u003c/script\\u003e" in cert_html


def test_selective_disclosure_zero_pii_and_claims_listing(tmp_path: Path):
    """Selective disclosure for kpi:true_profit must NOT leak customer names, DMs, reviews, or other claims."""
    _, _, close, proof = _build_demo(tmp_path)
    claims = list_available_claims(proof)
    assert len(claims) == len(proof["claims"])
    assert any(c["claim_id"] == "kpi:true_profit" and c["value"] == 169.09 for c in claims)

    # Confirm customer PII exists in the full close/proof first
    full_proof_str = json.dumps(proof)
    assert "Alice" in full_proof_str
    assert "hasn't arrived" in json.dumps(close)

    disclosure = build_selective_disclosure(proof, "kpi:true_profit", recipient="First Community Bank")
    assert disclosure["verified"] is True
    assert disclosure["recipient"] == "First Community Bank"
    assert disclosure["issued_at"]
    assert verify_claim_disclosure(disclosure)["verified"] is True

    # ZERO PII / zero other claims in disclosure JSON and rendered HTML certificate!
    disc_str = json.dumps(disclosure)
    cert_html = render_proof_certificate_html(disclosure)
    for secret_str in ("Alice", "hasn't arrived", "Acme Textiles", "Ceramic Mug", "reply_queue", "input_manifest"):
        assert secret_str not in disc_str
        assert secret_str not in cert_html

    assert "First Community Bank" in cert_html
    assert "$169.09" in cert_html
    assert "Simulate $1 Tamper" in cert_html
    assert "<svg " in cert_html


def test_certificate_embedded_pure_js_sha256_verifier_without_crypto(tmp_path: Path):
    """Execute embedded pure-JS FIPS 180-4 SHA-256 verifier in Node with globalThis.crypto=undefined."""
    if not shutil.which("node"):
        pytest.skip("node not installed")

    _, _, _, proof = _build_demo(tmp_path)
    disclosure = build_selective_disclosure(proof, "kpi:true_profit", recipient="SBA Lender")
    cert_html = render_proof_certificate_html(disclosure)

    data_match = re.search(
        r'<script type="application/json" id="omni-disclosure-data">(.*?)</script>',
        cert_html,
        re.S,
    )
    js_match = re.search(
        r'<script id="omni-verifier-script">(.*?)</script>',
        cert_html,
        re.S,
    )
    assert data_match is not None and js_match is not None

    extracted_json_raw = data_match.group(1)
    extracted_js = js_match.group(1)

    # Write extracted script & JSON to tmp files and run in Node with crypto forcibly disabled!
    script_file = tmp_path / "run_verifier.js"
    expected_empty = hashlib.sha256(b"").hexdigest()
    expected_abc = hashlib.sha256(b"abc").hexdigest()
    utf8_sample = "Kyoto Tea — ¥1,200 · café 🚀"
    expected_utf8 = hashlib.sha256(utf8_sample.encode("utf-8")).hexdigest()

    harness = f"""
// Force crypto to undefined so Web Crypto CANNOT be used — pure-JS FIPS 180-4 MUST run!
Object.defineProperty(globalThis, "crypto", {{ value: undefined, configurable: true, writable: true }});
{extracted_js}
const disclosure = JSON.parse({json.dumps(extracted_json_raw)});
(async () => {{
  const api = globalThis.OmniProofVerifier;
  if (!api) {{ console.error("Missing OmniProofVerifier"); process.exit(10); }}

  // 1. Verify FIPS 180-4 SHA-256 test vectors against Python hashlib
  const enc = new TextEncoder();
  const hEmpty = api.sha256PureJS(new Uint8Array(0));
  const hAbc = api.sha256PureJS(enc.encode("abc"));
  const hUtf8 = api.sha256PureJS(enc.encode({json.dumps(utf8_sample)}));
  if (hEmpty !== {json.dumps(expected_empty)}) {{ console.error("empty hash mismatch", hEmpty); process.exit(11); }}
  if (hAbc !== {json.dumps(expected_abc)}) {{ console.error("abc hash mismatch", hAbc); process.exit(12); }}
  if (hUtf8 !== {json.dumps(expected_utf8)}) {{ console.error("utf8 hash mismatch", hUtf8); process.exit(13); }}

  // 2. Authentic selective disclosure MUST PASS using pure-js-fips180-4 engine
  const ok = await api.verifyDisclosure(disclosure);
  if (!ok.verified || !ok.leaf_hash_ok || !ok.merkle_inclusion_ok || ok.engine !== "pure-js-fips180-4") {{
    console.error("Valid disclosure failed:", ok);
    process.exit(14);
  }}

  // 3. +$1 tampered selective disclosure MUST FAIL
  const tampered = JSON.parse(JSON.stringify(disclosure));
  tampered.claim.value = Number((tampered.claim.value + 1).toFixed(2));
  const bad = await api.verifyDisclosure(tampered);
  if (bad.verified || bad.leaf_hash_ok || bad.merkle_inclusion_ok || bad.engine !== "pure-js-fips180-4") {{
    console.error("Tampered disclosure did not fail:", bad);
    process.exit(15);
  }}

  console.log(JSON.stringify({{ ok_engine: ok.engine, ok_verified: ok.verified, bad_verified: bad.verified }}));
}})();
"""
    script_file.write_text(harness, encoding="utf-8")
    proc = subprocess.run(["node", str(script_file)], capture_output=True, text=True, check=False)
    assert proc.returncode == 0, proc.stderr or proc.stdout
    out = json.loads(proc.stdout.strip())
    assert out["ok_engine"] == "pure-js-fips180-4"
    assert out["ok_verified"] is True
    assert out["bad_verified"] is False
