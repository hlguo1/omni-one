.DEFAULT_GOAL := help

.PHONY: help install install-dev demo close auto closes briefing scenarios \
	test test-parallel test-all test-cov e2e eval serve docker \
	lint typecheck docs-check check-docs sdk-check pwa-smoke mcp-inspect \
	bench bench-full verify format doctor clean

PY ?= python3
SRC = PYTHONPATH=src
LOCALE ?= en

help: ## Show available developer targets
	@printf "Omni-One v4.1 Developer Targets:\n\n"
	@awk 'BEGIN {FS = ":.*## "} /^[a-zA-Z0-9_.-]+:.*## / {printf "  %-14s %s\n", $$1, $$2}' $(MAKEFILE_LIST)

install: ## Install minimal $0 runtime dependencies + editable package
	pip install -r requirements-seller.txt
	pip install -e .

install-dev: ## Install full dev + offline vision dependencies
	pip install -r requirements-seller.txt
	pip install -e ".[dev,vision]"

demo: ## Run Seller OS demo verifying golden KPIs ($274.00 / $169.09)
	$(SRC) $(PY) scripts/demo_seller_os.py --folder /tmp/seller_demo

close: ## Build a demo Daily Close + VCP v1 proof bundle
	$(SRC) $(PY) -m omni_one.cli close --demo --out ./close_today --locale $(LOCALE)

auto: ## Run Auto Close folder sniffer on demo data
	$(SRC) $(PY) -m omni_one.cli auto --out ./auto_today

closes: ## Run vertical domain closes (returns, cashflow, reputation, forecast, rollup)
	$(SRC) $(PY) -m omni_one.cli returns-close --out /tmp/closes/returns
	$(SRC) $(PY) -m omni_one.cli cashflow-close --out /tmp/closes/cashflow
	$(SRC) $(PY) -m omni_one.cli reputation-close --out /tmp/closes/reputation
	$(SRC) $(PY) -m omni_one.cli forecast-close --out /tmp/closes/forecast
	$(SRC) $(PY) -m omni_one.cli rollup-close --out /tmp/closes/rollup

briefing: ## Print Seller OS morning briefing demo
	$(SRC) $(PY) -m omni_one.cli briefing --demo

scenarios: ## Run all 12 deterministic seller scenarios on demo data
	$(SRC) $(PY) -m omni_one.cli scenarios --demo

lint: ## Run Ruff linter across src, tests, scripts, and benchmarks
	ruff check src tests scripts benchmarks

typecheck: ## Run Mypy static typecheck (strict check_untyped_defs)
	mypy src/omni_one benchmarks/bench_suite.py

docs-check: ## Validate relative Markdown links and assets
	$(PY) scripts/check_docs_links.py

check-docs: docs-check ## Alias for docs-check (backward-compatible)

sdk-check: ## Verify @omni-one/sdk-ts, generated TS contracts, and sdks/gen regen
	node sdks/ts/tests/run.mjs && node sdks/gen/typescript/tests/contract.mjs && $(PY) sdks/gen/regen.py

pwa-smoke: ## Run offline smoke suites for Portal, Close and Accountant
	$(SRC) $(PY) web/close/tests_smoke.py && $(SRC) $(PY) web/accountant/tests_smoke.py
	node --test web/close/report.test.js web/assets/scenarios.test.js

mcp-inspect: ## Inspect live MCP JSON-RPC 2.0 server (tools, resources, prompts, VCP)
	$(SRC) $(PY) -m omni_one.cli mcp inspect

test: ## Run unit, integration, and generated Python SDK tests (0 omni_one DeprecationWarnings)
	$(SRC) $(PY) -m pytest tests/unit tests/integration sdks/gen/python/tests/ -W error::DeprecationWarning:omni_one -q

test-parallel: ## Run unit, integration & SDK tests across 2 deterministic stdlib parallel shards
	$(SRC) $(PY) -c 'import concurrent.futures, os, pathlib, shutil, subprocess, sys, tempfile, time; \
roots = ["tests/unit", "tests/integration", "sdks/gen/python/tests"]; \
files = sorted({str(p) for r in roots for p in pathlib.Path(r).rglob("test_*.py")}, key=lambda s: (-os.path.getsize(s), s)); \
shards, weights = [[], []], [0, 0]; \
[ (idx := 0 if weights[0] <= weights[1] else 1, shards[idx].append(f), weights.__setitem__(idx, weights[idx] + os.path.getsize(f))) for f in files ]; \
t0 = time.perf_counter(); \
run_shard = lambda i: (lambda td: (subprocess.run([sys.executable, "-m", "pytest", *shards[i], "-W", "error::DeprecationWarning:omni_one", "-q"], env={**os.environ, "OMNI_DATA_DIR": td, "DUCKDB_PATH": os.path.join(td, "omni.duckdb"), "AUDIT_PATH": os.path.join(td, "audit.jsonl")}, capture_output=True, text=True), td))(tempfile.mkdtemp(prefix=f"omni-shard-{i+1}-")); \
ex = concurrent.futures.ThreadPoolExecutor(max_workers=2); \
res = list(ex.map(run_shard, [0, 1])); ex.shutdown(wait=True); \
[ (print(f"=== Shard {i+1}/2 ({len(shards[i])} files, rc={p.returncode}) ==="), print(p.stdout, end=""), print(p.stderr, end="", file=sys.stderr), shutil.rmtree(td, ignore_errors=True)) for i, (p, td) in enumerate(res) ]; \
print(f"test-parallel finished in {time.perf_counter() - t0:.2f}s ({len(files)} test files across 2 shards)"); \
sys.exit(0 if all(p.returncode == 0 for p, _ in res) else 1)'

test-all: test sdk-check ## Run Python test suite plus TypeScript and codegen SDK checks

test-cov: ## Run unit + integration tests with line coverage report
	$(SRC) $(PY) -m pytest tests/unit tests/integration -q --cov=src/omni_one --cov-report=term-missing

bench: ## Run quick deterministic benchmark suite (--quick)
	$(SRC) $(PY) benchmarks/bench_suite.py --quick

bench-full: ## Run full deterministic benchmark suite across all engines
	$(SRC) $(PY) benchmarks/bench_suite.py

verify: lint typecheck docs-check sdk-check pwa-smoke mcp-inspect test ## Run full one-command pre-PR quality gate

e2e: ## Run offline core methodology and Seller OS E2E checks
	$(SRC) $(PY) scripts/e2e_core_methodology.py --out /tmp/e2e_method
	$(SRC) $(PY) scripts/demo_seller_os.py --folder /tmp/seller_demo | grep -E "GMV|True Profit|Stockout|Daily close"

eval: ## Run deterministic core evaluation harness (n=500)
	$(SRC) $(PY) -m omni_one.core.eval_harness --n 500

serve: ## Start local FastAPI server + zero-CDN PWAs on port 5003
	$(SRC) $(PY) -m omni_one.cli serve --port 5003

docker: ## Build Docker image, start Compose stack, and probe /health
	docker build -t omni-one:latest .
	docker compose up -d
	sleep 3
	curl -sf http://localhost:5003/health | head -c 300; echo

format: ## Auto-fix Ruff lint issues
	ruff check --fix src tests scripts benchmarks || true

doctor: ## Run environment and installation diagnostics
	$(SRC) $(PY) -m omni_one.cli doctor

clean: ## Remove Python caches, coverage files, and temp demo outputs
	find . -name "__pycache__" -type d -prune -exec rm -rf {} + 2>/dev/null || true
	rm -rf /tmp/seller_demo /tmp/e2e_method /tmp/e2e .coverage htmlcov
