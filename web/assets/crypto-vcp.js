/**
 * Omni-One VCP v1 — Pure-JS Cryptographic Verification Engine
 * ============================================================================
 * Zero-dependency implementation of:
 *   - FIPS 180-4 SHA-256 (works offline and over file:// without Web Crypto)
 *   - RFC-8785 (JCS) canonical JSON serialization
 *   - RFC-6962 domain-separated binary Merkle trees (0x00 leaf / 0x01 node)
 *   - Selective-disclosure O(log N) inclusion proof tracing & JSON export
 *
 * Bit-exact parity with src/omni_one/core/proof.py.
 */
(function (rootScope) {
  "use strict";

  /** @type {Uint32Array} */
  var SHA256_K = new Uint32Array([
    0x428a2f98, 0x71374491, 0xb5c0fbcf, 0xe9b5dba5, 0x3956c25b, 0x59f111f1, 0x923f82a4, 0xab1c5ed5,
    0xd807aa98, 0x12835b01, 0x243185be, 0x550c7dc3, 0x72be5d74, 0x80deb1fe, 0x9bdc06a7, 0xc19bf174,
    0xe49b69c1, 0xefbe4786, 0x0fc19dc6, 0x240ca1cc, 0x2de92c6f, 0x4a7484aa, 0x5cb0a9dc, 0x76f988da,
    0x983e5152, 0xa831c66d, 0xb00327c8, 0xbf597fc7, 0xc6e00bf3, 0xd5a79147, 0x06ca6351, 0x14292967,
    0x27b70a85, 0x2e1b2138, 0x4d2c6dfc, 0x53380d13, 0x650a7354, 0x766a0abb, 0x81c2c92e, 0x92722c85,
    0xa2bfe8a1, 0xa81a664b, 0xc24b8b70, 0xc76c51a3, 0xd192e819, 0xd6990624, 0xf40e3585, 0x106aa070,
    0x19a4c116, 0x1e376c08, 0x2748774c, 0x34b0bcb5, 0x391c0cb3, 0x4ed8aa4a, 0x5b9cca4f, 0x682e6ff3,
    0x748f82ee, 0x78a5636f, 0x84c87814, 0x8cc70208, 0x90befffa, 0xa4506ceb, 0xbef9a3f7, 0xc67178f2
  ]);

  /**
   * Compute FIPS 180-4 SHA-256 hex digest from a Uint8Array.
   * @param {Uint8Array} bytes
   * @returns {string}
   */
  function sha256Bytes(bytes) {
    var len = bytes.length;
    var bitLenHi = Math.floor((len * 8) / 0x100000000);
    var bitLenLo = (len * 8) >>> 0;
    var padLen = (len + 9 + 63) & ~63;
    var msg = new Uint8Array(padLen);
    msg.set(bytes);
    msg[len] = 0x80;

    var dv = new DataView(msg.buffer);
    dv.setUint32(padLen - 8, bitLenHi, false);
    dv.setUint32(padLen - 4, bitLenLo, false);

    var h0 = 0x6a09e667, h1 = 0xbb67ae85, h2 = 0x3c6ef372, h3 = 0xa54ff53a;
    var h4 = 0x510e527f, h5 = 0x9b05688c, h6 = 0x1f83d9ab, h7 = 0x5be0cd19;
    var w = new Uint32Array(64);

    for (var offset = 0; offset < padLen; offset += 64) {
      var i;
      for (i = 0; i < 16; i++) {
        w[i] = dv.getUint32(offset + i * 4, false);
      }
      for (i = 16; i < 64; i++) {
        var s0 = ((w[i - 15] >>> 7) | (w[i - 15] << 25)) ^ ((w[i - 15] >>> 18) | (w[i - 15] << 14)) ^ (w[i - 15] >>> 3);
        var s1 = ((w[i - 2] >>> 17) | (w[i - 2] << 15)) ^ ((w[i - 2] >>> 19) | (w[i - 2] << 13)) ^ (w[i - 2] >>> 10);
        w[i] = (w[i - 16] + s0 + w[i - 7] + s1) >>> 0;
      }

      var a = h0, b = h1, c = h2, d = h3, e = h4, f = h5, g = h6, h = h7;
      for (i = 0; i < 64; i++) {
        var S1 = ((e >>> 6) | (e << 26)) ^ ((e >>> 11) | (e << 21)) ^ ((e >>> 25) | (e << 7));
        var ch = (e & f) ^ (~e & g);
        var t1 = (h + S1 + ch + SHA256_K[i] + w[i]) >>> 0;
        var S0 = ((a >>> 2) | (a << 30)) ^ ((a >>> 13) | (a << 19)) ^ ((a >>> 22) | (a << 10));
        var maj = (a & b) ^ (a & c) ^ (b & c);
        var t2 = (S0 + maj) >>> 0;

        h = g; g = f; f = e; e = (d + t1) >>> 0;
        d = c; c = b; b = a; a = (t1 + t2) >>> 0;
      }

      h0 = (h0 + a) >>> 0; h1 = (h1 + b) >>> 0; h2 = (h2 + c) >>> 0; h3 = (h3 + d) >>> 0;
      h4 = (h4 + e) >>> 0; h5 = (h5 + f) >>> 0; h6 = (h6 + g) >>> 0; h7 = (h7 + h) >>> 0;
    }

    var out = [h0, h1, h2, h3, h4, h5, h6, h7];
    var hex = "";
    for (var j = 0; j < 8; j++) {
      hex += ("00000000" + out[j].toString(16)).slice(-8);
    }
    return hex;
  }

  /** @param {string} str */
  function utf8Bytes(str) {
    if (typeof TextEncoder !== "undefined") {
      return new TextEncoder().encode(str);
    }
    var arr = [];
    for (var i = 0; i < str.length; i++) {
      var c = str.charCodeAt(i);
      if (c < 0x80) arr.push(c);
      else if (c < 0x800) arr.push(0xc0 | (c >> 6), 0x80 | (c & 0x3f));
      else arr.push(0xe0 | (c >> 12), 0x80 | ((c >> 6) & 0x3f), 0x80 | (c & 0x3f));
    }
    return new Uint8Array(arr);
  }

  /** @param {string} hex */
  function hexToBytes(hex) {
    var out = new Uint8Array(hex.length / 2);
    for (var i = 0; i < out.length; i++) {
      out[i] = parseInt(hex.substr(i * 2, 2), 16);
    }
    return out;
  }

  /**
   * RFC-8785 JCS-compatible canonical JSON serialization.
   * @param {any} val
   * @returns {string}
   */
  function canonicalJson(val) {
    if (val === null || typeof val === "boolean") return JSON.stringify(val);
    if (typeof val === "number") {
      if (!isFinite(val)) { throw new RangeError("RFC 8785 JCS forbids non-finite number: " + String(val)); }
      if (Object.is(val, -0) || val === 0) return "0";
      return String(val);
    }
    if (typeof val === "string") return JSON.stringify(val);
    if (Array.isArray(val)) {
      return "[" + val.map(canonicalJson).join(",") + "]";
    }
    var keys = Object.keys(val).sort();
    var parts = [];
    for (var i = 0; i < keys.length; i++) {
      parts.push(JSON.stringify(keys[i]) + ":" + canonicalJson(val[keys[i]]));
    }
    return "{" + parts.join(",") + "}";
  }

  /**
   * RFC-6962 domain-separated Merkle leaf hash: SHA-256(0x00 || UTF8(JCS(obj))).
   * @param {any} obj
   * @returns {string}
   */
  function hashLeaf(obj) {
    var payload = utf8Bytes(canonicalJson(obj));
    var buf = new Uint8Array(1 + payload.length);
    buf[0] = 0x00;
    buf.set(payload, 1);
    return sha256Bytes(buf);
  }

  /**
   * RFC-6962 domain-separated internal node hash: SHA-256(0x01 || left || right).
   * @param {string} leftHex
   * @param {string} rightHex
   * @returns {string}
   */
  function hashNode(leftHex, rightHex) {
    var left = hexToBytes(leftHex);
    var right = hexToBytes(rightHex);
    var buf = new Uint8Array(1 + left.length + right.length);
    buf[0] = 0x01;
    buf.set(left, 1);
    buf.set(right, 1 + left.length);
    return sha256Bytes(buf);
  }

  /**
   * Recompute an O(log N) Merkle inclusion proof step-by-step.
   * @param {object} claimObj
   * @param {Array<{side: string, hash: string}>} merklePath
   * @param {string} expectedRoot
   */
  function traceMerkleProof(claimObj, merklePath, expectedRoot) {
    var leaf = hashLeaf(claimObj);
    var steps = [{
      level: 0,
      label: "Leaf 0x00",
      hash: leaf,
      siblingSide: null,
      siblingHash: null
    }];
    var cur = leaf;
    for (var i = 0; i < merklePath.length; i++) {
      var step = merklePath[i];
      cur = step.side === "right" ? hashNode(cur, step.hash) : hashNode(step.hash, cur);
      steps.push({
        level: i + 1,
        label: i === merklePath.length - 1 ? "Root L" + (i + 1) : "Node L" + (i + 1),
        hash: cur,
        siblingSide: step.side,
        siblingHash: step.hash
      });
    }
    return {
      leafHash: leaf,
      computedRoot: cur,
      verified: cur === expectedRoot,
      steps: steps
    };
  }

  /** Authentic Golden Close VCP v1 evidence root & close digest (seed 42). */
  var ANCHORED_ROOT = "17a06db4ea1faa22e33709287604718156f37bd97f13803c771ecf1fbb9f4eb2";
  var CLOSE_DIGEST  = "33e026c73aa706d02dc1e07e2f883679c36131a9d3e9b9c98e9bbb3e85d8ee68";
  var REDACTED_FIELDS = [
    "customer_names",
    "customer_dms",
    "reviews",
    "other_claims",
    "supplier_pricing",
    "order_line_items"
  ];

  var GOLDEN_PROOFS = {
    "kpi:true_profit": {
      label: "True Profit",
      unitPrefix: "$",
      unitSuffix: "",
      tamperDeltaSmall: 1,
      tamperDeltaLarge: 50,
      leaf_index: 12,
      claim: {
        claim_id: "kpi:true_profit",
        kind: "kpi",
        metric: "true_profit",
        value: 169.09,
        citation: "[close:kpis]",
        source_file: "",
        line: null
      },
      merkle_path: [
        { side: "right", hash: "8ee2f5fca487bbee6ac7aa733ef4af82db1d335fd690056357d70cbcac0e59cb" },
        { side: "right", hash: "9145f03cfb3ab86f32cc22ee4b811a3803f9ccddbdfb2274760d9038cd175dd2" },
        { side: "left",  hash: "69dd4a477993b0e5560d2350bdc117173eb215024395c791f2eb1fed86d7cfca" },
        { side: "left",  hash: "6018951986543e00aef696c935c769e7dfcca4cf1b5b481b5ca69439d98caa29" },
        { side: "right", hash: "dc0723b609487b4c620f04b7c310bf5f3d4ad7d71ed3983aa10774d40d4c73cd" },
        { side: "right", hash: "e3d832edef0c9bbca430a08c9dc699d2b9c735d480af565f1df83847e72ac235" }
      ]
    },
    "kpi:gmv": {
      label: "Gross Sales (GMV)",
      unitPrefix: "$",
      unitSuffix: "",
      tamperDeltaSmall: 1,
      tamperDeltaLarge: 100,
      leaf_index: 6,
      claim: {
        claim_id: "kpi:gmv",
        kind: "kpi",
        metric: "gmv",
        value: 274,
        citation: "[close:kpis]",
        source_file: "",
        line: null
      },
      merkle_path: [
        { side: "right", hash: "0b6b5c61b72c37938caf2aa965513ffd2ba044ffebee84b2e02e5b961b498b35" },
        { side: "left",  hash: "ecc90fa4853b0806fe4707507a03a84b96d3afff89663efa93e68d530630c974" },
        { side: "left",  hash: "3f390c5f73909c9b01337a27f9ce0154442ef6f6e4b153a0c5d528ef1aae2a2b" },
        { side: "right", hash: "59e93aaca23580e7f136fc1437db2dacc168e7152b2318e0c3b4f084b9b822ea" },
        { side: "right", hash: "dc0723b609487b4c620f04b7c310bf5f3d4ad7d71ed3983aa10774d40d4c73cd" },
        { side: "right", hash: "e3d832edef0c9bbca430a08c9dc699d2b9c735d480af565f1df83847e72ac235" }
      ]
    },
    "kpi:margin_pct": {
      label: "Profit Margin",
      unitPrefix: "",
      unitSuffix: "%",
      tamperDeltaSmall: 0.5,
      tamperDeltaLarge: 10,
      leaf_index: 7,
      claim: {
        claim_id: "kpi:margin_pct",
        kind: "kpi",
        metric: "margin_pct",
        value: 61.7,
        citation: "[close:kpis]",
        source_file: "",
        line: null
      },
      merkle_path: [
        { side: "left",  hash: "bacf6ef5786fd9a073d885940f76610d7bb50fbb3f9918adcef3d87b1c166516" },
        { side: "left",  hash: "ecc90fa4853b0806fe4707507a03a84b96d3afff89663efa93e68d530630c974" },
        { side: "left",  hash: "3f390c5f73909c9b01337a27f9ce0154442ef6f6e4b153a0c5d528ef1aae2a2b" },
        { side: "right", hash: "59e93aaca23580e7f136fc1437db2dacc168e7152b2318e0c3b4f084b9b822ea" },
        { side: "right", hash: "dc0723b609487b4c620f04b7c310bf5f3d4ad7d71ed3983aa10774d40d4c73cd" },
        { side: "right", hash: "e3d832edef0c9bbca430a08c9dc699d2b9c735d480af565f1df83847e72ac235" }
      ]
    },
    "kpi:orders": {
      label: "Order Count",
      unitPrefix: "",
      unitSuffix: " orders",
      tamperDeltaSmall: 1,
      tamperDeltaLarge: 12,
      leaf_index: 10,
      claim: {
        claim_id: "kpi:orders",
        kind: "kpi",
        metric: "orders",
        value: 8,
        citation: "[close:kpis]",
        source_file: "",
        line: null
      },
      merkle_path: [
        { side: "right", hash: "756fb78043803984ed0912ce775b11176de61a028fa7f8cdb1786a446d191cd5" },
        { side: "left",  hash: "4146aab1bd26d070359d844ceb85afe4dd2d5b80a91b70b8de4eacba0deca55f" },
        { side: "right", hash: "e606b08541c239543ba1dae0f767b804fc3a31d27c80125eae4504138dafb947" },
        { side: "left",  hash: "6018951986543e00aef696c935c769e7dfcca4cf1b5b481b5ca69439d98caa29" },
        { side: "right", hash: "dc0723b609487b4c620f04b7c310bf5f3d4ad7d71ed3983aa10774d40d4c73cd" },
        { side: "right", hash: "e3d832edef0c9bbca430a08c9dc699d2b9c735d480af565f1df83847e72ac235" }
      ]
    }
  };

  /**
   * Build a downloadable, accountant-verifiable VCP v1 disclosure_proof.json object.
   * @param {string} claimId
   * @param {number} currentValue
   */
  function buildDownloadableCertificate(claimId, currentValue) {
    var entry = GOLDEN_PROOFS[claimId];
    if (!entry) return null;
    var candidate = {
      claim_id: entry.claim.claim_id,
      kind: entry.claim.kind,
      metric: entry.claim.metric,
      value: currentValue,
      citation: entry.claim.citation,
      source_file: entry.claim.source_file,
      line: entry.claim.line
    };
    var trace = traceMerkleProof(candidate, entry.merkle_path, ANCHORED_ROOT);
    return {
      vcp_version: "vcp-1.0",
      claim: candidate,
      leaf_index: entry.leaf_index,
      leaf_hash: trace.leafHash,
      merkle_path: entry.merkle_path,
      evidence_root: ANCHORED_ROOT,
      close_digest: CLOSE_DIGEST,
      shop: "our shop",
      date: "2026-12-17",
      verified: trace.verified,
      total_claims_in_close: 44,
      redacted_fields: REDACTED_FIELDS
    };
  }

  var api = {
    sha256Bytes: sha256Bytes,
    canonicalJson: canonicalJson,
    hashLeaf: hashLeaf,
    hashNode: hashNode,
    traceMerkleProof: traceMerkleProof,
    buildDownloadableCertificate: buildDownloadableCertificate,
    GOLDEN_PROOFS: GOLDEN_PROOFS,
    ANCHORED_ROOT: ANCHORED_ROOT,
    CLOSE_DIGEST: CLOSE_DIGEST,
    REDACTED_FIELDS: REDACTED_FIELDS
  };

  if (typeof module !== "undefined" && module.exports) {
    module.exports = api;
  } else {
    rootScope.OmniVCP = api;
    rootScope.OmniShowcaseCrypto = api;
  }
})(typeof window !== "undefined" ? window : globalThis);
