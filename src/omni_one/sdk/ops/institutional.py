"""Omni-One Python SDK institutional GAAP/valuation engines mixin (cap-table, intercompany, debt-covenants, ASC 606 rev-rec, treasury-sweep, ASC 330 inventory costing, ASC 740 tax-provision, board-pack, ASC 842 leases, DCF valuation)."""
from __future__ import annotations

import math
from collections.abc import Sequence
from decimal import Decimal
from typing import Any

from omni_one.sdk.renderers import (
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
from omni_one.sdk.transport import OmniOneTransportBase


class InstitutionalOpsMixin(OmniOneTransportBase):
    """Institutional corporate finance, GAAP compliance, board governance & DCF valuation SDK methods."""

    def simulate_cap_table(
        self,
        *,
        cap_table_payload: dict[str, Any] | None = None,
        demo: bool = True,
        seed: int = 42,
        shop_name: str = "our shop",
        round_name: str = "Series A",
        pre_money_valuation_usd: float | Decimal | None = None,
        new_money_usd: float | Decimal | None = None,
        target_option_pool_pct: float | Decimal | None = None,
        exit_valuations_usd: Sequence[float | Decimal] | None = None,
        liquidation_preference_multiple: float | Decimal | None = None,
        participating_preferred: bool | None = None,
        format: str = "json",
    ) -> dict[str, Any]:
        """Simulate priced equity rounds, YC Post-Money SAFEs, convertible notes, option-pool shuffle & exit waterfalls. Local or HTTP."""
        if isinstance(seed, bool) or not isinstance(seed, int):
            raise ValueError("seed must be an integer")
        if not isinstance(demo, bool):
            raise ValueError("demo must be a boolean")
        if not isinstance(shop_name, str):
            raise ValueError("shop_name must be a string")
        if not isinstance(round_name, str):
            raise ValueError("round_name must be a string")
        if cap_table_payload is not None and not isinstance(cap_table_payload, dict):
            raise ValueError("cap_table_payload must be a dict")
        if participating_preferred is not None and not isinstance(participating_preferred, bool):
            raise ValueError("participating_preferred must be a boolean")
        if exit_valuations_usd is not None and (
            isinstance(exit_valuations_usd, (str, bytes))
            or not isinstance(exit_valuations_usd, Sequence)
        ):
            raise ValueError("exit_valuations_usd must be a sequence of numbers")

        fmt = (format or "json").strip().lower()
        if fmt not in {"json", "markdown", "terminal"}:
            raise ValueError(
                f"Unsupported cap-table format {fmt!r}. Use json|markdown|terminal."
            )

        if self.is_local:
            from omni_one.packs.cap_table import (
                format_cap_table_markdown,
            )
            from omni_one.packs.cap_table import (
                simulate_cap_table as _simulate_cap_table,
            )

            exits_arg: list[float | Decimal] | None = (
                list(exit_valuations_usd) if exit_valuations_usd is not None else None
            )
            if cap_table_payload is not None:
                res = _simulate_cap_table(
                    cap_table_payload,
                    demo=False,
                    shop_name=shop_name,
                    round_name=round_name,
                    pre_money_valuation_usd=pre_money_valuation_usd,
                    new_money_usd=new_money_usd,
                    target_option_pool_pct=target_option_pool_pct,
                    exit_valuations_usd=exits_arg,
                    liquidation_preference_multiple=liquidation_preference_multiple,
                    participating_preferred=participating_preferred,
                )
            elif demo:
                res = _simulate_cap_table(
                    None,
                    demo=True,
                    shop_name=shop_name,
                    round_name=round_name,
                    pre_money_valuation_usd=pre_money_valuation_usd,
                    new_money_usd=new_money_usd,
                    target_option_pool_pct=target_option_pool_pct,
                    exit_valuations_usd=exits_arg,
                    liquidation_preference_multiple=liquidation_preference_multiple,
                    participating_preferred=participating_preferred,
                )
            else:
                raise ValueError("Provide cap_table_payload or set demo=True.")

            if fmt == "markdown":
                out = dict(res)
                out["format"] = fmt
                out["rendered"] = str(res.get("rendered_markdown") or format_cap_table_markdown(res))
                return out
            if fmt == "terminal":
                out = dict(res)
                out["format"] = fmt
                out["rendered"] = _render_cap_table_terminal(res)
                return out
            return res

        payload: dict[str, Any] = {
            "demo": demo if cap_table_payload is None else False,
            "seed": seed,
            "shop_name": shop_name,
            "round_name": round_name,
            "format": fmt,
        }
        if cap_table_payload is not None:
            payload["cap_table_payload"] = cap_table_payload
        if pre_money_valuation_usd is not None:
            payload["pre_money_valuation_usd"] = (
                float(pre_money_valuation_usd)
                if isinstance(pre_money_valuation_usd, Decimal)
                else pre_money_valuation_usd
            )
        if new_money_usd is not None:
            payload["new_money_usd"] = (
                float(new_money_usd) if isinstance(new_money_usd, Decimal) else new_money_usd
            )
        if target_option_pool_pct is not None:
            payload["target_option_pool_pct"] = (
                float(target_option_pool_pct)
                if isinstance(target_option_pool_pct, Decimal)
                else target_option_pool_pct
            )
        if exit_valuations_usd is not None:
            payload["exit_valuations_usd"] = [
                float(v) if isinstance(v, Decimal) else v for v in exit_valuations_usd
            ]
        if liquidation_preference_multiple is not None:
            payload["liquidation_preference_multiple"] = (
                float(liquidation_preference_multiple)
                if isinstance(liquidation_preference_multiple, Decimal)
                else liquidation_preference_multiple
            )
        if participating_preferred is not None:
            payload["participating_preferred"] = participating_preferred
        return self._post("/api/v1/seller/cap-table", payload)

    def consolidate_intercompany(
        self,
        *,
        consolidation_payload: dict[str, Any] | None = None,
        demo: bool = True,
        seed: int = 42,
        group_name: str = "Omni-One Holdings Inc.",
        reporting_currency: str = "USD",
        period: str = "2026-Q4",
        format: str = "json",
    ) -> dict[str, Any]:
        """Consolidate multi-entity group financials under ASC 830 FX translation & ASC 810 intercompany eliminations. Local or HTTP."""
        if isinstance(seed, bool) or not isinstance(seed, int):
            raise ValueError("seed must be an integer")
        if not isinstance(demo, bool):
            raise ValueError("demo must be a boolean")
        if not isinstance(group_name, str):
            raise ValueError("group_name must be a string")
        if not isinstance(reporting_currency, str):
            raise ValueError("reporting_currency must be a string")
        if not isinstance(period, str):
            raise ValueError("period must be a string")
        if consolidation_payload is not None and not isinstance(consolidation_payload, dict):
            raise ValueError("consolidation_payload must be a dict")

        fmt = (format or "json").strip().lower()
        if fmt not in {"json", "markdown", "terminal"}:
            raise ValueError(
                f"Unsupported intercompany format {fmt!r}. Use json|markdown|terminal."
            )

        if self.is_local:
            from omni_one.packs.intercompany_consolidation import (
                consolidate_intercompany as _consolidate_intercompany,
            )
            from omni_one.packs.intercompany_consolidation import (
                format_intercompany_markdown,
            )

            if consolidation_payload is not None:
                res = _consolidate_intercompany(
                    consolidation_payload,
                    demo=False,
                    group_name=group_name,
                    reporting_currency=reporting_currency,
                    period=period,
                )
            elif demo:
                res = _consolidate_intercompany(
                    None,
                    demo=True,
                    group_name=group_name,
                    reporting_currency=reporting_currency,
                    period=period,
                )
            else:
                raise ValueError("Provide consolidation_payload or set demo=True.")

            if fmt == "markdown":
                out = dict(res)
                out["format"] = fmt
                out["rendered"] = str(
                    res.get("rendered_markdown") or format_intercompany_markdown(res)
                )
                return out
            if fmt == "terminal":
                out = dict(res)
                out["format"] = fmt
                out["rendered"] = _render_intercompany_terminal(res)
                return out
            return res

        payload: dict[str, Any] = {
            "demo": demo if consolidation_payload is None else False,
            "seed": seed,
            "group_name": group_name,
            "reporting_currency": reporting_currency,
            "period": period,
            "format": fmt,
        }
        if consolidation_payload is not None:
            payload["consolidation_payload"] = consolidation_payload
        return self._post("/api/v1/seller/intercompany", payload)

    def audit_debt_covenants(
        self,
        *,
        debt_payload: dict[str, Any] | None = None,
        demo: bool = True,
        seed: int = 42,
        shop_name: str = "our shop",
        period: str = "2026-Q4",
        sofr_shock_bps: int = 0,
        format: str = "json",
    ) -> dict[str, Any]:
        """Audit multi-facility debt amortization, bank covenants, hidden RBF APR & SOFR rate shocks. Local or HTTP."""
        if isinstance(seed, bool) or not isinstance(seed, int):
            raise ValueError("seed must be an integer")
        if not isinstance(demo, bool):
            raise ValueError("demo must be a boolean")
        if not isinstance(shop_name, str):
            raise ValueError("shop_name must be a string")
        if not isinstance(period, str):
            raise ValueError("period must be a string")
        if isinstance(sofr_shock_bps, bool) or not isinstance(sofr_shock_bps, int):
            raise ValueError("sofr_shock_bps must be an integer")
        if debt_payload is not None and not isinstance(debt_payload, dict):
            raise ValueError("debt_payload must be a dict")

        fmt = (format or "json").strip().lower()
        if fmt not in {"json", "markdown", "terminal"}:
            raise ValueError(
                f"Unsupported debt-covenants format {fmt!r}. Use json|markdown|terminal."
            )

        if self.is_local:
            from omni_one.packs.debt_covenants import (
                audit_debt_covenants as _audit_debt_covenants,
            )
            from omni_one.packs.debt_covenants import (
                format_debt_covenants_markdown,
            )

            if debt_payload is not None:
                res = _audit_debt_covenants(
                    debt_payload,
                    demo=False,
                    shop_name=shop_name,
                    period=period,
                    sofr_shock_bps=sofr_shock_bps,
                )
            elif demo:
                res = _audit_debt_covenants(
                    None,
                    demo=True,
                    shop_name=shop_name,
                    period=period,
                    sofr_shock_bps=sofr_shock_bps,
                )
            else:
                raise ValueError("Provide debt_payload or set demo=True.")

            if fmt == "markdown":
                out = dict(res)
                out["format"] = fmt
                out["rendered"] = str(
                    res.get("rendered_markdown") or format_debt_covenants_markdown(res)
                )
                return out
            if fmt == "terminal":
                out = dict(res)
                out["format"] = fmt
                out["rendered"] = _render_debt_covenants_terminal(res)
                return out
            return res

        payload: dict[str, Any] = {
            "demo": demo if debt_payload is None else False,
            "seed": seed,
            "shop_name": shop_name,
            "period": period,
            "sofr_shock_bps": sofr_shock_bps,
            "format": fmt,
        }
        if debt_payload is not None:
            payload["debt_payload"] = debt_payload
        return self._post("/api/v1/seller/debt-covenants", payload)

    def run_rev_rec_waterfall(
        self,
        *,
        rev_rec_payload: dict[str, Any] | None = None,
        demo: bool = True,
        seed: int = 42,
        shop_name: str = "our shop",
        report_period: str = "2026-12",
        format: str = "json",
    ) -> dict[str, Any]:
        """Run ASC 606 multi-element revenue recognition, Hamilton SSP allocation & deferred revenue waterfall. Local or HTTP."""
        if isinstance(seed, bool) or not isinstance(seed, int):
            raise ValueError("seed must be an integer")
        if not isinstance(demo, bool):
            raise ValueError("demo must be a boolean")
        if not isinstance(shop_name, str):
            raise ValueError("shop_name must be a string")
        if not isinstance(report_period, str):
            raise ValueError("report_period must be a string")
        if rev_rec_payload is not None and not isinstance(rev_rec_payload, dict):
            raise ValueError("rev_rec_payload must be a dict")

        fmt = (format or "json").strip().lower()
        if fmt not in {"json", "markdown", "terminal"}:
            raise ValueError(
                f"Unsupported rev-rec format {fmt!r}. Use json|markdown|terminal."
            )

        if self.is_local:
            from omni_one.packs.rev_rec import (
                format_rev_rec_markdown,
            )
            from omni_one.packs.rev_rec import (
                run_rev_rec_waterfall as _run_rev_rec_waterfall,
            )

            if rev_rec_payload is not None:
                res = _run_rev_rec_waterfall(
                    rev_rec_payload,
                    demo=False,
                    shop_name=shop_name,
                    report_period=report_period,
                )
            elif demo:
                res = _run_rev_rec_waterfall(
                    None,
                    demo=True,
                    shop_name=shop_name,
                    report_period=report_period,
                )
            else:
                raise ValueError("Provide rev_rec_payload or set demo=True.")

            if fmt == "markdown":
                out = dict(res)
                out["format"] = fmt
                out["rendered"] = str(
                    res.get("rendered_markdown") or format_rev_rec_markdown(res)
                )
                return out
            if fmt == "terminal":
                out = dict(res)
                out["format"] = fmt
                out["rendered"] = _render_rev_rec_terminal(res)
                return out
            return res

        payload: dict[str, Any] = {
            "demo": demo if rev_rec_payload is None else False,
            "seed": seed,
            "shop_name": shop_name,
            "report_period": report_period,
            "format": fmt,
        }
        if rev_rec_payload is not None:
            payload["rev_rec_payload"] = rev_rec_payload
        return self._post("/api/v1/seller/rev-rec", payload)

    def optimize_treasury_sweep(
        self,
        *,
        treasury_payload: dict[str, Any] | None = None,
        demo: bool = True,
        seed: int = 42,
        shop_name: str = "our shop",
        as_of_date: str = "2026-12-07",
        state_tax_rate_pct: float | None = None,
        federal_tax_rate_pct: float | None = None,
        format: str = "json",
    ) -> dict[str, Any]:
        """Optimize corporate cash FDIC sweep, T+0 liquidity floor & US T-Bill yield ladder. Local or HTTP."""
        if isinstance(seed, bool) or not isinstance(seed, int):
            raise ValueError("seed must be an integer")
        if not isinstance(demo, bool):
            raise ValueError("demo must be a boolean")
        if not isinstance(shop_name, str):
            raise ValueError("shop_name must be a string")
        if not isinstance(as_of_date, str):
            raise ValueError("as_of_date must be a string")
        if state_tax_rate_pct is not None:
            if isinstance(state_tax_rate_pct, bool) or not isinstance(
                state_tax_rate_pct, (int, float)
            ):
                raise ValueError("state_tax_rate_pct must be a finite number")
            if not math.isfinite(float(state_tax_rate_pct)):
                raise ValueError("state_tax_rate_pct must be finite")
        if federal_tax_rate_pct is not None:
            if isinstance(federal_tax_rate_pct, bool) or not isinstance(
                federal_tax_rate_pct, (int, float)
            ):
                raise ValueError("federal_tax_rate_pct must be a finite number")
            if not math.isfinite(float(federal_tax_rate_pct)):
                raise ValueError("federal_tax_rate_pct must be finite")
        if treasury_payload is not None and not isinstance(treasury_payload, dict):
            raise ValueError("treasury_payload must be a dict")

        fmt = (format or "json").strip().lower()
        if fmt not in {"json", "markdown", "terminal"}:
            raise ValueError(
                f"Unsupported treasury-sweep format {fmt!r}. Use json|markdown|terminal."
            )

        if self.is_local:
            from omni_one.packs.treasury_sweep import (
                format_treasury_sweep_markdown,
            )
            from omni_one.packs.treasury_sweep import (
                optimize_treasury_sweep as _optimize_treasury_sweep,
            )

            if treasury_payload is not None:
                res = _optimize_treasury_sweep(
                    treasury_payload,
                    demo=False,
                    shop_name=shop_name,
                    as_of_date=as_of_date,
                    state_tax_rate_pct=state_tax_rate_pct,
                    federal_tax_rate_pct=federal_tax_rate_pct,
                )
            elif demo:
                res = _optimize_treasury_sweep(
                    None,
                    demo=True,
                    shop_name=shop_name,
                    as_of_date=as_of_date,
                    state_tax_rate_pct=state_tax_rate_pct,
                    federal_tax_rate_pct=federal_tax_rate_pct,
                )
            else:
                raise ValueError("Provide treasury_payload or set demo=True.")

            if fmt == "markdown":
                out = dict(res)
                out["format"] = fmt
                out["rendered"] = str(
                    res.get("rendered_markdown") or format_treasury_sweep_markdown(res)
                )
                return out
            if fmt == "terminal":
                out = dict(res)
                out["format"] = fmt
                out["rendered"] = _render_treasury_sweep_terminal(res)
                return out
            return res

        payload: dict[str, Any] = {
            "demo": demo if treasury_payload is None else False,
            "seed": seed,
            "shop_name": shop_name,
            "as_of_date": as_of_date,
            "format": fmt,
        }
        if state_tax_rate_pct is not None:
            payload["state_tax_rate_pct"] = float(state_tax_rate_pct)
        if federal_tax_rate_pct is not None:
            payload["federal_tax_rate_pct"] = float(federal_tax_rate_pct)
        if treasury_payload is not None:
            payload["treasury_payload"] = treasury_payload
        return self._post("/api/v1/seller/treasury-sweep", payload)

    def audit_inventory_costing(
        self,
        *,
        costing_payload: dict[str, Any] | None = None,
        demo: bool = True,
        seed: int = 42,
        shop_name: str = "our shop",
        period: str = "2026-Q4",
        reporting_method: str = "FIFO",
        marginal_tax_rate_pct: float | None = None,
        format: str = "json",
    ) -> dict[str, Any]:
        """Audit ASC 330 perpetual FIFO/LIFO/WAC inventory valuation, LIFO Reserve & LCNRV write-downs. Local or HTTP."""
        if isinstance(seed, bool) or not isinstance(seed, int):
            raise ValueError("seed must be an integer")
        if not isinstance(demo, bool):
            raise ValueError("demo must be a boolean")
        if not isinstance(shop_name, str):
            raise ValueError("shop_name must be a string")
        if not isinstance(period, str):
            raise ValueError("period must be a string")
        if not isinstance(reporting_method, str):
            raise ValueError("reporting_method must be a string")
        if marginal_tax_rate_pct is not None:
            if isinstance(marginal_tax_rate_pct, bool) or not isinstance(
                marginal_tax_rate_pct, (int, float)
            ):
                raise ValueError("marginal_tax_rate_pct must be a finite number")
            if not math.isfinite(float(marginal_tax_rate_pct)):
                raise ValueError("marginal_tax_rate_pct must be finite")
        if costing_payload is not None and not isinstance(costing_payload, dict):
            raise ValueError("costing_payload must be a dict")

        fmt = (format or "json").strip().lower()
        if fmt not in {"json", "markdown", "terminal"}:
            raise ValueError(
                f"Unsupported inventory-costing format {fmt!r}. Use json|markdown|terminal."
            )

        if self.is_local:
            from omni_one.packs.inventory_costing import (
                audit_inventory_costing as _audit_inventory_costing,
            )
            from omni_one.packs.inventory_costing import (
                format_inventory_costing_markdown,
            )

            if costing_payload is not None:
                res = _audit_inventory_costing(
                    costing_payload,
                    demo=False,
                    shop_name=shop_name,
                    period=period,
                    reporting_method=reporting_method,
                    marginal_tax_rate_pct=marginal_tax_rate_pct,
                )
            elif demo:
                res = _audit_inventory_costing(
                    None,
                    demo=True,
                    shop_name=shop_name,
                    period=period,
                    reporting_method=reporting_method,
                    marginal_tax_rate_pct=marginal_tax_rate_pct,
                )
            else:
                raise ValueError("Provide costing_payload or set demo=True.")

            if fmt == "markdown":
                out = dict(res)
                out["format"] = fmt
                out["rendered"] = str(
                    res.get("rendered_markdown") or format_inventory_costing_markdown(res)
                )
                return out
            if fmt == "terminal":
                out = dict(res)
                out["format"] = fmt
                out["rendered"] = _render_inventory_costing_terminal(res)
                return out
            return res

        payload: dict[str, Any] = {
            "demo": demo if costing_payload is None else False,
            "seed": seed,
            "shop_name": shop_name,
            "period": period,
            "reporting_method": reporting_method,
            "format": fmt,
        }
        if marginal_tax_rate_pct is not None:
            payload["marginal_tax_rate_pct"] = float(marginal_tax_rate_pct)
        if costing_payload is not None:
            payload["costing_payload"] = costing_payload
        return self._post("/api/v1/seller/inventory-costing", payload)

    def compute_tax_provision(
        self,
        *,
        tax_payload: dict[str, Any] | None = None,
        demo: bool = True,
        seed: int = 42,
        shop_name: str = "our shop",
        tax_year: int = 2026,
        federal_rate_pct: float | None = None,
        state_rate_pct: float | None = None,
        format: str = "json",
    ) -> dict[str, Any]:
        """Compute ASC 740 corporate tax provision, IRC §41 R&D credit & IRC §6655 safe harbor. Local or HTTP."""
        if isinstance(seed, bool) or not isinstance(seed, int):
            raise ValueError("seed must be an integer")
        if not isinstance(demo, bool):
            raise ValueError("demo must be a boolean")
        if not isinstance(shop_name, str):
            raise ValueError("shop_name must be a string")
        if isinstance(tax_year, bool) or not isinstance(tax_year, int):
            raise ValueError("tax_year must be an integer")
        if federal_rate_pct is not None:
            if isinstance(federal_rate_pct, bool) or not isinstance(
                federal_rate_pct, (int, float)
            ):
                raise ValueError("federal_rate_pct must be a finite number")
            if not math.isfinite(float(federal_rate_pct)):
                raise ValueError("federal_rate_pct must be finite")
        if state_rate_pct is not None:
            if isinstance(state_rate_pct, bool) or not isinstance(
                state_rate_pct, (int, float)
            ):
                raise ValueError("state_rate_pct must be a finite number")
            if not math.isfinite(float(state_rate_pct)):
                raise ValueError("state_rate_pct must be finite")
        if tax_payload is not None and not isinstance(tax_payload, dict):
            raise ValueError("tax_payload must be a dict")

        fmt = (format or "json").strip().lower()
        if fmt not in {"json", "markdown", "terminal"}:
            raise ValueError(
                f"Unsupported tax-provision format {fmt!r}. Use json|markdown|terminal."
            )

        if self.is_local:
            from omni_one.packs.tax_provision import (
                compute_tax_provision as _compute_tax_provision,
            )
            from omni_one.packs.tax_provision import (
                format_tax_provision_markdown,
            )

            if tax_payload is not None:
                res = _compute_tax_provision(
                    tax_payload,
                    demo=False,
                    shop_name=shop_name,
                    tax_year=tax_year,
                    federal_rate_pct=federal_rate_pct,
                    state_rate_pct=state_rate_pct,
                )
            elif demo:
                res = _compute_tax_provision(
                    None,
                    demo=True,
                    shop_name=shop_name,
                    tax_year=tax_year,
                    federal_rate_pct=federal_rate_pct,
                    state_rate_pct=state_rate_pct,
                )
            else:
                raise ValueError("Provide tax_payload or set demo=True.")

            if fmt == "markdown":
                out = dict(res)
                out["format"] = fmt
                out["rendered"] = str(
                    res.get("rendered_markdown") or format_tax_provision_markdown(res)
                )
                return out
            if fmt == "terminal":
                out = dict(res)
                out["format"] = fmt
                out["rendered"] = _render_tax_provision_terminal(res)
                return out
            return res

        payload: dict[str, Any] = {
            "demo": demo if tax_payload is None else False,
            "seed": seed,
            "shop_name": shop_name,
            "tax_year": tax_year,
            "format": fmt,
        }
        if federal_rate_pct is not None:
            payload["federal_rate_pct"] = float(federal_rate_pct)
        if state_rate_pct is not None:
            payload["state_rate_pct"] = float(state_rate_pct)
        if tax_payload is not None:
            payload["tax_payload"] = tax_payload
        return self._post("/api/v1/seller/tax-provision", payload)

    def generate_board_pack(
        self,
        *,
        board_payload: dict[str, Any] | None = None,
        demo: bool = True,
        seed: int = 42,
        company_name: str = "Omni-One Holdings Inc.",
        quarter: str = "2026-Q4",
        prepared_for: str = "Board of Directors & Institutional Investors",
        include_html: bool = True,
        format: str = "json",
    ) -> dict[str, Any] | str:
        """Orchestrate 8 deterministic engines into a Merkle-of-Merkles Board Pack. Local or HTTP."""
        if isinstance(seed, bool) or not isinstance(seed, int):
            raise ValueError("seed must be an integer")
        if not isinstance(demo, bool):
            raise ValueError("demo must be a boolean")
        if not isinstance(company_name, str):
            raise ValueError("company_name must be a string")
        if not isinstance(quarter, str):
            raise ValueError("quarter must be a string")
        if not isinstance(prepared_for, str):
            raise ValueError("prepared_for must be a string")
        if not isinstance(include_html, bool):
            raise ValueError("include_html must be a boolean")
        if board_payload is not None and not isinstance(board_payload, dict):
            raise ValueError("board_payload must be a dict")

        fmt = (format or "json").strip().lower()
        if fmt not in {"json", "markdown", "terminal", "html"}:
            raise ValueError(
                f"Unsupported board-pack format {fmt!r}. Use json|markdown|terminal|html."
            )

        if self.is_local:
            from omni_one.packs.board_pack import (
                format_board_pack_markdown,
                render_board_pack_html,
            )
            from omni_one.packs.board_pack import (
                generate_board_pack as _generate_board_pack,
            )

            eff_include_html = include_html or (fmt == "html")
            if board_payload is not None:
                res = _generate_board_pack(
                    board_payload,
                    demo=False,
                    company_name=company_name,
                    quarter=quarter,
                    prepared_for=prepared_for,
                    include_html=eff_include_html,
                )
            elif demo:
                res = _generate_board_pack(
                    None,
                    demo=True,
                    company_name=company_name,
                    quarter=quarter,
                    prepared_for=prepared_for,
                    include_html=eff_include_html,
                )
            else:
                raise ValueError("Provide board_payload or set demo=True.")

            if fmt == "html":
                return str(res.get("rendered_html") or render_board_pack_html(res))
            if fmt == "markdown":
                out = dict(res)
                out["format"] = fmt
                out["rendered"] = str(
                    res.get("rendered_markdown") or format_board_pack_markdown(res)
                )
                return out
            if fmt == "terminal":
                out = dict(res)
                out["format"] = fmt
                out["rendered"] = _render_board_pack_terminal(res)
                return out
            return res

        payload: dict[str, Any] = {
            "demo": demo if board_payload is None else False,
            "seed": seed,
            "company_name": company_name,
            "quarter": quarter,
            "prepared_for": prepared_for,
            "include_html": include_html,
            "format": fmt,
        }
        if board_payload is not None:
            payload["board_payload"] = board_payload
        if fmt == "html":
            return self._post_text("/api/v1/seller/board-pack", payload)
        return self._post("/api/v1/seller/board-pack", payload)

    def audit_leases(
        self,
        *,
        lease_payload: dict[str, Any] | None = None,
        demo: bool = True,
        seed: int = 42,
        shop_name: str = "our shop",
        as_of_period: str = "2026-12",
        report_month_index: int = 1,
        format: str = "json",
    ) -> dict[str, Any]:
        """Audit ASC 842 / IFRS 16 operating & finance leases, ROU amortization & maturity footnote. Local or HTTP."""
        if isinstance(seed, bool) or not isinstance(seed, int):
            raise ValueError("seed must be an integer")
        if not isinstance(demo, bool):
            raise ValueError("demo must be a boolean")
        if not isinstance(shop_name, str):
            raise ValueError("shop_name must be a string")
        if not isinstance(as_of_period, str):
            raise ValueError("as_of_period must be a string")
        if isinstance(report_month_index, bool) or not isinstance(report_month_index, int):
            raise ValueError("report_month_index must be an integer")
        if lease_payload is not None and not isinstance(lease_payload, dict):
            raise ValueError("lease_payload must be a dict")

        fmt = (format or "json").strip().lower()
        if fmt not in {"json", "markdown", "terminal"}:
            raise ValueError(
                f"Unsupported lease-accounting format {fmt!r}. Use json|markdown|terminal."
            )

        if self.is_local:
            from omni_one.packs.lease_accounting import (
                audit_leases as _audit_leases,
            )
            from omni_one.packs.lease_accounting import (
                format_lease_accounting_markdown,
            )

            if lease_payload is not None:
                res = _audit_leases(
                    lease_payload,
                    demo=False,
                    shop_name=shop_name,
                    as_of_period=as_of_period,
                    report_month_index=report_month_index,
                )
            elif demo:
                res = _audit_leases(
                    None,
                    demo=True,
                    shop_name=shop_name,
                    as_of_period=as_of_period,
                    report_month_index=report_month_index,
                )
            else:
                raise ValueError("Provide lease_payload or set demo=True.")

            if fmt == "markdown":
                out = dict(res)
                out["format"] = fmt
                out["rendered"] = str(
                    res.get("rendered_markdown") or format_lease_accounting_markdown(res)
                )
                return out
            if fmt == "terminal":
                out = dict(res)
                out["format"] = fmt
                out["rendered"] = _render_lease_accounting_terminal(res)
                return out
            return res

        payload: dict[str, Any] = {
            "demo": demo if lease_payload is None else False,
            "seed": seed,
            "shop_name": shop_name,
            "as_of_period": as_of_period,
            "report_month_index": report_month_index,
            "format": fmt,
        }
        if lease_payload is not None:
            payload["lease_payload"] = lease_payload
        return self._post("/api/v1/seller/lease-accounting", payload)

    def run_valuation(
        self,
        *,
        valuation_payload: dict[str, Any] | None = None,
        demo: bool = True,
        seed: int = 42,
        company_name: str = "Omni-One Holdings Inc.",
        valuation_date: str = "2026-12-31",
        wacc_override_pct: float | None = None,
        terminal_growth_pct: float | None = None,
        exit_ebitda_multiple: float | None = None,
        format: str = "json",
    ) -> dict[str, Any]:
        """Run 5-year CAPM/WACC DCF, 5x5 sensitivity matrix & Football Field valuation. Local or HTTP."""
        if isinstance(seed, bool) or not isinstance(seed, int):
            raise ValueError("seed must be an integer")
        if not isinstance(demo, bool):
            raise ValueError("demo must be a boolean")
        if not isinstance(company_name, str):
            raise ValueError("company_name must be a string")
        if not isinstance(valuation_date, str):
            raise ValueError("valuation_date must be a string")
        for field_name, field_val in (
            ("wacc_override_pct", wacc_override_pct),
            ("terminal_growth_pct", terminal_growth_pct),
            ("exit_ebitda_multiple", exit_ebitda_multiple),
        ):
            if field_val is not None:
                if isinstance(field_val, bool) or not isinstance(field_val, (int, float)):
                    raise ValueError(f"{field_name} must be a finite number")
                if not math.isfinite(float(field_val)):
                    raise ValueError(f"{field_name} must be finite")
        if valuation_payload is not None and not isinstance(valuation_payload, dict):
            raise ValueError("valuation_payload must be a dict")

        fmt = (format or "json").strip().lower()
        if fmt not in {"json", "markdown", "terminal"}:
            raise ValueError(
                f"Unsupported valuation format {fmt!r}. Use json|markdown|terminal."
            )

        if self.is_local:
            from omni_one.packs.valuation_engine import (
                format_valuation_markdown,
            )
            from omni_one.packs.valuation_engine import (
                run_valuation as _run_valuation,
            )

            if valuation_payload is not None:
                res = _run_valuation(
                    valuation_payload,
                    demo=False,
                    company_name=company_name,
                    valuation_date=valuation_date,
                    wacc_override_pct=wacc_override_pct,
                    terminal_growth_pct=terminal_growth_pct,
                    exit_ebitda_multiple=exit_ebitda_multiple,
                )
            elif demo:
                res = _run_valuation(
                    None,
                    demo=True,
                    company_name=company_name,
                    valuation_date=valuation_date,
                    wacc_override_pct=wacc_override_pct,
                    terminal_growth_pct=terminal_growth_pct,
                    exit_ebitda_multiple=exit_ebitda_multiple,
                )
            else:
                raise ValueError("Provide valuation_payload or set demo=True.")

            if fmt == "markdown":
                out = dict(res)
                out["format"] = fmt
                out["rendered"] = str(
                    res.get("rendered_markdown") or format_valuation_markdown(res)
                )
                return out
            if fmt == "terminal":
                out = dict(res)
                out["format"] = fmt
                out["rendered"] = _render_valuation_terminal(res)
                return out
            return res

        payload: dict[str, Any] = {
            "demo": demo if valuation_payload is None else False,
            "seed": seed,
            "company_name": company_name,
            "valuation_date": valuation_date,
            "format": fmt,
        }
        if wacc_override_pct is not None:
            payload["wacc_override_pct"] = float(wacc_override_pct)
        if terminal_growth_pct is not None:
            payload["terminal_growth_pct"] = float(terminal_growth_pct)
        if exit_ebitda_multiple is not None:
            payload["exit_ebitda_multiple"] = float(exit_ebitda_multiple)
        if valuation_payload is not None:
            payload["valuation_payload"] = valuation_payload
        return self._post("/api/v1/seller/valuation", payload)


__all__ = ["InstitutionalOpsMixin"]
