"""Backward-compatible facade over `omni_one.sdk.ops` and `omni_one.sdk.renderers`."""
from __future__ import annotations

from omni_one.sdk.ops import (
    CommerceOpsMixin,
    CorporateOpsMixin,
    InstitutionalOpsMixin,
)
from omni_one.sdk.renderers import (
    _dict_or_empty,
    _fmt_money_usd,
    _fmt_pct_opt,
    _fmt_ratio_opt,
    _render_board_pack_terminal,
    _render_cap_table_terminal,
    _render_debt_covenants_terminal,
    _render_intercompany_terminal,
    _render_inventory_costing_terminal,
    _render_lease_accounting_terminal,
    _render_rev_rec_terminal,
    _render_tax_provision_terminal,
    _render_treasury_sweep_terminal,
    _render_valuation_terminal,
)


class OpsSidecarsMixin(
    InstitutionalOpsMixin,
    CorporateOpsMixin,
    CommerceOpsMixin,
):
    """Unified operational, corporate, and institutional sidecars SDK mixin."""


__all__ = [
    "CommerceOpsMixin",
    "CorporateOpsMixin",
    "InstitutionalOpsMixin",
    "OpsSidecarsMixin",
    "_dict_or_empty",
    "_fmt_money_usd",
    "_fmt_pct_opt",
    "_fmt_ratio_opt",
    "_render_board_pack_terminal",
    "_render_cap_table_terminal",
    "_render_debt_covenants_terminal",
    "_render_intercompany_terminal",
    "_render_inventory_costing_terminal",
    "_render_lease_accounting_terminal",
    "_render_rev_rec_terminal",
    "_render_tax_provision_terminal",
    "_render_treasury_sweep_terminal",
    "_render_valuation_terminal",
]
