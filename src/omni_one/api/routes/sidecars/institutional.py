"""Omni-One REST API institutional GAAP, treasury, tax, board governance & valuation routes (v3.7-v4.1)."""
from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any

from fastapi import Body, FastAPI, HTTPException
from fastapi.responses import HTMLResponse

from omni_one.api.routes.meta import bump
from omni_one.api.routes.sidecars.common import (
    _as_bool,
    _as_opt_bool,
    _as_opt_int,
    _as_optional_float,
    _as_str_field,
    _format_sidecar_response,
    _parse_format,
    _parse_seed,
    _require_mapping,
)


@dataclass(frozen=True)
class CapTableRequest:
    """Validated request schema matching TypeScript `CapTableRequest` (`POST /api/v1/seller/cap-table`)."""

    demo: bool
    seed: int
    cap_table_payload: dict[str, Any] | None
    shop_name: str
    round_name: str
    pre_money_valuation_usd: Any
    new_money_usd: Any
    target_option_pool_pct: Any
    exit_valuations_usd: list[Any] | None
    liquidation_preference_multiple: Any
    participating_preferred: bool | None
    format: str

    @classmethod
    def from_payload(cls, payload: dict[str, Any]) -> CapTableRequest:
        seed = _parse_seed(payload)
        fmt = _parse_format(payload, "cap-table")
        demo_flag = _as_bool(payload, "demo", default=True)
        shop_name = _as_str_field(payload, "shop_name", "our shop", fallback_key="shop")
        round_name = _as_str_field(payload, "round_name", "Series A")
        raw_part = _as_opt_bool(payload, "participating_preferred")

        raw_exits = payload.get("exit_valuations_usd")
        if raw_exits is not None and not isinstance(raw_exits, list):
            raise HTTPException(
                status_code=400, detail="exit_valuations_usd must be a list of numbers"
            )

        cap_payload: dict[str, Any] | None
        use_demo: bool
        if "cap_table_payload" in payload and payload["cap_table_payload"] is not None:
            cap_payload = _require_mapping(payload, "cap_table_payload")
            use_demo = False
        elif any(
            k in payload and payload[k] is not None
            for k in ("pre_round_holders", "existing_holders", "holders")
        ):
            cap_payload = {
                k: payload[k]
                for k in (
                    "shop_name",
                    "round_name",
                    "pre_round_holders",
                    "existing_holders",
                    "holders",
                    "safes",
                    "convertible_notes",
                    "round_terms",
                    "new_investors",
                    "exit_valuations_usd",
                )
                if k in payload and payload[k] is not None
            }
            use_demo = False
        elif demo_flag:
            cap_payload = None
            use_demo = True
        else:
            raise HTTPException(
                status_code=400, detail="Provide cap_table_payload or set demo=true."
            )

        return cls(
            demo=use_demo,
            seed=seed,
            cap_table_payload=cap_payload,
            shop_name=shop_name,
            round_name=round_name,
            pre_money_valuation_usd=payload.get("pre_money_valuation_usd"),
            new_money_usd=payload.get("new_money_usd"),
            target_option_pool_pct=payload.get("target_option_pool_pct"),
            exit_valuations_usd=raw_exits,
            liquidation_preference_multiple=payload.get("liquidation_preference_multiple"),
            participating_preferred=raw_part,
            format=fmt,
        )


@dataclass(frozen=True)
class IntercompanyRequest:
    """Validated request schema matching TypeScript `IntercompanyRequest` (`POST /api/v1/seller/intercompany`)."""

    demo: bool
    seed: int
    consolidation_payload: dict[str, Any] | None
    group_name: str
    reporting_currency: str
    period: str
    format: str

    @classmethod
    def from_payload(cls, payload: dict[str, Any]) -> IntercompanyRequest:
        seed = _parse_seed(payload)
        fmt = _parse_format(payload, "intercompany")
        demo_flag = _as_bool(payload, "demo", default=True)
        group_name = _as_str_field(payload, "group_name", "Omni-One Holdings Inc.")
        reporting_currency = _as_str_field(
            payload, "reporting_currency", "USD", fallback_key="currency"
        )
        period = _as_str_field(payload, "period", "2026-Q4")

        cons_payload: dict[str, Any] | None
        use_demo: bool
        if "consolidation_payload" in payload and payload["consolidation_payload"] is not None:
            cons_payload = _require_mapping(payload, "consolidation_payload")
            use_demo = False
        elif "entities" in payload and payload["entities"] is not None:
            cons_payload = {
                k: payload[k]
                for k in (
                    "group_name",
                    "reporting_currency",
                    "period",
                    "entities",
                    "intercompany_pairs",
                )
                if k in payload and payload[k] is not None
            }
            use_demo = False
        elif demo_flag:
            cons_payload = None
            use_demo = True
        else:
            raise HTTPException(
                status_code=400, detail="Provide consolidation_payload or set demo=true."
            )

        return cls(
            demo=use_demo,
            seed=seed,
            consolidation_payload=cons_payload,
            group_name=group_name,
            reporting_currency=reporting_currency,
            period=period,
            format=fmt,
        )


@dataclass(frozen=True)
class DebtCovenantsRequest:
    """Validated request schema matching TypeScript `DebtCovenantsRequest` (`POST /api/v1/seller/debt-covenants`)."""

    demo: bool
    seed: int
    debt_payload: dict[str, Any] | None
    shop_name: str
    period: str
    sofr_shock_bps: int
    format: str

    @classmethod
    def from_payload(cls, payload: dict[str, Any]) -> DebtCovenantsRequest:
        seed = _parse_seed(payload)
        fmt = _parse_format(payload, "debt-covenants")
        demo_flag = _as_bool(payload, "demo", default=True)
        shop_name = _as_str_field(payload, "shop_name", "our shop", fallback_key="shop")
        period = _as_str_field(payload, "period", "2026-Q4")

        raw_shock = payload.get("sofr_shock_bps", 0)
        if isinstance(raw_shock, bool):
            raise HTTPException(status_code=400, detail="sofr_shock_bps must be an integer")
        if raw_shock is None:
            sofr_shock_bps = 0
        elif isinstance(raw_shock, int):
            sofr_shock_bps = raw_shock
        elif isinstance(raw_shock, float):
            if not math.isfinite(raw_shock) or not raw_shock.is_integer():
                raise HTTPException(
                    status_code=400,
                    detail=f"sofr_shock_bps must be an integer, got {raw_shock!r}",
                )
            sofr_shock_bps = int(raw_shock)
        else:
            try:
                sofr_shock_bps = int(raw_shock)
            except (TypeError, ValueError) as exc:
                raise HTTPException(
                    status_code=400,
                    detail=f"sofr_shock_bps must be an integer, got {raw_shock!r}",
                ) from exc

        debt_payload: dict[str, Any] | None
        use_demo: bool
        if "debt_payload" in payload and payload["debt_payload"] is not None:
            debt_payload = _require_mapping(payload, "debt_payload")
            use_demo = False
        elif "facilities" in payload and payload["facilities"] is not None:
            debt_payload = {
                k: payload[k]
                for k in (
                    "shop_name",
                    "period",
                    "financial_metrics",
                    "metrics",
                    "facilities",
                    "covenants",
                )
                if k in payload and payload[k] is not None
            }
            use_demo = False
        elif demo_flag:
            debt_payload = None
            use_demo = True
        else:
            raise HTTPException(
                status_code=400, detail="Provide debt_payload or set demo=true."
            )

        return cls(
            demo=use_demo,
            seed=seed,
            debt_payload=debt_payload,
            shop_name=shop_name,
            period=period,
            sofr_shock_bps=sofr_shock_bps,
            format=fmt,
        )


@dataclass(frozen=True)
class RevRecRequest:
    """Validated request schema matching TypeScript `RevRecRequest` (`POST /api/v1/seller/rev-rec`)."""

    demo: bool
    seed: int
    rev_rec_payload: dict[str, Any] | None
    shop_name: str
    report_period: str
    format: str

    @classmethod
    def from_payload(cls, payload: dict[str, Any]) -> RevRecRequest:
        seed = _parse_seed(payload)
        fmt = _parse_format(payload, "rev-rec")
        demo_flag = _as_bool(payload, "demo", default=True)
        shop_name = _as_str_field(payload, "shop_name", "our shop", fallback_key="shop")
        report_period = _as_str_field(
            payload, "report_period", "2026-12", fallback_key="period"
        )

        rr_payload: dict[str, Any] | None
        use_demo: bool
        if "rev_rec_payload" in payload and payload["rev_rec_payload"] is not None:
            rr_payload = _require_mapping(payload, "rev_rec_payload")
            use_demo = False
        elif "contracts" in payload and payload["contracts"] is not None:
            rr_payload = {
                k: payload[k]
                for k in (
                    "shop_name",
                    "report_period",
                    "horizon_start",
                    "horizon_end",
                    "contracts",
                )
                if k in payload and payload[k] is not None
            }
            use_demo = False
        elif demo_flag:
            rr_payload = None
            use_demo = True
        else:
            raise HTTPException(
                status_code=400, detail="Provide rev_rec_payload or set demo=true."
            )

        return cls(
            demo=use_demo,
            seed=seed,
            rev_rec_payload=rr_payload,
            shop_name=shop_name,
            report_period=report_period,
            format=fmt,
        )


@dataclass(frozen=True)
class TreasurySweepRequest:
    """Validated request schema matching TypeScript `TreasurySweepRequest` (`POST /api/v1/seller/treasury-sweep`)."""

    demo: bool
    seed: int
    treasury_payload: dict[str, Any] | None
    shop_name: str
    as_of_date: str
    state_tax_rate_pct: float | None
    federal_tax_rate_pct: float | None
    format: str

    @classmethod
    def from_payload(cls, payload: dict[str, Any]) -> TreasurySweepRequest:
        seed = _parse_seed(payload)
        fmt = _parse_format(payload, "treasury-sweep")
        demo_flag = _as_bool(payload, "demo", default=True)
        shop_name = _as_str_field(payload, "shop_name", "our shop", fallback_key="shop")
        as_of_date = _as_str_field(payload, "as_of_date", "2026-12-07")
        state_tax_rate_pct = _as_optional_float(payload, "state_tax_rate_pct")
        federal_tax_rate_pct = _as_optional_float(payload, "federal_tax_rate_pct")

        ts_payload: dict[str, Any] | None
        use_demo: bool
        if "treasury_payload" in payload and payload["treasury_payload"] is not None:
            ts_payload = _require_mapping(payload, "treasury_payload")
            use_demo = False
        elif "accounts" in payload and payload["accounts"] is not None:
            ts_payload = {
                k: payload[k]
                for k in ("shop_name", "as_of_date", "policy", "accounts", "destinations")
                if k in payload and payload[k] is not None
            }
            use_demo = False
        elif demo_flag:
            ts_payload = None
            use_demo = True
        else:
            raise HTTPException(
                status_code=400, detail="Provide treasury_payload or set demo=true."
            )

        return cls(
            demo=use_demo,
            seed=seed,
            treasury_payload=ts_payload,
            shop_name=shop_name,
            as_of_date=as_of_date,
            state_tax_rate_pct=state_tax_rate_pct,
            federal_tax_rate_pct=federal_tax_rate_pct,
            format=fmt,
        )


@dataclass(frozen=True)
class InventoryCostingRequest:
    """Validated request schema matching TypeScript `InventoryCostingRequest` (`POST /api/v1/seller/inventory-costing`)."""

    demo: bool
    seed: int
    costing_payload: dict[str, Any] | None
    shop_name: str
    period: str
    reporting_method: str
    marginal_tax_rate_pct: float | None
    format: str

    @classmethod
    def from_payload(cls, payload: dict[str, Any]) -> InventoryCostingRequest:
        seed = _parse_seed(payload)
        fmt = _parse_format(payload, "inventory-costing")
        demo_flag = _as_bool(payload, "demo", default=True)
        shop_name = _as_str_field(payload, "shop_name", "our shop", fallback_key="shop")
        period = _as_str_field(payload, "period", "2026-Q4")
        reporting_method = _as_str_field(
            payload, "reporting_method", "FIFO", fallback_key="method"
        )
        marginal_tax_rate_pct = _as_optional_float(
            payload, "marginal_tax_rate_pct", fallback_key="tax_rate_pct"
        )

        ic_payload: dict[str, Any] | None
        use_demo: bool
        if "costing_payload" in payload and payload["costing_payload"] is not None:
            ic_payload = _require_mapping(payload, "costing_payload")
            use_demo = False
        elif "skus" in payload and payload["skus"] is not None:
            ic_payload = {
                k: payload[k]
                for k in (
                    "shop_name",
                    "period",
                    "reporting_method",
                    "marginal_tax_rate_pct",
                    "skus",
                )
                if k in payload and payload[k] is not None
            }
            use_demo = False
        elif demo_flag:
            ic_payload = None
            use_demo = True
        else:
            raise HTTPException(
                status_code=400, detail="Provide costing_payload or set demo=true."
            )

        return cls(
            demo=use_demo,
            seed=seed,
            costing_payload=ic_payload,
            shop_name=shop_name,
            period=period,
            reporting_method=reporting_method,
            marginal_tax_rate_pct=marginal_tax_rate_pct,
            format=fmt,
        )


@dataclass(frozen=True)
class TaxProvisionRequest:
    """Validated request schema matching TypeScript `TaxProvisionRequest` (`POST /api/v1/seller/tax-provision`)."""

    demo: bool
    seed: int
    tax_payload: dict[str, Any] | None
    shop_name: str
    tax_year: int
    federal_rate_pct: float | None
    state_rate_pct: float | None
    format: str

    @classmethod
    def from_payload(cls, payload: dict[str, Any]) -> TaxProvisionRequest:
        seed = _parse_seed(payload)
        fmt = _parse_format(payload, "tax-provision")
        demo_flag = _as_bool(payload, "demo", default=True)
        shop_name = _as_str_field(payload, "shop_name", "our shop", fallback_key="shop")
        tax_year = _as_opt_int(payload, "tax_year", 2026)
        federal_rate_pct = _as_optional_float(payload, "federal_rate_pct")
        state_rate_pct = _as_optional_float(payload, "state_rate_pct")

        tp_payload: dict[str, Any] | None
        use_demo: bool
        if "tax_payload" in payload and payload["tax_payload"] is not None:
            tp_payload = _require_mapping(payload, "tax_payload")
            use_demo = False
        elif any(
            k in payload and payload[k] is not None
            for k in (
                "pre_tax_book_income_usd",
                "pre_tax_book_income_cents",
                "book_income_usd",
                "book_income_cents",
            )
        ):
            tp_payload = {
                k: payload[k]
                for k in (
                    "shop_name",
                    "tax_year",
                    "pre_tax_book_income_usd",
                    "pre_tax_book_income_cents",
                    "book_income_usd",
                    "book_income_cents",
                    "federal_statutory_rate_pct",
                    "federal_rate_pct",
                    "blended_state_rate_pct",
                    "state_rate_pct",
                    "permanent_differences",
                    "temporary_differences",
                    "rd_credit",
                    "estimated_payments",
                    "valuation_allowance_pct",
                    "valuation_allowance_usd",
                    "valuation_allowance_cents",
                )
                if k in payload and payload[k] is not None
            }
            use_demo = False
        elif demo_flag:
            tp_payload = None
            use_demo = True
        else:
            raise HTTPException(
                status_code=400, detail="Provide tax_payload or set demo=true."
            )

        return cls(
            demo=use_demo,
            seed=seed,
            tax_payload=tp_payload,
            shop_name=shop_name,
            tax_year=tax_year,
            federal_rate_pct=federal_rate_pct,
            state_rate_pct=state_rate_pct,
            format=fmt,
        )


@dataclass(frozen=True)
class BoardPackRequest:
    """Validated request schema matching TypeScript `BoardPackRequest` (`POST /api/v1/seller/board-pack`)."""

    demo: bool
    seed: int
    board_payload: dict[str, Any] | None
    company_name: str
    quarter: str
    prepared_for: str
    include_html: bool
    format: str

    @classmethod
    def from_payload(cls, payload: dict[str, Any]) -> BoardPackRequest:
        seed = _parse_seed(payload)
        fmt = _parse_format(
            payload, "board-pack", allowed=("json", "markdown", "terminal", "html")
        )
        demo_flag = _as_bool(payload, "demo", default=True)
        company_name = _as_str_field(payload, "company_name", "Omni-One Holdings Inc.")
        quarter = _as_str_field(payload, "quarter", "2026-Q4")
        prepared_for = _as_str_field(
            payload, "prepared_for", "Board of Directors & Institutional Investors"
        )
        include_html = _as_bool(payload, "include_html", default=True)

        bp_payload: dict[str, Any] | None
        use_demo: bool
        if "board_payload" in payload and payload["board_payload"] is not None:
            bp_payload = _require_mapping(payload, "board_payload")
            use_demo = False
        elif "engine_inputs" in payload and payload["engine_inputs"] is not None:
            _require_mapping(payload, "engine_inputs")
            bp_payload = {
                k: payload[k]
                for k in ("company_name", "quarter", "prepared_for", "engine_inputs")
                if k in payload and payload[k] is not None
            }
            use_demo = False
        elif demo_flag:
            bp_payload = None
            use_demo = True
        else:
            raise HTTPException(
                status_code=400, detail="Provide board_payload or set demo=true."
            )

        return cls(
            demo=use_demo,
            seed=seed,
            board_payload=bp_payload,
            company_name=company_name,
            quarter=quarter,
            prepared_for=prepared_for,
            include_html=include_html,
            format=fmt,
        )


@dataclass(frozen=True)
class LeaseAccountingRequest:
    """Validated request schema matching TypeScript `LeaseAccountingRequest` (`POST /api/v1/seller/lease-accounting`)."""

    demo: bool
    seed: int
    lease_payload: dict[str, Any] | None
    shop_name: str
    as_of_period: str
    report_month_index: int
    format: str

    @classmethod
    def from_payload(cls, payload: dict[str, Any]) -> LeaseAccountingRequest:
        seed = _parse_seed(payload)
        fmt = _parse_format(payload, "lease-accounting")
        demo_flag = _as_bool(payload, "demo", default=True)
        shop_name = _as_str_field(payload, "shop_name", "our shop", fallback_key="shop")
        as_of_period = _as_str_field(payload, "as_of_period", "2026-12")
        report_month_index = _as_opt_int(payload, "report_month_index", 1)

        lp_payload: dict[str, Any] | None
        use_demo: bool
        if "lease_payload" in payload and payload["lease_payload"] is not None:
            lp_payload = _require_mapping(payload, "lease_payload")
            use_demo = False
        elif "leases" in payload and payload["leases"] is not None:
            if not isinstance(payload["leases"], list):
                raise HTTPException(status_code=400, detail="leases must be a JSON array")
            lp_payload = {
                k: payload[k]
                for k in ("shop_name", "as_of_period", "leases")
                if k in payload and payload[k] is not None
            }
            use_demo = False
        elif demo_flag:
            lp_payload = None
            use_demo = True
        else:
            raise HTTPException(
                status_code=400, detail="Provide lease_payload (or leases) or set demo=true."
            )

        return cls(
            demo=use_demo,
            seed=seed,
            lease_payload=lp_payload,
            shop_name=shop_name,
            as_of_period=as_of_period,
            report_month_index=report_month_index,
            format=fmt,
        )


@dataclass(frozen=True)
class ValuationRequest:
    """Validated request schema matching TypeScript `ValuationRequest` (`POST /api/v1/seller/valuation`)."""

    demo: bool
    seed: int
    valuation_payload: dict[str, Any] | None
    company_name: str
    valuation_date: str
    wacc_override_pct: float | None
    terminal_growth_pct: float | None
    exit_ebitda_multiple: float | None
    format: str

    @classmethod
    def from_payload(cls, payload: dict[str, Any]) -> ValuationRequest:
        seed = _parse_seed(payload)
        fmt = _parse_format(payload, "valuation")
        demo_flag = _as_bool(payload, "demo", default=True)
        company_name = _as_str_field(payload, "company_name", "Omni-One Holdings Inc.")
        valuation_date = _as_str_field(payload, "valuation_date", "2026-12-31")
        wacc_override_pct = _as_optional_float(payload, "wacc_override_pct")
        terminal_growth_pct = _as_optional_float(payload, "terminal_growth_pct")
        exit_ebitda_multiple = _as_optional_float(payload, "exit_ebitda_multiple")

        vp_payload: dict[str, Any] | None
        use_demo: bool
        if "valuation_payload" in payload and payload["valuation_payload"] is not None:
            vp_payload = _require_mapping(payload, "valuation_payload")
            use_demo = False
        elif "projections" in payload and payload["projections"] is not None:
            if not isinstance(payload["projections"], list):
                raise HTTPException(status_code=400, detail="projections must be a JSON array")
            vp_payload = {
                k: payload[k]
                for k in (
                    "company_name",
                    "shop_name",
                    "valuation_date",
                    "ltm_revenue_usd",
                    "ltm_revenue_cents",
                    "ltm_ebitda_usd",
                    "ltm_ebitda_cents",
                    "ltm_sde_usd",
                    "ltm_sde_cents",
                    "ltm_metrics",
                    "projections",
                    "wacc_inputs",
                    "terminal_value_inputs",
                    "ev_bridge",
                    "comps_benchmarks",
                )
                if k in payload and payload[k] is not None
            }
            use_demo = False
        elif demo_flag:
            vp_payload = None
            use_demo = True
        else:
            raise HTTPException(
                status_code=400,
                detail="Provide valuation_payload (or projections) or set demo=true.",
            )

        return cls(
            demo=use_demo,
            seed=seed,
            valuation_payload=vp_payload,
            company_name=company_name,
            valuation_date=valuation_date,
            wacc_override_pct=wacc_override_pct,
            terminal_growth_pct=terminal_growth_pct,
            exit_ebitda_multiple=exit_ebitda_multiple,
            format=fmt,
        )


def mount_institutional_sidecar_routes(app: FastAPI) -> None:
    """Register v3.7-v4.1 institutional GAAP, treasury, board pack, lease & valuation routes onto `app`."""

    @app.post(
        "/api/v1/seller/cap-table",
        tags=["Seller OS"],
        summary="CAP TABLE, SAFE/NOTE DILUTION & EXIT WATERFALL: coupled exact-Fraction solver, 10000 bps Hamilton & 0c Nash exits ($0)",
    )
    async def seller_cap_table(payload: dict = Body(default_factory=dict)):  # noqa: B008
        """Simulate priced equity rounds, YC Post-Money SAFEs, convertible notes, option-pool shuffle & exit waterfalls."""
        from omni_one.packs.cap_table import format_cap_table_markdown, simulate_cap_table
        from omni_one.sdk.renderers import _render_cap_table_terminal

        req = CapTableRequest.from_payload(payload)
        try:
            res = simulate_cap_table(
                req.cap_table_payload,
                demo=req.demo,
                shop_name=req.shop_name,
                round_name=req.round_name,
                pre_money_valuation_usd=req.pre_money_valuation_usd,
                new_money_usd=req.new_money_usd,
                target_option_pool_pct=req.target_option_pool_pct,
                exit_valuations_usd=req.exit_valuations_usd,
                liquidation_preference_multiple=req.liquidation_preference_multiple,
                participating_preferred=req.participating_preferred,
            )
        except (TypeError, ValueError) as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

        bump("closes_total")
        return _format_sidecar_response(
            res, req.format, format_cap_table_markdown, _render_cap_table_terminal
        )

    @app.post(
        "/api/v1/seller/intercompany",
        tags=["Seller OS"],
        summary="MULTI-ENTITY INTERCOMPANY & ASC 830 FX CONSOLIDATION: multi-rate CTA, balanced eliminations & 5-way 0c proofs ($0)",
    )
    async def seller_intercompany(payload: dict = Body(default_factory=dict)):  # noqa: B008
        """Consolidate multi-entity group financials under ASC 830 FX translation and ASC 810 intercompany eliminations."""
        from omni_one.packs.intercompany_consolidation import (
            consolidate_intercompany,
            format_intercompany_markdown,
        )
        from omni_one.sdk.renderers import _render_intercompany_terminal

        req = IntercompanyRequest.from_payload(payload)
        try:
            res = consolidate_intercompany(
                req.consolidation_payload,
                demo=req.demo,
                group_name=req.group_name,
                reporting_currency=req.reporting_currency,
                period=req.period,
            )
        except (TypeError, ValueError) as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

        bump("closes_total")
        return _format_sidecar_response(
            res, req.format, format_intercompany_markdown, _render_intercompany_terminal
        )

    @app.post(
        "/api/v1/seller/debt-covenants",
        tags=["Seller OS"],
        summary="DEBT SCHEDULE, BANK COVENANTS & SOFR STRESS: 0c amortization, RBF effective APR & 5-covenant EBITDA cushion ($0)",
    )
    async def seller_debt_covenants(payload: dict = Body(default_factory=dict)):  # noqa: B008
        """Audit multi-facility debt amortization, bank covenants, hidden RBF effective APR and SOFR rate shocks."""
        from omni_one.packs.debt_covenants import (
            audit_debt_covenants,
            format_debt_covenants_markdown,
        )
        from omni_one.sdk.renderers import _render_debt_covenants_terminal

        req = DebtCovenantsRequest.from_payload(payload)
        try:
            res = audit_debt_covenants(
                req.debt_payload,
                demo=req.demo,
                shop_name=req.shop_name,
                period=req.period,
                sofr_shock_bps=req.sofr_shock_bps,
            )
        except (TypeError, ValueError) as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

        bump("closes_total")
        return _format_sidecar_response(
            res, req.format, format_debt_covenants_markdown, _render_debt_covenants_terminal
        )

    @app.post(
        "/api/v1/seller/rev-rec",
        tags=["Seller OS"],
        summary="ASC 606 DEFERRED REVENUE WATERFALL: Hamilton 0c SSP allocation, ST/LT split & 5-way exact-cent proofs ($0)",
    )
    async def seller_rev_rec(payload: dict = Body(default_factory=dict)):  # noqa: B008
        """Run ASC 606 multi-element revenue recognition, Hamilton SSP allocation and deferred revenue waterfall."""
        from omni_one.packs.rev_rec import format_rev_rec_markdown, run_rev_rec_waterfall
        from omni_one.sdk.renderers import _render_rev_rec_terminal

        req = RevRecRequest.from_payload(payload)
        try:
            res = run_rev_rec_waterfall(
                req.rev_rec_payload,
                demo=req.demo,
                shop_name=req.shop_name,
                report_period=req.report_period,
            )
        except (TypeError, ValueError) as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

        bump("closes_total")
        return _format_sidecar_response(
            res, req.format, format_rev_rec_markdown, _render_rev_rec_terminal
        )

    @app.post(
        "/api/v1/seller/treasury-sweep",
        tags=["Seller OS"],
        summary="CORPORATE TREASURY FDIC SWEEP & US T-BILL LADDER: 0c sweep conservation, $250k per-charter compliance & state-tax-exempt TEY ($0)",
    )
    async def seller_treasury_sweep(payload: dict = Body(default_factory=dict)):  # noqa: B008
        """Optimize multi-bank corporate cash FDIC sweeps, T+0 liquidity floors and ACT/360 US T-Bill yield ladders."""
        from omni_one.packs.treasury_sweep import (
            format_treasury_sweep_markdown,
            optimize_treasury_sweep,
        )
        from omni_one.sdk.renderers import _render_treasury_sweep_terminal

        req = TreasurySweepRequest.from_payload(payload)
        try:
            res = optimize_treasury_sweep(
                req.treasury_payload,
                demo=req.demo,
                shop_name=req.shop_name,
                as_of_date=req.as_of_date,
                state_tax_rate_pct=req.state_tax_rate_pct,
                federal_tax_rate_pct=req.federal_tax_rate_pct,
            )
        except (TypeError, ValueError) as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

        bump("closes_total")
        return _format_sidecar_response(
            res, req.format, format_treasury_sweep_markdown, _render_treasury_sweep_terminal
        )

    @app.post(
        "/api/v1/seller/inventory-costing",
        tags=["Seller OS"],
        summary="ASC 330 PERPETUAL INVENTORY COSTING & LCNRV AUDIT: FIFO/LIFO/WAC 0c GAFS conservation, LIFO Reserve duality & CPA journal ($0)",
    )
    async def seller_inventory_costing(payload: dict = Body(default_factory=dict)):  # noqa: B008
        """Audit ASC 330 perpetual FIFO/LIFO/WAC inventory valuation, LIFO Reserve tax shield and LCNRV write-downs."""
        from omni_one.packs.inventory_costing import (
            audit_inventory_costing,
            format_inventory_costing_markdown,
        )
        from omni_one.sdk.renderers import _render_inventory_costing_terminal

        req = InventoryCostingRequest.from_payload(payload)
        try:
            res = audit_inventory_costing(
                req.costing_payload,
                demo=req.demo,
                shop_name=req.shop_name,
                period=req.period,
                reporting_method=req.reporting_method,
                marginal_tax_rate_pct=req.marginal_tax_rate_pct,
            )
        except (TypeError, ValueError) as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

        bump("closes_total")
        return _format_sidecar_response(
            res, req.format, format_inventory_costing_markdown, _render_inventory_costing_terminal
        )

    @app.post(
        "/api/v1/seller/tax-provision",
        tags=["Seller OS"],
        summary="ASC 740 CORPORATE TAX PROVISION, IRC §41 R&D CREDIT & IRC §6655 SAFE HARBOR: 5-way 0c proofs & CPA journal ($0)",
    )
    async def seller_tax_provision(payload: dict = Body(default_factory=dict)):  # noqa: B008
        """Compute ASC 740 corporate income tax provision, Schedule M-1 bridge, IRC §41 R&D credit and IRC §6655 safe harbor."""
        from omni_one.packs.tax_provision import (
            compute_tax_provision,
            format_tax_provision_markdown,
        )
        from omni_one.sdk.renderers import _render_tax_provision_terminal

        req = TaxProvisionRequest.from_payload(payload)
        try:
            res = compute_tax_provision(
                req.tax_payload,
                demo=req.demo,
                shop_name=req.shop_name,
                tax_year=req.tax_year,
                federal_rate_pct=req.federal_rate_pct,
                state_rate_pct=req.state_rate_pct,
            )
        except (TypeError, ValueError) as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

        bump("closes_total")
        return _format_sidecar_response(
            res, req.format, format_tax_provision_markdown, _render_tax_provision_terminal
        )

    @app.post(
        "/api/v1/seller/board-pack",
        tags=["Seller OS"],
        summary="8-ENGINE BOARD PACK & MERKLE-OF-MERKLES GOVERNANCE ORCHESTRATOR: 100-pt rubric, resolutions & strict-CSP HTML ($0)",
    )
    async def seller_board_pack(payload: dict = Body(default_factory=dict)):  # noqa: B008
        """Orchestrate 8 deterministic corporate-finance engines live into a Merkle-of-Merkles Board Pack (JSON, HTML, Markdown, or terminal)."""
        from omni_one.packs.board_pack import (
            BOARD_PACK_HTML_CSP,
            format_board_pack_markdown,
            generate_board_pack,
            render_board_pack_html,
        )
        from omni_one.sdk.renderers import _render_board_pack_terminal

        req = BoardPackRequest.from_payload(payload)
        try:
            res = generate_board_pack(
                req.board_payload,
                demo=req.demo,
                company_name=req.company_name,
                quarter=req.quarter,
                prepared_for=req.prepared_for,
                include_html=req.include_html or (req.format == "html"),
            )
        except (TypeError, ValueError) as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

        bump("closes_total")
        if req.format == "html":
            html_str = str(res.get("rendered_html") or render_board_pack_html(res))
            return HTMLResponse(
                content=html_str,
                media_type="text/html; charset=utf-8",
                headers={
                    "Content-Security-Policy": BOARD_PACK_HTML_CSP,
                    "X-Board-Pack-Merkle-Root": str(res.get("board_pack_merkle_root") or ""),
                },
            )
        return _format_sidecar_response(
            res, req.format, format_board_pack_markdown, _render_board_pack_terminal
        )

    @app.post(
        "/api/v1/seller/lease-accounting",
        tags=["Seller OS"],
        summary="ASC 842 / IFRS 16 LEASE ACCOUNTING & FOOTNOTE AUDIT: 6-way 0c ROU/liability proofs, maturity tie-out & CPA journal ($0)",
    )
    async def seller_lease_accounting(payload: dict = Body(default_factory=dict)):  # noqa: B008
        """Audit ASC 842 / IFRS 16 operating and finance leases, ROU amortization, maturity footnotes and CPA journals."""
        from omni_one.packs.lease_accounting import (
            audit_leases,
            format_lease_accounting_markdown,
        )
        from omni_one.sdk.renderers import _render_lease_accounting_terminal

        req = LeaseAccountingRequest.from_payload(payload)
        try:
            res = audit_leases(
                req.lease_payload,
                demo=req.demo,
                shop_name=req.shop_name,
                as_of_period=req.as_of_period,
                report_month_index=req.report_month_index,
            )
        except (TypeError, ValueError) as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

        bump("closes_total")
        return _format_sidecar_response(
            res, req.format, format_lease_accounting_markdown, _render_lease_accounting_terminal
        )

    @app.post(
        "/api/v1/seller/valuation",
        tags=["Seller OS"],
        summary="5-YEAR CAPM/WACC DCF & COMPS VALUATION ENGINE: 0c UFCF/EV/equity bridge, 5x5 monotonicity & Football Field ($0)",
    )
    async def seller_valuation(payload: dict = Body(default_factory=dict)):  # noqa: B008
        """Run institutional 5-year CAPM/WACC DCF, 5x5 sensitivity matrix, Rule of 40 and Comps Football Field valuation."""
        from omni_one.packs.valuation_engine import format_valuation_markdown, run_valuation
        from omni_one.sdk.renderers import _render_valuation_terminal

        req = ValuationRequest.from_payload(payload)
        try:
            res = run_valuation(
                req.valuation_payload,
                demo=req.demo,
                company_name=req.company_name,
                valuation_date=req.valuation_date,
                wacc_override_pct=req.wacc_override_pct,
                terminal_growth_pct=req.terminal_growth_pct,
                exit_ebitda_multiple=req.exit_ebitda_multiple,
            )
        except (TypeError, ValueError) as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

        bump("closes_total")
        return _format_sidecar_response(
            res, req.format, format_valuation_markdown, _render_valuation_terminal
        )


__all__ = [
    "BoardPackRequest",
    "CapTableRequest",
    "DebtCovenantsRequest",
    "IntercompanyRequest",
    "InventoryCostingRequest",
    "LeaseAccountingRequest",
    "RevRecRequest",
    "TaxProvisionRequest",
    "TreasurySweepRequest",
    "ValuationRequest",
    "mount_institutional_sidecar_routes",
]
