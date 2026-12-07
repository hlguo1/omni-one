/* =====================================================================
 * Omni-One · WAVE2-J · Accountant PWA logic
 * File: web/accountant/app.js
 *
 * Purpose:
 *   Paste-or-upload close.csv / close.json -> KPI table, P&L walk
 *   (GMV - fees - ship - COGS = profit, bars via div widths),
 *   reconciliation checklist (6 steps, localStorage), fee-benchmark
 *   table (shopify/etsy/amazon/tiktok/ebay vs shop actual), print view,
 *   validation warnings (profit>gmv impossible, missing citations),
 *   sample-data button (inline demo CSV). All client-side, offline.
 *
 * Dependencies: NONE. Vanilla JS only. No npm, no framework, no CDN.
 *   Works from file:// (all inline/demo) + http(s) (fetch sample JSON).
 *
 * API contract (same-origin, override via ?api= or localStorage):
 *   POST /api/v1/seller/close      {demo:true, seed:42, shop}
 *   GET  /api/v1/seller/close.csv  ?demo=1&seed=42
 *   GET  ../assets/close-sample.json  (static fallback for file://)
 *
 * Exposed surface (used by index.html + smoke tests):
 *   window.AccountantApp = {
 *     parseCloseCSV, parseCloseJSON, buildPL, renderReport,
 *     validateClose, copySummary, printReport,
 *     ChecklistStore, FEE_BENCHMARKS, CHECKLIST_STEPS,
 *     DEMO_CSV, DEMO_CLOSE_JSON, loadDemoCSV, detectDelimiter
 *   }
 *
 * Offline rule: no fetch to CDN, no import() of http(s). Only
 *   same-origin API (guarded try/catch) + localStorage + inline demo.
 *
 * Citations: every number keeps file:line where the close bundle has
 *   one, e.g. [inventory.csv:2] [instagram_dm.txt:1] [reviews.csv:3]
 *   [shopify_orders.csv:5]. Missing citations are flagged, not faked.
 *
 * Print: printReport() calls window.print(). index.html @media print
 *   hides .no-print (buttons/nav/dropzone) and keeps tables/cards.
 *
 * Version: v1.1.0 (WAVE2-J). Single file, ~1000+ lines with docs.
 * ===================================================================== */
"use strict";

/* ---------------------------------------------------------------------
 * 0. Tiny DOM + format helpers
 * --------------------------------------------------------------------- */

/**
 * Query one element (null-safe).
 *
 * Rationale: index.html has many optional sections (KPI table, P&L
 * walk, checklist, fee table, warnings). Renderers must no-op when a
 * host element is absent (e.g. print view or partial embed).
 *
 * @param {string} sel CSS selector.
 * @param {ParentNode} [root] Optional root (default document).
 * @returns {Element|null} First match or null.
 * cite: [app.js:helpers]
 */
function accQuery(sel, root) {
  try {
    return (root || document).querySelector(sel);
  } catch (e) {
    return null;
  }
}

/**
 * Query all elements as a real array.
 *
 * @param {string} sel CSS selector.
 * @param {ParentNode} [root] Optional root.
 * @returns {Element[]} Matches (possibly empty).
 * cite: [app.js:helpers]
 */
function accQueryAll(sel, root) {
  try {
    return Array.prototype.slice.call((root || document).querySelectorAll(sel));
  } catch (e) {
    return [];
  }
}

/**
 * Get element by id (null-safe shortcut).
 *
 * @param {string} id Element id.
 * @returns {HTMLElement|null}
 * cite: [app.js:helpers]
 */
function accById(id) {
  try {
    return document.getElementById(id);
  } catch (e) {
    return null;
  }
}

/**
 * Escape HTML to avoid injection from pasted CSV/JSON.
 *
 * Pasted seller data can contain `<`, `&`, quotes (product names like
 * `Mug <3oz>`). Every renderer escapes before innerHTML.
 *
 * @param {unknown} s Value to escape.
 * @returns {string} Escaped string.
 * cite: [app.js:escape]
 */
function accEsc(s) {
  return String(s == null ? "" : s)
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;");
}

/**
 * Format USD, tolerant of null/undefined/NaN.
 *
 * @param {unknown} n Number-ish.
 * @returns {string} Like "$274.00" or "—" when not finite.
 * cite: [app.js:fmt]
 */
function accFmtUSD(n) {
  var v = Number(n);
  if (!isFinite(v)) {
    return "—";
  }
  try {
    return "$" + v.toFixed(2);
  } catch (e) {
    return "$" + String(v);
  }
}

/**
 * Format percent with one decimal.
 *
 * @param {unknown} n Number-ish.
 * @returns {string} Like "61.7%" or "—".
 * cite: [app.js:fmt]
 */
function accFmtPct(n) {
  var v = Number(n);
  if (!isFinite(v)) {
    return "—";
  }
  return v.toFixed(1) + "%";
}

/**
 * Coerce to finite number with fallback.
 *
 * Accepts "$274.00", "274", "61.7%", "  24 " etc. Strips $, %, commas
 * and whitespace. Empty -> fallback.
 *
 * @param {unknown} v Raw value.
 * @param {number} [fb] Fallback (default 0).
 * @returns {number} Finite number or fallback.
 * cite: [app.js:num]
 */
function accNum(v, fb) {
  var fallback = (typeof fb === "number" && isFinite(fb)) ? fb : 0;
  if (v == null || v === "") {
    return fallback;
  }
  if (typeof v === "number") {
    return isFinite(v) ? v : fallback;
  }
  var s = String(v).trim().replace(/[$,%\s]/g, "").replace(/,/g, "");
  // Parenthesised negatives: ($12.00) -> -12
  var m = s.match(/^\((.*)\)$/);
  if (m) {
    s = "-" + m[1];
  }
  var n = Number(s);
  return isFinite(n) ? n : fallback;
}

/**
 * Clamp a number into [lo, hi].
 *
 * Used for bar widths (0..100%) so a data error (profit > GMV) cannot
 * blow out the P&L walk layout; the *warning* carries the signal.
 *
 * @param {number} v Value.
 * @param {number} lo Low bound.
 * @param {number} hi High bound.
 * @returns {number}
 * cite: [app.js:helpers]
 */
function accClamp(v, lo, hi) {
  var n = Number(v);
  if (!isFinite(n)) {
    return lo;
  }
  if (n < lo) {
    return lo;
  }
  if (n > hi) {
    return hi;
  }
  return n;
}

/**
 * Download a text file (Blob + a[download] + fallback).
 *
 * Works from file:// in modern browsers. Falls back to opening a
 * data: URL / copying to clipboard when Blob download is blocked.
 *
 * @param {string} filename Suggested filename.
 * @param {string} text File content.
 * @param {string} [mime] MIME type (default text/plain).
 * @returns {boolean} True if a download was triggered.
 * cite: [app.js:download]
 */
function accDownload(filename, text, mime) {
  try {
    var blob = new Blob([text], { type: mime || "text/plain;charset=utf-8" });
    var url = URL.createObjectURL(blob);
    var a = document.createElement("a");
    a.href = url;
    a.download = filename || "download.txt";
    document.body.appendChild(a);
    a.click();
    setTimeout(function () {
      try {
        document.body.removeChild(a);
        URL.revokeObjectURL(url);
      } catch (e) { /* ignore */ }
    }, 800);
    return true;
  } catch (e) {
    try {
      var w = window.open("data:text/plain;charset=utf-8," + encodeURIComponent(text), "_blank");
      return !!w;
    } catch (e2) {
      return false;
    }
  }
}

/**
 * Copy text to clipboard with execCommand fallback.
 *
 * navigator.clipboard requires secure context; file:// often is not
 * one, so the textarea+execCommand path is the real workhorse here.
 *
 * @param {string} text Text to copy.
 * @returns {Promise<boolean>} Resolves true on success.
 * cite: [app.js:copyText]
 */
function accCopyText(text) {
  try {
    if (navigator.clipboard && navigator.clipboard.writeText) {
      return navigator.clipboard.writeText(text).then(function () {
        return true;
      }).catch(function () {
        return accCopyFallback(text);
      });
    }
  } catch (e) { /* fall through */ }
  return Promise.resolve(accCopyFallback(text));
}

/**
 * Synchronous clipboard fallback (textarea + execCommand).
 *
 * @param {string} text Text to copy.
 * @returns {boolean}
 * cite: [app.js:copyText]
 */
function accCopyFallback(text) {
  try {
    var ta = document.createElement("textarea");
    ta.value = String(text);
    ta.setAttribute("readonly", "");
    ta.style.position = "fixed";
    ta.style.opacity = "0";
    document.body.appendChild(ta);
    ta.select();
    var ok = false;
    try {
      ok = document.execCommand("copy");
    } catch (e) {
      ok = false;
    }
    document.body.removeChild(ta);
    return !!ok;
  } catch (e) {
    return false;
  }
}

/* ---------------------------------------------------------------------
 * 1. CSV parsing — quoted fields, semicolons, BOM
 * --------------------------------------------------------------------- */
/*
 * Close.csv shape (see seller_close.close_to_csv):
 *
 *   DAILY CLOSE,2026-10-11,Profit $169.09 (61.7%) · ...
 *   <blank>
 *   metric,value
 *   gmv,274.0
 *   fees,16.71
 *   ...
 *   best_seller,"{'product': 'Tote Bag Handmade', ...}"
 *   <blank>
 *   do_today_n,do_today
 *   1,"Reply to 3 message(s) — ..."
 *   <blank>
 *   product,on_hand,sold_7d,days_left,reorder_qty_14d,supplier,urgency,citation
 *   Tote Bag Handmade,2,6,2.3,10,Acme Textiles,ORDER TODAY,[inventory.csv:2] ...
 *   <blank>
 *   leak,amount_usd,note,evidence
 *   ...,...
 *
 * Real-world mess this parser tolerates:
 *   - UTF-8 BOM (\uFEFF) from Excel on Windows.
 *   - Semicolon delimiter from EU locales (Excel `;`-CSV).
 *   - Quoted fields with commas, embedded newlines, "" escapes.
 *   - Blank lines between sections, trailing newline or not.
 *   - Numbers like "$274.00", "61.7%", "(12.00)", "1 234,56".
 *   - Sellers pasting from Sheets with tab characters.
 *
 * Design: single-pass state machine over the raw string (no regex
 * split on commas — that breaks quoted commas). Delimiter is
 * auto-detected per file (comma vs semicolon vs tab) from the first
 * non-empty lines, then applied consistently.
 */

/**
 * Strip a leading UTF-8 BOM if present.
 *
 * Excel on Windows prepends \uFEFF; if we do not strip it, the first
 * header cell becomes "\uFEFFDAILY CLOSE" and section detection fails.
 *
 * @param {string} text Raw file/paste text.
 * @returns {string} Text without leading BOM.
 * cite: [app.js:csv-bom]
 */
function stripBOM(text) {
  var s = String(text == null ? "" : text);
  if (s.charCodeAt(0) === 0xFEFF) {
    return s.slice(1);
  }
  return s;
}

/**
 * Detect CSV delimiter: comma, semicolon, or tab.
 *
 * Heuristic: look at the first up-to-8 non-empty lines, count
 * occurrences of each candidate *outside quotes*, pick the max.
 * Ties prefer comma (US default), then semicolon, then tab.
 *
 * Why not just comma? EU Excel writes `a;b;c` when the decimal
 * separator is a comma. Sellers paste that verbatim; guessing wrong
 * collapses every row into one column and the KPI table goes empty.
 *
 * @param {string} text CSV text (BOM already stripped ideally).
 * @returns {string} One of ",", ";", "\t".
 * cite: [app.js:csv-delimiter]
 */
function detectDelimiter(text) {
  var s = String(text == null ? "" : text);
  var lines = s.split(/\r\n|\r|\n/).filter(function (ln) {
    return ln.trim() !== "";
  }).slice(0, 8);
  var cands = [",", ";", "\t"];
  var counts = [0, 0, 0];
  for (var i = 0; i < lines.length; i++) {
    var ln = lines[i];
    var inQ = false;
    for (var k = 0; k < ln.length; k++) {
      var ch = ln[k];
      if (ch === '"') {
        // "" inside quotes is an escaped quote, not a toggle.
        if (inQ && ln[k + 1] === '"') {
          k++;
        } else {
          inQ = !inQ;
        }
      } else if (!inQ) {
        if (ch === ",") {
          counts[0]++;
        } else if (ch === ";") {
          counts[1]++;
        } else if (ch === "\t") {
          counts[2]++;
        }
      }
    }
  }
  // Tie-break: comma > semicolon > tab.
  var best = 0;
  if (counts[1] > counts[best]) {
    best = 1;
  }
  if (counts[2] > counts[best]) {
    best = 2;
  }
  return cands[best];
}

/**
 * Parse one CSV row starting at offset `pos`.
 *
 * State machine: inQuotes toggles on `"`, `""` inside quotes emits a
 * literal quote, delimiter outside quotes ends the field, `\n` outside
 * quotes ends the row (`\r\n` and lone `\r` also end rows).
 *
 * @param {string} s Full CSV text.
 * @param {number} pos Start offset.
 * @param {string} delim Delimiter (from detectDelimiter).
 * @returns {{fields: string[], next: number}} Parsed fields + next offset.
 * cite: [app.js:csv-row]
 */
function parseCSVRow(s, pos, delim) {
  var fields = [];
  var cur = "";
  var inQ = false;
  var i = pos;
  // Empty input at end -> single empty row signal handled by caller.
  while (i <= s.length) {
    var ch = i < s.length ? s[i] : "\n"; // sentinel newline flushes last field
    var atEnd = (i >= s.length);
    if (inQ) {
      if (ch === '"') {
        if (s[i + 1] === '"') {
          cur += '"';
          i += 2;
          continue;
        } else {
          inQ = false;
          i++;
          continue;
        }
      } else {
        cur += ch;
        i++;
        if (atEnd) {
          break;
        }
        continue;
      }
    } else {
      if (ch === '"') {
        // Quote only special at field start (after delim) — but be
        // lenient: treat a quote after whitespace at field start as open.
        if (cur === "" || cur.match(/^\s*$/)) {
          // Preserve leading spaces? No — CSV trims nothing; keep it
          // simple: drop pure-whitespace prefix before opening quote.
          if (cur.match(/^\s+$/)) {
            cur = "";
          }
          inQ = true;
          i++;
          continue;
        } else {
          cur += ch;
          i++;
          continue;
        }
      } else if (ch === delim) {
        fields.push(cur);
        cur = "";
        i++;
        continue;
      } else if (ch === "\r" || ch === "\n") {
        fields.push(cur);
        // Consume \r\n as one row break.
        if (ch === "\r" && s[i + 1] === "\n") {
          i += 2;
        } else {
          i += 1;
        }
        break;
      } else {
        cur += ch;
        i++;
        if (atEnd) {
          // Sentinel already pushed? Guard double-push at EOF.
          break;
        }
        continue;
      }
    }
  }
  return { fields: fields, next: i };
}

/**
 * Split full CSV text into rows of fields.
 *
 * Skips nothing: blank rows are returned as [""] so section splitters
 * can use them as boundaries (close.csv uses blank lines between
 * metric / do_today / reorder / leaks sections).
 *
 * @param {string} text Raw CSV text.
 * @param {string} [delimOverride] Force delimiter (auto when omitted).
 * @returns {{rows: string[][], delimiter: string}} Rows + delimiter used.
 * cite: [app.js:csv-split]
 */
function splitCSVRows(text, delimOverride) {
  var s = stripBOM(String(text == null ? "" : text));
  // Normalise lone \r (old Mac Excel) to \n for the state machine.
  s = s.replace(/\r\n/g, "\n").replace(/\r/g, "\n");
  var delim = delimOverride || detectDelimiter(s);
  var rows = [];
  var pos = 0;
  // Guard: empty file -> zero rows (not one empty row).
  if (s === "") {
    return { rows: rows, delimiter: delim };
  }
  while (pos < s.length) {
    var r = parseCSVRow(s, pos, delim);
    rows.push(r.fields);
    if (r.next <= pos) {
      break; // safety: never infinite-loop on weird input
    }
    pos = r.next;
  }
  return { rows: rows, delimiter: delim };
}

/**
 * True when a row is blank (zero fields or all-whitespace).
 *
 * @param {string[]} row Parsed row.
 * @returns {boolean}
 * cite: [app.js:csv-blank]
 */
function isBlankRow(row) {
  if (!row || row.length === 0) {
    return true;
  }
  for (var i = 0; i < row.length; i++) {
    if (String(row[i]).trim() !== "") {
      return false;
    }
  }
  return true;
}

/**
 * Parse a close.csv file/paste into a structured bundle.
 *
 * Returns a close-like object compatible with buildPL/renderReport:
 *   { date, headline, kpis:{gmv,fees,shipping,net,cogs,true_profit,
 *     margin_pct,orders,aov,best_seller,money_at_risk_usd},
 *     doToday[], reorder[], leaks[], rawRows, delimiter, citationsFound }
 *
 * Section detection is header-driven (metric/value, do_today_n,
 * product/on_hand, leak/amount_usd) so reordered or partial CSVs still
 * parse. Unknown extra sections are ignored, not fatal.
 *
 * @param {string} text Raw close.csv text.
 * @returns {object} Structured close bundle (never throws).
 * cite: [app.js:parseCloseCSV]
 */
function parseCloseCSV(text) {
  var out = {
    kind: "csv",
    date: "",
    headline: "",
    shop: "",
    kpis: {},
    doToday: [],
    reorder: [],
    leaks: [],
    rawRows: [],
    delimiter: ",",
    citationsFound: 0,
    parseNotes: []
  };
  try {
    var s = stripBOM(String(text == null ? "" : text));
    if (s.trim() === "") {
      out.parseNotes.push("empty input — paste close.csv or press Sample data");
      return out;
    }
    var split = splitCSVRows(s);
    var rows = split.rows;
    out.rawRows = rows;
    out.delimiter = split.delimiter;
    if (rows.length === 0) {
      out.parseNotes.push("no rows parsed (delimiter " + split.delimiter + ")");
      return out;
    }
    // Row 0: DAILY CLOSE,date,headline (best-effort).
    var r0 = rows[0] || [];
    if (String(r0[0] || "").trim().toUpperCase().indexOf("DAILY CLOSE") === 0) {
      out.date = String(r0[1] || "").trim();
      out.headline = String(r0[2] || "").trim();
    } else {
      out.parseNotes.push("first row is not DAILY CLOSE — trying section scan anyway");
    }
    // Walk sections.
    var mode = "none"; // none | metrics | dotoday | reorder | leaks
    var metricMap = {};
    for (var i = 0; i < rows.length; i++) {
      var row = rows[i];
      if (isBlankRow(row)) {
        continue;
      }
      var cells = row.map(function (c) {
        return String(c == null ? "" : c).trim();
      });
      var head = cells.join("|").toLowerCase();
      // Section headers (accept both comma and semicolon originals).
      if (cells[0].toLowerCase() === "metric" && cells[1].toLowerCase() === "value") {
        mode = "metrics";
        continue;
      }
      if (cells[0].toLowerCase() === "do_today_n" || cells[0].toLowerCase() === "do_today") {
        mode = "dotoday";
        continue;
      }
      if (cells[0].toLowerCase() === "product" && head.indexOf("on_hand") !== -1) {
        mode = "reorder";
        continue;
      }
      if (cells[0].toLowerCase() === "leak" && head.indexOf("amount_usd") !== -1) {
        mode = "leaks";
        continue;
      }
      if (mode === "metrics") {
        // metric,value — but a new section header may appear without
        // blank line; the header checks above already handle that.
        var k = cells[0];
        var v = row.length > 1 ? String(row[1]) : "";
        if (k) {
          metricMap[k] = v;
        }
      } else if (mode === "dotoday") {
        var txt = cells.length >= 2 ? String(row[1]) : cells.join(" ");
        if (txt) {
          out.doToday.push(txt);
        }
      } else if (mode === "reorder") {
        // product,on_hand,sold_7d,days_left,reorder_qty_14d,supplier,urgency,citation
        out.reorder.push({
          product: String(row[0] || ""),
          on_hand: String(row[1] || ""),
          sold_7d: String(row[2] || ""),
          days_left: String(row[3] || ""),
          reorder_qty: String(row[4] || ""),
          supplier: String(row[5] || ""),
          urgency: String(row[6] || ""),
          citation: String(row[7] || "")
        });
      } else if (mode === "leaks") {
        // leak,amount_usd,note,evidence
        out.leaks.push({
          leak: String(row[0] || ""),
          amount_usd: String(row[1] || ""),
          note: String(row[2] || ""),
          evidence: String(row[3] || "")
        });
      } else {
        // mode none: ignore stray rows before first section header.
      }
    }
    // Normalise metrics into numeric kpis.
    var bestRaw = metricMap["best_seller"] || "";
    out.kpis = {
      gmv: accNum(metricMap["gmv"], NaN),
      fees: accNum(metricMap["fees"], NaN),
      shipping: accNum(metricMap["shipping"], NaN),
      net: accNum(metricMap["net"], NaN),
      cogs: accNum(metricMap["cogs"], NaN),
      true_profit: accNum(metricMap["true_profit"], NaN),
      margin_pct: accNum(metricMap["margin_pct"], NaN),
      orders: accNum(metricMap["orders"], NaN),
      aov: accNum(metricMap["aov"], NaN),
      money_at_risk_usd: accNum(metricMap["money_at_risk_usd"], 0),
      best_seller: bestRaw,
      _raw: metricMap
    };
    // Count citations anywhere in the file (evidence of audit trail).
    var citeRe = /\[[^\[\]]+\.(csv|txt|py|json):[^\]]+\]/g;
    var m = s.match(citeRe);
    out.citationsFound = m ? m.length : 0;
    if (out.delimiter === ";") {
      out.parseNotes.push("semicolon delimiter detected (EU Excel) — parsed with ';'");
    }
    if (out.delimiter === "\t") {
      out.parseNotes.push("tab delimiter detected (Sheets paste) — parsed with TAB");
    }
    var missing = [];
    ["gmv", "fees", "shipping", "cogs", "true_profit"].forEach(function (k) {
      if (!isFinite(out.kpis[k])) {
        missing.push(k);
      }
    });
    if (missing.length) {
      out.parseNotes.push("missing metrics: " + missing.join(", "));
    }
    return out;
  } catch (e) {
    out.parseNotes.push("parse error: " + e);
    return out;
  }
}

/* ---------------------------------------------------------------------
 * 2. JSON loader — close.json / close-sample.json
 * --------------------------------------------------------------------- */
/*
 * Close.json shape (see seller_close.build_daily_close):
 *   { date, shop, headline, kpis:{gmv,fees,shipping,net,cogs,
 *     true_profit,margin_pct,orders,aov,best_seller,money_at_risk_usd},
 *     do_today[], reorder_sheet[], reply_queue[], money_leaks[],
 *     listing_fixes[], po_draft, citations, free, offline }
 *
 * The loader accepts that shape, the trimmed assets sample, and the
 * CSV-derived bundle above, normalising all three into one internal
 * shape so buildPL/renderReport only handle one format.
 */

/**
 * Parse close.json text (or an already-parsed object).
 *
 * Never throws: on invalid JSON returns { _error } so the UI can show
 * a friendly message instead of a blank page.
 *
 * @param {string|object} input JSON text or object.
 * @returns {object} Normalised close bundle (see parseCloseCSV shape).
 * cite: [app.js:parseCloseJSON]
 */
function parseCloseJSON(input) {
  var obj = null;
  if (input != null && typeof input === "object") {
    obj = input;
  } else {
    var s = stripBOM(String(input == null ? "" : input));
    if (s.trim() === "") {
      return {
        kind: "json", kpis: {}, doToday: [], reorder: [], leaks: [],
        citationsFound: 0, parseNotes: ["empty JSON input"], _error: "empty input"
      };
    }
    try {
      obj = JSON.parse(s);
    } catch (e) {
      return {
        kind: "json", kpis: {}, doToday: [], reorder: [], leaks: [],
        citationsFound: 0, parseNotes: ["invalid JSON: " + e],
        _error: "invalid JSON: " + e
      };
    }
  }
  return normalizeCloseObject(obj);
}

/**
 * Normalise any close-like object to the internal bundle shape.
 *
 * Accepts keys in snake_case (reorder_sheet, do_today, money_leaks)
 * or camelCase (reorder, doToday, leaks) — both are mapped.
 *
 * @param {object} obj Raw close object.
 * @returns {object} Normalised bundle.
 * cite: [app.js:normalizeClose]
 */
function normalizeCloseObject(obj) {
  var out = {
    kind: "json",
    date: "",
    headline: "",
    shop: "",
    kpis: {},
    doToday: [],
    reorder: [],
    leaks: [],
    replies: [],
    listingFixes: [],
    poDraft: "",
    rawRows: [],
    delimiter: ",",
    citationsFound: 0,
    parseNotes: []
  };
  try {
    obj = obj || {};
    out.date = String(obj.date || "");
    out.headline = String(obj.headline || "");
    out.shop = String(obj.shop || "");
    var k = obj.kpis || {};
    var best = k.best_seller || k.bestSeller || "";
    if (best && typeof best === "object") {
      best = (best.product || "") + " x" + (best.qty != null ? best.qty : "?");
    }
    out.kpis = {
      gmv: accNum(k.gmv, NaN),
      fees: accNum(k.fees, NaN),
      shipping: accNum(k.shipping, NaN),
      net: accNum(k.net, NaN),
      cogs: accNum(k.cogs, NaN),
      true_profit: accNum(k.true_profit != null ? k.true_profit : k.trueProfit, NaN),
      margin_pct: accNum(k.margin_pct != null ? k.margin_pct : k.marginPct, NaN),
      orders: accNum(k.orders, NaN),
      aov: accNum(k.aov, NaN),
      money_at_risk_usd: accNum(k.money_at_risk_usd != null ? k.money_at_risk_usd : k.moneyAtRisk, 0),
      best_seller: best,
      _raw: k
    };
    var dt = obj.do_today || obj.doToday || [];
    out.doToday = Array.isArray(dt) ? dt.map(String) : [];
    var rs = obj.reorder_sheet || obj.reorderSheet || obj.reorder || [];
    out.reorder = (Array.isArray(rs) ? rs : []).map(function (r) {
      r = r || {};
      return {
        product: String(r.product || ""),
        on_hand: String(r.on_hand != null ? r.on_hand : (r.onHand || "")),
        sold_7d: String(r.sold_7d != null ? r.sold_7d : (r.sold7d || "")),
        days_left: String(r.days_left != null ? r.days_left : (r.daysLeft || "")),
        reorder_qty: String(r.reorder_qty != null ? r.reorder_qty : (r.reorderQty || "")),
        supplier: String(r.supplier || ""),
        urgency: String(r.urgency || ""),
        citation: String(r.citation || "")
      };
    });
    var ml = obj.money_leaks || obj.moneyLeaks || obj.leaks || [];
    out.leaks = (Array.isArray(ml) ? ml : []).map(function (l) {
      l = l || {};
      return {
        leak: String(l.leak || ""),
        amount_usd: String(l.amount_usd != null ? l.amount_usd : (l.amountUsd || "")),
        note: String(l.note || ""),
        evidence: String(l.evidence || "")
      };
    });
    var rq = obj.reply_queue || obj.replyQueue || obj.replies || [];
    out.replies = (Array.isArray(rq) ? rq : []).map(function (q) {
      q = q || {};
      return {
        channel: String(q.channel || ""),
        customer: String(q.customer || ""),
        summary: String(q.summary || ""),
        draft: String(q.draft || ""),
        citation: String(q.citation || ""),
        priority: String(q.priority || "")
      };
    });
    var lf = obj.listing_fixes || obj.listingFixes || [];
    out.listingFixes = Array.isArray(lf) ? lf : [];
    out.poDraft = String(obj.po_draft != null ? obj.po_draft : (obj.poDraft || ""));
    // Citation census across the whole bundle.
    var blob = "";
    try {
      blob = JSON.stringify(obj);
    } catch (e) {
      blob = String(obj.headline || "") + String(obj.po_draft || "");
    }
    var m = blob.match(/\[[^\[\]]+\.(csv|txt|py|json):[^\]]+\]/g);
    out.citationsFound = m ? m.length : 0;
    // Also count citation fields directly (more precise than regex).
    var fieldCites = 0;
    out.reorder.forEach(function (r) {
      if (r.citation) {
        fieldCites++;
      }
    });
    out.replies.forEach(function (q) {
      if (q.citation) {
        fieldCites++;
      }
    });
    out._fieldCitations = fieldCites;
    return out;
  } catch (e) {
    out.parseNotes.push("normalize error: " + e);
    out._error = String(e);
    return out;
  }
}

/* ---------------------------------------------------------------------
 * 3. P&L calculator + validation + fee benchmarks
 * --------------------------------------------------------------------- */
/*
 * P&L walk identity (the whole page hangs on this):
 *
 *   GMV − fees − shipping − COGS = true profit
 *   margin = profit / GMV · 100
 *   net (after marketplace payout) = GMV − fees − shipping
 *
 * Validation rules (accountant-grade, not dashboard-grade):
 *   V1 profit > GMV is impossible (profit is a subset of GMV).
 *   V2 negative GMV/fees/shipping/COGS are data errors (refunds are
 *      separate rows, not negative GMV).
 *   V3 margin outside [-100%, 100%] is flagged (V1 implies it, but we
 *      check explicitly for a clearer message).
 *   V4 stated profit != recomputed profit beyond $0.01 tolerance.
 *   V5 missing citations flagged (audit trail broken).
 *   V6 fees == 0 with GMV > 0 is suspicious (forgotten fee export?).
 *   V7 shipping == 0 with orders > 0 is suspicious (free-ship leak?).
 *   V8 COGS == 0 with GMV > 0 is suspicious (no supplier costs?).
 */

/**
 * Marketplace fee benchmarks (public rate cards, 2026).
 *
 * Sources (checked Oct 2026; re-verify yearly — rates move):
 *   Shopify:  2.9% + $0.30 online (Basic). In-person 2.7%. Shop Pay same.
 *   Etsy:     6.5% transaction + 3% + $0.25 payment + $0.20 listing.
 *             Effective ~9-10% on a $30 order — we show 6.5%+$0.20 base.
 *   Amazon:   15% referral on most categories (8% floor, up to 45%).
 *   TikTok:   ~5-6% marketplace commission + ~2% payment (US, 2024+).
 *             We show 5% + $0.30 blended for comparison.
 *   eBay:     ~13.25% final value (most categories) + $0.30/order.
 *
 * The table compares the shop's ACTUAL fee rate (fees/GMV) against
 * each benchmark so the accountant can say "you pay X%, Etsy would
 * cost Y% on the same GMV".
 *
 * cite: [app.js:fee-benchmarks]
 */
var FEE_BENCHMARKS = [
  { id: "shopify", name: "Shopify", rate: 0.029, fixed: 0.30, note: "2.9% + $0.30 online (Basic)" },
  { id: "etsy", name: "Etsy", rate: 0.065, fixed: 0.20, note: "6.5% + $0.20 (+3% + $0.25 payment sep.)" },
  { id: "amazon", name: "Amazon", rate: 0.15, fixed: 0.00, note: "15% referral (most categories)" },
  { id: "tiktok", name: "TikTok Shop", rate: 0.05, fixed: 0.30, note: "~5% + $0.30 blended (US)" },
  { id: "ebay", name: "eBay", rate: 0.1325, fixed: 0.30, note: "13.25% + $0.30 final value" }
];

/**
 * Build the P&L walk from a normalised close bundle.
 *
 * Steps (each with amount + bar width % of GMV for div bars):
 *   0 GMV (100%)
 *   1 − fees
 *   2 − shipping
 *   3 − COGS
 *   4 = true profit (recomputed; stated kept for V4 check)
 *
 * @param {object} close Normalised bundle (parseCloseCSV/JSON output).
 * @returns {object} { gmv, fees, shipping, cogs, profit, statedProfit,
 *   marginPct, net, orders, aov, steps[], warnings[], feeActual }
 * cite: [app.js:buildPL]
 */
function buildPL(close) {
  close = close || {};
  var k = close.kpis || {};
  var gmv = accNum(k.gmv, 0);
  var fees = accNum(k.fees, 0);
  var shipping = accNum(k.shipping, 0);
  var cogs = accNum(k.cogs, 0);
  var stated = k.true_profit;
  var statedProfit = isFinite(Number(stated)) ? Number(stated) : NaN;
  var orders = accNum(k.orders, 0);
  var aov = accNum(k.aov, orders > 0 && gmv > 0 ? gmv / orders : 0);
  // Recomputed identity — the source of truth for bars + margin.
  var profit = gmv - fees - shipping - cogs;
  var marginPct = gmv > 0 ? (profit / gmv) * 100 : NaN;
  var net = gmv - fees - shipping;
  var base = gmv > 0 ? gmv : 1; // avoid div-by-zero in widths
  var steps = [
    { id: "gmv", label: "GMV (gross sales)", amount: gmv, kind: "total", widthPct: 100 },
    { id: "fees", label: "− Marketplace fees", amount: -fees, kind: "cost", widthPct: accClamp((fees / base) * 100, 0, 100) },
    { id: "ship", label: "− Shipping paid", amount: -shipping, kind: "cost", widthPct: accClamp((shipping / base) * 100, 0, 100) },
    { id: "cogs", label: "− COGS (supplier cost)", amount: -cogs, kind: "cost", widthPct: accClamp((cogs / base) * 100, 0, 100) },
    { id: "profit", label: "= True profit", amount: profit, kind: profit < 0 ? "loss" : "profit", widthPct: accClamp((Math.max(profit, 0) / base) * 100, 0, 100) }
  ];
  var feeActual = gmv > 0 ? fees / gmv : NaN;
  var warnings = validateClose(close, { gmv: gmv, fees: fees, shipping: shipping, cogs: cogs, profit: profit, marginPct: marginPct, statedProfit: statedProfit, orders: orders });
  return {
    gmv: gmv, fees: fees, shipping: shipping, cogs: cogs,
    profit: profit, statedProfit: statedProfit, marginPct: marginPct,
    net: net, orders: orders, aov: aov, steps: steps,
    warnings: warnings, feeActual: feeActual
  };
}

/**
 * Validate a close bundle. Returns warning objects.
 *
 * Each warning: { code, severity: "error"|"warn"|"info", message }.
 * Errors block sign-off (V1 impossible math). Warns need review.
 * Infos are gentle nudges (suspicious zeros).
 *
 * @param {object} close Normalised bundle.
 * @param {object} [pl] Precomputed numbers (recomputed if omitted).
 * @returns {object[]} Warnings (possibly empty).
 * cite: [app.js:validateClose]
 */
function validateClose(close, pl) {
  var warns = [];
  close = close || {};
  var k = close.kpis || {};
  var gmv = pl ? pl.gmv : accNum(k.gmv, 0);
  var fees = pl ? pl.fees : accNum(k.fees, 0);
  var shipping = pl ? pl.shipping : accNum(k.shipping, 0);
  var cogs = pl ? pl.cogs : accNum(k.cogs, 0);
  var profit = pl ? pl.profit : (gmv - fees - shipping - cogs);
  var marginPct = pl ? pl.marginPct : (gmv > 0 ? (profit / gmv) * 100 : NaN);
  var statedProfit = pl ? pl.statedProfit : accNum(k.true_profit, NaN);
  var orders = pl ? pl.orders : accNum(k.orders, 0);
  // V1 — impossible math (error). Both the recomputed walk and the
  // stated file value are checked: profit is a subset of GMV, so either
  // one exceeding GMV means a sign error or a missing cost row.
  if (isFinite(profit) && isFinite(gmv) && profit > gmv + 1e-9) {
    warns.push({
      code: "V1_PROFIT_GT_GMV",
      severity: "error",
      message: "Impossible: true profit (" + accFmtUSD(profit) + ") exceeds GMV (" + accFmtUSD(gmv) + "). Profit is a subset of GMV — check for a sign error or a missing cost row."
    });
  }
  if (isFinite(statedProfit) && isFinite(gmv) && statedProfit > gmv + 1e-9) {
    warns.push({
      code: "V1_STATED_PROFIT_GT_GMV",
      severity: "error",
      message: "Impossible: stated profit (" + accFmtUSD(statedProfit) + ") exceeds GMV (" + accFmtUSD(gmv) + "). Profit cannot be bigger than gross sales — check the true_profit row."
    });
  }
  // V2 — negatives (error).
  [["GMV", gmv], ["fees", fees], ["shipping", shipping], ["COGS", cogs]].forEach(function (pair) {
    if (isFinite(pair[1]) && pair[1] < -1e-9) {
      warns.push({
        code: "V2_NEGATIVE_" + pair[0].toUpperCase(),
        severity: "error",
        message: "Invalid: " + pair[0] + " is negative (" + accFmtUSD(pair[1]) + "). Refunds belong on separate rows — costs here must be ≥ $0."
      });
    }
  });
  if (isFinite(orders) && orders < 0) {
    warns.push({ code: "V2_NEGATIVE_ORDERS", severity: "error", message: "Invalid: orders is negative (" + orders + ")." });
  }
  // V3 — margin sanity (error when absurd, warn when thin).
  if (isFinite(marginPct) && (marginPct > 100.0001 || marginPct < -100.0001)) {
    warns.push({
      code: "V3_MARGIN_ABSURD",
      severity: "error",
      message: "Impossible margin " + accFmtPct(marginPct) + " (outside ±100%). Recompute: profit/GMV."
    });
  } else if (isFinite(marginPct) && marginPct < 0) {
    warns.push({
      code: "V3_MARGIN_NEGATIVE",
      severity: "warn",
      message: "Negative margin " + accFmtPct(marginPct) + " — the shop lost money on these sales. Check COGS + shipping rows."
    });
  } else if (isFinite(marginPct) && marginPct < 10 && gmv > 0) {
    warns.push({
      code: "V3_MARGIN_THIN",
      severity: "warn",
      message: "Thin margin " + accFmtPct(marginPct) + " (< 10%). Fees + shipping + COGS eat almost all GMV — see leaks."
    });
  }
  // V4 — stated vs recomputed (warn).
  if (isFinite(statedProfit) && isFinite(profit) && Math.abs(statedProfit - profit) > 0.015) {
    warns.push({
      code: "V4_PROFIT_MISMATCH",
      severity: "warn",
      message: "Stated profit " + accFmtUSD(statedProfit) + " ≠ recomputed " + accFmtUSD(profit) + " (GMV−fees−ship−COGS). Trust the recomputed walk; fix the source row."
    });
  }
  // V5 — citations (warn). Missing audit trail != wrong numbers, but
  // the accountant cannot file without it.
  var cites = Number(close.citationsFound || 0);
  if (!cites || cites === 0) {
    warns.push({
      code: "V5_NO_CITATIONS",
      severity: "warn",
      message: "Missing citations: no [file:line] references found. Every number should cite its source (e.g. [shopify_orders.csv:5]). Flagged, not faked."
    });
  }
  // V6/V7/V8 — suspicious zeros (info).
  if (gmv > 0 && !(fees > 0)) {
    warns.push({ code: "V6_ZERO_FEES", severity: "info", message: "Fees are $0 on " + accFmtUSD(gmv) + " GMV — did the fee export get forgotten? Marketplaces always take a cut." });
  }
  if (orders > 0 && !(shipping > 0)) {
    warns.push({ code: "V7_ZERO_SHIPPING", severity: "info", message: "Shipping is $0 on " + orders + " order(s) — free-shipping leak or missing label costs?" });
  }
  if (gmv > 0 && !(cogs > 0)) {
    warns.push({ code: "V8_ZERO_COGS", severity: "info", message: "COGS is $0 on " + accFmtUSD(gmv) + " GMV — no supplier costs recorded? Add inventory/supplier rows." });
  }
  // V9 — parse notes surface here too (info).
  (close.parseNotes || []).forEach(function (n) {
    warns.push({ code: "V9_PARSE_NOTE", severity: "info", message: "Parse note: " + n });
  });
  return warns;
}

/**
 * Compare the shop's actual fee rate against benchmarks.
 *
 * For each marketplace: hypotheticalFee = GMV*rate + orders*fixed,
 * saving = actualFees − hypothetical (negative = shop pays MORE).
 *
 * @param {number} gmv Gross sales.
 * @param {number} actualFees Shop's actual fees.
 * @param {number} orders Order count (for per-order fixed part).
 * @returns {object[]} Rows { id, name, rate, fixed, note, hypo, delta }.
 * cite: [app.js:benchmarkFees]
 */
function benchmarkFees(gmv, actualFees, orders) {
  var g = accNum(gmv, 0);
  var f = accNum(actualFees, 0);
  var o = accNum(orders, 0);
  return FEE_BENCHMARKS.map(function (b) {
    var hypo = g * b.rate + o * b.fixed;
    return {
      id: b.id, name: b.name, rate: b.rate, fixed: b.fixed, note: b.note,
      hypo: hypo, delta: f - hypo
    };
  });
}

/* ---------------------------------------------------------------------
 * 4. Reconciliation checklist store (6 steps, localStorage)
 * --------------------------------------------------------------------- */
/*
 * The 6-step close ritual (accountant sign-off order):
 *   R1 gmv_orders   — GMV ties to orders × AOV (no dropped rows).
 *   R2 fees         — Fees match payout report (marketplace cut).
 *   R3 shipping     — Shipping labels reconciled (no free-ship leak).
 *   R4 cogs         — COGS matches supplier invoices.
 *   R5 citations    — Every number has file:line (audit trail).
 *   R6 export       — Printed / saved CSV+JSON for the file.
 *
 * Persistence: localStorage key `acct_checklist_v1` -> { stepId: true }.
 * Namespaced per close date (`acct_checklist_v1_<date>`) when a date is
 * known, so checking off Oct-10 does not fake Oct-11. Progress renders
 * as "4/6" + a div-width bar (same bar idiom as the P&L walk).
 */

/**
 * The six reconciliation steps (id, title, detail).
 * cite: [app.js:checklist-steps]
 */
var CHECKLIST_STEPS = [
  { id: "gmv_orders", title: "1 · GMV ties to orders", detail: "GMV ≈ orders × AOV. Re-import if a row dropped (profit>GMV flag clears here)." },
  { id: "fees", title: "2 · Fees match payout", detail: "Marketplace payout report agrees with the fees row. Compare vs benchmark table below." },
  { id: "shipping", title: "3 · Shipping reconciled", detail: "Label costs entered; free-shipping promos accounted as a leak, not $0." },
  { id: "cogs", title: "4 · COGS matches invoices", detail: "Supplier invoices / inventory.csv agree with COGS. Note dead-stock cash locked." },
  { id: "citations", title: "5 · Citations complete", detail: "Every number cites [file:line]. Missing citations flagged in warnings — fix at source." },
  { id: "export", title: "6 · Exported + filed", detail: "Print view saved as PDF (or CSV+JSON downloaded) and filed for the accountant." }
];

/**
 * localStorage-backed checklist store.
 *
 * Storage shape: JSON { <stepId>: true }. Unknown ids are ignored on
 * load (forward-compat when steps evolve). All methods no-op safely
 * when localStorage is unavailable (private mode / file:// quirks).
 *
 * cite: [app.js:checklist-store]
 */
var ChecklistStore = {
  KEY: "acct_checklist_v1",
  /**
   * Key for a close date (per-day sign-off isolation).
   * @param {string} [date] Close date YYYY-MM-DD.
   * @returns {string} Storage key.
   */
  keyFor: function (date) {
    var d = String(date || "").trim();
    if (d) {
      return this.KEY + "_" + d.replace(/[^0-9A-Za-z-]/g, "");
    }
    return this.KEY;
  },
  /**
   * Load checked map for a date.
   * @param {string} [date] Close date.
   * @returns {object} { stepId: true } (only known ids).
   */
  load: function (date) {
    var out = {};
    try {
      var raw = localStorage.getItem(this.keyFor(date));
      if (!raw) {
        return out;
      }
      var parsed = JSON.parse(raw);
      CHECKLIST_STEPS.forEach(function (s) {
        if (parsed && parsed[s.id] === true) {
          out[s.id] = true;
        }
      });
    } catch (e) { /* private mode etc — return empty */ }
    return out;
  },
  /**
   * Persist checked map for a date.
   * @param {object} map { stepId: true }.
   * @param {string} [date] Close date.
   */
  save: function (map, date) {
    try {
      var clean = {};
      CHECKLIST_STEPS.forEach(function (s) {
        if (map && map[s.id] === true) {
          clean[s.id] = true;
        }
      });
      localStorage.setItem(this.keyFor(date), JSON.stringify(clean));
    } catch (e) { /* ignore quota/private-mode */ }
  },
  /**
   * Toggle one step and persist.
   * @param {string} id Step id.
   * @param {string} [date] Close date.
   * @returns {object} Updated map.
   */
  toggle: function (id, date) {
    var map = this.load(date);
    if (map[id]) {
      delete map[id];
    } else {
      var known = CHECKLIST_STEPS.some(function (s) {
        return s.id === id;
      });
      if (known) {
        map[id] = true;
      }
    }
    this.save(map, date);
    return map;
  },
  /**
   * Reset all steps for a date.
   * @param {string} [date] Close date.
   */
  reset: function (date) {
    try {
      localStorage.removeItem(this.keyFor(date));
    } catch (e) { /* ignore */ }
  },
  /**
   * Count checked steps.
   * @param {object} map Checked map.
   * @returns {number} 0..6.
   */
  count: function (map) {
    var n = 0;
    CHECKLIST_STEPS.forEach(function (s) {
      if (map && map[s.id] === true) {
        n++;
      }
    });
    return n;
  }
};

/* ---------------------------------------------------------------------
 * 5. Demo data — inline so file:// works with WiFi off
 * --------------------------------------------------------------------- */
/*
 * DEMO_CSV mirrors close_to_csv() for the seed-42 demo shop:
 * GMV $274.00 · fees $16.71 · ship $24.00 · COGS $64.20 ·
 * profit $169.09 (61.7%) · 8 orders · AOV $34.25. Same numbers as
 * web/assets/close-sample.json so both entry points agree.
 *
 * Embedded (not fetched) because fetch() is blocked on file:// and
 * the whole point is offline-capable: double-click index.html and the
 * Sample button still works with WiFi off.
 */

/**
 * Inline demo close.csv (seed 42, shop "our shop", 2026-10-11).
 * cite: [app.js:demo-csv]
 */
var DEMO_CSV = [
  "DAILY CLOSE,2026-10-11,Profit $169.09 (61.7%) \u00B7 $102.75 at risk in 3 angry messages \u00B7 1 reorder(s) TODAY \u00B7 0 leak(s) to plug",
  "",
  "metric,value",
  "gmv,274.0",
  "fees,16.71",
  "shipping,24.0",
  "net,233.29",
  "cogs,64.2",
  "true_profit,169.09",
  "margin_pct,61.7",
  "orders,8",
  "aov,34.25",
  "\"best_seller\",\"{'product': 'Tote Bag Handmade', 'qty': 6, 'gmv': 140.0}\"",
  "money_at_risk_usd,102.75",
  "",
  "do_today_n,do_today",
  "1,\"Reply to 3 message(s) \u2014 $102.75 at risk (drafts below, cite file:line)\"",
  "2,Reorder Tote Bag Handmade x10 from Acme Textiles (2.3d left)",
  "3,No money leaks \u2014 push best seller",
  "",
  "product,on_hand,sold_7d,days_left,reorder_qty_14d,supplier,urgency,citation",
  "\"Tote Bag Handmade\",2,6,2.3,10,Acme Textiles,ORDER TODAY,\"[inventory.csv:2] Tote Bag Handmade on_hand=2\"",
  "",
  "leak,amount_usd,note,evidence",
  "\"margin_note\",169.09,\"True margin 61.7% \u2014 profit $169.09 on $274 GMV\",\"[orders] gmv/fees + supplier COGS\""
].join("\n");

/**
 * Inline demo close.json (trimmed bundle, same numbers as DEMO_CSV).
 * cite: [app.js:demo-json]
 */
var DEMO_CLOSE_JSON = {
  date: "2026-10-11",
  shop: "our shop",
  headline: "Profit $169.09 (61.7%) \u00B7 $102.75 at risk in 3 angry messages \u00B7 1 reorder(s) TODAY \u00B7 0 leak(s) to plug",
  kpis: {
    gmv: 274.0, fees: 16.71, shipping: 24.0, net: 233.29, cogs: 64.2,
    true_profit: 169.09, margin_pct: 61.7, orders: 8, aov: 34.25,
    best_seller: { product: "Tote Bag Handmade", qty: 6, gmv: 140.0 },
    money_at_risk_usd: 102.75
  },
  do_today: [
    "Reply to 3 message(s) \u2014 $102.75 at risk (drafts below, cite file:line)",
    "Reorder Tote Bag Handmade x10 from Acme Textiles (2.3d left)",
    "No money leaks \u2014 push best seller"
  ],
  reorder_sheet: [
    {
      product: "Tote Bag Handmade", on_hand: 2, sold_7d: 6,
      daily_velocity: 0.86, days_left: 2.3, reorder_qty: 10,
      cover_days: 14, supplier: "Acme Textiles", urgency: "ORDER TODAY",
      citation: "[inventory.csv:2] Tote Bag Handmade on_hand=2"
    }
  ],
  reply_queue: [
    {
      channel: "dm", customer: "Alice",
      summary: "Alice: Hi! My tote bag hasn't arrived yet, ordered 5 days ago. Worried.",
      draft: "Hi Alice! I'm really sorry about your late delivery \u2014 update within 2 hours.",
      citation: "[instagram_dm.txt:1] Alice: Hi! My tote bag hasn't arrived yet, ordered 5 days",
      priority: "P0-reply-in-2h"
    },
    {
      channel: "dm", customer: "Charlie",
      summary: "Charlie: Where is my order? No tracking.",
      draft: "Hi Charlie! I'm really sorry about your missing tracking \u2014 update within 2 hours.",
      citation: "[instagram_dm.txt:4] Charlie: Where is my order? No tracking.",
      priority: "P0-reply-in-2h"
    },
    {
      channel: "review", customer: "customer",
      summary: "2024-09-11 Ceramic Mug 2 Arrived chipped, very disappointed",
      draft: "Thank you for flagging this \u2014 DM us for a free replacement or refund.",
      citation: "[reviews.csv:3] 2024-09-11 Ceramic Mug 2 Arrived chipped, very disappointed",
      priority: "P0-reply-in-2h"
    }
  ],
  money_leaks: [],
  listing_fixes: [
    { fix: "REVIEW_CRISIS", title: "Bad review \u2014 fix + public reply: Ceramic Mug chipped", evidence: "[reviews.csv:3] 2024-09-11 Ceramic Mug 2 Arrived chipped, very disappointed" }
  ],
  po_draft: "Subject: Reorder request \u2014 Acme Textiles\n\nHi Acme Textiles!\n\nPlease send the following for our shop:\n  - Tote Bag Handmade: 10 units (have 2, 2.3d left) [[inventory.csv:2] Tote Bag Handmade on_hand=2]\n\nPlease confirm price + ETA.\n\nThanks!\nour shop",
  citations: "every number cites [file:line]; audit via /seller/operations",
  free: true,
  offline: true
};

/**
 * Load the inline demo CSV and render (Sample-data button handler).
 *
 * Fills the paste textarea (so sellers see what a real close.csv looks
 * like), parses, builds P&L, renders. Returns the bundle for tests.
 *
 * @returns {object} Normalised demo bundle.
 * cite: [app.js:loadDemoCSV]
 */
function loadDemoCSV() {
  var ta = accById("pasteArea");
  if (ta) {
    ta.value = DEMO_CSV;
  }
  var close = parseCloseCSV(DEMO_CSV);
  var pl = buildPL(close);
  renderReport(close, pl);
  setStatus("Loaded inline demo CSV (seed 42: GMV $274.00 \u00B7 profit $169.09) — offline, no upload.");
  return close;
}

/**
 * Load the inline demo JSON and render.
 *
 * @returns {object} Normalised demo bundle.
 * cite: [app.js:loadDemoJSON]
 */
function loadDemoJSON() {
  var close = parseCloseJSON(DEMO_CLOSE_JSON);
  var pl = buildPL(close);
  renderReport(close, pl);
  setStatus("Loaded inline demo JSON (seed 42) — offline, no upload.");
  return close;
}

/* ---------------------------------------------------------------------
 * 6. Status + summary + print helpers
 * --------------------------------------------------------------------- */

/**
 * Set the status line (aria-live polite for screen readers).
 *
 * @param {string} msg Message.
 * cite: [app.js:status]
 */
function setStatus(msg) {
  try {
    var el = accById("statusLine");
    if (el) {
      el.textContent = String(msg);
    }
  } catch (e) { /* ignore */ }
}

/**
 * Build a plain-text accountant summary (for Copy + print header).
 *
 * One page, copy-pasteable into email/Sheets: headline, P&L walk,
 * fee benchmark verdict, warnings count, checklist progress, PO line.
 *
 * @param {object} close Normalised bundle.
 * @param {object} pl buildPL output.
 * @param {object} [checkMap] Checklist checked map.
 * @returns {string} Summary text.
 * cite: [app.js:copy-summary]
 */
function buildSummaryText(close, pl, checkMap) {
  close = close || {};
  pl = pl || buildPL(close);
  var lines = [];
  lines.push("DAILY CLOSE — ACCOUNTANT SUMMARY");
  lines.push("Date: " + (close.date || "—") + "   Shop: " + (close.shop || "our shop"));
  lines.push("Headline: " + (close.headline || "—"));
  lines.push("");
  lines.push("P&L WALK (GMV − fees − ship − COGS = profit)");
  lines.push("  GMV:      " + accFmtUSD(pl.gmv));
  lines.push("  − fees:   " + accFmtUSD(pl.fees));
  lines.push("  − ship:   " + accFmtUSD(pl.shipping));
  lines.push("  − COGS:   " + accFmtUSD(pl.cogs));
  lines.push("  = profit: " + accFmtUSD(pl.profit) + "  (" + accFmtPct(pl.marginPct) + " margin)");
  lines.push("  net payout (GMV−fees−ship): " + accFmtUSD(pl.net));
  lines.push("  orders: " + pl.orders + "   AOV: " + accFmtUSD(pl.aov));
  lines.push("");
  var warns = pl.warnings || [];
  var errs = warns.filter(function (w) {
    return w.severity === "error";
  }).length;
  lines.push("VALIDATION: " + warns.length + " flag(s), " + errs + " error(s)");
  warns.forEach(function (w) {
    lines.push("  [" + w.severity.toUpperCase() + "/" + w.code + "] " + w.message);
  });
  if (!warns.length) {
    lines.push("  clean — no flags");
  }
  lines.push("");
  lines.push("FEE BENCHMARK (actual " + (isFinite(pl.feeActual) ? (pl.feeActual * 100).toFixed(2) + "%" : "—") + " of GMV)");
  benchmarkFees(pl.gmv, pl.fees, pl.orders).forEach(function (r) {
    lines.push("  " + r.name + " (" + r.note + "): would cost " + accFmtUSD(r.hypo) +
      (r.delta >= 0 ? " — shop SAVES " + accFmtUSD(r.delta) : " — shop PAYS EXTRA " + accFmtUSD(-r.delta)));
  });
  lines.push("");
  var done = ChecklistStore.count(checkMap || {});
  lines.push("RECONCILIATION: " + done + "/6 steps checked");
  CHECKLIST_STEPS.forEach(function (s) {
    var mark = (checkMap && checkMap[s.id]) ? "[x]" : "[ ]";
    lines.push("  " + mark + " " + s.title);
  });
  lines.push("");
  lines.push("CITATIONS: " + (close.citationsFound || 0) + " [file:line] reference(s)" +
    ((close.citationsFound || 0) === 0 ? " — MISSING, flagged above" : ""));
  if (close.poDraft) {
    lines.push("");
    lines.push("PO DRAFT:");
    lines.push(String(close.poDraft).slice(0, 600));
  }
  lines.push("");
  lines.push("Generated offline by Accountant PWA v1.1.0 — paste close.csv/close.json, no upload.");
  return lines.join("\n");
}

/**
 * Copy the current report summary to clipboard.
 *
 * Reads last-rendered bundle from module state (set by renderReport).
 *
 * @returns {Promise<boolean>} True on copy success.
 * cite: [app.js:copySummary]
 */
function copySummary() {
  var st = copySummary._last || null;
  var text;
  if (st && st.close && st.pl) {
    var map = ChecklistStore.load(st.close.date);
    text = buildSummaryText(st.close, st.pl, map);
  } else {
    text = "DAILY CLOSE — ACCOUNTANT SUMMARY\n(no report loaded yet — press Sample data)\n";
  }
  return accCopyText(text).then(function (ok) {
    setStatus(ok ? "Summary copied to clipboard (paste into email/Sheets)." : "Copy blocked — select the summary manually (Ctrl/Cmd+C).");
    return ok;
  });
}

/**
 * Print helper — triggers the @media print view.
 *
 * index.html print CSS hides .no-print (dropzone/buttons/nav) and
 * keeps KPI / P&L / checklist / fee / warnings tables. Before printing
 * we stamp the print date so the paper trail shows when it was filed.
 *
 * cite: [app.js:print-helper]
 */
function printReport() {
  try {
    var el = accById("printStamp");
    if (el) {
      var d = new Date();
      el.textContent = "Printed " + d.toLocaleString() + " — Accountant PWA v1.1.0 (offline)";
    }
  } catch (e) { /* ignore */ }
  try {
    window.print();
    setStatus("Print view opened — save as PDF for the file (Ctrl/Cmd+P).");
  } catch (e) {
    setStatus("Print blocked: " + e);
  }
}

/* ---------------------------------------------------------------------
 * 7. renderReport — KPI table, P&L walk, checklist, fees, warnings
 * --------------------------------------------------------------------- */

/**
 * Module state: last rendered bundle (for copy/print/summary).
 * cite: [app.js:render-state]
 */
var _lastRender = { close: null, pl: null };

/**
 * Master renderer: KPI table + P&L walk + warnings + fee table +
 * checklist + reorder/replies/PO. Idempotent — safe to call twice.
 *
 * Validates first (warnings render even when numbers are partial), so
 * a half-pasted CSV still shows *something* plus clear flags instead
 * of a blank page.
 *
 * @param {object} close Normalised bundle (parseCloseCSV/JSON output).
 * @param {object} [pl] Optional buildPL output (recomputed if omitted).
 * @returns {object} { close, pl } for chaining/tests.
 * cite: [app.js:renderReport]
 */
function renderReport(close, pl) {
  close = close || { kpis: {}, doToday: [], reorder: [], leaks: [] };
  pl = pl || buildPL(close);
  _lastRender = { close: close, pl: pl };
  copySummary._last = { close: close, pl: pl };
  try {
    renderHeadline(close, pl);
    renderKPITable(close, pl);
    renderPLWalk(close, pl);
    renderWarnings(close, pl);
    renderFeeTable(close, pl);
    renderChecklist(close, pl);
    renderDetailTables(close, pl);
    renderExports(close, pl);
  } catch (e) {
    setStatus("Render error: " + e);
  }
  return { close: close, pl: pl };
}

/**
 * Render headline + date + shop + citation count.
 * @param {object} close Bundle.
 * @param {object} pl P&L.
 * cite: [app.js:render-headline]
 */
function renderHeadline(close, pl) {
  var h = accById("reportHeadline");
  if (h) {
    h.textContent = close.headline || ("Profit " + accFmtUSD(pl.profit) + " (" + accFmtPct(pl.marginPct) + ")");
  }
  var meta = accById("reportMeta");
  if (meta) {
    meta.textContent = "Date " + (close.date || "—") + " · Shop " + (close.shop || "our shop") +
      " · " + (close.citationsFound || 0) + " citation(s) · delimiter '" + (close.delimiter === "\t" ? "TAB" : (close.delimiter || ",")) + "'";
  }
}

/**
 * Render KPI table rows.
 * @param {object} close Bundle.
 * @param {object} pl P&L.
 * cite: [app.js:render-kpi]
 */
function renderKPITable(close, pl) {
  var tb = accById("kpiBody");
  if (!tb) {
    return;
  }
  var k = close.kpis || {};
  function citeFor(key) {
    // Best-effort source hints (generic close.csv section names).
    var map = {
      gmv: "[orders] gmv", fees: "[orders] fees", shipping: "[orders] shipping",
      cogs: "[inventory.csv] supplier COGS", true_profit: "[orders] gmv/fees + supplier COGS",
      margin_pct: "profit/GMV", orders: "[orders] count", aov: "GMV/orders",
      best_seller: "[orders] best seller", money_at_risk_usd: "[instagram_dm.txt]/[reviews.csv]"
    };
    return map[key] || "";
  }
  var rows = [
    ["GMV", accFmtUSD(pl.gmv), citeFor("gmv")],
    ["Marketplace fees", accFmtUSD(pl.fees) + (isFinite(pl.feeActual) ? " (" + (pl.feeActual * 100).toFixed(2) + "% of GMV)" : ""), citeFor("fees")],
    ["Shipping paid", accFmtUSD(pl.shipping), citeFor("shipping")],
    ["Net payout (GMV−fees−ship)", accFmtUSD(pl.net), "[orders] payout"],
    ["COGS", accFmtUSD(pl.cogs), citeFor("cogs")],
    ["True profit (recomputed)", accFmtUSD(pl.profit), citeFor("true_profit")],
    ["Stated profit (file)", isFinite(pl.statedProfit) ? accFmtUSD(pl.statedProfit) : "—", "close.csv metric true_profit"],
    ["Margin", accFmtPct(pl.marginPct), citeFor("margin_pct")],
    ["Orders", String(pl.orders), citeFor("orders")],
    ["AOV", accFmtUSD(pl.aov), citeFor("aov")],
    ["Best seller", accEsc(String(k.best_seller || "—")), citeFor("best_seller")],
    ["Money at risk", accFmtUSD(accNum(k.money_at_risk_usd, 0)), citeFor("money_at_risk_usd")]
  ];
  tb.innerHTML = rows.map(function (r) {
    return "<tr><td>" + accEsc(r[0]) + "</td><td class=\"num\">" + r[1] + "</td><td class=\"cite\">" + accEsc(r[2]) + "</td></tr>";
  }).join("");
}

/**
 * Render the P&L walk with div-width bars.
 *
 * Bar idiom: each `.bar > span` width is % of GMV (clamped 0..100).
 * Profit bar is green, loss bar red, cost bars amber/grey. Numbers
 * never lie via widths alone — exact $ labels sit next to each bar.
 *
 * @param {object} close Bundle.
 * @param {object} pl P&L.
 * cite: [app.js:render-plwalk]
 */
function renderPLWalk(close, pl) {
  var wrap = accById("plWalk");
  if (!wrap) {
    return;
  }
  var html = pl.steps.map(function (s) {
    var cls = "bar-total";
    if (s.kind === "cost") {
      cls = "bar-cost";
    } else if (s.kind === "loss") {
      cls = "bar-loss";
    } else if (s.kind === "profit") {
      cls = "bar-profit";
    }
    var w = accClamp(s.widthPct, 0, 100).toFixed(1);
    return "<div class=\"plrow\">" +
      "<div class=\"pllabel\">" + accEsc(s.label) + " <b>" + accFmtUSD(s.amount) + "</b></div>" +
      "<div class=\"bar " + cls + "\"><span style=\"width:" + w + "%\"></span></div>" +
      "<div class=\"plpct\">" + w + "% of GMV</div>" +
      "</div>";
  }).join("");
  // Identity footer: GMV − fees − ship − COGS = profit.
  html += "<div class=\"plidentity\">" + accFmtUSD(pl.gmv) + " − " + accFmtUSD(pl.fees) +
    " − " + accFmtUSD(pl.shipping) + " − " + accFmtUSD(pl.cogs) +
    " = <b>" + accFmtUSD(pl.profit) + "</b> (" + accFmtPct(pl.marginPct) + ")</div>";
  wrap.innerHTML = html;
}

/**
 * Render validation warnings (errors red, warns amber, infos grey).
 * @param {object} close Bundle.
 * @param {object} pl P&L.
 * cite: [app.js:render-warnings]
 */
function renderWarnings(close, pl) {
  var box = accById("warnBox");
  var count = accById("warnCount");
  if (!box) {
    return;
  }
  var warns = pl.warnings || [];
  if (count) {
    var errs = warns.filter(function (w) {
      return w.severity === "error";
    }).length;
    count.textContent = warns.length === 0 ? "0 flags — clean" : warns.length + " flag(s) · " + errs + " error(s)";
  }
  if (warns.length === 0) {
    box.innerHTML = "<div class=\"warn ok\">Clean — no validation flags. GMV math checks out and citations are present.</div>";
    return;
  }
  box.innerHTML = warns.map(function (w) {
    var cls = w.severity === "error" ? "warn err" : (w.severity === "warn" ? "warn amber" : "warn info");
    return "<div class=\"" + cls + "\"><b>[" + accEsc(w.severity.toUpperCase()) + " · " + accEsc(w.code) + "]</b> " + accEsc(w.message) + "</div>";
  }).join("");
}

/**
 * Render fee-benchmark table (shop actual vs 5 marketplaces).
 * @param {object} close Bundle.
 * @param {object} pl P&L.
 * cite: [app.js:render-fees]
 */
function renderFeeTable(close, pl) {
  var tb = accById("feeBody");
  if (!tb) {
    return;
  }
  var actual = accNum(pl.fees, 0);
  var rows = benchmarkFees(pl.gmv, pl.fees, pl.orders).map(function (r) {
    var verdict = r.delta >= 0
      ? "<span class=\"save\">saves " + accFmtUSD(r.delta) + "</span>"
      : "<span class=\"extra\">costs extra " + accFmtUSD(-r.delta) + "</span>";
    return "<tr><td>" + accEsc(r.name) + "<div class=\"tiny\">" + accEsc(r.note) + "</div></td>" +
      "<td class=\"num\">" + (r.rate * 100).toFixed(2) + "% + " + accFmtUSD(r.fixed) + "</td>" +
      "<td class=\"num\">" + accFmtUSD(r.hypo) + "</td>" +
      "<td class=\"num\">" + verdict + "</td></tr>";
  }).join("");
  tb.innerHTML = rows;
  var actualEl = accById("feeActual");
  if (actualEl) {
    actualEl.textContent = "Shop actual: " + accFmtUSD(actual) +
      (isFinite(pl.feeActual) ? " (" + (pl.feeActual * 100).toFixed(2) + "% of " + accFmtUSD(pl.gmv) + " GMV on " + pl.orders + " orders)" : "");
  }
}

/**
 * Render the 6-step reconciliation checklist (checkboxes persist).
 * @param {object} close Bundle.
 * @param {object} pl P&L.
 * cite: [app.js:render-checklist]
 */
function renderChecklist(close, pl) {
  var box = accById("checkList");
  if (!box) {
    return;
  }
  var date = close.date || "";
  var map = ChecklistStore.load(date);
  box.innerHTML = CHECKLIST_STEPS.map(function (s) {
    var checked = map[s.id] ? " checked" : "";
    return "<label class=\"check\"><input type=\"checkbox\" data-step=\"" + accEsc(s.id) + "\"" + checked + ">" +
      "<span><b>" + accEsc(s.title) + "</b><span class=\"tiny\">" + accEsc(s.detail) + "</span></span></label>";
  }).join("");
  // Wire toggles (rebind each render — innerHTML wipes listeners).
  accQueryAll("input[data-step]", box).forEach(function (cb) {
    cb.addEventListener("change", function () {
      var id = cb.getAttribute("data-step");
      var updated = ChecklistStore.toggle(id, date);
      renderCheckProgress(updated);
    });
  });
  renderCheckProgress(map);
}

/**
 * Render checklist progress "n/6" + bar.
 * @param {object} map Checked map.
 * cite: [app.js:render-check-progress]
 */
function renderCheckProgress(map) {
  var n = ChecklistStore.count(map);
  var label = accById("checkProgress");
  if (label) {
    label.textContent = n + "/6 steps checked" + (n === 6 ? " — ready to file" : "");
  }
  var bar = accById("checkBarFill");
  if (bar) {
    bar.style.width = ((n / 6) * 100).toFixed(1) + "%";
  }
}

/**
 * Render reorder / leaks / replies / PO detail tables.
 * @param {object} close Bundle.
 * @param {object} pl P&L.
 * cite: [app.js:render-details]
 */
function renderDetailTables(close, pl) {
  var rb = accById("reorderBody");
  if (rb) {
    if (!close.reorder || !close.reorder.length) {
      rb.innerHTML = "<tr><td colspan=\"5\" class=\"muted\">No reorder rows — stock healthy or section missing from CSV.</td></tr>";
    } else {
      rb.innerHTML = close.reorder.map(function (r) {
        return "<tr><td>" + accEsc(r.product) + "</td><td class=\"num\">" + accEsc(r.on_hand) +
          "</td><td class=\"num\">" + accEsc(r.days_left) + "d</td><td class=\"num\">" +
          accEsc(r.reorder_qty) + "</td><td class=\"cite\">" + accEsc(r.citation || "— missing") + "</td></tr>";
      }).join("");
    }
  }
  var lb = accById("leakBody");
  if (lb) {
    var leaks = close.leaks || [];
    if (!leaks.length) {
      lb.innerHTML = "<tr><td colspan=\"4\" class=\"muted\">No leaks in this close — push the best seller.</td></tr>";
    } else {
      lb.innerHTML = leaks.map(function (l) {
        return "<tr><td>" + accEsc(l.leak) + "</td><td class=\"num\">" + accEsc(l.amount_usd || "—") +
          "</td><td>" + accEsc(l.note) + "</td><td class=\"cite\">" + accEsc(l.evidence || "— missing") + "</td></tr>";
      }).join("");
    }
  }
  var dt = accById("doTodayList");
  if (dt) {
    var items = close.doToday || [];
    dt.innerHTML = items.length
      ? items.map(function (t, i) {
        return "<div>" + (i + 1) + ". " + accEsc(t) + "</div>";
      }).join("")
      : "<div class=\"muted\">No do-today items parsed.</div>";
  }
  var po = accById("poPre");
  if (po) {
    po.textContent = close.poDraft || "(no PO draft in this bundle — reorder section covers it)";
  }
  var rp = accById("replyList");
  if (rp) {
    var replies = close.replies || [];
    rp.innerHTML = replies.length
      ? replies.map(function (q) {
        return "<div class=\"reply\"><b>" + accEsc(q.priority || "reply") + " · " + accEsc(q.channel) +
          " · " + accEsc(q.customer) + "</b><div class=\"tiny\">" + accEsc(q.summary) +
          "</div><div class=\"tiny cite\">" + accEsc(q.citation || "— missing citation") +
          "</div></div>";
      }).join("")
      : "<div class=\"muted\">No reply queue in this bundle (CSV carries KPIs; JSON carries drafts).</div>";
  }
}

/**
 * Render export-row state (download buttons enabled when data exists).
 * @param {object} close Bundle.
 * @param {object} pl P&L.
 * cite: [app.js:render-exports]
 */
function renderExports(close, pl) {
  var btns = accQueryAll("[data-needs-data]");
  var has = isFinite(pl.gmv) && pl.gmv !== 0;
  btns.forEach(function (b) {
    try {
      b.disabled = !has && !close.headline;
    } catch (e) { /* ignore */ }
  });
}

/* ---------------------------------------------------------------------
 * 8. Input wiring — paste, file upload, JSON, API, boot
 * --------------------------------------------------------------------- */

/**
 * Handle pasted/typed text: auto-detect CSV vs JSON.
 *
 * JSON starts with `{` (after BOM/whitespace); everything else is
 * treated as CSV (close.csv starts with `DAILY CLOSE`). Renders +
 * statuses. Never throws to the button handler.
 *
 * cite: [app.js:handlePaste]
 */
function handlePasteInput() {
  try {
    var ta = accById("pasteArea");
    var raw = ta ? ta.value : "";
    if (!raw || !raw.trim()) {
      setStatus("Paste close.csv or close.json first — or press Sample data.");
      return null;
    }
    var s = stripBOM(raw).trim();
    var close;
    if (s[0] === "{") {
      close = parseCloseJSON(s);
    } else {
      close = parseCloseCSV(raw);
    }
    var pl = buildPL(close);
    renderReport(close, pl);
    // Persist last bundle for the next visit (24h-ish, best-effort).
    try {
      localStorage.setItem("acct_last_close", JSON.stringify({ date: close.date, headline: close.headline, kpis: close.kpis }));
    } catch (e) { /* ignore */ }
    setStatus("Parsed " + (close.kind === "json" ? "JSON" : "CSV") +
      " — GMV " + accFmtUSD(pl.gmv) + ", profit " + accFmtUSD(pl.profit) +
      ", " + (close.citationsFound || 0) + " citation(s), " + pl.warnings.length + " flag(s).");
    return close;
  } catch (e) {
    setStatus("Could not parse input: " + e);
    return null;
  }
}

/**
 * Handle a file upload (close.csv / close.json / .txt paste).
 *
 * Reads via FileReader (UTF-8). Large files (>2MB) warn but still try.
 *
 * @param {File} file Uploaded file.
 * cite: [app.js:handleFile]
 */
function handleFile(file) {
  if (!file) {
    return;
  }
  try {
    if (file.size > 2 * 1024 * 1024) {
      setStatus("Large file (" + Math.round(file.size / 1024) + "KB) — parsing anyway…");
    }
    var rd = new FileReader();
    rd.onload = function () {
      try {
        var text = String(rd.result || "");
        var ta = accById("pasteArea");
        if (ta) {
          ta.value = text.slice(0, 200000); // cap textarea, parse full text
        }
        var name = (file.name || "").toLowerCase();
        var close = (name.slice(-5) === ".json" || stripBOM(text).trim()[0] === "{")
          ? parseCloseJSON(text)
          : parseCloseCSV(text);
        var pl = buildPL(close);
        renderReport(close, pl);
        setStatus("Loaded " + file.name + " (" + Math.round(file.size / 1024) + "KB) — " + (close.citationsFound || 0) + " citation(s).");
      } catch (e) {
        setStatus("Could not read file: " + e);
      }
    };
    rd.onerror = function () {
      setStatus("File read failed — try paste instead.");
    };
    rd.readAsText(file, "utf-8");
  } catch (e) {
    setStatus("Upload failed: " + e);
  }
}

/**
 * Fetch the static sample JSON (http(s) only; file:// falls back).
 *
 * Tries ../assets/close-sample.json then ./assets fallback, then the
 * inline DEMO_CLOSE_JSON. Demonstrates the offline rule: network is
 * best-effort, inline demo is the guarantee.
 *
 * @returns {Promise<object>} Normalised bundle.
 * cite: [app.js:loadSampleJSON]
 */
function loadSampleJSON() {
  var urls = ["../assets/close-sample.json", "web/assets/close-sample.json", "assets/close-sample.json"];
  function tryNext(i) {
    if (i >= urls.length) {
      return Promise.resolve(loadDemoJSON());
    }
    return fetch(urls[i], { cache: "no-store" }).then(function (r) {
      if (!r.ok) {
        throw new Error("HTTP " + r.status);
      }
      return r.json();
    }).then(function (obj) {
      var close = parseCloseJSON(obj);
      var pl = buildPL(close);
      renderReport(close, pl);
      setStatus("Loaded static sample JSON (" + urls[i] + ") — offline fallback is inline demo.");
      return close;
    }).catch(function () {
      return tryNext(i + 1);
    });
  }
  try {
    return tryNext(0);
  } catch (e) {
    return Promise.resolve(loadDemoJSON());
  }
}

/**
 * Run Daily Close demo via same-origin API (progressive enhancement).
 *
 * POST /api/v1/seller/close {demo:true, seed:42}. Fails gracefully
 * offline (file:// or server down) with a fallback to inline demo —
 * old sections keep working without a server either way.
 *
 * cite: [app.js:runCloseAPI]
 */
function runCloseAPI() {
  setStatus("Running Daily Close demo via API (free, local)…");
  var base = "";
  try {
    var q = new URLSearchParams(location.search).get("api");
    base = q || localStorage.getItem("omni_api") || location.origin;
    if (location.protocol === "file:") {
      base = localStorage.getItem("omni_api") || "";
    }
  } catch (e) {
    base = "";
  }
  if (!base) {
    setStatus("No API reachable (file://) — loaded inline demo instead.");
    return Promise.resolve(loadDemoCSV());
  }
  return fetch(base + "/api/v1/seller/close", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ demo: true, seed: 42, shop: "our shop" })
  }).then(function (r) {
    if (!r.ok) {
      throw new Error("HTTP " + r.status);
    }
    return r.json();
  }).then(function (obj) {
    var close = parseCloseJSON(obj);
    var pl = buildPL(close);
    renderReport(close, pl);
    setStatus("Daily Close via API — profit " + accFmtUSD(pl.profit) + " (live bundle, $0).");
    return close;
  }).catch(function (e) {
    setStatus("API failed (" + e + ") — loaded inline demo instead.");
    return loadDemoCSV();
  });
}

/**
 * Download the current close as CSV (re-serialised from bundle).
 * cite: [app.js:downloadCSV]
 */
function downloadCSV() {
  var st = _lastRender;
  if (!st || !st.close) {
    setStatus("Nothing to download — press Sample data first.");
    return false;
  }
  var c = st.close;
  var k = (c.kpis && c.kpis._raw) || c.kpis || {};
  var lines = ["metric,value"];
  ["gmv", "fees", "shipping", "net", "cogs", "true_profit", "margin_pct", "orders", "aov", "money_at_risk_usd"].forEach(function (key) {
    var v = k[key] != null ? k[key] : (c.kpis ? c.kpis[key] : "");
    // Quote when the value contains comma/quote/newline.
    var s = String(v == null ? "" : v);
    if (/[",\n]/.test(s)) {
      s = "\"" + s.replace(/"/g, "\"\"") + "\"";
    }
    lines.push(key + "," + s);
  });
  var ok = accDownload("accountant-close.csv", "DAILY CLOSE," + (c.date || "") + "," + (c.headline || "") + "\n\n" + lines.join("\n") + "\n", "text/csv");
  setStatus(ok ? "Downloaded accountant-close.csv." : "Download blocked — use Copy summary.");
  return ok;
}

/**
 * Wire all buttons/inputs on boot. Idempotent.
 * cite: [app.js:wireUI]
 */
function wireUI() {
  function on(id, ev, fn) {
    try {
      var el = accById(id);
      if (el && !el._acctWired) {
        el.addEventListener(ev, fn);
        el._acctWired = true;
      }
    } catch (e) { /* ignore */ }
  }
  on("parseBtn", "click", handlePasteInput);
  on("sampleCsvBtn", "click", loadDemoCSV);
  on("sampleJsonBtn", "click", loadSampleJSON);
  on("apiBtn", "click", runCloseAPI);
  on("printBtn", "click", printReport);
  on("copyBtn", "click", copySummary);
  on("csvBtn", "click", downloadCSV);
  on("clearBtn", "click", function () {
    var ta = accById("pasteArea");
    if (ta) {
      ta.value = "";
    }
    setStatus("Cleared input — paste a new close.csv/close.json or press Sample data.");
  });
  on("resetCheckBtn", "click", function () {
    var d = (_lastRender.close && _lastRender.close.date) || "";
    ChecklistStore.reset(d);
    renderChecklist(_lastRender.close || { kpis: {} }, _lastRender.pl || buildPL({ kpis: {} }));
    setStatus("Checklist reset for " + (d || "this close") + ".");
  });
  // File input + drag-drop zone.
  try {
    var fi = accById("fileInput");
    if (fi && !fi._acctWired) {
      fi.addEventListener("change", function (e) {
        if (e.target.files && e.target.files[0]) {
          handleFile(e.target.files[0]);
        }
      });
      fi._acctWired = true;
    }
    var dz = accById("dropZone");
    if (dz && !dz._acctWired) {
      ["dragover", "dragenter"].forEach(function (ev) {
        dz.addEventListener(ev, function (e) {
          e.preventDefault();
          dz.classList.add("drag");
        });
      });
      ["dragleave", "drop"].forEach(function (ev) {
        dz.addEventListener(ev, function (e) {
          e.preventDefault();
          dz.classList.remove("drag");
        });
      });
      dz.addEventListener("drop", function (e) {
        if (e.dataTransfer && e.dataTransfer.files && e.dataTransfer.files[0]) {
          handleFile(e.dataTransfer.files[0]);
        }
      });
      dz.addEventListener("click", function () {
        if (fi) {
          fi.click();
        }
      });
      dz._acctWired = true;
    }
  } catch (e) { /* ignore */ }
  // Keyboard: p print, c copy, d demo (when not typing).
  try {
    if (!document._acctKeys) {
      document.addEventListener("keydown", function (e) {
        var t = (e.target && e.target.tagName) || "";
        if (t === "INPUT" || t === "TEXTAREA") {
          return;
        }
        if (e.key === "p") {
          printReport();
        } else if (e.key === "c") {
          copySummary();
        } else if (e.key === "d") {
          loadDemoCSV();
        }
      });
      document._acctKeys = true;
    }
  } catch (e) { /* ignore */ }
  // Wire Section 8b: Offline VCP v1 Cryptographic Proof Verifier
  try {
    var vbtn = accById("vcpVerifyBtn");
    if (vbtn && !vbtn._acctWired) {
      vbtn.addEventListener("click", function () {
        runOfflineVcpUI();
      });
      vbtn._acctWired = true;
    }
    var vfi = accById("vcpFileInput");
    if (vfi && !vfi._acctWired) {
      vfi.addEventListener("change", function (e) {
        if (e.target.files && e.target.files[0]) {
          var rd = new FileReader();
          rd.onload = function () {
            var ta = accById("vcpProofArea");
            if (ta) { ta.value = String(rd.result || ""); }
            runOfflineVcpUI();
          };
          rd.readAsText(e.target.files[0]);
        }
      });
      vfi._acctWired = true;
    }
  } catch (e) { /* ignore */ }
  // Wire Section 8c: Offline Audit Packet Verifier (v2.4)
  try {
    var apFolder = accById("auditPacketFiles");
    if (apFolder && !apFolder._acctWired) {
      apFolder.addEventListener("change", function (e) {
        if (e.target.files && e.target.files.length) {
          runAuditPacketFileList(e.target.files, "folder picker");
        }
      });
      apFolder._acctWired = true;
    }
    var apMulti = accById("auditPacketMulti");
    if (apMulti && !apMulti._acctWired) {
      apMulti.addEventListener("change", function (e) {
        if (e.target.files && e.target.files.length) {
          runAuditPacketFileList(e.target.files, "multi-file picker");
        }
      });
      apMulti._acctWired = true;
    }
    var apDemoBtn = accById("btnAuditPacketDemo");
    if (apDemoBtn && !apDemoBtn._acctWired) {
      apDemoBtn.addEventListener("click", function () {
        loadDemoAuditPacket({ tamper: false });
      });
      apDemoBtn._acctWired = true;
    }
    var apTamperBtn = accById("btnAuditPacketTamperDemo");
    if (apTamperBtn && !apTamperBtn._acctWired) {
      apTamperBtn.addEventListener("click", function () {
        loadDemoAuditPacket({ tamper: true });
      });
      apTamperBtn._acctWired = true;
    }
    var apResetBtn = accById("btnAuditPacketReset");
    if (apResetBtn && !apResetBtn._acctWired) {
      apResetBtn.addEventListener("click", function () {
        resetAuditPacketUI();
      });
      apResetBtn._acctWired = true;
    }
  } catch (e) { /* ignore */ }
  // Restore last close hint (best-effort).
  try {
    var raw = localStorage.getItem("acct_last_close");
    if (raw) {
      var last = JSON.parse(raw);
      if (last && last.headline) {
        setStatus("Welcome back — last close: " + last.headline);
      }
    }
  } catch (e) { /* ignore */ }
}

/* ---------------------------------------------------------------------
 * 8b. Verifiable Close Protocol (VCP v1) — 100% Offline SHA-256 Verifier
 * RFC-8785 (JCS) canonical JSON + RFC-6962 domain-separated Merkle trees
 * Bit-for-bit parity with Python src/omni_one/core/proof.py.
 * cite: [app.js:vcp-verifier]
 * --------------------------------------------------------------------- */

/**
 * RFC-8785 JCS-compatible canonical JSON string (sorted keys, compact).
 * Matches Python core/proof.py canonical_json bit-for-bit.
 * @param {*} obj Any JSON-serializable value.
 * @returns {string}
 */
function vcpCanonicalJSON(obj) {
  if (obj === null || obj === undefined) { return "null"; }
  var t = typeof obj;
  if (t === "boolean") { return obj ? "true" : "false"; }
  if (t === "number") {
    if (!isFinite(obj)) { return "null"; }
    return Object.is(obj, -0) ? "0" : JSON.stringify(obj);
  }
  if (t === "string") { return JSON.stringify(obj); }
  if (Array.isArray(obj)) {
    return "[" + obj.map(vcpCanonicalJSON).join(",") + "]";
  }
  var keys = Object.keys(obj).sort();
  var parts = [];
  for (var i = 0; i < keys.length; i++) {
    var k = keys[i];
    if (obj[k] !== undefined) {
      parts.push(JSON.stringify(k) + ":" + vcpCanonicalJSON(obj[k]));
    }
  }
  return "{" + parts.join(",") + "}";
}

function _vcpUtf8Bytes(str) {
  if (typeof TextEncoder !== "undefined") {
    return new TextEncoder().encode(str);
  }
  if (typeof Buffer !== "undefined") {
    var buf = Buffer.from(str, "utf8");
    return new Uint8Array(buf.buffer, buf.byteOffset, buf.byteLength);
  }
  var out = [];
  var s = String(str || "");
  for (var i = 0; i < s.length; i++) {
    var code = s.charCodeAt(i);
    if (code < 0x80) {
      out.push(code);
    } else if (code < 0x800) {
      out.push(0xc0 | (code >> 6), 0x80 | (code & 0x3f));
    } else if (code >= 0xd800 && code <= 0xdbff && i + 1 < s.length) {
      var next = s.charCodeAt(++i);
      var cp = 0x10000 + ((code - 0xd800) << 10) + (next - 0xdc00);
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

function _vcpHexToBytes(hex) {
  var h = String(hex || "").trim();
  if (!h || h.length % 2 !== 0 || !/^[0-9a-fA-F]+$/.test(h)) {
    throw new Error("Invalid hex string in Merkle proof");
  }
  var out = new Uint8Array(h.length / 2);
  for (var i = 0; i < out.length; i++) {
    out[i] = parseInt(h.substr(i * 2, 2), 16);
  }
  return out;
}

function _vcpBytesToHex(bytes) {
  var hex = "";
  for (var i = 0; i < bytes.length; i++) {
    var b = bytes[i].toString(16);
    hex += (b.length === 1 ? "0" : "") + b;
  }
  return hex;
}

/**
 * Pure-JavaScript FIPS 180-4 SHA-256 implementation (zero dependencies).
 * Guarantees 100% offline verification even on file:// (Safari/Firefox) or
 * non-HTTPS LAN origins where Web Crypto `crypto.subtle` is unavailable.
 * @param {Uint8Array|ArrayBuffer|number[]|string} input Input bytes (or UTF-8 string).
 * @returns {string} Lowercase 64-char SHA-256 hex digest.
 */
var _VCP_SHA256_K = [
  0x428a2f98, 0x71374491, 0xb5c0fbcf, 0xe9b5dba5, 0x3956c25b, 0x59f111f1, 0x923f82a4, 0xab1c5ed5,
  0xd807aa98, 0x12835b01, 0x243185be, 0x550c7dc3, 0x72be5d74, 0x80deb1fe, 0x9bdc06a7, 0xc19bf174,
  0xe49b69c1, 0xefbe4786, 0x0fc19dc6, 0x240ca1cc, 0x2de92c6f, 0x4a7484aa, 0x5cb0a9dc, 0x76f988da,
  0x983e5152, 0xa831c66d, 0xb00327c8, 0xbf597fc7, 0xc6e00bf3, 0xd5a79147, 0x06ca6351, 0x14292967,
  0x27b70a85, 0x2e1b2138, 0x4d2c6dfc, 0x53380d13, 0x650a7354, 0x766a0abb, 0x81c2c92e, 0x92722c85,
  0xa2bfe8a1, 0xa81a664b, 0xc24b8b70, 0xc76c51a3, 0xd192e819, 0xd6990624, 0xf40e3585, 0x106aa070,
  0x19a4c116, 0x1e376c08, 0x2748774c, 0x34b0bcb5, 0x391c0cb3, 0x4ed8aa4a, 0x5b9cca4f, 0x682e6ff3,
  0x748f82ee, 0x78a5636f, 0x84c87814, 0x8cc70208, 0x90befffa, 0xa4506ceb, 0xbef9a3f7, 0xc67178f2
];

function _vcpPureSha256Hex(input) {
  var bytes;
  if (typeof input === "string") {
    bytes = _vcpUtf8Bytes(input);
  } else if (input instanceof Uint8Array) {
    bytes = input;
  } else if (typeof ArrayBuffer !== "undefined" && input instanceof ArrayBuffer) {
    bytes = new Uint8Array(input);
  } else if (ArrayBuffer.isView && ArrayBuffer.isView(input)) {
    bytes = new Uint8Array(input.buffer, input.byteOffset, input.byteLength);
  } else {
    bytes = new Uint8Array(input || 0);
  }

  var len = bytes.length;
  var bitLen = len * 8;
  // Total padded length: multiple of 64 bytes with room for 0x80 + 8-byte length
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

  var h0 = 0x6a09e667 | 0;
  var h1 = 0xbb67ae85 | 0;
  var h2 = 0x3c6ef372 | 0;
  var h3 = 0xa54ff53a | 0;
  var h4 = 0x510e527f | 0;
  var h5 = 0x9b05688c | 0;
  var h6 = 0x1f83d9ab | 0;
  var h7 = 0x5be0cd19 | 0;
  var w = new Int32Array(64);
  var K = _VCP_SHA256_K;

  for (var offset = 0; offset < paddedLen; offset += 64) {
    var i;
    for (i = 0; i < 16; i++) {
      var j = offset + (i << 2);
      w[i] = ((msg[j] << 24) | (msg[j + 1] << 16) | (msg[j + 2] << 8) | msg[j + 3]) | 0;
    }
    for (i = 16; i < 64; i++) {
      var w15 = w[i - 15];
      var s0 = ((w15 >>> 7) | (w15 << 25)) ^ ((w15 >>> 18) | (w15 << 14)) ^ (w15 >>> 3);
      var w2 = w[i - 2];
      var s1 = ((w2 >>> 17) | (w2 << 15)) ^ ((w2 >>> 19) | (w2 << 13)) ^ (w2 >>> 10);
      w[i] = (w[i - 16] + s0 + w[i - 7] + s1) | 0;
    }

    var a = h0;
    var b = h1;
    var c = h2;
    var d = h3;
    var e = h4;
    var f = h5;
    var g = h6;
    var h = h7;

    for (i = 0; i < 64; i++) {
      var S1 = ((e >>> 6) | (e << 26)) ^ ((e >>> 11) | (e << 21)) ^ ((e >>> 25) | (e << 7));
      var ch = (e & f) ^ ((~e) & g);
      var temp1 = (h + S1 + ch + K[i] + w[i]) | 0;
      var S0 = ((a >>> 2) | (a << 30)) ^ ((a >>> 13) | (a << 19)) ^ ((a >>> 22) | (a << 10));
      var maj = (a & b) ^ (a & c) ^ (b & c);
      var temp2 = (S0 + maj) | 0;

      h = g;
      g = f;
      f = e;
      e = (d + temp1) | 0;
      d = c;
      c = b;
      b = a;
      a = (temp1 + temp2) | 0;
    }

    h0 = (h0 + a) | 0;
    h1 = (h1 + b) | 0;
    h2 = (h2 + c) | 0;
    h3 = (h3 + d) | 0;
    h4 = (h4 + e) | 0;
    h5 = (h5 + f) | 0;
    h6 = (h6 + g) | 0;
    h7 = (h7 + h) | 0;
  }

  var words = [h0, h1, h2, h3, h4, h5, h6, h7];
  var hexOut = "";
  for (var wi = 0; wi < 8; wi++) {
    hexOut += ("00000000" + (words[wi] >>> 0).toString(16)).slice(-8);
  }
  return hexOut;
}

var _vcpLastCryptoProvider = "web-crypto";

/**
 * Compute SHA-256 hex digest using Web Crypto when available, with automatic
 * pure-JS FIPS 180-4 fallback when `crypto.subtle` is absent (e.g. file://
 * Safari/Firefox or non-HTTPS LAN origins).
 * @param {Uint8Array} bytes Input bytes.
 * @returns {Promise<string>} Lowercase 64-char hex digest.
 */
async function vcpSha256Hex(bytes) {
  if (typeof crypto !== "undefined" && crypto && crypto.subtle && typeof crypto.subtle.digest === "function") {
    try {
      var digest = await crypto.subtle.digest("SHA-256", bytes);
      _vcpLastCryptoProvider = "web-crypto";
      return _vcpBytesToHex(new Uint8Array(digest));
    } catch (_err) {
      /* fall through to pure-JS FIPS 180-4 SHA-256 */
    }
  }
  _vcpLastCryptoProvider = "pure-js-fips180-4";
  return _vcpPureSha256Hex(bytes);
}

async function vcpHashLeaf(text) {
  var payload = _vcpUtf8Bytes(text);
  var combined = new Uint8Array(1 + payload.length);
  combined[0] = 0x00;
  combined.set(payload, 1);
  return vcpSha256Hex(combined);
}

async function vcpHashNode(leftHex, rightHex) {
  var left = _vcpHexToBytes(leftHex);
  var right = _vcpHexToBytes(rightHex);
  var combined = new Uint8Array(1 + left.length + right.length);
  combined[0] = 0x01;
  combined.set(left, 1);
  combined.set(right, 1 + left.length);
  return vcpSha256Hex(combined);
}

async function vcpMerkleRoot(leafHashes) {
  if (!leafHashes || !leafHashes.length) {
    return vcpSha256Hex(_vcpUtf8Bytes("OMNI-ONE:VCP:EMPTY"));
  }
  var level = leafHashes.slice();
  while (level.length > 1) {
    if (level.length % 2 === 1) {
      level.push(level[level.length - 1]);
    }
    var next = [];
    for (var i = 0; i < level.length; i += 2) {
      next.push(await vcpHashNode(level[i], level[i + 1]));
    }
    level = next;
  }
  return level[0];
}

function vcpAccountingPayload(closeObj) {
  var p = {
    shop: closeObj.shop || "",
    locale: closeObj.locale || "en",
    headline: closeObj.headline || "",
    kpis: closeObj.kpis || {},
    do_today: closeObj.do_today || [],
    reorder_sheet: closeObj.reorder_sheet || [],
    reply_queue: closeObj.reply_queue || [],
    money_leaks: closeObj.money_leaks || [],
    listing_fixes: closeObj.listing_fixes || [],
    po_draft: closeObj.po_draft || ""
  };
  if (Object.prototype.hasOwnProperty.call(closeObj, "sku_pnl")) {
    p.sku_pnl = closeObj.sku_pnl;
  }
  if (Object.prototype.hasOwnProperty.call(closeObj, "payout_reconciliation")) {
    p.payout_reconciliation = closeObj.payout_reconciliation;
  }
  if (Object.prototype.hasOwnProperty.call(closeObj, "health_score")) {
    p.health_score = closeObj.health_score;
  }
  return p;
}

/**
 * Verify a VCP v1 Selective-Disclosure certificate (disclosure_proof.json)
 * 100% offline using RFC-8785 JCS canonicalization + RFC-6962 (0x00/0x01)
 * Merkle inclusion path verification. Matches Python `verify_claim_disclosure`
 * bit-for-bit without revealing any other claims, customer PII, or supplier costs.
 * @param {object} disclosureObj Parsed selective-disclosure JSON object.
 * @returns {Promise<object>} { verified, mode, claim_id, claim, leaf_hash_ok, merkle_inclusion_ok, evidence_root, checks, computed, errors }
 */
async function verifyClaimDisclosureOffline(disclosureObj) {
  var errors = [];
  if (!disclosureObj || typeof disclosureObj !== "object") {
    return {
      verified: false,
      mode: "selective_disclosure",
      claim_id: null,
      claim: null,
      leaf_hash_ok: false,
      merkle_inclusion_ok: false,
      evidence_root: "",
      checks: { leaf_hash_ok: false, merkle_inclusion_ok: false },
      computed: {},
      errors: ["Invalid selective-disclosure JSON object"]
    };
  }
  var disc = (disclosureObj.disclosure && typeof disclosureObj.disclosure === "object" && !disclosureObj.claim)
    ? disclosureObj.disclosure
    : disclosureObj;
  var claim = disc.claim;
  var expectedRoot = String(disc.evidence_root || "").toLowerCase();
  var claimedLeaf = String(disc.leaf_hash || "").toLowerCase();
  var path = Array.isArray(disc.merkle_path) ? disc.merkle_path : null;

  if (!claim || typeof claim !== "object") {
    errors.push("Missing `claim` object in selective disclosure");
  }
  if (!expectedRoot) {
    errors.push("Missing `evidence_root` in selective disclosure");
  }
  if (!path) {
    errors.push("Missing `merkle_path` array in selective disclosure");
  }

  var computedLeaf = "";
  var leafOk = false;
  if (claim && typeof claim === "object") {
    computedLeaf = await vcpHashLeaf(vcpCanonicalJSON(claim));
    leafOk = Boolean(claimedLeaf) && (computedLeaf === claimedLeaf);
    if (!leafOk) {
      errors.push("leaf_hash mismatch (claim value or metadata altered)");
    }
  }

  var cur = computedLeaf;
  var merkleOk = false;
  if (leafOk && path && expectedRoot) {
    var pathValid = true;
    try {
      for (var i = 0; i < path.length; i++) {
        var step = path[i] || {};
        var side = step.side;
        var sib = String(step.hash || "").toLowerCase();
        if (!sib) {
          pathValid = false;
          errors.push("Empty sibling hash at merkle_path[" + i + "]");
          break;
        }
        if (side === "right") {
          cur = await vcpHashNode(cur, sib);
        } else if (side === "left") {
          cur = await vcpHashNode(sib, cur);
        } else {
          pathValid = false;
          errors.push("Invalid merkle_path side at step " + i + ": " + String(side));
          break;
        }
      }
    } catch (err) {
      pathValid = false;
      errors.push("Merkle path error: " + String(err && err.message ? err.message : err));
    }
    merkleOk = pathValid && (cur === expectedRoot);
    if (pathValid && !merkleOk) {
      errors.push("Merkle inclusion root mismatch (proof does not commit to evidence_root)");
    }
  }

  var verified = Boolean(leafOk && merkleOk && errors.length === 0);
  return {
    verified: verified,
    mode: "selective_disclosure",
    vcp_version: disc.vcp_version || "vcp-1.0",
    claim_id: (claim && typeof claim === "object") ? (claim.claim_id || null) : null,
    claim: claim || null,
    leaf_index: disc.leaf_index != null ? disc.leaf_index : null,
    leaf_hash_ok: leafOk,
    merkle_inclusion_ok: merkleOk,
    evidence_root: expectedRoot,
    close_digest: disc.close_digest || "",
    shop: disc.shop || "",
    date: disc.date || "",
    path_depth: path ? path.length : 0,
    crypto_provider: _vcpLastCryptoProvider,
    checks: {
      leaf_hash_ok: leafOk,
      merkle_inclusion_ok: merkleOk
    },
    computed: {
      leaf_hash: computedLeaf,
      evidence_root: cur
    },
    errors: errors
  };
}

/**
 * Independently verify a VCP v1 proof.json (+ optional raw close.json) OR a
 * selective-disclosure certificate (disclosure_proof.json) 100% offline.
 * @param {object} proofObj Parsed proof.json, disclosure_proof.json, or close.json containing full_proof.
 * @param {object|null} [closeObj] Optional raw close.json object.
 * @returns {Promise<object>} { verified, checks, errors, computed }
 */
async function verifyVcpOffline(proofObj, closeObj) {
  var errors = [];
  var checks = {};
  var computed = {};
  if (!proofObj || typeof proofObj !== "object") {
    return { verified: false, checks: {}, errors: ["Invalid JSON object"], computed: {} };
  }
  // Auto-detect selective-disclosure certificate (disclosure_proof.json)
  var discCandidate = (proofObj.disclosure && typeof proofObj.disclosure === "object" && !Array.isArray(proofObj.claims))
    ? proofObj.disclosure
    : proofObj;
  if (discCandidate && discCandidate.claim && Array.isArray(discCandidate.merkle_path) && !Array.isArray(proofObj.claims)) {
    return verifyClaimDisclosureOffline(discCandidate);
  }
  // Support pasting a close.json that embeds full_proof
  if (proofObj.full_proof && !proofObj.claims) {
    closeObj = closeObj || proofObj;
    proofObj = proofObj.full_proof;
  }

  // 1) evidence_root over claims
  if (Array.isArray(proofObj.claims)) {
    var claimLeaves = [];
    for (var i = 0; i < proofObj.claims.length; i++) {
      claimLeaves.push(await vcpHashLeaf(vcpCanonicalJSON(proofObj.claims[i])));
    }
    var evRoot = await vcpMerkleRoot(claimLeaves);
    computed.evidence_root = evRoot;
    checks.evidence_root_ok = (evRoot === proofObj.evidence_root);
    if (!checks.evidence_root_ok) {
      errors.push("evidence_root mismatch (claims tampered)");
    }
  } else {
    checks.evidence_root_ok = "skipped_summary_only";
  }

  // 2) inputs_root over input_manifest
  if (Array.isArray(proofObj.input_manifest)) {
    var fileLeaves = [];
    for (var j = 0; j < proofObj.input_manifest.length; j++) {
      fileLeaves.push(await vcpHashLeaf(vcpCanonicalJSON(proofObj.input_manifest[j])));
    }
    var inRoot = await vcpMerkleRoot(fileLeaves);
    computed.inputs_root = inRoot;
    checks.inputs_root_ok = (inRoot === proofObj.inputs_root);
    if (!checks.inputs_root_ok) {
      errors.push("inputs_root mismatch (input manifest tampered)");
    }
  } else {
    checks.inputs_root_ok = "skipped_summary_only";
  }

  // 3) close_digest (when raw close.json is available)
  if (closeObj && typeof closeObj === "object" && closeObj.kpis) {
    var dig = await vcpSha256Hex(_vcpUtf8Bytes(vcpCanonicalJSON(vcpAccountingPayload(closeObj))));
    computed.close_digest = dig;
    checks.close_digest_ok = (dig === proofObj.close_digest);
    if (!checks.close_digest_ok) {
      errors.push("close_digest mismatch (close.json figures altered)");
    }
  } else {
    checks.close_digest_ok = "skipped_no_close_json";
  }

  // 4) chain_hash
  var chainBody = {
    chain_prev: proofObj.chain_prev || "GENESIS",
    close_digest: proofObj.close_digest || "",
    evidence_root: proofObj.evidence_root || "",
    inputs_root: proofObj.inputs_root || "",
    shop: proofObj.shop || "",
    date: proofObj.date || ""
  };
  var ch = await vcpSha256Hex(_vcpUtf8Bytes(vcpCanonicalJSON(chainBody)));
  computed.chain_hash = ch;
  checks.chain_hash_ok = (ch === proofObj.chain_hash);
  if (!checks.chain_hash_ok) {
    errors.push("chain_hash mismatch (longitudinal chain link altered)");
  }

  return {
    verified: errors.length === 0 && checks.chain_hash_ok === true,
    mode: "full_close",
    checks: checks,
    computed: computed,
    errors: errors,
    crypto_provider: _vcpLastCryptoProvider,
    vcp_version: proofObj.vcp_version || "vcp-1.0",
    claim_count: Array.isArray(proofObj.claims) ? proofObj.claims.length : (proofObj.claim_count || 0)
  };
}

/**
 * UI handler for Section 8b offline VCP verifier.
 * Auto-detects full `proof.json` vs selective-disclosure `disclosure_proof.json`.
 */
async function runOfflineVcpUI() {
  var out = accById("vcpVerifyOut");
  var ta = accById("vcpProofArea");
  var paste = accById("pasteArea");
  var rawProof = (ta && ta.value ? ta.value.trim() : "");
  var rawClose = (paste && paste.value ? paste.value.trim() : "");
  var closeObj = null;
  if (rawClose && rawClose[0] === "{") {
    try { closeObj = JSON.parse(rawClose); } catch (e) { closeObj = null; }
  }
  var proofObj = null;
  if (rawProof) {
    try { proofObj = JSON.parse(rawProof); } catch (e) {
      if (out) { out.innerHTML = '<div class="warn error">Invalid proof JSON: ' + accEsc(String(e)) + "</div>"; }
      return null;
    }
  } else if (closeObj && (closeObj.full_proof || closeObj.proof || (closeObj.claim && Array.isArray(closeObj.merkle_path)))) {
    proofObj = closeObj.full_proof || closeObj.proof || closeObj;
  } else {
    if (out) { out.innerHTML = '<div class="warn info">Paste <code>proof.json</code>, a selective-disclosure <code>disclosure_proof.json</code>, or a <code>close.json</code> with <code>full_proof</code> first.</div>'; }
    return null;
  }
  try {
    var res = await verifyVcpOffline(proofObj, closeObj);
    var engineTag = res.crypto_provider === "pure-js-fips180-4"
      ? "Pure-JS FIPS 180-4 SHA-256"
      : "Web Crypto SHA-256";
    if (out) {
      var cls = res.verified ? "info" : "error";
      var summary = Object.keys(res.checks || {}).map(function (k) {
        return "<code>" + accEsc(k) + "=" + accEsc(String(res.checks[k])) + "</code>";
      }).join(" · ");
      if (res.mode === "selective_disclosure") {
        var cObj = res.claim || {};
        var valDisp = typeof cObj.value === "object" && cObj.value !== null
          ? JSON.stringify(cObj.value)
          : String(cObj.value != null ? cObj.value : "—");
        out.innerHTML = '<div class="warn ' + cls + '"><b>' +
          (res.verified
            ? "✅ SELECTIVE-DISCLOSURE CERTIFICATE VERIFIED (100% OFFLINE · " + accEsc(engineTag) + ")"
            : "❌ SELECTIVE-DISCLOSURE TAMPER DETECTED — VERIFICATION FAILED") +
          "</b><br>Proven claim: <code>" + accEsc(String(res.claim_id || "?")) + "</code> = <strong>" +
          accEsc(valDisp) + "</strong>" +
          (res.shop ? " · Shop: <b>" + accEsc(res.shop) + "</b>" : "") +
          (res.date ? " (" + accEsc(res.date) + ")" : "") +
          "<br>RFC-6962 O(log N) Merkle path: <code>" + accEsc(String(res.path_depth || 0)) +
          " sibling hash(es)</code> → <code>evidence_root=" + accEsc(String(res.evidence_root || "").slice(0, 18)) + "…</code>" +
          "<br>" + summary +
          (res.verified ? "<br><span class=\"tiny\">Privacy preserved: all other claims, customer PII, and supplier costs remained cryptographically redacted.</span>" : "") +
          (res.errors && res.errors.length ? "<br>Errors: " + accEsc(res.errors.join("; ")) : "") +
          "</div>";
      } else {
        out.innerHTML = '<div class="warn ' + cls + '"><b>' +
          (res.verified
            ? "✅ CRYPTOGRAPHICALLY VERIFIED (100% OFFLINE · " + accEsc(engineTag) + ")"
            : "❌ TAMPER DETECTED — VERIFICATION FAILED") +
          "</b><br>" + summary +
          (res.errors && res.errors.length ? "<br>Errors: " + accEsc(res.errors.join("; ")) : "") +
          "</div>";
      }
    }
    setStatus(
      res.verified
        ? (res.mode === "selective_disclosure"
          ? "Selective-disclosure claim " + (res.claim_id || "") + " verified 100% offline (" + engineTag + ") ✓"
          : "VCP v1 proof verified 100% offline (" + engineTag + ") ✓")
        : "VCP verification FAILED — tamper detected!"
    );
    return res;
  } catch (e) {
    if (out) { out.innerHTML = '<div class="warn error">Verification error: ' + accEsc(String(e)) + "</div>"; }
    return null;
  }
}

/* ---------------------------------------------------------------------
 * 8c. Audit Packet Offline Verifier (v2.4)
 * Bit-for-bit RFC-6962 packet_merkle_root, per-file SHA-256, RFC-8785
 * JCS close_digest, VCP proof integrity, selective-disclosure Merkle
 * inclusion proof, and double-entry integer-cent ledger balance.
 * Matches Python src/omni_one/packs/audit_packet.py byte-for-byte.
 * 100% offline (Web Crypto SHA-256 + Pure-JS FIPS 180-4 fallback).
 * cite: [app.js:audit-packet-verifier]
 * --------------------------------------------------------------------- */

var AUDIT_PACKET_VERSION = "omni-audit-packet-1.0";

/**
 * Convert Uint8Array / ArrayBuffer / TypedArray / Buffer / string to Uint8Array.
 * Always produces a standalone Uint8Array view over exact byte bounds.
 * @param {Uint8Array|ArrayBuffer|ArrayBufferView|number[]|string} val Input data.
 * @returns {Uint8Array}
 */
function _auditToUint8Array(val) {
  if (val instanceof Uint8Array) {
    // Handle Node.js Buffer (which is a Uint8Array view over a pooled ArrayBuffer) safely.
    if (val.byteOffset === 0 && val.byteLength === val.buffer.byteLength) {
      return val;
    }
    return new Uint8Array(val.buffer, val.byteOffset, val.byteLength);
  }
  if (typeof ArrayBuffer !== "undefined" && val instanceof ArrayBuffer) {
    return new Uint8Array(val);
  }
  if (typeof ArrayBuffer !== "undefined" && ArrayBuffer.isView && ArrayBuffer.isView(val)) {
    return new Uint8Array(val.buffer, val.byteOffset, val.byteLength);
  }
  if (typeof val === "string") {
    return _vcpUtf8Bytes(val);
  }
  if (Array.isArray(val)) {
    return new Uint8Array(val);
  }
  return new Uint8Array(0);
}

/**
 * Decode UTF-8 bytes to string (TextDecoder -> Buffer -> pure-JS fallback).
 * @param {Uint8Array} bytes Raw UTF-8 bytes.
 * @returns {string}
 */
function _auditDecodeUtf8(bytes) {
  var u8 = _auditToUint8Array(bytes);
  if (typeof TextDecoder !== "undefined") {
    return new TextDecoder("utf-8").decode(u8);
  }
  if (typeof Buffer !== "undefined") {
    return Buffer.from(u8.buffer, u8.byteOffset, u8.byteLength).toString("utf8");
  }
  var out = "";
  var i = 0;
  while (i < u8.length) {
    var b0 = u8[i++];
    if (b0 < 0x80) {
      out += String.fromCharCode(b0);
    } else if ((b0 & 0xe0) === 0xc0 && i < u8.length) {
      var b1 = u8[i++];
      out += String.fromCharCode(((b0 & 0x1f) << 6) | (b1 & 0x3f));
    } else if ((b0 & 0xf0) === 0xe0 && i + 1 < u8.length) {
      var c1 = u8[i++];
      var c2 = u8[i++];
      out += String.fromCharCode(((b0 & 0x0f) << 12) | ((c1 & 0x3f) << 6) | (c2 & 0x3f));
    } else if ((b0 & 0xf8) === 0xf0 && i + 2 < u8.length) {
      var d1 = u8[i++];
      var d2 = u8[i++];
      var d3 = u8[i++];
      var cp = (((b0 & 0x07) << 18) | ((d1 & 0x3f) << 12) | ((d2 & 0x3f) << 6) | (d3 & 0x3f)) - 0x10000;
      out += String.fromCharCode(0xd800 | (cp >> 10), 0xdc00 | (cp & 0x3ff));
    } else {
      out += "\ufffd";
    }
  }
  return out;
}

/**
 * Validate a relative POSIX path inside an audit packet (matches audit_packet.py).
 * @param {string} relPath Candidate relative path.
 * @returns {boolean}
 */
function _auditIsSafeRelPath(relPath) {
  if (typeof relPath !== "string" || !relPath) { return false; }
  if (relPath.indexOf("\x00") !== -1 || relPath.indexOf("\\") !== -1) { return false; }
  if (relPath.charAt(0) === "/") { return false; }
  if (/^[A-Za-z]:/.test(relPath)) { return false; }
  var parts = relPath.split("/");
  for (var i = 0; i < parts.length; i++) {
    if (parts[i] === "" || parts[i] === "." || parts[i] === "..") {
      return false;
    }
  }
  return true;
}

/**
 * True iff value is a non-negative integer (not boolean/float/NaN).
 * @param {*} value Candidate value.
 * @returns {boolean}
 */
function _auditIsNonNegInt(value) {
  return typeof value === "number" && isFinite(value) && Math.floor(value) === value && value >= 0;
}

/**
 * Normalize an incoming fileMap (plain object or Map) into clean POSIX relative
 * paths -> Uint8Array, automatically stripping any common root folder prefix
 * (e.g. `audit_packet/ledger/qbo_journal.csv` -> `ledger/qbo_journal.csv`).
 *
 * @param {Object<string, Uint8Array>|Map<string, Uint8Array>} fileMap Raw map.
 * @returns {{files: Object<string, Uint8Array>, strippedPrefix: string}}
 */
function _normalizeAuditFileMap(fileMap) {
  var rawEntries = [];
  if (fileMap && typeof Map !== "undefined" && fileMap instanceof Map) {
    fileMap.forEach(function (val, key) {
      rawEntries.push([String(key || ""), val]);
    });
  } else if (fileMap && typeof fileMap === "object") {
    var keys = Object.keys(fileMap);
    for (var i = 0; i < keys.length; i++) {
      rawEntries.push([keys[i], fileMap[keys[i]]]);
    }
  }

  var cleaned = [];
  for (var j = 0; j < rawEntries.length; j++) {
    var k = String(rawEntries[j][0] || "").replace(/\\/g, "/").replace(/^(\.\/)+/, "").replace(/^\/+/, "");
    if (!k) { continue; }
    var segs = k.split("/");
    if (segs.indexOf("__pycache__") !== -1) { continue; }
    cleaned.push([k, _auditToUint8Array(rawEntries[j][1])]);
  }

  // Detect packet root prefix:
  // 1) Direct "manifest.json" at root -> no prefix to strip.
  // 2) Else shallowest "<prefix>/manifest.json" -> strip "<prefix>/".
  // 3) Else (no manifest.json present): if every entry shares one leading folder
  //    segment (and it isn't "ledger"), strip that common root folder.
  var prefix = "";
  var hasRootManifest = false;
  var manifestPaths = [];
  for (var m = 0; m < cleaned.length; m++) {
    var p = cleaned[m][0];
    if (p === "manifest.json") {
      hasRootManifest = true;
      break;
    }
    if (p.length > "/manifest.json".length && p.slice(-"/manifest.json".length) === "/manifest.json") {
      manifestPaths.push(p);
    }
  }

  if (!hasRootManifest && manifestPaths.length > 0) {
    manifestPaths.sort(function (a, b) {
      var da = a.split("/").length;
      var db = b.split("/").length;
      if (da !== db) { return da - db; }
      return a < b ? -1 : (a > b ? 1 : 0);
    });
    var chosen = manifestPaths[0];
    prefix = chosen.slice(0, chosen.length - "manifest.json".length);
  } else if (!hasRootManifest && cleaned.length > 0) {
    var firstSlash = cleaned[0][0].indexOf("/");
    if (firstSlash > 0) {
      var candidate = cleaned[0][0].slice(0, firstSlash + 1);
      if (candidate !== "ledger/") {
        var allShare = true;
        for (var c = 1; c < cleaned.length; c++) {
          if (cleaned[c][0].indexOf(candidate) !== 0) {
            allShare = false;
            break;
          }
        }
        if (allShare) {
          prefix = candidate;
        }
      }
    }
  }

  var files = {};
  for (var n = 0; n < cleaned.length; n++) {
    var orig = cleaned[n][0];
    var rel = (prefix && orig.indexOf(prefix) === 0) ? orig.slice(prefix.length) : orig;
    if (rel) {
      files[rel] = cleaned[n][1];
    }
  }
  return { files: files, strippedPrefix: prefix };
}

/**
 * Independently verify `ledger/journal.json` double-entry integer-cent balance.
 * Matches Python `audit_packet.py` Layer 6 verification byte-for-byte.
 * @param {object} journalObj Parsed ledger/journal.json.
 * @param {object|null} manifestObj Parsed manifest.json.
 * @param {object|null} proofObj Parsed proof.json (if present).
 * @returns {object}
 */
function _verifyAuditLedger(journalObj, manifestObj, proofObj) {
  var issues = [];
  var sumDebits = 0;
  var sumCredits = 0;
  var entries = journalObj && journalObj.entries;
  var entryCount = Array.isArray(entries) ? entries.length : 0;

  if (!journalObj || typeof journalObj !== "object") {
    issues.push("ledger/journal.json is not a valid JSON object");
  } else if (!Array.isArray(entries)) {
    issues.push("journal.entries is not an array");
  } else {
    for (var i = 0; i < entries.length; i++) {
      var item = entries[i];
      if (!item || typeof item !== "object") {
        issues.push("entry[" + i + "] is not an object");
        continue;
      }
      var dc = item.debit_cents;
      var cc = item.credit_cents;
      if (!_auditIsNonNegInt(dc) || !_auditIsNonNegInt(cc)) {
        issues.push("entry[" + i + "] has invalid debit_cents/credit_cents");
        continue;
      }
      if (Object.prototype.hasOwnProperty.call(item, "debit_usd")) {
        var dUsd = item.debit_usd;
        if (typeof dUsd !== "number" || !isFinite(dUsd) || Math.round(dUsd * 100) !== dc) {
          issues.push("entry[" + i + "] debit_usd disagrees with debit_cents");
        }
      }
      if (Object.prototype.hasOwnProperty.call(item, "credit_usd")) {
        var cUsd = item.credit_usd;
        if (typeof cUsd !== "number" || !isFinite(cUsd) || Math.round(cUsd * 100) !== cc) {
          issues.push("entry[" + i + "] credit_usd disagrees with credit_cents");
        }
      }
      sumDebits += dc;
      sumCredits += cc;
    }

    if (sumDebits !== sumCredits) {
      issues.push("debits (" + sumDebits + "c) != credits (" + sumCredits + "c)");
    }
    if (journalObj.total_debits_cents !== sumDebits) {
      issues.push("total_debits_cents (" + String(journalObj.total_debits_cents) + ") != sum (" + sumDebits + ")");
    }
    if (journalObj.total_credits_cents !== sumCredits) {
      issues.push("total_credits_cents (" + String(journalObj.total_credits_cents) + ") != sum (" + sumCredits + ")");
    }
    if (journalObj.balanced !== true) {
      issues.push("journal.balanced is not true");
    }
    if (journalObj.entry_count != null && journalObj.entry_count !== entries.length) {
      issues.push("entry_count (" + String(journalObj.entry_count) + ") != entries.length (" + entries.length + ")");
    }

    var manifestLedger = manifestObj && manifestObj.ledger_summary;
    if (manifestLedger && typeof manifestLedger === "object") {
      if (manifestLedger.total_debits_cents !== sumDebits) {
        issues.push("manifest.ledger_summary.total_debits_cents mismatch");
      }
      if (manifestLedger.total_credits_cents !== sumCredits) {
        issues.push("manifest.ledger_summary.total_credits_cents mismatch");
      }
      if (manifestLedger.balanced !== true) {
        issues.push("manifest.ledger_summary.balanced is not true");
      }
    }

    var vcpAnchor = journalObj.vcp_anchor;
    var refVcp = (proofObj && typeof proofObj === "object")
      ? proofObj
      : (manifestObj && manifestObj.vcp && typeof manifestObj.vcp === "object" ? manifestObj.vcp : null);
    if (vcpAnchor && typeof vcpAnchor === "object" && refVcp) {
      if (refVcp.close_digest && String(vcpAnchor.close_digest || "") !== String(refVcp.close_digest)) {
        issues.push("journal.vcp_anchor.close_digest mismatch");
      }
      if (refVcp.evidence_root && String(vcpAnchor.evidence_root || "") !== String(refVcp.evidence_root)) {
        issues.push("journal.vcp_anchor.evidence_root mismatch");
      }
    }
  }

  return {
    balanced: issues.length === 0,
    total_debits_cents: sumDebits,
    total_credits_cents: sumCredits,
    entry_count: entryCount,
    issues: issues
  };
}

/**
 * Independently verify an Omni-One Audit Packet from an in-memory map of
 * relative paths -> raw file bytes (`Uint8Array`), 100% offline.
 *
 * Performs defense-in-depth verification matching Python `audit_packet.py`:
 *   1. Parses `manifest.json` (auto-stripping any common root directory prefix).
 *   2. Recomputes raw-byte SHA-256 & byte size for EVERY file in `manifest.files`
 *      and detects missing, tampered, or unexpected extra files.
 *   3. Recomputes exact RFC-6962 `packet_merkle_root`:
 *        leaf = SHA-256(0x00 || utf8(JCS({bytes, path, sha256})))
 *        node = SHA-256(0x01 || left_bytes || right_bytes)
 *   4. Recomputes RFC-8785 JCS `close_digest` over `close.json` and verifies
 *      `proof.json` internal VCP roots & `chain_hash` when present.
 *   5. Independently verifies `disclosure_proof.json` RFC-6962 Merkle inclusion
 *      proof against `manifest.vcp.evidence_root` when present.
 *   6. Independently verifies `ledger/journal.json` double-entry integer-cent
 *      balance (`sumDebits === sumCredits === total_debits_cents === total_credits_cents && balanced === true`) when present.
 *
 * @param {Object<string, Uint8Array>|Map<string, Uint8Array>} fileMap Map of path -> raw bytes.
 * @returns {Promise<object>} Structured audit verification report.
 * cite: [app.js:verifyAuditPacketFiles]
 */
async function verifyAuditPacketFiles(fileMap) {
  var norm = _normalizeAuditFileMap(fileMap);
  var files = norm.files;
  var checks = [];
  var errors = [];
  var fileResults = [];
  var missingFiles = [];
  var tamperedFiles = [];
  var unexpectedFiles = [];

  function addCheck(name, ok, detail) {
    checks.push({ name: name, ok: Boolean(ok), detail: String(detail || "") });
    if (!ok) {
      errors.push(name + ": " + String(detail || "failed"));
    }
  }

  function makeEarlyFailure(reason, missing, tampered) {
    return {
      verified: false,
      packet_version: "",
      shop: "",
      date: "",
      packet_merkle_root_expected: "",
      packet_merkle_root_computed: "",
      manifest_merkle_root_computed: "",
      merkle_match: false,
      ledger_balanced: null,
      ledger_detail: null,
      disclosure_verified: null,
      disclosure_detail: null,
      vcp: {},
      vcp_verified: null,
      close_digest_verified: null,
      file_results: fileResults,
      intact_count: 0,
      expected_file_count: 0,
      missing_files: missing,
      tampered_files: tampered,
      unexpected_files: unexpectedFiles,
      checks: checks,
      errors: errors,
      crypto_provider: _vcpLastCryptoProvider,
      stripped_prefix: norm.strippedPrefix,
      summary: "TAMPER DETECTED \u2717 (" + reason + ")"
    };
  }

  // 0. Require & parse manifest.json
  if (!Object.prototype.hasOwnProperty.call(files, "manifest.json")) {
    missingFiles.push("manifest.json");
    addCheck("manifest_valid", false, "missing manifest.json");
    return makeEarlyFailure("missing manifest.json", missingFiles, tamperedFiles);
  }

  var manifest = null;
  try {
    manifest = JSON.parse(_auditDecodeUtf8(files["manifest.json"]));
  } catch (exc) {
    tamperedFiles.push("manifest.json");
    addCheck("manifest_valid", false, "invalid manifest.json: " + String(exc && exc.message ? exc.message : exc));
    return makeEarlyFailure("corrupt manifest.json", missingFiles, tamperedFiles);
  }

  if (!manifest || typeof manifest !== "object" || Array.isArray(manifest)) {
    tamperedFiles.push("manifest.json");
    addCheck("manifest_valid", false, "manifest.json root must be a JSON object");
    return makeEarlyFailure("manifest.json must be JSON object", missingFiles, tamperedFiles);
  }

  var packetVersion = String(manifest.packet_version || "");
  var shop = String(manifest.shop || "");
  var closeDate = String(manifest.date || "");
  var expectedMerkleRoot = String(manifest.packet_merkle_root || "");
  var manifestVcp = (manifest.vcp && typeof manifest.vcp === "object" && !Array.isArray(manifest.vcp)) ? manifest.vcp : {};
  var manifestFilesRaw = manifest.files;

  var manifestEntries = [];
  var manifestErrors = [];
  if (Object.prototype.hasOwnProperty.call(manifest, "packet_version") && packetVersion !== AUDIT_PACKET_VERSION) {
    manifestErrors.push("unexpected packet_version=" + packetVersion);
  }
  if (!Array.isArray(manifestFilesRaw) || manifestFilesRaw.length === 0) {
    manifestErrors.push("manifest.files must be a non-empty array");
  } else {
    var seenPaths = {};
    for (var i = 0; i < manifestFilesRaw.length; i++) {
      var entry = manifestFilesRaw[i];
      if (!entry || typeof entry !== "object") {
        manifestErrors.push("non-object entry in manifest.files[" + i + "]");
        continue;
      }
      var rel = String(entry.path || "");
      if (!_auditIsSafeRelPath(rel) || rel === "manifest.json") {
        manifestErrors.push("unsafe manifest path: " + rel);
        continue;
      }
      if (Object.prototype.hasOwnProperty.call(seenPaths, rel)) {
        manifestErrors.push("duplicate manifest path: " + rel);
        continue;
      }
      if (!_auditIsNonNegInt(entry.bytes)) {
        manifestErrors.push("invalid byte count for " + rel);
        continue;
      }
      var sha = String(entry.sha256 || "");
      if (!/^[0-9a-fA-F]{64}$/.test(sha)) {
        manifestErrors.push("invalid sha256 for " + rel);
        continue;
      }
      seenPaths[rel] = true;
      manifestEntries.push({ path: rel, bytes: entry.bytes, sha256: sha });
    }
    var pathsList = manifestEntries.map(function (e) { return e.path; });
    var sortedPaths = pathsList.slice().sort();
    for (var s = 0; s < pathsList.length; s++) {
      if (pathsList[s] !== sortedPaths[s]) {
        manifestErrors.push("manifest.files paths are not sorted");
        break;
      }
    }
  }

  addCheck(
    "manifest_valid",
    manifestErrors.length === 0,
    manifestErrors.length === 0
      ? ("version=" + (packetVersion || AUDIT_PACKET_VERSION) + " files=" + manifestEntries.length)
      : manifestErrors.slice(0, 5).join("; ")
  );

  // 1. Verify raw-byte SHA-256 and byte length for EVERY listed file
  var listedSet = {};
  var liveRecords = [];
  var intactCount = 0;
  for (var fi = 0; fi < manifestEntries.length; fi++) {
    var me = manifestEntries[fi];
    listedSet[me.path] = true;
    if (!Object.prototype.hasOwnProperty.call(files, me.path)) {
      missingFiles.push(me.path);
      fileResults.push({
        path: me.path,
        expected_bytes: me.bytes,
        actual_bytes: null,
        expected_sha256: me.sha256,
        computed_sha256: null,
        status: "MISSING",
        ok: false
      });
      continue;
    }
    var rawBytes = files[me.path];
    var actualSha = await vcpSha256Hex(rawBytes);
    var actualSize = rawBytes.length;
    liveRecords.push({ path: me.path, bytes: actualSize, sha256: actualSha });
    var isMatch = (actualSize === me.bytes && actualSha === me.sha256);
    if (isMatch) {
      intactCount++;
    } else {
      tamperedFiles.push(me.path);
    }
    fileResults.push({
      path: me.path,
      expected_bytes: me.bytes,
      actual_bytes: actualSize,
      expected_sha256: me.sha256,
      computed_sha256: actualSha,
      status: isMatch ? "MATCH" : "TAMPERED",
      ok: isMatch
    });
  }

  // Detect unexpected extra files in folder
  var allKeys = Object.keys(files).sort();
  for (var ak = 0; ak < allKeys.length; ak++) {
    var fk = allKeys[ak];
    if (fk !== "manifest.json" && !Object.prototype.hasOwnProperty.call(listedSet, fk)) {
      unexpectedFiles.push(fk);
      var extraBytes = files[fk];
      var extraSha = await vcpSha256Hex(extraBytes);
      fileResults.push({
        path: fk,
        expected_bytes: null,
        actual_bytes: extraBytes.length,
        expected_sha256: null,
        computed_sha256: extraSha,
        status: "UNEXPECTED",
        ok: false
      });
    }
  }

  tamperedFiles.sort();
  missingFiles.sort();
  unexpectedFiles.sort();

  var filesOk = (
    manifestEntries.length > 0 &&
    tamperedFiles.length === 0 &&
    missingFiles.length === 0 &&
    unexpectedFiles.length === 0
  );
  var filesDetailParts = [];
  if (missingFiles.length) { filesDetailParts.push("missing=" + missingFiles.join(",")); }
  if (tamperedFiles.length) { filesDetailParts.push("tampered=" + tamperedFiles.join(",")); }
  if (unexpectedFiles.length) { filesDetailParts.push("unexpected=" + unexpectedFiles.join(",")); }
  addCheck(
    "manifest_files",
    filesOk,
    filesOk
      ? ("all " + manifestEntries.length + " files match exact byte size and SHA-256")
      : (filesDetailParts.join("; ") || "manifest has no file entries")
  );

  // 2. Recompute exact RFC-6962 packet_merkle_root
  // Leaf payload = JCS({"bytes": ..., "path": ..., "sha256": ...})
  // Leaf hash = SHA-256(0x00 || utf8(leaf_payload))
  // Node hash = SHA-256(0x01 || left_bytes || right_bytes)
  var manifestLeaves = [];
  for (var ml = 0; ml < manifestEntries.length; ml++) {
    var ent = manifestEntries[ml];
    manifestLeaves.push(await vcpHashLeaf(vcpCanonicalJSON({
      bytes: ent.bytes,
      path: ent.path,
      sha256: ent.sha256
    })));
  }
  var manifestMerkleRoot = await vcpMerkleRoot(manifestLeaves);

  var liveMerkleRoot = "";
  if (liveRecords.length === manifestEntries.length && manifestEntries.length > 0) {
    var liveLeaves = [];
    for (var ll = 0; ll < liveRecords.length; ll++) {
      var rec = liveRecords[ll];
      liveLeaves.push(await vcpHashLeaf(vcpCanonicalJSON({
        bytes: rec.bytes,
        path: rec.path,
        sha256: rec.sha256
      })));
    }
    liveMerkleRoot = await vcpMerkleRoot(liveLeaves);
  }

  var merkleMatch = Boolean(
    expectedMerkleRoot &&
    manifestEntries.length > 0 &&
    missingFiles.length === 0 &&
    manifestMerkleRoot === expectedMerkleRoot &&
    liveMerkleRoot === expectedMerkleRoot
  );
  addCheck(
    "packet_merkle_root",
    merkleMatch,
    merkleMatch
      ? ("root=" + liveMerkleRoot.slice(0, 16) + " (" + manifestEntries.length + " leaves)")
      : ("expected=" + expectedMerkleRoot.slice(0, 16) + " computed=" + (liveMerkleRoot || "incomplete").slice(0, 16))
  );

  // Helper to parse optional JSON artifacts from normalized fileMap
  function loadJsonFile(relPath) {
    if (!Object.prototype.hasOwnProperty.call(files, relPath)) {
      return { present: false, ok: false, data: null, error: null };
    }
    try {
      var parsed = JSON.parse(_auditDecodeUtf8(files[relPath]));
      if (parsed && typeof parsed === "object" && !Array.isArray(parsed)) {
        return { present: true, ok: true, data: parsed, error: null };
      }
      return { present: true, ok: false, data: null, error: relPath + " is not a JSON object" };
    } catch (e) {
      return { present: true, ok: false, data: null, error: String(e && e.message ? e.message : e) };
    }
  }

  var closeFile = loadJsonFile("close.json");
  var proofFile = loadJsonFile("proof.json");
  var disclosureFile = loadJsonFile("disclosure_proof.json");
  var journalFile = loadJsonFile("ledger/journal.json");

  var closeObj = closeFile.data;
  var proofObj = proofFile.data;
  var disclosureObj = disclosureFile.data;
  var journalObj = journalFile.data;

  // 3. Recompute RFC-8785 JCS close_digest over close.json (if present)
  var closeDigestVerified = null;
  if (closeFile.present) {
    if (!closeFile.ok) {
      closeDigestVerified = false;
      addCheck("close_digest", false, "close.json unreadable: " + closeFile.error);
    } else if (manifestVcp.close_digest || (proofObj && proofObj.close_digest)) {
      var computedCloseDigest = await vcpSha256Hex(_vcpUtf8Bytes(vcpCanonicalJSON(vcpAccountingPayload(closeObj))));
      var manifestCloseDigest = String(manifestVcp.close_digest || "");
      var proofCloseDigest = String((proofObj && proofObj.close_digest) || "");
      var embeddedProof = closeObj.proof;
      var embeddedOk = true;
      if (embeddedProof && typeof embeddedProof === "object" && embeddedProof.close_digest) {
        embeddedOk = String(embeddedProof.close_digest) === computedCloseDigest;
      }
      var manifestMatch = !manifestCloseDigest || computedCloseDigest === manifestCloseDigest;
      var proofMatch = !proofCloseDigest || computedCloseDigest === proofCloseDigest;
      closeDigestVerified = Boolean(manifestMatch && proofMatch && embeddedOk);
      addCheck(
        "close_digest",
        closeDigestVerified,
        "computed=" + computedCloseDigest.slice(0, 16) +
          (manifestCloseDigest ? " manifest=" + manifestCloseDigest.slice(0, 16) : "") +
          (proofCloseDigest ? " proof=" + proofCloseDigest.slice(0, 16) : "")
      );
    }
  }

  // 4. Verify VCP proof.json internal Merkle roots & chain_hash (if present)
  var vcpVerified = null;
  if (proofFile.present) {
    if (!proofFile.ok) {
      vcpVerified = false;
      addCheck("vcp_proof_integrity", false, "proof.json unreadable: " + proofFile.error);
    } else {
      var vcpRes = await verifyVcpOffline(proofObj, closeObj);
      var vcpIssues = (vcpRes.errors || []).slice();
      if (manifestVcp.evidence_root && String(proofObj.evidence_root || "") !== String(manifestVcp.evidence_root)) {
        vcpIssues.push("evidence_root != manifest.vcp");
      }
      if (manifestVcp.inputs_root && String(proofObj.inputs_root || "") !== String(manifestVcp.inputs_root)) {
        vcpIssues.push("inputs_root != manifest.vcp");
      }
      if (manifestVcp.chain_prev && String(proofObj.chain_prev || "GENESIS") !== String(manifestVcp.chain_prev)) {
        vcpIssues.push("chain_prev != manifest.vcp");
      }
      if (manifestVcp.chain_hash && String(proofObj.chain_hash || "") !== String(manifestVcp.chain_hash)) {
        vcpIssues.push("chain_hash != manifest.vcp");
      }
      vcpVerified = Boolean(vcpRes.verified && vcpIssues.length === 0);
      addCheck(
        "vcp_proof_integrity",
        vcpVerified,
        vcpVerified
          ? ("evidence_root=" + String(proofObj.evidence_root || "").slice(0, 16) + " chain_hash=" + String(proofObj.chain_hash || "").slice(0, 16))
          : vcpIssues.join("; ")
      );
    }
  }

  // 5. Independently verify disclosure_proof.json RFC-6962 Merkle inclusion proof against manifest.vcp.evidence_root
  var disclosureVerified = null;
  var disclosureDetail = null;
  if (disclosureFile.present) {
    if (!disclosureFile.ok) {
      disclosureVerified = false;
      addCheck("disclosure_merkle_proof", false, "disclosure_proof.json unreadable: " + disclosureFile.error);
    } else {
      var discRes = await verifyClaimDisclosureOffline(disclosureObj);
      var discRoot = String(disclosureObj.evidence_root || "").toLowerCase();
      var manifestEvRoot = String(manifestVcp.evidence_root || "").toLowerCase();
      var proofEvRoot = String((proofObj && proofObj.evidence_root) || "").toLowerCase();
      var anchorOk = Boolean(discRoot);
      if (manifestEvRoot) {
        anchorOk = anchorOk && (discRoot === manifestEvRoot);
      }
      if (proofEvRoot) {
        anchorOk = anchorOk && (discRoot === proofEvRoot);
      }
      var discDigest = String(disclosureObj.close_digest || "");
      var discDigestOk = true;
      if (discDigest && proofObj && proofObj.close_digest) {
        discDigestOk = discDigestOk && (discDigest === String(proofObj.close_digest));
      }
      if (discDigest && manifestVcp.close_digest) {
        discDigestOk = discDigestOk && (discDigest === String(manifestVcp.close_digest));
      }
      disclosureVerified = Boolean(discRes.verified && anchorOk && discDigestOk);
      disclosureDetail = {
        verified: disclosureVerified,
        claim_id: discRes.claim_id,
        claim: discRes.claim,
        path_depth: discRes.path_depth,
        evidence_root: discRoot,
        anchor_ok: anchorOk,
        digest_ok: discDigestOk,
        errors: discRes.errors || []
      };
      addCheck(
        "disclosure_merkle_proof",
        disclosureVerified,
        disclosureVerified
          ? ("claim=" + String(discRes.claim_id || "") + " depth=" + String(discRes.path_depth || 0) + " root=" + discRoot.slice(0, 16))
          : ("claim=" + String(discRes.claim_id || "") + " leaf_ok=" + String(discRes.leaf_hash_ok) +
             " merkle_ok=" + String(discRes.merkle_inclusion_ok) + " anchor_ok=" + String(anchorOk))
      );
    }
  } else if (Object.prototype.hasOwnProperty.call(listedSet, "disclosure_proof.json")) {
    disclosureVerified = false;
    addCheck("disclosure_merkle_proof", false, "disclosure_proof.json missing from packet");
  }

  // 6. Independently verify ledger/journal.json double-entry integer-cent balance
  var ledgerBalanced = null;
  var ledgerDetail = null;
  if (journalFile.present) {
    if (!journalFile.ok) {
      ledgerBalanced = false;
      ledgerDetail = {
        balanced: false,
        total_debits_cents: 0,
        total_credits_cents: 0,
        entry_count: 0,
        issues: ["ledger/journal.json unreadable: " + journalFile.error]
      };
      addCheck("ledger_double_entry_balance", false, "ledger/journal.json unreadable: " + journalFile.error);
    } else {
      ledgerDetail = _verifyAuditLedger(journalObj, manifest, proofObj);
      ledgerBalanced = ledgerDetail.balanced;
      addCheck(
        "ledger_double_entry_balance",
        ledgerBalanced,
        ledgerBalanced
          ? ("balanced=true debits=" + ledgerDetail.total_debits_cents + "c credits=" + ledgerDetail.total_credits_cents + "c entries=" + ledgerDetail.entry_count)
          : ledgerDetail.issues.slice(0, 5).join("; ")
      );
    }
  } else if (Object.prototype.hasOwnProperty.call(listedSet, "ledger/journal.json")) {
    ledgerBalanced = false;
    ledgerDetail = {
      balanced: false,
      total_debits_cents: 0,
      total_credits_cents: 0,
      entry_count: 0,
      issues: ["ledger/journal.json missing from packet"]
    };
    addCheck("ledger_double_entry_balance", false, "ledger/journal.json missing from packet");
  }

  var allChecksOk = checks.length > 0 && checks.every(function (c) { return c.ok; });
  var verified = Boolean(
    allChecksOk &&
    merkleMatch &&
    missingFiles.length === 0 &&
    tamperedFiles.length === 0 &&
    unexpectedFiles.length === 0 &&
    ledgerBalanced !== false &&
    disclosureVerified !== false &&
    closeDigestVerified !== false &&
    vcpVerified !== false
  );

  var failedNames = checks.filter(function (c) { return !c.ok; }).map(function (c) { return c.name; });
  var summary = verified
    ? ("VERIFIED \u2713 (" + intactCount + "/" + manifestEntries.length + " files intact | merkle " +
       expectedMerkleRoot.slice(0, 12) +
       (manifestVcp.close_digest ? " | close " + String(manifestVcp.close_digest).slice(0, 12) : "") +
       (ledgerBalanced === true ? " | ledger balanced" : "") + ")")
    : ("TAMPER DETECTED \u2717 (" + failedNames.length + "/" + checks.length + " failed: " + failedNames.join(", ") + ")");

  return {
    verified: verified,
    packet_version: packetVersion,
    shop: shop,
    date: closeDate,
    packet_merkle_root_expected: expectedMerkleRoot,
    packet_merkle_root_computed: liveMerkleRoot,
    manifest_merkle_root_computed: manifestMerkleRoot,
    merkle_match: merkleMatch,
    ledger_balanced: ledgerBalanced,
    ledger_detail: ledgerDetail,
    disclosure_verified: disclosureVerified,
    disclosure_detail: disclosureDetail,
    vcp: manifestVcp,
    vcp_verified: vcpVerified,
    close_digest_verified: closeDigestVerified,
    file_results: fileResults,
    intact_count: intactCount,
    expected_file_count: manifestEntries.length,
    missing_files: missingFiles,
    tampered_files: tamperedFiles,
    unexpected_files: unexpectedFiles,
    checks: checks,
    errors: errors,
    crypto_provider: _vcpLastCryptoProvider,
    stripped_prefix: norm.strippedPrefix,
    summary: summary
  };
}

/**
 * Build O(log N) RFC-6962 Merkle inclusion proof path for leaf at `index`.
 * Exact parity with Python `core/proof.py:merkle_proof`.
 * @param {string[]} leafHashes Ordered leaf hash hex strings.
 * @param {number} index Leaf index.
 * @returns {Promise<Array<{side: string, hash: string}>>}
 */
async function _vcpMerkleProof(leafHashes, index) {
  var path = [];
  var level = leafHashes.slice();
  var idx = index;
  while (level.length > 1) {
    if (level.length % 2 === 1) {
      level.push(level[level.length - 1]);
    }
    if (idx % 2 === 0) {
      path.push({ side: "right", hash: level[idx + 1] });
    } else {
      path.push({ side: "left", hash: level[idx - 1] });
    }
    var next = [];
    for (var i = 0; i < level.length; i += 2) {
      next.push(await vcpHashNode(level[i], level[i + 1]));
    }
    level = next;
    idx = Math.floor(idx / 2);
  }
  return path;
}

/**
 * Build a complete, cryptographically sealed 12-file + manifest.json demo
 * Audit Packet in memory (seed 42, shop "our shop", 2026-10-11) for 1-click
 * offline verification — works over file:// with WiFi turned off.
 *
 * When `options.tamper === true`, flips 1 byte in `close.csv` after sealing
 * `manifest.json` so a CPA can immediately see tamper detection in action.
 *
 * @param {{tamper?: boolean}} [options]
 * @returns {Promise<Object<string, Uint8Array>>} Normalized fileMap ready for verifyAuditPacketFiles().
 * cite: [app.js:buildDemoAuditPacketFiles]
 */
async function buildDemoAuditPacketFiles(options) {
  var tamper = Boolean(options && options.tamper);
  var closeObj = JSON.parse(JSON.stringify(DEMO_CLOSE_JSON));
  closeObj.locale = "en";
  var shop = closeObj.shop || "our shop";
  var closeDate = closeObj.date || "2026-10-11";
  var kpis = closeObj.kpis;

  // 1) Extract deterministic KPI claims (matches core/proof.py extract_evidence_claims)
  var kpiKeys = Object.keys(kpis).sort();
  var claims = [];
  for (var ki = 0; ki < kpiKeys.length; ki++) {
    var kName = kpiKeys[ki];
    claims.push({
      claim_id: "kpi:" + kName,
      kind: "kpi",
      metric: kName,
      value: kpis[kName],
      citation: "[close:kpis]",
      source_file: "",
      line: null
    });
  }
  var claimLeaves = [];
  for (var ci = 0; ci < claims.length; ci++) {
    claimLeaves.push(await vcpHashLeaf(vcpCanonicalJSON(claims[ci])));
  }
  var evidenceRoot = await vcpMerkleRoot(claimLeaves);

  // 2) Input manifest + inputs_root
  var inputManifest = [
    { path: "inventory.csv", bytes: 412, sha256: await vcpSha256Hex(_vcpUtf8Bytes("demo:inventory.csv:seed42")), lines: 6 },
    { path: "shopify_orders.csv", bytes: 984, sha256: await vcpSha256Hex(_vcpUtf8Bytes("demo:shopify_orders.csv:seed42")), lines: 9 }
  ];
  var inputLeaves = [];
  for (var ii = 0; ii < inputManifest.length; ii++) {
    inputLeaves.push(await vcpHashLeaf(vcpCanonicalJSON(inputManifest[ii])));
  }
  var inputsRoot = await vcpMerkleRoot(inputLeaves);

  // 3) close_digest + chain_hash
  var closeDigest = await vcpSha256Hex(_vcpUtf8Bytes(vcpCanonicalJSON(vcpAccountingPayload(closeObj))));
  var chainPrev = "GENESIS";
  var chainHash = await vcpSha256Hex(_vcpUtf8Bytes(vcpCanonicalJSON({
    chain_prev: chainPrev,
    close_digest: closeDigest,
    evidence_root: evidenceRoot,
    inputs_root: inputsRoot,
    shop: shop,
    date: closeDate
  })));

  var vcpAnchors = {
    vcp_version: "vcp-1.0",
    close_digest: closeDigest,
    evidence_root: evidenceRoot,
    inputs_root: inputsRoot,
    chain_prev: chainPrev,
    chain_hash: chainHash
  };
  closeObj.proof = vcpAnchors;

  var proofObj = {
    vcp_version: "vcp-1.0",
    shop: shop,
    date: closeDate,
    close_digest: closeDigest,
    evidence_root: evidenceRoot,
    inputs_root: inputsRoot,
    chain_prev: chainPrev,
    chain_hash: chainHash,
    claim_count: claims.length,
    claims: claims,
    leaf_hashes: claimLeaves,
    input_manifest: inputManifest
  };

  // 4) Selective-disclosure proof for kpi:true_profit
  var profitIdx = -1;
  for (var pi = 0; pi < claims.length; pi++) {
    if (claims[pi].claim_id === "kpi:true_profit") {
      profitIdx = pi;
      break;
    }
  }
  var merklePath = await _vcpMerkleProof(claimLeaves, profitIdx);
  var disclosureObj = {
    vcp_version: "vcp-1.0",
    claim: claims[profitIdx],
    leaf_index: profitIdx,
    leaf_hash: claimLeaves[profitIdx],
    merkle_path: merklePath,
    evidence_root: evidenceRoot,
    close_digest: closeDigest,
    shop: shop,
    date: closeDate,
    issued_at: closeDate + "T00:00:00+00:00",
    verified: true,
    total_claims_in_close: claims.length
  };

  // 5) Balanced double-entry general ledger (exact integer cents)
  // GMV 27400c, fees 1671c, shipping 2400c, net payout 23329c, COGS 6420c -> Debits === Credits === 33820c
  var journalEntries = [
    { account_code: "1010", account_name: "Assets:MarketplaceClearing", account_type: "Asset", debit_usd: 233.29, credit_usd: 0, debit_cents: 23329, credit_cents: 0, memo: "Net marketplace clearing payout receivable", citation: "[close:kpis]", entry_group: "operating_close" },
    { account_code: "5100", account_name: "Expenses:PlatformAndPaymentFees", account_type: "Expense", debit_usd: 16.71, credit_usd: 0, debit_cents: 1671, credit_cents: 0, memo: "Marketplace platform and payment processing fees", citation: "[close:kpis]", entry_group: "operating_close" },
    { account_code: "5200", account_name: "Expenses:OutboundShipping", account_type: "Expense", debit_usd: 24.0, credit_usd: 0, debit_cents: 2400, credit_cents: 0, memo: "Outbound order fulfillment and shipping labels", citation: "[close:kpis]", entry_group: "operating_close" },
    { account_code: "4000", account_name: "Income:GrossMerchandiseSales", account_type: "Income", debit_usd: 0, credit_usd: 274.0, debit_cents: 0, credit_cents: 27400, memo: "Gross merchandise sales revenue", citation: "[close:kpis]", entry_group: "operating_close" },
    { account_code: "5000", account_name: "Expenses:CostOfGoodsSold", account_type: "Expense", debit_usd: 64.2, credit_usd: 0, debit_cents: 6420, credit_cents: 0, memo: "Cost of goods sold for settled orders", citation: "[close:kpis]", entry_group: "operating_close" },
    { account_code: "1200", account_name: "Assets:Inventory", account_type: "Asset", debit_usd: 0, credit_usd: 64.2, debit_cents: 0, credit_cents: 6420, memo: "Inventory relief for units sold", citation: "[close:kpis]", entry_group: "operating_close" }
  ];
  var totalCents = 33820;
  var journalObj = {
    journal_id: "JE-" + closeDate.replace(/-/g, "") + "-" + closeDigest.slice(0, 8),
    shop: shop,
    date: closeDate,
    currency: "USD",
    balanced: true,
    total_debits_usd: 338.2,
    total_credits_usd: 338.2,
    total_debits_cents: totalCents,
    total_credits_cents: totalCents,
    entry_count: journalEntries.length,
    tax_entries_included: false,
    entries: journalEntries,
    vcp_anchor: { evidence_root: evidenceRoot, close_digest: closeDigest },
    deterministic: true,
    free: true,
    offline: true
  };

  var ledgerSummary = {
    balanced: true,
    total_debits_cents: totalCents,
    total_credits_cents: totalCents,
    total_debits_usd: 338.2,
    total_credits_usd: 338.2,
    entry_count: journalEntries.length
  };

  // 6) Assemble all 12 packet content files
  var textFiles = {
    "VERIFY_README.txt": "OMNI-ONE DEMO AUDIT PACKET (seed 42)\nShop: " + shop + "\nDate: " + closeDate + "\nClose Digest: " + closeDigest + "\nEvidence Root: " + evidenceRoot + "\n",
    "certificate.html": "<!doctype html><meta charset=\"utf-8\"><title>Omni-One Proof Certificate</title><p>Claim kpi:true_profit = $169.09 | evidence_root=" + evidenceRoot + "</p>\n",
    "close.csv": DEMO_CSV + "\n",
    "close.json": JSON.stringify(closeObj, null, 2) + "\n",
    "disclosure_proof.json": JSON.stringify(disclosureObj, null, 2) + "\n",
    "ledger/close.beancount": closeDate + " * \"" + shop + "\" \"Omni-One Daily Close\"\n  Assets:MarketplaceClearing  233.29 USD\n  Expenses:PlatformAndPaymentFees  16.71 USD\n  Expenses:OutboundShipping  24.00 USD\n  Income:GrossMerchandiseSales  -274.00 USD\n  Expenses:CostOfGoodsSold  64.20 USD\n  Assets:Inventory  -64.20 USD\n",
    "ledger/journal.json": JSON.stringify(journalObj, null, 2) + "\n",
    "ledger/qbo_journal.csv": "JournalNo,JournalDate,AccountName,Debits,Credits,Description\n" + journalObj.journal_id + "," + closeDate + ",Assets:MarketplaceClearing,233.29,,Net payout\n" + journalObj.journal_id + "," + closeDate + ",Income:GrossMerchandiseSales,,274.00,GMV\n",
    "ledger/xero_journal.csv": "*Narration,*Date,Description,*AccountCode,*TaxRate,*Amount\nOmni-One Daily Close," + closeDate + ",Net payout,1010,Tax Exempt,233.29\nOmni-One Daily Close," + closeDate + ",GMV,4000,Tax Exempt,-274.00\n",
    "morning_brief.html": "<!doctype html><meta charset=\"utf-8\"><title>Morning Brief</title><h1>" + accEsc(closeObj.headline) + "</h1>\n",
    "proof.json": JSON.stringify(proofObj, null, 2) + "\n",
    "verify.py": "#!/usr/bin/env python3\n# Demo audit packet standalone verifier placeholder\nprint('Omni-One Demo Audit Packet')\n"
  };

  var sortedPaths = Object.keys(textFiles).sort();
  var fileMap = {};
  var manifestFiles = [];
  for (var si = 0; si < sortedPaths.length; si++) {
    var relPath = sortedPaths[si];
    var raw = _vcpUtf8Bytes(textFiles[relPath]);
    fileMap[relPath] = raw;
    manifestFiles.push({
      path: relPath,
      bytes: raw.length,
      sha256: await vcpSha256Hex(raw)
    });
  }

  var leafHashes = [];
  for (var li = 0; li < manifestFiles.length; li++) {
    leafHashes.push(await vcpHashLeaf(vcpCanonicalJSON(manifestFiles[li])));
  }
  var packetMerkleRoot = await vcpMerkleRoot(leafHashes);

  var manifestObj = {
    packet_version: AUDIT_PACKET_VERSION,
    shop: shop,
    date: closeDate,
    file_count: manifestFiles.length,
    files: manifestFiles,
    packet_merkle_root: packetMerkleRoot,
    vcp: vcpAnchors,
    disclosure_claim_id: "kpi:true_profit",
    ledger_summary: ledgerSummary
  };
  fileMap["manifest.json"] = _vcpUtf8Bytes(JSON.stringify(manifestObj, null, 2) + "\n");

  // Optional 1-byte tamper simulation (alter close.csv after manifest sealing)
  if (tamper && fileMap["close.csv"] && fileMap["close.csv"].length > 0) {
    var tamperedCsv = fileMap["close.csv"].slice();
    var targetText = _auditDecodeUtf8(tamperedCsv).replace("169.09", "169.99");
    fileMap["close.csv"] = _vcpUtf8Bytes(targetText);
  }

  return fileMap;
}

/**
 * Read a browser FileList into a path -> Uint8Array map (100% offline).
 * Uses `file.webkitRelativePath || file.name` to preserve subfolder paths.
 * @param {FileList|File[]} fileList Selected files.
 * @returns {Promise<Object<string, Uint8Array>>}
 */
async function _readFileListToMap(fileList) {
  var map = {};
  var arr = Array.prototype.slice.call(fileList || []);
  for (var i = 0; i < arr.length; i++) {
    var f = arr[i];
    if (!f) { continue; }
    var key = (f.webkitRelativePath && String(f.webkitRelativePath).trim()) ? String(f.webkitRelativePath) : String(f.name || "");
    if (!key) { continue; }
    var buf;
    if (typeof f.arrayBuffer === "function") {
      buf = await f.arrayBuffer();
    } else {
      buf = await new Promise(function (resolve, reject) {
        var rd = new FileReader();
        rd.onload = function () { resolve(rd.result); };
        rd.onerror = function () { reject(rd.error || new Error("FileReader failed")); };
        rd.readAsArrayBuffer(f);
      });
    }
    map[key] = new Uint8Array(buf);
  }
  return map;
}

/**
 * Render Audit Packet verification report into Section 8c DOM nodes.
 * @param {object} res Result from verifyAuditPacketFiles().
 * @param {string} [sourceLabel] Human label (e.g. "demo packet", "folder picker").
 */
function renderAuditPacketResult(res, sourceLabel) {
  var sumEl = accById("auditPacketSummary");
  var chkEl = accById("auditPacketChecks");
  var bodyEl = accById("auditPacketBody");
  if (!res) { return; }

  var engineTag = res.crypto_provider === "pure-js-fips180-4"
    ? "Pure-JS FIPS 180-4 SHA-256"
    : "Web Crypto SHA-256";
  var bannerCls = res.verified ? "ap-banner ap-pass" : "ap-banner ap-fail";
  var badgeText = res.verified ? "VERIFIED \u2713" : "TAMPER DETECTED \u2717";
  var fileRatio = String(res.intact_count || 0) + "/" + String(res.expected_file_count || 0) + " files intact";
  var merkleExp = String(res.packet_merkle_root_expected || "—");
  var merkleComp = String(res.packet_merkle_root_computed || "—");
  var closeDig = String((res.vcp && res.vcp.close_digest) || "—");
  var ledgerText = "N/A";
  if (res.ledger_balanced === true && res.ledger_detail) {
    ledgerText = "BALANCED \u2713 (" + accFmtUSD(res.ledger_detail.total_debits_cents / 100) +
      " == " + accFmtUSD(res.ledger_detail.total_credits_cents / 100) + ", " +
      res.ledger_detail.entry_count + " entries)";
  } else if (res.ledger_balanced === false) {
    ledgerText = "UNBALANCED / FAILED \u2717";
  }
  var discText = "N/A";
  if (res.disclosure_verified === true && res.disclosure_detail) {
    discText = "VERIFIED \u2713 (" + String(res.disclosure_detail.claim_id || "claim") +
      ", depth " + String(res.disclosure_detail.path_depth || 0) + ")";
  } else if (res.disclosure_verified === false) {
    discText = "FAILED \u2717";
  }

  if (sumEl) {
    var metaBits = [];
    if (res.shop) { metaBits.push("Shop: " + res.shop); }
    if (res.date) { metaBits.push("Date: " + res.date); }
    if (sourceLabel) { metaBits.push("Source: " + sourceLabel); }
    metaBits.push(engineTag);

    sumEl.innerHTML =
      '<div class="' + bannerCls + '">' +
        '<div class="ap-banner-head">' +
          '<div>' +
            '<span class="ap-badge">' + accEsc(badgeText) + "</span> " +
            "<b>" + accEsc(fileRatio) + "</b>" +
            (res.tampered_files && res.tampered_files.length ? ' · <span class="extra">' + accEsc(String(res.tampered_files.length)) + " tampered</span>" : "") +
            (res.missing_files && res.missing_files.length ? ' · <span class="extra">' + accEsc(String(res.missing_files.length)) + " missing</span>" : "") +
            (res.unexpected_files && res.unexpected_files.length ? ' · <span class="extra">' + accEsc(String(res.unexpected_files.length)) + " unexpected</span>" : "") +
          "</div>" +
          '<span class="tiny">' + accEsc(metaBits.join(" · ")) + "</span>" +
        "</div>" +
        '<div class="ap-grid">' +
          '<div class="ap-kv"><span class="ap-k">packet_merkle_root (expected)</span><span class="ap-v" title="' + accEsc(merkleExp) + '">' + accEsc(merkleExp) + "</span></div>" +
          '<div class="ap-kv"><span class="ap-k">packet_merkle_root (computed · ' + (res.merkle_match ? "MATCH" : "MISMATCH") + ')</span><span class="ap-v" title="' + accEsc(merkleComp) + '">' + accEsc(merkleComp) + "</span></div>" +
          '<div class="ap-kv"><span class="ap-k">vcp.close_digest</span><span class="ap-v" title="' + accEsc(closeDig) + '">' + accEsc(closeDig) + "</span></div>" +
          '<div class="ap-kv"><span class="ap-k">ledger_balanced</span><span class="ap-v">' + accEsc(ledgerText) + "</span></div>" +
          '<div class="ap-kv"><span class="ap-k">Files Verified</span><span class="ap-v">' + accEsc(fileRatio) + "</span></div>" +
          '<div class="ap-kv"><span class="ap-k">Selective Disclosure</span><span class="ap-v">' + accEsc(discText) + "</span></div>" +
        "</div>" +
      "</div>";
  }

  if (chkEl) {
    chkEl.innerHTML = (res.checks || []).map(function (c) {
      var cls = c.ok ? "ap-chk ok" : "ap-chk bad";
      var icon = c.ok ? "\u2713" : "\u2717";
      return '<span class="' + cls + '" title="' + accEsc(c.detail) + '">' + icon + " " + accEsc(c.name) + ": " + accEsc(c.detail) + "</span>";
    }).join("");
  }

  if (bodyEl) {
    var rows = res.file_results || [];
    if (!rows.length) {
      bodyEl.innerHTML = '<tr><td colspan="5" class="muted">' + accEsc(res.summary || "No manifest file entries to display.") + "</td></tr>";
    } else {
      bodyEl.innerHTML = rows.map(function (r) {
        var stCls = "ap-st ap-st-" + String(r.status || "missing").toLowerCase();
        var bytesCell = r.status === "MISSING"
          ? ("0 / " + String(r.expected_bytes) + " B")
          : (r.expected_bytes != null && r.actual_bytes !== r.expected_bytes
            ? (String(r.actual_bytes) + " (exp " + String(r.expected_bytes) + ")")
            : String(r.actual_bytes != null ? r.actual_bytes : "—"));
        var expShort = r.expected_sha256 ? (r.expected_sha256.slice(0, 16) + "…") : "—";
        var compShort = r.computed_sha256 ? (r.computed_sha256.slice(0, 16) + "…") : "—";
        return "<tr>" +
          "<td><code>" + accEsc(r.path) + "</code></td>" +
          '<td class="num">' + accEsc(bytesCell) + "</td>" +
          '<td class="ap-hash" title="' + accEsc(r.expected_sha256 || "") + '">' + accEsc(expShort) + "</td>" +
          '<td class="ap-hash" title="' + accEsc(r.computed_sha256 || "") + '">' + accEsc(compShort) + "</td>" +
          '<td><span class="' + stCls + '">' + accEsc(r.status) + "</span></td>" +
          "</tr>";
      }).join("");
    }
  }
}

/**
 * Reset Section 8c Audit Packet Verifier UI to idle state.
 */
function resetAuditPacketUI() {
  try {
    var f1 = accById("auditPacketFiles");
    if (f1) { f1.value = ""; }
    var f2 = accById("auditPacketMulti");
    if (f2) { f2.value = ""; }
  } catch (e) { /* ignore */ }
  var sumEl = accById("auditPacketSummary");
  if (sumEl) {
    sumEl.innerHTML = '<div class="ap-banner"><div class="ap-banner-head"><span class="ap-badge">IDLE</span><span class="tiny">Select an unzipped audit packet folder above or press “Load Demo Audit Packet” to test in 1 click.</span></div></div>';
  }
  var chkEl = accById("auditPacketChecks");
  if (chkEl) { chkEl.innerHTML = ""; }
  var bodyEl = accById("auditPacketBody");
  if (bodyEl) {
    bodyEl.innerHTML = '<tr><td colspan="5" class="muted">Per-file cryptographic audit table renders here (<code>Path</code>, <code>Bytes</code>, <code>Expected SHA-256</code>, <code>Computed SHA-256</code>, <code>MATCH / TAMPERED / MISSING</code>).</td></tr>';
  }
  setStatus("Audit Packet Verifier reset — offline, zero upload.");
}

/**
 * Verify a browser FileList selected via folder picker or multi-file picker.
 * @param {FileList|File[]} fileList Selected files.
 * @param {string} [sourceLabel] Label for UI metadata.
 * @returns {Promise<object|null>}
 */
async function runAuditPacketFileList(fileList, sourceLabel) {
  try {
    setStatus("Verifying audit packet locally (SHA-256 + RFC-6962 Merkle + Ledger)…");
    var fileMap = await _readFileListToMap(fileList);
    var res = await verifyAuditPacketFiles(fileMap);
    renderAuditPacketResult(res, sourceLabel || "local folder");
    setStatus("Audit Packet: " + res.summary);
    return res;
  } catch (e) {
    setStatus("Audit Packet verification error: " + e);
    return null;
  }
}

/**
 * Load & verify the built-in 12-file offline Demo Audit Packet in 1 click.
 * @param {{tamper?: boolean}} [options]
 * @returns {Promise<object>} Verification report.
 */
async function loadDemoAuditPacket(options) {
  var tamper = Boolean(options && options.tamper);
  setStatus(tamper
    ? "Building 1-byte tampered demo audit packet (offline)…"
    : "Building & verifying 12-file demo audit packet (offline)…");
  var fileMap = await buildDemoAuditPacketFiles({ tamper: tamper });
  var res = await verifyAuditPacketFiles(fileMap);
  renderAuditPacketResult(res, tamper ? "demo packet (1-byte tamper in close.csv)" : "built-in demo packet (seed 42)");
  setStatus("Audit Packet Demo: " + res.summary);
  return res;
}

/* Boot on DOMContentLoaded (script may load in <head>). */
if (typeof document !== "undefined") {
  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", function () {
      wireUI();
      // Auto-load demo when ?demo=1 or when opened with no data (file://).
      try {
        var q = new URLSearchParams(location.search).get("demo");
        if (q === "1") {
          loadDemoCSV();
        }
      } catch (e) { /* ignore */ }
    });
  } else {
    wireUI();
  }
}

/* ---------------------------------------------------------------------
 * 9. Public surface — window.AccountantApp
 * --------------------------------------------------------------------- */

/**
 * Public namespace (smoke-tested). Frozen to prevent accidental
 * override by seller-page scripts when both are open in one tab.
 *
 * Required by spec: parseCloseCSV, buildPL, renderReport.
 * Everything else is bonus surface for index.html + power users.
 *
 * cite: [app.js:AccountantApp]
 */
var AccountantApp = {
  parseCloseCSV: parseCloseCSV,
  parseCloseJSON: parseCloseJSON,
  normalizeCloseObject: normalizeCloseObject,
  buildPL: buildPL,
  validateClose: validateClose,
  benchmarkFees: benchmarkFees,
  renderReport: renderReport,
  copySummary: copySummary,
  buildSummaryText: buildSummaryText,
  printReport: printReport,
  downloadCSV: downloadCSV,
  loadDemoCSV: loadDemoCSV,
  loadDemoJSON: loadDemoJSON,
  loadSampleJSON: loadSampleJSON,
  runCloseAPI: runCloseAPI,
  detectDelimiter: detectDelimiter,
  splitCSVRows: splitCSVRows,
  stripBOM: stripBOM,
  ChecklistStore: ChecklistStore,
  CHECKLIST_STEPS: CHECKLIST_STEPS,
  FEE_BENCHMARKS: FEE_BENCHMARKS,
  DEMO_CSV: DEMO_CSV,
  DEMO_CLOSE_JSON: DEMO_CLOSE_JSON,
  vcpCanonicalJSON: vcpCanonicalJSON,
  _vcpPureSha256Hex: _vcpPureSha256Hex,
  verifyVcpOffline: verifyVcpOffline,
  verifyClaimDisclosureOffline: verifyClaimDisclosureOffline,
  verifyAuditPacketFiles: verifyAuditPacketFiles,
  buildDemoAuditPacketFiles: buildDemoAuditPacketFiles,
  loadDemoAuditPacket: loadDemoAuditPacket,
  renderAuditPacketResult: renderAuditPacketResult,
  VERSION: "2.4.0"
};

try {
  if (typeof window !== "undefined") {
    window.AccountantApp = AccountantApp;
  }
} catch (e) { /* non-browser (tests) — ignore */ }

try {
  if (typeof module !== "undefined" && module.exports) {
    module.exports = AccountantApp;
  }
} catch (e) { /* browser — ignore */ }

/* =====================================================================
 * APPENDIX A — CSV edge-case catalogue (why the parser looks paranoid)
 * ---------------------------------------------------------------------
 * A01 BOM: Excel Windows writes EF BB BF. Stripped in stripBOM().
 * A02 Semicolons: de-DE/fr-FR Excel uses `;` when decimal is `,`.
 * A03 Tabs: Sheets copy-paste yields tab-separated rows.
 * A04 Quoted commas: `"Tote, Large",2,6` must stay one field.
 * A05 Escaped quotes: `"say ""hi""",2` -> `say "hi"`.
 * A06 Embedded newlines: `"line1\nline2",2` stays one field.
 * A07 Blank separator lines between close.csv sections.
 * A08 Trailing newline present or not — both parse.
 * A09 Lone \r (old Mac Excel) normalised to \n.
 * A10 Numbers with $, %, commas, spaces: `$1,234.56` -> 1234.56.
 * A11 Parenthesised negatives: `($12.00)` -> -12 (accounting style).
 * A12 First row `DAILY CLOSE,date,headline` may contain commas inside
 *     the headline — quoted by close_to_csv, parsed by state machine.
 * A13 best_seller serialises a Python dict with commas — quoted field.
 * A14 do_today rows contain em-dashes and $ — quoted fields.
 * A15 reorder citation contains brackets/commas — quoted field.
 * A16 Duplicate metric keys: last wins (metricMap overwrite).
 * A17 Unknown sections ignored (forward-compat with new close parts).
 * A18 Missing sections yield parseNotes, not exceptions.
 * A19 Empty paste yields a friendly note, not a blank page.
 * A20 2MB+ uploads warn but still parse (FileReader streaming not
 *     needed at seller scale; closes are KBs).
 * ===================================================================== */

/* =====================================================================
 * APPENDIX B — P&L identity worked example (seed 42)
 * ---------------------------------------------------------------------
 * GMV         $274.00  (8 orders x $34.25 AOV)
 * − fees       $16.71  (6.10% of GMV — below Etsy 6.5% base)
 * − shipping   $24.00  ($3.00/order avg)
 * − COGS       $64.20  (supplier cost, inventory.csv)
 * = profit    $169.09  (61.7% margin)
 * net payout  $233.29  (GMV − fees − ship; before COGS)
 * Bar widths (% of GMV): GMV 100 · fees 6.1 · ship 8.8 · COGS 23.4 ·
 * profit 61.7. Widths clamp to [0,100] so V1 errors cannot break CSS.
 * ===================================================================== */

/* =====================================================================
 * APPENDIX C — fee-benchmark reading guide (for the accountant)
 * ---------------------------------------------------------------------
 * C1 Actual rate = fees / GMV. Demo: 16.71/274 = 6.10%.
 * C2 Shopify hypo = GMV*2.9% + orders*$0.30 = 274*.029+8*.30 = $10.35.
 *    Demo shop SAVES vs Shopify? No: actual $16.71 > $10.35, so the
 *    shop PAYS EXTRA $6.36 vs Shopify — flag fee creep.
 * C3 Etsy hypo = GMV*6.5% + orders*$0.20 = 274*.065+8*.20 = $19.41.
 *    Demo shop SAVES $2.70 vs Etsy base (before Etsy's extra 3%+$0.25
 *    payment fee — real Etsy cost is higher; note says so).
 * C4 Amazon hypo = GMV*15% = $41.10. Shop SAVES $24.39 vs Amazon.
 * C5 TikTok hypo = GMV*5% + orders*$0.30 = $16.10. Roughly at parity.
 * C6 eBay hypo = GMV*13.25% + orders*$0.30 = $38.71. Shop SAVES big.
 * C7 Verdict language: "saves" (green) vs "costs extra" (red) uses
 *    delta = actual − hypo, rounded to cents, never bare % without $.
 * ===================================================================== */

/* =====================================================================
 * APPENDIX D — reconciliation SOP (the 6 steps in plain English)
 * ---------------------------------------------------------------------
 * D1 GMV ties to orders: open shopify_orders.csv, count rows, multiply
 *    by average price. If GMV < orders*AOV*0.9, a row dropped.
 * D2 Fees match payout: marketplace payout email/CSV vs fees row. A
 *    mismatch > $1 means a missing refund-fee or currency row.
 * D3 Shipping reconciled: pirate-ship/stamps export vs shipping row.
 *    Free-shipping promos are a marketing cost — book them, not $0.
 * D4 COGS matches invoices: supplier invoice photo (Vision OCR) vs
 *    COGS row. Dead stock is cash locked, not a loss — note it.
 * D5 Citations complete: ctrl-F "[" — every KPI row needs file:line.
 *    No citation = cannot file; send back to the seller.
 * D6 Exported + filed: print view -> PDF, name `close-YYYY-MM-DD.pdf`,
 *    attach close.csv + close.json, email/file. Check the box.
 * ===================================================================== */

/* =====================================================================
 * APPENDIX E — validation catalogue (codes rendered in warnBox)
 * ---------------------------------------------------------------------
 * E-V1 PROFIT_GT_GMV (error): profit subset of GMV. Fix sign error.
 * E-V2 NEGATIVE_* (error): costs ≥ 0. Refunds are separate rows.
 * E-V3 MARGIN_ABSURD (error): |margin| > 100%. Recompute profit/GMV.
 * E-V3 MARGIN_NEGATIVE (warn): loss-making sales. Check ship+COGS.
 * E-V3 MARGIN_THIN (warn): < 10%. See leaks table.
 * E-V4 PROFIT_MISMATCH (warn): stated ≠ recomputed > $0.015. Trust walk.
 * E-V5 NO_CITATIONS (warn): zero [file:line]. Cannot file without it.
 * E-V6 ZERO_FEES (info): $0 fees on GMV>0. Forgot fee export?
 * E-V7 ZERO_SHIPPING (info): $0 ship on orders>0. Free-ship leak?
 * E-V8 ZERO_COGS (info): $0 COGS on GMV>0. Missing supplier rows?
 * E-V9 PARSE_NOTE (info): delimiter/section notes from the parser.
 * ===================================================================== */

/* =====================================================================
 * APPENDIX F — offline + print + keyboard contract
 * ---------------------------------------------------------------------
 * F1 No CDN: grep `<script src="http` must return nothing in
 *    index.html; grep `from "http` must return nothing here.
 * F2 file:// support: Sample CSV/JSON buttons use inline constants;
 *    fetch() paths are try/catch with inline fallback.
 * F3 localStorage keys: acct_checklist_v1[_<date>], acct_last_close,
 *    omni_api (shared with seller/close pages for API override).
 * F4 Print: @media print in index.html hides .no-print; printReport()
 *    stamps #printStamp with locale datetime before window.print().
 * F5 Keyboard: p print · c copy summary · d load demo (not in inputs).
 * F6 Screen readers: #statusLine is aria-live polite; bars have % text
 *    siblings so information is not colour-only.
 * ===================================================================== */
