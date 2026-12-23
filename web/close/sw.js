/* Omni-One · Daily Close PWA · Service Worker */
/* File: web/close/sw.js */
/* Strategy: cache-first offline shell, versioned CLOSE_V1. */
/* Caches: index.html + app.js + manifest.webmanifest + icon.svg */
/* No CDN, no network dependency. $0. cite: [sw.js:CLOSE_V1] */
"use strict";

var CACHE_NAME = "CLOSE_V13";
var SHELL = [
  "./",
  "./index.html",
  "./app.js",
  "./sample.js",
  "./practice.js",
  "./templates/orders.csv",
  "./templates/supplier_costs.csv",
  "./templates/inventory.csv",
  "./manifest.webmanifest",
  "./icon.svg?v=22830da9d2",
];

self.addEventListener("install", function (event) {
  // Pre-cache shell so file opens offline after first visit.
  // cite: [sw.js:CLOSE_V1]
  event.waitUntil(
    caches.open(CACHE_NAME).then(function (cache) {
      // Refresh the entire shell from the server before retiring the previous version.
      return cache.addAll(SHELL.map(function (path) {
        return new Request(path, { cache: "reload" });
      }));
    }).then(function () {
      return self.skipWaiting();
    })
  );
});

self.addEventListener("activate", function (event) {
  // Drop old CLOSE_* caches (versioned).
  // cite: [sw.js:CLOSE_V1]
  event.waitUntil(
    caches.keys().then(function (keys) {
      return Promise.all(
        keys.map(function (k) {
          if (k !== CACHE_NAME && k.indexOf("CLOSE_") === 0) {
            return caches.delete(k);
          }
          return undefined;
        })
      );
    }).then(function () {
      return self.clients.claim();
    })
  );
});

self.addEventListener("fetch", function (event) {
  var req = event.request;
  // Only handle same-origin GET (API POSTs pass through).
  // cite: [sw.js:cache-first]
  if (req.method !== "GET") {
    return;
  }
  var url;
  try {
    url = new URL(req.url);
  } catch (e) {
    return;
  }
  if (url.origin !== self.location.origin) {
    return; // never cache cross-origin (offline rule: no CDN)
  }
  // Demo, seed and tab are read by app.js. They all use the same HTML.
  // Only serve the preloaded shell. Leave API calls and other assets to the browser.
  var scope = self.registration.scope;
  var index = new URL("index.html", scope);
  var isEntry = req.mode === "navigate" &&
    (url.pathname === new URL(scope).pathname || url.pathname === index.pathname);
  if (!isEntry && !SHELL.some(function (path) {
    return new URL(path, scope).href === url.href;
  })) return;
  event.respondWith(
    caches.open(CACHE_NAME).then(function (cache) {
      return cache.match(isEntry ? index.href : req);
    }).then(function (hit) {
      return hit || fetch(req);
    })
  );
});
