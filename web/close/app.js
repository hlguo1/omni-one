/* ===================================================================== */
/* Omni-One · WORKSTREAM B · web PWA Close dashboard                   */
/* File: web/close/app.js                                              */
/*                                                                     */
/* Dependency-free PWA logic (no npm, no framework, no CDN).            */
/* Vanilla JS only. Works from file:// (shell) + http(s) (API).        */
/*                                                                     */
/* API contract (same-origin by default):                               */
/*   POST /api/v1/seller/close      {demo, seed, shop, folder, locale} */
/*   GET  /api/v1/seller/close.csv  ?demo=1&seed=42&shop=...            */
/*                                                                     */
/* Features:                                                           */
/*   - api client (server URL entered for this tab)      */
/*   - state store (single `state` object, idempotent re-render)        */
/*   - renderers per tab (Today/Reorder+PO/Replies/Leaks/Listings/Files)*/
/*   - CSV download (Blob + fallback), copy-to-clipboard + fallback    */
/*   - demo seed control, shop name input                               */
/*   - filters (urgency/severity/priority/channel), search, sort        */
/*   - localStorage cache of last close (24h, key close_last)           */
/*   - graceful offline/error states, file:line citations everywhere    */
/*   - keyboard shortcuts: 1..6 tabs, d demo, c csv, p print, / search  */
/*                                                                     */
/* Citations: every rendered number carries file:line, e.g.            */
/*   [shopify_orders.csv:5] [inventory.csv:2] [reviews.csv:3]           */
/*   [instagram_dm.txt:1] [seller_close.py:build_daily_close]           */
/* ===================================================================== */
"use strict";

/* --------------------------------------------------------------------- */
/* 0. Small helpers                                                      */
/* --------------------------------------------------------------------- */

/**
 * Query one element.
 * @param {string} sel CSS selector.
 * @param {ParentNode} [root] Optional root.
 * @returns {Element|null}
 * cite: [app.js:helpers]
 */
function $(sel, root) {
  try {
    return (root || document).querySelector(sel);
  } catch (e) {
    return null;
  }
}

/**
 * Query all elements as array.
 * @param {string} sel CSS selector.
 * @param {ParentNode} [root] Optional root.
 * @returns {Element[]}
 * cite: [app.js:helpers]
 */
function $all(sel, root) {
  try {
    return Array.prototype.slice.call((root || document).querySelectorAll(sel));
  } catch (e) {
    return [];
  }
}

/**
 * Get element by id (null-safe).
 * @param {string} id Element id.
 * @returns {HTMLElement|null}
 * cite: [app.js:helpers]
 */
function byId(id) {
  return document.getElementById(id);
}

/**
 * Escape HTML to avoid injection from server data.
 * @param {unknown} s Value to escape.
 * @returns {string}
 * cite: [app.js:escape]
 */
function esc(s) {
  return String(s == null ? "" : s)
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;");
}

/**
 * Format USD, tolerant of nulls.
 * @param {unknown} n Number-ish.
 * @returns {string}
 * cite: [app.js:fmt]
 */
function fmtUSD(n) {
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
 * Format generic number.
 * @param {unknown} n Number-ish.
 * @param {number} digits Decimals.
 * @returns {string}
 * cite: [app.js:fmt]
 */
function fmtNum(n, digits) {
  var v = Number(n);
  if (!isFinite(v)) {
    return "—";
  }
  return v.toFixed(digits == null ? 1 : digits);
}

/**
 * Clamp text length with ellipsis.
 * @param {unknown} s Text.
 * @param {number} n Max chars.
 * @returns {string}
 * cite: [app.js:fmt]
 */
function trunc(s, n) {
  var t = String(s == null ? "" : s);
  if (t.length <= n) {
    return t;
  }
  return t.slice(0, Math.max(0, n - 1)) + "…";
}

/**
 * Debounce helper for search inputs.
 * @param {Function} fn Function.
 * @param {number} ms Wait.
 * @returns {Function}
 * cite: [app.js:helpers]
 */
function debounce(fn, ms) {
  var t = null;
  return function () {
    var args = arguments;
    var ctx = this;
    if (t) {
      clearTimeout(t);
    }
    t = setTimeout(function () {
      t = null;
      fn.apply(ctx, args);
    }, ms || 160);
  };
}

/**
 * Safe JSON stringify (never throws).
 * @param {unknown} v Value.
 * @returns {string}
 * cite: [app.js:helpers]
 */
function safeStringify(v) {
  try {
    return JSON.stringify(v, null, 2);
  } catch (e) {
    try {
      return String(v);
    } catch (e2) {
      return "{}";
    }
  }
}

/**
 * Check online status (tolerant).
 * @returns {boolean}
 * cite: [app.js:offline]
 */
function isOnline() {
  try {
    return navigator.onLine !== false;
  } catch (e) {
    return true;
  }
}

/* --------------------------------------------------------------------- */
/* 1. Constants + storage keys                                           */
/* --------------------------------------------------------------------- */

/** LocalStorage keys (all under `close_*`). cite: [app.js:storage] */
var LS = {
  api: "close_api_base",
  shop: "close_shop",
  seed: "close_seed",
  last: "close_last",
  theme: "omni_showcase_theme",
  tab: "close_tab",
  viewMode: "close_view_mode",
  taxPct: "close_tax_pct",
};

/** Cache TTL: 24h. cite: [app.js:cache] */
var CACHE_TTL_MS = 24 * 60 * 60 * 1000;

/** API paths. cite: [app.js:api-paths] */
var API_CLOSE = "/api/v1/seller/close";
var API_CLOSE_CSV = "/api/v1/seller/close.csv";
var API_CLOSE_UPLOAD = "/api/v1/seller/close/upload";
var API_VERIFY = "/api/v1/seller/verify";
var API_PROVE = "/api/v1/seller/prove";
var API_SIMULATE = "/api/v1/seller/simulate";
var API_HISTORY = "/api/v1/seller/history";
var API_LEDGER = "/api/v1/seller/ledger";
var API_AUDIT_PACKET = "/api/v1/seller/audit-packet";
var API_CFO = "/api/v1/seller/cfo";

/** Tab ids in order (keyboard 1..9). cite: [app.js:tabs] */
var TAB_ORDER = ["today", "reorder", "replies", "leaks", "listings", "files", "sku", "simulate", "proof"];

/* --------------------------------------------------------------------- */
/* 2. API client (base URL editable, localStorage)                       */
/*                                                                     */
/* Only a manually configured server can override this page's origin. */
function getApiBase() {
  try {
    var box = byId("apiInput");
    if (box && box.value && box.value.trim()) {
      return box.value.trim().replace(/\/+$/, "");
    }
  } catch (e) {
    /* ignore */
  }
  try {
    if (window.location.protocol === "file:") {
      return "";
    }
    if (window.location.origin && window.location.origin !== "null") {
      return window.location.origin.replace(/\/+$/, "");
    }
  } catch (e3) {
    /* ignore */
  }
  return "";
}

/**
 * Update the API base input for this tab.
 * @param {string} base Base URL ("" = same-origin).
 * cite: [app.js:api-client]
 */
function setApiBase(base) {
  var b = String(base || "").trim().replace(/\/+$/, "");
  try {
    var box = byId("apiInput");
    if (box && document.activeElement !== box) {
      box.value = b;
    }
  } catch (e2) {
    /* ignore */
  }
  return b;
}

/**
 * Build full API URL from base + path + query.
 * @param {string} path e.g. /api/v1/seller/close
 * @param {Object} [query] Query params.
 * @returns {string}
 * cite: [app.js:api-client]
 */
function apiURL(path, query) {
  var base = path === API_CLOSE_UPLOAD || path === API_CLOSE || !state.close ? getApiBase() : state.reportServer;
  var qs = "";
  try {
    if (query) {
      var parts = [];
      for (var k in query) {
        if (Object.prototype.hasOwnProperty.call(query, k)) {
          var v = query[k];
          if (v !== undefined && v !== null && v !== "") {
            parts.push(encodeURIComponent(k) + "=" + encodeURIComponent(String(v)));
          }
        }
      }
      if (parts.length) {
        qs = "?" + parts.join("&");
      }
    }
  } catch (e) {
    qs = "";
  }
  // Same-origin: relative URL keeps file:// safe (fetch will fail gracefully).
  if (!base) {
    return path + qs;
  }
  return base + path + qs;
}

/**
 * POST JSON to API with timeout + clean errors.
 * @param {string} path API path.
 * @param {Object} payload JSON body.
 * @param {number} [timeoutMs] Timeout (default 30000).
 * @returns {Promise<Object>}
 * cite: [app.js:api-client]
 */
function apiPostJSON(path, payload, timeoutMs) {
  var url = apiURL(path);
  var ms = timeoutMs || 30000;
  return new Promise(function (resolve, reject) {
    var done = false;
    var timer = setTimeout(function () {
      if (!done) {
        done = true;
        reject(new Error("timeout after " + ms + "ms POST " + path));
      }
    }, ms);
    var opts = {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: safeStringify(payload),
    };
    fetch(url, opts).then(function (r) {
      if (done) {
        return;
      }
      done = true;
      clearTimeout(timer);
      if (!r.ok) {
        r.text().then(function (t) {
          reject(new Error("HTTP " + r.status + " POST " + path + ": " + trunc(t, 220)));
        }).catch(function () {
          reject(new Error("HTTP " + r.status + " POST " + path));
        });
        return;
      }
      r.json().then(function (j) {
        resolve(j);
      }).catch(function (e) {
        reject(new Error("bad JSON from POST " + path + ": " + e));
      });
    }).catch(function (e) {
      if (done) {
        return;
      }
      done = true;
      clearTimeout(timer);
      reject(e);
    });
  });
}

/* --------------------------------------------------------------------- */
/* 3. State store (single object, idempotent re-render)                  */
/*                                                                     */
/* state = {                                                           */
/*   close: Object|null, source: live|cache|demo|empty,                 */
/*   loading: bool, error: string,                                     */
/*   tab: today|reorder|replies|leaks|listings|files,                  */
/*   filters: {qToday,qReorder,urgency,sortReorder,qReplies,priority,   */
/*             channel,qLeaks,leak,qListings},                          */
/*   files: [{name,size,ts}],                                          */
/*   lastFetchAt: ms                                                   */
/* }                                                                   */
/* cite: [app.js:store]                                                */
/* --------------------------------------------------------------------- */

var state = {
  close: null,
  source: "empty",
  loading: false,
  error: "",
  tab: "today",
  filters: {
    qToday: "",
    qReorder: "",
    urgency: "all",
    sortReorder: "days_left",
    qReplies: "",
    priority: "all",
    channel: "all",
    qLeaks: "",
    leak: "all",
    qListings: "",
  },
  files: [],
  lastFetchAt: 0,
  cfoBrief: null,
};

/**
 * Get current shop name (input → localStorage → default).
 * @returns {string}
 * cite: [app.js:shop]
 */
function getShop() {
  try {
    var box = byId("shopInput");
    if (box && box.value && box.value.trim()) {
      return box.value.trim().slice(0, 60);
    }
    if (box) return "our shop";
    var saved = localStorage.getItem(LS.shop);
    if (saved && saved.trim()) {
      return saved.trim().slice(0, 60);
    }
  } catch (e) {
    /* ignore */
  }
  return "our shop";
}

/**
 * Persist shop name.
 * @param {string} s Shop name.
 * cite: [app.js:shop]
 */
function setShop(s) {
  var v = String(s || "").trim().slice(0, 60) || "our shop";
  try {
    localStorage.setItem(LS.shop, v);
  } catch (e) {
    /* ignore */
  }
  try {
    var box = byId("shopInput");
    if (box && document.activeElement !== box) {
      box.value = v;
    }
  } catch (e2) {
    /* ignore */
  }
  return v;
}

/**
 * Get draft locale (select → localStorage → en).
 * Numbers never change with locale — drafts only.
 * @returns {string}
 * cite: [app.js:locale]
 */
function getLocale() {
  var ok = { en: 1, es: 1, zh: 1, fr: 1, de: 1 };
  try {
    var sel = byId("localeInput");
    if (sel && sel.value && ok[sel.value]) {
      return sel.value;
    }
    var saved = localStorage.getItem(LS.locale || "close_locale");
    if (saved && ok[saved]) {
      return saved;
    }
  } catch (e) {
    /* ignore */
  }
  return "en";
}

/**
 * Persist draft locale.
 * @param {string} l Locale.
 * cite: [app.js:locale]
 */
function setLocale(l) {
  var ok = { en: 1, es: 1, zh: 1, fr: 1, de: 1 };
  var v = ok[l] ? l : "en";
  try {
    localStorage.setItem(LS.locale || "close_locale", v);
  } catch (e) {
    /* ignore */
  }
  try {
    var sel = byId("localeInput");
    if (sel && document.activeElement !== sel) {
      sel.value = v;
    }
  } catch (e2) {
    /* ignore */
  }
  return v;
}

/**
 * Get demo seed (input → localStorage → 42).
 * @returns {number}
 * cite: [app.js:seed]
 */
function getSeed() {
  try {
    var box = byId("seedInput");
    if (box && box.value !== "" && box.value != null) {
      var n = parseInt(String(box.value), 10);
      if (isFinite(n) && n >= 0) {
        return n;
      }
    }
    var saved = localStorage.getItem(LS.seed);
    if (saved != null && saved !== "") {
      var n2 = parseInt(String(saved), 10);
      if (isFinite(n2) && n2 >= 0) {
        return n2;
      }
    }
  } catch (e) {
    /* ignore */
  }
  return 42;
}

/**
 * Persist demo seed.
 * @param {number} n Seed.
 * cite: [app.js:seed]
 */
function setSeed(n) {
  var v = parseInt(String(n), 10);
  if (!isFinite(v) || v < 0) {
    v = 42;
  }
  try {
    localStorage.setItem(LS.seed, String(v));
  } catch (e) {
    /* ignore */
  }
  return v;
}

/* --------------------------------------------------------------------- */
/* 4. Cache: localStorage last close (24h)                               */
/*                                                                     */
/* Key: close_last → {savedAt, shop, seed, close}.                      */
/* Stale after 24h. Corrupt entries are dropped silently.               */
/* cite: [app.js:cache]                                                */
/* --------------------------------------------------------------------- */

/**
 * Save close to cache.
 * @param {Object} close Close bundle.
 * @param {string} shop Shop.
 * @param {number} seed Seed.
 * cite: [app.js:cache]
 */
function saveCache(close, shop, seed) {
  try {
    var payload = {
      savedAt: Date.now(),
      source: state.source,
      server: getApiBase(),
      shop: shop || getShop(),
      seed: seed == null ? getSeed() : seed,
      close: close,
    };
    localStorage.setItem(LS.last, JSON.stringify(payload));
  } catch (e) {
    /* quota / private mode — ignore */
  }
  updateCacheLine();
}

/**
 * Load close from cache (null if missing/stale/corrupt).
 * @returns {{savedAt:number,shop:string,seed:number,close:Object}|null}
 * cite: [app.js:cache]
 */
function loadCache() {
  try {
    var raw = localStorage.getItem(LS.last);
    if (!raw) {
      return null;
    }
    var p = JSON.parse(raw);
    if (!p || !p.close || !p.savedAt) {
      return null;
    }
    if (!p.source || !Number.isFinite(p.savedAt) || Date.now() - p.savedAt > CACHE_TTL_MS) {
      localStorage.removeItem(LS.last);
      return null;
    }
    return p;
  } catch (e) {
    return null;
  }
}

/**
 * Clear cached close.
 * cite: [app.js:cache]
 */
function clearCache() {
  try {
    localStorage.removeItem(LS.last);
  } catch (e) {
    /* ignore */
  }
  updateCacheLine();
  toast("Saved data cleared.");
}

/**
 * Update cache status line.
 * cite: [app.js:cache]
 */
function updateCacheLine() {
  var el = byId("cacheLine");
  if (!el) {
    return;
  }
  var c = loadCache();
  el.textContent = c && state.close && state.source === c.source
    ? "Saved in this browser for up to 24 hours." : "Only in this tab.";
}

/* --------------------------------------------------------------------- */
/* 5. Status / banners / toast (graceful offline/error states)           */
/* cite: [app.js:status]                                               */
/* --------------------------------------------------------------------- */

/**
 * Set status line.
 * @param {string} msg Message.
 * @param {string} kind "" | "ok" | "error".
 * cite: [app.js:status]
 */
function setStatus(msg, kind) {
  var el = byId("loadStatus");
  if (!el) {
    return;
  }
  el.textContent = String(msg || "");
  el.classList.remove("ok", "error");
  if (kind) {
    el.classList.add(kind);
  }
}

/**
 * Show error banner.
 * @param {string} msg Error text.
 * cite: [app.js:status]
 */
function showError(msg) {
  state.error = String(msg || "unknown error");
  var b = byId("errorBanner");
  var t = byId("errorText");
  if (t) {
    t.textContent = state.error + " ";
  }
  if (b) {
    b.classList.remove("hidden");
  }
  setStatus("Something went wrong. " + state.error, "error");
}

/**
 * Hide error banner.
 * cite: [app.js:status]
 */
function hideError() {
  state.error = "";
  var b = byId("errorBanner");
  if (b) {
    b.classList.add("hidden");
  }
}

/**
 * Update offline banner from navigator.onLine.
 * cite: [app.js:offline]
 */
function updateOfflineBanner() {
  var b = byId("offlineBanner");
  if (!b) {
    return;
  }
  if (isOnline()) {
    b.classList.add("hidden");
  } else {
    b.classList.remove("hidden");
  }
}

/**
 * Toast (auto-hide, offline-safe).
 * @param {string} msg Message.
 * cite: [app.js:toast]
 */
function toast(msg) {
  var el = byId("toast");
  if (!el) {
    return;
  }
  el.textContent = String(msg || "");
  el.classList.remove("hidden");
  try {
    if (toast._t) {
      clearTimeout(toast._t);
    }
    toast._t = setTimeout(function () {
      el.classList.add("hidden");
    }, 2600);
  } catch (e) {
    /* ignore */
  }
}

/**
 * Set loading state (spinner in status + disable buttons).
 * @param {boolean} on Loading?
 * @param {string} label What is loading.
 * cite: [app.js:status]
 */
function setLoading(on, label) {
  state.loading = !!on;
  byId("selectionList").querySelectorAll("button").forEach(function (item) { item.disabled = !!on; });
  var ids = ["rememberReport", "btnDemo", "dropzone", "btnClearCache", "buildReport", "cancelFiles", "apiInput", "shopInput", "localeInput"];
  for (var i = 0; i < ids.length; i++) {
    var b = byId(ids[i]);
    if (b) {
      try {
        b.disabled = !!on;
      } catch (e) {
        /* ignore */
      }
    }
  }
  if (on) {
    setStatus("⏳ " + (label || "Loading…"));
    var st = byId("loadStatus");
    if (st) {
      st.innerHTML = "";
      var sp = document.createElement("span");
      sp.className = "spinner";
      sp.setAttribute("aria-hidden", "true");
      st.appendChild(sp);
      st.appendChild(document.createTextNode(" " + (label || "Loading…")));
    }
  }
}

/* --------------------------------------------------------------------- */
/* 6. Review files before sending anything. Keep the current report intact
 * until a replacement has actually been built. */
var pendingFiles = [];
var practicePending = false;
var draftEdits = new Map();
var handledReplies = new Set();
var fileChecks = new WeakMap();

function clearSelection() {
  if (practicePending) {
    practicePending = false;
    byId("startClose").classList.remove("practice");
    byId("cancelFiles").textContent = "Remove all files";
    try {
      var url = new URL(location.href);
      url.searchParams.delete("practice");
      history.replaceState(null, "", url);
    } catch (_) { /* Local files may not support history changes. */ }
  }
  pendingFiles = [];
  byId("selectionList").replaceChildren();
  byId("fileReview").hidden = true;
  byId("startClose").classList.remove("has-files");
  byId("dropzone").textContent = "Choose files";
  byId("stepReview").removeAttribute("aria-current");
  byId("stepChoose").setAttribute("aria-current", "step");
  byId("folderHint").textContent = "You’ll see where your files will go before you upload.";
}

function uploadDestination() {
  try {
    var url = new URL(apiURL(API_CLOSE_UPLOAD));
    if (url.protocol === "https:" || url.protocol === "http:") return url;
  } catch (_) { /* file without an API */ }
  return null;
}

// Read only a small prefix locally. File interpretation stays with the server.
async function inspectFile(file) {
  var allowed = byId("fileInput").accept.split(",");
  if (!allowed.some(function (ext) { return file.name.toLowerCase().endsWith(ext); })) {
    return "Unsupported type. Save spreadsheets as CSV.";
  }
  if (!file.size) return "This file is empty.";
  if (file.size > 5 * 1024 * 1024) return "Over 5 MB. Split this file into smaller files.";
  if (!/\.(csv|tsv|json)$/i.test(file.name)) return "";
  try {
    var text = (await file.slice(0, 8192).text()).trim();
    if (/^"?DAILY CLOSE"?[,;\t]/i.test(text) ||
        (/^\{/.test(text) && /"kpis"\s*:/.test(text) && /"headline"\s*:/.test(text))) {
      return "Already a report. Open it in Accountant instead of uploading it as sales.";
    }
    if (file.size <= 8192 && (!text || (!/\.json$/i.test(file.name) && !/[\r\n]/.test(text)))) {
      return "No data rows yet. Fill in the template and save it again.";
    }
    return "";
  } catch (_) {
    return "Could not read this file. Save a local copy and try again.";
  }
}

function reviewSelection() {
  if (!pendingFiles.length) return;
  var dest = uploadDestination();
  var size = 0;
  var invalid = false;
  var checking = false;
  var list = byId("selectionList");
  list.replaceChildren();
  pendingFiles.forEach(function (file, index) {
    size += file.size;
    var problem = fileChecks.get(file);
    if (problem === undefined) checking = true;
    if (problem) invalid = true;
    var li = document.createElement("li");
    var info = document.createElement("div");
    info.textContent = file.name;
    var detail = document.createElement("small");
    detail.textContent = problem || (problem === undefined ? "Checking on this device…" : Math.ceil(file.size / 1024) + " KB");
    if (practicePending && problem === "") detail.textContent = window.OMNI_PRACTICE[index].line;
    if (problem) detail.className = "problem";
    info.appendChild(detail);
    var remove = document.createElement("button");
    remove.type = "button";
    remove.className = "text-btn";
    remove.textContent = "Remove";
    remove.setAttribute("aria-label", "Remove " + file.name);
    remove.disabled = state.loading;
    remove.onclick = function () {
      pendingFiles.splice(index, 1);
      hideError();
      if (pendingFiles.length) reviewSelection();
      else clearSelection();
      var buttons = list.querySelectorAll("button");
      (buttons[Math.min(index, buttons.length - 1)] || byId("dropzone")).focus();
    };
    li.appendChild(info);
    if (!practicePending) li.appendChild(remove);
    list.appendChild(li);
  });
  var error = "";
  if (pendingFiles.length > 25 || size > 10 * 1024 * 1024) error = "Choose up to 25 files, 10 MB total.";
  else if (invalid) error = "Remove the flagged files to continue. Your other files will stay selected.";
  else if (!dest || dest.hostname.endsWith(".github.io")) error = "This page has no upload server. Open the local app or enter your server in settings below.";
  var local = dest && ["localhost","127.0.0.1","[::1]"].includes(dest.hostname);
  var notice = byId("uploadNotice");
  notice.classList.toggle("problem", !!error);
  notice.textContent = error || "Your files and shop name will go to " + dest.origin +
    ". " + (local ? "" : "Use only a trusted server. Keep real data off public demos. ") +
    "The server removes temporary uploads after processing." +
    (state.close ? " A new report replaces this one, including draft edits and check marks." : "");
  if (practicePending && !error) {
    notice.textContent = "Only these example files and sample settings will go to " + dest.origin +
      ". Upload them to see how Daily Close builds a report.";
  }
  byId("buildReport").disabled = state.loading || checking || !!error;
  byId("buildReport").dataset.destination = dest ? dest.href : "";
  byId("buildReport").textContent = practicePending ? "Upload sample files & build report" : "Upload files & build report";
  byId("selectionTitle").textContent = "Review " + pendingFiles.length + (pendingFiles.length === 1 ? " file" : " files");
  byId("fileReview").hidden = false;
  byId("startClose").classList.add("has-files");
  byId("dropzone").textContent = "Add more files";
  byId("stepChoose").removeAttribute("aria-current");
  byId("stepReview").setAttribute("aria-current", "step");
  byId("folderHint").textContent = "Nothing has been uploaded yet.";
}

function startPractice() {
  if (pendingFiles.length || state.loading) return;
  var files = window.OMNI_PRACTICE.map(function (item) {
    return new File([item.csv], item.name, {type: "text/csv"});
  });
  practicePending = true;
  byId("startClose").classList.add("practice");
  byId("cancelFiles").textContent = "Use my own files";
  return loadFolderHint(files);
}

async function loadFolderHint(files) {
  if (state.loading || !files || !files.length) return;
  if (practicePending && pendingFiles.length) {
    toast("Choose “Use my own files” first to leave the example.");
    return;
  }
  hideError();
  var added = [];
  Array.from(files).forEach(function (file) {
    if (pendingFiles.includes(file)) return;
    pendingFiles.push(file);
    added.push(file);
  });
  byId("startClose").open = true;
  reviewSelection();
  byId("selectionTitle").focus({preventScroll:true});
  byId("startClose").scrollIntoView({block:"nearest"});
  await Promise.all(added.map(async function (file) {
    fileChecks.set(file, await inspectFile(file));
  }));
  if (added.some(function (f) { return pendingFiles.includes(f); }) && !state.loading) reviewSelection();
}

function showReport(close, source, restored) {
  state.source = source;
  state.reportServer = getApiBase();
  state.files = source === "upload" ? pendingFiles.map(function (f) {
    return {name: f.name, size: f.size, ts: Date.now()};
  }) : [];
  draftEdits.clear();
  handledReplies.clear();
  byId("vaultBillsInput").value = "";
  document.querySelectorAll("#report input[type=search], #report .toolbar select").forEach(function (field) {
    if (field.tagName === "SELECT") field.selectedIndex = 0;
    else field.value = "";
    field.dispatchEvent(new Event("change"));
  });
  clearSelection();
  hideError();
  setStatus("");
  if (!restored) {
    if (source === "upload" && byId("rememberReport").checked) saveCache(close, close.shop);
    else if (source !== "demo") {
      try { localStorage.removeItem(LS.last); } catch (_) {}
    }
  }
  byId("rememberReport").checked = false;
  byId("startClose").open = false;
  byId("startClose").querySelector("summary").textContent = "Start another report";
  renderClose(close);
  var tab = source === "demo" && !restored ? new URLSearchParams(location.search).get("tab") : null;
  switchTab(tab || "today");
  if (source === "demo" && location.hash === "#cfoStudio") {
    applyViewMode("cfo");
    byId("cfoStudio").scrollIntoView();
  } else if (tab && state.tab !== "today") {
    byId("tab-" + state.tab).focus({preventScroll:true});
    byId("tabs").scrollIntoView();
  } else if (!restored) {
    byId("headlineTitle").focus({preventScroll:true});
    window.scrollTo(0,0);
  }
  if (restored) byId("reportSource").textContent = "Saved report";
  return close;
}

async function loadDemo() {
  if (state.loading) return;
  if ((state.close || pendingFiles.length) && !confirm("Open the sample? This clears selected files, draft edits and check marks in this tab.")) return;
  var seed = getSeed();
  if (seed === 42 && window.OMNI_SAMPLE) return showReport(window.OMNI_SAMPLE, "demo");
  setLoading(true, "Loading sample…");
  try {
    var close = await apiPostJSON(API_CLOSE, {demo:true, seed:seed, include_full_proof:true}, 30000);
    return showReport(close, "demo");
  } catch (_) {
    showError("Other sample numbers need an Omni-One server. Use 42 for the built-in example.");
    return null;
  } finally {
    setLoading(false);
    setStatus("");
    reviewSelection();
  }
}

async function uploadCloseFiles(files) {
  if (files) return loadFolderHint(files);
  if (state.loading || !pendingFiles.length || byId("buildReport").disabled) return;
  var dest = uploadDestination();
  if (!dest || dest.href !== byId("buildReport").dataset.destination) {
    reviewSelection();
    return;
  }
  var fd = new FormData();
  pendingFiles.forEach(function (f) { fd.append("files", f, f.name); });
  fd.append("shop", practicePending ? "Blue Mug sample" : getShop());
  fd.append("locale", practicePending ? "en" : setLocale(getLocale()));
  fd.append("include_full_proof", "true");
  hideError();
  setLoading(true, "Building your report…");
  byId("folderHint").textContent = "Uploading files and checking sales…";
  var controller = new AbortController();
  var timer = setTimeout(function () { controller.abort(); }, 60000);
  try {
    var response = await fetch(dest.href, { method:"POST", body:fd, signal:controller.signal, redirect:"error" });
    if (!response.ok) {
      var reason = response.status === 429 ? "Please wait a minute before trying again." :
        response.status === 413 ? "Choose smaller files." : "Check your files and server settings, then try again.";
      throw new Error(reason);
    }
    var close = await response.json();
    if (!close.kpis || !close.ingest_report || !close.ingest_report.events) {
      throw new Error("No records found. Try an orders CSV with product, quantity and sales columns.");
    }
    return showReport(close, practicePending ? "demo" : "upload");
  } catch (err) {
    var message = err.name === "Error" ? err.message : "No report received. Check that your Omni-One server is running.";
    showError(message);
    byId("folderHint").textContent = message;
    return null;
  } finally {
    clearTimeout(timer);
    setLoading(false);
    setStatus("");
    if (pendingFiles.length) {
      byId("buildReport").textContent = practicePending ? "Retry sample upload" : "Retry upload & build report";
    }
  }
}

function fetchClose() {
  return uploadCloseFiles();
}

// /api/v1/seller/close.csv generates a demo. Export the displayed bundle instead.
function downloadCSV() {
  if (!state.close) return toast("Open a report first.");
  saveTextFile(state.source === "demo" ? "sample-close.csv" : "close.csv", closeToCSVText(state.close), "text/csv");
  toast("Report CSV prepared.");
}

function reportCSVCell(v) {
  var s = v == null ? "" : typeof v === "object" ? JSON.stringify(v) : String(v);
  if (typeof v === "string" && /^\s*[=+@-]/.test(s)) s = "'" + s;
  return _ledgerCsvEscape(s);
}

function closeToCSVText(close) {
  var rows = [];
  rows.push(["DAILY CLOSE", close.date, (state.source === "demo" ? "Sample · " : "") + close.headline].map(reportCSVCell).join(","));
  rows.push("", "metric,value", ["shop",close.shop].map(reportCSVCell).join(","));
  Object.keys(close.kpis).forEach(function (key) {
    rows.push([key,close.kpis[key]].map(reportCSVCell).join(","));
  });
  rows.push("", "do_today_n,do_today");
  (close.do_today || []).forEach(function (task,i) { rows.push([i+1,task].map(reportCSVCell).join(",")); });
  rows.push("");
  rows.push(["product", "on_hand", "sold_7d", "days_left", "reorder_qty_14d", "supplier", "urgency", "citation"].map(reportCSVCell).join(","));
  var rs = (close && close.reorder_sheet) || [];
  for (var j = 0; j < rs.length; j++) {
    var r = rs[j] || {};
    rows.push([r.product, r.on_hand, r.sold_7d, r.days_left, r.reorder_qty, r.supplier, r.urgency, r.citation].map(reportCSVCell).join(","));
  }
  rows.push("");
  rows.push(["leak", "amount_usd", "note", "evidence"].map(reportCSVCell).join(","));
  var lk = (close && close.money_leaks) || [];
  for (var m = 0; m < lk.length; m++) {
    var l = lk[m] || {};
    rows.push([l.leak, l.amount_usd, trunc(l.note, 160), l.evidence].map(reportCSVCell).join(","));
  }
  return rows.join("\n") + "\n";
}

/**
 * Save text file (Blob + a[download]; fallback clipboard/new-tab).
 * @param {string} filename Name.
 * @param {string} text Content.
 * @param {string} mime MIME.
 * cite: [app.js:download]
 */
function saveTextFile(filename, text, mime) {
  try {
    var blob = new Blob([String(text)], { type: mime || "text/plain" });
    var url = URL.createObjectURL(blob);
    var a = document.createElement("a");
    a.href = url;
    a.download = filename;
    document.body.appendChild(a);
    a.click();
    setTimeout(function () {
      try {
        document.body.removeChild(a);
      } catch (e) {
        /* ignore */
      }
      try {
        URL.revokeObjectURL(url);
      } catch (e2) {
        /* ignore */
      }
    }, 800);
    return true;
  } catch (e) {
    // Fallback: open in new tab so user can Save As.
    try {
      var w = window.open("", "_blank");
      if (w) {
        w.document.write("<pre>" + esc(text).slice(0, 200000) + "</pre>");
        w.document.title = filename;
      }
    } catch (e2) {
      /* ignore */
    }
    return false;
  }
}

/* --------------------------------------------------------------------- */
/* 7. Copy-to-clipboard with fallback                                    */
/*                                                                     */
/* copyText() tries navigator.clipboard, then textarea+execCommand,     */
/* then prompt(). Always resolves true/false, never rejects.            */
/* Required by smoke test. cite: [app.js:copy]                          */
/* --------------------------------------------------------------------- */

/**
 * Copy text to clipboard (async, with fallbacks).
 * @param {string} text Text to copy.
 * @returns {Promise<boolean>} true if copied.
 * cite: [app.js:copy]
 */
async function copyText(text) {
  var s = String(text == null ? "" : text);
  if (!s) {
    toast("Nothing to copy.");
    return false;
  }
  // 1) Modern async clipboard (needs https/localhost + permission).
  try {
    if (navigator.clipboard && navigator.clipboard.writeText) {
      await navigator.clipboard.writeText(s);
      toast("Copied.");
      return true;
    }
  } catch (e) {
    /* fall through [app.js:copy] */
  }
  // 2) Legacy execCommand fallback (works on file:// + older browsers).
  try {
    var ta = document.createElement("textarea");
    ta.value = s;
    ta.setAttribute("readonly", "");
    ta.style.position = "fixed";
    ta.style.top = "-9999px";
    ta.style.opacity = "0";
    document.body.appendChild(ta);
    ta.focus();
    ta.select();
    try {
      ta.setSelectionRange(0, ta.value.length);
    } catch (e) {
      /* ignore */
    }
    var ok = false;
    try {
      ok = document.execCommand("copy");
    } catch (e2) {
      ok = false;
    }
    try {
      document.body.removeChild(ta);
    } catch (e3) {
      /* ignore */
    }
    if (ok) {
      toast("Copied.");
      return true;
    }
  } catch (e) {
    /* fall through */
  }
  // 3) Last resort: prompt() so user can Ctrl+C manually.
  try {
    window.prompt("Copy (Ctrl+C, Enter): [app.js:copy]", s.slice(0, 4000));
    return false;
  } catch (e) {
    toast("Copy failed. Please select and copy manually.");
    return false;
  }
}

/**
 * Copy element text by id.
 * @param {string} id Element id.
 * @returns {Promise<boolean>}
 * cite: [app.js:copy]
 */
function copyEl(id) {
  var el = byId(id);
  if (!el) {
    return Promise.resolve(false);
  }
  var t = el.textContent || el.value || "";
  return copyText(t);
}

/* --------------------------------------------------------------------- */
/* 8. Badges (urgency / priority / severity)                             */
/* cite: [app.js:badges]                                               */
/* --------------------------------------------------------------------- */

/**
 * Urgency badge HTML.
 * @param {string} u urgency (ORDER TODAY|this week|watch).
 * @returns {string} HTML span.
 * cite: [app.js:badges]
 */
function urgencyBadge(u) {
  var s = String(u || "watch");
  if (s === "ORDER TODAY") {
    return '<span class="pill pill-warn">Today</span>';
  }
  if (s === "this week") {
    return '<span class="pill pill-muted">This week</span>';
  }
  return '<span class="pill pill-muted">Watch</span>';
}

/**
 * Priority badge HTML.
 * @param {string} p priority.
 * @returns {string} HTML span.
 * cite: [app.js:badges]
 */
function priorityBadge(p) {
  var s = String(p || "");
  if (s.indexOf("P0") === 0) {
    return '<span class="pill pill-warn">Reply soon</span>';
  }
  return '<span class="pill pill-muted">Review today</span>';
}

/**
 * Channel badge (text only, no extra CSS needed).
 * @param {string} c channel.
 * @returns {string}
 * cite: [app.js:badges]
 */
function channelLabel(c) {
  var s = String(c || "dm");
  if (s === "review") {
    return "Review";
  }
  if (s === "scenario") {
    return "Other issue";
  }
  return "Direct message";
}

/* --------------------------------------------------------------------- */
/* 9. renderClose + per-tab renderers (idempotent)                       */
/*                                                                     */
/* renderClose(close) is the single entry: clears every container       */
/* first (idempotent re-render), then fills headline/KPIs + all tabs.   */
/* Safe to call twice with same data → same DOM (minus timestamps).     */
/* Required by smoke test. cite:                   */
/* --------------------------------------------------------------------- */

/**
 * Master renderer. Idempotent: wipes containers before filling.
 * @param {Object|null} close Close bundle (or null → empty state).
 * cite:
 */
function renderClose(close) {
  // Normalize: null → empty shell (keeps banners + help visible).
  state.close = close || null;
  document.body.classList.toggle("empty-view", !close);
  byId("report").hidden = !close;
  renderCfoBrief(null);
  byId("verifyResultBody").textContent = "Check this report against its attached proof. A match only confirms internal consistency.";
  byId("historySummary").textContent = "Load saved history for this shop from the server.";
  byId("historySparkline").replaceChildren();
  // 1) Headline + KPIs + v2 Trust Bar (always, even when empty).
  renderHeadline(state.close);
  renderV2TrustBar(state.close);
  // 2) Per-tab renderers (each clears its own container first).
  renderToday(state.close);
  renderReorder(state.close);
  renderSupplierQuotes(state.close);
  renderReplies(state.close);
  renderLeaks(state.close);
  renderListings(state.close);
  renderFiles(state.close);
  renderSkuPnl(state.close);
  renderSimulator(state.close);
  renderProofPanel(state.close);
  // 3) Tab counts + cache line + offline banner.
  renderCounts(state.close);
  updateCacheLine();
  updateOfflineBanner();
}

/**
 * Render headline + KPI cards + do_today.
 * @param {Object|null} close Close bundle.
 * cite:
 */
function renderHeadline(close) {
  var h = byId("headlineTitle");
  var d = byId("closeDate");
  var s = byId("closeShop");
  var ing = byId("ingestLine");
  if (!close) {
    if (h) {
      h.textContent = "Run a close to see profit, risk & reorders.";
    }
    if (d) {
      d.textContent = "—";
    }
    if (s) {
      s.textContent = getShop();
    }
    if (ing) {
      ing.textContent = "ingest: — [ingest_report]";
    }
    setKPI("kpiGmv", "—");
    setKPI("kpiProfit", "—");
    setKPI("kpiMargin", "—");
    setKPI("kpiRisk", "—");
    setKPI("kpiReorder", "—");
    setKPI("kpiLeaks", "—");
    setKPI("kpiOrders", "—");
    setKPI("kpiBest", "—");
    setKPI("kpiCosts", "—");
    setKPI("kpiReplies", "—");
    setKPI("kpiNet", "—");
    setKPI("kpiSource", "empty");
    renderDoToday(null);
    return;
  }
  if (h) {
    h.textContent = close.kpis.orders ? "Your sales and costs" : "No orders found in these files";
  }
  if (d) {
    d.textContent = String(close.date || "today");
  }
  if (s) {
    s.textContent = String(close.shop || getShop());
  }
  var k = close.kpis || {};
  var reorder = close.reorder_sheet || [];
  var must = 0;
  for (var i = 0; i < reorder.length; i++) {
    if (reorder[i] && reorder[i].urgency === "ORDER TODAY") {
      must++;
    }
  }
  var leaks = close.money_leaks || [];
  var replies = close.reply_queue || [];
  setKPI("kpiGmv", fmtUSD(k.gmv));
  setKPI("kpiProfit", fmtUSD(k.true_profit));
  setKPI("kpiMargin", !k.gmv || k.margin_pct == null ? "—" : fmtNum(k.margin_pct, 1) + "%");
  setKPI("kpiRisk", fmtUSD(k.money_at_risk_usd));
  setKPI("kpiReorder", String(must));
  setKPI("kpiLeaks", String(leaks.length));
  var ordersTxt = (k.orders == null ? "—" : k.orders) + " · " + fmtUSD(k.aov);
  setKPI("kpiOrders", ordersTxt);
  var best = k.best_seller || {};
  setKPI("kpiBest", best.product ? trunc(best.product, 22) + " ×" + (best.qty || "?") : "—");
  setKPI("kpiCosts", fmtUSD(k.fees) + " · " + fmtUSD(k.shipping) + " · " + fmtUSD(k.cogs));
  setKPI("kpiReplies", String(replies.length));
  setKPI("kpiNet", fmtUSD(k.net));
  setKPI("kpiSource", state.source || "live");
  var report = close.ingest_report || {};
  if (ing) ing.textContent = (report.files_ingested || 0) + " files used · " + (report.events || 0) + " records";
  var source = byId("reportSource");
  source.textContent = state.source === "demo" ? "Sample data" : "Your files";
  source.classList.toggle("sample", state.source === "demo");
  var profitTile = byId("kpiProfit").closest(".kpi");
  profitTile.classList.add("profit");
  profitTile.classList.toggle("loss", k.true_profit < 0);
  renderSalesWalk(k);
  renderChecks(close);
  byId("riskNote").textContent = replies.length ? "Reply risk is a rough estimate based on " + replies.length + " queued × " + fmtUSD(k.aov) + " average order. Actual refunds may differ." : "";
  var actions = byId("nextActions");
  actions.replaceChildren();
  [["replies",replies,"Review replies"],["reorder",reorder,"Check restock list"],["leaks",leaks,"Check costs"],["listings",close.listing_fixes,"Review listings"]].forEach(function (item) {
    if (!item[1] || !item[1].length) return;
    var btn = document.createElement("button");
    btn.type = "button";
    btn.className = actions.children.length ? "btn" : "btn btn-primary";
    if (item[0] === "replies") btn.id = "jumpReplies";
    btn.textContent = item[2] + " (" + item[1].length + ")";
    btn.onclick = function () {
      switchTab(item[0]);
      byId("tab-" + item[0]).focus();
      byId("tabs").scrollIntoView();
    };
    actions.appendChild(btn);
  });
}

// Only show a proportional bar when its non-negative parts actually tie to sales.
function renderSalesWalk(k) {
  var walk = byId("costWalk");
  var bar = byId("salesStrip");
  walk.replaceChildren();
  bar.replaceChildren();
  var rows = [["Sales", k.gmv], ["Fees", k.fees, "#c48628"], ["Shipping", k.shipping, "#577fb7"],
    ["Product costs", k.cogs, "#898996"], ["Estimated profit", k.true_profit, "var(--green)"]];
  var parts = rows.slice(1);
  bar.hidden = !(k.gmv > 0 && parts.every(function (r) { return r[1] != null && r[1] >= 0; }) &&
    parts.reduce(function (sum, r) { return sum + _ledgerToCents(r[1]); }, 0) === _ledgerToCents(k.gmv));
  rows.forEach(function (row) {
    var cell = document.createElement("div");
    cell.textContent = row[0];
    var amount = document.createElement("strong");
    amount.textContent = row[1] == null ? "—" : fmtUSD(row[1]);
    cell.appendChild(amount);
    if (!bar.hidden && row[2] && row[1] > 0) {
      var segment = document.createElement("i");
      segment.style.flexGrow = String(row[1]);
      segment.style.setProperty("--segment", row[2]);
      cell.style.setProperty("--segment", row[2]);
      cell.className = "part";
      bar.appendChild(segment);
    }
    walk.appendChild(cell);
  });
}

function uncertainCosts(close) {
  return (close.sku_pnl || []).filter(function (r) {
    return r.cogs_unmatched || r.cogs_fuzzy_matched || r.cogs_source === "heuristic_30pct";
  });
}

// Leave costs blank so an estimate cannot become an invoice price by accident.
function costWorksheet(rows) {
  return ["product,unit_cost,supplier"].concat(rows.map(function (r) {
    return [r.product, "", r.supplier].map(reportCSVCell).join(",");
  })).join("\r\n") + "\r\n";
}

function renderChecks(close) {
  var report = close.ingest_report || {};
  var k = close.kpis;
  var costs = uncertainCosts(close);
  var list = byId("reviewNotes");
  var checks = byId("reviewChecks");
  var items = [];
  list.replaceChildren();
  checks.open = false;
  function add(title, value, description) {
    var li = document.createElement("li");
    var name = document.createElement("b");
    var amount = document.createElement("strong");
    var detail = document.createElement("span");
    name.textContent = title;
    amount.textContent = value;
    detail.textContent = description;
    li.append(name, amount, detail);
    list.appendChild(li);
    return detail;
  }
  if (!k.orders) {
    items.push("no orders");
    add("Sales are missing", "", "Check that your orders file has sales amounts and completed orders. Start another report with the corrected file.");
  }
  if (costs.length) {
    items.push(costs.length + (costs.length === 1 ? " product cost" : " product costs"));
    costs.forEach(function (r) {
      var reason = r.cogs_fuzzy_matched ? "Matched by a similar name. Compare with your supplier invoice." :
        r.cogs_source === "heuristic_30pct" ? "No matching cost. Estimated at 30% of the average selling price." :
        "No matching supplier cost. Check your invoice.";
      var detail = add(r.product, r.unit_cogs != null ? fmtUSD(r.unit_cogs) + " each" : "Unknown", reason);
      if (r.cogs_fuzzy_matched && r.cogs_citation) detail.textContent += " " + r.cogs_citation;
    });
    var instruction = add("Update these costs", "", "Fill in the price per unit in the worksheet. Merge it into your cost file, then start another report with the updated file and your orders.");
    var download = document.createElement("button");
    download.type = "button";
    download.className = "text-btn no-print";
    download.textContent = "Download cost worksheet (CSV)";
    download.onclick = function () { saveTextFile("supplier_costs.csv", costWorksheet(costs), "text/csv"); };
    instruction.append(document.createElement("br"), download);
  } else if (k.orders && !k.cogs) {
    items.push("product costs");
    add("No product costs recorded", "", "If you paid for products, add supplier costs and rebuild the report. Profit may be overstated.");
  }
  if (k.fees_estimated) {
    items.push("estimated fees");
    add("Some fees were estimated", "", "Compare the total of " + fmtUSD(k.fees) + " with your payment statement. Fill in any missing fees in your orders file.");
  }
  if (report.files_seen > report.files_ingested) {
    items.push("skipped files");
    add("Files used", report.files_ingested + " of " + report.files_seen,
      "Check for duplicate files, empty rows or unreadable exports. Compare sales with your store before relying on this report.");
  }
  checks.hidden = !items.length;
  byId("reviewHeading").textContent = "Check before using these figures — " + items.join(", ");
}

/**
 * Set KPI value by id.
 * @param {string} id Element id.
 * @param {string} val Text.
 * cite:
 */
function setKPI(id, val) {
  var el = byId(id);
  if (el) {
    el.textContent = String(val);
  }
}

/**
 * Render do_today ordered list (idempotent: innerHTML rebuilt).
 * @param {string[]|null} items Bullets.
 * cite:
 */
function renderDoToday(items) {
  var ol = byId("doToday");
  if (!ol) {
    return;
  }
  ol.innerHTML = "";
  if (!items || !items.length) {
    var li = document.createElement("li");
    li.innerHTML = "Run demo or drop a folder to generate today's close. " +
      '<span class="cite">[index.html:do-today]</span>';
    ol.appendChild(li);
    return;
  }
  for (var i = 0; i < items.length; i++) {
    var li2 = document.createElement("li");
    li2.textContent = String(items[i]);
    var cite = document.createElement("span");
    cite.className = "cite";
    cite.style.marginLeft = "0.4rem";
    cite.textContent = "[close.do_today:" + (i + 1) + "]";
    li2.appendChild(cite);
    ol.appendChild(li2);
  }
}

/**
 * Render tab count badges.
 * @param {Object|null} close Close bundle.
 * cite:
 */
function renderCounts(close) {
  function set(id, v) {
    var el = byId(id);
    if (el) {
      el.textContent = String(v);
    }
  }
  if (!close) {
    set("countToday", 3);
    set("countReorder", "—");
    set("countReplies", "—");
    set("countLeaks", "—");
    set("countListings", "—");
    set("countFiles", "—");
    set("countSku", "—");
    set("countPlays", "—");
    set("countProof", "v1");
    return;
  }
  set("countToday", (close.do_today || []).length || 3);
  set("countReorder", (close.reorder_sheet || []).length);
  set("countReplies", (close.reply_queue || []).length - handledReplies.size);
  set("countLeaks", (close.money_leaks || []).length);
  set("countListings", (close.listing_fixes || []).length);
  var rep = close.ingest_report || {};
  set("countFiles", rep.files_ingested != null ? rep.files_ingested : (rep.events != null ? rep.events : "✓"));
  set("countSku", (close.sku_pnl || []).length);
  var plays = (close.profit_playbooks && close.profit_playbooks.plays) || [];
  set("countPlays", plays.length);
  set("countProof", (close.proof && close.proof.claim_count != null) ? (close.proof.claim_count + "✓") : "v1");
}

/**
 * Render Today tab (top replies + reorders + leak).
 * Idempotent: containers cleared first.
 * @param {Object|null} close Close bundle.
 * cite:
 */
function renderToday(close) {
  renderSafeToSpend(close);
}

/**
 * Filter + sort reorder rows per toolbar state.
 * @param {Object[]} rows Raw rows.
 * @returns {Object[]} Filtered/sorted copy.
 * cite: [app.js:filters]
 */
function filteredReorder(rows) {
  var q = (state.filters.qReorder || "").toLowerCase();
  var urg = state.filters.urgency || "all";
  var sort = state.filters.sortReorder || "days_left";
  var out = (rows || []).filter(function (r) {
    if (urg !== "all" && String(r.urgency) !== urg) {
      return false;
    }
    if (q) {
      var hay = String(r.product || "") + " " + supplierNameFor(r) + " " + String(r.citation || "");
      if (hay.toLowerCase().indexOf(q) < 0) {
        return false;
      }
    }
    return true;
  });
  out.sort(function (a, b) {
    if (sort === "product") {
      return String(a.product || "").localeCompare(String(b.product || ""));
    }
    if (sort === "reorder_qty") {
      return Number(b.reorder_qty || 0) - Number(a.reorder_qty || 0);
    }
    if (sort === "sold_7d") {
      return Number(b.sold_7d || 0) - Number(a.sold_7d || 0);
    }
    if (sort === "on_hand") {
      return Number(a.on_hand || 0) - Number(b.on_hand || 0);
    }
    // default: days_left ascending (most urgent first)
    var da = Number(a.days_left);
    var db = Number(b.days_left);
    if (!isFinite(da)) {
      da = 9999;
    }
    if (!isFinite(db)) {
      db = 9999;
    }
    return da - db;
  });
  return out;
}

function supplierNameFor(row) {
  var name = String(row.supplier || "").trim();
  // The close engine uses this instruction when inventory has no supplier.
  return name === "see inventory.csv supplier column" ? "" : name;
}

// Keep missing suppliers separate. Two items without a supplier might come
// from different businesses and should not end up in the same message.
function supplierQuotes(close) {
  var groups = new Map();
  (close.reorder_sheet || []).forEach(function (row) {
    if (!(row.reorder_qty > 0)) return;
    var name = supplierNameFor(row);
    var key = name || row;
    if (!groups.has(key)) {
      groups.set(key, {name: name, label: name || row.product || "Unknown supplier", lines: []});
    }
    groups.get(key).lines.push("• " + row.product + " × " + row.reorder_qty);
  });
  return Array.from(groups.values(), function (group) {
    var signature = close.shop === "our shop" ? "" : close.shop;
    var parts = [draftText(close, "quote"), group.lines.join("\n"), signature];
    var text = parts.filter(Boolean).join("\n\n");
    return {name: group.name, label: group.label, original: text, draft: text};
  });
}

function renderSupplierQuotes(close) {
  var quotes = close ? supplierQuotes(close) : [];
  var box = byId("quoteBox");
  var field = byId("poPre");
  var name = byId("supplierName");
  var choices = byId("supplierChoices");
  var select = byId("supplierSelect");
  var copy = byId("btnCopyPO2");
  var download = byId("btnDownloadPO");
  var reset = byId("resetQuote");
  var warning = byId("quoteWarning");
  var current;
  choices.replaceChildren();
  select.replaceChildren();
  field.value = "";
  byId("quotePrint").textContent = "";
  box.hidden = !quotes.length;
  if (!quotes.length) {
    name.textContent = warning.textContent = "";
    field.oninput = select.onchange = reset.onclick = null;
    field.removeAttribute("aria-label");
    return;
  }

  function update() {
    current.draft = field.value;
    reset.hidden = current.draft === current.original;
    copy.disabled = download.disabled = !current.draft.trim();
    byId("quotePrint").textContent = current.draft;
  }

  function choose(index) {
    current = quotes[index];
    name.textContent = current.name || "Supplier missing";
    warning.hidden = !!current.name;
    warning.textContent = current.name ? "" : "Check who supplies this product before sharing the draft.";
    Array.from(choices.children).forEach(function (button, i) {
      button.setAttribute("aria-pressed", String(i === index));
    });
    field.value = current.draft;
    field.scrollTop = 0;
    field.setAttribute("aria-label", "Edit quote request for " + current.label);
    update();
  }

  name.hidden = quotes.length > 1;
  choices.hidden = quotes.length < 2 || quotes.length > 5;
  select.hidden = quotes.length <= 5;
  if (quotes.length > 1) {
    quotes.forEach(function (group, index) {
      var label = group.name || "Check supplier · " + group.label;
      if (!select.hidden) {
        select.add(new Option(label, String(index)));
      } else {
        var button = document.createElement("button");
        button.className = "btn";
        button.type = "button";
        button.textContent = label;
        button.onclick = function () { choose(index); };
        choices.appendChild(button);
      }
    });
  }
  select.onchange = function () { choose(select.selectedIndex); };
  field.oninput = update;
  reset.onclick = function () {
    field.value = current.original;
    update();
    field.focus();
  };
  choose(0);
}

/**
 * Filtering the table leaves the selected supplier and edited quotes intact.
 * @param {Object|null} close Close bundle.
 * cite:
 */
function renderReorder(close) {
  var body = byId("reorderBody");
  var meta = byId("reorderMeta");
  var dead = byId("deadStock");
  if (!close) {
    if (meta) {
      meta.textContent = "No rows yet. [index.html:reorder-meta]";
    }
    return;
  }
  var items = close.reorder_sheet || [];
  var rows = filteredReorder(items);
  var total = items.length;
  var single = total < 2;
  byId("searchReorder").hidden = byId("sortReorder").hidden = single;
  byId("filterUrgency").hidden = items.every(function (r) { return r.urgency === items[0].urgency; });
  byId("btnCopyReorderCSV").disabled = !rows.length;
  byId("btnCopyReorderCSV").textContent = single ? "Copy row as CSV" : "Copy visible rows as CSV";
  byId("restockControls").hidden = !total;
  byId("restockTable").hidden = !total;
  byId("restockEmpty").hidden = !!total;
  byId("restockHint").hidden = !total;
  byId("restockSourceNote").hidden = !total || !document.body.classList.contains("simple-view");
  $all("#restockTable [data-sort]").forEach(function (button) {
    button.disabled = single;
    var key = button.dataset.sort;
    var desc = key === "reorder_qty" || key === "sold_7d";
    button.parentElement.setAttribute("aria-sort", !single && state.filters.sortReorder === key
      ? (desc ? "descending" : "ascending") : "none");
  });
  meta.hidden = single;
  meta.textContent = rows.length + " of " + total + " products";
  if (body) {
    body.innerHTML = "";
    if (!rows.length) {
      var tr0 = document.createElement("tr");
      var td0 = document.createElement("td");
      td0.colSpan = 8;
      td0.className = "muted";
      td0.textContent = "No products match. Clear your search or change the urgency filter.";
      tr0.appendChild(td0);
      body.appendChild(tr0);
    } else {
      rows.forEach(function (r) {
        var tr = document.createElement("tr");
        function td(html, text) {
          var c = document.createElement("td");
          if (html) {
            c.innerHTML = html;
          } else {
            c.textContent = String(text == null ? "—" : text);
          }
          tr.appendChild(c);
          return c;
        }
        td(null, r.product || "—");
        td(null, r.on_hand);
        td(null, r.sold_7d);
        td(null, r.days_left);
        td("<b>" + esc(r.reorder_qty) + "</b>");
        td(null, supplierNameFor(r) || "Missing");
        var u = document.createElement("td");
        u.innerHTML = urgencyBadge(r.urgency);
        tr.appendChild(u);
        var c = document.createElement("td");
        var s = document.createElement("span");
        s.className = "cite";
        s.textContent = String(r.citation || "[inventory.csv]");
        c.appendChild(s);
        tr.appendChild(c);
        ["", "In stock", "Sold in 7 days", "Days left", "Suggested quantity", "Supplier", "When"].forEach(function (label, i) {
          if (label) tr.children[i].dataset.label = label;
        });
        body.appendChild(tr);
      });
    }
  }
  byId("quoteFilterNote").hidden = rows.length === total;
  if (dead) {
    dead.innerHTML = "";
    var dn = close.dead_stock_note || [];
    if (!dn.length) {
      dead.hidden = true;
    } else {
      var b = document.createElement("b");
      dead.hidden = false;
      b.textContent = "Slow-moving stock (" + dn.length + "): ";
      dead.appendChild(b);
      dn.slice(0, 3).forEach(function (x, i) {
        if (i) {
          dead.appendChild(document.createTextNode(" · "));
        }
        dead.appendChild(document.createTextNode(trunc(x.title || "dead stock", 80) + " "));
        var cc = document.createElement("span");
        cc.className = "cite";
        cc.textContent = String(x.evidence || "[dead_stock]");
        dead.appendChild(cc);
      });
    }
  }
}

/**
 * Filter reply queue per toolbar state.
 * @param {Object[]} rows Raw queue.
 * @returns {Object[]}
 * cite: [app.js:filters]
 */
// Source evidence stays in the report. Never paste internal citations or
// unconfirmed refunds, repairs or deadlines into customer-facing messages.
function draftText(close, kind) {
  var messages = {
    en: ["Thanks for reaching out. I’m sorry for the trouble. Could you send your order number privately so I can look into it?", "Thanks for sharing your experience. I’m sorry something went wrong. Please message us privately so we can help.", "Hi, could you send me a price and delivery date for the items below? Please wait for my confirmation before shipping."],
    es: ["Gracias por escribirnos. Sentimos las molestias. ¿Nos envías el número de pedido por privado para revisarlo?", "Gracias por tu comentario. Lamentamos lo ocurrido. Escríbenos por privado para que podamos ayudarte.", "¿Podrían confirmar precios, disponibilidad y fechas de entrega? Esperen nuestra confirmación antes del envío."],
    zh: ["抱歉给您添麻烦了。请私信发一下订单号，方便我们核实情况。", "谢谢您的反馈。很抱歉给您带来不便，请私信联系我们处理。", "请确认以下商品的价格、库存和交货日期。请等我们确认后再发货。"],
    fr: ["Merci pour votre message. Veuillez nous excuser pour ce désagrément. Pouvez-vous envoyer le numéro de commande en privé ?", "Merci pour votre avis. Nous sommes désolés. Contactez-nous en privé pour que nous puissions vous aider.", "Pouvez-vous confirmer les prix, les stocks et la date de livraison ? Merci d’attendre notre accord avant tout envoi."],
    de: ["Vielen Dank für Ihre Nachricht. Das tut uns leid. Bitte senden Sie uns die Bestellnummer privat zur Prüfung.", "Danke für Ihre Rückmeldung. Es tut uns leid. Schreiben Sie uns bitte privat, damit wir helfen können.", "Bitte bestätigen Sie Preise, Verfügbarkeit und Liefertermine. Warten Sie vor dem Versand auf unsere Bestätigung."]
  };
  return (messages[close.locale] || messages.en)[kind === "quote" ? 2 : kind === "review" ? 1 : 0];
}

function replyText(row) {
  if (draftEdits.has(row)) return draftEdits.get(row);
  return row.draft ? draftText(state.close, row.channel) : "";
}

function filteredReplies(rows) {
  var q = (state.filters.qReplies || "").toLowerCase();
  var pr = state.filters.priority || "all";
  var ch = state.filters.channel || "all";
  return (rows || []).filter(function (r) {
    var filter = state.filters.handled;
    if (filter === "open" && handledReplies.has(r)) return false;
    if (filter === "handled" && !handledReplies.has(r)) return false;
    if (pr !== "all" && String(r.priority) !== pr) {
      return false;
    }
    if (ch !== "all" && String(r.channel) !== ch) {
      return false;
    }
    if (q) {
      var hay = String(r.customer || "") + " " + String(r.summary || "") +
        " " + replyText(r) + " " + String(r.citation || "");
      if (hay.toLowerCase().indexOf(q) < 0) {
        return false;
      }
    }
    return true;
  });
}

/**
 * Render Replies tab (cards with copy buttons + citations).
 * Idempotent: cards container rebuilt.
 * @param {Object|null} close Close bundle.
 * cite:
 */
function renderReplies(close) {
  var box = byId("replyCards");
  var meta = byId("repliesMeta");
  if (!box) {
    return;
  }
  box.innerHTML = "";
  var queue = close && close.reply_queue || [];
  var rows = filteredReplies(queue);
  var open = queue.length - handledReplies.size;
  var jump = byId("jumpReplies");
  if (jump) jump.textContent = open ? "Review replies (" + open + ")" : "All replies handled ✓";
  byId("btnCopyAllReplies").disabled = !rows.some(function (r) { return !handledReplies.has(r); });
  byId("replyProgress").hidden = !queue.length;
  byId("replyMeter").max = queue.length || 1;
  byId("replyMeter").value = handledReplies.size;
  byId("replyTally").textContent = handledReplies.size + " of " + queue.length + " handled · " + open + " left";
  byId("countReplies").textContent = String(open);
  meta.textContent = rows.length !== queue.length ? "Showing " + rows.length + " of " + queue.length + " replies." : "";
  if (!rows.length) {
    box.textContent = !queue.length ? "No customer replies flagged in these files." :
      !open && state.filters.handled === "open" ? "All caught up. Choose Handled to review or undo." : "No matches. Try another search or filter.";
    return;
  }
  rows.forEach(function (r, idx) {
    var card = document.createElement("article");
    var handled = handledReplies.has(r);
    card.className = "reply-card" + (handled ? " handled" : "");
    var top = document.createElement("div");
    top.className = "reply-top";
    var who = document.createElement("span");
    who.className = "reply-who";
    who.textContent = channelLabel(r.channel) + " · " + (r.customer || "customer");
    top.appendChild(who);
    var pr = document.createElement("span");
    pr.innerHTML = priorityBadge(r.priority);
    top.appendChild(pr);
    card.appendChild(top);
    var sum = document.createElement("p");
    sum.className = "reply-summary";
    sum.textContent = "“" + trunc(r.summary || "", 140) + "”";
    card.appendChild(sum);
    var draft = document.createElement("textarea");
    draft.className = "reply-draft";
    draft.value = replyText(r);
    draft.setAttribute("aria-label", "Edit reply for " + (r.customer || "customer"));
    draft.placeholder = "Write your reply here";
    draft.oninput = function () {
      draftEdits.set(r, draft.value);
      btn.disabled = !draft.value.trim();
      reset.hidden = false;
    };
    card.appendChild(draft);
    var hint = document.createElement("p");
    hint.className = "reply-action-hint";
    hint.textContent = "Copy this draft, then paste and send it yourself. Nothing is sent here.";
    card.appendChild(hint);
    var mrow = document.createElement("div");
    mrow.className = "reply-meta";
    var cite = document.createElement("span");
    cite.className = "cite";
    cite.textContent = String(r.citation || ("[reply:" + idx + "]"));
    mrow.appendChild(cite);
    var btn = document.createElement("button");
    btn.className = "btn";
    btn.type = "button";
    btn.textContent = "Copy reply";
    btn.disabled = !draft.value.trim();
    btn.setAttribute("aria-label", "Copy reply for " + (r.customer || "customer"));
    btn.onclick = function () { copyText(replyText(r)); };
    var toggle = document.createElement("button");
    toggle.type = "button";
    toggle.className = "btn handle-reply";
    toggle.textContent = handled ? "Handled ✓ · Undo" : "Mark handled";
    toggle.onclick = function () {
      if (handled) handledReplies.delete(r);
      else handledReplies.add(r);
      renderReplies(close);
      var next = box.querySelectorAll(".handle-reply");
      (next[Math.min(idx, next.length - 1)] || byId("filterHandled")).focus();
    };
    var reset = document.createElement("button");
    reset.type = "button";
    reset.className = "text-btn";
    reset.textContent = "Reset draft";
    reset.hidden = !draftEdits.has(r);
    reset.onclick = function () {
      draftEdits.delete(r);
      draft.value = replyText(r);
      btn.disabled = !draft.value.trim();
      reset.hidden = true;
      draft.focus();
    };
    mrow.append(btn, toggle, reset);
    card.appendChild(mrow);
    box.appendChild(card);
  });
}

/**
 * Render Leaks tab.
 * @param {Object|null} close Close bundle.
 * cite:
 */
function renderLeaks(close) {
  var box = byId("leaksList");
  var meta = byId("leaksMeta");
  if (!box) {
    return;
  }
  box.innerHTML = "";
  if (!close || !(close.money_leaks || []).length) {
    if (meta) {
      meta.textContent = "No leaks yet. [index.html:leaks-meta]";
    }
    box.textContent = "No cost alerts in these files.";
    if (meta) meta.textContent = "";
    return;
  }
  var q = (state.filters.qLeaks || "").toLowerCase();
  var kind = state.filters.leak || "all";
  var rows = (close.money_leaks || []).filter(function (l) {
    if (kind !== "all" && String(l.leak) !== kind) {
      return false;
    }
    if (q && (String(l.leak || "") + " " + String(l.note || "")).toLowerCase().indexOf(q) < 0) {
      return false;
    }
    return true;
  });
  if (meta) {
    meta.textContent = rows.length + " of " + (close.money_leaks || []).length +
      " alerts";
  }
  if (!rows.length) {
    var p = document.createElement("p");
    p.className = "muted small";
    p.textContent = "No matching cost alerts.";
    box.appendChild(p);
    return;
  }
  rows.forEach(function (l) {
    var div = document.createElement("div");
    div.className = "leak";
    var t = document.createElement("p");
    t.className = "leak-title";
    t.textContent = (l.leak || "leak") + (l.amount_usd != null ? " · " + fmtUSD(l.amount_usd) : "");
    div.appendChild(t);
    var n = document.createElement("p");
    n.className = "leak-note";
    n.textContent = String(l.note || "");
    div.appendChild(n);
    var mrow = document.createElement("div");
    mrow.className = "reply-meta";
    var c = document.createElement("span");
    c.className = "cite";
    c.textContent = String(l.evidence || "[money_leaks]");
    mrow.appendChild(c);
    var b = document.createElement("button");
    b.className = "btn";
    b.type = "button";
    b.textContent = "⧉ Copy fix";
    b.addEventListener("click", function () {
      copyText("Fix " + (l.leak || "") + ": " + (l.note || "") + " " + (l.evidence || ""));
    });
    mrow.appendChild(b);
    div.appendChild(mrow);
    box.appendChild(div);
  });
}

/**
 * Render Listings tab.
 * @param {Object|null} close Close bundle.
 * cite:
 */
function renderListings(close) {
  var box = byId("listingFixes");
  var meta = byId("listingsMeta");
  if (!box) {
    return;
  }
  box.innerHTML = "";
  if (!close || !(close.listing_fixes || []).length) {
    if (meta) {
      meta.textContent = "No fixes yet. [index.html:listings-meta]";
    }
    box.textContent = "No listing suggestions in these files.";
    if (meta) meta.textContent = "";
    return;
  }
  var q = (state.filters.qListings || "").toLowerCase();
  var rows = (close.listing_fixes || []).filter(function (f) {
    if (!q) {
      return true;
    }
    return (String(f.fix || "") + " " + String(f.title || "")).toLowerCase().indexOf(q) >= 0;
  });
  if (meta) {
    meta.textContent = rows.length + " of " + (close.listing_fixes || []).length +
      " suggestions";
  }
  rows.forEach(function (f) {
    var div = document.createElement("div");
    div.className = "fix";
    var t = document.createElement("p");
    t.className = "fix-title";
    t.textContent = "[" + (f.fix || "FIX") + "] " + trunc(f.title || "", 140);
    div.appendChild(t);
    var mrow = document.createElement("div");
    mrow.className = "reply-meta";
    var c = document.createElement("span");
    c.className = "cite";
    c.textContent = String(f.evidence || "[listing]");
    mrow.appendChild(c);
    var b = document.createElement("button");
    b.className = "btn";
    b.type = "button";
    b.textContent = "⧉ Copy";
    b.addEventListener("click", function () {
      copyText("Listing fix [" + (f.fix || "") + "] " + (f.title || "") + " " + (f.evidence || ""));
    });
    mrow.appendChild(b);
    div.appendChild(mrow);
    box.appendChild(div);
  });
}

/**
 * Render Files tab (ingest report + raw JSON + drop log).
 * @param {Object|null} close Close bundle.
 * cite:
 */
function renderFiles(close) {
  var pre = byId("ingestReport");
  var raw = byId("rawJSON");
  if (pre) {
    if (!close || !close.ingest_report) {
      pre.textContent = '{ "status": "no close yet — press Demo close", "hint": "POST /api/v1/seller/close {\\"demo\\": true}", "cite": "[index.html:ingest-empty]" }';
    } else {
      pre.textContent = safeStringify(close.ingest_report);
    }
  }
  if (raw) {
    if (!close) {
      raw.textContent = '{ "hint": "run demo — full close.json appears here", "cite": "[index.html:raw-empty]" }';
    } else {
      raw.textContent = safeStringify(close);
    }
  }
  renderFileList();
}

/**
 * Render browser-side drop log (Files tab).
 * cite:
 */
function renderFileList() {
  var ul = byId("fileList");
  if (!ul) {
    return;
  }
  ul.innerHTML = "";
  if (!state.files.length) {
    var li = document.createElement("li");
    var s1 = document.createElement("span");
    s1.textContent = "No files dropped yet";
    li.appendChild(s1);
    var c = document.createElement("span");
    c.className = "cite";
    c.textContent = "[index.html:files-empty]";
    li.appendChild(c);
    ul.appendChild(li);
    return;
  }
  state.files.slice(0, 20).forEach(function (f) {
    var li2 = document.createElement("li");
    var a = document.createElement("span");
    a.textContent = String(f.name || "?") + (f.size ? " (" + f.size + "B)" : "");
    li2.appendChild(a);
    var cc = document.createElement("span");
    cc.className = "cite";
    cc.textContent = "[browser-drop] names only";
    li2.appendChild(cc);
    ul.appendChild(li2);
  });
}

/* --------------------------------------------------------------------- */
/* 10. Tabs (Today/Reorder+PO/Replies/Leaks/Listings/Files)              */
/* Keyboard: 1..6, arrows. Persisted to localStorage close_tab.         */
/* cite: [app.js:tabs]                                                 */
/* --------------------------------------------------------------------- */

/**
 * Switch visible tab (idempotent, ARIA-correct).
 * @param {string} name Tab name.
 * cite: [app.js:tabs]
 */
function switchTab(name) {
  if (TAB_ORDER.indexOf(name) < 0) {
    name = "today";
  }
  if (document.body.classList.contains("simple-view") && byId("tab-" + name).classList.contains("cfo-only")) name = "today";
  state.tab = name;
  try {
    localStorage.setItem(LS.tab, name);
  } catch (e) {
    /* ignore */
  }
  var tabs = $all('[role="tab"][data-tab]');
  for (var i = 0; i < tabs.length; i++) {
    var t = tabs[i];
    var on = t.getAttribute("data-tab") === name;
    t.setAttribute("aria-selected", on ? "true" : "false");
    if (on) {
      t.removeAttribute("tabindex");
    } else {
      t.setAttribute("tabindex", "-1");
    }
  }
  var panels = $all('[role="tabpanel"][data-panel]');
  for (var j = 0; j < panels.length; j++) {
    var p = panels[j];
    if (p.getAttribute("data-panel") === name) {
      p.classList.remove("hidden");
    } else {
      p.classList.add("hidden");
    }
  }
  // Focus search of new tab on "/" — nothing else to do here.
}

/**
 * Wire tab buttons (click + arrow keys).
 * cite: [app.js:tabs]
 */
function initTabs() {
  var tabs = $all('[role="tab"][data-tab]');
  tabs.forEach(function (btn) {
    btn.addEventListener("click", function () {
      switchTab(btn.getAttribute("data-tab") || "today");
    });
    btn.addEventListener("keydown", function (e) {
      var available = tabs.filter(function (t) { return !t.classList.contains("cfo-only") || !document.body.classList.contains("simple-view"); });
      var i = available.indexOf(btn);
      var j = {ArrowRight:i+1, ArrowLeft:i-1, Home:0, End:available.length-1}[e.key];
      if (j == null) return;
      e.preventDefault();
      var next = available[(j+available.length)%available.length];
      switchTab(next.dataset.tab);
      next.focus();
    });
  });
  // Restore saved tab (?tab= wins).
  var initial = "today";
  try {
    var q = new URLSearchParams(window.location.search).get("tab");
    if (q && TAB_ORDER.indexOf(q) >= 0) {
      initial = q;
    } else {
      var saved = localStorage.getItem(LS.tab);
      if (saved && TAB_ORDER.indexOf(saved) >= 0) {
        initial = saved;
      }
    }
  } catch (e) {
    /* ignore */
  }
  switchTab(initial);
}

/* --------------------------------------------------------------------- */
/* 11. Filters / search / sort wiring                                    */
/* cite: [app.js:filters]                                              */
/* --------------------------------------------------------------------- */

/**
 * Bind value with optional debounce re-render.
 * @param {string} id Element id.
 * @param {string} key state.filters key.
 * @param {Function} rerender Which renderer to call.
 * @param {boolean} deb Debounce?
 * cite: [app.js:filters]
 */
function bindFilter(id, key, rerender, deb) {
  var el = byId(id);
  if (!el) {
    return;
  }
  function apply() {
    state.filters[key] = String(el.value == null ? "" : el.value);
    rerender(state.close);
  }
  el.addEventListener("input", deb ? debounce(apply, 160) : apply);
  el.addEventListener("change", apply);
}

/**
 * Wire table header click-to-sort (reorder).
 * cite: [app.js:filters]
 */
function initSortHeaders() {
  $all("#restockTable [data-sort]").forEach(function (button) {
    button.onclick = function () {
      if (button.disabled) return;
      var select = byId("sortReorder");
      select.value = button.dataset.sort;
      select.dispatchEvent(new Event("change"));
    };
  });
}

/**
 * Init all search/filter/sort controls.
 * cite: [app.js:filters]
 */
function initFilters() {
  bindFilter("searchToday", "qToday", renderToday, true);
  bindFilter("searchReorder", "qReorder", renderReorder, true);
  bindFilter("searchReplies", "qReplies", renderReplies, true);
  bindFilter("searchLeaks", "qLeaks", renderLeaks, true);
  bindFilter("searchListings", "qListings", renderListings, true);
  bindFilter("filterUrgency", "urgency", renderReorder, false);
  bindFilter("sortReorder", "sortReorder", renderReorder, false);
  bindFilter("filterHandled", "handled", renderReplies, false);
  bindFilter("filterPriority", "priority", renderReplies, false);
  bindFilter("filterChannel", "channel", renderReplies, false);
  bindFilter("filterLeak", "leak", renderLeaks, false);
  initSortHeaders();
}

/* --------------------------------------------------------------------- */
/* 12. Controls: shop/seed/api/demo/csv/copy/theme/print                */
/* cite: [app.js:controls]                                             */
/* --------------------------------------------------------------------- */

/**
 * Wire header + control buttons.
 * cite: [app.js:controls]
 */
function initControls() {
  try {
    byId("seedInput").value = new URLSearchParams(location.search).get("seed") || "42";
    byId("localeInput").value = localStorage.getItem(LS.locale) || "en";
  } catch (_) {}
  byId("apiInput").addEventListener("input", reviewSelection);
  byId("btnDemo").onclick = loadDemo;
  byId("buildReport").onclick = function () { uploadCloseFiles(); };
  byId("cancelFiles").onclick = function () {
    clearSelection();
    hideError();
    byId("dropzone").focus();
  };
  byId("btnCSV").onclick = downloadCSV;
  byId("btnPrintTop").onclick = function () { window.print(); };
  byId("btnClearCache").onclick = function () {
    if (!confirm("Remove this report, draft edits and the last saved report from this browser? Original files and downloads stay on your device.")) return;
    clearCache();
    location.replace(location.pathname);
  };
  byId("btnCopyPO2").onclick = function () { copyText(byId("poPre").value); };
  byId("btnCopyAllReplies").onclick = copyAllReplies;
  byId("btnCopyReorderCSV").onclick = copyReorderCSV;
  byId("btnCopyJSON").onclick = function () { copyEl("rawJSON"); };
  byId("btnDownloadJSON").onclick = function () { saveTextFile("close.json", safeStringify(state.close), "application/json"); };
  byId("btnDownloadPO").onclick = function () { saveTextFile("quote-request.txt", byId("poPre").value, "text/plain"); };
  byId("btnTheme").onclick = cycleTheme;
  byId("btnTheme").setAttribute("aria-label",
    document.documentElement.getAttribute("data-theme") === "dark" ? "Switch to light mode" : "Switch to dark mode");
}

/**
 * Copy the visible, unhandled drafts without private source notes.
 * cite: [app.js:copy]
 */
function copyAllReplies() {
  if (!state.close || !(state.close.reply_queue || []).length) {
    toast("No replies to copy.");
    return Promise.resolve(false);
  }
  var text = filteredReplies(state.close.reply_queue || []).filter(function (r) { return !handledReplies.has(r); }).map(replyText).filter(function (t) { return t.trim(); }).join("\n\n---\n\n");
  if (!text) return toast("No visible drafts to copy.");
  return copyText(text);
}

/**
 * Copy filtered reorder rows as CSV.
 * cite: [app.js:copy]
 */
function copyReorderCSV() {
  if (!state.close) {
    toast("No restock items to copy.");
    return Promise.resolve(false);
  }
  var rows = filteredReorder(state.close.reorder_sheet || []);
  var lines = ["product,on_hand,sold_7d,days_left,reorder_qty_14d,supplier,urgency,citation"];
  rows.forEach(function (r) {
    lines.push([r.product, r.on_hand, r.sold_7d, r.days_left, r.reorder_qty, supplierNameFor(r), r.urgency, r.citation].map(reportCSVCell).join(","));
  });
  return copyText(lines.join("\n"));
}

/* --------------------------------------------------------------------- */
/* 13. Dropzone (folder-drop + demo button)                              */
/* Browsers cannot upload server paths — drops log names + show hint.   */
/* cite: [app.js:dropzone]                                             */
/* --------------------------------------------------------------------- */

/**
 * Wire folder dropzone (drag/drop + click + file input).
 * cite: [app.js:dropzone]
 */
function initDropzone() {
  var dz = byId("startClose");
  var fi = byId("fileInput");
  dz.ondragover = function (e) { e.preventDefault(); dz.classList.add("drag"); };
  dz.ondragleave = function () { dz.classList.remove("drag"); };
  dz.ondrop = function (e) {
    e.preventDefault();
    dz.classList.remove("drag");
    loadFolderHint(e.dataTransfer.files);
  };
  byId("dropzone").onclick = function () { fi.click(); };
  fi.onchange = function () { loadFolderHint(fi.files); fi.value = ""; };
}

/* --------------------------------------------------------------------- */
/* 14. Theme (dark-friendly)                                             */
/* cite: [app.js:theme]                                                */
/* --------------------------------------------------------------------- */

/**
 * Apply theme (auto|light|dark).
 * @param {string} t Theme.
 * cite: [app.js:theme]
 */
function applyTheme(t) {
  var root = document.documentElement;
  if (t !== "light" && t !== "dark") {
    t = "auto";
  }
  if (t === "auto") {
    t = "light";
  }
  root.setAttribute("data-theme", t);
  try {
    localStorage.setItem(LS.theme, t);
  } catch (e) {
    /* ignore */
  }
}

/**
 * Cycle theme auto → light → dark → auto.
 * cite: [app.js:theme]
 */
function cycleTheme() {
  var cur = "auto";
  try {
    cur = localStorage.getItem(LS.theme) || document.documentElement.getAttribute("data-theme") || "auto";
  } catch (e) {
    cur = "auto";
  }
  var nx = cur === "dark" ? "light" : "dark";
  applyTheme(nx);
  toast("Theme: " + nx + ".");
}

/**
 * Init theme from storage.
 * cite: [app.js:theme]
 */
function initTheme() {
  var t = "auto";
  try {
    t = localStorage.getItem(LS.theme) || localStorage.getItem("close_theme") || "light";
  } catch (e) {
    t = "light";
  }
  applyTheme(t);
}

/* --------------------------------------------------------------------- */
/* 15. Keyboard shortcuts                                                */
/*   1..9 tabs · d demo · c csv · p print · / search · Esc blur         */
/* cite: [app.js:keyboard]                                             */
/* --------------------------------------------------------------------- */

/**
 * Focus search box of current tab.
 * cite: [app.js:keyboard]
 */
function focusSearch() {
  var map = {
    today: "searchToday",
    reorder: "searchReorder",
    replies: "searchReplies",
    leaks: "searchLeaks",
    listings: "searchListings",
    files: "searchListings",
  };
  var id = map[state.tab] || "searchToday";
  var el = byId(id);
  if (!el && (state.tab === "files" || state.tab === "sku" || state.tab === "simulate" || state.tab === "proof")) {
    switchTab("reorder");
    el = byId("searchReorder");
  }
  if (el) {
    el.focus();
    try {
      el.select();
    } catch (e) {
      /* ignore */
    }
  }
}

/**
 * Init global keyboard shortcuts (ignored when typing).
 * cite: [app.js:keyboard]
 */
function initKeyboard() {
  document.addEventListener("keydown", function (e) {
    var tag = "";
    try {
      tag = String((e.target && e.target.tagName) || "").toLowerCase();
    } catch (err) {
      tag = "";
    }
    var typing = tag === "input" || tag === "textarea" || tag === "select" || (e.target && e.target.isContentEditable);
    if (e.key === "Escape") {
      var tst = byId("toast");
      if (tst) {
        tst.classList.add("hidden");
      }
      if (document.activeElement && document.activeElement.blur) {
        document.activeElement.blur();
      }
      return;
    }
    if (typing || e.isComposing || e.metaKey || e.ctrlKey || e.altKey) {
      return;
    }
    var k = String(e.key || "");
    if (!state.close && k.toLowerCase() !== "d") return;
    if (k >= "1" && k <= "9") {
      var idx = parseInt(k, 10) - 1;
      if (TAB_ORDER[idx]) {
        e.preventDefault();
        switchTab(TAB_ORDER[idx]);
      }
    } else if (k === "d" || k === "D") {
      e.preventDefault();
      loadDemo();
    } else if (k === "c" || k === "C") {
      e.preventDefault();
      downloadCSV();
    } else if (k === "p" || k === "P") {
      e.preventDefault();
      window.print();
    } else if (k === "/") {
      e.preventDefault();
      focusSearch();
    }
  });
}

/* --------------------------------------------------------------------- */
/* 15b. Verifiable Close OS v2 — Trust Bar, SKU P&L, What-If & VCP Proof */
/* cite: [app.js:v2]                                                   */
/* --------------------------------------------------------------------- */

/**
 * Render top ribbon: Operating Health Score, VCP Merkle status, Payout recon, Top Playbook.
 * cite: [app.js:v2-trust]
 */
function renderV2TrustBar(close) {
  var hb = byId("healthBadge");
  var vb = byId("vcpBadge");
  var rb = byId("reconBadge");
  var pb = byId("topPlayBadge");
  if (!close) {
    if (hb) { hb.textContent = "Health: —/100"; hb.className = "pill-brand"; }
    if (vb) { vb.textContent = "VCP Proof: idle"; vb.className = "pill-ok"; }
    if (rb) { rb.textContent = "Payouts: —"; }
    if (pb) { pb.textContent = "Top lever: run close"; }
    return;
  }
  var hs = close.health_score || {};
  if (hb) {
    var sc = hs.score != null ? hs.score : "—";
    var gr = hs.grade ? (" (" + hs.grade + ")") : "";
    hb.textContent = "Health: " + sc + "/100" + gr;
    hb.className = (typeof hs.score === "number" && hs.score >= 75) ? "pill-ok"
      : (typeof hs.score === "number" && hs.score >= 55) ? "pill-warn" : "pill-danger";
  }
  var pr = close.proof || {};
  if (vb) {
    var dig = pr.close_digest ? String(pr.close_digest).slice(0, 12) + "…" : "ready";
    vb.textContent = "🔐 VCP " + (pr.vcp_version || "v1") + " · " + dig;
    vb.className = "pill-ok";
  }
  var rec = close.payout_reconciliation || null;
  if (rb) {
    if (rec && rec.payouts_checked > 0) {
      var st = rec.status === "CLEAN" ? "reconciled ✓" : ("Δ " + fmtUSD(rec.unmatched_exposure_usd || rec.fee_delta_usd || 0));
      rb.textContent = "Payouts: " + st + " (" + (rec.matched_count || 0) + "/" + (rec.orders_checked || 0) + ")";
    } else {
      rb.textContent = "No separate payout check";
    }
  }
  var plays = (close.profit_playbooks && close.profit_playbooks.plays) || [];
  if (pb) {
    if (plays.length) {
      var top = plays[0];
      pb.textContent = "Top lever: " + trunc(top.title || "optimize", 38) + " (+" + fmtUSD(top.period_upside_usd) + ")";
    } else {
      pb.textContent = "No suggestions";
    }
  }
}

/**
 * Quadrant badge pill HTML for SKU P&L table.
 * cite: [app.js:v2-sku]
 */
function quadrantBadge(q) {
  var s = String(q || "HEALTHY");
  if (s === "STAR") { return '<span class="pill-ok">★ STAR</span>'; }
  if (s === "STOCKOUT_EMERGENCY") { return '<span class="pill-danger">⚠ STOCKOUT</span>'; }
  if (s === "MARGIN_BLEEDER") { return '<span class="pill-warn">↘ BLEEDER</span>'; }
  if (s === "DEAD_STOCK") { return '<span class="pill-warn">❄ DEAD STOCK</span>'; }
  return '<span class="pill-brand">' + esc(s) + "</span>";
}

/**
 * Render per-SKU Unit Economics P&L table and Payout Reconciliation summary.
 * cite: [app.js:v2-sku]
 */
function renderSkuPnl(close) {
  var body = byId("skuPnlBody");
  var meta = byId("skuSummaryMeta");
  var recon = byId("reconSummary");
  if (!body) {
    return;
  }
  if (!close || !(close.sku_pnl || []).length) {
    body.innerHTML = '<tr><td colspan="10" class="muted">No SKU P&amp;L yet. Run demo or drop files.</td></tr>';
    if (meta) { meta.textContent = "Run a close to compute SKU P&L. [index.html:sku]"; }
    if (recon) { recon.textContent = "Single-stream orders."; }
    return;
  }
  var rows = close.sku_pnl || [];
  var sum = close.sku_summary || {};
  var cSrc = sum.cogs_sources || {};
  var invBacked = (cSrc.invoice_today || 0) + (cSrc.cost_memory || 0);
  if (meta) {
    meta.textContent = rows.length + " SKU(s) · working capital tied up: " +
      fmtUSD(sum.working_capital_tied_usd || 0) + " · invoice/memory COGS SKUs: " +
      invBacked + " · stars: " + (sum.star_count != null ? sum.star_count : "—") +
      " · bleeders: " + (sum.bleeder_count != null ? sum.bleeder_count : 0) +
      " [unit_economics.py:build_sku_pnl]";
  }
  var html = "";
  for (var i = 0; i < rows.length; i++) {
    var r = rows[i] || {};
    html += "<tr>" +
      "<td><strong>" + esc(r.product || "—") + "</strong></td>" +
      "<td>" + quadrantBadge(r.quadrant) + "</td>" +
      '<td class="num">' + esc(r.units_sold != null ? r.units_sold : "—") + "</td>" +
      '<td class="num">' + esc(fmtUSD(r.gmv)) + "</td>" +
      '<td class="num">' + esc(fmtUSD(r.cogs)) + ' <span class="tiny muted">(' + esc(r.cogs_source || "est") + ")</span></td>" +
      '<td class="num"><strong>' + esc(fmtUSD(r.true_profit)) + "</strong></td>" +
      '<td class="num">' + esc(fmtNum(r.margin_pct, 1)) + "%</td>" +
      '<td class="num">' + esc(r.gmroi != null ? fmtNum(r.gmroi, 2) + "×" : "—") + "</td>" +
      '<td class="num">' + esc(fmtUSD(r.working_capital_tied_usd)) + "</td>" +
      '<td><span class="cite">' + esc(r.citation || "") + "</span></td>" +
      "</tr>";
  }
  body.innerHTML = html;
  if (recon) {
    var rec = close.payout_reconciliation || null;
    if (rec && rec.payouts_checked > 0) {
      recon.innerHTML =
        "<strong>" + (rec.status === "CLEAN" ? "✅ Reconciled" : ("⚠ " + esc(rec.status || "DISCREPANCY"))) + "</strong> · " +
        "Order Total: " + esc(fmtUSD(rec.order_total_usd)) + " · Payout Total: " + esc(fmtUSD(rec.payout_total_usd)) +
        " · Matched: " + esc(rec.matched_count || 0) + "/" + esc(rec.orders_checked || 0) +
        " (" + esc(fmtNum(rec.reconciled_pct, 1)) + "%) · Unmatched exposure: " + esc(fmtUSD(rec.unmatched_exposure_usd)) +
        " · Fee Δ: " + esc(fmtUSD(rec.fee_delta_usd)) + ' <span class="cite">[omnichannel.py:reconcile_order_payouts]</span>';
    } else {
      recon.textContent = "Single-stream orders (drop Stripe/PayPal/Square payout CSVs alongside marketplace orders to enable automatic order-vs-payout reconciliation & double-count protection).";
    }
  }
}

/**
 * Download per-SKU P&L CSV directly from current state.close.
 * cite: [app.js:v2-sku]
 */
function downloadSkuCSV() {
  if (!state.close || !(state.close.sku_pnl || []).length) {
    toast("Run a close first to export sku_pnl.csv.");
    return;
  }
  function q(v) {
    var s = String(v == null ? "" : v);
    return /[",\n]/.test(s) ? '"' + s.replace(/"/g, '""') + '"' : s;
  }
  var cols = ["product", "quadrant", "units_sold", "gmv", "fees", "shipping", "cogs", "cogs_source", "true_profit", "margin_pct", "gmroi", "working_capital_tied_usd", "citation"];
  var lines = [cols.join(",")];
  (state.close.sku_pnl || []).forEach(function (r) {
    lines.push(cols.map(function (c) { return q(r[c]); }).join(","));
  });
  saveTextFile("sku_pnl.csv", lines.join("\n") + "\n", "text/csv");
  toast("Downloaded sku_pnl.csv ✓");
}

/**
 * Render What-If Simulator baseline + Ranked Profit Recovery Playbooks.
 * cite: [app.js:v2-sim]
 */
function renderSimulator(close) {
  var playsEl = byId("playbooksList");
  if (!close) {
    setKPI("simProjProfit", "—");
    setKPI("simProjMargin", "—");
    setKPI("simAnnualDelta", "—");
    setKPI("simRescued", "—");
    if (playsEl) { playsEl.textContent = "Run a close to generate deterministic profit playbooks."; }
    return;
  }
  var k = close.kpis || {};
  setKPI("simProjProfit", fmtUSD(k.true_profit));
  setKPI("simProfitDelta", "Δ $0.00 (baseline)");
  setKPI("simProjMargin", fmtNum(k.margin_pct, 1) + "%");
  setKPI("simMarginDelta", "Δ 0.0 pts");
  setKPI("simAnnualDelta", "$0.00/yr");
  setKPI("simRescued", fmtUSD((Number(k.money_at_risk_usd) || 0) * 0.7));

  var rp = close.reorder_plan || {};
  var rsEl = byId("simReorderSummary");
  if (rsEl && rp && rp.total_needed_usd != null) {
    rsEl.textContent = "Full 14-day reorder requires " + fmtUSD(rp.total_needed_usd) +
      ", protecting " + fmtUSD(rp.protected_profit_usd) + " gross profit (" +
      fmtNum(rp.blended_roi_multiple, 2) + "× ROI). Enter a cash budget above to run ROI-per-dollar allocation.";
  }
  if (playsEl) {
    var plays = (close.profit_playbooks && close.profit_playbooks.plays) || [];
    if (!plays.length) {
      playsEl.textContent = "No high-priority profit leaks detected today.";
    } else {
      var ul = document.createElement("ol");
      ul.style.margin = "0";
      ul.style.paddingLeft = "1.2rem";
      plays.forEach(function (p) {
        var li = document.createElement("li");
        li.style.marginBottom = "0.45rem";
        li.innerHTML = "<strong>" + esc(p.title || "Action") + "</strong> — " +
          '<span class="pill-ok">+' + esc(fmtUSD(p.period_upside_usd)) + "/period</span> " +
          '<span class="tiny muted">(' + esc(p.effort || "") + ")</span> " +
          '<span class="cite">' + esc(p.evidence || "") + "</span>";
        ul.appendChild(li);
      });
      playsEl.innerHTML = "";
      playsEl.appendChild(ul);
    }
  }
}

/**
 * Run What-If simulation via POST /api/v1/seller/simulate (with instant client-side fallback).
 * cite: [app.js:v2-sim]
 */
function runWhatIfSimulation() {
  if (!state.close) {
    toast("Run a close first to simulate.");
    return Promise.resolve(null);
  }
  var pricePct = Number((byId("simPrice") && byId("simPrice").value) || 0);
  var cogsPct = Number((byId("simCogs") && byId("simCogs").value) || 0);
  var shiftPct = Number((byId("simShift") && byId("simShift").value) || 0);
  var shipPct = Number((byId("simShip") && byId("simShip").value) || 0);
  var budgetRaw = (byId("simBudget") && byId("simBudget").value) || "";
  var budget = budgetRaw !== "" && isFinite(Number(budgetRaw)) ? Number(budgetRaw) : null;

  function applySim(sim) {
    var proj = sim.projected || {};
    var del = sim.deltas || {};
    var sign = function (n) { return (Number(n) >= 0 ? "+" : "") + fmtUSD(n); };
    setKPI("simProjProfit", fmtUSD(proj.true_profit));
    setKPI("simProfitDelta", "Δ " + sign(del.profit_delta_usd) + " (vol ×" + fmtNum(proj.volume_factor, 2) + ")");
    setKPI("simProjMargin", fmtNum(proj.margin_pct, 1) + "%");
    setKPI("simMarginDelta", "Δ " + (Number(del.margin_delta_pts) >= 0 ? "+" : "") + fmtNum(del.margin_delta_pts, 1) + " pts");
    setKPI("simAnnualDelta", sign(del.annualized_profit_delta_usd) + "/yr");
    setKPI("simRescued", fmtUSD(del.rescued_risk_usd));
    var rsEl = byId("simReorderSummary");
    var rp = sim.reorder_plan || {};
    if (rsEl && rp && rp.total_needed_usd != null) {
      if (rp.budget_constrained) {
        var defCount = (rp.deferred || []).length;
        rsEl.innerHTML = "<strong>Budget " + esc(fmtUSD(rp.cash_budget_usd)) + "</strong> → Allocated " +
          esc(fmtUSD(rp.allocated_usd)) + " of " + esc(fmtUSD(rp.total_needed_usd)) +
          " needed · Protects <strong>" + esc(fmtUSD(rp.protected_profit_usd)) + "</strong> profit (" +
          esc(fmtNum(rp.blended_roi_multiple, 2)) + "× ROI) · Cash left: " + esc(fmtUSD(rp.cash_remaining_usd)) +
          (defCount ? " · Deferred " + defCount + " SKU(s) (" + esc(fmtUSD(rp.unfunded_gap_usd)) + " gap)" : " · Fully funded ✓");
      } else {
        rsEl.textContent = "Unconstrained: Full reorder needs " + fmtUSD(rp.total_needed_usd) +
          ", protecting " + fmtUSD(rp.protected_profit_usd) + " profit (" + fmtNum(rp.blended_roi_multiple, 2) + "× ROI).";
      }
    }
  }

  var payload = {
    close: state.close,
    price_change_pct: pricePct,
    cogs_reduction_pct: cogsPct,
    channel_shift_to_direct_pct: shiftPct,
    shipping_recovery_pct: shipPct,
    cash_budget_usd: budget,
  };
  return apiPostJSON(API_SIMULATE, payload, 15000).then(function (sim) {
    applySim(sim);
    toast("Simulation updated ✓");
    return sim;
  }).catch(function () {
    // Pure deterministic offline fallback matching unit_economics.simulate_what_if
    var k = state.close.kpis || {};
    var baseGmv = Number(k.gmv) || 0;
    var baseFees = Number(k.fees) || 0;
    var baseShip = Number(k.shipping) || 0;
    var baseCogs = Number(k.cogs) || 0;
    var baseProfit = Number(k.true_profit) || 0;
    var baseMargin = Number(k.margin_pct) || 0;
    var vol = Math.max(0.25, 1 + (-0.5) * (pricePct / 100));
    var projGmv = baseGmv * (1 + pricePct / 100) * vol;
    var effFeeRate = baseGmv > 0 ? baseFees / baseGmv : 0;
    var feeSave = Math.max(0, baseFees - baseGmv * 0.029) * (shiftPct / 100) * vol;
    var projFees = Math.max(0, projGmv * effFeeRate - feeSave);
    var projShip = Math.max(0, baseShip * vol * (1 - shipPct / 100));
    var projCogs = Math.max(0, baseCogs * vol * (1 - cogsPct / 100));
    var projProfit = projGmv - projFees - projShip - projCogs;
    var projMargin = projGmv > 0 ? (projProfit / projGmv) * 100 : 0;
    var delta = projProfit - baseProfit;
    applySim({
      projected: { true_profit: projProfit, margin_pct: projMargin, volume_factor: vol },
      deltas: {
        profit_delta_usd: delta,
        annualized_profit_delta_usd: delta * (365 / 7),
        margin_delta_pts: projMargin - baseMargin,
        rescued_risk_usd: (Number(k.money_at_risk_usd) || 0) * 0.7,
      },
      reorder_plan: state.close.reorder_plan || {},
    });
    toast("Simulated offline ✓");
    return null;
  });
}

/**
 * Render VCP Proof receipt metadata table.
 * cite: [app.js:v2-proof]
 */
function renderProofPanel(close) {
  var body = byId("proofMetaBody");
  if (!body) {
    renderCpaExportReady(close);
    return;
  }
  if (!close || !close.proof) {
    body.innerHTML = '<tr><td class="muted">Run a close to generate a VCP v1 proof receipt.</td></tr>';
    renderCpaExportReady(close);
    return;
  }
  var p = close.proof || {};
  var rows = [
    ["Protocol", (p.vcp_version || "vcp-1.0") + " · " + (p.algorithm || "SHA-256-Merkle-RFC6962")],
    ["close_digest", p.close_digest || "—"],
    ["evidence_root", p.evidence_root || "—"],
    ["inputs_root", p.inputs_root || "—"],
    ["chain_prev", p.chain_prev || "GENESIS"],
    ["chain_hash", p.chain_hash || "—"],
    ["Evidence claims", String(p.claim_count != null ? p.claim_count : "—") + " cited claims · " + String(p.input_files_count != null ? p.input_files_count : 0) + " input files"],
    ["LLM arithmetic", "false (100% deterministic Python math)"],
  ];
  body.innerHTML = rows.map(function (r) {
    return "<tr><th style=\"width:170px\">" + esc(r[0]) + '</th><td class="mono" style="word-break:break-all">' + esc(r[1]) + "</td></tr>";
  }).join("");
  renderCpaExportReady(close);
}

/**
 * Verify current close against its VCP full_proof via POST /api/v1/seller/verify.
 * cite: [app.js:v2-verify]
 */
function verifyCurrentClose() {
  var box = byId("verifyResultBody");
  if (!state.close) {
    toast("Run a close first to verify.");
    return Promise.resolve(null);
  }
  var proof = state.close.full_proof || state.close.proof;
  if (!proof) {
    toast("No VCP proof attached to this close.");
    return Promise.resolve(null);
  }
  if (box) { box.textContent = "⏳ Verifying Merkle roots, close_digest & chain_hash…"; }
  return apiPostJSON(API_VERIFY, { close: state.close, proof: proof }, 15000).then(function (res) {
    var ok = !!(res && res.verified);
    var vb = byId("vcpBadge");
    if (vb) {
      vb.textContent = ok ? "🔐 VCP VERIFIED ✓" : "⚠ VCP FAILED";
      vb.className = ok ? "pill-ok" : "pill-danger";
    }
    if (box) {
      var checks = res.checks || [];
      var badges = "";
      if (Array.isArray(checks)) {
        badges = checks.map(function (c) {
          var cls = c.ok ? "pill-ok" : "pill-danger";
          return '<span class="' + cls + '" style="margin-right:0.35rem;margin-bottom:0.25rem;display:inline-block" title="' +
            esc(c.detail || "") + '">' + esc(c.name) + ": " + (c.ok ? "PASS" : "FAIL") + "</span>";
        }).join("");
      } else {
        badges = Object.keys(checks).map(function (k) {
          var v = checks[k];
          var cls = (v === true) ? "pill-ok" : (v === false ? "pill-danger" : "pill-brand");
          return '<span class="' + cls + '" style="margin-right:0.35rem;margin-bottom:0.25rem;display:inline-block">' +
            esc(k) + ": " + esc(String(v)) + "</span>";
        }).join("");
      }
      box.innerHTML = "<strong>" + (ok ? "Report matches its proof" : "❌ VERIFICATION FAILED") +
        "</strong>" + (res.summary ? ' <span class="tiny muted">— ' + esc(res.summary) + "</span>" : "") +
        '<div style="margin-top:0.4rem">' + badges + "</div>" +
        (res.tampered && res.tampered.length ? '<div class="tiny" style="margin-top:0.35rem">Tampered: ' + esc(res.tampered.join(", ")) + "</div>" : "");
    }
    toast(ok ? "Report matches its proof" : "VCP verification failed!");
    return res;
  }).catch(function (e) {
    if (box) { box.textContent = "Server verify unavailable (" + ((e && e.message) || e) + "). Export proof.json and verify 100% offline in the Accountant PWA."; }
    toast("Offline: download proof.json to verify in Accountant PWA.");
    return null;
  });
}

/**
 * Download proof.json for independent verification in CLI or Accountant PWA.
 * cite: [app.js:v2-proof]
 */
function downloadProofJSON() {
  if (!state.close) {
    toast("Run a close first to download proof.json.");
    return;
  }
  var proof = state.close.full_proof || state.close.proof;
  if (!proof) {
    toast("No VCP proof available.");
    return;
  }
  saveTextFile("proof.json", safeStringify(proof), "application/json");
  toast("Downloaded proof.json ✓");
}

/**
 * Fetch longitudinal close chain history and render zero-dependency SVG profit sparkline.
 * cite: [app.js:v2-history]
 */
function loadShopHistory() {
  var sumEl = byId("historySummary");
  var sparkEl = byId("historySparkline");
  var shop = (state.close && state.close.shop) || getShop();
  if (sumEl) { sumEl.textContent = "⏳ Loading close history for " + shop + "…"; }
  var url = apiURL(API_HISTORY, { shop: shop, limit: 30 });
  return fetch(url, { method: "GET" }).then(function (r) {
    if (!r.ok) { throw new Error("HTTP " + r.status); }
    return r.json();
  }).then(function (hist) {
    var total = hist.total_closes || 0;
    var streak = hist.streak || {};
    var chain = hist.chain || {};
    var mt = hist.margin_trend || {};
    var series = hist.series || [];
    if (sumEl) {
      sumEl.innerHTML = "Shop <strong>" + esc(hist.shop || shop) + "</strong> · " +
        total + " persisted close(s) · Chain: " +
        (chain.verified ? '<span class="pill-ok">UNBROKEN ✓</span>' : '<span class="pill-danger">BROKEN</span>') +
        " · Clean-close streak ($0 risk): <strong>" + esc(streak.zero_risk_current || 0) + "d</strong> (best " + esc(streak.zero_risk_best || 0) + "d)" +
        " · Margin trend: <strong>" + esc(mt.direction || "baseline") + "</strong>";
    }
    if (sparkEl) {
      if (series.length < 2) {
        sparkEl.innerHTML = '<span class="tiny muted">Run <code>omni-one close --remember</code> across 2+ days to plot longitudinal profit trend.</span>';
      } else {
        var vals = series.map(function (s) { return Number(s.true_profit) || 0; });
        var mn = Math.min.apply(null, vals);
        var mx = Math.max.apply(null, vals);
        var span = Math.max(mx - mn, 1);
        var w = 360;
        var h = 58;
        var pts = vals.map(function (v, idx) {
          var x = Math.round((idx / (vals.length - 1)) * (w - 16) + 8);
          var y = Math.round(h - 8 - ((v - mn) / span) * (h - 16));
          return x + "," + y;
        }).join(" ");
        sparkEl.innerHTML =
          '<svg width="100%" height="62" viewBox="0 0 ' + w + " " + h + '" role="img" aria-label="True profit trend">' +
          '<polyline fill="none" stroke="var(--brand)" stroke-width="2.2" points="' + pts + '"/>' +
          "</svg>";
      }
    }
    return hist;
  }).catch(function (e) {
    if (sumEl) { sumEl.textContent = "History unavailable (" + ((e && e.message) || e) + "). Run with local API server to view persisted closes."; }
    return null;
  });
}

/* --------------------------------------------------------------------- */
/* 15b. v2.1 Simple/CFO View, Safe-to-Spend Tax Vault & Disclosure Cert  */
/* cite: [app.js:v21-adoption]                                           */
/* --------------------------------------------------------------------- */

/**
 * Read saved tax reserve percentage (0..50, default 25).
 * cite: [app.js:safe-to-spend]
 */
function getTaxVaultPct() {
  var inp = byId("taxVaultPct");
  if (inp && inp.value !== "" && isFinite(Number(inp.value))) {
    return Math.max(0, Math.min(50, Number(inp.value)));
  }
  try {
    var saved = localStorage.getItem(LS.taxPct);
    if (saved !== null && saved !== "" && isFinite(Number(saved))) {
      return Math.max(0, Math.min(50, Number(saved)));
    }
  } catch (e) { /* ignore */ }
  return 25;
}

/**
 * Compute deterministic Safe-to-Spend cash walk client-side (zero API roundtrip).
 * True Profit - Tax Vault (%) - Urgent Restock = Safe to Spend Today.
 * @param {Object|null} close Close bundle.
 * @param {number} [taxPct] Tax reserve percent (default 25).
 * @returns {Object}
 * cite: [app.js:safe-to-spend]
 */
function computeSafeToSpend(close, taxPct, otherBills) {
  var pct = isFinite(Number(taxPct)) ? Math.max(0, Math.min(50, Number(taxPct))) : getTaxVaultPct();
  var k = (close && close.kpis) || {};
  var profit = Number(k.true_profit);
  if (!isFinite(profit)) {
    profit = 0;
  }
  var taxReserve = Math.round(Math.max(0, _ledgerToCents(profit)) * Math.round(pct * 100) / 10000) / 100;
  var restock = 0;
  var rp = (close && close.reorder_plan) || null;
  if (rp && isFinite(Number(rp.total_needed_usd))) {
    restock = Math.max(0, Number(rp.total_needed_usd));
  } else if (close && Array.isArray(close.reorder_sheet)) {
    // Fallback when reorder_plan is absent: estimate urgent lines via SKU unit COGS or 30% AOV
    var skuMap = {};
    (close.sku_pnl || []).forEach(function (s) {
      if (s && s.product && isFinite(Number(s.unit_cogs))) {
        skuMap[String(s.product).toLowerCase()] = Number(s.unit_cogs);
      }
    });
    var fallbackUnit = Math.max(1, (Number(k.aov) || 0) * 0.30);
    close.reorder_sheet.forEach(function (row) {
      if (row && row.urgency === "ORDER TODAY") {
        var qty = Math.max(0, Number(row.reorder_qty) || 0);
        var uc = skuMap[String(row.product || "").toLowerCase()];
        restock += qty * (isFinite(uc) ? uc : fallbackUnit);
      }
    });
    restock = Math.round(restock * 100) / 100;
  }
  var bills = Math.max(0, _ledgerToCents(otherBills));
  var safe = (_ledgerToCents(profit) - _ledgerToCents(taxReserve) - _ledgerToCents(restock) - bills) / 100;
  return {
    true_profit: Math.round(profit * 100) / 100,
    tax_pct: pct,
    tax_vault: taxReserve,
    urgent_restock: _ledgerToCents(restock) / 100,
    other_bills: bills / 100,
    safe_to_spend: safe,
  };
}

/**
 * Render Safe-to-Spend Cash & Tax Vault summary strip in Today panel.
 * cite: [app.js:safe-to-spend]
 */
function renderSafeToSpend(close) {
  var pEl = byId("vaultProfit");
  var tlEl = byId("vaultTaxLbl");
  var tEl = byId("vaultTax");
  var rEl = byId("vaultRestock");
  var sEl = byId("vaultSafe");
  var nEl = byId("vaultNote");
  var bTax = byId("vaultBarTax");
  var bRes = byId("vaultBarRestock");
  var bSafe = byId("vaultBarSafe");
  var pct = getTaxVaultPct();
  if (tlEl) { tlEl.textContent = "Tax set-aside (" + pct + "%)"; }
  if (!close || !close.kpis) {
    if (pEl) { pEl.textContent = "—"; }
    if (tEl) { tEl.textContent = "—"; }
    if (rEl) { rEl.textContent = "—"; }
    if (sEl) { sEl.textContent = "—"; }
    if (bTax) { bTax.style.width = "0%"; }
    if (bRes) { bRes.style.width = "0%"; }
    if (bSafe) { bSafe.style.width = "0%"; }
    return;
  }
  var billInput = byId("vaultBillsInput");
  var validTax = byId("taxVaultPct").validity.valid;
  if (!validTax || !billInput.validity.valid) {
    byId("vaultSafeLabel").textContent = "Amount left";
    sEl.parentNode.style.removeProperty("--balance-color");
    byId("vaultTaxLbl").textContent = "Tax set-aside";
    pEl.textContent = rEl.textContent = "—";
    tEl.textContent = byId("vaultBills").textContent = sEl.textContent = "—";
    nEl.textContent = !validTax ? "Enter a percentage from 0 to 50 with up to two decimals." : "Enter a bill amount from $0 to $999,999,999 with up to two decimals.";
    bSafe.parentNode.hidden = true;
    return;
  }
  var w = computeSafeToSpend(close, pct, billInput.value);
  pEl.textContent = fmtUSD(w.true_profit);
  tEl.textContent = "−" + fmtUSD(w.tax_vault);
  rEl.textContent = "−" + fmtUSD(w.urgent_restock);
  byId("vaultBills").textContent = "−" + fmtUSD(w.other_bills);
  var short = w.safe_to_spend < 0;
  byId("vaultSafeLabel").textContent = short ? "Shortfall" : "Amount left";
  sEl.textContent = fmtUSD(Math.abs(w.safe_to_spend));
  sEl.parentNode.style.setProperty("--balance-color", short ? "var(--red)" : "var(--green-dark)");
  bSafe.parentNode.hidden = short || w.true_profit <= 0;
  if (!bSafe.parentNode.hidden) {
    [bTax, bRes, byId("vaultBarBills"), bSafe].forEach(function (bar, index) {
      var amount = [w.tax_vault, w.urgent_restock, w.other_bills, w.safe_to_spend][index];
      bar.style.width = (100 * amount / w.true_profit) + "%";
    });
  }
  nEl.textContent = short ? "Your plan exceeds estimated profit by " + fmtUSD(-w.safe_to_spend) + "." :
    "This estimate only changes here. Other bills are excluded from exports. No money moves.";

}

/**
 * Apply Simple vs CFO View mode via CSS class on <body> (never removes DOM nodes).
 * cite: [app.js:view-mode]
 */
function applyViewMode(mode) {
  var isSimple = mode === "simple";
  try {
    if (document && document.body) {
      document.body.classList.toggle("simple-view", isSimple);
    }
  } catch (e) { /* ignore */ }
  var btn = byId("btnViewMode");
  if (btn) {
    btn.setAttribute("aria-pressed", isSimple ? "true" : "false");
    btn.textContent = isSimple ? "Full view" : "Simple view";
    btn.classList.toggle("btn-mode-active", isSimple);
  }
  try {
    localStorage.setItem(LS.viewMode, isSimple ? "simple" : "cfo");
  } catch (e) { /* ignore */ }
  if (isSimple && (state.tab === "files" || state.tab === "sku" || state.tab === "simulate" || state.tab === "proof")) {
    switchTab("today");
  }
}

function toggleViewMode() {
  var isSimple = document && document.body && document.body.classList.contains("simple-view");
  applyViewMode(isSimple ? "cfo" : "simple");
  toast(isSimple ? "Full view on. Advanced details are visible." : "Simple view on. Showing the essentials.");
}

/**
 * Compact pure-JS FIPS 180-4 SHA-256 + RFC-6962 helper for offline selective-disclosure export.
 * Used when POST /api/v1/seller/prove is unreachable or running offline.
 * cite: [app.js:selective-disclosure]
 */
var _CLOSE_SHA256_K = [
  0x428a2f98, 0x71374491, 0xb5c0fbcf, 0xe9b5dba5, 0x3956c25b, 0x59f111f1, 0x923f82a4, 0xab1c5ed5,
  0xd807aa98, 0x12835b01, 0x243185be, 0x550c7dc3, 0x72be5d74, 0x80deb1fe, 0x9bdc06a7, 0xc19bf174,
  0xe49b69c1, 0xefbe4786, 0x0fc19dc6, 0x240ca1cc, 0x2de92c6f, 0x4a7484aa, 0x5cb0a9dc, 0x76f988da,
  0x983e5152, 0xa831c66d, 0xb00327c8, 0xbf597fc7, 0xc6e00bf3, 0xd5a79147, 0x06ca6351, 0x14292967,
  0x27b70a85, 0x2e1b2138, 0x4d2c6dfc, 0x53380d13, 0x650a7354, 0x766a0abb, 0x81c2c92e, 0x92722c85,
  0xa2bfe8a1, 0xa81a664b, 0xc24b8b70, 0xc76c51a3, 0xd192e819, 0xd6990624, 0xf40e3585, 0x106aa070,
  0x19a4c116, 0x1e376c08, 0x2748774c, 0x34b0bcb5, 0x391c0cb3, 0x4ed8aa4a, 0x5b9cca4f, 0x682e6ff3,
  0x748f82ee, 0x78a5636f, 0x84c87814, 0x8cc70208, 0x90befffa, 0xa4506ceb, 0xbef9a3f7, 0xc67178f2
];

function _closePureSha256Hex(bytes) {
  var b = bytes instanceof Uint8Array ? bytes : new Uint8Array(bytes || 0);
  var len = b.length;
  var bitLen = len * 8;
  var pLen = ((len + 9 + 63) >> 6) << 6;
  var msg = new Uint8Array(pLen);
  msg.set(b, 0);
  msg[len] = 0x80;
  var hi = Math.floor(bitLen / 0x100000000);
  var lo = bitLen >>> 0;
  msg[pLen - 8] = (hi >>> 24) & 0xff; msg[pLen - 7] = (hi >>> 16) & 0xff;
  msg[pLen - 6] = (hi >>> 8) & 0xff; msg[pLen - 5] = hi & 0xff;
  msg[pLen - 4] = (lo >>> 24) & 0xff; msg[pLen - 3] = (lo >>> 16) & 0xff;
  msg[pLen - 2] = (lo >>> 8) & 0xff; msg[pLen - 1] = lo & 0xff;
  var h0 = 0x6a09e667 | 0, h1 = 0xbb67ae85 | 0, h2 = 0x3c6ef372 | 0, h3 = 0xa54ff53a | 0;
  var h4 = 0x510e527f | 0, h5 = 0x9b05688c | 0, h6 = 0x1f83d9ab | 0, h7 = 0x5be0cd19 | 0;
  var w = new Int32Array(64), K = _CLOSE_SHA256_K;
  for (var off = 0; off < pLen; off += 64) {
    var i;
    for (i = 0; i < 16; i++) {
      var j = off + (i << 2);
      w[i] = ((msg[j] << 24) | (msg[j + 1] << 16) | (msg[j + 2] << 8) | msg[j + 3]) | 0;
    }
    for (i = 16; i < 64; i++) {
      var w15 = w[i - 15], w2 = w[i - 2];
      var s0 = ((w15 >>> 7) | (w15 << 25)) ^ ((w15 >>> 18) | (w15 << 14)) ^ (w15 >>> 3);
      var s1 = ((w2 >>> 17) | (w2 << 15)) ^ ((w2 >>> 19) | (w2 << 13)) ^ (w2 >>> 10);
      w[i] = (w[i - 16] + s0 + w[i - 7] + s1) | 0;
    }
    var a = h0, bb = h1, c = h2, d = h3, e = h4, f = h5, g = h6, h = h7;
    for (i = 0; i < 64; i++) {
      var S1 = ((e >>> 6) | (e << 26)) ^ ((e >>> 11) | (e << 21)) ^ ((e >>> 25) | (e << 7));
      var ch = (e & f) ^ ((~e) & g);
      var t1 = (h + S1 + ch + K[i] + w[i]) | 0;
      var S0 = ((a >>> 2) | (a << 30)) ^ ((a >>> 13) | (a << 19)) ^ ((a >>> 22) | (a << 10));
      var maj = (a & bb) ^ (a & c) ^ (bb & c);
      var t2 = (S0 + maj) | 0;
      h = g; g = f; f = e; e = (d + t1) | 0;
      d = c; c = bb; bb = a; a = (t1 + t2) | 0;
    }
    h0 = (h0 + a) | 0; h1 = (h1 + bb) | 0; h2 = (h2 + c) | 0; h3 = (h3 + d) | 0;
    h4 = (h4 + e) | 0; h5 = (h5 + f) | 0; h6 = (h6 + g) | 0; h7 = (h7 + h) | 0;
  }
  return [h0, h1, h2, h3, h4, h5, h6, h7].map(function (v) {
    return ("00000000" + (v >>> 0).toString(16)).slice(-8);
  }).join("");
}

function _closeHashNodeHex(leftHex, rightHex) {
  var out = new Uint8Array(1 + 32 + 32);
  out[0] = 0x01;
  for (var i = 0; i < 32; i++) {
    out[1 + i] = parseInt(leftHex.substr(i * 2, 2), 16);
    out[33 + i] = parseInt(rightHex.substr(i * 2, 2), 16);
  }
  return _closePureSha256Hex(out);
}

function _closeCanonicalJSON(obj) {
  if (obj === null || obj === undefined) { return "null"; }
  var t = typeof obj;
  if (t === "boolean") { return obj ? "true" : "false"; }
  if (t === "number") { return !isFinite(obj) ? "null" : (Object.is(obj, -0) ? "0" : JSON.stringify(obj)); }
  if (t === "string") { return JSON.stringify(obj); }
  if (Array.isArray(obj)) { return "[" + obj.map(_closeCanonicalJSON).join(",") + "]"; }
  var keys = Object.keys(obj).sort();
  var parts = [];
  for (var i = 0; i < keys.length; i++) {
    if (obj[keys[i]] !== undefined) {
      parts.push(JSON.stringify(keys[i]) + ":" + _closeCanonicalJSON(obj[keys[i]]));
    }
  }
  return "{" + parts.join(",") + "}";
}

function _closeHashLeafStr(text) {
  var payload = typeof TextEncoder !== "undefined" ? new TextEncoder().encode(text) : new Uint8Array(0);
  var out = new Uint8Array(1 + payload.length);
  out[0] = 0x00;
  out.set(payload, 1);
  return _closePureSha256Hex(out);
}

function _closeBuildDisclosureOffline(fullProof, claimId) {
  if (!fullProof || !Array.isArray(fullProof.claims) || !fullProof.claims.length) {
    return null;
  }
  var claims = fullProof.claims;
  var leaves = Array.isArray(fullProof.leaf_hashes) && fullProof.leaf_hashes.length === claims.length
    ? fullProof.leaf_hashes.slice()
    : claims.map(function (c) { return _closeHashLeafStr(_closeCanonicalJSON(c)); });
  var idx = -1;
  for (var i = 0; i < claims.length; i++) {
    if (claims[i] && claims[i].claim_id === claimId) {
      idx = i;
      break;
    }
  }
  if (idx < 0) { return null; }
  var path = [];
  var level = leaves.slice();
  var curIdx = idx;
  while (level.length > 1) {
    if (level.length % 2 === 1) { level.push(level[level.length - 1]); }
    if (curIdx % 2 === 0) {
      path.push({ side: "right", hash: level[curIdx + 1] });
    } else {
      path.push({ side: "left", hash: level[curIdx - 1] });
    }
    var next = [];
    for (var j = 0; j < level.length; j += 2) {
      next.push(_closeHashNodeHex(level[j], level[j + 1]));
    }
    level = next;
    curIdx = Math.floor(curIdx / 2);
  }
  return {
    vcp_version: fullProof.vcp_version || "vcp-1.0",
    claim: claims[idx],
    leaf_index: idx,
    leaf_hash: leaves[idx],
    merkle_path: path,
    evidence_root: fullProof.evidence_root,
    close_digest: fullProof.close_digest,
    shop: fullProof.shop,
    date: fullProof.date,
  };
}

/**
 * Export a privacy-preserving VCP selective-disclosure certificate (`disclosure_proof.json`)
 * proving one KPI (default `kpi:true_profit`) via POST /api/v1/seller/prove with 100% offline fallback.
 * cite: [app.js:selective-disclosure]
 */
function exportSelectiveDisclosureCert() {
  if (!state.close) {
    toast("Run a close first to export a selective-disclosure cert.");
    return Promise.resolve(null);
  }
  var sel = byId("disclosureClaimSelect");
  var claimId = (sel && sel.value) ? sel.value : "kpi:true_profit";
  var fullProof = state.close.full_proof || null;
  var box = byId("verifyResultBody");
  var filename = "disclosure_" + claimId.replace(/[^a-z0-9_-]/gi, "_") + ".json";

  function finishDownload(disc, originLabel) {
    saveTextFile(filename, safeStringify(disc), "application/json");
    if (box) {
      box.innerHTML = "<strong>🔏 Exported Selective-Disclosure Cert (<code>" + esc(filename) + "</code>)</strong> " +
        '<span class="tiny muted">(' + esc(originLabel) + ")</span><br>" +
        "Proves ONLY <code>" + esc(claimId) + "</code> = <strong>" + esc(String(disc.claim && disc.claim.value)) + "</strong> " +
        "via " + esc(String((disc.merkle_path || []).length)) + " RFC-6962 Merkle sibling hashes → verify 100% offline in Accountant PWA Section 8b.";
    }
    toast("Downloaded " + filename + " ✓");
    return disc;
  }

  var payload = {
    claim_id: claimId,
    proof: fullProof || state.close.proof || {},
    close: state.close,
    shop: state.close.shop || getShop(),
  };
  return apiPostJSON(API_PROVE, payload, 12000).then(function (resp) {
    var disc = (resp && resp.disclosure) ? resp.disclosure : resp;
    if (disc && disc.claim && Array.isArray(disc.merkle_path)) {
      return finishDownload(disc, "POST " + API_PROVE);
    }
    throw new Error("Unexpected /prove response");
  }).catch(function () {
    var localDisc = _closeBuildDisclosureOffline(fullProof, claimId);
    if (localDisc) {
      return finishDownload(localDisc, "100% offline RFC-6962 fallback");
    }
    toast("Run a fresh close (with full_proof) to generate a selective-disclosure cert.");
    return null;
  });
}

/* --------------------------------------------------------------------- */
/* 15c. v2.3 Accounting Ledger Exports & Self-Verifying Audit Packet     */
/*   - API-first POST /api/v1/seller/ledger (qbo | xero | beancount)     */
/*   - 100% offline penny-exact integer-cent double-entry fallback       */
/*   - API-first POST /api/v1/seller/audit-packet (binary zip & base64)  */
/*   - Offline fallback to proof.json with clear toast & status note     */
/* cite: [app.js:v23-cpa-exports]                                        */
/* --------------------------------------------------------------------- */

var _LEDGER_COA = {
  "1010": { code: "1010", name: "Assets:MarketplaceClearing", account_type: "Asset", normal_balance: "debit" },
  "1020": { code: "1020", name: "Assets:TaxReserveVault", account_type: "Asset", normal_balance: "debit" },
  "1200": { code: "1200", name: "Assets:Inventory", account_type: "Asset", normal_balance: "debit" },
  "2100": { code: "2100", name: "Liabilities:SalesTaxPayable", account_type: "Liability", normal_balance: "credit" },
  "2200": { code: "2200", name: "Liabilities:EstimatedIncomeTax", account_type: "Liability", normal_balance: "credit" },
  "4000": { code: "4000", name: "Income:GrossMerchandiseSales", account_type: "Income", normal_balance: "credit" },
  "5000": { code: "5000", name: "Expenses:CostOfGoodsSold", account_type: "Expense", normal_balance: "debit" },
  "5100": { code: "5100", name: "Expenses:PlatformAndPaymentFees", account_type: "Expense", normal_balance: "debit" },
  "5200": { code: "5200", name: "Expenses:OutboundShipping", account_type: "Expense", normal_balance: "debit" },
};

/**
 * Convert any numeric value to exact integer cents using ROUND_HALF_UP.
 * Avoids IEEE-754 float drift on `.xx5` values.
 * @param {unknown} val Numeric or string dollar amount.
 * @returns {number} Integer cents.
 * cite: [app.js:v23-cpa-exports]
 */
function _ledgerToCents(val) {
  if (val === null || val === undefined || typeof val === "boolean") {
    return 0;
  }
  var raw;
  if (typeof val === "number") {
    if (!isFinite(val)) {
      return 0;
    }
    raw = (Math.abs(val) >= 1e21 || (val !== 0 && Math.abs(val) < 1e-6))
      ? val.toFixed(6)
      : String(val);
  } else {
    raw = String(val).trim().replace(/,/g, "");
  }
  if (!raw) {
    return 0;
  }
  if (/[eE]/.test(raw)) {
    var num = Number(raw);
    if (!isFinite(num)) {
      return 0;
    }
    raw = num.toFixed(6);
  }
  var m = raw.match(/^([+-]?)(\d*)(?:\.(\d*))?$/);
  if (!m || (!m[2] && !m[3])) {
    return 0;
  }
  var neg = m[1] === "-";
  var intPart = m[2] || "0";
  var fracPart = m[3] || "";
  var padded = (fracPart + "000").slice(0, 3);
  var whole = parseInt(intPart, 10) || 0;
  var cents2 = parseInt(padded.slice(0, 2), 10) || 0;
  var roundDigit = parseInt(padded.charAt(2), 10) || 0;
  var total = whole * 100 + cents2 + (roundDigit >= 5 ? 1 : 0);
  return neg && total !== 0 ? -total : total;
}

/**
 * Format integer cents to fixed 2-decimal string using pure integer arithmetic.
 * @param {number} cents Integer cents.
 * @returns {string}
 * cite: [app.js:v23-cpa-exports]
 */
function _ledgerCentsToStr(cents) {
  var n = Math.round(Number(cents) || 0);
  var neg = n < 0;
  var abs = Math.abs(n);
  var dollars = Math.floor(abs / 100);
  var rem = abs % 100;
  return (neg ? "-" : "") + String(dollars) + "." + (rem < 10 ? "0" : "") + String(rem);
}

function _ledgerSlug(text) {
  var s = String(text || "shop").toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-+|-+$/g, "");
  return s || "shop";
}

function _ledgerCleanLine(text) {
  return String(text || "").replace(/[\r\n]+/g, " ").replace(/\s+/g, " ").trim();
}

function _ledgerEscapeBeancount(text) {
  return _ledgerCleanLine(text).replace(/\\/g, "\\\\").replace(/"/g, '\\"');
}

function _ledgerCsvEscape(val) {
  var s = String(val == null ? "" : val);
  if (/[",\r\n]/.test(s)) {
    return '"' + s.replace(/"/g, '""') + '"';
  }
  return s;
}

function _ledgerNormalizeDate(rawDate) {
  var s = String(rawDate || "").trim();
  if (/^\d{4}-\d{2}-\d{2}$/.test(s)) {
    return s;
  }
  if (s.length >= 10 && /^\d{4}-\d{2}-\d{2}$/.test(s.slice(0, 10))) {
    return s.slice(0, 10);
  }
  var d = new Date();
  var yyyy = d.getFullYear();
  var mm = String(d.getMonth() + 1);
  var dd = String(d.getDate());
  return yyyy + "-" + (mm.length < 2 ? "0" + mm : mm) + "-" + (dd.length < 2 ? "0" + dd : dd);
}

function _ledgerPadRight(s, width) {
  var out = String(s || "");
  while (out.length < width) { out += " "; }
  return out;
}

function _ledgerPadLeft(s, width) {
  var out = String(s || "");
  while (out.length < width) { out = " " + out; }
  return out;
}

function _ledgerUtf8Bytes(str) {
  if (typeof TextEncoder !== "undefined") {
    return new TextEncoder().encode(str);
  }
  var s = unescape(encodeURIComponent(String(str || "")));
  var out = new Uint8Array(s.length);
  for (var i = 0; i < s.length; i++) {
    out[i] = s.charCodeAt(i) & 0xff;
  }
  return out;
}

function _ledgerComputeDigest(close) {
  var p = (close && close.proof) || {};
  if (p.close_digest && String(p.close_digest).trim()) {
    return String(p.close_digest).trim();
  }
  try {
    return _closePureSha256Hex(_ledgerUtf8Bytes(_closeCanonicalJSON(close || {})));
  } catch (e) {
    return "00000000";
  }
}

function _ledgerMakeEntry(code, debitCents, creditCents, memo, citation, group) {
  var acct = _LEDGER_COA[code];
  return {
    account_code: acct.code,
    account_name: acct.name,
    account_type: acct.account_type,
    debit_usd: debitCents / 100,
    credit_usd: creditCents / 100,
    debit_cents: debitCents,
    credit_cents: creditCents,
    memo: _ledgerCleanLine(memo),
    citation: _ledgerCleanLine(citation),
    entry_group: group,
  };
}

function _ledgerAppendSigned(entries, code, signedDebitCents, debitMemo, creditMemo, citation, group) {
  if (!signedDebitCents) {
    return;
  }
  if (signedDebitCents > 0) {
    entries.push(_ledgerMakeEntry(code, signedDebitCents, 0, debitMemo, citation, group));
  } else {
    entries.push(_ledgerMakeEntry(code, 0, -signedDebitCents, creditMemo, citation, group));
  }
}

/**
 * Build a penny-exact, mathematically balanced double-entry journal in pure JS.
 * Mirrors `src/omni_one/packs/accounting_ledger.py:build_double_entry_journal`.
 * @param {Object} close Close bundle.
 * @param {Object} [opts] Optional { includeTaxEntries, incomeTaxPct, salesTaxPct, currency, shop, date }.
 * @returns {Object} Balanced journal object with `total_debits_cents === total_credits_cents`.
 * cite: [app.js:v23-cpa-exports]
 */
function buildLocalDoubleEntryJournal(close, opts) {
  var o = opts || {};
  var c = close || {};
  var kpis = c.kpis || {};
  var proof = c.proof || {};

  var resolvedShop = _ledgerCleanLine(o.shop || c.shop || getShop() || "our shop") || "our shop";
  var resolvedDate = _ledgerNormalizeDate(o.date || c.date || "");
  var resolvedCurrency = String(o.currency || "USD").trim().toUpperCase().replace(/[^A-Z0-9._-]/g, "") || "USD";
  var evidenceRoot = String(proof.evidence_root || "").trim();
  var closeDigest = _ledgerComputeDigest(c);
  var journalId = "JE-" + resolvedDate.replace(/-/g, "") + "-" + closeDigest.slice(0, 8);

  var gmvCents = _ledgerToCents(kpis.gmv);
  var feesCents = _ledgerToCents(kpis.fees);
  var shippingCents = _ledgerToCents(kpis.shipping);
  var cogsCents = _ledgerToCents(kpis.cogs);
  var netPayoutCents = gmvCents - feesCents - shippingCents;

  var entries = [];

  // Operating Close (sum of signed debits == 0 identically in integer cents)
  _ledgerAppendSigned(entries, "1010", netPayoutCents,
    "Net marketplace clearing payout receivable",
    "Net marketplace clearing deficit payable",
    "[close:kpis]", "operating_close");
  _ledgerAppendSigned(entries, "5100", feesCents,
    "Marketplace platform and payment processing fees",
    "Marketplace fee rebate / credit adjustment",
    "[close:kpis]", "operating_close");
  _ledgerAppendSigned(entries, "5200", shippingCents,
    "Outbound order fulfillment and shipping labels",
    "Outbound shipping carrier refund / credit",
    "[close:kpis]", "operating_close");
  _ledgerAppendSigned(entries, "4000", -gmvCents,
    "Gross merchandise sales reversal / net refunds",
    "Gross merchandise sales revenue",
    "[close:kpis]", "operating_close");
  _ledgerAppendSigned(entries, "5000", cogsCents,
    "Cost of goods sold for settled orders",
    "Cost of goods sold reversal / returned units",
    "[close:kpis]", "operating_close");
  _ledgerAppendSigned(entries, "1200", -cogsCents,
    "Inventory restocked from returns adjustment",
    "Inventory relief for units sold",
    "[close:kpis]", "operating_close");

  // Optional Tax Reserve Vault transfer (strictly equal debit/credit pairs)
  var includeTax = o.includeTaxEntries !== false;
  var taxIncluded = false;
  if (includeTax) {
    var taxReserve = c.tax_reserve && typeof c.tax_reserve === "object" ? c.tax_reserve : null;
    var salesTaxCents = 0;
    var incomeTaxCents = 0;
    if (taxReserve) {
      salesTaxCents = Math.max(0, _ledgerToCents(taxReserve.sales_tax_escrow_usd));
      incomeTaxCents = Math.max(0, _ledgerToCents(taxReserve.income_tax_reserve_usd));
    } else {
      var salesPct = isFinite(Number(o.salesTaxPct)) ? Math.max(0, Math.min(25, Number(o.salesTaxPct))) : 0;
      var incomePct = isFinite(Number(o.incomeTaxPct)) ? Math.max(0, Math.min(60, Number(o.incomeTaxPct))) : getTaxVaultPct();
      var profitVal = kpis.true_profit != null && isFinite(Number(kpis.true_profit))
        ? Number(kpis.true_profit)
        : (gmvCents - feesCents - shippingCents - cogsCents) / 100;
      var gmvVal = gmvCents / 100;
      if (gmvVal > 0 && salesPct > 0) {
        salesTaxCents = _ledgerToCents(gmvVal * salesPct / 100);
      }
      if (profitVal > 0 && incomePct > 0) {
        incomeTaxCents = _ledgerToCents(profitVal * incomePct / 100);
      }
    }
    if (salesTaxCents > 0) {
      entries.push(_ledgerMakeEntry("1020", salesTaxCents, 0,
        "Transfer sales tax escrow to Tax Reserve Vault",
        "[tax_reserve:sales_tax_escrow]", "tax_reserve"));
      entries.push(_ledgerMakeEntry("2100", 0, salesTaxCents,
        "Accrue sales tax payable liability",
        "[tax_reserve:sales_tax_escrow]", "tax_reserve"));
      taxIncluded = true;
    }
    if (incomeTaxCents > 0) {
      entries.push(_ledgerMakeEntry("1020", incomeTaxCents, 0,
        "Transfer estimated income tax reserve to Tax Reserve Vault",
        "[tax_reserve:income_tax_reserve]", "tax_reserve"));
      entries.push(_ledgerMakeEntry("2200", 0, incomeTaxCents,
        "Accrue estimated quarterly income tax liability",
        "[tax_reserve:income_tax_reserve]", "tax_reserve"));
      taxIncluded = true;
    }
  }

  var totalDebitsCents = 0;
  var totalCreditsCents = 0;
  for (var i = 0; i < entries.length; i++) {
    totalDebitsCents += entries[i].debit_cents;
    totalCreditsCents += entries[i].credit_cents;
  }

  return {
    journal_id: journalId,
    shop: resolvedShop,
    date: resolvedDate,
    currency: resolvedCurrency,
    balanced: totalDebitsCents === totalCreditsCents,
    total_debits_usd: totalDebitsCents / 100,
    total_credits_usd: totalCreditsCents / 100,
    total_debits_cents: totalDebitsCents,
    total_credits_cents: totalCreditsCents,
    entry_count: entries.length,
    tax_entries_included: taxIncluded,
    entries: entries,
    vcp_anchor: {
      evidence_root: evidenceRoot,
      close_digest: closeDigest,
    },
    deterministic: true,
    free: true,
    offline: true,
  };
}

function _ledgerEntryCents(entry) {
  var d = entry && entry.debit_cents != null ? Math.round(Number(entry.debit_cents) || 0) : _ledgerToCents(entry && entry.debit_usd);
  var cr = entry && entry.credit_cents != null ? Math.round(Number(entry.credit_cents) || 0) : _ledgerToCents(entry && entry.credit_usd);
  return { debit: d, credit: cr };
}

function _journalToQboCsv(journal) {
  var j = journal || {};
  var rows = [
    ["JournalNo", "JournalDate", "AccountName", "Debits", "Credits", "Description", "Name"].map(_ledgerCsvEscape).join(","),
  ];
  var jNo = String(j.journal_id || "");
  var jDate = String(j.date || "");
  var shopName = String(j.shop || "");
  var entries = Array.isArray(j.entries) ? j.entries : [];
  for (var i = 0; i < entries.length; i++) {
    var e = entries[i] || {};
    var c = _ledgerEntryCents(e);
    var desc = (_ledgerCleanLine(e.memo) + " " + _ledgerCleanLine(e.citation)).trim();
    rows.push([
      jNo,
      jDate,
      String(e.account_name || ""),
      c.debit > 0 ? _ledgerCentsToStr(c.debit) : "",
      c.credit > 0 ? _ledgerCentsToStr(c.credit) : "",
      desc,
      shopName,
    ].map(_ledgerCsvEscape).join(","));
  }
  return rows.join("\n") + "\n";
}

function _journalToXeroCsv(journal) {
  var j = journal || {};
  var rows = [
    ["*Narration", "*Date", "Description", "*AccountCode", "*TaxRate", "*Amount"].map(_ledgerCsvEscape).join(","),
  ];
  var jId = String(j.journal_id || "");
  var jDate = String(j.date || "");
  var shopName = String(j.shop || "");
  var narration = ("Omni-One Daily Close " + jDate + " - " + shopName + " (" + jId + ")").trim();
  var entries = Array.isArray(j.entries) ? j.entries : [];
  for (var i = 0; i < entries.length; i++) {
    var e = entries[i] || {};
    var c = _ledgerEntryCents(e);
    var desc = (_ledgerCleanLine(e.memo) + " " + _ledgerCleanLine(e.citation)).trim();
    rows.push([
      narration,
      jDate,
      desc,
      String(e.account_code || ""),
      "Tax Exempt (0%)",
      _ledgerCentsToStr(c.debit - c.credit),
    ].map(_ledgerCsvEscape).join(","));
  }
  return rows.join("\n") + "\n";
}

function _journalToBeancount(journal) {
  var j = journal || {};
  var jDate = _ledgerNormalizeDate(j.date);
  var shop = _ledgerEscapeBeancount(j.shop || "our shop");
  var jId = _ledgerEscapeBeancount(j.journal_id || "JE-CLOSE");
  var currency = String(j.currency || "USD").trim().toUpperCase().replace(/[^A-Z0-9._-]/g, "") || "USD";
  var balancedBool = j.balanced ? "TRUE" : "FALSE";
  var anchor = j.vcp_anchor || {};
  var evidenceRoot = _ledgerEscapeBeancount(anchor.evidence_root || "");
  var closeDigest = _ledgerEscapeBeancount(anchor.close_digest || "");
  var entries = Array.isArray(j.entries) ? j.entries : [];

  var lines = [
    "; Omni-One Verifiable Double-Entry Close Ledger (" + jId + ")",
    "; Shop: " + shop + " | Date: " + jDate + " | Currency: " + currency + " | Balanced: " + balancedBool,
    "",
  ];

  var acctSet = {};
  var usedAccounts = [];
  for (var i = 0; i < entries.length; i++) {
    var name = String((entries[i] && entries[i].account_name) || "");
    if (name && !acctSet[name]) {
      acctSet[name] = true;
      usedAccounts.push(name);
    }
  }
  usedAccounts.sort();
  if (usedAccounts.length) {
    for (var u = 0; u < usedAccounts.length; u++) {
      lines.push(jDate + " open " + usedAccounts[u] + " " + currency);
    }
    lines.push("");
  }

  function emitTxn(narration, txId, groupEntries) {
    lines.push(jDate + ' * "' + shop + '" "' + _ledgerEscapeBeancount(narration) + '"');
    lines.push('  journal_id: "' + txId + '"');
    lines.push('  evidence_root: "' + evidenceRoot + '"');
    lines.push('  close_digest: "' + closeDigest + '"');
    lines.push("  balanced: " + balancedBool);
    var maxLen = 32;
    for (var k = 0; k < groupEntries.length; k++) {
      var nm = String((groupEntries[k] && groupEntries[k].account_name) || "");
      if (nm.length > maxLen) { maxLen = nm.length; }
    }
    var padWidth = Math.max(34, maxLen + 2);
    for (var k2 = 0; k2 < groupEntries.length; k2++) {
      var e = groupEntries[k2] || {};
      var acct = String(e.account_name || "");
      var c = _ledgerEntryCents(e);
      var amtStr = _ledgerCentsToStr(c.debit - c.credit);
      var comment = (_ledgerCleanLine(e.memo) + " " + _ledgerCleanLine(e.citation)).trim();
      var suffix = comment ? "  ; " + comment : "";
      lines.push("  " + _ledgerPadRight(acct, padWidth) + " " + _ledgerPadLeft(amtStr, 12) + " " + currency + suffix);
    }
    lines.push("");
  }

  if (!entries.length) {
    lines.push(jDate + ' event "omni-one-close" "Zero-activity close (' + jId + ')"');
    lines.push('  journal_id: "' + jId + '"');
    lines.push('  evidence_root: "' + evidenceRoot + '"');
    lines.push('  close_digest: "' + closeDigest + '"');
    lines.push("  balanced: " + balancedBool);
    lines.push("");
    return lines.join("\n");
  }

  var opEntries = entries.filter(function (e) { return e && e.entry_group !== "tax_reserve"; });
  var taxEntries = entries.filter(function (e) { return e && e.entry_group === "tax_reserve"; });
  if (opEntries.length) {
    emitTxn("Omni-One Daily Close (" + jId + ")", jId, opEntries);
  }
  if (taxEntries.length) {
    emitTxn("Omni-One Tax Reserve Vault (" + jId + "-TAX)", jId + "-TAX", taxEntries);
  }
  return lines.join("\n");
}

/**
 * Pure-JS 100% offline double-entry export builder (`qbo` | `xero` | `beancount`).
 * Guarantees `total_debits_cents === total_credits_cents` (penny-exact).
 * @param {Object} close Close bundle.
 * @param {string} fmt Format: "qbo" | "xero" | "beancount".
 * @param {Object} [opts] Optional journal options.
 * @returns {Object} Export descriptor `{ format, filename, mime, text, journal, balanced, total_debits_cents, total_credits_cents, ... }`.
 * cite: [app.js:v23-cpa-exports]
 */
function buildLocalDoubleEntryExport(close, fmt, opts) {
  var normFmt = String(fmt || "qbo").trim().toLowerCase();
  if (normFmt !== "qbo" && normFmt !== "xero" && normFmt !== "beancount") {
    normFmt = "qbo";
  }
  var journal = buildLocalDoubleEntryJournal(close, opts);
  var slug = _ledgerSlug(journal.shop);
  var filename, mime, text;
  if (normFmt === "xero") {
    filename = "xero_journal_" + slug + ".csv";
    mime = "text/csv;charset=utf-8";
    text = _journalToXeroCsv(journal);
  } else if (normFmt === "beancount") {
    filename = "close_" + slug + ".beancount";
    mime = "text/plain;charset=utf-8";
    text = _journalToBeancount(journal);
  } else {
    filename = "qbo_journal_" + slug + ".csv";
    mime = "text/csv;charset=utf-8";
    text = _journalToQboCsv(journal);
  }
  return {
    format: normFmt,
    filename: filename,
    mime: mime,
    text: text,
    journal: journal,
    journal_id: journal.journal_id,
    balanced: journal.balanced,
    total_debits_cents: journal.total_debits_cents,
    total_credits_cents: journal.total_credits_cents,
    total_debits_usd: journal.total_debits_usd,
    total_credits_usd: journal.total_credits_usd,
    entry_count: journal.entry_count,
  };
}

function _parseCsvRow(line) {
  var cells = [];
  var cur = "";
  var inQuotes = false;
  for (var i = 0; i < line.length; i++) {
    var ch = line.charAt(i);
    if (inQuotes) {
      if (ch === '"') {
        if (i + 1 < line.length && line.charAt(i + 1) === '"') {
          cur += '"';
          i++;
        } else {
          inQuotes = false;
        }
      } else {
        cur += ch;
      }
    } else if (ch === '"') {
      inQuotes = true;
    } else if (ch === ",") {
      cells.push(cur);
      cur = "";
    } else {
      cur += ch;
    }
  }
  cells.push(cur);
  return cells;
}

/**
 * Independently verify penny-exact Debits == Credits directly on exported ledger text.
 * @param {string} text Exported QBO CSV, Xero CSV, or Beancount content.
 * @param {string} fmt Format: "qbo" | "xero" | "beancount".
 * @returns {Object} `{ debitsCents, creditsCents, balanced, lineCount }`
 * cite: [app.js:v23-cpa-exports]
 */
function _inspectLedgerExportBalance(text, fmt) {
  var lines = String(text || "").replace(/\r\n/g, "\n").split("\n");
  var debitsCents = 0;
  var creditsCents = 0;
  var lineCount = 0;
  var i, cells, amt;
  if (fmt === "qbo") {
    for (i = 1; i < lines.length; i++) {
      if (!lines[i].trim()) { continue; }
      cells = _parseCsvRow(lines[i]);
      if (cells.length >= 5) {
        debitsCents += _ledgerToCents(cells[3]);
        creditsCents += _ledgerToCents(cells[4]);
        lineCount++;
      }
    }
  } else if (fmt === "xero") {
    for (i = 1; i < lines.length; i++) {
      if (!lines[i].trim()) { continue; }
      cells = _parseCsvRow(lines[i]);
      if (cells.length >= 6) {
        amt = _ledgerToCents(cells[5]);
        if (amt > 0) { debitsCents += amt; } else if (amt < 0) { creditsCents += -amt; }
        lineCount++;
      }
    }
  } else if (fmt === "beancount") {
    var postRe = /^\s+[A-Z][A-Za-z0-9:_-]+\s+([+-]?\d+(?:\.\d+)?)\s+[A-Z0-9._-]+/;
    for (i = 0; i < lines.length; i++) {
      var m = lines[i].match(postRe);
      if (m) {
        amt = _ledgerToCents(m[1]);
        if (amt > 0) { debitsCents += amt; } else if (amt < 0) { creditsCents += -amt; }
        lineCount++;
      }
    }
  }
  return {
    debitsCents: debitsCents,
    creditsCents: creditsCents,
    balanced: debitsCents === creditsCents,
    lineCount: lineCount,
  };
}

function _setCpaExportUI(statusHtml, previewText) {
  var st = byId("cpaExportStatus");
  var pre = byId("cpaExportPreview");
  if (st && statusHtml != null) {
    st.innerHTML = statusHtml;
  }
  if (pre) {
    if (previewText && String(previewText).trim()) {
      var allLines = String(previewText).replace(/\r\n/g, "\n").split("\n");
      var shown = allLines.slice(0, 18).join("\n");
      if (allLines.length > 18) {
        shown += "\n… (" + (allLines.length - 18) + " more lines)";
      }
      pre.textContent = shown;
      pre.classList.remove("hidden");
    } else {
      pre.textContent = "";
      pre.classList.add("hidden");
    }
  }
}

/**
 * Render the ready/preview balanced double-entry summary in #panel-proof.
 * cite: [app.js:v23-cpa-exports]
 */
function renderCpaExportReady(close) {
  if (!close || !close.kpis) {
    _setCpaExportUI(
      "Run a close to export penny-exact balanced double-entry journals (<code>Debits = Credits</code>) or a self-verifying CPA Audit Packet (<code>.zip</code>).",
      ""
    );
    return;
  }
  var j = buildLocalDoubleEntryJournal(close);
  var balPill = j.balanced ? '<span class="pill-ok">READY · BALANCED ✓</span>' : '<span class="pill-warn">CHECK BALANCE</span>';
  _setCpaExportUI(
    balPill + " Double-entry preview: <strong>Debits $" + esc(_ledgerCentsToStr(j.total_debits_cents)) +
    " = Credits $" + esc(_ledgerCentsToStr(j.total_credits_cents)) + "</strong> (penny-exact · " +
    esc(String(j.entry_count)) + " lines · <code>" + esc(j.journal_id) +
    "</code>) — click any format above to download.",
    ""
  );
}

function saveBinaryBlob(filename, blob) {
  try {
    var url = URL.createObjectURL(blob);
    var a = document.createElement("a");
    a.href = url;
    a.download = filename;
    document.body.appendChild(a);
    a.click();
    setTimeout(function () {
      try { document.body.removeChild(a); } catch (e) { /* ignore */ }
      try { URL.revokeObjectURL(url); } catch (e2) { /* ignore */ }
    }, 1000);
    return true;
  } catch (e) {
    return false;
  }
}

function _base64ToBytes(b64) {
  var clean = String(b64 || "").replace(/\s+/g, "");
  var bin = atob(clean);
  var bytes = new Uint8Array(bin.length);
  for (var i = 0; i < bin.length; i++) {
    bytes[i] = bin.charCodeAt(i);
  }
  return bytes;
}

function _filenameFromDisposition(header, fallback) {
  var h = String(header || "");
  var m = h.match(/filename\*?=(?:UTF-8''|")?([^";\r\n]+)"?/i);
  if (m && m[1]) {
    try {
      return decodeURIComponent(m[1].trim());
    } catch (e) {
      return m[1].trim();
    }
  }
  return fallback;
}

function _fetchWithTimeout(url, opts, timeoutMs) {
  var ms = timeoutMs || 15000;
  return new Promise(function (resolve, reject) {
    var done = false;
    var timer = setTimeout(function () {
      if (!done) {
        done = true;
        reject(new Error("timeout after " + ms + "ms"));
      }
    }, ms);
    fetch(url, opts).then(function (r) {
      if (done) { return; }
      done = true;
      clearTimeout(timer);
      resolve(r);
    }).catch(function (e) {
      if (done) { return; }
      done = true;
      clearTimeout(timer);
      reject(e);
    });
  });
}

/**
 * Export balanced double-entry general ledger in QuickBooks CSV, Xero CSV, or Beancount.
 * API-first (`POST /api/v1/seller/ledger`, supports both PlainTextResponse and JSON payloads),
 * with 100% offline penny-exact pure-JS fallback (`buildLocalDoubleEntryExport`).
 * @param {"qbo"|"xero"|"beancount"} fmt Target accounting format.
 * @returns {Promise<Object|null>}
 * cite: [app.js:v23-cpa-exports]
 */
function exportLedgerFormat(fmt) {
  var normFmt = String(fmt || "qbo").trim().toLowerCase();
  if (normFmt !== "qbo" && normFmt !== "xero" && normFmt !== "beancount") {
    normFmt = "qbo";
  }
  if (!state.close) {
    toast("Run a close first to export accounting ledgers.");
    renderCpaExportReady(null);
    return Promise.resolve(null);
  }
  var shop = state.close.shop || getShop() || "our shop";
  var slug = _ledgerSlug(shop);
  var defaultFilename = normFmt === "xero"
    ? ("xero_journal_" + slug + ".csv")
    : (normFmt === "beancount" ? ("close_" + slug + ".beancount") : ("qbo_journal_" + slug + ".csv"));
  var mime = normFmt === "beancount" ? "text/plain;charset=utf-8" : "text/csv;charset=utf-8";
  var label = normFmt === "xero" ? "Xero CSV" : (normFmt === "beancount" ? "Beancount" : "QuickBooks CSV");

  _setCpaExportUI("⏳ Exporting " + esc(label) + " double-entry journal via <code>POST " + esc(API_LEDGER) + "</code>…", "");

  function completeLedgerDownload(text, filename, stats, originLabel, journalId) {
    saveTextFile(filename, text, mime);
    var balPill = stats.balanced ? '<span class="pill-ok">BALANCED ✓</span>' : '<span class="pill-warn">CHECK BALANCE</span>';
    var jTag = journalId ? (" · <code>" + esc(journalId) + "</code>") : "";
    _setCpaExportUI(
      balPill + " <strong>Debits $" + esc(_ledgerCentsToStr(stats.debitsCents)) +
      " = Credits $" + esc(_ledgerCentsToStr(stats.creditsCents)) + "</strong> (penny-exact · " +
      esc(String(stats.lineCount)) + " lines" + jTag + ") · Downloaded <code>" + esc(filename) +
      "</code> <span class=\"muted\">(" + esc(originLabel) + ")</span>",
      text
    );
    toast("Downloaded " + filename + " (Debits = Credits ✓)");
    return {
      ok: true,
      format: normFmt,
      filename: filename,
      text: text,
      source: originLabel,
      balanced: stats.balanced,
      debits_cents: stats.debitsCents,
      credits_cents: stats.creditsCents,
      line_count: stats.lineCount,
    };
  }

  var payload = {
    close: state.close,
    format: normFmt,
    shop: shop,
    include_tax_entries: true,
    income_tax_rate_pct: getTaxVaultPct(),
  };

  return _fetchWithTimeout(
    apiURL(API_LEDGER),
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: safeStringify(payload),
    },
    15000
  ).then(function (r) {
    if (!r.ok) {
      throw new Error("HTTP " + r.status + " POST " + API_LEDGER);
    }
    var ct = String(r.headers.get("content-type") || "").toLowerCase();
    var disp = r.headers.get("content-disposition");
    return r.text().then(function (rawText) {
      var trimmed = String(rawText || "").trim();
      if (!trimmed) {
        throw new Error("Empty ledger response");
      }
      var exportText = rawText;
      var filename = _filenameFromDisposition(disp, defaultFilename);
      var stats = null;
      var journalId = "";
      if (ct.indexOf("application/json") >= 0 || trimmed.charAt(0) === "{") {
        var res = JSON.parse(rawText);
        if (normFmt === "qbo") {
          exportText = res.qbo_csv || res.export_text || res.content || res.text || "";
        } else if (normFmt === "xero") {
          exportText = res.xero_csv || res.export_text || res.content || res.text || "";
        } else {
          exportText = res.beancount || res.export_text || res.content || res.text || "";
        }
        if (!exportText && Array.isArray(res.entries)) {
          exportText = normFmt === "xero"
            ? _journalToXeroCsv(res)
            : (normFmt === "beancount" ? _journalToBeancount(res) : _journalToQboCsv(res));
        }
        if (!exportText) {
          throw new Error("Ledger JSON missing export text");
        }
        if (res.filename) { filename = String(res.filename); }
        if (res.journal_id) { journalId = String(res.journal_id); }
        if (typeof res.total_debits_cents === "number" && typeof res.total_credits_cents === "number") {
          stats = {
            debitsCents: Math.round(res.total_debits_cents),
            creditsCents: Math.round(res.total_credits_cents),
            balanced: Math.round(res.total_debits_cents) === Math.round(res.total_credits_cents),
            lineCount: typeof res.entry_count === "number"
              ? res.entry_count
              : _inspectLedgerExportBalance(exportText, normFmt).lineCount,
          };
        } else if (typeof res.total_debits_usd === "number" && typeof res.total_credits_usd === "number") {
          var dc = _ledgerToCents(res.total_debits_usd);
          var cc = _ledgerToCents(res.total_credits_usd);
          stats = {
            debitsCents: dc,
            creditsCents: cc,
            balanced: dc === cc,
            lineCount: _inspectLedgerExportBalance(exportText, normFmt).lineCount,
          };
        }
      }
      if (!stats) {
        stats = _inspectLedgerExportBalance(exportText, normFmt);
      }
      return completeLedgerDownload(exportText, filename, stats, "POST " + API_LEDGER, journalId);
    });
  }).catch(function () {
    var local = buildLocalDoubleEntryExport(state.close, normFmt);
    return completeLedgerDownload(
      local.text,
      local.filename,
      {
        debitsCents: local.total_debits_cents,
        creditsCents: local.total_credits_cents,
        balanced: local.balanced,
        lineCount: local.entry_count,
      },
      "100% offline pure-JS integer-cent fallback",
      local.journal_id
    );
  });
}

/**
 * Download a self-verifying CPA Audit Packet (.zip) via `POST /api/v1/seller/audit-packet`.
 * Cleanly handles both binary `application/zip` blobs and JSON `{ zip_base64, filename, packet_merkle_root }`.
 * When offline or server is unreachable, gracefully downloads `proof.json` and notifies via toast.
 * @returns {Promise<Object|null>}
 * cite: [app.js:v23-cpa-exports]
 */
function downloadAuditPacketZip() {
  if (!state.close) {
    toast("Run a close first to download a CPA Audit Packet.");
    renderCpaExportReady(null);
    return Promise.resolve(null);
  }
  var shop = state.close.shop || getShop() || "our shop";
  var slug = _ledgerSlug(shop);
  var defaultFilename = "omni-audit-packet-" + slug + ".zip";
  var proofObj = state.close.full_proof || state.close.proof || null;

  _setCpaExportUI("⏳ Building self-verifying CPA Audit Packet (<code>.zip</code>) via <code>POST " + esc(API_AUDIT_PACKET) + "</code>…", "");

  var payload = {
    close: state.close,
    proof: proofObj,
    shop: shop,
    format: "zip",
    income_tax_rate_pct: getTaxVaultPct(),
  };

  function finishZipDownload(blob, filename, merkleRoot, fileCount, originLabel, zipSha) {
    saveBinaryBlob(filename, blob);
    var sizeKb = (blob.size / 1024).toFixed(1) + " KB";
    var filesMeta = fileCount != null ? (" · " + esc(String(fileCount)) + " files") : "";
    var rootHtml = merkleRoot
      ? (' · <code>packet_merkle_root</code>: <code class="mono">' + esc(merkleRoot) + "</code>")
      : "";
    var previewLines = [
      "CPA Audit Packet: " + filename + " (" + sizeKb + (fileCount != null ? (", " + fileCount + " files") : "") + ")",
      "packet_merkle_root: " + (merkleRoot || "(see manifest.json inside archive)"),
    ];
    if (zipSha) {
      previewLines.push("zip_sha256: " + zipSha);
    }
    previewLines.push("Offline verify (0 deps): unzip " + filename + " -d packet && python3 packet/verify.py");
    _setCpaExportUI(
      '<span class="pill-ok">AUDIT PACKET ✓</span> Downloaded <code>' + esc(filename) +
      "</code> (" + esc(sizeKb) + filesMeta + ")" + rootHtml +
      ' <span class="muted">(' + esc(originLabel) + ")</span>",
      previewLines.join("\n")
    );
    toast("Downloaded " + filename + " ✓");
    return {
      ok: true,
      filename: filename,
      packet_merkle_root: merkleRoot || "",
      zip_sha256: zipSha || "",
      size_bytes: blob.size,
      source: originLabel,
    };
  }

  return _fetchWithTimeout(
    apiURL(API_AUDIT_PACKET),
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: safeStringify(payload),
    },
    20000
  ).then(function (r) {
    if (!r.ok) {
      throw new Error("HTTP " + r.status + " POST " + API_AUDIT_PACKET);
    }
    var ct = String(r.headers.get("content-type") || "").toLowerCase();
    var disp = r.headers.get("content-disposition");
    var headerRoot =
      r.headers.get("x-packet-merkle-root") ||
      r.headers.get("x-omni-packet-merkle-root") ||
      r.headers.get("x-audit-packet-root") ||
      r.headers.get("x-merkle-root") ||
      "";
    var headerSha = r.headers.get("x-zip-sha256") || r.headers.get("x-packet-sha256") || "";
    if (ct.indexOf("application/json") >= 0) {
      return r.json().then(function (res) {
        var b64 = (res && (res.zip_base64 || res.zip_bytes_b64 || res.packet_base64 || res.archive_base64 || res.zip_b64 || res.content_base64)) || "";
        if (!b64) {
          throw new Error("Audit packet JSON response missing zip_base64/zip_bytes_b64");
        }
        var bytes = _base64ToBytes(b64);
        var blob = new Blob([bytes], { type: "application/zip" });
        var filename = (res && (res.filename || res.packet_filename)) || _filenameFromDisposition(disp, defaultFilename);
        var root = (res && (res.packet_merkle_root || (res.manifest && res.manifest.packet_merkle_root) || res.merkle_root)) || headerRoot;
        var sha = (res && res.zip_sha256) || headerSha;
        var count = res && (res.file_count != null ? res.file_count : (res.manifest && Array.isArray(res.manifest.files) ? res.manifest.files.length : null));
        return finishZipDownload(blob, filename, root, count, "POST " + API_AUDIT_PACKET + " · base64", sha);
      });
    }
    return r.arrayBuffer().then(function (buf) {
      if (!buf || !buf.byteLength) {
        throw new Error("Empty audit packet zip response");
      }
      var blob = new Blob([buf], { type: "application/zip" });
      var filename = _filenameFromDisposition(disp, defaultFilename);
      return finishZipDownload(blob, filename, headerRoot, null, "POST " + API_AUDIT_PACKET + " · zip", headerSha);
    });
  }).catch(function () {
    var fallbackFile = proofObj ? "proof.json" : "close.json";
    saveTextFile(fallbackFile, safeStringify(proofObj || state.close), "application/json");
    _setCpaExportUI(
      '<span class="pill-warn">OFFLINE FALLBACK</span> Downloaded <code>' + esc(fallbackFile) +
      "</code>. Full self-verifying <code>.zip</code> CPA audit packets require local <code>omni-one serve</code> or <code>omni-one audit-packet</code>.",
      ""
    );
    toast("Offline: downloaded " + fallbackFile + ". Full .zip packets require local omni-one serve or omni-one audit-packet.");
    return { ok: false, fallback: fallbackFile };
  });
}

/* --------------------------------------------------------------------- */
/* 15c. v3.1 Autonomous CFO Decision Brief Studio                        */
/*   - POST /api/v1/seller/cfo  (JSON + verify:true, or format:"html")   */
/*   - 100% offline deterministic preview & HTML fallback                */
/*   - 5-pillar score, ranked 30d action queue, RFC-6962 Merkle root     */
/* cite: [app.js:v31-cfo-studio]                                         */
/* --------------------------------------------------------------------- */

var CFO_OFFLINE_LABEL = "OFFLINE PREVIEW (connect API for full 10-engine Merkle brief)";

var CFO_PILLAR_DEFS = [
  { key: "cash_solvency", label: "Cash Solvency" },
  { key: "margin_integrity", label: "Margin Integrity" },
  { key: "fee_cleanliness", label: "Fee Cleanliness" },
  { key: "ledger_and_proof", label: "Ledger & Proof" },
  { key: "inventory_velocity", label: "Inventory Velocity" },
];

/**
 * Format USD with thousands separators and 2 decimals (e.g. $6,526.90, -$173.40).
 * Pure JS, locale-independent and deterministic.
 * @param {unknown} n Dollar amount.
 * @returns {string}
 * cite: [app.js:v31-cfo-studio]
 */
function fmtCfoUSD(n) {
  var v = Number(n);
  if (!isFinite(v)) {
    return "—";
  }
  var neg = v < 0;
  var fixed = Math.abs(v).toFixed(2);
  var parts = fixed.split(".");
  parts[0] = parts[0].replace(/\B(?=(\d{3})+(?!\d))/g, ",");
  return (neg ? "-$" : "$") + parts[0] + "." + parts[1];
}

function _cfoGradeForScore(score) {
  var s = Number(score) || 0;
  if (s >= 85) { return "A"; }
  if (s >= 70) { return "B"; }
  if (s >= 55) { return "C"; }
  if (s >= 40) { return "D"; }
  return "F";
}

function _cfoGradePillClass(grade) {
  var g = String(grade || "").toUpperCase();
  if (g === "A") { return "pill-ok"; }
  if (g === "B") { return "pill-brand"; }
  if (g === "C") { return "pill-warn"; }
  return "pill-bad";
}

function _cfoPillarTone(val) {
  var v = Number(val) || 0;
  if (v >= 15) { return "tone-ok"; }
  if (v >= 10) { return "tone-brand"; }
  if (v >= 6) { return "tone-warn"; }
  return "tone-bad";
}

function _cfoUrgencyBadgeClass(urg) {
  var u = String(urg || "").toUpperCase();
  if (u.indexOf("P0") === 0 || u === "ORDER TODAY" || u === "CRITICAL") {
    return "badge-p0";
  }
  if (u.indexOf("P1") === 0 || u === "THIS WEEK") {
    return "badge-p1";
  }
  return "badge-watch";
}

function _isCustomCloseLoaded() {
  return !!(state.close && (state.source === "upload" || state.source === "live"));
}

function _buildCfoRequestPayload(opts) {
  opts = opts || {};
  var taxPct = getTaxVaultPct();
  var payload;
  if (!opts.forceDemo && state.close) {
    payload = {
      close: state.close,
      proof: state.close.full_proof || state.close.proof || null,
      shop: (state.close && state.close.shop) || getShop() || "our shop",
      income_tax_rate_pct: taxPct,
    };
  } else {
    payload = {
      demo: true,
      seed: getSeed(),
      shop: getShop() || "our shop",
      income_tax_rate_pct: taxPct,
    };
  }
  if (opts.verify) {
    payload.verify = true;
  }
  if (opts.format) {
    payload.format = String(opts.format);
  }
  return payload;
}

/**
 * Synthesize a deterministic offline CFO Brief preview from state.close (or golden demo KPIs)
 * when the API is unreachable or running offline. Never fakes cryptographic Merkle roots.
 * @param {Object|null} close Current close object (if any).
 * @returns {Object}
 * cite: [app.js:v31-cfo-studio]
 */
function _buildOfflineCfoBrief(close) {
  var shop = (close && close.shop) || getShop() || "our shop";
  var asOf = (close && close.date) || new Date().toISOString().slice(0, 10);
  var k = (close && close.kpis) || {
    gmv: 274.0,
    true_profit: 169.09,
    margin_pct: 61.7,
    fees: 24.41,
    shipping: 15.5,
    cogs: 65.0,
    money_at_risk_usd: 102.75,
  };
  var gmv = Number(k.gmv) || 0;
  var profit = Number(k.true_profit) || 0;
  var marginPct = k.margin_pct != null ? Number(k.margin_pct) : (gmv > 0 ? (profit / gmv) * 100 : 0);
  var fees = Number(k.fees) || 0;
  var feeRatePct = gmv > 0 ? (fees / gmv) * 100 : 0;
  var riskUsd = Number(k.money_at_risk_usd) || 0;
  var vault = close ? computeSafeToSpend(close, getTaxVaultPct()) : {
    trueProfit: profit,
    taxPct: getTaxVaultPct(),
    taxVault: Math.round(Math.max(0, profit) * (getTaxVaultPct() / 100) * 100) / 100,
    restockUsd: 40.0,
    safeToSpend: Math.round((profit - Math.max(0, profit) * (getTaxVaultPct() / 100) - 40.0) * 100) / 100,
  };
  var journal = close ? buildLocalDoubleEntryJournal(close) : { balanced: true };
  var ledgerBalanced = !!(journal && journal.balanced);
  var replies = (close && Array.isArray(close.reply_queue)) ? close.reply_queue : [];
  var reorders = (close && Array.isArray(close.reorder_sheet)) ? close.reorder_sheet : [];
  var leaks = (close && Array.isArray(close.money_leaks)) ? close.money_leaks : [];
  var urgentReorders = reorders.filter(function (r) { return r && r.urgency === "ORDER TODAY"; });

  var cashPillar = vault.safeToSpend >= 150 ? 18 : (vault.safeToSpend >= 50 ? 14 : (vault.safeToSpend >= 0 ? 10 : 4));
  var marginPillar = marginPct >= 50 ? 18 : (marginPct >= 35 ? 14 : (marginPct >= 20 ? 10 : 5));
  var feePillar = feeRatePct <= 6 ? 18 : (feeRatePct <= 10 ? 14 : (feeRatePct <= 15 ? 10 : 6));
  var ledgerPillar = ledgerBalanced ? 18 : 6;
  var invPillar = urgentReorders.length === 0 ? 18 : (urgentReorders.length <= 2 ? 12 : 7);
  var score = cashPillar + marginPillar + feePillar + ledgerPillar + invPillar;
  var grade = _cfoGradeForScore(score);

  var actions = [];
  if (riskUsd > 0) {
    var riskCents = Math.round(riskUsd * 100);
    actions.push({
      rank: 0,
      engine: "daily_close",
      category: "LEAKAGE_RECOVERY",
      urgency: "P0_TODAY",
      title: "Clear " + (replies.length || 3) + " at-risk customer message(s) (" + fmtCfoUSD(riskUsd) + " exposed)",
      impact_30d_cents: riskCents,
      impact_30d_usd: riskCents / 100,
      action: "Send pre-drafted resolutions within 2 hours to protect " + fmtCfoUSD(riskUsd) + " in refunds and review health.",
      citation: "[offline_preview:reply_queue]",
    });
  }
  if (vault.taxVault > 0) {
    var taxCents = Math.round(vault.taxVault * 100);
    actions.push({
      rank: 0,
      engine: "tax_cash_reserve",
      category: "CASH_SURVIVAL",
      urgency: "P1_THIS_WEEK",
      title: "Ring-fence " + fmtCfoUSD(vault.taxVault) + " into Tax Reserve Vault (" + vault.taxPct + "%)",
      impact_30d_cents: taxCents,
      impact_30d_usd: taxCents / 100,
      action: "Transfer " + fmtCfoUSD(vault.taxVault) + " to dedicated tax reserve sub-account today.",
      citation: "[offline_preview:safe_to_spend]",
    });
  }
  if (vault.restockUsd > 0 || urgentReorders.length > 0) {
    var restockCents = Math.round(Math.max(vault.restockUsd, 40) * 100);
    actions.push({
      rank: 0,
      engine: "inventory_reorder",
      category: "CAPITAL_LIBERATION",
      urgency: "P0_TODAY",
      title: "Fund urgent 14-day restock (" + (urgentReorders.length || 1) + " SKU(s), " + fmtCfoUSD(restockCents / 100) + ")",
      impact_30d_cents: restockCents,
      impact_30d_usd: restockCents / 100,
      action: "Review the suggested quantities and ask suppliers about prices and delivery dates.",
      citation: "[offline_preview:reorder_sheet]",
    });
  }
  if (leaks.length > 0 || feeRatePct > 8) {
    var leakCents = Math.max(1500, Math.round(fees * 0.25 * 30 * 100));
    actions.push({
      rank: 0,
      engine: "fee_auditor",
      category: "LEAKAGE_RECOVERY",
      urgency: "P1_THIS_WEEK",
      title: "Audit marketplace & payment fee leakage (" + fmtNum(feeRatePct, 1) + "% of GMV)",
      impact_30d_cents: leakCents,
      impact_30d_usd: leakCents / 100,
      action: "Connect live Omni-One API to run full 10-engine fee dispute, landed-cost, and dead-stock audit.",
      citation: "[offline_preview:money_leaks]",
    });
  }

  actions.sort(function (a, b) {
    var uOrd = function (u) { return u === "P0_TODAY" ? 0 : (u === "P1_THIS_WEEK" ? 1 : 2); };
    var d = uOrd(a.urgency) - uOrd(b.urgency);
    if (d !== 0) { return d; }
    return (b.impact_30d_cents || 0) - (a.impact_30d_cents || 0);
  });
  var totalCents = 0;
  for (var i = 0; i < actions.length; i++) {
    actions[i].rank = i + 1;
    totalCents += Math.round(Number(actions[i].impact_30d_cents) || 0);
  }

  return {
    schema_version: "cfo_brief_v1_offline_preview",
    shop: shop,
    as_of_date: asOf,
    mode: "offline_preview",
    offline_preview: true,
    cfo_health_score: score,
    executive_grade: grade,
    pillars: {
      cash_solvency: cashPillar,
      margin_integrity: marginPillar,
      fee_cleanliness: feePillar,
      ledger_and_proof: ledgerPillar,
      inventory_velocity: invPillar,
    },
    executive_kpis: {
      gmv_usd: gmv,
      true_profit_usd: profit,
      margin_pct: marginPct,
      safe_to_spend_usd: vault.safeToSpend,
      tax_vault_usd: vault.taxVault,
      cash_trough_usd: vault.safeToSpend,
      cash_trough_day: 1,
      ledger_balanced: ledgerBalanced,
      opportunity_30d_usd: totalCents / 100,
      opportunity_30d_cents: totalCents,
      active_alerts_count: actions.length,
    },
    priority_actions: actions,
    total_30d_impact_cents: totalCents,
    total_30d_impact_usd: totalCents / 100,
    impact_conservation_verified: true,
    engine_count: 4,
    cfo_brief_merkle_root: "",
    summary: CFO_OFFLINE_LABEL + " · Preview Grade " + grade + " (" + score + "/100) · " +
      actions.length + " action(s) · " + fmtCfoUSD(totalCents / 100) + "/30d",
    verification: {
      verified: false,
      offline_preview: true,
      summary: CFO_OFFLINE_LABEL,
      checks: [],
    },
  };
}

/**
 * Build a self-contained zero-CDN strict-CSP HTML CFO Brief when offline / server unreachable.
 * @param {Object} brief CFO brief object.
 * @returns {string}
 * cite: [app.js:v31-cfo-studio]
 */
function _buildOfflineCfoBriefHtml(brief) {
  var b = brief || _buildOfflineCfoBrief(state.close);
  var shop = String(b.shop || getShop() || "our shop");
  var asOf = String(b.as_of_date || new Date().toISOString().slice(0, 10));
  var score = Number(b.cfo_health_score) || 0;
  var grade = String(b.executive_grade || _cfoGradeForScore(score));
  var pillars = b.pillars || {};
  var actions = Array.isArray(b.priority_actions) ? b.priority_actions : [];
  var totalUsd = b.total_30d_impact_cents != null
    ? (Number(b.total_30d_impact_cents) / 100)
    : Number(b.total_30d_impact_usd || 0);
  var merkle = String(b.cfo_brief_merkle_root || "OFFLINE_PREVIEW_UNSEALED");
  var verifSummary = (b.verification && b.verification.summary) || CFO_OFFLINE_LABEL;

  var pillarHtml = CFO_PILLAR_DEFS.map(function (def) {
    var val = Math.max(0, Math.min(20, Number(pillars[def.key]) || 0));
    var pct = Math.round((val / 20) * 100);
    return '<div class="p-row"><div class="p-head"><span>' + esc(def.label) + '</span><span>' +
      esc(String(val)) + ' / 20</span></div><div class="p-track"><div class="p-fill" style="width:' +
      pct + '%"></div></div></div>';
  }).join("");

  var rowsHtml = actions.map(function (act, idx) {
    var rank = act.rank != null ? act.rank : (idx + 1);
    var impUsd = act.impact_30d_cents != null ? (Number(act.impact_30d_cents) / 100) : Number(act.impact_30d_usd || 0);
    return "<tr>" +
      "<td><strong>#" + esc(String(rank)) + "</strong></td>" +
      "<td><span class=\"badge\">" + esc(act.urgency || "P1_THIS_WEEK") + "</span></td>" +
      "<td><code>" + esc(act.engine || "daily_close") + "</code></td>" +
      "<td><strong>" + esc(act.title || "") + "</strong><div class=\"muted\">" + esc(act.action || "") + "</div></td>" +
      "<td class=\"num\"><strong>" + esc(fmtCfoUSD(impUsd)) + "</strong></td>" +
      "<td><code>" + esc(act.citation || "") + "</code></td>" +
      "</tr>";
  }).join("");

  return "<!DOCTYPE html>\n<html lang=\"en\">\n<head>\n<meta charset=\"utf-8\">\n" +
    "<meta name=\"viewport\" content=\"width=device-width, initial-scale=1\">\n" +
    "<meta http-equiv=\"Content-Security-Policy\" content=\"default-src 'none'; style-src 'unsafe-inline'; img-src data:;\">\n" +
    "<title>Omni-One Autonomous CFO Brief — " + esc(shop) + " (" + esc(asOf) + ")</title>\n" +
    "<style>" +
    "body{margin:0;padding:24px;font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,Helvetica,Arial,sans-serif;background:#f8fafc;color:#0f172a;line-height:1.5}" +
    ".wrap{max-width:1040px;margin:0 auto}.card{background:#fff;border:1px solid #e2e8f0;border-radius:10px;padding:16px;margin-bottom:16px}" +
    ".badge{display:inline-block;padding:2px 8px;border-radius:999px;font-size:11px;font-weight:700;background:#f2f2f3;color:#0d0d0d}" +
    ".muted{color:#475569;font-size:12.5px}.tbl-wrap{overflow-x:auto}table{width:100%;border-collapse:collapse;font-size:13px}" +
    "th,td{text-align:left;padding:8px 6px;border-bottom:1px solid #e2e8f0;vertical-align:top}th.num,td.num{text-align:right;white-space:nowrap}" +
    ".p-row{margin-bottom:8px}.p-head{display:flex;justify-content:space-between;font-size:13px;font-weight:700;margin-bottom:4px}" +
    ".p-track{height:8px;background:#e2e8f0;border-radius:999px;overflow:hidden}.p-fill{height:100%;background:#10a37f}" +
    "code{background:#f1f5f9;padding:1px 5px;border-radius:4px;font-size:11.5px}" +
    "</style>\n</head>\n<body>\n<div class=\"wrap\">\n" +
    "<div class=\"card\"><h1>Omni-One Autonomous CFO Decision Brief · " + esc(shop) + "</h1>" +
    "<p class=\"muted\">As Of: " + esc(asOf) + " · Grade " + esc(grade) + " (" + esc(String(score)) + "/100) · " + esc(verifSummary) + "</p>" +
    "<p><strong>" + esc(b.summary || "") + "</strong></p></div>\n" +
    "<div class=\"card\"><h2>5-Pillar Health Breakdown (" + esc(String(score)) + "/100 · Grade " + esc(grade) + ")</h2>" + pillarHtml + "</div>\n" +
    "<div class=\"card\"><h2>Ranked 30-Day Priority Action Queue (" + esc(fmtCfoUSD(totalUsd)) + ")</h2>" +
    "<div class=\"tbl-wrap\"><table><thead><tr><th>#</th><th>Urgency</th><th>Engine</th><th>Action &amp; Rationale</th><th class=\"num\">30d Impact</th><th>Citation</th></tr></thead>" +
    "<tbody>" + rowsHtml + "</tbody><tfoot><tr><td colspan=\"4\"><strong>Total 30-Day Opportunity &amp; Protected Value</strong></td>" +
    "<td class=\"num\"><strong>" + esc(fmtCfoUSD(totalUsd)) + "</strong></td><td><code>" + esc(String(actions.length)) + " action(s)</code></td></tr></tfoot></table></div></div>\n" +
    "<div class=\"card\"><h2>Cryptographic Seal</h2><p><code>cfo_brief_merkle_root</code>: <code>" + esc(merkle) + "</code></p></div>\n" +
    "</div>\n</body>\n</html>\n";
}

/**
 * Render an Autonomous CFO Decision Brief object into #cfoStudio.
 * Handles live API briefs, offline previews, and empty/reset states cleanly.
 * @param {Object|null} brief CFO Decision Brief payload from POST /api/v1/seller/cfo.
 * cite: [app.js:v31-cfo-studio]
 */
function renderCfoBrief(brief) {
  state.cfoBrief = brief || null;
  var scoreEl = byId("cfoHealthScore");
  var pillarsEl = byId("cfoPillars");
  var actionsBody = byId("cfoActionsBody");
  var badgeEl = byId("cfoMerkleBadge");
  var rootEl = byId("cfoMerkleRoot");
  var totalBadgeEl = byId("cfoImpactTotalBadge");
  var summaryEl = byId("cfoSummaryLine");
  var consMetaEl = byId("cfoConservationMeta");

  if (scoreEl) scoreEl.hidden = !brief;
  if (pillarsEl) pillarsEl.hidden = !brief;
  if (!brief) {
    if (badgeEl) {
      badgeEl.className = "pill-brand";
      badgeEl.textContent = "CFO Brief: ready";
      badgeEl.title = "";
    }
    if (totalBadgeEl) {
      totalBadgeEl.classList.add("hidden");
    }
    if (rootEl) {
      rootEl.textContent = "cfo_brief_merkle_root: —";
      rootEl.title = "";
    }
    if (summaryEl) {
      summaryEl.innerHTML = 'Uses the server to estimate the next 30 days. Offline results are a simplified preview. No actions are carried out.';
    }
    if (consMetaEl) {
      consMetaEl.textContent = "Select Build action plan to compare the estimated impact of each action.";
    }
    if (actionsBody) {
      actionsBody.innerHTML = '<tr><td colspan="6" class="muted">No plan yet. Build one to see suggested actions.</td></tr>';
    }
    return;
  }

  var isOffline = !!(brief.offline_preview || (brief.verification && brief.verification.offline_preview));
  var score = Math.max(0, Math.min(100, Math.round(Number(brief.cfo_health_score) || 0)));
  var grade = String(brief.executive_grade || _cfoGradeForScore(score)).toUpperCase();
  var pillars = (brief.pillars && typeof brief.pillars === "object") ? brief.pillars : {};
  var kpis = (brief.executive_kpis && typeof brief.executive_kpis === "object") ? brief.executive_kpis : {};
  var actions = Array.isArray(brief.priority_actions) ? brief.priority_actions : [];
  var engineCount = Number(brief.engine_count) || (Array.isArray(brief.engine_commitments) ? brief.engine_commitments.length : 10);
  var merkleHex = String(brief.cfo_brief_merkle_root || "");
  var verif = (brief.verification && typeof brief.verification === "object") ? brief.verification : null;

  var computedCents = 0;
  for (var i = 0; i < actions.length; i++) {
    var a0 = actions[i] || {};
    computedCents += a0.impact_30d_cents != null
      ? Math.round(Number(a0.impact_30d_cents) || 0)
      : Math.round((Number(a0.impact_30d_usd) || 0) * 100);
  }
  var totalCents = brief.total_30d_impact_cents != null
    ? Math.round(Number(brief.total_30d_impact_cents) || 0)
    : (brief.total_30d_impact_usd != null ? Math.round(Number(brief.total_30d_impact_usd) * 100) : computedCents);
  var totalUsd = totalCents / 100;
  var conserved = brief.impact_conservation_verified !== undefined
    ? !!brief.impact_conservation_verified
    : (totalCents === computedCents);

  var p0Count = 0;
  for (var j = 0; j < actions.length; j++) {
    if (actions[j] && String(actions[j].urgency || "").toUpperCase().indexOf("P0") === 0) {
      p0Count++;
    }
  }

  // 1) Executive summary line
  if (summaryEl) {
    var sumTxt = String(brief.summary || "");
    if (!sumTxt) {
      sumTxt = "CFO Grade " + grade + " (" + score + "/100) · " + engineCount + " engines · " +
        actions.length + " priority action(s) · " + fmtCfoUSD(totalUsd) + "/30d";
    }
    summaryEl.textContent = sumTxt;
  }

  // 2) Verification / Merkle badge + root snippet + conservation pill
  if (badgeEl) {
    if (isOffline) {
      badgeEl.className = "pill-warn";
      badgeEl.textContent = CFO_OFFLINE_LABEL;
      badgeEl.title = CFO_OFFLINE_LABEL;
    } else if (verif && verif.verified) {
      var checks = Array.isArray(verif.checks) ? verif.checks : [];
      var passed = 0;
      for (var cIdx = 0; cIdx < checks.length; cIdx++) {
        if (checks[cIdx] && checks[cIdx].ok) { passed++; }
      }
      var badgeLabel = checks.length
        ? ("✓ VERIFIED " + passed + "/" + checks.length + " · " + engineCount + " engines")
        : ("✓ " + String(verif.summary || "VERIFIED"));
      badgeEl.className = "pill-ok";
      badgeEl.textContent = badgeLabel;
      badgeEl.title = String(verif.summary || badgeLabel);
    } else if (verif && verif.verified === false) {
      badgeEl.className = "pill-bad";
      badgeEl.textContent = "✕ VERIFICATION FAILED: " + trunc(verif.summary || "tamper detected", 60);
      badgeEl.title = String(verif.summary || "Verification failed");
    } else {
      badgeEl.className = "pill-brand";
      badgeEl.textContent = "SEALED · " + engineCount + " engines";
      badgeEl.title = "RFC-6962 sealed CFO brief";
    }
  }

  if (totalBadgeEl) {
    totalBadgeEl.classList.remove("hidden");
    totalBadgeEl.className = conserved ? "pill-ok" : "pill-warn";
    totalBadgeEl.textContent = "30d Impact: " + fmtCfoUSD(totalUsd) + (conserved ? " · CONSERVED ✓" : " · CHECK SUM");
  }

  if (rootEl) {
    if (merkleHex) {
      var shortRoot = merkleHex.length > 26
        ? (merkleHex.slice(0, 16) + "…" + merkleHex.slice(-8))
        : merkleHex;
      rootEl.textContent = "cfo_brief_merkle_root: " + shortRoot;
      rootEl.title = "RFC-6962 SHA-256 Merkle root: " + merkleHex;
      rootEl.setAttribute("data-merkle-root", merkleHex);
    } else if (isOffline) {
      rootEl.textContent = "cfo_brief_merkle_root: unsealed (offline preview)";
      rootEl.title = CFO_OFFLINE_LABEL;
      rootEl.removeAttribute("data-merkle-root");
    } else {
      rootEl.textContent = "cfo_brief_merkle_root: —";
      rootEl.title = "";
      rootEl.removeAttribute("data-merkle-root");
    }
  }

  // 3) CFO Health Score card (#cfoHealthScore)
  if (scoreEl) {
    var safeUsd = kpis.safe_to_spend_usd != null ? fmtCfoUSD(kpis.safe_to_spend_usd) : "—";
    var troughUsd = kpis.cash_trough_usd != null ? fmtCfoUSD(kpis.cash_trough_usd) : "—";
    var troughDay = kpis.cash_trough_day != null ? (" (Day " + kpis.cash_trough_day + ")") : "";
    var ledgerTxt = kpis.ledger_balanced === false ? "CHECK" : "BALANCED ✓";
    var sealedTxt = isOffline ? (engineCount + " preview") : (engineCount + " sealed");
    scoreEl.innerHTML =
      '<p class="cfo-pillars-title">CFO Health Score</p>' +
      '<div class="cfo-score-top">' +
        '<div class="cfo-score-big">' + esc(String(score)) + '<span class="cfo-score-denom">/100</span></div>' +
        '<span class="cfo-grade-pill ' + _cfoGradePillClass(grade) + '">Grade ' + esc(grade) + '</span>' +
      '</div>' +
      '<p class="tiny muted" style="margin:0">' +
        esc(String(brief.shop || getShop() || "our shop")) + " · " + esc(String(brief.as_of_date || "today")) +
        (isOffline ? " · Offline Preview" : " · RFC-6962 Sealed") +
      "</p>" +
      '<div class="cfo-mini-kpis">' +
        '<div class="cfo-mini-kpi"><span class="cfo-mini-kpi-lbl">Safe to Spend</span><span class="cfo-mini-kpi-val">' + esc(safeUsd) + '</span></div>' +
        '<div class="cfo-mini-kpi"><span class="cfo-mini-kpi-lbl">Cash Trough</span><span class="cfo-mini-kpi-val">' + esc(troughUsd + troughDay) + '</span></div>' +
        '<div class="cfo-mini-kpi"><span class="cfo-mini-kpi-lbl">Double-Entry</span><span class="cfo-mini-kpi-val">' + esc(ledgerTxt) + '</span></div>' +
        '<div class="cfo-mini-kpi"><span class="cfo-mini-kpi-lbl">Engines</span><span class="cfo-mini-kpi-val">' + esc(sealedTxt) + '</span></div>' +
      "</div>";
  }

  // 4) 5 Transparent 20-pt Pillar Progress Bars (#cfoPillars)
  if (pillarsEl) {
    var pRows = [];
    for (var pIdx = 0; pIdx < CFO_PILLAR_DEFS.length; pIdx++) {
      var def = CFO_PILLAR_DEFS[pIdx];
      var pVal = Math.max(0, Math.min(20, Math.round(Number(pillars[def.key]) || 0)));
      var pct = Math.round((pVal / 20) * 100);
      var tone = _cfoPillarTone(pVal);
      pRows.push(
        '<div class="cfo-pillar-row">' +
          '<div class="cfo-pillar-head">' +
            '<span class="cfo-pillar-name">' + esc(def.label) + '</span>' +
            '<span class="cfo-pillar-val">' + esc(String(pVal)) + ' / 20</span>' +
          '</div>' +
          '<div class="cfo-pillar-track" role="progressbar" aria-label="' + esc(def.label) +
            '" aria-valuemin="0" aria-valuemax="20" aria-valuenow="' + esc(String(pVal)) + '">' +
            '<div class="cfo-pillar-fill ' + tone + '" style="width:' + pct + '%"></div>' +
          '</div>' +
        '</div>'
      );
    }
    pillarsEl.innerHTML = pRows.join("");
  }

  // 5) Ranked 30-Day Priority Action Queue (#cfoActionsBody)
  if (consMetaEl) {
    consMetaEl.innerHTML =
      esc(String(actions.length)) + " ranked action(s) (" + esc(String(p0Count)) + " P0 today) · Total 30d impact: <strong>" +
      esc(fmtCfoUSD(totalUsd)) + "</strong> · " +
      (conserved
        ? '<span class="pill-ok">CONSERVED ✓</span>'
        : '<span class="pill-warn">CHECK CONSERVATION</span>');
  }

  if (actionsBody) {
    if (!actions.length) {
      actionsBody.innerHTML =
        '<tr><td colspan="6" class="muted">Zero open CFO priority actions — all monitored indicators healthy.</td></tr>' +
        '<tr class="cfo-total-row">' +
          '<td colspan="4">Total 30-Day Opportunity &amp; Protected Value <span class="pill-ok">CONSERVED ✓</span></td>' +
          '<td class="num">' + esc(fmtCfoUSD(totalUsd)) + '</td>' +
          '<td><span class="cite">[cfo_brief:' + esc(String(engineCount)) + '-engines]</span></td>' +
        '</tr>';
      return;
    }
    var rows = [];
    for (var aIdx = 0; aIdx < actions.length; aIdx++) {
      var act = actions[aIdx] || {};
      var rank = act.rank != null ? act.rank : (aIdx + 1);
      var urg = String(act.urgency || "P2_THIS_MONTH");
      var eng = String(act.engine || "daily_close");
      var title = String(act.title || "");
      var rationale = String(act.action || act.rationale || "");
      var impUsd = act.impact_30d_cents != null
        ? (Number(act.impact_30d_cents) / 100)
        : Number(act.impact_30d_usd || 0);
      var cite = String(act.citation || "[cfo_brief]");
      rows.push(
        "<tr>" +
          "<td><strong>#" + esc(String(rank)) + "</strong></td>" +
          '<td><span class="badge ' + _cfoUrgencyBadgeClass(urg) + '">' + esc(urg) + "</span></td>" +
          '<td class="cfo-engine-cell"><code>' + esc(eng) + "</code></td>" +
          '<td><div class="cfo-action-title">' + esc(title) + "</div>" +
            (rationale ? '<div class="cfo-action-rationale">' + esc(rationale) + "</div>" : "") +
          "</td>" +
          '<td class="num"><strong>' + esc(fmtCfoUSD(impUsd)) + "</strong></td>" +
          '<td class="cfo-cite-cell"><span class="cite">' + esc(cite) + "</span></td>" +
        "</tr>"
      );
    }
    rows.push(
      '<tr class="cfo-total-row">' +
        '<td colspan="4">Total 30-Day Opportunity &amp; Protected Value ' +
          '<span class="' + (conserved ? "pill-ok" : "pill-warn") + '">' +
          (conserved ? "CONSERVED ✓" : "CHECK SUM") + "</span></td>" +
        '<td class="num">' + esc(fmtCfoUSD(totalUsd)) + "</td>" +
        '<td class="cfo-cite-cell"><span class="cite">' + esc(String(actions.length)) +
          " actions · " + esc(String(engineCount)) + " engines</span></td>" +
      "</tr>"
    );
    actionsBody.innerHTML = rows.join("");
  }
}

/**
 * Run the 10-engine Autonomous CFO Decision Brief via POST /api/v1/seller/cfo.
 * Uses {demo: true, verify: true} by default (or {close: state.close, verify: true} when
 * a custom uploaded/folder close is loaded). Falls back deterministically offline with zero errors.
 * @param {Object} [opts] Optional overrides ({forceDemo: boolean}).
 * @returns {Promise<Object>}
 * cite: [app.js:v31-cfo-studio]
 */
function runCfoBrief(opts) {
  var btn = byId("btnRunCfo");
  var badge = byId("cfoMerkleBadge");
  if (btn) { btn.disabled = true; }
  if (badge) {
    badge.className = "pill-brand";
    badge.textContent = "⏳ Orchestrating 10 CFO engines…";
  }

  function finish(brief, msg) {
    if (btn) { btn.disabled = false; }
    renderCfoBrief(brief);
    if (msg) { toast(msg); }
    return brief;
  }

  var noServer = (!isOnline()) || (window.location && window.location.protocol === "file:" && !getApiBase());
  if (noServer) {
    var offlineBrief = _buildOfflineCfoBrief(state.close);
    return Promise.resolve(finish(offlineBrief, CFO_OFFLINE_LABEL));
  }

  var payload = _buildCfoRequestPayload({
    verify: true,
    forceDemo: !!(opts && opts.forceDemo),
  });

  return _fetchWithTimeout(
    apiURL(API_CFO),
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: safeStringify(payload),
    },
    30000
  ).then(function (r) {
    if (!r.ok) {
      throw new Error("HTTP " + r.status + " POST " + API_CFO);
    }
    return r.json();
  }).then(function (brief) {
    if (!brief || typeof brief !== "object") {
      throw new Error("Invalid CFO brief payload");
    }
    var totalVal = brief.total_30d_impact_cents != null
      ? (Number(brief.total_30d_impact_cents) / 100)
      : Number(brief.total_30d_impact_usd || 0);
    return finish(
      brief,
      "CFO Brief ready: Grade " + (brief.executive_grade || "?") + " (" + (brief.cfo_health_score || 0) +
        "/100) · " + fmtCfoUSD(totalVal) + "/30d ✓"
    );
  }).catch(function () {
    var fallback = _buildOfflineCfoBrief(state.close);
    return finish(fallback, CFO_OFFLINE_LABEL);
  });
}

/**
 * Download self-contained zero-CDN strict-CSP CFO Decision Brief HTML (omni-cfo-brief.html)
 * via POST /api/v1/seller/cfo with format:"html", with deterministic offline HTML fallback.
 * @param {Object} [opts] Optional overrides ({forceDemo: boolean}).
 * @returns {Promise<Object>}
 * cite: [app.js:v31-cfo-studio]
 */
function downloadCfoHtml(opts) {
  var filename = "omni-cfo-brief.html";
  var btn = byId("btnDownloadCfoHtml");
  if (btn) { btn.disabled = true; }

  function completeHtml(htmlText, source) {
    if (btn) { btn.disabled = false; }
    saveTextFile(filename, htmlText, "text/html;charset=utf-8");
    toast("Downloaded " + filename + " (" + Math.round(String(htmlText).length / 1024) + " KB) ✓");
    return {
      ok: true,
      filename: filename,
      bytes: String(htmlText).length,
      source: source,
    };
  }

  var noServer = (!isOnline()) || (window.location && window.location.protocol === "file:" && !getApiBase());
  if (noServer) {
    var offlineHtml = _buildOfflineCfoBriefHtml(state.cfoBrief || _buildOfflineCfoBrief(state.close));
    return Promise.resolve(completeHtml(offlineHtml, "offline-fallback"));
  }

  var payload = _buildCfoRequestPayload({
    format: "html",
    verify: true,
    forceDemo: !!(opts && opts.forceDemo),
  });

  return _fetchWithTimeout(
    apiURL(API_CFO),
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: safeStringify(payload),
    },
    30000
  ).then(function (r) {
    if (!r.ok) {
      throw new Error("HTTP " + r.status + " POST " + API_CFO + " (html)");
    }
    var ct = String(r.headers.get("content-type") || "").toLowerCase();
    return r.text().then(function (raw) {
      var text = String(raw || "");
      if (ct.indexOf("application/json") >= 0 && text.trim().charAt(0) === "{") {
        var parsed = JSON.parse(text);
        text = String(parsed.html_brief || parsed.rendered || parsed.html || "");
      }
      if (!text || text.length < 100) {
        throw new Error("Empty CFO HTML response");
      }
      return completeHtml(text, "POST " + API_CFO);
    });
  }).catch(function () {
    var fallbackHtml = _buildOfflineCfoBriefHtml(state.cfoBrief || _buildOfflineCfoBrief(state.close));
    return completeHtml(fallbackHtml, "offline-fallback");
  });
}

/**
 * Wire v2/v2.1/v2.3/v3.1 buttons, sliders, tax vault, view mode, CFO studio, and proof/CPA actions.
 * cite: [app.js:v2-init]
 */
function initV2Controls() {
  var bindClick = function (id, fn) {
    var el = byId(id);
    if (el) { el.addEventListener("click", fn); }
  };
  bindClick("btnViewMode", toggleViewMode);
  try {
    var savedMode = localStorage.getItem(LS.viewMode);
    if (savedMode === "simple" || savedMode === "cfo") {
      applyViewMode(savedMode);
    } else {
      applyViewMode("simple"); /* calmer default for first-time owners */
    }
  } catch (e) { applyViewMode("simple"); }
  var taxInp = byId("taxVaultPct");
  if (taxInp) {
    try {
      var savedTax = localStorage.getItem(LS.taxPct);
      if (savedTax !== null && savedTax !== "" && isFinite(Number(savedTax))) {
        taxInp.value = String(Math.max(0, Math.min(50, Number(savedTax))));
      }
    } catch (e) { /* ignore */ }
    var onTaxChange = function () {
      if (taxInp.validity.valid) {
        try { localStorage.setItem(LS.taxPct, taxInp.value); } catch (e) { /* ignore */ }
      }
      renderSafeToSpend(state.close);
      renderCpaExportReady(state.close);
    };
    taxInp.addEventListener("input", onTaxChange);
    taxInp.addEventListener("change", onTaxChange);
    taxInp.addEventListener("blur", onTaxChange);
  }
  byId("vaultBillsInput").oninput = function () { renderSafeToSpend(state.close); };
  byId("taxVaultPct").oninput = function () { renderSafeToSpend(state.close); };
  bindClick("btnRunCfo", function () { runCfoBrief(); });
  bindClick("btnDownloadCfoHtml", function () { downloadCfoHtml(); });
  bindClick("btnVerifyTop", function () { switchTab("proof"); verifyCurrentClose(); });
  bindClick("btnDownloadProofTop", downloadProofJSON);
  bindClick("btnAuditPacketTop", downloadAuditPacketZip);
  bindClick("btnVerifyProof", verifyCurrentClose);
  bindClick("btnDownloadProof", downloadProofJSON);
  bindClick("btnExportDisclosure", exportSelectiveDisclosureCert);
  bindClick("btnExportQBO", function () { exportLedgerFormat("qbo"); });
  bindClick("btnExportXero", function () { exportLedgerFormat("xero"); });
  bindClick("btnExportBeancount", function () { exportLedgerFormat("beancount"); });
  bindClick("btnDownloadAuditPacket", downloadAuditPacketZip);
  bindClick("btnCopyProofDigest", function () {
    var dig = state.close && state.close.proof && state.close.proof.close_digest;
    copyText(dig || "");
  });
  bindClick("btnDownloadSkuCSV", downloadSkuCSV);
  bindClick("btnLoadHistory", loadShopHistory);
  bindClick("btnRunSim", runWhatIfSimulation);
  bindClick("btnResetSim", function () {
    [["simPrice", "simPriceVal", "0%"], ["simCogs", "simCogsVal", "0%"],
     ["simShift", "simShiftVal", "0%"], ["simShip", "simShipVal", "0%"]].forEach(function (pair) {
      var inp = byId(pair[0]);
      var lbl = byId(pair[1]);
      if (inp) { inp.value = "0"; }
      if (lbl) { lbl.textContent = pair[2]; }
    });
    var bud = byId("simBudget");
    if (bud) { bud.value = ""; }
    renderSimulator(state.close);
  });
  [["simPrice", "simPriceVal"], ["simCogs", "simCogsVal"],
   ["simShift", "simShiftVal"], ["simShip", "simShipVal"]].forEach(function (pair) {
    var inp = byId(pair[0]);
    var lbl = byId(pair[1]);
    if (inp && lbl) {
      inp.addEventListener("input", function () {
        lbl.textContent = inp.value + "%";
      });
    }
  });
}

/* --------------------------------------------------------------------- */
/* 16. Boot (DOMContentLoaded)                                           */
/*   - init theme/tabs/filters/controls/dropzone/keyboard                */
/*   - online/offline listeners                                          */
/*   - restore 24h cache → render immediately (offline-first)            */
/*   - ?demo=1 autodemo · ?seed= · ?shop= · ?tab= · ?api=                */
/* cite: [app.js:boot]                                                 */
/* --------------------------------------------------------------------- */

/**
 * Apply URL presets (?shop= ?seed= ?tab= ?api= ?demo=).
 * cite: [app.js:boot]
 */
function applyURLPresets() {
  try {
    var q = new URLSearchParams(window.location.search);
    var shop = q.get("shop");
    if (shop && shop.trim()) {
      setShop(shop);
      var sb = byId("shopInput");
      if (sb) {
        sb.value = getShop();
      }
    }
    var seed = q.get("seed");
    if (seed != null && seed !== "" && isFinite(parseInt(seed, 10))) {
      setSeed(parseInt(seed, 10));
      var eb = byId("seedInput");
      if (eb) {
        eb.value = String(getSeed());
      }
    }
  } catch (e) {
    /* ignore [app.js:boot] */
  }
}

/**
 * Boot the PWA (called on DOMContentLoaded).
 * cite: [app.js:boot]
 */
function boot() {
  initTheme();
  applyURLPresets();
  initTabs();
  initFilters();
  initControls();
  initV2Controls();
  initDropzone();
  initKeyboard();
  updateOfflineBanner();
  updateCacheLine();
  try {
    window.addEventListener("online", function () {
      updateOfflineBanner();
      toast("Back online.");
    });
    window.addEventListener("offline", function () {
      updateOfflineBanner();
      toast("Offline. Server features may be unavailable.");
    });
  } catch (e) {
    /* ignore */
  }
  var cached = loadCache();
  var params = new URLSearchParams(location.search);
  if (["1","true"].includes(params.get("demo")) || ["#demo", "#cfoStudio"].includes(location.hash)) {
    loadDemo();
  } else if (params.get("practice") === "mugs" && window.OMNI_PRACTICE) {
    renderClose(null);
    startPractice();
  } else if (location.hash === "#new") {
    renderClose(null);
    byId("startClose").open = true;
  } else if (location.hash === "#templates") {
    renderClose(null);
    byId("templates").open = true;
    byId("templates").querySelector("summary").focus();
  } else if (cached && cached.server === getApiBase()) {
    showReport(cached.close, cached.source, true);
  } else {
    renderClose(null);
    setStatus("");
  }
}

// Expose required globals for smoke tests + console power users.
// cite: [app.js:exports]
try {
  window.loadDemo = loadDemo;
  window.loadFolderHint = loadFolderHint;
  window.renderClose = renderClose;
  window.copyText = copyText;
  window.downloadCSV = downloadCSV;
  window.CloseApp = {
    state: state,
    getApiBase: getApiBase,
    setApiBase: setApiBase,
    getShop: getShop,
    getSeed: getSeed,
    fetchClose: fetchClose,
    uploadCloseFiles: uploadCloseFiles,
    verifyCurrentClose: verifyCurrentClose,
    exportSelectiveDisclosureCert: exportSelectiveDisclosureCert,
    exportLedgerFormat: exportLedgerFormat,
    downloadAuditPacketZip: downloadAuditPacketZip,
    buildLocalDoubleEntryJournal: buildLocalDoubleEntryJournal,
    buildLocalDoubleEntryExport: buildLocalDoubleEntryExport,
    computeSafeToSpend: computeSafeToSpend,
    toggleViewMode: toggleViewMode,
    runWhatIfSimulation: runWhatIfSimulation,
    loadShopHistory: loadShopHistory,
    runCfoBrief: runCfoBrief,
    renderCfoBrief: renderCfoBrief,
    downloadCfoHtml: downloadCfoHtml,
    switchTab: switchTab,
    saveCache: saveCache,
    loadCache: loadCache,
    clearCache: clearCache,
    apiURL: apiURL,
  };
} catch (e) {
  /* non-browser — ignore [app.js:exports] */
}

// Boot on DOM ready (defer-safe + readyState-safe).
// cite: [app.js:boot]
try {
  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", boot);
  } else {
    boot();
  }
} catch (e) {
  try {
    document.addEventListener("DOMContentLoaded", boot);
  } catch (e2) {
    /* ignore */
  }
}



