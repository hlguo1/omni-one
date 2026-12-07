"""
Omni-One Python SDK — $0 local-first client (backward-compatible facade over `omni_one.sdk`).
Works against live API (httpx) or in-process (no server needed).

  from omni_one.client import OmniOneClient
  c = OmniOneClient.local()          # in-process, no HTTP
  print(c.briefing_demo()["kpis"])   # GMV 274.00 / profit 169.09

  c = OmniOneClient("http://localhost:5003")
  c.briefing_demo(); c.scenarios_run(demo=True); c.health()

Modular SDK domain mixins composed in `omni_one.sdk`:
  - `omni_one.sdk.transport`: `OmniOneTransportBase` / `OmniOneTransportMixin`
    (`__init__`, `local`, `is_local`, `_headers`, `_post`, `_post_text`, `_get`,
    `_local_close_and_proof`) with deferred `httpx` and pack imports.
  - `omni_one.sdk.core_closes`: `CoreClosesMixin` (Seller OS briefing/scenarios/
    operations/analyze/health/export_csv, daily `close`, 10 domain closes
    `pipeline_close`..`rollup_close`, and `auto`).
  - `omni_one.sdk.finance_sidecars`: `FinanceSidecarsMixin` (`verify_close`,
    `simulate_profit`, `close_history`, `prove_claim`, `tax_cash_reserve`,
    `morning_digest_html`, `checklist`, `accounting_ledger`, `diff_closes`,
    `audit_packet`, `verify_audit_packet`, `fx_normalize`).
  - `omni_one.sdk.ops_sidecars`: `OpsSidecarsMixin` (`margin_sentinel`,
    `notify_payload`, `fee_audit`, `consolidate_portfolio`, `simulate_cash_runway`,
    `analyze_cohorts`, `reconcile_tax_season`, `optimize_pricing`,
    `compute_landed_costs`, `analyze_dead_stock`).

Preserves 100% backward compatibility for `from omni_one.client import OmniOneClient`
and `import omni_one.client` with zero cold-import regressions.
"""
from __future__ import annotations

from omni_one.sdk import (
    CoreClosesMixin as CoreClosesMixin,
)
from omni_one.sdk import (
    FinanceSidecarsMixin as FinanceSidecarsMixin,
)
from omni_one.sdk import (
    OmniOneClient,
)
from omni_one.sdk import (
    OmniOneTransportBase as OmniOneTransportBase,
)
from omni_one.sdk import (
    OmniOneTransportMixin as OmniOneTransportMixin,
)
from omni_one.sdk import (
    OpsSidecarsMixin as OpsSidecarsMixin,
)

__all__ = ["OmniOneClient"]
