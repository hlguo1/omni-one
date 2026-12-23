# Omni-One Daily Close

## Open the app

Run `omni-one serve --port 5003` from an installed checkout, then visit
[Daily Close](http://localhost:5003/close/). The web server and API share the same origin.

For a static preview, open `web/close/index.html` directly or use
`python3 -m http.server 8080 -d web` and visit `http://localhost:8080/close/`.
The built-in sample, CSV export and print view work without a backend.
Static hosting alone cannot process uploaded files. Use only example files on public demos.

## Review a report

1. Choose **Show sample report** or select one or more shop files. Sample 42 is a bundled API response in `sample.js`. Other sample numbers need a server.
2. For your own files, check the filenames, shop, language and destination. **Upload files & build report** sends the selection to the displayed server. The server accepts up to 25 files, 5 MB each and 10 MB total. It uses a temporary directory.
3. Check sales, costs, missing product matches and fee estimates. The report date is the processing date. Use files covering the same period. Restock suggestions assume seven days of sales.
4. Review suggested replies and supplier messages before copying them. The app never sends a message, places an order or moves money. Reply edits last for the current report in this tab. They do not change the original report or proof.
5. **Download report CSV** saves the displayed report for review in Accountant. **Print or save PDF** prints the active view. Full view adds product profit, simulations, original JSON, proof and accounting exports. Full JSON can include customer messages and internal drafts.
6. **Clear report** removes the saved report and reloads the page. Downloads and original files remain.

## Templates and review tools

- Download the blank [orders](templates/orders.csv), [unit costs](templates/supplier_costs.csv) and [inventory](templates/inventory.csv) templates. In the orders template, a fee of 0 means no fee. Leave it blank for an estimate. Keep the product name consistent across files.
- Add files in batches and remove individual files before uploading. The browser checks for empty spreadsheets and previous report exports. The server reads the actual sales records.
- Open the report’s cost checks to download a worksheet of products with estimated or uncertain costs. Enter actual unit prices and merge the rows into your cost file before rebuilding.
- Try other bills in the Summary tab. Those entries stay in this view and leave the report and its proof unchanged.
- Mark replies handled after sending them in your messaging app. Bulk copy skips handled drafts. The check marks and edits reset when you leave the report.
- Open the downloaded report in [Accountant](../accountant/index.html) to compare with a second CSV or JSON. The change is the open report minus the comparison. Both reports stay in the browser.

## API, cache and proof

- `POST /api/v1/seller/close/upload` processes multipart files. To change servers, enter a URL manually in settings before uploading. A separate origin must permit browser requests.
- `POST /api/v1/seller/close` supports demo and server-side folder inputs. `GET /api/v1/seller/close.csv` is a demo endpoint. The browser builds CSV from the displayed data instead.
- Advanced features can send the report to the API for analysis and verification. Journal downloads have a local fallback. The audit ZIP needs the server.
- The service worker caches the app shell. Saving an uploaded report to localStorage is opt-in. The app stops restoring it after 24 hours and removes expired data on the next cache check. Use **Clear report** on shared devices.
- To check a figure offline, download its disclosure and open [Check a proof](../accountant/index.html#proofCheck) in Accountant. For a full review use the report JSON with its embedded proof. Compare against a separately obtained reference to detect a replaced bundle.

## Tests

Run `python web/close/tests_smoke.py` and `node --test web/close/report.test.js` from the repository root.
