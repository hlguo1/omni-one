# Contributing to Omni-One (v3.4)

Thanks for helping build local-first, cryptographically verifiable financial intelligence for small shops and independent operators. Every contribution upholds four core promises: **$0 default, offline-first, exact `Decimal` math with `[file:line]` citations, and zero LLM arithmetic.**

Read [`ARCHITECTURE.md`](ARCHITECTURE.md) first — it takes 3 minutes and explains the Quad-Facade boundaries, Pure-Sidecar Isolation contract, and non-negotiable platform invariants.

---

## 1. 60-Second Local Dev Setup

Prerequisites: **Python 3.10–3.12**, **Node.js 18+** (for `@omni-one/sdk-ts` and generated TS contract checks), and optionally `tesseract-ocr` for offline receipt vision tests.

```bash
git clone https://github.com/hlguo1/omni-one.git
cd omni-one

# Minimal $0 runtime + dev toolchain (pytest, ruff, mypy, pre-commit)
pip install -r requirements-seller.txt
pip install -e ".[dev]"

# Verify toolchain versions
python3 --version && pytest --version && ruff --version && mypy --version && node --version

# Run the full offline quality gate ($0, mock LLM, no network)
make verify

# Run the Seller OS golden KPI demo ($274.00 GMV / $169.09 True Profit / 61.7%)
make demo
```

See all available developer workflows with `make help`.

---

## 2. Commit Email Requirement (Required Before Your First PR)

Stale-branch notices are routed to the branch creator's commit email. Set a real, deliverable address before committing:

```bash
git config user.name "Your Name"
git config user.email "you@example.com"
```

Add and verify that same address at [github.com/settings/emails](https://github.com/settings/emails). Do **not** commit with an `@users.noreply.github.com` address — the `commit-email` CI workflow fails PRs with unverified or noreply author emails. If you already pushed commits with a noreply email, rewrite them before opening your PR (`git commit --amend --reset-author --no-edit` or `git rebase -i`).

---

## 3. Quad-Facade Extension Playbook

When adding a **new deterministic sidecar engine** to Omni-One, wire every surface consistently so MCP AI copilots, CLI users, HTTP integrators, Python/TS SDK consumers, benchmarks, property proofs, and browser PWAs stay in 100% parity:

- [ ] **1. Pure Deterministic Engine (`src/omni_one/packs/<engine>.py`)**
  - Pure stdlib Python using exact `Decimal` integer minor units (`ROUND_HALF_UP`) and `fractions.Fraction` Hamilton largest-remainder apportionment where allocating shared totals ([`ADR-0010`](docs/adr/0010-exact-apportionment-and-zero-penny-drift.md)).
  - **Zero input mutation** — never mutate caller dicts/lists or `close_accounting_payload(close)` ([`ADR-0002`](docs/adr/0002-pure-sidecar-contract-stability.md)).
  - **Strict numeric hygiene** — reject `NaN`, `Inf`, `-Inf`, and `bool` scalars; zero LLM arithmetic ([`ADR-0001`](docs/adr/0001-zero-llm-arithmetic.md)).
  - Expose explicit conservation flags (e.g. `*_conservation_verified: True`, `0c` drift), verbatim `[file:line]` citations, and deterministic `--demo` fixture data (`seed=42`).
  - If emitting HTML, enforce zero-CDN strict CSP (`default-src 'none'; style-src 'unsafe-inline'; img-src data:;`) and `html.escape(..., quote=True)` on every interpolated field.
  - If touching buyer identifiers, pseudonymize via salted SHA-256 (`cust_<12hex>`) and stamp `"pii_redacted": True`.
- [ ] **2. MCP Surface (`src/omni_one/mcp/` & `src/omni_one/mcp_server.py`)**
  - Add tool handler + strict JSON Schema in `src/omni_one/mcp/tools.py`.
  - Add concrete `omni://` resource in `src/omni_one/mcp/resources.py` (and prompt in `src/omni_one/mcp/prompts.py` if appropriate).
  - Verify `src/omni_one/mcp_server.py` facade parity and `make mcp-inspect`.
- [ ] **3. CLI Surface (`src/omni_one/cli_commands/` & `src/omni_one/cli.py`)**
  - Add the Typer subcommand in `src/omni_one/cli_commands/sidecars.py` supporting `--demo`, `--json`, and optional `--html-out` / format flags.
  - Keep `src/omni_one/cli.py` thin (`< 0.25s` cold import, lossless Typer completion introspection).
- [ ] **4. REST API Surface (`src/omni_one/api/routes/` & `src/omni_one/api/ops.py`)**
  - Register `POST /api/v1/seller/<engine>` in `src/omni_one/api/routes/seller_sidecars.py` (attaching strict `Content-Security-Policy` headers for HTML responses).
  - Record release capability metadata in `src/omni_one/api/routes/meta.py` while **strictly preserving** `len(COUNTERS) == 20`, `len(OPENAPI_TAGS) == 9`, `len(DOMAIN_CLOSES) == 12`, `GET /health` `"version": "1.0.0"`, and `GET /` → `307 /close/`.
- [ ] **5. Python SDK (`src/omni_one/sdk/` & `src/omni_one/client.py`)**
  - Add typed local + HTTP method parity in `src/omni_one/sdk/finance_sidecars.py` or `src/omni_one/sdk/ops_sidecars.py`.
  - Maintain **`0 # type: ignore`**, PEP 561 [`src/omni_one/py.typed`](src/omni_one/py.typed) annotations, and `mypy` cleanliness.
- [ ] **6. TypeScript SDK (`sdks/ts/`)**
  - Add typed request/response interfaces and `fetch`-only client method in `sdks/ts/src/index.ts`.
  - Add offline mock-fetch tests (default args, conservation assertions, 429 retry, 400 fast-fail) in `sdks/ts/tests/run.mjs`.
- [ ] **7. Deterministic Benchmarks (`benchmarks/`)**
  - Add a repeatable workload (supporting both full and `--quick` modes) in [`benchmarks/bench_suite.py`](benchmarks/bench_suite.py) and update [`docs/BENCHMARKS.md`](docs/BENCHMARKS.md).
- [ ] **8. Unit Tests & Algebraic Property Proofs (`tests/unit/`)**
  - Add comprehensive unit tests in `tests/unit/test_<engine>.py` (happy path, demo snapshot, conservation, edge cases, `NaN`/`Inf`/`bool` rejection, zero mutation).
  - Add seedable randomized property trials to `tests/unit/test_property_invariants_v3.py`.
- [ ] **9. ADR & Documentation (`docs/adr/`, `ARCHITECTURE.md`, `docs/wiki/`, `CHANGELOG.md`)**
  - For material architectural additions or math contracts, add a numbered ADR under `docs/adr/` and index it in [`docs/adr/README.md`](docs/adr/README.md).
  - Update [`ARCHITECTURE.md`](ARCHITECTURE.md), relevant handbooks in [`docs/wiki/README.md`](docs/wiki/README.md), and [`CHANGELOG.md`](CHANGELOG.md).
- [ ] **10. Browser PWA / Showcase UI (`web/`)**
  - Wire interactive studio views in `web/close/`, `web/accountant/`, or `web/index.html` using **zero external CDNs, zero external fonts, and pure CSS/inline SVG**.
  - Update offline smoke suites (`web/close/tests_smoke.py`, `web/accountant/tests_smoke.py`, `tests/unit/test_web_ui.py`) and verify `0px` mobile horizontal overflow.

---

## 4. One-Command Quality Gate

Before opening or updating a PR, run **`make verify`** — it executes every blocking static, docs, SDK, PWA, MCP, and pytest gate offline:

```bash
make verify
```

### Gate Breakdown

| Target / Command | What It Enforces |
|---|---|
| `make lint` | `ruff check src tests scripts benchmarks` (line length `110`, target `py310`, `0` errors) |
| `make typecheck` | `mypy src/omni_one benchmarks/bench_suite.py` (`check_untyped_defs = true`, PEP 561 `py.typed`, `0` errors) |
| `make docs-check` | `python3 scripts/check_docs_links.py` (`0` broken relative Markdown links or assets; `make check-docs` alias preserved) |
| `make sdk-check` | `node sdks/ts/tests/run.mjs && node sdks/gen/typescript/tests/contract.mjs && python3 sdks/gen/regen.py` (`REGEN PASS`) |
| `make pwa-smoke` | `PYTHONPATH=src python3 web/close/tests_smoke.py && PYTHONPATH=src python3 web/accountant/tests_smoke.py` |
| `make mcp-inspect` | `PYTHONPATH=src python3 -m omni_one.cli mcp inspect` (8/8 JSON-RPC 2.0 protocol + VCP checks) |
| `make test` | `PYTHONPATH=src python3 -m pytest tests/unit tests/integration sdks/gen/python/tests/ -W error::DeprecationWarning:omni_one -q` |
| `make bench` | `PYTHONPATH=src python3 benchmarks/bench_suite.py --quick` (`make bench-full` for full distributions) |

### Additional CI & UI Checks

- **Cold-import & zero-warning probe** (must stay `< 0.25s`):
  ```bash
  PYTHONPATH=src python3 -W error::UserWarning -W error::DeprecationWarning:omni_one \
    -c "import time; t0=time.perf_counter(); import omni_one; dt=time.perf_counter()-t0; print(f'cold import: {dt:.4f}s'); assert dt < 0.25"
  ```
- **Playwright 0px mobile horizontal overflow check** (required whenever touching `web/` HTML/CSS/JS):
  Start the local app (`make serve`) and verify at mobile viewport (`390x844`) across `/close/`, `/accountant/`, and `/index.html` that `document.documentElement.scrollWidth <= window.innerWidth` (`0px` overflow) with zero console errors and zero failed external requests.

---

## 5. Hard Guardrails — NEVER Do These

1. **NEVER hand-edit `sdks/gen/*_generated.*`.**
   The generated Python, TypeScript, and Go clients under [`sdks/gen/`](sdks/gen/README.md) are read-only artifacts governed by `sdks/gen/openapi_snapshot.json` and validated by `python3 sdks/gen/regen.py`. Always verify `REGEN PASS` via `make sdk-check`.
2. **NEVER commit decorative raster JPEG photography** to `web/` or documentation.
   Omni-One's UI and docs use crisp inline SVGs, pure semantic CSS, and live interactive HTML artifacts — zero raster JPEG assets, zero external CDNs, and zero Google Fonts.
3. **NEVER compute money with floating-point approximations or delegate math to an LLM.**
   Keep core + Seller OS runnable on `requirements-seller.txt` (`$0` default); heavy dependencies belong in `[project.optional-dependencies]` in [`pyproject.toml`](pyproject.toml).
4. **NEVER break golden seed-42 KPIs or silent-mutate caller inputs.**
   `GMV $274.00`, `True Profit $169.09`, `61.7%` margin, and `close_accounting_payload(close)` must remain bit-for-bit stable.
5. **NEVER create phantom Workshop tasks or uncited numbers.**
   Queue Workshop actions strictly from Ontology objects and attach verbatim `[file:line]` citations to user-facing metrics.

---

## 6. PR Checklist

- [ ] `make verify` passes locally (`lint`, `typecheck`, `docs-check`, `sdk-check`, `pwa-smoke`, `mcp-inspect`, `test` with `-W error::DeprecationWarning:omni_one`)
- [ ] `make bench` sanity-checked if touching hot paths (`core/proof.py`, ingest, ledger, diff, sidecars)
- [ ] Added/updated unit tests + randomized property proofs in `tests/unit/test_property_invariants_v3.py`
- [ ] Updated [`docs/adr/README.md`](docs/adr/README.md) / [`ARCHITECTURE.md`](ARCHITECTURE.md) / `docs/` / [`CHANGELOG.md`](CHANGELOG.md) as appropriate
- [ ] Verified no hand-edits to `sdks/gen/*_generated.*` and zero decorative JPEG images
- [ ] Playwright `0px` mobile horizontal overflow verified if modifying `web/`
- [ ] No secrets, no absolute machine paths, no `__pycache__`
- [ ] Commit author email is real and verified (not `@users.noreply.github.com`)

---

## 7. Releases, Security & Code of Conduct

- **Architecture deep dive:** [`ARCHITECTURE.md`](ARCHITECTURE.md) and [`docs/SCENARIOS.md`](docs/SCENARIOS.md)
- **Security disclosures:** Never file public issues for vulnerabilities — see [`SECURITY.md`](SECURITY.md)
- **Release process (maintainers):** Bump [`pyproject.toml`](pyproject.toml), update [`CHANGELOG.md`](CHANGELOG.md), and tag `vX.Y.Z` after CI + Docker + golden-KPI gates pass.
- **Code of Conduct:** Be kind and constructive. See [`CODE_OF_CONDUCT.md`](CODE_OF_CONDUCT.md). Violations → open an issue titled `[CoC]`.
