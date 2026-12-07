# Contributing to Omni-One

Thanks for helping make local-first intelligence useful. We optimize for: **$0 default, offline-first, cited, audited.**

## 60-second setup

```bash
git clone https://github.com/hlguo1/omni-one.git
cd omni-one
pip install -r requirements-seller.txt   # minimal $0
# or: pip install -e ".[dev]"
make test        # 850+ unit & integration tests, offline
make demo        # Seller OS demo, golden KPIs
```

## Notification email (required before your first PR)

Stale-branch notices go to the branch creator's commit email. Set a real,
deliverable address before you commit:

```bash
git config user.name "Your Name"
git config user.email "you@example.com"
```

Then add and verify the same address at
[github.com/settings/emails](https://github.com/settings/emails). The bot only
emails addresses that GitHub has verified and linked to your account. Do **not**
use an `@users.noreply.github.com` address — GitHub cannot deliver mail to it,
and the cleanup bot will skip your branch (or route it to the maintainer
fallback).

If you already pushed with a throwaway or noreply address, rewrite your branch
before opening the PR (`git commit --amend --reset-author --no-edit`, or
`git rebase -i` for multiple commits). The `commit-email` CI check fails PRs
whose human-authored commits use a noreply or unverified address.

The cleanup bot emails on days 12–14 of branch inactivity and deletes on day
15 unless you comment `/opt-out` on the tracking issue.

## How to contribute

1. **Find an issue** — look for `good first issue` / `help wanted`. Seller OS scenarios ([`docs/SCENARIOS.md`](docs/SCENARIOS.md)) and our [Architecture Decision Records (`docs/adr/`)](docs/adr/README.md) are the best entry points.
2. **Branch**: `git checkout -b feat/<short-name>`
3. **Code style & typing**: line length 110 (`ruff`), `pre-commit run --all-files`. Omni-One ships a [PEP 561](https://peps.python.org/pep-0561/) marker (`src/omni_one/py.typed`) and enforces `mypy` with strict `check_untyped_defs = true` across `src/omni_one/`. Annotate new public functions and keep `make typecheck` at zero errors.
4. **Tests required**: every fix/feature needs a unit or integration test in `tests/unit/` or `tests/integration/` (currently 850+ offline tests). Run `make test` (`PYTHONPATH=src python3 -m pytest tests/unit tests/integration -q`).
5. **Architecture Decision Records (`docs/adr/`)**: review [`docs/adr/README.md`](docs/adr/README.md) before changing accounting math, VCP cryptography, sidecar contracts, or concurrency. Material design changes should include a new numbered ADR under `docs/adr/`.
6. **Determinism rule**: no wall-clock randomness in parsers/scenarios. Pass `seed=` explicitly. Stable IDs for Workshop decisions (idempotent reruns must not duplicate).
7. **$0 rule**: new deps must be optional. Core + Seller OS run with `requirements-seller.txt` only. Heavy deps go in `[project.optional-dependencies]`.
8. **Evidence rule**: user-facing numbers must carry `file:line` citations. No phantom Workshop tasks — queue only FROM ontology objects.

## Quality gates & developer commands

| Command | What it verifies |
| --- | --- |
| `make test` | Full offline unit + integration suite (850+ tests, mock LLM, `$0.0` budget) |
| `make lint` | Blocking `ruff check src tests scripts benchmarks`, `mypy src/omni_one`, and `compileall` |
| `make typecheck` | `mypy src/omni_one` with strict `check_untyped_defs = true` (PEP 561 `py.typed`) |
| `make bench` | Deterministic micro-benchmark suite (`benchmarks/bench_suite.py`; see [`docs/BENCHMARKS.md`](docs/BENCHMARKS.md)) |
| `make check-docs` | Zero-dependency internal Markdown link & asset validation (`scripts/check_docs_links.py`) |

## PR checklist

- [ ] `make test` passes locally (850+ offline tests)
- [ ] `make lint` passes (`ruff` + `mypy` strict `check_untyped_defs` + `compileall`)
- [ ] `make check-docs` passes (all relative Markdown links & assets valid)
- [ ] `make bench` sanity-checked if touching hot paths (`proof.py`, ingest, ledger, diff)
- [ ] Added/updated tests (and a new ADR in [`docs/adr/`](docs/adr/README.md) if changing core architecture)
- [ ] Updated docs if user-facing (`docs/`, `README.md`, `CHANGELOG.md` under Unreleased)
- [ ] No secrets, no absolute paths, no `__pycache__`
- [ ] Commit author email is real and verified (not `@users.noreply.github.com`)

## Project layout

- `src/omni_one/core/` — 4-layer deterministic pipeline (ingest → statistical → ML features → gated LLM) + VCP proof kernel (`proof.py`) + local vision (`vision.py`)
- `src/omni_one/engine/` — Foundry / Ontology / Workshop / AIP / Governance / Apollo / Gotham ($0 methodology)
- `src/omni_one/packs/` — Seller OS (`seller_os.py`, `seller_close.py`, `seller_scenarios.py`), pure sidecars (`accounting_ledger.py`, `close_diff.py`, `tax_cash_reserve.py`, `proof_card.py`, `digest_html.py`)
- `src/omni_one/api/fastapi_app.py` — REST API: `/api/v1/seller/*`, `/vision/*`, `/analyze`
- `src/omni_one/cli.py` — `omni-one` CLI; `src/omni_one/client.py` — typed Python SDK (PEP 561 `src/omni_one/py.typed`); `src/omni_one/mcp_server.py` — MCP server
- `docs/adr/` — Architecture Decision Records; `docs/wiki/` — Dual-audience Wiki; `benchmarks/` — deterministic performance suite
- `scripts/` — demos, E2E, and hygiene checks (`check_docs_links.py`); `web/` — zero-build UI & Accountant Workbench; `examples/` — sample shop folders

## Release

Maintainers: bump `pyproject.toml` version, add `CHANGELOG.md` entry, tag `vX.Y.Z`. CI builds Docker + runs golden-KPI check.

## Code of Conduct

Be kind. See [`CODE_OF_CONDUCT.md`](CODE_OF_CONDUCT.md). Violations → open an issue titled `[CoC]`.
