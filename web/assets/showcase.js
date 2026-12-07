/* ==========================================================================
   Omni-One v2.1 — Flagship Showcase Interactive Engine
   Pure Vanilla JS · Zero Dependencies · Real FIPS 180-4 SHA-256 / RFC-6962
   ========================================================================== */
(function () {
  "use strict";

  /* ------------------------------------------------------------------------
     1. Pure-JS FIPS 180-4 SHA-256 + RFC-8785 JCS + RFC-6962 Merkle Engine
        Bit-exact parity with src/omni_one/core/proof.py
     ------------------------------------------------------------------------ */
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

  function sha256Bytes(bytes) {
    var len = bytes.length;
    var bitLenHi = Math.floor((len * 8) / 0x100000000);
    var bitLenLo = (len * 8) >>> 0;
    var padLen = ((len + 9 + 63) & ~63);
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
        var temp1 = (h + S1 + ch + SHA256_K[i] + w[i]) >>> 0;
        var S0 = ((a >>> 2) | (a << 30)) ^ ((a >>> 13) | (a << 19)) ^ ((a >>> 22) | (a << 10));
        var maj = (a & b) ^ (a & c) ^ (b & c);
        var temp2 = (S0 + maj) >>> 0;

        h = g; g = f; f = e; e = (d + temp1) >>> 0;
        d = c; c = b; b = a; a = (temp1 + temp2) >>> 0;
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

  function hexToBytes(hex) {
    var out = new Uint8Array(hex.length / 2);
    for (var i = 0; i < out.length; i++) {
      out[i] = parseInt(hex.substr(i * 2, 2), 16);
    }
    return out;
  }

  function canonicalJson(val) {
    if (val === null || typeof val === "boolean") return JSON.stringify(val);
    if (typeof val === "number") {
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

  function hashLeaf(obj) {
    var payload = utf8Bytes(canonicalJson(obj));
    var buf = new Uint8Array(1 + payload.length);
    buf[0] = 0x00;
    buf.set(payload, 1);
    return sha256Bytes(buf);
  }

  function hashNode(leftHex, rightHex) {
    var left = hexToBytes(leftHex);
    var right = hexToBytes(rightHex);
    var buf = new Uint8Array(1 + left.length + right.length);
    buf[0] = 0x01;
    buf.set(left, 1);
    buf.set(right, 1 + left.length);
    return sha256Bytes(buf);
  }

  function traceMerkleProof(claimObj, merklePath, expectedRoot) {
    var leaf = hashLeaf(claimObj);
    var steps = [{
      level: 0,
      label: "Leaf",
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
        label: i === merklePath.length - 1 ? "Root" : "L" + (i + 1),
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

  /* ------------------------------------------------------------------------
     2. Authentic Golden Close VCP Proofs (from omni-one prove --demo)
        All four claims anchor to evidence_root f4d24d2d637b...049e6d
     ------------------------------------------------------------------------ */
  var ANCHORED_ROOT = "f4d24d2d637b04f731327ec81b6313491a271765ddc25095430c6d8dfb049e6d";
  var GOLDEN_PROOFS = {
    "kpi:true_profit": {
      label: "True Profit",
      unitPrefix: "$",
      unitSuffix: "",
      tamperDeltaSmall: 1,
      tamperDeltaLarge: 50,
      leaf_index: 10,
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
        { side: "left",  hash: "ed6dce481393be362159deca3f317b9b6ed07b22a1be22d4ea93e4d243e80bd7" },
        { side: "right", hash: "868a3d053e62e7be872cbe1505b4c244f30933e0904409c62d729994ccee284f" },
        { side: "left",  hash: "1dc3ccdfc391d82ffe6f62eaaa2cfd9ebbb83e40809117a60d3eb90d3c7c1138" },
        { side: "right", hash: "675c96f1c724eb8e8397ffd200604983b9f2c4deeb8fd72c12456203824dcfcf" },
        { side: "right", hash: "30d4b21f95ebef10883889582a50b347a25521d76716b59e7fe830c835b16ff5" }
      ]
    },
    "kpi:gmv": {
      label: "Gross Sales (GMV)",
      unitPrefix: "$",
      unitSuffix: "",
      tamperDeltaSmall: 1,
      tamperDeltaLarge: 100,
      leaf_index: 4,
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
        { side: "right", hash: "4146aab1bd26d070359d844ceb85afe4dd2d5b80a91b70b8de4eacba0deca55f" },
        { side: "left",  hash: "3f390c5f73909c9b01337a27f9ce0154442ef6f6e4b153a0c5d528ef1aae2a2b" },
        { side: "right", hash: "9a896f3f95dd724e92941217d00bace271dd45b0b370626fe3a1b325cc5fd3af" },
        { side: "right", hash: "675c96f1c724eb8e8397ffd200604983b9f2c4deeb8fd72c12456203824dcfcf" },
        { side: "right", hash: "30d4b21f95ebef10883889582a50b347a25521d76716b59e7fe830c835b16ff5" }
      ]
    },
    "kpi:margin_pct": {
      label: "Profit Margin",
      unitPrefix: "",
      unitSuffix: "%",
      tamperDeltaSmall: 0.5,
      tamperDeltaLarge: 10,
      leaf_index: 5,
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
        { side: "right", hash: "4146aab1bd26d070359d844ceb85afe4dd2d5b80a91b70b8de4eacba0deca55f" },
        { side: "left",  hash: "3f390c5f73909c9b01337a27f9ce0154442ef6f6e4b153a0c5d528ef1aae2a2b" },
        { side: "right", hash: "9a896f3f95dd724e92941217d00bace271dd45b0b370626fe3a1b325cc5fd3af" },
        { side: "right", hash: "675c96f1c724eb8e8397ffd200604983b9f2c4deeb8fd72c12456203824dcfcf" },
        { side: "right", hash: "30d4b21f95ebef10883889582a50b347a25521d76716b59e7fe830c835b16ff5" }
      ]
    },
    "kpi:orders": {
      label: "Order Count",
      unitPrefix: "",
      unitSuffix: " orders",
      tamperDeltaSmall: 1,
      tamperDeltaLarge: 12,
      leaf_index: 8,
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
        { side: "right", hash: "d77f1f1bd30907dcb46d99d6b4e8ad8f81d17b51a4c54408a64ce88bee29f11c" },
        { side: "right", hash: "868a3d053e62e7be872cbe1505b4c244f30933e0904409c62d729994ccee284f" },
        { side: "left",  hash: "1dc3ccdfc391d82ffe6f62eaaa2cfd9ebbb83e40809117a60d3eb90d3c7c1138" },
        { side: "right", hash: "675c96f1c724eb8e8397ffd200604983b9f2c4deeb8fd72c12456203824dcfcf" },
        { side: "right", hash: "30d4b21f95ebef10883889582a50b347a25521d76716b59e7fe830c835b16ff5" }
      ]
    }
  };

  /* Expose verifier globally for automated Node/browser parity tests */
  if (typeof window !== "undefined") {
    window.OmniShowcaseCrypto = {
      sha256Bytes: sha256Bytes,
      canonicalJson: canonicalJson,
      hashLeaf: hashLeaf,
      hashNode: hashNode,
      traceMerkleProof: traceMerkleProof,
      GOLDEN_PROOFS: GOLDEN_PROOFS,
      ANCHORED_ROOT: ANCHORED_ROOT
    };
  }
  if (typeof module !== "undefined" && module.exports) {
    module.exports = {
      sha256Bytes: sha256Bytes,
      canonicalJson: canonicalJson,
      hashLeaf: hashLeaf,
      hashNode: hashNode,
      traceMerkleProof: traceMerkleProof,
      GOLDEN_PROOFS: GOLDEN_PROOFS,
      ANCHORED_ROOT: ANCHORED_ROOT
    };
    return;
  }

  /* ------------------------------------------------------------------------
     3. Toast & Clipboard Utilities
     ------------------------------------------------------------------------ */
  var toastEl = document.getElementById("showcaseToast");
  var toastTimer = null;

  function showToast(message) {
    if (!toastEl) return;
    toastEl.textContent = message;
    toastEl.classList.add("show");
    if (toastTimer) clearTimeout(toastTimer);
    toastTimer = setTimeout(function () {
      toastEl.classList.remove("show");
    }, 2000);
  }

  function copyText(text) {
    if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(text).then(function () {
        showToast("Copied — " + text);
      }).catch(function () { fallbackCopy(text); });
    } else {
      fallbackCopy(text);
    }
  }

  function fallbackCopy(text) {
    var ta = document.createElement("textarea");
    ta.value = text;
    ta.style.position = "fixed";
    ta.style.opacity = "0";
    document.body.appendChild(ta);
    ta.select();
    try {
      document.execCommand("copy");
      showToast("Copied — " + text);
    } catch (e) {
      showToast("Select and copy: " + text);
    }
    document.body.removeChild(ta);
  }

  document.addEventListener("click", function (ev) {
    var btn = ev.target.closest("[data-copy]");
    if (!btn) return;
    var val = btn.getAttribute("data-copy");
    if (val) copyText(val);
  });

  /* ------------------------------------------------------------------------
     4. Theme & Mobile Navigation
     ------------------------------------------------------------------------ */
  var root = document.documentElement;
  var themeBtn = document.getElementById("themeToggleBtn");

  function applyTheme(mode) {
    root.setAttribute("data-theme", mode);
    if (themeBtn) {
      themeBtn.setAttribute("aria-label", mode === "dark" ? "Switch to Archival Ivory light mode" : "Switch to Obsidian Vault dark mode");
      themeBtn.textContent = mode === "dark" ? "☀" : "☾";
    }
  }

  try {
    var savedTheme = localStorage.getItem("omni_showcase_theme");
    if (savedTheme === "dark" || savedTheme === "light") {
      applyTheme(savedTheme);
    } else {
      applyTheme("light");
    }
  } catch (e) {
    applyTheme("light");
  }

  if (themeBtn) {
    themeBtn.addEventListener("click", function () {
      var next = root.getAttribute("data-theme") === "dark" ? "light" : "dark";
      applyTheme(next);
      try { localStorage.setItem("omni_showcase_theme", next); } catch (e) {}
    });
  }

  var navToggle = document.getElementById("navToggleBtn");
  var navLinks = document.getElementById("primaryNavLinks");
  if (navToggle && navLinks) {
    navToggle.addEventListener("click", function () {
      var isOpen = navLinks.classList.toggle("open");
      navToggle.setAttribute("aria-expanded", String(isOpen));
    });
    navLinks.addEventListener("click", function (ev) {
      if (ev.target.tagName === "A") {
        navLinks.classList.remove("open");
        navToggle.setAttribute("aria-expanded", "false");
      }
    });
  }

  /* ------------------------------------------------------------------------
     5. Chapter III — Interactive Live Cryptographic Proof & Tamper Lab
     ------------------------------------------------------------------------ */
  var activeClaimId = "kpi:true_profit";
  var claimTabsEl = document.getElementById("proofClaimTabs");
  var claimValueInput = document.getElementById("proofClaimInput");
  var claimMetricLabel = document.getElementById("proofMetricLabel");
  var claimLeafIdxLabel = document.getElementById("proofLeafIdxLabel");
  var verdictSeal = document.getElementById("proofVerdictSeal");
  var verdictTitle = document.getElementById("proofVerdictTitle");
  var verdictSub = document.getElementById("proofVerdictSub");
  var verdictBadge = document.getElementById("proofVerdictBadge");
  var computedRootEl = document.getElementById("proofComputedRoot");
  var anchoredRootEl = document.getElementById("proofAnchoredRoot");
  var merkleLadderEl = document.getElementById("merkleLadder");
  var presetAuthenticBtn = document.getElementById("presetAuthenticBtn");
  var presetSmallTamperBtn = document.getElementById("presetSmallTamperBtn");
  var presetLargeTamperBtn = document.getElementById("presetLargeTamperBtn");

  function fmtHash(h, short) {
    if (!h) return "";
    return short ? h.slice(0, 14) + "…" + h.slice(-10) : h;
  }

  function renderProofLab(overrideValue) {
    var entry = GOLDEN_PROOFS[activeClaimId];
    if (!entry || !merkleLadderEl) return;

    var rawVal = typeof overrideValue === "number" && !isNaN(overrideValue)
      ? overrideValue
      : parseFloat(claimValueInput.value);
    if (isNaN(rawVal)) rawVal = entry.claim.value;

    var candidate = {
      claim_id: entry.claim.claim_id,
      kind: entry.claim.kind,
      metric: entry.claim.metric,
      value: rawVal,
      citation: entry.claim.citation,
      source_file: entry.claim.source_file,
      line: entry.claim.line
    };

    var res = traceMerkleProof(candidate, entry.merkle_path, ANCHORED_ROOT);
    var authentic = traceMerkleProof(entry.claim, entry.merkle_path, ANCHORED_ROOT);

    if (claimMetricLabel) {
      claimMetricLabel.textContent = entry.label + " (" + entry.claim.claim_id + ")";
    }
    if (claimLeafIdxLabel) {
      claimLeafIdxLabel.textContent = "Leaf #" + entry.leaf_index + " of 42 · Depth 6";
    }
    if (presetAuthenticBtn) {
      presetAuthenticBtn.textContent = "Authentic (" + entry.unitPrefix + entry.claim.value + entry.unitSuffix + ")";
    }
    if (presetSmallTamperBtn) {
      presetSmallTamperBtn.textContent = "Tamper +" + entry.unitPrefix + entry.tamperDeltaSmall + entry.unitSuffix;
    }
    if (presetLargeTamperBtn) {
      presetLargeTamperBtn.textContent = "Tamper +" + entry.unitPrefix + entry.tamperDeltaLarge + entry.unitSuffix;
    }

    if (verdictSeal) {
      verdictSeal.classList.toggle("tampered", !res.verified);
      verdictTitle.textContent = res.verified
        ? "VERIFIED — BIT-EXACT RFC-6962 MATCH"
        : "TAMPER DETECTED — MERKLE ROOT MISMATCH";
      verdictSub.textContent = res.verified
        ? "Recomputed SHA-256 root matches the sealed close digest across all 6 levels."
        : "Altering " + entry.claim.claim_id + " from " + entry.claim.value + " to " + rawVal + " invalidated every ancestor hash.";
      verdictBadge.textContent = res.verified ? "PASS" : "FAIL";
    }

    if (anchoredRootEl) {
      anchoredRootEl.textContent = ANCHORED_ROOT;
    }
    if (computedRootEl) {
      computedRootEl.textContent = res.computedRoot;
      computedRootEl.classList.toggle("match", res.verified);
      computedRootEl.classList.toggle("mismatch", !res.verified);
    }

    merkleLadderEl.innerHTML = "";
    for (var i = 0; i < res.steps.length; i++) {
      var st = res.steps[i];
      var refHash = authentic.steps[i] ? authentic.steps[i].hash : "";
      var diverged = st.hash !== refHash;
      var isRoot = i === res.steps.length - 1;

      var row = document.createElement("div");
      row.className = "merkle-step" +
        (isRoot ? " is-root" : "") +
        (isRoot && !res.verified ? " tampered" : "") +
        (!isRoot && diverged ? " is-tampered-node" : "");

      var lvl = document.createElement("div");
      lvl.className = "merkle-lvl";
      lvl.textContent = isRoot ? "Root L6" : (i === 0 ? "Leaf 0x00" : "Node L" + i);

      var hashLine = document.createElement("div");
      hashLine.className = "merkle-hash-line";
      hashLine.title = st.hash;
      hashLine.textContent = st.hash;

      var sib = document.createElement("div");
      sib.className = "merkle-sib";
      if (i === 0) {
        sib.textContent = "leaf #" + entry.leaf_index;
      } else {
        sib.textContent = (st.siblingSide === "right" ? "⊕ R:" : "L:") + fmtHash(st.siblingHash, true).slice(0, 10) + "…";
      }

      row.appendChild(lvl);
      row.appendChild(hashLine);
      row.appendChild(sib);
      merkleLadderEl.appendChild(row);
    }
  }

  if (claimTabsEl) {
    claimTabsEl.addEventListener("click", function (ev) {
      var btn = ev.target.closest("[data-claim]");
      if (!btn) return;
      activeClaimId = btn.getAttribute("data-claim");
      var all = claimTabsEl.querySelectorAll("[data-claim]");
      for (var i = 0; i < all.length; i++) {
        all[i].classList.toggle("active", all[i] === btn);
      }
      var entry = GOLDEN_PROOFS[activeClaimId];
      if (claimValueInput && entry) {
        claimValueInput.value = String(entry.claim.value);
      }
      renderProofLab();
    });
  }

  if (claimValueInput) {
    claimValueInput.addEventListener("input", function () {
      renderProofLab();
    });
  }

  if (presetAuthenticBtn) {
    presetAuthenticBtn.addEventListener("click", function () {
      var entry = GOLDEN_PROOFS[activeClaimId];
      claimValueInput.value = String(entry.claim.value);
      renderProofLab(entry.claim.value);
    });
  }
  if (presetSmallTamperBtn) {
    presetSmallTamperBtn.addEventListener("click", function () {
      var entry = GOLDEN_PROOFS[activeClaimId];
      var nextVal = Number((entry.claim.value + entry.tamperDeltaSmall).toFixed(2));
      claimValueInput.value = String(nextVal);
      renderProofLab(nextVal);
    });
  }
  if (presetLargeTamperBtn) {
    presetLargeTamperBtn.addEventListener("click", function () {
      var entry = GOLDEN_PROOFS[activeClaimId];
      var nextVal = Number((entry.claim.value + entry.tamperDeltaLarge).toFixed(2));
      claimValueInput.value = String(nextVal);
      renderProofLab(nextVal);
    });
  }

  renderProofLab();

  /* ------------------------------------------------------------------------
     6. Chapter IV — Interactive Safe-to-Spend Cash Studio
        Pure sidecar mirror of packs/tax_cash_reserve.py
     ------------------------------------------------------------------------ */
  var slGmv = document.getElementById("sliderGmv");
  var slIncomeTax = document.getElementById("sliderIncomeTax");
  var slSalesTax = document.getElementById("sliderSalesTax");
  var slRestock = document.getElementById("sliderRestock");
  var resetVaultBtn = document.getElementById("resetVaultBtn");

  var outGmv = document.getElementById("outGmv");
  var outIncomeTax = document.getElementById("outIncomeTax");
  var outSalesTax = document.getElementById("outSalesTax");
  var outRestock = document.getElementById("outRestock");

  var dirBanner = document.getElementById("directiveBanner");
  var dirStatus = document.getElementById("directiveStatus");
  var dirText = document.getElementById("directiveText");
  var mProfit = document.getElementById("metricTrueProfit");
  var mTaxVault = document.getElementById("metricTaxVault");
  var mSafeSpend = document.getElementById("metricSafeSpend");
  var mQuarterly = document.getElementById("metricQuarterly");
  var waterfallSvg = document.getElementById("waterfallSvg");

  function fmtUsd(n) {
    var sign = n < 0 ? "−$" : "$";
    return sign + Math.abs(n).toFixed(2);
  }

  function renderCashStudio() {
    if (!slGmv || !waterfallSvg) return;
    var gmv = parseFloat(slGmv.value);
    var incRate = parseFloat(slIncomeTax.value);
    var salesRate = parseFloat(slSalesTax.value);
    var restock = parseFloat(slRestock.value);

    // Golden Demo exact cost ratios (fees 6.0985%, ship 8.7591%, cogs 23.4307%)
    var isGoldenGmv = Math.abs(gmv - 274) < 0.01;
    var fees = isGoldenGmv ? 16.71 : Number((gmv * (16.71 / 274)).toFixed(2));
    var shipping = isGoldenGmv ? 24.00 : Number((gmv * (24.00 / 274)).toFixed(2));
    var cogs = isGoldenGmv ? 64.20 : Number((gmv * (64.20 / 274)).toFixed(2));
    var trueProfit = Number((gmv - fees - shipping - cogs).toFixed(2));

    var salesEscrow = Number((gmv * (salesRate / 100)).toFixed(2));
    var incomeReserve = Number((Math.max(0, trueProfit) * (incRate / 100)).toFixed(2));
    var totalTax = Number((salesEscrow + incomeReserve).toFixed(2));
    var safeToSpend = Number((trueProfit - totalTax - restock).toFixed(2));
    var quarterlyProj = Number((totalTax * (91.25 / 7)).toFixed(2));
    var disputeBuffer = isGoldenGmv ? 102.75 : Number((gmv * 0.12).toFixed(2));
    var afterRisk = Number((safeToSpend - disputeBuffer).toFixed(2));

    outGmv.textContent = fmtUsd(gmv);
    outIncomeTax.textContent = incRate.toFixed(0) + "%";
    outSalesTax.textContent = salesRate.toFixed(1) + "%";
    outRestock.textContent = fmtUsd(restock);

    mProfit.textContent = fmtUsd(trueProfit);
    mTaxVault.textContent = fmtUsd(totalTax);
    mSafeSpend.textContent = fmtUsd(safeToSpend);
    mQuarterly.textContent = fmtUsd(quarterlyProj);

    mSafeSpend.className = "vmetric-v tabular " + (safeToSpend < 0 ? "bad" : (afterRisk < 0 ? "warn" : "safe"));

    var status = "HEALTHY";
    var bannerClass = "directive-banner";
    if (safeToSpend < 0) {
      status = "DEFICIT";
      bannerClass += " deficit";
    } else if (afterRisk < 0) {
      status = "TIGHT · DISPUTE BUFFER " + fmtUsd(disputeBuffer);
      bannerClass += " tight";
    } else {
      status = "HEALTHY · BUFFER COVERED";
    }
    dirBanner.className = bannerClass;
    dirStatus.textContent = status;
    dirText.textContent = totalTax > 0
      ? "Move " + fmtUsd(totalTax) + " to Tax Sub-Account today · Safe owner draw: " + fmtUsd(safeToSpend)
      : "Tax rate 0% · Safe owner draw before taxes: " + fmtUsd(safeToSpend);

    // Build crisp proportional SVG waterfall
    var bars = [
      { label: "Gross GMV",   start: 0,                                  end: gmv,                                         delta: gmv,          kind: "neutral" },
      { label: "Fees",        start: gmv - fees,                         end: gmv,                                         delta: -fees,        kind: "deduct" },
      { label: "Shipping",    start: gmv - fees - shipping,              end: gmv - fees,                                  delta: -shipping,    kind: "deduct" },
      { label: "COGS",        start: trueProfit,                         end: gmv - fees - shipping,                       delta: -cogs,        kind: "deduct" },
      { label: "True Profit", start: 0,                                  end: trueProfit,                                  delta: trueProfit,   kind: "subtotal" },
      { label: "Tax Vault",   start: trueProfit - totalTax,              end: trueProfit,                                  delta: -totalTax,    kind: "deduct" },
      { label: "Restock",     start: safeToSpend,                        end: trueProfit - totalTax,                       delta: -restock,     kind: "deduct" },
      { label: "Safe Spend",  start: Math.min(0, safeToSpend),           end: Math.max(0, safeToSpend),                    delta: safeToSpend,  kind: safeToSpend >= 0 ? "safe" : "deficit" }
    ];

    var W = 640, H = 290, padL = 26, padR = 16, padT = 34, padB = 48;
    var maxVal = Math.max(gmv * 1.06, 50);
    var minVal = Math.min(0, safeToSpend * 1.18);
    var span = maxVal - minVal;
    var plotH = H - padT - padB;
    var plotW = W - padL - padR;

    function yPos(v) {
      return padT + ((maxVal - v) / span) * plotH;
    }

    var zeroY = yPos(0);
    var colW = plotW / bars.length;
    var barW = Math.min(48, colW * 0.62);

    var svgParts = [];
    // Baseline at zero
    svgParts.push('<line x1="' + padL + '" y1="' + zeroY.toFixed(1) + '" x2="' + (W - padR) + '" y2="' + zeroY.toFixed(1) + '" stroke="currentColor" stroke-opacity="0.22" stroke-width="1"/>');

    for (var i = 0; i < bars.length; i++) {
      var b = bars[i];
      var cx = padL + i * colW + colW / 2;
      var x = cx - barW / 2;
      var yTop = yPos(Math.max(b.start, b.end));
      var yBot = yPos(Math.min(b.start, b.end));
      var bh = Math.max(3, yBot - yTop);

      var fill = "var(--ink-secondary)";
      var textFill = "var(--ink)";
      if (b.kind === "deduct") { fill = "var(--copper)"; textFill = "var(--copper)"; }
      else if (b.kind === "subtotal") { fill = "var(--brass)"; textFill = "var(--ink)"; }
      else if (b.kind === "safe") { fill = "var(--emerald)"; textFill = "var(--emerald)"; }
      else if (b.kind === "deficit") { fill = "var(--crimson)"; textFill = "var(--crimson)"; }

      // Hairline connector from previous bar
      if (i > 0 && b.kind !== "subtotal" && b.kind !== "safe" && b.kind !== "deficit") {
        var prevX = padL + (i - 1) * colW + colW / 2 + barW / 2;
        var connY = yPos(b.end);
        svgParts.push('<line x1="' + prevX.toFixed(1) + '" y1="' + connY.toFixed(1) + '" x2="' + x.toFixed(1) + '" y2="' + connY.toFixed(1) + '" stroke="currentColor" stroke-opacity="0.18" stroke-dasharray="2 3" stroke-width="1"/>');
      }

      svgParts.push('<rect x="' + x.toFixed(1) + '" y="' + yTop.toFixed(1) + '" width="' + barW.toFixed(1) + '" height="' + bh.toFixed(1) + '" rx="4" fill="' + fill + '" fill-opacity="' + (b.kind === "deduct" ? "0.84" : "0.94") + '"/>');

      var valLabel = (b.kind === "deduct" && b.delta < 0 ? "−$" + Math.abs(b.delta).toFixed(0) : fmtUsd(b.delta));
      if (Math.abs(b.delta) < 1000 && b.kind !== "deduct") valLabel = fmtUsd(b.delta);
      else if (b.kind === "deduct") valLabel = b.delta === 0 ? "$0" : "−$" + Math.abs(b.delta).toFixed(2);

      svgParts.push('<text x="' + cx.toFixed(1) + '" y="' + (yTop - 9).toFixed(1) + '" text-anchor="middle" font-family="var(--mono)" font-size="11" font-weight="700" fill="' + textFill + '">' + valLabel + '</text>');
      svgParts.push('<text x="' + cx.toFixed(1) + '" y="' + (H - 18) + '" text-anchor="middle" font-family="var(--sans)" font-size="11.5" font-weight="600" fill="var(--ink-muted)">' + b.label + '</text>');
    }

    waterfallSvg.innerHTML = svgParts.join("");
  }

  [slGmv, slIncomeTax, slSalesTax, slRestock].forEach(function (el) {
    if (el) el.addEventListener("input", renderCashStudio);
  });

  if (resetVaultBtn) {
    resetVaultBtn.addEventListener("click", function () {
      slGmv.value = "274";
      slIncomeTax.value = "25";
      slSalesTax.value = "0";
      slRestock.value = "40";
      renderCashStudio();
      showToast("Reset to Golden Demo ($274.00 GMV → $86.82 Safe to Spend)");
    });
  }

  renderCashStudio();

  /* ------------------------------------------------------------------------
     7. Chapter V — Interactive Codebase Architecture Atlas
     ------------------------------------------------------------------------ */
  var ATLAS_LAYERS = [
    {
      id: "ingest",
      idx: "01",
      title: "Deterministic Ingestion & Omnichannel Parsers",
      badge: "10 Channels · Zero Cloud OCR",
      desc: "Normalizes dirty real-world seller exports—Shopify, Etsy, Amazon, TikTok Shop, WooCommerce, Square, Stripe, PayPal, WhatsApp/IG DMs, and photographed supplier invoices—into canonical typed events while preserving exact [file:line] citations on every single record.",
      invariant: "Every parsed event carries its verbatim source file and 1-indexed line number. Header aliasing and currency stripping are 100% fuzz-tested and offline.",
      modules: [
        { path: "packs/omnichannel.py", role: "Auto-detects 10 marketplace schemas with disambiguated header signatures" },
        { path: "packs/seller_parse.py", role: "Unified CSV, JSON, DM transcript & invoice parser emitting [file:line] provenance" },
        { path: "packs/vision_close.py", role: "Local Tesseract OCR receipt & supplier invoice ingestion ($0 API cost)" },
        { path: "core/layer_1_ingestion.py", role: "High-velocity streaming ingestion pipeline with deterministic row sorting" }
      ]
    },
    {
      id: "engines",
      idx: "02",
      title: "12 Autonomous Close Engines & Pure Sidecars",
      badge: "25 Domain Packs · Pure Sidecar Rule",
      desc: "Twelve domain-specific close engines compute P&L, SKU unit economics, refund leaks, cashflow runway, reorder urgency, and multi-shop rollups in pure Python. v2.1 adds six pure sidecar modules that read close outputs without ever mutating the golden accounting contract.",
      invariant: "Zero LLM arithmetic: SELLER_MAX_LLM_USD defaults to 0.0. Golden KPIs ($274.00 GMV → $169.09 True Profit) are regression-pinned in CI across Python 3.10–3.12.",
      modules: [
        { path: "packs/seller_close.py", role: "Flagship daily close orchestrator emitting 8-file bundle + morning_brief.html" },
        { path: "packs/unit_economics.py", role: "Per-SKU landed margin, velocity, stockout horizon & lever ranking" },
        { path: "packs/tax_cash_reserve.py", role: "Pure sidecar translating accrual profit into Safe-to-Spend & IRS quarterly vault" },
        { path: "packs/digest_html.py", role: "Self-contained printable HTML brief with 3 inline SVG charts & mailto: POs" }
      ]
    },
    {
      id: "vcp",
      idx: "03",
      title: "Verifiable Close Protocol (VCP v1) & Storage",
      badge: "RFC-6962 · RFC-8785 JCS",
      desc: "Cryptographically seals every close with an inputs_root over raw files, an evidence_root Merkle tree over all extracted claims, a canonical close_digest, and a longitudinal chain_hash. Lock-free atomic JSON snapshots run alongside DuckDB WAL backoff.",
      invariant: "Bit-for-bit SHA-256 parity between Python core/proof.py and Pure-JS browser verifiers, enforced in automated Node.js + pytest cross-language tests.",
      modules: [
        { path: "core/proof.py", role: "RFC-6962 domain-separated Merkle trees, RFC-8785 JCS normalization & verifier" },
        { path: "packs/proof_card.py", role: "Zero-PII O(log N) selective-disclosure JSON & standalone interactive HTML cert" },
        { path: "packs/action_checklist.py", role: "Lock-free atomic Done-list persistence under data/checklists/&lt;slug&gt;.json" },
        { path: "infra/store.py", role: "DuckDB lock-retry storage paired with atomic lock-free latest close snapshots" }
      ]
    },
    {
      id: "surfaces",
      idx: "04",
      title: "Zero-Friction Adoption Surfaces",
      badge: "24 MCP Tools · CLI · REST · 3 PWAs",
      desc: "One engine, four native surfaces: an MCP v2.1 server for Claude/Cursor/Windsurf, a guided CLI with drop-folder watching, a FastAPI OpenAPI surface with Python + TypeScript SDKs, and zero-CDN offline Progressive Web Apps.",
      invariant: "Strict stdio stdout→stderr isolation in MCP mode, safe fail-closed JSON installer with .bak backups, and offline verification even over file://.",
      modules: [
        { path: "mcp_server.py", role: "24 tools (24/24 schemas), 6 resources/templates, 4 grounded zero-math prompts" },
        { path: "cli.py", role: "omni-one onboard, close, prove, digest, watch, checklist, done, mcp install" },
        { path: "api/ops.py & client.py", role: "12 close routes + 4 v2.1 sidecar endpoints with local/HTTP SDK parity" },
        { path: "web/close/ & web/accountant/", role: "Offline zero-CDN PWAs with Simple/CFO toggle & Pure-JS FIPS 180-4 verifier" }
      ]
    }
  ];

  var layerStackEl = document.getElementById("atlasLayerStack");
  var atlasDetailEl = document.getElementById("atlasDetailPanel");

  function renderAtlas(layerId) {
    var layer = ATLAS_LAYERS[0];
    for (var i = 0; i < ATLAS_LAYERS.length; i++) {
      if (ATLAS_LAYERS[i].id === layerId) { layer = ATLAS_LAYERS[i]; break; }
    }

    if (layerStackEl) {
      var btns = layerStackEl.querySelectorAll("[data-layer]");
      for (var j = 0; j < btns.length; j++) {
        var active = btns[j].getAttribute("data-layer") === layer.id;
        btns[j].classList.toggle("active", active);
        btns[j].setAttribute("aria-selected", String(active));
      }
    }

    if (!atlasDetailEl) return;
    var rowsHtml = layer.modules.map(function (m) {
      return '<tr><td class="module-path">' + m.path + '</td><td>' + m.role + '</td></tr>';
    }).join("");

    atlasDetailEl.innerHTML =
      '<div class="atlas-detail-head">' +
        '<div>' +
          '<div class="chapter-num" style="margin-bottom:0.3rem">Layer ' + layer.idx + ' · ' + layer.badge + '</div>' +
          '<h3>' + layer.title + '</h3>' +
        '</div>' +
      '</div>' +
      '<p class="atlas-detail-desc">' + layer.desc + '</p>' +
      '<table class="module-table">' +
        '<thead><tr><th>Module</th><th>Responsibility</th></tr></thead>' +
        '<tbody>' + rowsHtml + '</tbody>' +
      '</table>' +
      '<div class="invariant-box"><strong>Engineering Invariant</strong>' + layer.invariant + '</div>';
  }

  if (layerStackEl) {
    layerStackEl.addEventListener("click", function (ev) {
      var btn = ev.target.closest("[data-layer]");
      if (!btn) return;
      renderAtlas(btn.getAttribute("data-layer"));
    });
  }
  renderAtlas("ingest");

  /* ------------------------------------------------------------------------
     8. Chapter VI — Interactive MCP v2.1 & CLI Command Theater
     ------------------------------------------------------------------------ */
  var SESSIONS = {
    onboard: {
      cmd: "omni-one onboard",
      output:
        '<span class="hl-dim"># 60-second guided setup — creates inbox, runs first close, opens visual brief</span>\n' +
        '<span class="hl-ok">✓</span> Workspace ready: <span class="hl-key">~/omni-one-shop/inbox/</span>\n' +
        '<span class="hl-ok">✓</span> Golden close verified · GMV <span class="hl-ok">$274.00</span> · True Profit <span class="hl-ok">$169.09 (61.7%)</span>\n' +
        '<span class="hl-ok">✓</span> Tax Vault (25%): <span class="hl-key">Move $42.27 to Tax Sub-Account today</span>\n' +
        '<span class="hl-ok">✓</span> Urgent Restock: <span class="hl-key">Tote Bag Handmade ×10 ($40.00)</span> → Safe to Spend: <span class="hl-ok">$86.82</span>\n' +
        '<span class="hl-ok">✓</span> VCP v1 Proof sealed · root <span class="hl-dim">f4d24d2d637b…049e6d</span> (42 claims)\n' +
        '<span class="hl-ok">✓</span> Wrote 8 artifacts including <span class="hl-key">morning_brief.html</span> (25.7 KB · zero CDN)'
    },
    mcp: {
      cmd: "omni-one mcp install --client claude",
      output:
        '<span class="hl-dim"># Atomic config install (.bak backup) + 8-point stdio handshake</span>\n' +
        '<span class="hl-ok">✓</span> Installed server <span class="hl-key">omni-one</span> into Claude Desktop config\n' +
        '<span class="hl-dim">$ omni-one mcp inspect</span>\n' +
        '<span class="hl-ok">✓</span> Inspector: <span class="hl-ok">8/8 PASS</span> · 24 tools · 6 resources · 4 prompts\n\n' +
        '<span class="hl-dim">→ resources/read</span> {"uri": "<span class="hl-key">omni://shop/tax-reserve</span>"}\n' +
        '<span class="hl-dim">←</span> {"true_profit_usd": <span class="hl-ok">169.09</span>, "total_tax_reserve_usd": <span class="hl-key">42.27</span>,\n' +
        '   "safe_to_spend_from_period_usd": <span class="hl-ok">86.82</span>, "llm_arithmetic": <span class="hl-ok">false</span>}'
    },
    prove: {
      cmd: "omni-one prove ./close_today --claim kpi:true_profit --out lender_cert",
      output:
        '<span class="hl-dim"># O(log N) selective-disclosure proof — customer DMs & supplier costs stay redacted</span>\n' +
        '<span class="hl-ok">PROOF ISSUED</span> claim=<span class="hl-key">kpi:true_profit</span> · value=<span class="hl-ok">169.09</span> · merkle_depth=<span class="hl-ok">6</span>\n' +
        '  leaf_hash:     <span class="hl-dim">32d9823516903b3109cef33ca9b304bc…2cbca1c</span>\n' +
        '  evidence_root: <span class="hl-ok">f4d24d2d637b04f731327ec81b631349…b049e6d</span>\n' +
        '  redacted:      <span class="hl-dim">[customer_names, customer_dms, reviews, supplier_pricing]</span>\n' +
        '<span class="hl-ok">✓</span> Wrote <span class="hl-key">lender_cert.json</span> + offline <span class="hl-key">lender_cert.html</span> (with live $1 tamper test)'
    },
    watch: {
      cmd: "omni-one watch ./inbox --out ./closes --interval 5",
      output:
        '<span class="hl-dim"># Debounced drop-folder daemon — ignores .crdownload/.part, blocks symlink escapes</span>\n' +
        '<span class="hl-ok">●</span> Watching <span class="hl-key">./inbox</span> (SHA-256 folder state polling · debounce 2.0s)\n' +
        '<span class="hl-dim">[08:02:14]</span> Detected <span class="hl-key">shopify_orders_today.csv</span> (142 rows) + <span class="hl-key">etsy_ledger.csv</span>\n' +
        '<span class="hl-ok">[08:02:16]</span> Close completed in <span class="hl-ok">184ms</span> · chain_hash linked to yesterday\n' +
        '<span class="hl-ok">[08:02:16]</span> Atomic snapshot updated → <span class="hl-key">omni://shop/latest</span> ready for Claude/Cursor'
    }
  };

  var termTabsEl = document.getElementById("terminalTabs");
  var termCmdCode = document.getElementById("terminalCmdCode");
  var termCopyBtn = document.getElementById("terminalCopyBtn");
  var termOutEl = document.getElementById("terminalOutput");

  function renderSession(key) {
    var s = SESSIONS[key] || SESSIONS.onboard;
    if (termCmdCode) termCmdCode.textContent = s.cmd;
    if (termCopyBtn) termCopyBtn.setAttribute("data-copy", s.cmd);
    if (termOutEl) termOutEl.innerHTML = s.output;
    if (termTabsEl) {
      var btns = termTabsEl.querySelectorAll("[data-session]");
      for (var i = 0; i < btns.length; i++) {
        btns[i].classList.toggle("active", btns[i].getAttribute("data-session") === key);
      }
    }
  }

  if (termTabsEl) {
    termTabsEl.addEventListener("click", function (ev) {
      var btn = ev.target.closest("[data-session]");
      if (!btn) return;
      renderSession(btn.getAttribute("data-session"));
    });
  }
  renderSession("onboard");

  /* Filterable 24 MCP Tools Catalog */
  var MCP_TOOLS = [
    { name: "seller_close", cat: "core" },
    { name: "seller_briefing", cat: "core" },
    { name: "seller_scenarios", cat: "core" },
    { name: "seller_operations", cat: "core" },
    { name: "simulate_profit", cat: "core" },
    { name: "auto", cat: "core" },
    { name: "verify_close", cat: "proof" },
    { name: "prove_claim", cat: "proof" },
    { name: "close_history", cat: "proof" },
    { name: "tax_cash_reserve", cat: "sidecar" },
    { name: "morning_digest", cat: "sidecar" },
    { name: "action_checklist", cat: "sidecar" },
    { name: "cashflow_close", cat: "domain" },
    { name: "returns_close", cat: "domain" },
    { name: "forecast_close", cat: "domain" },
    { name: "revops_close", cat: "domain" },
    { name: "ops_close", cat: "domain" },
    { name: "reputation_close", cat: "domain" },
    { name: "rollup_close", cat: "domain" },
    { name: "micro_close", cat: "domain" },
    { name: "pipeline_close", cat: "domain" },
    { name: "vision_close", cat: "domain" },
    { name: "pipeline_analyze", cat: "domain" },
    { name: "vision_analyze", cat: "domain" }
  ];

  var mcpFilterEl = document.getElementById("mcpFilterBar");
  var mcpToolListEl = document.getElementById("mcpToolList");

  function renderMcpTools(cat) {
    if (!mcpToolListEl) return;
    var list = cat === "all"
      ? MCP_TOOLS
      : MCP_TOOLS.filter(function (t) { return t.cat === cat; });
    mcpToolListEl.innerHTML = list.map(function (t) {
      return '<div class="tool-item"><code>' + t.name + '</code><span>' + t.cat + '</span></div>';
    }).join("");
    if (mcpFilterEl) {
      var btns = mcpFilterEl.querySelectorAll("[data-filter]");
      for (var i = 0; i < btns.length; i++) {
        btns[i].classList.toggle("active", btns[i].getAttribute("data-filter") === cat);
      }
    }
  }

  if (mcpFilterEl) {
    mcpFilterEl.addEventListener("click", function (ev) {
      var btn = ev.target.closest("[data-filter]");
      if (!btn) return;
      renderMcpTools(btn.getAttribute("data-filter"));
    });
  }
  renderMcpTools("all");

  /* ------------------------------------------------------------------------
     9. Scroll Reveal Choreography
     ------------------------------------------------------------------------ */
  var reveals = document.querySelectorAll(".reveal");
  if ("IntersectionObserver" in window && reveals.length) {
    var io = new IntersectionObserver(function (entries) {
      for (var i = 0; i < entries.length; i++) {
        if (entries[i].isIntersecting) {
          entries[i].target.classList.add("is-visible");
          io.unobserve(entries[i].target);
        }
      }
    }, { threshold: 0.08, rootMargin: "0px 0px -30px 0px" });
    for (var r = 0; r < reveals.length; r++) {
      io.observe(reveals[r]);
    }
  } else {
    for (var k = 0; k < reveals.length; k++) {
      reveals[k].classList.add("is-visible");
    }
  }
})();
