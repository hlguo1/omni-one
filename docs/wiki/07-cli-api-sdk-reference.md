# 07 — Complete CLI, HTTP API & Python SDK Reference (v2.1)

> **Copy-paste cheat sheet for every Omni-One v2.1 command, FastAPI endpoint, Python SDK method, and 30-second fix.**

---

## 1. CLI Command Cheat-Sheet (`omni-one`)

### Core Daily Ritual & Adoption Commands

| Command | Copy-Paste Example | What It Produces |
|---|---|---|
| **`onboard`** | `omni-one onboard` | Guided 60-sec shop setup (inbox creation + first close + `morning_brief.html`) |
| **`close`** | `omni-one close --folder /tmp/my_shop --out ./close_today --shop "Maya's" --remember --budget 200` | `close.json`, `close.csv`, `reorder.csv`, `replies.txt`, `po.txt`, `proof.json`, `sku_pnl.csv`, `morning_brief.html` |
| **`close --demo`** | `omni-one close --demo --out ./close_today --locale en` | Golden Demo (`$274` GMV / `$169.09` profit / `$86.82` safe); locales: `en\|es\|zh\|fr\|de` |
| **`digest`** | `omni-one digest ./close_today --tax-rate 25` | Instant terminal & HTML Safe-to-Spend Cash + Tax Vault morning summary |
| **`prove`** | `omni-one prove ./close_today --claim kpi:true_profit --out ./cert.json` | Zero-PII selective-disclosure Merkle certificate (+ printable offline HTML card) |
| **`verify`** | `omni-one verify ./close_today --folder /tmp/my_shop --recompute` | Full VCP SHA-256 Merkle, `[file:line]` citation & bit-for-bit recompute audit |
| **`simulate`** | `omni-one simulate --demo --price-lift 5 --cogs-cut 10 --shift-direct 30 --ship-recover 50 --budget 60` | Counterfactual profit projection + bounded knapsack reorder plan |
| **`history`** | `omni-one history --shop "Maya's" --limit 30` | Longitudinal close table, hash-chain continuity, `$0`-risk streak & cost catalog |
| **`watch`** | `omni-one watch --folder ./data/inbox --out ./close_today --remember` | Debounced auto-close watcher (skips partial downloads & unchanged folders) |
| **`checklist` / `done`** | `omni-one checklist --shop "Maya's"` · `omni-one done <item_id> --note "Sent"` | Lock-free persistent Done-List (zero re-nagging across closes) |
| **`mcp`** | `omni-one mcp install --client claude --dry-run` · `omni-one mcp install --client cursor` | 1-command MCP JSON-RPC 2.0 installer/uninstaller (`claude`, `claude-code`, `cursor`, `windsurf`, `print`) |
| **`auto`** | `omni-one auto --folder /tmp/my_shop --out ./auto_today` | Sniffs any messy folder and runs all matching closes with cited reasons |

### All 12 Domain Closes + Utilities

```bash
# Specialized domain closes ($0, offline, seeded demo supported on every command)
omni-one close --demo --out ./close_today               # 1. Seller Daily Close (hero)
omni-one auto --out ./auto_today                        # 2. Auto-Sniff Multi-Close
omni-one pipeline-close --out ./pipeline_close          # 3. 4-Layer Pipeline Evidence Close
omni-one vision-close --out ./vision_close              # 4. Vision OCR Receipt/Invoice Close
omni-one micro-close --out ./micro_close --locale en    # 5. Micro-Biz (Food/Local Shop) Close
omni-one revops-close --n 20 --out ./revops_close       # 6. RevOps Pipeline Close
omni-one ops-close --out ./ops_close                    # 7. Methodology Audit Loop Close
omni-one returns-close --out ./returns_close            # 8. Returns & Refund Leak Close
omni-one cashflow-close --out ./cashflow_close          # 9. Cashflow & Runway Close
omni-one reputation-close --out ./reputation_close      # 10. Reviews & Reputation Close
omni-one forecast-close --out ./forecast_close          # 11. Stockout & Safety-Stock Forecast
omni-one rollup-close --out ./rollup_close              # 12. Multi-Shop Portfolio Rollup

# Diagnostics, single-step helpers & local web server
omni-one doctor                                         # Check Python, Tesseract, DuckDB & pipeline
omni-one demo                                           # Print Seller OS demo briefing
omni-one briefing --demo --json briefing.json           # Seller briefing JSON
omni-one scenarios --demo                               # Run all 12 ranked seller scenarios
omni-one operations                                     # Briefing -> Ontology -> Workshop -> Audit
omni-one export --demo --out briefing.csv               # Export briefing CSV
omni-one evaluate --n 500                               # 500-record deterministic bypass benchmark
omni-one serve --port 5003                              # Serve FastAPI (/api/docs) + Zero-CDN PWAs
```

---

## 2. FastAPI HTTP Routes (`omni-one serve --port 5003`)

Interactive OpenAPI docs run locally at `/api/docs`.

### Seller OS, VCP Proofs & Adoption Endpoints

| Method & Route | Purpose |
|---|---|
| `POST /api/v1/seller/close` | Run Daily Close (`{demo, folder, shop, locale, seed, cash_budget_usd, remember, include_full_proof}`) |
| `POST /api/v1/seller/close/upload` | **Zero-retention multipart upload** (CSVs, DMs, invoice photos; ephemeral temp dir wiped before return) |
| `GET /api/v1/seller/close.csv` | Download accountant-ready `close.csv` (`?demo=true&seed=42&shop=...&locale=en`) |
| `POST /api/v1/seller/verify` | Cryptographically verify `{close, proof}` or `{close_dir, folder, recompute}` |
| `POST /api/v1/seller/prove` | Issue a zero-PII selective-disclosure Merkle certificate (`{claim_id, proof/close_dir}`) |
| `POST /api/v1/seller/simulate` | Run deterministic What-If simulator & working-capital reorder knapsack |
| `GET /api/v1/seller/history` | Longitudinal close history, hash-chain verification, streak & cost catalog (`?shop=...&limit=30`) |
| `POST /api/v1/seller/briefing` | Seller OS briefing (`{demo, folder, seed}`) |
| `POST /api/v1/seller/photo` | Single invoice/product photo OCR + COGS extraction (multipart upload) |
| `GET /api/v1/seller/scenarios` | Static registry of all 12 seller scenarios + thresholds |
| `POST /api/v1/seller/scenarios/run` | Execute all 12 scenarios → Workshop queue + Governance audit |
| `POST /api/v1/seller/operations` | Full methodology loop (`briefing -> ontology -> workshop -> AIP -> audit`) |
| `GET /api/v1/seller/export.csv` | Download briefing CSV |

### Domain Closes, Pipeline, Vision & Ops Routes

| Method & Route | Purpose |
|---|---|
| `POST /api/v1/auto/close` | Auto-sniff folder → run matching closes |
| `POST /api/v1/pipeline/close` · `POST /api/v1/analyze` | Pipeline close bundle / raw 4-layer batch analysis |
| `POST /api/v1/vision/close` · `POST /api/v1/vision/analyze` · `GET /api/v1/vision/demo` | Local Tesseract OCR + OpenCV chart extraction |
| `POST /api/v1/micro/close` · `POST /api/v1/micro/briefing` | Micro-biz daily ritual |
| `POST /api/v1/revenue/close` · `POST /api/v1/revenue/health` | RevOps pipeline close & health scoring |
| `POST /api/v1/ops/close` · `POST /api/v1/returns/close` · `POST /api/v1/cashflow/close` | Methodology, returns & cashflow closes |
| `POST /api/v1/reputation/close` · `POST /api/v1/forecast/close` · `POST /api/v1/rollup/close` | Reputation, forecast & multi-shop rollup closes |
| `GET /health` · `GET /metrics` · `GET /api/v1/openapi-tags` | Liveness, Prometheus counters & capability catalog |
| `GET /api/v1/admin/services` · `POST /api/v1/admin/clear-cache` | Admin routes (require `X-API-Key` or `Bearer` token; fail closed) |

---

## 3. Python SDK (`OmniOneClient`)

The exact same Python API runs **in-process with zero server** (`OmniOneClient.local()`) or against a live FastAPI server (`OmniOneClient("http://127.0.0.1:5003")`):

```python
from omni_one.client import OmniOneClient
from omni_one.packs.tax_cash_reserve import compute_tax_cash_reserve
from omni_one.core.proof import build_close_proof, prove_claim, verify_claim_disclosure

# 1. Zero-server local client ($0, offline)
client = OmniOneClient.local()
close = client.close(demo=True, shop="Maya's Handmade")
print(close["headline"])
# Profit $169.09 (61.7%) · $102.75 at risk in 3 angry messages · 1 reorder(s) TODAY · 0 leak(s) to plug

# 2. Pure-sidecar Safe-to-Spend Tax & Restock Vault
vault = compute_tax_cash_reserve(close, income_tax_rate_pct=25.0)
print(f"Tax Vault: ${vault['total_tax_reserve_usd']:.2f} · Safe to Spend: ${vault['safe_to_spend_from_period_usd']:.2f}")

# 3. Counterfactual What-If simulation + working-capital budget cap
sim = client.simulate_profit(demo=True, price_change_pct=5.0, cogs_reduction_pct=10.0, cash_budget_usd=60.0)
print("Projected profit:", sim["projected"]["true_profit"])

# 4. Selective-disclosure Merkle certificate (prove profit only)
full_proof = build_close_proof(close)
cert = prove_claim(full_proof, "kpi:true_profit")
assert verify_claim_disclosure(cert)["verified"] is True

# 5. Live HTTP client (same methods!)
remote = OmniOneClient("http://127.0.0.1:5003")
assert remote.health()["status"] == "alive"
```

All SDK methods: `.close()`, `.verify_close()`, `.simulate_profit()`, `.close_history()`, `.briefing_demo()`, `.briefing_folder()`, `.scenarios_run()`, `.operations()`, `.export_csv()`, `.analyze()`, `.auto()`, `.pipeline_close()`, `.vision_close()`, `.micro_close()`, `.revops_close()`, `.ops_close()`, `.returns_close()`, `.cashflow_close()`, `.reputation_close()`, `.forecast_close()`, `.rollup_close()`, `.health()`.

---

## 4. 30-Second Quick Fixes

| Issue | Instant Fix |
|---|---|
| **`omni-one: command not found`** | Activate your virtualenv or run `pip install -e .` from the repo root (or prefix with `PYTHONPATH=src python3 -m omni_one.cli`). |
| **`Folder not allowed` on `--folder` / API** | Move your shop folder inside `./data/inbox/` or `/tmp/my_shop/`, or export `ALLOWED_ROOT=/path/to/your/root`. |
| **Invoice photo OCR skipped** | Install free local Tesseract: `brew install tesseract` (macOS) or `sudo apt-get install tesseract-ocr` (Ubuntu/Debian). Verify with `omni-one doctor`. |
| **Browser verifier on `file://` Safari/Firefox** | Works automatically! `web/accountant/app.js` detects missing `crypto.subtle` and falls back to its built-in Pure-JS FIPS 180-4 SHA-256 verifier. |
| **DuckDB lock warning with `watch` + MCP running** | Safe by design: `LocalStore` uses lock-free atomic JSON snapshots (`data/latest/<shop>/` and `data/checklists/`) for concurrent readers and retries/degrades cleanly. |
| **Want to verify the whole repo locally** | Run `make test` (full Python suite), `python3 web/close/tests_smoke.py`, and `python3 web/accountant/tests_smoke.py`. |

---

← [Back to Wiki Hub](./README.md)
