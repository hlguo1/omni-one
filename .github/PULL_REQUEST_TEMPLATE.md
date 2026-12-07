## Summary

<!-- 1–3 concise sentences: what changed, why it matters for small sellers / CPAs / local operators, and any related issue or ADR. -->

- **What:**
- **Why ($0 / offline-first / exact Decimal / audited):**
- **Related Issue / ADR:**

## Architectural Surface Impact

<!-- Check every surface touched by this PR (see ARCHITECTURE.md & CONTRIBUTING.md). -->

- [ ] Pure Sidecar Engine (`src/omni_one/packs/`)
- [ ] MCP Server (`src/omni_one/mcp/` & `src/omni_one/mcp_server.py`)
- [ ] CLI (`src/omni_one/cli_commands/` & `src/omni_one/cli.py`)
- [ ] REST API (`src/omni_one/api/routes/` & `src/omni_one/api/ops.py`)
- [ ] Python SDK (`src/omni_one/sdk/` & `src/omni_one/client.py`)
- [ ] TypeScript / Go SDK (`sdks/ts/`, `sdks/go/`)
- [ ] Browser PWA / Showcase UI (`web/close/`, `web/accountant/`, `web/index.html`)
- [ ] Deterministic Benchmarks (`benchmarks/bench_suite.py`)
- [ ] Algebraic Property Proofs (`tests/unit/test_property_invariants*.py`)
- [ ] ADR & Documentation (`docs/adr/`, `ARCHITECTURE.md`, `docs/wiki/`, `CHANGELOG.md`)

## Quality Gate Checklist

- [ ] `make verify` passes locally (`lint`, `typecheck`, `docs-check`, `sdk-check`, `pwa-smoke`, `mcp-inspect`, `test` with `-W error::DeprecationWarning:omni_one`)
- [ ] Core invariants preserved: exact `Decimal` integer minor units, non-mutation, zero LLM arithmetic, `[file:line]` citations, golden KPIs (`$274.00 / $169.09 / 61.7%`), `COUNTERS==20`, `OPENAPI_TAGS==9`, `closes==12`, `/health` `1.0.0`, `GET / -> 307 /close/`
- [ ] No hand-edits to `sdks/gen/*_generated.*` (`python3 sdks/gen/regen.py` passes `REGEN PASS`)
- [ ] Zero external CDNs, strict CSP on generated HTML, zero decorative JPEG images, and `0px` mobile horizontal overflow (if touching `web/` or HTML renderers)
- [ ] New/updated unit tests + randomized property proofs added (and `make bench` sanity-checked if touching hot paths)
- [ ] Commit author email is real and verified (not `@users.noreply.github.com`)
