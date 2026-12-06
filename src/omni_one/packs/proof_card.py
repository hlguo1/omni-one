"""
Zero-PII Selective-Disclosure Proof Certificate Card (VCP v1).
==============================================================
Lets a micro-seller prove a single KPI (e.g. `kpi:true_profit` or `kpi:gmv`)
to a lender, landlord, or partner with a standalone printable HTML certificate
card that verifies 100% offline — even on `file://` without `crypto.subtle`
thanks to an embedded pure-JS FIPS 180-4 SHA-256 fallback.

Privacy Guarantees:
- Discloses ONLY the selected claim + its O(log N) Merkle inclusion path.
- NEVER embeds customer names, DMs, reviews, supplier pricing, or other claims.
- Strict CSP, zero external assets, 100% XSS-escaped HTML & JSON data islands.
"""
from __future__ import annotations

import html
import json
from datetime import datetime, timezone
from typing import Any

from omni_one.core.proof import prove_claim, verify_claim_disclosure

CSP_POLICY = "default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; img-src data:;"


def _esc(val: Any) -> str:
    return (
        html.escape("" if val is None else str(val), quote=True)
        .replace("\u2028", "&#8232;")
        .replace("\u2029", "&#8233;")
    )


def _safe_json_for_script(obj: Any) -> str:
    raw = json.dumps(obj, ensure_ascii=False, default=str)
    return (
        raw.replace("&", "\\u0026")
        .replace("<", "\\u003c")
        .replace(">", "\\u003e")
        .replace("\u2028", "\\u2028")
        .replace("\u2029", "\\u2029")
    )


def list_available_claims(proof: dict[str, Any]) -> list[dict[str, Any]]:
    """Return compact metadata for every claim available for selective disclosure."""
    claims = proof.get("claims") or []
    out: list[dict[str, Any]] = []
    for c in claims:
        if not isinstance(c, dict):
            continue
        out.append(
            {
                "claim_id": str(c.get("claim_id") or ""),
                "kind": str(c.get("kind") or ""),
                "metric": str(c.get("metric") or ""),
                "value": c.get("value"),
                "citation": str(c.get("citation") or ""),
            }
        )
    return out


def build_selective_disclosure(
    proof: dict[str, Any],
    claim_id: str,
    *,
    recipient: str = "",
) -> dict[str, Any]:
    """Build a verified zero-PII selective-disclosure package for a single `claim_id`."""
    raw = prove_claim(proof, claim_id)
    check = verify_claim_disclosure(raw)
    claim = raw.get("claim") or {}
    kind = str(claim.get("kind") or "")

    redacted = ["other_claims", "supplier_pricing", "order_line_items"]
    if kind != "reply":
        redacted = ["customer_names", "customer_dms", "reviews", *redacted]

    return {
        "vcp_version": raw.get("vcp_version"),
        "claim": claim,
        "leaf_index": raw.get("leaf_index"),
        "leaf_hash": raw.get("leaf_hash"),
        "merkle_path": raw.get("merkle_path") or [],
        "evidence_root": raw.get("evidence_root"),
        "close_digest": raw.get("close_digest"),
        "shop": raw.get("shop"),
        "date": raw.get("date"),
        "recipient": str(recipient or "").strip(),
        "issued_at": datetime.now(timezone.utc).isoformat(),
        "verified": bool(check.get("verified")),
        "total_claims_in_close": int(proof.get("claim_count", len(proof.get("claims") or []))),
        "redacted_fields": redacted,
    }


def _format_claim_value(metric: str, value: Any) -> str:
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, (int, float)):
        m = metric.lower()
        if any(tok in m for tok in ("pct", "rate", "margin")):
            return f"{float(value):.1f}%"
        if any(tok in m for tok in ("orders", "qty", "count", "units")):
            return f"{int(value):,}" if float(value).is_integer() else f"{float(value):,.2f}"
        n = float(value)
        return f"-${abs(n):,.2f}" if n < 0 else f"${n:,.2f}"
    if isinstance(value, (dict, list)):
        return json.dumps(value, ensure_ascii=False, sort_keys=True)
    return str(value)


def _svg_merkle_path(disclosure: dict[str, Any]) -> str:
    """Pure inline SVG Merkle inclusion path diagram from disclosed leaf to evidence_root."""
    leaf_idx = disclosure.get("leaf_index", 0)
    leaf_hash = str(disclosure.get("leaf_hash") or "")
    root_hash = str(disclosure.get("evidence_root") or "")
    path = disclosure.get("merkle_path") or []

    levels = len(path) + 2  # leaf + each step + root
    step_h = 52
    svg_h = max(130, 32 + levels * step_h)
    cx = 165
    sib_x = 410
    parts: list[str] = []

    # Root at top
    root_y = 22
    parts.append(
        f'<rect x="{cx - 125}" y="{root_y}" width="250" height="34" rx="8" '
        'fill="rgba(16,185,129,0.16)" stroke="#10b981" stroke-width="1.5"/>'
        f'<text x="{cx}" y="{root_y + 14}" text-anchor="middle" font-size="10.5" font-weight="700" fill="currentColor">'
        "Evidence Merkle Root</text>"
        f'<text x="{cx}" y="{root_y + 28}" text-anchor="middle" font-size="10" font-family="monospace" fill="currentColor" opacity="0.8">'
        f"{_esc(root_hash[:24])}…</text>"
    )

    # Intermediate steps (top-down from highest step down to step 0)
    total_steps = len(path)
    for rev_i in range(total_steps):
        step_idx = total_steps - 1 - rev_i
        step = path[step_idx] if isinstance(path[step_idx], dict) else {}
        side = str(step.get("side") or "right").upper()
        shash = str(step.get("hash") or "")
        y = root_y + (rev_i + 1) * step_h
        prev_y = y - step_h + 34
        parts.append(
            f'<line x1="{cx}" y1="{y}" x2="{cx}" y2="{prev_y}" stroke="currentColor" stroke-opacity="0.35" stroke-width="1.5"/>'
            f'<line x1="{sib_x - 105}" y1="{y + 17}" x2="{cx + 95}" y2="{y + 17}" '
            'stroke="#6366f1" stroke-dasharray="4 3" stroke-width="1.5"/>'
            f'<rect x="{cx - 95}" y="{y}" width="190" height="34" rx="6" '
            'fill="rgba(59,130,246,0.12)" stroke="#3b82f6" stroke-width="1.2"/>'
            f'<text x="{cx}" y="{y + 14}" text-anchor="middle" font-size="10" font-weight="700" fill="currentColor">'
            f"SHA-256(0x01 || node) · Step {step_idx + 1}</text>"
            f'<text x="{cx}" y="{y + 27}" text-anchor="middle" font-size="9.5" fill="currentColor" opacity="0.75">'
            f"Sibling on {_esc(side)}</text>"
            f'<rect x="{sib_x - 105}" y="{y}" width="210" height="34" rx="6" '
            'fill="rgba(99,102,241,0.12)" stroke="#6366f1" stroke-width="1.2"/>'
            f'<text x="{sib_x}" y="{y + 14}" text-anchor="middle" font-size="9.5" font-weight="700" fill="currentColor">'
            f"Redacted Sibling ({_esc(side)})</text>"
            f'<text x="{sib_x}" y="{y + 27}" text-anchor="middle" font-size="9.5" font-family="monospace" fill="currentColor" opacity="0.8">'
            f"{_esc(shash[:20])}…</text>"
        )

    # Disclosed leaf at bottom
    leaf_y = root_y + (total_steps + 1) * step_h
    parts.append(
        f'<line x1="{cx}" y1="{leaf_y}" x2="{cx}" y2="{leaf_y - step_h + 34}" '
        'stroke="currentColor" stroke-opacity="0.35" stroke-width="1.5"/>'
        f'<rect x="{cx - 125}" y="{leaf_y}" width="250" height="36" rx="8" '
        'fill="rgba(37,99,235,0.14)" stroke="#2563eb" stroke-width="1.5"/>'
        f'<text x="{cx}" y="{leaf_y + 14}" text-anchor="middle" font-size="10.5" font-weight="700" fill="currentColor">'
        f"Disclosed Leaf #{_esc(leaf_idx)} · SHA-256(0x00 || JCS)</text>"
        f'<text x="{cx}" y="{leaf_y + 29}" text-anchor="middle" font-size="10" font-family="monospace" fill="currentColor" opacity="0.8">'
        f"{_esc(leaf_hash[:24])}…</text>"
    )

    return (
        f'<svg class="merkle-svg" viewBox="0 0 560 {svg_h}" role="img" '
        f'aria-label="Merkle Inclusion Proof Path ({total_steps} steps)">'
        f'{"".join(parts)}'
        "</svg>"
    )


_EMBEDDED_VERIFIER_JS = r"""
(function(globalObj){
  "use strict";

  function canonicalJSON(obj) {
    if (obj === null || obj === undefined) return "null";
    var t = typeof obj;
    if (t === "boolean") return obj ? "true" : "false";
    if (t === "number") {
      if (!isFinite(obj)) return "null";
      if (obj === 0) return "0";
      return JSON.stringify(obj);
    }
    if (t === "string") return JSON.stringify(obj);
    if (Array.isArray(obj)) {
      var arr = [];
      for (var i = 0; i < obj.length; i++) arr.push(canonicalJSON(obj[i]));
      return "[" + arr.join(",") + "]";
    }
    var keys = Object.keys(obj).sort();
    var parts = [];
    for (var j = 0; j < keys.length; j++) {
      var k = keys[j];
      if (obj[k] !== undefined) {
        parts.push(JSON.stringify(k) + ":" + canonicalJSON(obj[k]));
      }
    }
    return "{" + parts.join(",") + "}";
  }

  function utf8Bytes(str) {
    if (typeof TextEncoder !== "undefined") {
      return new TextEncoder().encode(str);
    }
    var out = [];
    for (var i = 0; i < str.length; i++) {
      var code = str.charCodeAt(i);
      if (code < 0x80) {
        out.push(code);
      } else if (code < 0x800) {
        out.push(0xc0 | (code >> 6), 0x80 | (code & 0x3f));
      } else if (code >= 0xd800 && code <= 0xdbff && i + 1 < str.length) {
        var next = str.charCodeAt(++i);
        var cp = 0x10000 + (((code & 0x3ff) << 10) | (next & 0x3ff));
        out.push(
          0xf0 | (cp >> 18),
          0x80 | ((cp >> 12) & 0x3f),
          0x80 | ((cp >> 6) & 0x3f),
          0x80 | (cp & 0x3f)
        );
      } else {
        out.push(0xe0 | (code >> 12), 0x80 | ((code >> 6) & 0x3f), 0x80 | (code & 0x3f));
      }
    }
    return new Uint8Array(out);
  }

  function hexToBytes(hex) {
    var h = String(hex || "");
    if (h.length % 2 !== 0) return new Uint8Array(0);
    var out = new Uint8Array(h.length / 2);
    for (var i = 0; i < out.length; i++) {
      out[i] = parseInt(h.substr(i * 2, 2), 16);
    }
    return out;
  }

  function bytesToHex(bytes) {
    var hex = "";
    for (var i = 0; i < bytes.length; i++) {
      var b = bytes[i].toString(16);
      hex += (b.length === 1 ? "0" : "") + b;
    }
    return hex;
  }

  // Pure-JS FIPS 180-4 SHA-256 fallback (zero Web Crypto / Node crypto dependency)
  var SHA256_K = [
    0x428a2f98,0x71374491,0xb5c0fbcf,0xe9b5dba5,0x3956c25b,0x59f111f1,0x923f82a4,0xab1c5ed5,
    0xd807aa98,0x12835b01,0x243185be,0x550c7dc3,0x72be5d74,0x80deb1fe,0x9bdc06a7,0xc19bf174,
    0xe49b69c1,0xefbe4786,0x0fc19dc6,0x240ca1cc,0x2de92c6f,0x4a7484aa,0x5cb0a9dc,0x76f988da,
    0x983e5152,0xa831c66d,0xb00327c8,0xbf597fc7,0xc6e00bf3,0xd5a79147,0x06ca6351,0x14292967,
    0x27b70a85,0x2e1b2138,0x4d2c6dfc,0x53380d13,0x650a7354,0x766a0abb,0x81c2c92e,0x92722c85,
    0xa2bfe8a1,0xa81a664b,0xc24b8b70,0xc76c51a3,0xd192e819,0xd6990624,0xf40e3585,0x106aa070,
    0x19a4c116,0x1e376c08,0x2748774c,0x34b0bcb5,0x391c0cb3,0x4ed8aa4a,0x5b9cca4f,0x682e6ff3,
    0x748f82ee,0x78a5636f,0x84c87814,0x8cc70208,0x90befffa,0xa4506ceb,0xbef9a3f7,0xc67178f2
  ];

  function sha256PureJS(data) {
    var bytes = data instanceof Uint8Array ? data : new Uint8Array(data);
    var len = bytes.length;
    var bitLen = len * 8;
    var paddedLen = ((len + 9 + 63) >> 6) << 6;
    var msg = new Uint8Array(paddedLen);
    msg.set(bytes, 0);
    msg[len] = 0x80;
    var hi = Math.floor(bitLen / 0x100000000);
    var lo = bitLen >>> 0;
    msg[paddedLen - 8] = (hi >>> 24) & 0xff;
    msg[paddedLen - 7] = (hi >>> 16) & 0xff;
    msg[paddedLen - 6] = (hi >>> 8) & 0xff;
    msg[paddedLen - 5] = hi & 0xff;
    msg[paddedLen - 4] = (lo >>> 24) & 0xff;
    msg[paddedLen - 3] = (lo >>> 16) & 0xff;
    msg[paddedLen - 2] = (lo >>> 8) & 0xff;
    msg[paddedLen - 1] = lo & 0xff;

    var H = [
      0x6a09e667, 0xbb67ae85, 0x3c6ef372, 0xa54ff53a,
      0x510e527f, 0x9b05688c, 0x1f83d9ab, 0x5be0cd19
    ];
    var W = new Int32Array(64);

    for (var offset = 0; offset < paddedLen; offset += 64) {
      for (var i = 0; i < 16; i++) {
        var j = offset + i * 4;
        W[i] = ((msg[j] << 24) | (msg[j + 1] << 16) | (msg[j + 2] << 8) | msg[j + 3]) | 0;
      }
      for (var t = 16; t < 64; t++) {
        var w15 = W[t - 15];
        var s0 = ((w15 >>> 7) | (w15 << 25)) ^ ((w15 >>> 18) | (w15 << 14)) ^ (w15 >>> 3);
        var w2 = W[t - 2];
        var s1 = ((w2 >>> 17) | (w2 << 15)) ^ ((w2 >>> 19) | (w2 << 13)) ^ (w2 >>> 10);
        W[t] = (W[t - 16] + s0 + W[t - 7] + s1) | 0;
      }

      var a = H[0], b = H[1], c = H[2], d = H[3];
      var e = H[4], f = H[5], g = H[6], h = H[7];

      for (var r = 0; r < 64; r++) {
        var S1 = ((e >>> 6) | (e << 26)) ^ ((e >>> 11) | (e << 21)) ^ ((e >>> 25) | (e << 7));
        var ch = (e & f) ^ ((~e) & g);
        var temp1 = (h + S1 + ch + SHA256_K[r] + W[r]) | 0;
        var S0 = ((a >>> 2) | (a << 30)) ^ ((a >>> 13) | (a << 19)) ^ ((a >>> 22) | (a << 10));
        var maj = (a & b) ^ (a & c) ^ (b & c);
        var temp2 = (S0 + maj) | 0;

        h = g; g = f; f = e; e = (d + temp1) | 0;
        d = c; c = b; b = a; a = (temp1 + temp2) | 0;
      }

      H[0] = (H[0] + a) | 0; H[1] = (H[1] + b) | 0;
      H[2] = (H[2] + c) | 0; H[3] = (H[3] + d) | 0;
      H[4] = (H[4] + e) | 0; H[5] = (H[5] + f) | 0;
      H[6] = (H[6] + g) | 0; H[7] = (H[7] + h) | 0;
    }

    var hex = "";
    for (var k = 0; k < 8; k++) {
      var word = (H[k] >>> 0).toString(16);
      while (word.length < 8) word = "0" + word;
      hex += word;
    }
    return hex;
  }

  async function sha256Hex(bytes) {
    var c = globalObj.crypto;
    if (c && c.subtle && typeof c.subtle.digest === "function") {
      try {
        var digest = await c.subtle.digest("SHA-256", bytes);
        return { hex: bytesToHex(new Uint8Array(digest)), engine: "webcrypto" };
      } catch (e) {}
    }
    return { hex: sha256PureJS(bytes), engine: "pure-js-fips180-4" };
  }

  async function hashLeaf(text) {
    var payload = utf8Bytes(text);
    var combined = new Uint8Array(1 + payload.length);
    combined[0] = 0x00;
    combined.set(payload, 1);
    return sha256Hex(combined);
  }

  async function hashNode(leftHex, rightHex) {
    var left = hexToBytes(leftHex);
    var right = hexToBytes(rightHex);
    var combined = new Uint8Array(1 + left.length + right.length);
    combined[0] = 0x01;
    combined.set(left, 1);
    combined.set(right, 1 + left.length);
    return sha256Hex(combined);
  }

  async function verifyDisclosure(disclosure) {
    if (!disclosure || typeof disclosure !== "object" || !disclosure.claim) {
      return { verified: false, leaf_hash_ok: false, merkle_inclusion_ok: false, engine: "none" };
    }
    var leafRes = await hashLeaf(canonicalJSON(disclosure.claim));
    var computedLeaf = leafRes.hex;
    var engine = leafRes.engine;
    var leafOk = computedLeaf === String(disclosure.leaf_hash || "");

    var cur = computedLeaf;
    var path = Array.isArray(disclosure.merkle_path) ? disclosure.merkle_path : [];
    var pathValid = true;
    for (var i = 0; i < path.length; i++) {
      var step = path[i] || {};
      if (step.side === "right") {
        cur = (await hashNode(cur, String(step.hash || ""))).hex;
      } else if (step.side === "left") {
        cur = (await hashNode(String(step.hash || ""), cur)).hex;
      } else {
        pathValid = false;
        break;
      }
    }
    var expectedRoot = String(disclosure.evidence_root || "");
    var merkleOk = pathValid && cur === expectedRoot;
    return {
      verified: Boolean(leafOk && merkleOk),
      leaf_hash_ok: leafOk,
      merkle_inclusion_ok: merkleOk,
      computed_leaf_hash: computedLeaf,
      expected_leaf_hash: String(disclosure.leaf_hash || ""),
      computed_root: cur,
      expected_root: expectedRoot,
      engine: engine
    };
  }

  var api = {
    canonicalJSON: canonicalJSON,
    sha256PureJS: sha256PureJS,
    sha256Hex: sha256Hex,
    hashLeaf: hashLeaf,
    hashNode: hashNode,
    verifyDisclosure: verifyDisclosure
  };
  globalObj.OmniProofVerifier = api;

  if (typeof document !== "undefined") {
    var dataEl = document.getElementById("omni-disclosure-data");
    var original = dataEl ? JSON.parse(dataEl.textContent || "{}") : null;
    var current = original ? JSON.parse(JSON.stringify(original)) : null;
    var tampered = false;

    function fmtVal(val) {
      if (typeof val === "number") return "$" + val.toFixed(2);
      return String(val);
    }

    async function runCheck() {
      if (!current) return;
      var res = await verifyDisclosure(current);
      var badge = document.getElementById("verifyBadge");
      var detail = document.getElementById("verifyDetail");
      var valEl = document.getElementById("claimValueDisplay");
      if (badge) {
        badge.className = res.verified ? "status-badge status-ok" : "status-badge status-fail";
        badge.textContent = res.verified
          ? "CRYPTOGRAPHICALLY VERIFIED (100% OFFLINE)"
          : "TAMPER DETECTED — MERKLE PROOF FAILED";
      }
      if (detail) {
        detail.textContent =
          "Engine: " + res.engine +
          " · leaf_hash=" + (res.leaf_hash_ok ? "OK" : "MISMATCH") +
          " · merkle_root=" + (res.merkle_inclusion_ok ? "OK" : "MISMATCH") +
          " · computed_root=" + String(res.computed_root || "").slice(0, 16) + "…";
      }
      if (valEl && tampered && current.claim) {
        valEl.textContent = fmtVal(current.claim.value) + " (TAMPERED +$1)";
      } else if (valEl && original && original.claim) {
        var origDisp = valEl.getAttribute("data-orig-display");
        if (origDisp) valEl.textContent = origDisp;
      }
    }

    function wire() {
      var tamperBtn = document.getElementById("btnTamper");
      var verifyBtn = document.getElementById("btnVerify");
      var printBtn = document.getElementById("btnPrint");
      var copyBtn = document.getElementById("btnCopyJson");

      if (tamperBtn) {
        tamperBtn.addEventListener("click", function() {
          if (!original) return;
          tampered = !tampered;
          current = JSON.parse(JSON.stringify(original));
          if (tampered && current.claim) {
            if (typeof current.claim.value === "number") {
              current.claim.value = Number((current.claim.value + 1).toFixed(2));
            } else {
              current.claim.value = String(current.claim.value) + " [+$1 TAMPERED]";
            }
            tamperBtn.textContent = "Restore Authentic Claim";
          } else {
            tamperBtn.textContent = "Simulate $1 Tamper";
          }
          runCheck();
        });
      }
      if (verifyBtn) verifyBtn.addEventListener("click", function() { runCheck(); });
      if (printBtn) printBtn.addEventListener("click", function() { window.print(); });
      if (copyBtn) {
        copyBtn.addEventListener("click", function() {
          var txt = JSON.stringify(original, null, 2);
          if (navigator.clipboard && navigator.clipboard.writeText) {
            navigator.clipboard.writeText(txt).then(function(){
              copyBtn.textContent = "Copied!";
              setTimeout(function(){ copyBtn.textContent = "Copy Proof JSON"; }, 1400);
            }, function(){});
          }
        });
      }
      runCheck();
    }

    if (document.readyState === "loading") {
      document.addEventListener("DOMContentLoaded", wire);
    } else {
      wire();
    }
  }
})(typeof globalThis !== "undefined" ? globalThis : this);
"""


def render_proof_certificate_html(disclosure: dict[str, Any]) -> str:
    """Render a standalone, zero-CDN, CSP-hardened selective-disclosure HTML Certificate Card."""
    claim = disclosure.get("claim") or {}
    claim_id = str(claim.get("claim_id") or "")
    metric = str(claim.get("metric") or claim_id)
    kind = str(claim.get("kind") or "kpi")
    citation = str(claim.get("citation") or "")
    formatted_val = _format_claim_value(metric, claim.get("value"))

    shop = str(disclosure.get("shop") or "our shop")
    day = str(disclosure.get("date") or "")
    recipient = str(disclosure.get("recipient") or "")
    issued_at = str(disclosure.get("issued_at") or "")
    vcp_version = str(disclosure.get("vcp_version") or "vcp-1.0")
    leaf_index = disclosure.get("leaf_index", 0)
    leaf_hash = str(disclosure.get("leaf_hash") or "")
    evidence_root = str(disclosure.get("evidence_root") or "")
    close_digest = str(disclosure.get("close_digest") or "")
    merkle_path = disclosure.get("merkle_path") or []
    redacted_fields = disclosure.get("redacted_fields") or [
        "customer_names",
        "customer_dms",
        "reviews",
        "supplier_pricing",
        "other_claims",
    ]
    total_claims = disclosure.get("total_claims_in_close")

    # Ensure strictly minimal payload is embedded (never leaks extra keys if caller passed extras)
    safe_disclosure = {
        "vcp_version": vcp_version,
        "claim": claim,
        "leaf_index": leaf_index,
        "leaf_hash": leaf_hash,
        "merkle_path": merkle_path,
        "evidence_root": evidence_root,
        "close_digest": close_digest,
        "shop": shop,
        "date": day,
        "recipient": recipient,
        "issued_at": issued_at,
    }

    recipient_html = (
        f'<div class="meta-pill">Prepared For: <strong>{_esc(recipient)}</strong></div>'
        if recipient
        else ""
    )
    redacted_pills = "".join(
        f'<span class="priv-pill">Redacted: {_esc(str(f).replace("_", " "))}</span>'
        for f in redacted_fields
    )
    claims_note = (
        f"1 of {int(total_claims)} close claims disclosed"
        if isinstance(total_claims, int) and total_claims > 0
        else "Single-claim selective disclosure"
    )

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="{CSP_POLICY}">
<title>VCP Selective-Disclosure Certificate — {_esc(shop)} ({_esc(claim_id)})</title>
<style>
:root {{
  --bg: #f8fafc; --card: #ffffff; --fg: #0f172a; --muted: #475569;
  --border: #cbd5e1; --ok: #059669; --ok-bg: rgba(16,185,129,0.14);
  --fail: #dc2626; --fail-bg: rgba(239,68,68,0.16); --accent: #2563eb; --code: #f1f5f9;
}}
@media (prefers-color-scheme: dark) {{
  :root {{
    --bg: #0b1120; --card: #111827; --fg: #f1f5f9; --muted: #94a3b8;
    --border: #1e293b; --ok: #34d399; --fail: #f87171; --accent: #60a5fa; --code: #1e293b;
  }}
}}
* {{ box-sizing: border-box; }}
body {{
  margin: 0; padding: 24px 16px; background: var(--bg); color: var(--fg);
  font-family: system-ui, -apple-system, Segoe UI, Roboto, Helvetica, Arial, sans-serif;
  line-height: 1.45; font-size: 14px;
}}
.cert {{
  max-width: 780px; margin: 0 auto; background: var(--card); border: 2px solid var(--border);
  border-radius: 14px; padding: 26px; box-shadow: 0 8px 28px rgba(15,23,42,0.07);
}}
.top-bar {{ display: flex; flex-wrap: wrap; justify-content: space-between; align-items: center; gap: 10px; margin-bottom: 16px; }}
.brand {{ font-size: 12px; font-weight: 800; letter-spacing: 0.08em; text-transform: uppercase; color: var(--accent); }}
.status-badge {{ padding: 6px 12px; border-radius: 999px; font-size: 12px; font-weight: 800; letter-spacing: 0.03em; }}
.status-ok {{ background: var(--ok-bg); color: var(--ok); border: 1px solid var(--ok); }}
.status-fail {{ background: var(--fail-bg); color: var(--fail); border: 1px solid var(--fail); }}
h1 {{ margin: 0 0 6px 0; font-size: 22px; }}
.meta-row {{ display: flex; flex-wrap: wrap; gap: 10px; margin-bottom: 16px; font-size: 12.5px; color: var(--muted); }}
.meta-pill {{ background: var(--code); padding: 4px 10px; border-radius: 6px; }}
.hero {{
  padding: 20px; border-radius: 12px; background: var(--code); border: 1px solid var(--border);
  text-align: center; margin-bottom: 16px;
}}
.hero-metric {{ font-size: 12px; text-transform: uppercase; letter-spacing: 0.08em; color: var(--muted); font-weight: 700; }}
.hero-val {{ font-size: 38px; font-weight: 900; margin: 6px 0; letter-spacing: -0.02em; }}
.hero-sub {{ font-size: 12px; color: var(--muted); font-family: ui-monospace, SFMono-Regular, Menlo, monospace; }}
.privacy-box {{
  padding: 12px 14px; border-radius: 10px; border: 1px dashed var(--ok);
  background: var(--ok-bg); margin-bottom: 16px;
}}
.privacy-title {{ font-size: 12px; font-weight: 800; color: var(--ok); margin-bottom: 6px; }}
.priv-pill {{
  display: inline-block; margin: 2px 6px 2px 0; padding: 2px 8px; border-radius: 999px;
  font-size: 11px; background: var(--card); border: 1px solid var(--border); color: var(--muted);
}}
.section-title {{ font-size: 12px; text-transform: uppercase; letter-spacing: 0.06em; color: var(--muted); margin: 16px 0 8px 0; font-weight: 800; }}
.merkle-svg {{ width: 100%; height: auto; display: block; margin: 6px 0 12px 0; }}
.hash-tbl {{ width: 100%; border-collapse: collapse; font-size: 12px; }}
.hash-tbl th, .hash-tbl td {{ text-align: left; padding: 6px 8px; border-bottom: 1px solid var(--border); vertical-align: top; }}
.hash-tbl th {{ width: 145px; color: var(--muted); font-weight: 700; }}
.mono {{ font-family: ui-monospace, SFMono-Regular, Menlo, monospace; word-break: break-all; font-size: 11.5px; }}
.controls {{ display: flex; flex-wrap: wrap; gap: 10px; margin-top: 18px; padding-top: 14px; border-top: 1px solid var(--border); }}
.btn {{
  padding: 8px 14px; border-radius: 8px; border: 1px solid var(--border); background: var(--card);
  color: var(--fg); font-size: 12.5px; font-weight: 700; cursor: pointer;
}}
.btn-danger {{ border-color: var(--fail); color: var(--fail); }}
.btn-primary {{ background: var(--accent); border-color: var(--accent); color: #ffffff; }}
.verify-detail {{ margin-top: 10px; font-size: 11.5px; color: var(--muted); font-family: ui-monospace, SFMono-Regular, Menlo, monospace; }}
@media print {{
  :root {{ --bg: #ffffff; --card: #ffffff; --fg: #0f172a; --muted: #334155; --border: #cbd5e1; --code: #f1f5f9; }}
  body {{ padding: 0; }}
  .cert {{ box-shadow: none; border-width: 1px; }}
  .no-print {{ display: none !important; }}
}}
</style>
</head>
<body>
<main class="cert">
  <div class="top-bar">
    <div class="brand">Omni-One · Verifiable Close Protocol ({_esc(vcp_version)})</div>
    <div id="verifyBadge" class="status-badge status-ok">VERIFYING OFFLINE…</div>
  </div>
  <h1>Selective-Disclosure Financial Proof Certificate</h1>
  <div class="meta-row">
    <div class="meta-pill">Shop: <strong>{_esc(shop)}</strong></div>
    <div class="meta-pill">Close Date: <strong>{_esc(day)}</strong></div>
    {recipient_html}
    <div class="meta-pill">Issued: {_esc(issued_at or day)}</div>
  </div>

  <section class="hero">
    <div class="hero-metric">{_esc(kind)} · {_esc(metric)}</div>
    <div id="claimValueDisplay" class="hero-val" data-orig-display="{_esc(formatted_val)}">{_esc(formatted_val)}</div>
    <div class="hero-sub">claim_id={_esc(claim_id)} · citation={_esc(citation)}</div>
  </section>

  <section class="privacy-box">
    <div class="privacy-title">Zero-PII Selective Disclosure · {_esc(claims_note)}</div>
    <div>{redacted_pills}</div>
  </section>

  <div class="section-title">RFC-6962 Merkle Inclusion Path (Depth {len(merkle_path)})</div>
  {_svg_merkle_path(safe_disclosure)}

  <div class="section-title">Cryptographic Commitment Anchors</div>
  <table class="hash-tbl">
    <tbody>
      <tr><th>Algorithm</th><td>SHA-256 · RFC-8785 JCS · RFC-6962 Domain Separation (0x00 leaf / 0x01 node)</td></tr>
      <tr><th>Leaf Index</th><td class="mono">{_esc(leaf_index)}</td></tr>
      <tr><th>Leaf Hash</th><td class="mono">{_esc(leaf_hash)}</td></tr>
      <tr><th>Evidence Root</th><td class="mono">{_esc(evidence_root)}</td></tr>
      <tr><th>Close Digest</th><td class="mono">{_esc(close_digest)}</td></tr>
    </tbody>
  </table>

  <div id="verifyDetail" class="verify-detail">Awaiting offline SHA-256 verification…</div>

  <div class="controls no-print">
    <button type="button" id="btnVerify" class="btn btn-primary">Verify Offline Now</button>
    <button type="button" id="btnTamper" class="btn btn-danger">Simulate $1 Tamper</button>
    <button type="button" id="btnCopyJson" class="btn">Copy Proof JSON</button>
    <button type="button" id="btnPrint" class="btn">Print / Save PDF</button>
  </div>
</main>
<script type="application/json" id="omni-disclosure-data">{_safe_json_for_script(safe_disclosure)}</script>
<script id="omni-verifier-script">{_EMBEDDED_VERIFIER_JS}</script>
</body>
</html>
"""


__all__ = [
    "CSP_POLICY",
    "list_available_claims",
    "build_selective_disclosure",
    "render_proof_certificate_html",
]
