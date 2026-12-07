"""Omni-One modular Python SDK package (`omni_one.sdk`).

Composes `OmniOneClient` from four cohesive, strictly typed mixin modules
sharing `OmniOneTransportBase` with 100% local/HTTP parity and deferred heavy
imports:
  - `omni_one.sdk.transport`: `OmniOneTransportBase` / `OmniOneTransportMixin`
  - `omni_one.sdk.core_closes`: `CoreClosesMixin` (Seller OS + 12 domain closes)
  - `omni_one.sdk.finance_sidecars`: `FinanceSidecarsMixin` (VCP proof, ledger, diff, audit packet, FX)
  - `omni_one.sdk.ops_sidecars`: `OpsSidecarsMixin` (sentinel, notify, fees, portfolio, runway, cohorts, tax-season, pricing, landed-cost, dead-stock)
"""
from __future__ import annotations

from omni_one.sdk.core_closes import CoreClosesMixin
from omni_one.sdk.finance_sidecars import FinanceSidecarsMixin
from omni_one.sdk.ops_sidecars import OpsSidecarsMixin
from omni_one.sdk.transport import OmniOneTransportBase, OmniOneTransportMixin


class OmniOneClient(
    OpsSidecarsMixin,
    FinanceSidecarsMixin,
    CoreClosesMixin,
    OmniOneTransportBase,
):
    """Omni-One $0 local-first Python SDK client (in-process or HTTP).

    Works against a live Omni-One HTTP API (`httpx`) or fully in-process via
    `OmniOneClient.local()` with zero external network dependencies.
    """


__all__ = [
    "CoreClosesMixin",
    "FinanceSidecarsMixin",
    "OmniOneClient",
    "OmniOneTransportBase",
    "OmniOneTransportMixin",
    "OpsSidecarsMixin",
]
