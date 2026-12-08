"""
Omni-One REST API Seller OS & sidecar routes (`/api/v1/seller/*`).

Registers Daily Close, ephemeral multipart upload close, VCP verification &
selective-disclosure proof cards, Morning Brief HTML digest (GET/POST), Tax &
Cash Reserve Vault, Double-Entry General Ledger & CPA exports, Cryptographic
Close Diff, Self-Verifying CPA Audit Packet, Multi-Currency FX Normalization,
Margin Sentinel, Notification Payloads, Marketplace Fee Schedule Auditor,
Multi-Shop Portfolio Consolidator, Working-Capital Cash Runway, Customer Cohorts
& RFM/LTV, IRS 1099-K / Schedule C Tax-Season Reconciliation, Unit-Economics
SKU Pricing & Bundle Optimizer, Landed-Cost & Tariff Margin Shield, Dead-Stock
& Liquidation Markdown Planner, Ad-Spend POAS & Stop-Loss Reallocator, Unified
Autonomous CFO Decision Brief Orchestrator, Subscription & Recurring Revenue
MRR/ARR Waterfall & Dunning Recovery, US 50-State (+DC) Economic Sales-Tax Nexus
Monitor, Multi-Processor Payout Reconciliation, Visa VAMP/Mastercard ECP Chargeback
& Return-Fraud Shield, GAAP 3-Statement Financial Package & Strict-CSP HTML Lender
Pack, Multi-Warehouse Inventory Rebalancer & Safety-Stock Planner, B2B Wholesale AR
Aging & CECL Credit Shield, Promo & Discount-Stacking Margin-Erosion Auditor, FP&A
Operating Budget-vs-Actuals & Price/Volume Variance, Supplier OTIF Scorecard & Unit
Cost-Creep Auditor, Employer Payroll Burden & Tiered Commissions, Parcel Shipping
Carrier DIM-Weight & GSR Auditor, Startup Cap Table / SAFE / Option-Pool Shuffle &
Exit Waterfall Simulator, Multi-Entity ASC 830 FX Intercompany Consolidation, Debt
Schedule / Bank Covenant Compliance & SOFR Rate-Shock Stress Engine, ASC 606 Multi-Element
Revenue Recognition & Deferred Revenue Waterfall Engine, Action Checklist (GET/POST),
What-If Simulator, Longitudinal History, and Daily Close CSV export.
$0, offline-first.
"""
from __future__ import annotations

import json
import math
import re
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from fastapi import Body, FastAPI, File, Form, HTTPException, Query, UploadFile
from fastapi.responses import HTMLResponse, PlainTextResponse, Response

from omni_one.api.routes.meta import bump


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
        raw_seed = payload.get("seed", 42)
        if isinstance(raw_seed, bool):
            raise HTTPException(status_code=400, detail="seed must be an integer")
        try:
            seed = int(raw_seed) if raw_seed is not None else 42
        except (TypeError, ValueError) as exc:
            raise HTTPException(status_code=400, detail=f"Invalid seed: {raw_seed!r}") from exc

        fmt = str(payload.get("format") or "json").strip().lower()
        if fmt not in {"json", "markdown", "terminal"}:
            raise HTTPException(
                status_code=400,
                detail=f"Unsupported cap-table format {fmt!r}. Use json|markdown|terminal.",
            )

        raw_demo = payload.get("demo", True)
        if raw_demo is not None and not isinstance(raw_demo, bool):
            raise HTTPException(status_code=400, detail="demo must be a boolean")
        demo_flag = True if raw_demo is None else raw_demo

        raw_shop = (
            payload.get("shop_name")
            if payload.get("shop_name") is not None
            else payload.get("shop")
        )
        if raw_shop is not None and not isinstance(raw_shop, str):
            raise HTTPException(status_code=400, detail="shop_name must be a string")
        shop_name = raw_shop if raw_shop is not None else "our shop"

        raw_round = payload.get("round_name")
        if raw_round is not None and not isinstance(raw_round, str):
            raise HTTPException(status_code=400, detail="round_name must be a string")
        round_name = raw_round if raw_round is not None else "Series A"

        raw_part = payload.get("participating_preferred")
        if raw_part is not None and not isinstance(raw_part, bool):
            raise HTTPException(
                status_code=400, detail="participating_preferred must be a boolean"
            )

        raw_exits = payload.get("exit_valuations_usd")
        if raw_exits is not None and not isinstance(raw_exits, list):
            raise HTTPException(
                status_code=400, detail="exit_valuations_usd must be a list of numbers"
            )

        cap_payload: dict[str, Any] | None
        use_demo: bool
        if "cap_table_payload" in payload and payload["cap_table_payload"] is not None:
            raw_cp = payload["cap_table_payload"]
            if not isinstance(raw_cp, dict):
                raise HTTPException(
                    status_code=400, detail="cap_table_payload must be a JSON object"
                )
            cap_payload = raw_cp
            use_demo = False
        elif any(
            k in payload and payload[k] is not None
            for k in ("pre_round_holders", "existing_holders", "holders")
        ):
            cap_payload = {}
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
            ):
                if k in payload and payload[k] is not None:
                    cap_payload[k] = payload[k]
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
        raw_seed = payload.get("seed", 42)
        if isinstance(raw_seed, bool):
            raise HTTPException(status_code=400, detail="seed must be an integer")
        try:
            seed = int(raw_seed) if raw_seed is not None else 42
        except (TypeError, ValueError) as exc:
            raise HTTPException(status_code=400, detail=f"Invalid seed: {raw_seed!r}") from exc

        fmt = str(payload.get("format") or "json").strip().lower()
        if fmt not in {"json", "markdown", "terminal"}:
            raise HTTPException(
                status_code=400,
                detail=f"Unsupported intercompany format {fmt!r}. Use json|markdown|terminal.",
            )

        raw_demo = payload.get("demo", True)
        if raw_demo is not None and not isinstance(raw_demo, bool):
            raise HTTPException(status_code=400, detail="demo must be a boolean")
        demo_flag = True if raw_demo is None else raw_demo

        raw_group = payload.get("group_name")
        if raw_group is not None and not isinstance(raw_group, str):
            raise HTTPException(status_code=400, detail="group_name must be a string")
        group_name = raw_group if raw_group is not None else "Omni-One Holdings Inc."

        raw_ccy = (
            payload.get("reporting_currency")
            if payload.get("reporting_currency") is not None
            else payload.get("currency")
        )
        if raw_ccy is not None and not isinstance(raw_ccy, str):
            raise HTTPException(status_code=400, detail="reporting_currency must be a string")
        reporting_currency = raw_ccy if raw_ccy is not None else "USD"

        raw_period = payload.get("period")
        if raw_period is not None and not isinstance(raw_period, str):
            raise HTTPException(status_code=400, detail="period must be a string")
        period = raw_period if raw_period is not None else "2026-Q4"

        cons_payload: dict[str, Any] | None
        use_demo: bool
        if "consolidation_payload" in payload and payload["consolidation_payload"] is not None:
            raw_cp = payload["consolidation_payload"]
            if not isinstance(raw_cp, dict):
                raise HTTPException(
                    status_code=400, detail="consolidation_payload must be a JSON object"
                )
            cons_payload = raw_cp
            use_demo = False
        elif "entities" in payload and payload["entities"] is not None:
            cons_payload = {}
            for k in (
                "group_name",
                "reporting_currency",
                "period",
                "entities",
                "intercompany_pairs",
            ):
                if k in payload and payload[k] is not None:
                    cons_payload[k] = payload[k]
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
        raw_seed = payload.get("seed", 42)
        if isinstance(raw_seed, bool):
            raise HTTPException(status_code=400, detail="seed must be an integer")
        try:
            seed = int(raw_seed) if raw_seed is not None else 42
        except (TypeError, ValueError) as exc:
            raise HTTPException(status_code=400, detail=f"Invalid seed: {raw_seed!r}") from exc

        fmt = str(payload.get("format") or "json").strip().lower()
        if fmt not in {"json", "markdown", "terminal"}:
            raise HTTPException(
                status_code=400,
                detail=f"Unsupported debt-covenants format {fmt!r}. Use json|markdown|terminal.",
            )

        raw_demo = payload.get("demo", True)
        if raw_demo is not None and not isinstance(raw_demo, bool):
            raise HTTPException(status_code=400, detail="demo must be a boolean")
        demo_flag = True if raw_demo is None else raw_demo

        raw_shop = (
            payload.get("shop_name")
            if payload.get("shop_name") is not None
            else payload.get("shop")
        )
        if raw_shop is not None and not isinstance(raw_shop, str):
            raise HTTPException(status_code=400, detail="shop_name must be a string")
        shop_name = raw_shop if raw_shop is not None else "our shop"

        raw_period = payload.get("period")
        if raw_period is not None and not isinstance(raw_period, str):
            raise HTTPException(status_code=400, detail="period must be a string")
        period = raw_period if raw_period is not None else "2026-Q4"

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
            raw_dp = payload["debt_payload"]
            if not isinstance(raw_dp, dict):
                raise HTTPException(
                    status_code=400, detail="debt_payload must be a JSON object"
                )
            debt_payload = raw_dp
            use_demo = False
        elif "facilities" in payload and payload["facilities"] is not None:
            debt_payload = {}
            for k in (
                "shop_name",
                "period",
                "financial_metrics",
                "metrics",
                "facilities",
                "covenants",
            ):
                if k in payload and payload[k] is not None:
                    debt_payload[k] = payload[k]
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
        raw_seed = payload.get("seed", 42)
        if isinstance(raw_seed, bool):
            raise HTTPException(status_code=400, detail="seed must be an integer")
        try:
            seed = int(raw_seed) if raw_seed is not None else 42
        except (TypeError, ValueError) as exc:
            raise HTTPException(status_code=400, detail=f"Invalid seed: {raw_seed!r}") from exc

        fmt = str(payload.get("format") or "json").strip().lower()
        if fmt not in {"json", "markdown", "terminal"}:
            raise HTTPException(
                status_code=400,
                detail=f"Unsupported rev-rec format {fmt!r}. Use json|markdown|terminal.",
            )

        raw_demo = payload.get("demo", True)
        if raw_demo is not None and not isinstance(raw_demo, bool):
            raise HTTPException(status_code=400, detail="demo must be a boolean")
        demo_flag = True if raw_demo is None else raw_demo

        raw_shop = (
            payload.get("shop_name")
            if payload.get("shop_name") is not None
            else payload.get("shop")
        )
        if raw_shop is not None and not isinstance(raw_shop, str):
            raise HTTPException(status_code=400, detail="shop_name must be a string")
        shop_name = raw_shop if raw_shop is not None else "our shop"

        raw_period = (
            payload.get("report_period")
            if payload.get("report_period") is not None
            else payload.get("period")
        )
        if raw_period is not None and not isinstance(raw_period, str):
            raise HTTPException(status_code=400, detail="report_period must be a string")
        report_period = raw_period if raw_period is not None else "2026-12"

        rr_payload: dict[str, Any] | None
        use_demo: bool
        if "rev_rec_payload" in payload and payload["rev_rec_payload"] is not None:
            raw_rp = payload["rev_rec_payload"]
            if not isinstance(raw_rp, dict):
                raise HTTPException(
                    status_code=400, detail="rev_rec_payload must be a JSON object"
                )
            rr_payload = raw_rp
            use_demo = False
        elif "contracts" in payload and payload["contracts"] is not None:
            rr_payload = {}
            for k in (
                "shop_name",
                "report_period",
                "horizon_start",
                "horizon_end",
                "contracts",
            ):
                if k in payload and payload[k] is not None:
                    rr_payload[k] = payload[k]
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
        raw_seed = payload.get("seed", 42)
        if isinstance(raw_seed, bool):
            raise HTTPException(status_code=400, detail="seed must be an integer")
        try:
            seed = int(raw_seed) if raw_seed is not None else 42
        except (TypeError, ValueError) as exc:
            raise HTTPException(status_code=400, detail=f"Invalid seed: {raw_seed!r}") from exc

        fmt = str(payload.get("format") or "json").strip().lower()
        if fmt not in {"json", "markdown", "terminal"}:
            raise HTTPException(
                status_code=400,
                detail=f"Unsupported treasury-sweep format {fmt!r}. Use json|markdown|terminal.",
            )

        raw_demo = payload.get("demo", True)
        if raw_demo is not None and not isinstance(raw_demo, bool):
            raise HTTPException(status_code=400, detail="demo must be a boolean")
        demo_flag = True if raw_demo is None else raw_demo

        raw_shop = (
            payload.get("shop_name")
            if payload.get("shop_name") is not None
            else payload.get("shop")
        )
        if raw_shop is not None and not isinstance(raw_shop, str):
            raise HTTPException(status_code=400, detail="shop_name must be a string")
        shop_name = raw_shop if raw_shop is not None else "our shop"

        raw_as_of = payload.get("as_of_date")
        if raw_as_of is not None and not isinstance(raw_as_of, str):
            raise HTTPException(status_code=400, detail="as_of_date must be a string")
        as_of_date = raw_as_of if raw_as_of is not None else "2026-12-07"

        raw_state = payload.get("state_tax_rate_pct")
        state_tax_rate_pct: float | None = None
        if raw_state is not None:
            if isinstance(raw_state, bool) or not isinstance(raw_state, (int, float)):
                raise HTTPException(
                    status_code=400, detail="state_tax_rate_pct must be a finite number"
                )
            f_state = float(raw_state)
            if not math.isfinite(f_state):
                raise HTTPException(
                    status_code=400, detail="state_tax_rate_pct must be finite"
                )
            state_tax_rate_pct = f_state

        raw_fed = payload.get("federal_tax_rate_pct")
        federal_tax_rate_pct: float | None = None
        if raw_fed is not None:
            if isinstance(raw_fed, bool) or not isinstance(raw_fed, (int, float)):
                raise HTTPException(
                    status_code=400, detail="federal_tax_rate_pct must be a finite number"
                )
            f_fed = float(raw_fed)
            if not math.isfinite(f_fed):
                raise HTTPException(
                    status_code=400, detail="federal_tax_rate_pct must be finite"
                )
            federal_tax_rate_pct = f_fed

        ts_payload: dict[str, Any] | None
        use_demo: bool
        if "treasury_payload" in payload and payload["treasury_payload"] is not None:
            raw_tp = payload["treasury_payload"]
            if not isinstance(raw_tp, dict):
                raise HTTPException(
                    status_code=400, detail="treasury_payload must be a JSON object"
                )
            ts_payload = raw_tp
            use_demo = False
        elif "accounts" in payload and payload["accounts"] is not None:
            ts_payload = {}
            for k in (
                "shop_name",
                "as_of_date",
                "policy",
                "accounts",
                "destinations",
            ):
                if k in payload and payload[k] is not None:
                    ts_payload[k] = payload[k]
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
        raw_seed = payload.get("seed", 42)
        if isinstance(raw_seed, bool):
            raise HTTPException(status_code=400, detail="seed must be an integer")
        try:
            seed = int(raw_seed) if raw_seed is not None else 42
        except (TypeError, ValueError) as exc:
            raise HTTPException(status_code=400, detail=f"Invalid seed: {raw_seed!r}") from exc

        fmt = str(payload.get("format") or "json").strip().lower()
        if fmt not in {"json", "markdown", "terminal"}:
            raise HTTPException(
                status_code=400,
                detail=f"Unsupported inventory-costing format {fmt!r}. Use json|markdown|terminal.",
            )

        raw_demo = payload.get("demo", True)
        if raw_demo is not None and not isinstance(raw_demo, bool):
            raise HTTPException(status_code=400, detail="demo must be a boolean")
        demo_flag = True if raw_demo is None else raw_demo

        raw_shop = (
            payload.get("shop_name")
            if payload.get("shop_name") is not None
            else payload.get("shop")
        )
        if raw_shop is not None and not isinstance(raw_shop, str):
            raise HTTPException(status_code=400, detail="shop_name must be a string")
        shop_name = raw_shop if raw_shop is not None else "our shop"

        raw_period = payload.get("period")
        if raw_period is not None and not isinstance(raw_period, str):
            raise HTTPException(status_code=400, detail="period must be a string")
        period = raw_period if raw_period is not None else "2026-Q4"

        raw_method = (
            payload.get("reporting_method")
            if payload.get("reporting_method") is not None
            else payload.get("method")
        )
        if raw_method is not None and not isinstance(raw_method, str):
            raise HTTPException(status_code=400, detail="reporting_method must be a string")
        reporting_method = raw_method if raw_method is not None else "FIFO"

        raw_tax = (
            payload.get("marginal_tax_rate_pct")
            if payload.get("marginal_tax_rate_pct") is not None
            else payload.get("tax_rate_pct")
        )
        marginal_tax_rate_pct: float | None = None
        if raw_tax is not None:
            if isinstance(raw_tax, bool) or not isinstance(raw_tax, (int, float)):
                raise HTTPException(
                    status_code=400, detail="marginal_tax_rate_pct must be a finite number"
                )
            f_tax = float(raw_tax)
            if not math.isfinite(f_tax):
                raise HTTPException(
                    status_code=400, detail="marginal_tax_rate_pct must be finite"
                )
            marginal_tax_rate_pct = f_tax

        ic_payload: dict[str, Any] | None
        use_demo: bool
        if "costing_payload" in payload and payload["costing_payload"] is not None:
            raw_cp = payload["costing_payload"]
            if not isinstance(raw_cp, dict):
                raise HTTPException(
                    status_code=400, detail="costing_payload must be a JSON object"
                )
            ic_payload = raw_cp
            use_demo = False
        elif "skus" in payload and payload["skus"] is not None:
            ic_payload = {}
            for k in (
                "shop_name",
                "period",
                "reporting_method",
                "marginal_tax_rate_pct",
                "skus",
            ):
                if k in payload and payload[k] is not None:
                    ic_payload[k] = payload[k]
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
        raw_seed = payload.get("seed", 42)
        if isinstance(raw_seed, bool):
            raise HTTPException(status_code=400, detail="seed must be an integer")
        try:
            seed = int(raw_seed) if raw_seed is not None else 42
        except (TypeError, ValueError) as exc:
            raise HTTPException(status_code=400, detail=f"Invalid seed: {raw_seed!r}") from exc

        fmt = str(payload.get("format") or "json").strip().lower()
        if fmt not in {"json", "markdown", "terminal"}:
            raise HTTPException(
                status_code=400,
                detail=f"Unsupported tax-provision format {fmt!r}. Use json|markdown|terminal.",
            )

        raw_demo = payload.get("demo", True)
        if raw_demo is not None and not isinstance(raw_demo, bool):
            raise HTTPException(status_code=400, detail="demo must be a boolean")
        demo_flag = True if raw_demo is None else raw_demo

        raw_shop = (
            payload.get("shop_name")
            if payload.get("shop_name") is not None
            else payload.get("shop")
        )
        if raw_shop is not None and not isinstance(raw_shop, str):
            raise HTTPException(status_code=400, detail="shop_name must be a string")
        shop_name = raw_shop if raw_shop is not None else "our shop"

        raw_year = payload.get("tax_year")
        if raw_year is not None:
            if isinstance(raw_year, bool) or not isinstance(raw_year, int):
                raise HTTPException(status_code=400, detail="tax_year must be an integer")
            tax_year = raw_year
        else:
            tax_year = 2026

        raw_fed = payload.get("federal_rate_pct")
        federal_rate_pct: float | None = None
        if raw_fed is not None:
            if isinstance(raw_fed, bool) or not isinstance(raw_fed, (int, float)):
                raise HTTPException(
                    status_code=400, detail="federal_rate_pct must be a finite number"
                )
            f_fed = float(raw_fed)
            if not math.isfinite(f_fed):
                raise HTTPException(status_code=400, detail="federal_rate_pct must be finite")
            federal_rate_pct = f_fed

        raw_state = payload.get("state_rate_pct")
        state_rate_pct: float | None = None
        if raw_state is not None:
            if isinstance(raw_state, bool) or not isinstance(raw_state, (int, float)):
                raise HTTPException(
                    status_code=400, detail="state_rate_pct must be a finite number"
                )
            f_state = float(raw_state)
            if not math.isfinite(f_state):
                raise HTTPException(status_code=400, detail="state_rate_pct must be finite")
            state_rate_pct = f_state

        tp_payload: dict[str, Any] | None
        use_demo: bool
        if "tax_payload" in payload and payload["tax_payload"] is not None:
            raw_tp = payload["tax_payload"]
            if not isinstance(raw_tp, dict):
                raise HTTPException(
                    status_code=400, detail="tax_payload must be a JSON object"
                )
            tp_payload = raw_tp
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
            tp_payload = {}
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
            ):
                if k in payload and payload[k] is not None:
                    tp_payload[k] = payload[k]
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
        raw_seed = payload.get("seed", 42)
        if isinstance(raw_seed, bool):
            raise HTTPException(status_code=400, detail="seed must be an integer")
        try:
            seed = int(raw_seed) if raw_seed is not None else 42
        except (TypeError, ValueError) as exc:
            raise HTTPException(status_code=400, detail=f"Invalid seed: {raw_seed!r}") from exc

        fmt = str(payload.get("format") or "json").strip().lower()
        if fmt not in {"json", "markdown", "terminal", "html"}:
            raise HTTPException(
                status_code=400,
                detail=f"Unsupported board-pack format {fmt!r}. Use json|markdown|terminal|html.",
            )

        raw_demo = payload.get("demo", True)
        if raw_demo is not None and not isinstance(raw_demo, bool):
            raise HTTPException(status_code=400, detail="demo must be a boolean")
        demo_flag = True if raw_demo is None else raw_demo

        raw_company = payload.get("company_name")
        if raw_company is not None and not isinstance(raw_company, str):
            raise HTTPException(status_code=400, detail="company_name must be a string")
        company_name = raw_company if raw_company is not None else "Omni-One Holdings Inc."

        raw_quarter = payload.get("quarter")
        if raw_quarter is not None and not isinstance(raw_quarter, str):
            raise HTTPException(status_code=400, detail="quarter must be a string")
        quarter = raw_quarter if raw_quarter is not None else "2026-Q4"

        raw_prepared = payload.get("prepared_for")
        if raw_prepared is not None and not isinstance(raw_prepared, str):
            raise HTTPException(status_code=400, detail="prepared_for must be a string")
        prepared_for = (
            raw_prepared
            if raw_prepared is not None
            else "Board of Directors & Institutional Investors"
        )

        raw_include_html = payload.get("include_html", True)
        if raw_include_html is not None and not isinstance(raw_include_html, bool):
            raise HTTPException(status_code=400, detail="include_html must be a boolean")
        include_html = True if raw_include_html is None else raw_include_html

        bp_payload: dict[str, Any] | None
        use_demo: bool
        if "board_payload" in payload and payload["board_payload"] is not None:
            raw_bp = payload["board_payload"]
            if not isinstance(raw_bp, dict):
                raise HTTPException(
                    status_code=400, detail="board_payload must be a JSON object"
                )
            bp_payload = raw_bp
            use_demo = False
        elif "engine_inputs" in payload and payload["engine_inputs"] is not None:
            raw_ei = payload["engine_inputs"]
            if not isinstance(raw_ei, dict):
                raise HTTPException(
                    status_code=400, detail="engine_inputs must be a JSON object"
                )
            bp_payload = {}
            for k in ("company_name", "quarter", "prepared_for", "engine_inputs"):
                if k in payload and payload[k] is not None:
                    bp_payload[k] = payload[k]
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


_UPLOAD_ALLOWED_EXT = {
    ".csv", ".tsv", ".txt", ".json", ".eml", ".md", ".log",
    ".jpg", ".jpeg", ".png", ".webp", ".pdf",
}
_UPLOAD_MAX_FILES = 25
_UPLOAD_MAX_TOTAL_BYTES = 10 * 1024 * 1024  # 10 MB total
_UPLOAD_MAX_FILE_BYTES = 5 * 1024 * 1024    # 5 MB per file


def _safe_upload_name(raw: str, idx: int) -> str:
    base = Path(str(raw or f"file_{idx}.csv")).name
    clean = re.sub(r"[^A-Za-z0-9._\-]", "_", base).lstrip(".")
    return clean[:120] or f"file_{idx}.csv"


def _resolve_folder_or_400(folder: str) -> Path:
    from omni_one.infra.security import resolve_seller_folder as _resolve

    try:
        return _resolve(str(folder))
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


def _load_close_from_path_for_api(raw_path: str) -> dict[str, Any]:
    """Safely load a close JSON object from a directory (containing close.json) or JSON file."""
    p = Path(str(raw_path)).expanduser()
    if p.exists() and p.is_dir():
        safe_dir = _resolve_folder_or_400(str(p))
        c_file = (safe_dir / "close.json").resolve()
        if not c_file.is_relative_to(safe_dir):
            raise HTTPException(status_code=400, detail=f"Close path escapes allowed root: {raw_path}")
    else:
        parent = p.parent if str(p.parent) else Path(".")
        safe_parent = _resolve_folder_or_400(str(parent))
        c_file = (safe_parent / p.name).resolve()
        if not c_file.is_relative_to(safe_parent):
            raise HTTPException(status_code=400, detail=f"Close path escapes allowed root: {raw_path}")
    if not c_file.exists() or not c_file.is_file():
        raise HTTPException(status_code=400, detail=f"close.json not found at {c_file}")
    try:
        data = json.loads(c_file.read_text(encoding="utf-8"))
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"Invalid close JSON: {exc}") from exc
    if not isinstance(data, dict):
        raise HTTPException(status_code=400, detail=f"Close file must contain a JSON object: {c_file}")
    return data


def _resolve_close_and_proof_for_api(
    payload: dict[str, Any],
) -> tuple[dict[str, Any], dict[str, Any] | None]:
    """Resolve (close, optional_full_proof) from close, close_dir, folder, latest store, or demo."""
    from omni_one.core.proof import GENESIS_CHAIN, build_close_proof
    from omni_one.infra.store import LocalStore
    from omni_one.packs.seller_close import build_daily_close
    from omni_one.packs.seller_os import (
        build_seller_briefing,
        ingest_seller_folder,
        make_seller_demo_folder,
    )
    from omni_one.packs.seller_scenarios import run_all_scenarios

    shop = str(payload.get("shop") or "our shop")
    locale = str(payload.get("locale") or "en")
    seed = int(payload.get("seed", 42))

    provided_close = payload.get("close")
    if isinstance(provided_close, dict) and provided_close.get("kpis") is not None:
        provided_proof = payload.get("proof") if isinstance(payload.get("proof"), dict) else None
        return provided_close, provided_proof

    close_dir = payload.get("close_dir")
    if close_dir:
        cdir = _resolve_folder_or_400(str(close_dir))
        c_file = cdir / "close.json"
        if not c_file.exists():
            raise HTTPException(status_code=400, detail=f"close.json not found in {cdir}")
        c_obj = json.loads(c_file.read_text(encoding="utf-8"))
        p_file = cdir / "proof.json"
        p_obj = json.loads(p_file.read_text(encoding="utf-8")) if p_file.exists() else None
        return c_obj, p_obj

    folder = payload.get("folder")
    if folder:
        p = _resolve_folder_or_400(str(folder))
        events, _ = ingest_seller_folder(p)
        c_obj = build_daily_close(
            events,
            build_seller_briefing(events),
            run_all_scenarios(events),
            shop=shop,
            locale=locale,
            source_folder=p,
        )
        prev = str(((c_obj.get("proof") or {}).get("chain_prev")) or GENESIS_CHAIN)
        fp = build_close_proof(c_obj, events=events, source_folder=p, chain_prev=prev)
        return c_obj, fp

    if payload.get("demo") is False:
        latest = LocalStore().load_latest_close(shop)
        if latest and isinstance(latest.get("close"), dict):
            return latest["close"], latest.get("proof")

    with tempfile.TemporaryDirectory(prefix="omni-api-demo-") as tmp:
        d = make_seller_demo_folder(Path(tmp) / "d", seed=seed)
        events, _ = ingest_seller_folder(d)
        c_obj = build_daily_close(
            events,
            build_seller_briefing(events),
            run_all_scenarios(events),
            shop=shop,
            locale=locale,
            source_folder=d,
        )
        prev = str(((c_obj.get("proof") or {}).get("chain_prev")) or GENESIS_CHAIN)
        fp = build_close_proof(c_obj, events=events, source_folder=d, chain_prev=prev)
        return c_obj, fp


def mount_seller_sidecar_routes(app: FastAPI) -> None:
    """Register all Seller OS close and v2.0-v2.6 sidecar routes onto `app`."""

    @app.post("/api/v1/seller/close", tags=["Seller OS"], summary="DAILY CLOSE: profit + SKU P&L + reorder/PO + replies + leaks + VCP proof ($0)")
    async def seller_close(payload: dict) -> dict:
        """5-min morning ritual. demo=true or folder=path. Returns close bundle + VCP proof."""
        folder = payload.get("folder")
        use_demo = payload.get("demo", False) or not folder
        seed = int(payload.get("seed", 42))
        shop = str(payload.get("shop", "our shop"))
        locale = str(payload.get("locale", "en"))
        cash_budget = payload.get("cash_budget_usd")
        budget_f = float(cash_budget) if cash_budget not in (None, "") else None
        remember = bool(payload.get("remember", False))
        include_full_proof = bool(payload.get("include_full_proof", False))

        from omni_one.core.proof import GENESIS_CHAIN, build_close_proof
        from omni_one.packs.seller_close import build_daily_close
        from omni_one.packs.seller_os import (
            build_seller_briefing,
            ingest_seller_folder,
            make_seller_demo_folder,
        )
        from omni_one.packs.seller_scenarios import run_all_scenarios

        if use_demo:
            with tempfile.TemporaryDirectory() as tmp:
                d = make_seller_demo_folder(Path(tmp) / "d", seed=seed)
                events, report = ingest_seller_folder(d)
                b = build_seller_briefing(events)
                scen = run_all_scenarios(events)
                c = build_daily_close(
                    events, b, scen, shop=shop, locale=locale,
                    source_folder=d, cash_budget_usd=budget_f, remember=remember,
                )
                c["ingest_report"] = report
                if include_full_proof:
                    prev = ((c.get("proof") or {}).get("chain_prev")) or GENESIS_CHAIN
                    c["full_proof"] = build_close_proof(c, events=events, source_folder=d, chain_prev=str(prev))
                bump("closes_total")
                return c
        p = _resolve_folder_or_400(str(folder))
        events, report = ingest_seller_folder(p)
        b = build_seller_briefing(events)
        scen = run_all_scenarios(events)
        c = build_daily_close(
            events, b, scen, shop=shop, locale=locale,
            source_folder=p, cash_budget_usd=budget_f, remember=remember,
        )
        c["ingest_report"] = report
        if include_full_proof:
            prev = ((c.get("proof") or {}).get("chain_prev")) or GENESIS_CHAIN
            c["full_proof"] = build_close_proof(c, events=events, source_folder=p, chain_prev=str(prev))
        bump("closes_total")
        return c

    @app.post(
        "/api/v1/seller/close/upload",
        tags=["Seller OS"],
        summary="UPLOAD CLOSE: drop CSVs, DMs, reviews & invoice photos -> instant verified Daily Close (ephemeral, zero retention)",
    )
    async def seller_close_upload(
        files: list[UploadFile] = File(..., description="Messy shop files (CSVs, DMs, reviews, invoice photos)"),  # noqa: B008
        shop: str = Form(default="our shop"),
        locale: str = Form(default="en"),
        cash_budget_usd: float | None = Form(default=None),
        remember: bool = Form(default=False),
        include_full_proof: bool = Form(default=True),
    ) -> dict:
        """Zero-friction browser upload close. Files live only in an ephemeral temp dir wiped before return."""
        from omni_one.infra.security import check_upload, get_rate_limiter

        if not get_rate_limiter().allow("seller_close_upload"):
            raise HTTPException(status_code=429, detail="Rate limited. Try again shortly.")
        if not files:
            raise HTTPException(status_code=400, detail="At least one file is required")
        if len(files) > _UPLOAD_MAX_FILES:
            raise HTTPException(status_code=400, detail=f"Too many files ({len(files)} > {_UPLOAD_MAX_FILES})")

        from omni_one.core.proof import GENESIS_CHAIN, build_close_proof
        from omni_one.packs.seller_close import build_daily_close
        from omni_one.packs.seller_os import build_seller_briefing, ingest_seller_folder
        from omni_one.packs.seller_scenarios import run_all_scenarios

        total_bytes = 0
        uploaded_names: list[str] = []
        with tempfile.TemporaryDirectory(prefix="omni-upload-") as tmp:
            root = Path(tmp)
            for idx, uf in enumerate(files):
                safe_name = _safe_upload_name(uf.filename or f"upload_{idx}.csv", idx)
                ext = Path(safe_name).suffix.lower()
                if ext not in _UPLOAD_ALLOWED_EXT:
                    raise HTTPException(
                        status_code=400,
                        detail=f"Unsupported file type {ext or '(none)'} for {safe_name}",
                    )
                raw = await uf.read()
                if len(raw) > _UPLOAD_MAX_FILE_BYTES:
                    raise HTTPException(status_code=413, detail=f"File {safe_name} exceeds 5MB limit")
                total_bytes += len(raw)
                if total_bytes > _UPLOAD_MAX_TOTAL_BYTES:
                    raise HTTPException(status_code=413, detail="Total upload exceeds 10MB limit")
                if ext in {".jpg", ".jpeg", ".png", ".webp", ".pdf"} and len(raw) >= 10:
                    try:
                        check_upload(safe_name, raw, uf.content_type, max_mb=5)
                    except ValueError as ve:
                        raise HTTPException(status_code=400, detail=str(ve)) from ve
                dest = root / safe_name
                if dest.exists():
                    dest = root / f"{idx}_{safe_name}"
                dest.write_bytes(raw)
                uploaded_names.append(dest.name)

            events, report = ingest_seller_folder(root)
            b = build_seller_briefing(events)
            scen = run_all_scenarios(events)
            c = build_daily_close(
                events, b, scen, shop=shop, locale=locale,
                source_folder=root, cash_budget_usd=cash_budget_usd, remember=remember,
            )
            c["ingest_report"] = {
                **report,
                "uploaded_files": uploaded_names,
                "uploaded_bytes": total_bytes,
                "ephemeral_wiped": True,
            }
            if include_full_proof:
                prev = ((c.get("proof") or {}).get("chain_prev")) or GENESIS_CHAIN
                c["full_proof"] = build_close_proof(c, events=events, source_folder=root, chain_prev=str(prev))

        bump("closes_total")
        bump("close_uploads_total")
        return c

    @app.post(
        "/api/v1/seller/verify",
        tags=["Seller OS"],
        summary="VCP VERIFY: cryptographically verify close.json + proof.json Merkle roots, digest & chain ($0)",
    )
    async def seller_verify(payload: dict = Body(default_factory=dict)) -> dict:  # noqa: B008
        """Verify a Verifiable Close Protocol (VCP v1) proof receipt against a close bundle."""
        from omni_one.core.proof import verify_close_bundle, verify_close_proof

        close_dir = payload.get("close_dir")
        source_folder = payload.get("folder")
        expected_prev = payload.get("expected_prev_chain")
        recompute = bool(payload.get("recompute", False))

        if close_dir:
            cdir = _resolve_folder_or_400(str(close_dir))
            sdir = _resolve_folder_or_400(str(source_folder)) if source_folder else None
            res = verify_close_bundle(cdir, source_folder=sdir, expected_prev_chain=expected_prev, recompute=recompute)
            bump("close_verifies_total")
            return res

        close_obj = payload.get("close")
        proof_obj = payload.get("proof")
        if isinstance(close_obj, dict) and isinstance(proof_obj, dict):
            res = verify_close_proof(close_obj, proof_obj, expected_prev_chain=expected_prev)
            bump("close_verifies_total")
            return res

        raise HTTPException(status_code=400, detail="Provide either {close, proof} or {close_dir}")

    @app.post(
        "/api/v1/seller/prove",
        tags=["Seller OS"],
        summary="VCP SELECTIVE DISCLOSURE: prove a single KPI/claim (JSON or offline-verifying HTML certificate) ($0)",
    )
    async def seller_prove(payload: dict = Body(default_factory=dict)):  # noqa: B008
        """Issue a zero-PII VCP selective-disclosure Merkle inclusion proof or HTML certificate card."""
        from omni_one.core.proof import build_close_proof
        from omni_one.infra.store import LocalStore
        from omni_one.packs.proof_card import (
            build_selective_disclosure,
            list_available_claims,
            render_proof_certificate_html,
        )

        claim_id = str(payload.get("claim_id") or "kpi:true_profit")
        recipient = str(payload.get("recipient") or "")
        shop = str(payload.get("shop") or "our shop")
        fmt = str(payload.get("format") or "json").strip().lower()
        list_claims = bool(payload.get("list_claims", False))

        proof_obj: dict[str, Any] | None = None
        if isinstance(payload.get("proof"), dict):
            proof_obj = payload["proof"]
        elif payload.get("close_dir"):
            cdir = _resolve_folder_or_400(str(payload["close_dir"]))
            p_file = cdir / "proof.json"
            c_file = cdir / "close.json"
            if p_file.exists():
                proof_obj = json.loads(p_file.read_text(encoding="utf-8"))
            elif c_file.exists():
                proof_obj = build_close_proof(json.loads(c_file.read_text(encoding="utf-8")))
            else:
                raise HTTPException(status_code=400, detail=f"Neither proof.json nor close.json found in {cdir}")
        elif payload.get("demo") is False:
            latest = LocalStore().load_latest_close(shop)
            if latest:
                if isinstance(latest.get("proof"), dict) and latest["proof"].get("claims"):
                    proof_obj = latest["proof"]
                elif isinstance(latest.get("close"), dict):
                    proof_obj = build_close_proof(latest["close"])
            if proof_obj is None:
                raise HTTPException(status_code=404, detail=f"No persisted close found for shop {shop!r}")
        else:
            c_obj, fp = _resolve_close_and_proof_for_api(payload)
            proof_obj = fp if fp is not None else build_close_proof(c_obj)

        if list_claims:
            claims = list_available_claims(proof_obj)
            bump("close_verifies_total")
            return {
                "shop": proof_obj.get("shop", shop),
                "date": proof_obj.get("date", ""),
                "evidence_root": proof_obj.get("evidence_root", ""),
                "claim_count": len(claims),
                "claims": claims,
            }

        try:
            disclosure = build_selective_disclosure(proof_obj, claim_id, recipient=recipient)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc

        bump("close_verifies_total")
        if fmt == "html":
            return HTMLResponse(
                content=render_proof_certificate_html(disclosure),
                media_type="text/html; charset=utf-8",
            )
        return disclosure

    @app.get(
        "/api/v1/seller/digest.html",
        tags=["Seller OS"],
        response_class=HTMLResponse,
        summary="MORNING BRIEF HTML DIGEST (GET): zero-CDN printable HTML brief with inline SVG charts & Tax Vault ($0)",
    )
    async def seller_digest_html_get(
        demo: bool = True,
        seed: int = 42,
        shop: str = "our shop",
        locale: str = "en",
        sales_tax_rate_pct: float = 0.0,
        income_tax_rate_pct: float = 25.0,
        cash_on_hand_usd: float | None = None,
    ) -> HTMLResponse:
        from omni_one.packs.action_checklist import ActionChecklist
        from omni_one.packs.digest_html import render_morning_brief_html
        from omni_one.packs.tax_cash_reserve import compute_tax_cash_reserve

        close_obj, proof_obj = _resolve_close_and_proof_for_api(
            {"demo": demo, "seed": seed, "shop": shop, "locale": locale}
        )
        tax_res = compute_tax_cash_reserve(
            close_obj,
            sales_tax_rate_pct=sales_tax_rate_pct,
            income_tax_rate_pct=income_tax_rate_pct,
            cash_on_hand_usd=cash_on_hand_usd,
        )
        ck = ActionChecklist().list_items(shop)
        html_str = render_morning_brief_html(
            close_obj,
            tax_reserve=tax_res,
            checklist=ck if ck.get("items") else None,
            proof=proof_obj,
        )
        bump("closes_total")
        return HTMLResponse(content=html_str, media_type="text/html; charset=utf-8")

    @app.post(
        "/api/v1/seller/digest.html",
        tags=["Seller OS"],
        response_class=HTMLResponse,
        summary="MORNING BRIEF HTML DIGEST (POST): zero-CDN printable HTML brief from close/folder/demo ($0)",
    )
    async def seller_digest_html_post(payload: dict = Body(default_factory=dict)) -> HTMLResponse:  # noqa: B008
        from omni_one.packs.action_checklist import ActionChecklist
        from omni_one.packs.digest_html import render_morning_brief_html
        from omni_one.packs.tax_cash_reserve import compute_tax_cash_reserve

        close_obj, proof_obj = _resolve_close_and_proof_for_api(payload)
        shop = str(payload.get("shop") or close_obj.get("shop") or "our shop")
        cash_raw = payload.get("cash_on_hand_usd")
        cash_val = float(cash_raw) if cash_raw not in (None, "") else None
        tax_res = compute_tax_cash_reserve(
            close_obj,
            sales_tax_rate_pct=float(payload.get("sales_tax_rate_pct", 0.0) or 0.0),
            income_tax_rate_pct=float(
                payload.get("income_tax_rate_pct", 25.0)
                if payload.get("income_tax_rate_pct") is not None
                else 25.0
            ),
            cash_on_hand_usd=cash_val,
            upcoming_bills_usd=float(payload.get("upcoming_bills_usd", 0.0) or 0.0),
            period_days=int(payload.get("period_days", 7) or 7),
        )
        ck = ActionChecklist().list_items(shop)
        html_str = render_morning_brief_html(
            close_obj,
            tax_reserve=tax_res,
            checklist=ck if ck.get("items") else None,
            proof=proof_obj,
        )
        bump("closes_total")
        return HTMLResponse(content=html_str, media_type="text/html; charset=utf-8")

    @app.post(
        "/api/v1/seller/tax-reserve",
        tags=["Seller OS"],
        summary="TAX & CASH RESERVE VAULT: deterministic sales/income tax escrow, restock reserve & Safe-to-Spend ($0)",
    )
    async def seller_tax_reserve(payload: dict = Body(default_factory=dict)) -> dict:  # noqa: B008
        from omni_one.packs.tax_cash_reserve import compute_tax_cash_reserve

        close_obj, _ = _resolve_close_and_proof_for_api(payload)
        cash_raw = payload.get("cash_on_hand_usd")
        cash_val = float(cash_raw) if cash_raw not in (None, "") else None
        res = compute_tax_cash_reserve(
            close_obj,
            sales_tax_rate_pct=float(payload.get("sales_tax_rate_pct", 0.0) or 0.0),
            income_tax_rate_pct=float(
                payload.get("income_tax_rate_pct", 25.0)
                if payload.get("income_tax_rate_pct") is not None
                else 25.0
            ),
            cash_on_hand_usd=cash_val,
            upcoming_bills_usd=float(payload.get("upcoming_bills_usd", 0.0) or 0.0),
            period_days=int(payload.get("period_days", 7) or 7),
        )
        bump("closes_total")
        return res

    @app.post(
        "/api/v1/seller/ledger",
        tags=["Seller OS"],
        summary="DOUBLE-ENTRY LEDGER: penny-exact balanced general ledger journal (JSON, QuickBooks CSV, Xero CSV, or Beancount) ($0)",
    )
    async def seller_ledger(payload: dict = Body(default_factory=dict)):  # noqa: B008
        """Build a balanced double-entry general ledger journal and CPA export from a close."""
        from omni_one.packs.accounting_ledger import (
            build_double_entry_journal,
            journal_to_beancount,
            journal_to_qbo_csv,
            journal_to_xero_csv,
        )
        from omni_one.packs.tax_cash_reserve import compute_tax_cash_reserve

        provided_close = payload.get("close")
        if isinstance(provided_close, dict) and provided_close.get("kpis") is not None:
            close_obj = provided_close
        elif payload.get("close_path"):
            close_obj = _load_close_from_path_for_api(str(payload["close_path"]))
        else:
            close_obj, _ = _resolve_close_and_proof_for_api(payload)

        include_tax = bool(payload.get("include_tax_entries", True))
        sales_tax = float(payload.get("sales_tax_rate_pct", 0.0) or 0.0)
        income_tax = float(
            payload["income_tax_rate_pct"] if payload.get("income_tax_rate_pct") is not None else 25.0
        )
        tax_res = (
            compute_tax_cash_reserve(
                close_obj,
                sales_tax_rate_pct=sales_tax,
                income_tax_rate_pct=income_tax,
            )
            if include_tax
            else None
        )

        journal = build_double_entry_journal(
            close_obj,
            tax_reserve=tax_res,
            shop=str(payload.get("shop") or ""),
            include_tax_entries=include_tax,
            currency=str(payload.get("currency") or "USD"),
        )

        fmt = str(payload.get("format") or "json").strip().lower()
        if fmt == "json":
            bump("closes_total")
            return journal
        if fmt == "qbo":
            bump("closes_total")
            return PlainTextResponse(content=journal_to_qbo_csv(journal))
        if fmt == "xero":
            bump("closes_total")
            return PlainTextResponse(content=journal_to_xero_csv(journal))
        if fmt == "beancount":
            bump("closes_total")
            return PlainTextResponse(content=journal_to_beancount(journal))
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported ledger format {fmt!r}. Use json|qbo|xero|beancount.",
        )

    @app.post(
        "/api/v1/seller/diff",
        tags=["Seller OS"],
        summary="CRYPTOGRAPHIC CLOSE DIFF: exact profit variance bridge, SKU movers, reorder deltas & VCP chain audit ($0)",
    )
    async def seller_diff(payload: dict = Body(default_factory=dict)):  # noqa: B008
        """Compare two close bundles (JSON variance bridge, Markdown, or terminal diff)."""
        from omni_one.packs.close_diff import (
            diff_closes,
            make_demo_diff_pair,
            render_diff_markdown,
            render_diff_terminal,
        )

        raw_a = payload.get("close_a")
        raw_b = payload.get("close_b")
        path_a = payload.get("path_a")
        path_b = payload.get("path_b")

        has_a = isinstance(raw_a, dict) or bool(path_a)
        has_b = isinstance(raw_b, dict) or bool(path_b)

        if has_a or has_b:
            if not (has_a and has_b):
                raise HTTPException(
                    status_code=400,
                    detail="Provide both close_a/path_a and close_b/path_b, or set demo=true.",
                )
            close_a = raw_a if isinstance(raw_a, dict) else _load_close_from_path_for_api(str(path_a))
            close_b = raw_b if isinstance(raw_b, dict) else _load_close_from_path_for_api(str(path_b))
        elif payload.get("demo", True):
            close_a, close_b = make_demo_diff_pair()
        else:
            raise HTTPException(
                status_code=400,
                detail="Provide both close_a/path_a and close_b/path_b, or set demo=true.",
            )

        diff_res = diff_closes(
            close_a,
            close_b,
            label_a=str(payload.get("label_a") or ""),
            label_b=str(payload.get("label_b") or ""),
        )

        fmt = str(payload.get("format") or "json").strip().lower()
        if fmt == "json":
            bump("closes_total")
            return diff_res
        if fmt == "markdown":
            bump("closes_total")
            return PlainTextResponse(content=render_diff_markdown(diff_res))
        if fmt == "terminal":
            bump("closes_total")
            return PlainTextResponse(content=render_diff_terminal(diff_res))
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported diff format {fmt!r}. Use json|markdown|terminal.",
        )

    @app.post(
        "/api/v1/seller/audit-packet",
        tags=["Seller OS"],
        summary="SELF-VERIFYING CPA AUDIT PACKET: deterministic JSON metadata or .zip archive with offline verify.py ($0)",
    )
    async def seller_audit_packet(payload: dict = Body(default_factory=dict)):  # noqa: B008
        """Build a tamper-evident CPA & SBA-lender audit packet (JSON metadata or deterministic .zip)."""
        from omni_one.core.proof import GENESIS_CHAIN, build_close_proof
        from omni_one.packs.audit_packet import build_audit_packet, build_audit_packet_zip_bytes
        from omni_one.packs.tax_cash_reserve import compute_tax_cash_reserve

        fmt = str(payload.get("format") or "json").strip().lower()
        if fmt not in {"json", "zip"}:
            raise HTTPException(
                status_code=400,
                detail=f"Unsupported audit-packet format {fmt!r}. Use json|zip.",
            )

        raw_tax = payload.get("income_tax_rate_pct")
        try:
            income_tax_rate_pct = float(raw_tax) if raw_tax is not None else 25.0
        except (TypeError, ValueError) as exc:
            raise HTTPException(
                status_code=400,
                detail=f"Invalid income_tax_rate_pct: {raw_tax!r}",
            ) from exc

        close_obj, resolved_proof = _resolve_close_and_proof_for_api(payload)
        candidate_proof = resolved_proof if isinstance(resolved_proof, dict) else close_obj.get("full_proof")
        if (
            isinstance(candidate_proof, dict)
            and isinstance(candidate_proof.get("claims"), list)
            and bool(candidate_proof.get("claims"))
            and candidate_proof.get("close_digest")
            and candidate_proof.get("evidence_root")
            and candidate_proof.get("chain_hash")
        ):
            proof_obj = candidate_proof
        else:
            prev = str(((close_obj.get("proof") or {}).get("chain_prev")) or GENESIS_CHAIN)
            proof_obj = build_close_proof(close_obj, chain_prev=prev)

        disclosure_claim_id = str(
            payload.get("disclosure_claim_id") or payload.get("claim_id") or "kpi:true_profit"
        )
        shop_override = str(payload["shop"]).strip() if payload.get("shop") else None
        tax_res = compute_tax_cash_reserve(close_obj, income_tax_rate_pct=income_tax_rate_pct)

        if fmt == "zip":
            zip_bytes, meta = build_audit_packet_zip_bytes(
                close_obj,
                proof_obj,
                tax_reserve=tax_res,
                disclosure_claim_id=disclosure_claim_id,
                shop=shop_override,
            )
            raw_shop = str(meta.get("shop") or shop_override or "our-shop").strip().lower()
            slug = re.sub(r"[^a-z0-9]+", "-", raw_shop).strip("-")[:48] or "shop"
            close_date = re.sub(r"[^0-9\-]", "", str(meta.get("date") or ""))[:10]
            safe_name = (
                f"omni-audit-packet-{slug}-{close_date}.zip"
                if close_date
                else f"omni-audit-packet-{slug}.zip"
            )
            bump("closes_total")
            return Response(
                content=zip_bytes,
                media_type="application/zip",
                headers={
                    "Content-Disposition": f'attachment; filename="{safe_name}"',
                    "X-Packet-Merkle-Root": str(meta["packet_merkle_root"]),
                    "X-Packet-Zip-Sha256": str(meta["zip_sha256"]),
                    "X-Zip-Sha256": str(meta["zip_sha256"]),
                },
            )

        res = build_audit_packet(
            close_obj,
            proof_obj,
            tax_reserve=tax_res,
            disclosure_claim_id=disclosure_claim_id,
            shop=shop_override,
            include_zip_b64=bool(payload.get("include_zip_b64", False)),
        )
        bump("closes_total")
        return res

    @app.post(
        "/api/v1/seller/fx",
        tags=["Seller OS"],
        summary="MULTI-CURRENCY FX NORMALIZATION: exact Decimal P&L & SKU conversion, cross-border exposure & sensitivity ($0)",
    )
    async def seller_fx(payload: dict = Body(default_factory=dict)) -> dict:  # noqa: B008
        """Normalize an Omni-One Daily Close into a target base currency with exact minor-unit math."""
        from omni_one.packs.fx_normalize import normalize_close_currency

        close_obj, _ = _resolve_close_and_proof_for_api(payload)
        base_currency = payload.get("base_currency", "USD")
        source_currency = payload.get("source_currency", "USD")
        component_currencies = payload.get("component_currencies")
        rates = payload.get("rates")

        try:
            res = normalize_close_currency(
                close_obj,
                base_currency=base_currency,
                source_currency=source_currency,
                component_currencies=component_currencies,
                rates=rates,
            )
        except (TypeError, ValueError) as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

        bump("closes_total")
        return res

    @app.post(
        "/api/v1/seller/sentinel",
        tags=["Seller OS"],
        summary="MARGIN SENTINEL: longitudinal MAD/IQR/OLS margin-drift early warning & VCP chain audit ($0)",
    )
    async def seller_sentinel(payload: dict = Body(default_factory=dict)):  # noqa: B008
        """Analyze a close series (supplied, persisted history, or demo) for margin drift & anomalies."""
        from omni_one.packs.close_memory import CloseMemory
        from omni_one.packs.margin_sentinel import (
            analyze_margin_sentinel,
            make_demo_sentinel_series,
            render_sentinel_markdown,
            render_sentinel_terminal,
        )

        shop = str(payload.get("shop") or "our shop")

        raw_min_hist = payload.get("min_history", 3)
        if isinstance(raw_min_hist, bool):
            raise HTTPException(status_code=400, detail="min_history must be an integer >= 1")
        try:
            min_history = int(raw_min_hist) if raw_min_hist is not None else 3
        except (TypeError, ValueError) as exc:
            raise HTTPException(status_code=400, detail=f"Invalid min_history: {raw_min_hist!r}") from exc
        if min_history < 1:
            raise HTTPException(status_code=400, detail="min_history must be >= 1")

        raw_days = payload.get("days", 14)
        if isinstance(raw_days, bool):
            raise HTTPException(status_code=400, detail="days must be an integer >= 1")
        try:
            days = int(raw_days) if raw_days is not None else 14
        except (TypeError, ValueError) as exc:
            raise HTTPException(status_code=400, detail=f"Invalid days: {raw_days!r}") from exc
        if days < 1:
            raise HTTPException(status_code=400, detail="days must be >= 1")
        if days > 3650:
            raise HTTPException(status_code=400, detail="days must be <= 3650")

        raw_seed = payload.get("seed", 42)
        if isinstance(raw_seed, bool):
            raise HTTPException(status_code=400, detail="seed must be an integer")
        try:
            seed = int(raw_seed) if raw_seed is not None else 42
        except (TypeError, ValueError) as exc:
            raise HTTPException(status_code=400, detail=f"Invalid seed: {raw_seed!r}") from exc

        inject_drift = bool(payload.get("inject_drift", True))

        fmt = str(payload.get("format") or "json").strip().lower()
        if fmt not in {"json", "markdown", "terminal"}:
            raise HTTPException(
                status_code=400,
                detail=f"Unsupported sentinel format {fmt!r}. Use json|markdown|terminal.",
            )

        has_series = "series" in payload and payload["series"] is not None
        has_history = "history" in payload and payload["history"] is not None
        series: list[dict[str, Any]]
        if has_series or has_history:
            raw_series = payload["series"] if has_series else payload["history"]
            if not isinstance(raw_series, list) or not all(isinstance(item, dict) for item in raw_series):
                raise HTTPException(
                    status_code=400,
                    detail="series must be a list of close or history JSON objects",
                )
            series = raw_series
        else:
            demo_flag = payload.get("demo")
            if demo_flag is True:
                series = make_demo_sentinel_series(
                    seed=seed,
                    days=days,
                    shop=shop,
                    inject_drift=inject_drift,
                )
            elif demo_flag is False:
                series = list(CloseMemory().get_history(shop=shop, limit=60).get("series") or [])
            else:
                hist_series = list(CloseMemory().get_history(shop=shop, limit=60).get("series") or [])
                if hist_series:
                    series = hist_series
                else:
                    series = make_demo_sentinel_series(
                        seed=seed,
                        days=days,
                        shop=shop,
                        inject_drift=inject_drift,
                    )

        report = analyze_margin_sentinel(series, shop=shop, min_history=min_history)
        bump("closes_total")
        if fmt == "markdown":
            return PlainTextResponse(content=render_sentinel_markdown(report))
        if fmt == "terminal":
            return PlainTextResponse(content=render_sentinel_terminal(report))
        return report

    @app.post(
        "/api/v1/seller/notify",
        tags=["Seller OS"],
        summary="NOTIFICATION PAYLOADS: deterministic Slack, Discord, MS Teams & Email close payloads ($0)",
    )
    async def seller_notify(payload: dict = Body(default_factory=dict)) -> dict:  # noqa: B008
        """Format a Daily Close into a deterministic webhook/digest payload (slack|discord|teams|email)."""
        from omni_one.packs.close_memory import CloseMemory
        from omni_one.packs.margin_sentinel import (
            analyze_margin_sentinel,
            make_demo_sentinel_series,
        )
        from omni_one.packs.notify_formats import SUPPORTED_CHANNELS, build_notification_payload
        from omni_one.packs.tax_cash_reserve import compute_tax_cash_reserve

        raw_channel = payload.get("channel") if payload.get("channel") is not None else "slack"
        norm_channel = str(raw_channel).strip().lower()
        if norm_channel not in SUPPORTED_CHANNELS:
            supported = ", ".join(SUPPORTED_CHANNELS)
            raise HTTPException(
                status_code=400,
                detail=f"Unsupported notification channel {raw_channel!r}. Supported channels: {supported}",
            )

        raw_income_tax = payload.get("income_tax_rate_pct")
        try:
            income_tax_rate_pct = float(raw_income_tax) if raw_income_tax is not None else 25.0
        except (TypeError, ValueError) as exc:
            raise HTTPException(
                status_code=400,
                detail=f"Invalid income_tax_rate_pct: {raw_income_tax!r}",
            ) from exc

        raw_sales_tax = payload.get("sales_tax_rate_pct")
        try:
            sales_tax_rate_pct = float(raw_sales_tax) if raw_sales_tax is not None else 0.0
        except (TypeError, ValueError) as exc:
            raise HTTPException(
                status_code=400,
                detail=f"Invalid sales_tax_rate_pct: {raw_sales_tax!r}",
            ) from exc

        close_obj, proof_obj = _resolve_close_and_proof_for_api(payload)
        shop_override = str(payload["shop"]).strip() if payload.get("shop") else None
        eff_shop = shop_override or str(close_obj.get("shop") or "our shop")

        tax_res: dict[str, Any] | None = None
        if isinstance(payload.get("tax_reserve"), dict):
            tax_res = payload["tax_reserve"]
        elif bool(payload.get("include_tax_reserve", True)):
            tax_res = compute_tax_cash_reserve(
                close_obj,
                sales_tax_rate_pct=sales_tax_rate_pct,
                income_tax_rate_pct=income_tax_rate_pct,
            )

        sentinel_obj: dict[str, Any] | None = None
        if isinstance(payload.get("sentinel"), dict):
            sentinel_obj = payload["sentinel"]
        elif bool(payload.get("include_sentinel", False)):
            if payload.get("demo") is False:
                s_series = list(CloseMemory().get_history(shop=eff_shop, limit=60).get("series") or [])
            else:
                s_series = make_demo_sentinel_series(
                    seed=int(payload.get("seed", 42) if payload.get("seed") is not None else 42),
                    days=int(payload.get("days", 14) if payload.get("days") is not None else 14),
                    shop=eff_shop,
                    inject_drift=bool(payload.get("inject_drift", True)),
                )
            sentinel_obj = analyze_margin_sentinel(s_series, shop=eff_shop)

        try:
            res = build_notification_payload(
                close_obj,
                channel=norm_channel,
                tax_reserve=tax_res,
                proof=proof_obj,
                sentinel=sentinel_obj,
                shop=shop_override,
            )
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

        bump("closes_total")
        return res

    @app.post(
        "/api/v1/seller/fee-audit",
        tags=["Seller OS"],
        summary="FEE SCHEDULE AUDITOR: 8-platform exact Decimal overcharge audit & copy-paste dispute tickets ($0)",
    )
    async def seller_fee_audit(payload: dict = Body(default_factory=dict)):  # noqa: B008
        """Audit marketplace/processor fees against published/custom schedules and draft dispute tickets."""
        from omni_one.packs.fee_auditor import (
            audit_marketplace_fees,
            make_demo_fee_audit_events,
            render_fee_audit_markdown,
            render_fee_audit_terminal,
        )
        from omni_one.packs.seller_os import ingest_seller_folder

        shop = str(payload.get("shop") or "our shop")

        raw_seed = payload.get("seed", 42)
        if isinstance(raw_seed, bool):
            raise HTTPException(status_code=400, detail="seed must be an integer")
        try:
            seed = int(raw_seed) if raw_seed is not None else 42
        except (TypeError, ValueError) as exc:
            raise HTTPException(status_code=400, detail=f"Invalid seed: {raw_seed!r}") from exc

        raw_tol_usd = payload.get("tolerance_usd", 0.05)
        if isinstance(raw_tol_usd, bool):
            raise HTTPException(status_code=400, detail="tolerance_usd must be a non-negative number")
        try:
            tolerance_usd = float(raw_tol_usd) if raw_tol_usd is not None else 0.05
        except (TypeError, ValueError) as exc:
            raise HTTPException(status_code=400, detail=f"Invalid tolerance_usd: {raw_tol_usd!r}") from exc
        if tolerance_usd < 0:
            raise HTTPException(status_code=400, detail="tolerance_usd must be >= 0")

        raw_tol_bps = payload.get("tolerance_bps", 25)
        if isinstance(raw_tol_bps, bool):
            raise HTTPException(status_code=400, detail="tolerance_bps must be a non-negative integer")
        try:
            tolerance_bps = int(raw_tol_bps) if raw_tol_bps is not None else 25
        except (TypeError, ValueError) as exc:
            raise HTTPException(status_code=400, detail=f"Invalid tolerance_bps: {raw_tol_bps!r}") from exc
        if tolerance_bps < 0:
            raise HTTPException(status_code=400, detail="tolerance_bps must be >= 0")

        raw_period_days = payload.get("period_days", 1)
        if isinstance(raw_period_days, bool):
            raise HTTPException(status_code=400, detail="period_days must be an integer >= 1")
        try:
            period_days = int(raw_period_days) if raw_period_days is not None else 1
        except (TypeError, ValueError) as exc:
            raise HTTPException(status_code=400, detail=f"Invalid period_days: {raw_period_days!r}") from exc
        if period_days < 1:
            raise HTTPException(status_code=400, detail="period_days must be >= 1")

        schedules = payload.get("schedules")
        if schedules is not None and not isinstance(schedules, dict):
            raise HTTPException(
                status_code=400,
                detail="schedules must be a JSON object mapping channel names to schedule objects",
            )

        fmt = str(payload.get("format") or "json").strip().lower()
        if fmt not in {"json", "markdown", "terminal"}:
            raise HTTPException(
                status_code=400,
                detail=f"Unsupported fee-audit format {fmt!r}. Use json|markdown|terminal.",
            )

        data: list[dict[str, Any]] | dict[str, Any]
        if "events" in payload and payload["events"] is not None:
            raw_events = payload["events"]
            if not isinstance(raw_events, list) or not all(isinstance(item, dict) for item in raw_events):
                raise HTTPException(status_code=400, detail="events must be a list of event JSON objects")
            data = raw_events
        elif "close" in payload and payload["close"] is not None:
            raw_close = payload["close"]
            if not isinstance(raw_close, dict):
                raise HTTPException(status_code=400, detail="close must be a JSON object")
            data = raw_close
        elif payload.get("folder"):
            p = _resolve_folder_or_400(str(payload["folder"]))
            events, _ = ingest_seller_folder(p)
            data = events
        elif payload.get("demo", True):
            data = make_demo_fee_audit_events(seed=seed, shop=shop)
        else:
            raise HTTPException(
                status_code=400,
                detail="Provide events, close, folder, or set demo=true.",
            )

        try:
            res = audit_marketplace_fees(
                data,
                schedules=schedules,
                tolerance_usd=tolerance_usd,
                tolerance_bps=tolerance_bps,
                period_days=period_days,
                shop=shop,
            )
        except (TypeError, ValueError) as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

        bump("closes_total")
        if fmt == "markdown":
            return PlainTextResponse(content=render_fee_audit_markdown(res))
        if fmt == "terminal":
            return PlainTextResponse(content=render_fee_audit_terminal(res))
        return res

    @app.post(
        "/api/v1/seller/portfolio",
        tags=["Seller OS"],
        summary="PORTFOLIO CONSOLIDATOR: multi-shop multi-currency roll-up with RFC-6962 Merkle root & ledger ($0)",
    )
    async def seller_portfolio(payload: dict = Body(default_factory=dict)):  # noqa: B008
        """Consolidate multi-shop closes into one reporting currency with optional Merkle verification."""
        from omni_one.packs.portfolio_consolidator import (
            consolidate_portfolio,
            make_demo_portfolio,
            render_portfolio_markdown,
            render_portfolio_terminal,
            verify_portfolio_rollup,
        )

        raw_seed = payload.get("seed", 42)
        if isinstance(raw_seed, bool):
            raise HTTPException(status_code=400, detail="seed must be an integer")
        try:
            seed = int(raw_seed) if raw_seed is not None else 42
        except (TypeError, ValueError) as exc:
            raise HTTPException(status_code=400, detail=f"Invalid seed: {raw_seed!r}") from exc

        base_currency = payload.get("base_currency", "USD")
        if not isinstance(base_currency, str):
            raise HTTPException(status_code=400, detail=f"Invalid base_currency: {base_currency!r}")

        rates = payload.get("rates")
        if rates is not None and not isinstance(rates, dict):
            raise HTTPException(status_code=400, detail="rates must be a JSON object")

        intercompany_eliminations = payload.get("intercompany_eliminations")
        include_ledger = bool(payload.get("include_ledger", True))
        portfolio_name = str(payload.get("portfolio_name") or "Consolidated Portfolio")
        verify = bool(payload.get("verify", False))

        fmt = str(payload.get("format") or "json").strip().lower()
        if fmt not in {"json", "markdown", "terminal"}:
            raise HTTPException(
                status_code=400,
                detail=f"Unsupported portfolio format {fmt!r}. Use json|markdown|terminal.",
            )

        shops: list[dict[str, Any]]
        if "shops" in payload and payload["shops"] is not None:
            raw_shops = payload["shops"]
            if not isinstance(raw_shops, list):
                raise HTTPException(status_code=400, detail="shops must be a list of shop entry objects")
            shops = raw_shops
        elif payload.get("demo", True):
            shops = make_demo_portfolio(seed=seed)
        else:
            raise HTTPException(status_code=400, detail="Provide shops list or set demo=true.")

        try:
            res = consolidate_portfolio(
                shops,
                base_currency=base_currency,
                rates=rates,
                intercompany_eliminations=intercompany_eliminations,
                include_ledger=include_ledger,
                portfolio_name=portfolio_name,
            )
        except (TypeError, ValueError) as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

        if verify:
            res = dict(res)
            res["verification"] = verify_portfolio_rollup(res)

        bump("closes_total")
        if fmt == "markdown":
            return PlainTextResponse(content=render_portfolio_markdown(res))
        if fmt == "terminal":
            return PlainTextResponse(content=render_portfolio_terminal(res))
        return res

    @app.post(
        "/api/v1/seller/runway",
        tags=["Seller OS"],
        summary="WORKING-CAPITAL CASH RUNWAY: exact integer-cent cash-flow simulation, payout lag & supplier terms what-if ($0)",
    )
    async def seller_runway(payload: dict = Body(default_factory=dict)):  # noqa: B008
        """Simulate working-capital cash runway, safe owner draw, and supplier payment-terms lift."""
        from omni_one.packs.cash_runway import (
            make_demo_runway_scenario,
            render_runway_markdown,
            render_runway_terminal,
            simulate_cash_runway,
        )

        raw_seed = payload.get("seed", 42)
        if isinstance(raw_seed, bool):
            raise HTTPException(status_code=400, detail="seed must be an integer")
        try:
            seed = int(raw_seed) if raw_seed is not None else 42
        except (TypeError, ValueError) as exc:
            raise HTTPException(status_code=400, detail=f"Invalid seed: {raw_seed!r}") from exc

        fmt = str(payload.get("format") or "json").strip().lower()
        if fmt not in {"json", "markdown", "terminal"}:
            raise HTTPException(
                status_code=400,
                detail=f"Unsupported runway format {fmt!r}. Use json|markdown|terminal.",
            )

        shop_override = str(payload["shop"]).strip() if payload.get("shop") else None
        is_demo_scenario = False
        scenario: dict[str, Any] = {}

        if "close" in payload and payload["close"] is not None:
            raw_close = payload["close"]
            if not isinstance(raw_close, dict):
                raise HTTPException(status_code=400, detail="close must be a JSON object")
            close_obj = raw_close
        elif payload.get("close_dir") or payload.get("folder"):
            close_obj, _ = _resolve_close_and_proof_for_api(payload)
        elif payload.get("demo", True):
            scenario = make_demo_runway_scenario(seed=seed, shop=shop_override or "our shop")
            close_obj = scenario["close"]
            is_demo_scenario = True
        else:
            raise HTTPException(
                status_code=400,
                detail="Provide close, close_dir, folder, or set demo=true.",
            )

        opening_cash_usd = (
            payload["opening_cash_usd"]
            if payload.get("opening_cash_usd") is not None
            else (scenario["opening_cash_usd"] if is_demo_scenario else 2500.0)
        )
        horizon_days = payload["horizon_days"] if payload.get("horizon_days") is not None else 30
        payout_lag_days = (
            payload["payout_lag_days"]
            if payload.get("payout_lag_days") is not None
            else (scenario["payout_lag_days"] if is_demo_scenario else 2)
        )
        supplier_terms = (
            payload["supplier_terms"] if payload.get("supplier_terms") is not None else "NET0"
        )
        fixed_bills = (
            payload["fixed_bills"]
            if payload.get("fixed_bills") is not None
            else (scenario["fixed_bills"] if is_demo_scenario else None)
        )
        tax_reserve = payload.get("tax_reserve")
        quarterly_tax_day = payload.get("quarterly_tax_day", 15)
        safety_buffer_usd = (
            payload["safety_buffer_usd"] if payload.get("safety_buffer_usd") is not None else 500.0
        )

        try:
            res = simulate_cash_runway(
                close_obj,
                opening_cash_usd=opening_cash_usd,
                horizon_days=horizon_days,
                payout_lag_days=payout_lag_days,
                supplier_terms=supplier_terms,
                fixed_bills=fixed_bills,
                tax_reserve=tax_reserve,
                quarterly_tax_day=quarterly_tax_day,
                safety_buffer_usd=safety_buffer_usd,
                shop=shop_override,
            )
        except (TypeError, ValueError) as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

        bump("closes_total")
        if fmt == "markdown":
            return PlainTextResponse(content=render_runway_markdown(res))
        if fmt == "terminal":
            return PlainTextResponse(content=render_runway_terminal(res))
        return res

    @app.post(
        "/api/v1/seller/cohorts",
        tags=["Seller OS"],
        summary="CUSTOMER COHORTS & LTV: zero-PII SHA-256 retention cohorts, 6-segment RFM, LTV:CAC & win-back queue ($0)",
    )
    async def seller_cohorts(payload: dict = Body(default_factory=dict)):  # noqa: B008
        """Analyze privacy-safe customer cohort retention, RFM segmentation, LTV:CAC, and win-back targets."""
        from omni_one.packs.cohort_ltv import (
            analyze_customer_cohorts,
            make_demo_cohort_events,
            render_cohort_markdown,
            render_cohort_terminal,
        )
        from omni_one.packs.seller_os import ingest_seller_folder

        shop = str(payload.get("shop") or "our shop")

        raw_seed = payload.get("seed", 42)
        if isinstance(raw_seed, bool):
            raise HTTPException(status_code=400, detail="seed must be an integer")
        try:
            seed = int(raw_seed) if raw_seed is not None else 42
        except (TypeError, ValueError) as exc:
            raise HTTPException(status_code=400, detail=f"Invalid seed: {raw_seed!r}") from exc

        raw_cac = payload.get("cac_usd", 18.0)
        if isinstance(raw_cac, bool):
            raise HTTPException(status_code=400, detail="cac_usd must be a non-negative finite number")
        try:
            cac_usd = float(raw_cac) if raw_cac is not None else 18.0
        except (TypeError, ValueError) as exc:
            raise HTTPException(status_code=400, detail=f"Invalid cac_usd: {raw_cac!r}") from exc
        if not math.isfinite(cac_usd) or cac_usd < 0:
            raise HTTPException(status_code=400, detail="cac_usd must be a non-negative finite number")

        raw_cogs_pct = payload.get("cogs_fallback_pct", 30.0)
        if isinstance(raw_cogs_pct, bool):
            raise HTTPException(status_code=400, detail="cogs_fallback_pct must be between 0 and 100")
        try:
            cogs_fallback_pct = float(raw_cogs_pct) if raw_cogs_pct is not None else 30.0
        except (TypeError, ValueError) as exc:
            raise HTTPException(
                status_code=400, detail=f"Invalid cogs_fallback_pct: {raw_cogs_pct!r}"
            ) from exc
        if not math.isfinite(cogs_fallback_pct) or not (0.0 <= cogs_fallback_pct <= 100.0):
            raise HTTPException(status_code=400, detail="cogs_fallback_pct must be between 0 and 100")

        raw_ref_date = payload.get("reference_date")
        if raw_ref_date is not None and not isinstance(raw_ref_date, str):
            raise HTTPException(status_code=400, detail="reference_date must be an ISO date string or null")
        reference_date: str | None = (
            raw_ref_date.strip() if isinstance(raw_ref_date, str) and raw_ref_date.strip() else None
        )

        fmt = str(payload.get("format") or "json").strip().lower()
        if fmt not in {"json", "markdown", "terminal"}:
            raise HTTPException(
                status_code=400,
                detail=f"Unsupported cohorts format {fmt!r}. Use json|markdown|terminal.",
            )

        events: list[dict[str, Any]]
        if "events" in payload and payload["events"] is not None:
            raw_events = payload["events"]
            if not isinstance(raw_events, list) or not all(isinstance(item, dict) for item in raw_events):
                raise HTTPException(status_code=400, detail="events must be a list of event JSON objects")
            events = raw_events
        elif payload.get("folder"):
            p = _resolve_folder_or_400(str(payload["folder"]))
            events, _ = ingest_seller_folder(p)
        elif payload.get("demo", True):
            events = make_demo_cohort_events(seed=seed, shop=shop)
        else:
            raise HTTPException(status_code=400, detail="Provide events, folder, or set demo=true.")

        try:
            res = analyze_customer_cohorts(
                events,
                cac_usd=cac_usd,
                reference_date=reference_date,
                cogs_fallback_pct=cogs_fallback_pct,
                shop=shop,
            )
        except (TypeError, ValueError) as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

        bump("closes_total")
        if fmt == "markdown":
            return PlainTextResponse(content=render_cohort_markdown(res))
        if fmt == "terminal":
            return PlainTextResponse(content=render_cohort_terminal(res))
        return res

    @app.post(
        "/api/v1/seller/tax-season",
        tags=["Seller OS"],
        summary="TAX-SEASON 1099-K <-> SCHEDULE C: exact integer-cent reconciliation, CP2000 audit & 1040-ES vouchers ($0)",
    )
    async def seller_tax_season(payload: dict = Body(default_factory=dict)):  # noqa: B008
        """Reconcile Form 1099-K Box 1a gross receipts against closes into IRS Schedule C & Form 1040-ES."""
        from omni_one.packs.tax_season import (
            make_demo_tax_season_inputs,
            reconcile_1099k_schedule_c,
            render_tax_season_markdown,
            render_tax_season_terminal,
            schedule_c_to_csv,
        )

        raw_seed = payload.get("seed", 42)
        if isinstance(raw_seed, bool):
            raise HTTPException(status_code=400, detail="seed must be an integer")
        try:
            seed = int(raw_seed) if raw_seed is not None else 42
        except (TypeError, ValueError) as exc:
            raise HTTPException(status_code=400, detail=f"Invalid seed: {raw_seed!r}") from exc

        fmt = str(payload.get("format") or "json").strip().lower()
        if fmt not in {"json", "csv", "markdown", "terminal"}:
            raise HTTPException(
                status_code=400,
                detail=f"Unsupported tax-season format {fmt!r}. Use json|csv|markdown|terminal.",
            )

        shop = str(payload.get("shop") or "our shop")
        is_demo = False
        demo_inputs: dict[str, Any] = {}
        closes_data: list[dict[str, Any]] | dict[str, Any]

        if "closes" in payload and payload["closes"] is not None:
            raw_closes = payload["closes"]
            if not isinstance(raw_closes, list) or not all(isinstance(item, dict) for item in raw_closes):
                raise HTTPException(status_code=400, detail="closes must be a list of close JSON objects")
            closes_data = raw_closes
        elif "close" in payload and payload["close"] is not None:
            raw_close = payload["close"]
            if not isinstance(raw_close, dict):
                raise HTTPException(status_code=400, detail="close must be a JSON object")
            closes_data = raw_close
        elif payload.get("close_dir") or payload.get("folder"):
            close_obj, _ = _resolve_close_and_proof_for_api(payload)
            closes_data = close_obj
        elif payload.get("demo", True):
            demo_inputs = make_demo_tax_season_inputs(seed=seed, shop=shop)
            closes_data = demo_inputs["closes"]
            is_demo = True
        else:
            raise HTTPException(
                status_code=400,
                detail="Provide closes, close, close_dir, folder, or set demo=true.",
            )

        form_1099k_gross_usd = (
            payload["form_1099k_gross_usd"]
            if payload.get("form_1099k_gross_usd") is not None
            else (demo_inputs["form_1099k_gross_usd"] if is_demo else None)
        )
        tax_year = (
            payload["tax_year"]
            if payload.get("tax_year") is not None
            else (demo_inputs["tax_year"] if is_demo else 2026)
        )
        sales_tax_passthrough_usd = (
            payload["sales_tax_passthrough_usd"]
            if payload.get("sales_tax_passthrough_usd") is not None
            else (demo_inputs["sales_tax_passthrough_usd"] if is_demo else 0.0)
        )
        returns_allowances_usd = (
            payload["returns_allowances_usd"]
            if payload.get("returns_allowances_usd") is not None
            else (demo_inputs["returns_allowances_usd"] if is_demo else 0.0)
        )
        other_deductions = (
            payload["other_deductions"]
            if payload.get("other_deductions") is not None
            else (demo_inputs["other_deductions"] if is_demo else None)
        )
        home_office_usd = (
            payload["home_office_usd"]
            if payload.get("home_office_usd") is not None
            else (demo_inputs["home_office_usd"] if is_demo else 0.0)
        )
        federal_marginal_pct = (
            payload["federal_marginal_pct"]
            if payload.get("federal_marginal_pct") is not None
            else (demo_inputs["federal_marginal_pct"] if is_demo else 22.0)
        )
        state_tax_pct = (
            payload["state_tax_pct"]
            if payload.get("state_tax_pct") is not None
            else (demo_inputs["state_tax_pct"] if is_demo else 5.0)
        )
        tax_vault_balance_usd = (
            payload["tax_vault_balance_usd"]
            if payload.get("tax_vault_balance_usd") is not None
            else (demo_inputs["tax_vault_balance_usd"] if is_demo else 0.0)
        )

        try:
            res = reconcile_1099k_schedule_c(
                closes_data,
                form_1099k_gross_usd=form_1099k_gross_usd,
                tax_year=tax_year,
                sales_tax_passthrough_usd=sales_tax_passthrough_usd,
                returns_allowances_usd=returns_allowances_usd,
                other_deductions=other_deductions,
                home_office_usd=home_office_usd,
                federal_marginal_pct=federal_marginal_pct,
                state_tax_pct=state_tax_pct,
                tax_vault_balance_usd=tax_vault_balance_usd,
                shop=shop,
            )
        except (TypeError, ValueError) as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

        bump("closes_total")
        if fmt == "csv":
            return PlainTextResponse(content=schedule_c_to_csv(res), media_type="text/csv")
        if fmt == "markdown":
            out = dict(res)
            out["format"] = fmt
            out["rendered"] = render_tax_season_markdown(res)
            return out
        if fmt == "terminal":
            out = dict(res)
            out["format"] = fmt
            out["rendered"] = render_tax_season_terminal(res)
            return out
        return res

    @app.post(
        "/api/v1/seller/pricing",
        tags=["Seller OS"],
        summary="SKU PRICING & BUNDLE OPTIMIZER: exact-Decimal break-even floors, elasticity charm prices & 2/3-pack lifts ($0)",
    )
    async def seller_pricing(payload: dict = Body(default_factory=dict)):  # noqa: B008
        """Optimize per-SKU pricing under constant elasticity and compute shipping-amortized 2/3-pack bundles."""
        from omni_one.packs.pricing_optimizer import (
            optimize_sku_pricing,
            render_pricing_markdown,
            render_pricing_terminal,
        )

        raw_seed = payload.get("seed", 42)
        if isinstance(raw_seed, bool):
            raise HTTPException(status_code=400, detail="seed must be an integer")
        try:
            int(raw_seed) if raw_seed is not None else 42
        except (TypeError, ValueError) as exc:
            raise HTTPException(status_code=400, detail=f"Invalid seed: {raw_seed!r}") from exc

        fmt = str(payload.get("format") or "json").strip().lower()
        if fmt not in {"json", "markdown", "terminal"}:
            raise HTTPException(
                status_code=400,
                detail=f"Unsupported pricing format {fmt!r}. Use json|markdown|terminal.",
            )

        if "close" in payload and payload["close"] is not None:
            raw_close = payload["close"]
            if not isinstance(raw_close, dict):
                raise HTTPException(status_code=400, detail="close must be a JSON object")
            close_obj = raw_close
        elif payload.get("close_dir") or payload.get("folder") or payload.get("demo", True):
            close_obj, _ = _resolve_close_and_proof_for_api(payload)
        else:
            raise HTTPException(
                status_code=400,
                detail="Provide close, close_dir, folder, or set demo=true.",
            )

        shop_override = str(payload["shop"]).strip() if payload.get("shop") else None
        target_margin_pct = (
            payload["target_margin_pct"] if payload.get("target_margin_pct") is not None else 55.0
        )
        min_margin_floor_pct = (
            payload["min_margin_floor_pct"] if payload.get("min_margin_floor_pct") is not None else 25.0
        )
        default_elasticity = (
            payload["default_elasticity"] if payload.get("default_elasticity") is not None else -1.35
        )
        elasticity_by_sku = payload.get("elasticity_by_sku")
        max_price_increase_pct = (
            payload["max_price_increase_pct"]
            if payload.get("max_price_increase_pct") is not None
            else 20.0
        )
        max_price_cut_pct = (
            payload["max_price_cut_pct"] if payload.get("max_price_cut_pct") is not None else 15.0
        )
        fixed_tx_fee_usd = (
            payload["fixed_tx_fee_usd"] if payload.get("fixed_tx_fee_usd") is not None else 0.30
        )
        bundle_2pack_discount_pct = (
            payload["bundle_2pack_discount_pct"]
            if payload.get("bundle_2pack_discount_pct") is not None
            else 8.0
        )
        bundle_3pack_discount_pct = (
            payload["bundle_3pack_discount_pct"]
            if payload.get("bundle_3pack_discount_pct") is not None
            else 12.0
        )

        try:
            res = optimize_sku_pricing(
                close_obj,
                target_margin_pct=target_margin_pct,
                min_margin_floor_pct=min_margin_floor_pct,
                default_elasticity=default_elasticity,
                elasticity_by_sku=elasticity_by_sku,
                max_price_increase_pct=max_price_increase_pct,
                max_price_cut_pct=max_price_cut_pct,
                fixed_tx_fee_usd=fixed_tx_fee_usd,
                bundle_2pack_discount_pct=bundle_2pack_discount_pct,
                bundle_3pack_discount_pct=bundle_3pack_discount_pct,
                shop=shop_override,
            )
        except (TypeError, ValueError) as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

        bump("closes_total")
        if fmt == "markdown":
            out = dict(res)
            out["format"] = fmt
            out["rendered"] = render_pricing_markdown(res)
            return out
        if fmt == "terminal":
            out = dict(res)
            out["format"] = fmt
            out["rendered"] = render_pricing_terminal(res)
            return out
        return res

    @app.post(
        "/api/v1/seller/landed-cost",
        tags=["Seller OS"],
        summary="LANDED-COST & TARIFF MARGIN SHIELD: Hamilton exact-cent allocation, margin illusion bps & tariff stress tests ($0)",
    )
    async def seller_landed_cost(payload: dict = Body(default_factory=dict)):  # noqa: B008
        """Compute penny-exact landed costs, hidden-cost markup, margin illusion (bps), tariff stress tests & cost_catalog_patch."""
        from omni_one.packs.landed_cost import (
            compute_landed_costs,
            make_demo_landed_shipment,
            render_landed_cost_markdown,
            render_landed_cost_terminal,
        )

        raw_seed = payload.get("seed", 42)
        if isinstance(raw_seed, bool):
            raise HTTPException(status_code=400, detail="seed must be an integer")
        try:
            seed = int(raw_seed) if raw_seed is not None else 42
        except (TypeError, ValueError) as exc:
            raise HTTPException(status_code=400, detail=f"Invalid seed: {raw_seed!r}") from exc

        fmt = str(payload.get("format") or "json").strip().lower()
        if fmt not in {"json", "markdown", "terminal"}:
            raise HTTPException(
                status_code=400,
                detail=f"Unsupported landed-cost format {fmt!r}. Use json|markdown|terminal.",
            )

        shop = str(payload.get("shop") or "our shop")
        is_demo = False
        demo_inputs: dict[str, Any] = {}
        items_data: list[dict[str, Any]]

        if "items" in payload and payload["items"] is not None:
            raw_items = payload["items"]
            if not isinstance(raw_items, list) or not all(isinstance(it, dict) for it in raw_items):
                raise HTTPException(status_code=400, detail="items must be a list of item dicts")
            items_data = raw_items
        elif payload.get("demo", True):
            demo_inputs = make_demo_landed_shipment(seed=seed, shop=shop)
            items_data = demo_inputs["items"]
            is_demo = True
        else:
            raise HTTPException(status_code=400, detail="Provide items or set demo=true.")

        freight_usd = (
            payload["freight_usd"]
            if payload.get("freight_usd") is not None
            else (demo_inputs["freight_usd"] if is_demo else 0.0)
        )
        insurance_usd = (
            payload["insurance_usd"]
            if payload.get("insurance_usd") is not None
            else (demo_inputs["insurance_usd"] if is_demo else 0.0)
        )
        brokerage_usd = (
            payload["brokerage_usd"]
            if payload.get("brokerage_usd") is not None
            else (demo_inputs["brokerage_usd"] if is_demo else 0.0)
        )
        packaging_usd = (
            payload["packaging_usd"]
            if payload.get("packaging_usd") is not None
            else (demo_inputs["packaging_usd"] if is_demo else 0.0)
        )
        receiving_3pl_usd = (
            payload["receiving_3pl_usd"]
            if payload.get("receiving_3pl_usd") is not None
            else (demo_inputs["receiving_3pl_usd"] if is_demo else 0.0)
        )
        allocation_basis = (
            payload["allocation_basis"]
            if payload.get("allocation_basis") is not None
            else (demo_inputs["allocation_basis"] if is_demo else "value")
        )
        tariff_shock_pcts = (
            payload["tariff_shock_pcts"]
            if payload.get("tariff_shock_pcts") is not None
            else (demo_inputs["tariff_shock_pcts"] if is_demo else (0.0, 10.0, 25.0, 50.0))
        )
        target_margin_pct = (
            payload["target_margin_pct"]
            if payload.get("target_margin_pct") is not None
            else (demo_inputs["target_margin_pct"] if is_demo else 50.0)
        )
        fee_rate_pct = (
            payload["fee_rate_pct"]
            if payload.get("fee_rate_pct") is not None
            else (demo_inputs["fee_rate_pct"] if is_demo else 8.5)
        )
        raw_shipment_id = payload.get("shipment_id")
        if raw_shipment_id is not None and str(raw_shipment_id).strip():
            shipment_id = str(raw_shipment_id)
        else:
            shipment_id = str(demo_inputs["shipment_id"]) if is_demo else "SHIP-001"

        try:
            res = compute_landed_costs(
                items_data,
                freight_usd=freight_usd,
                insurance_usd=insurance_usd,
                brokerage_usd=brokerage_usd,
                packaging_usd=packaging_usd,
                receiving_3pl_usd=receiving_3pl_usd,
                allocation_basis=allocation_basis,
                tariff_shock_pcts=tariff_shock_pcts,
                target_margin_pct=target_margin_pct,
                fee_rate_pct=fee_rate_pct,
                shipment_id=shipment_id,
                shop=shop,
            )
        except (TypeError, ValueError) as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

        bump("closes_total")
        if fmt == "markdown":
            out = dict(res)
            out["format"] = fmt
            out["rendered"] = render_landed_cost_markdown(res)
            return out
        if fmt == "terminal":
            out = dict(res)
            out["format"] = fmt
            out["rendered"] = render_landed_cost_terminal(res)
            return out
        return res

    @app.post(
        "/api/v1/seller/dead-stock",
        tags=["Seller OS"],
        summary="DEAD-STOCK & LIQUIDATION PLANNER: DOS/GMROI audit, carrying bleed & 5-tier cash-positive markdown ladder ($0)",
    )
    async def seller_dead_stock(payload: dict = Body(default_factory=dict)):  # noqa: B008
        """Analyze dead-stock aging, trapped capital conservation, carrying-cost bleed & markdown liquidation ladder."""
        from omni_one.packs.dead_stock import (
            analyze_dead_stock,
            make_demo_dead_stock_items,
            render_dead_stock_markdown,
            render_dead_stock_terminal,
        )

        raw_seed = payload.get("seed", 42)
        if isinstance(raw_seed, bool):
            raise HTTPException(status_code=400, detail="seed must be an integer")
        try:
            seed = int(raw_seed) if raw_seed is not None else 42
        except (TypeError, ValueError) as exc:
            raise HTTPException(status_code=400, detail=f"Invalid seed: {raw_seed!r}") from exc

        fmt = str(payload.get("format") or "json").strip().lower()
        if fmt not in {"json", "markdown", "terminal"}:
            raise HTTPException(
                status_code=400,
                detail=f"Unsupported dead-stock format {fmt!r}. Use json|markdown|terminal.",
            )

        shop = str(payload.get("shop") or "our shop")
        data: list[dict[str, Any]] | dict[str, Any]

        raw_inv_key: str | None = None
        for cand_key in ("inventory_items", "items", "inventory"):
            if cand_key in payload and payload[cand_key] is not None:
                raw_inv_key = cand_key
                break

        if raw_inv_key is not None:
            raw_items = payload[raw_inv_key]
            if not isinstance(raw_items, list) or not all(isinstance(it, dict) for it in raw_items):
                raise HTTPException(
                    status_code=400, detail=f"{raw_inv_key} must be a list of inventory item dicts"
                )
            data = raw_items
        elif "close" in payload and payload["close"] is not None:
            raw_close = payload["close"]
            if not isinstance(raw_close, dict):
                raise HTTPException(status_code=400, detail="close must be a JSON object")
            data = raw_close
        elif payload.get("close_dir") or payload.get("folder"):
            close_obj, _ = _resolve_close_and_proof_for_api(payload)
            data = close_obj
        elif payload.get("demo", True):
            data = make_demo_dead_stock_items(seed=seed, shop=shop)
        else:
            raise HTTPException(
                status_code=400,
                detail="Provide inventory_items, items, close, close_dir, folder, or set demo=true.",
            )

        monthly_carrying_cost_pct = (
            payload["monthly_carrying_cost_pct"]
            if payload.get("monthly_carrying_cost_pct") is not None
            else 2.0
        )
        fee_rate_pct = payload["fee_rate_pct"] if payload.get("fee_rate_pct") is not None else 8.5
        shipping_per_unit_usd = (
            payload["shipping_per_unit_usd"]
            if payload.get("shipping_per_unit_usd") is not None
            else 4.50
        )
        holding_horizon_months = (
            payload["holding_horizon_months"]
            if payload.get("holding_horizon_months") is not None
            else 6
        )
        markdown_tiers_pct = (
            payload["markdown_tiers_pct"]
            if payload.get("markdown_tiers_pct") is not None
            else (0.0, 15.0, 25.0, 40.0, 60.0)
        )

        try:
            res = analyze_dead_stock(
                data,
                monthly_carrying_cost_pct=monthly_carrying_cost_pct,
                fee_rate_pct=fee_rate_pct,
                shipping_per_unit_usd=shipping_per_unit_usd,
                holding_horizon_months=holding_horizon_months,
                markdown_tiers_pct=markdown_tiers_pct,
                shop=shop,
            )
        except (TypeError, ValueError) as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

        bump("closes_total")
        if fmt == "markdown":
            out = dict(res)
            out["format"] = fmt
            out["rendered"] = render_dead_stock_markdown(res)
            return out
        if fmt == "terminal":
            out = dict(res)
            out["format"] = fmt
            out["rendered"] = render_dead_stock_terminal(res)
            return out
        return res

    @app.post(
        "/api/v1/seller/ad-roas",
        tags=["Seller OS"],
        summary="AD-SPEND POAS & STOP-LOSS REALLOCATOR: break-even ROAS, 4-tier stop-loss verdicts & zero-sum Hamilton reallocation ($0)",
    )
    async def seller_ad_roas(payload: dict = Body(default_factory=dict)):  # noqa: B008
        """Analyze multi-channel ad-spend POAS, break-even ROAS & zero-sum Hamilton budget reallocation."""
        from omni_one.packs.ad_roas import (
            analyze_ad_roas,
            make_demo_ad_campaigns,
            render_ad_roas_markdown,
            render_ad_roas_terminal,
        )

        raw_seed = payload.get("seed", 42)
        if isinstance(raw_seed, bool):
            raise HTTPException(status_code=400, detail="seed must be an integer")
        try:
            seed = int(raw_seed) if raw_seed is not None else 42
        except (TypeError, ValueError) as exc:
            raise HTTPException(status_code=400, detail=f"Invalid seed: {raw_seed!r}") from exc

        fmt = str(payload.get("format") or "json").strip().lower()
        if fmt not in {"json", "markdown", "terminal"}:
            raise HTTPException(
                status_code=400,
                detail=f"Unsupported ad-roas format {fmt!r}. Use json|markdown|terminal.",
            )

        shop = str(payload.get("shop") or "our shop")
        campaigns_data: list[dict[str, Any]]
        if "campaigns" in payload and payload["campaigns"] is not None:
            raw_campaigns = payload["campaigns"]
            if not isinstance(raw_campaigns, list) or not all(
                isinstance(it, dict) for it in raw_campaigns
            ):
                raise HTTPException(
                    status_code=400,
                    detail="campaigns must be a list of campaign dicts",
                )
            campaigns_data = raw_campaigns
        elif payload.get("demo", True):
            campaigns_data = make_demo_ad_campaigns(seed=seed, shop=shop)
        else:
            raise HTTPException(
                status_code=400,
                detail="Provide campaigns or set demo=true.",
            )

        close_obj: dict[str, Any] | None = None
        if "close" in payload and payload["close"] is not None:
            raw_close = payload["close"]
            if not isinstance(raw_close, dict):
                raise HTTPException(status_code=400, detail="close must be a JSON object")
            close_obj = raw_close
        elif payload.get("close_dir") or payload.get("folder"):
            close_obj, _ = _resolve_close_and_proof_for_api(payload)

        contribution_margin_pct = payload.get("contribution_margin_pct")
        target_profit_margin_pct = (
            payload["target_profit_margin_pct"]
            if payload.get("target_profit_margin_pct") is not None
            else 15.0
        )
        period_days = payload["period_days"] if payload.get("period_days") is not None else 7

        try:
            res = analyze_ad_roas(
                campaigns_data,
                contribution_margin_pct=contribution_margin_pct,
                close=close_obj,
                target_profit_margin_pct=target_profit_margin_pct,
                period_days=period_days,
                shop=shop,
            )
        except (TypeError, ValueError) as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

        bump("closes_total")
        if fmt == "markdown":
            out = dict(res)
            out["format"] = fmt
            out["rendered"] = render_ad_roas_markdown(res)
            return out
        if fmt == "terminal":
            out = dict(res)
            out["format"] = fmt
            out["rendered"] = render_ad_roas_terminal(res)
            return out
        return res

    @app.post(
        "/api/v1/seller/cfo",
        tags=["Seller OS"],
        summary="AUTONOMOUS CFO DECISION BRIEF: 10-engine RFC-6962 Merkle-sealed executive plan, 5-pillar score & strict-CSP HTML pack ($0)",
    )
    async def seller_cfo(payload: dict = Body(default_factory=dict)):  # noqa: B008
        """Orchestrate 10 deterministic engines into a Merkle-sealed CFO Decision Brief (JSON, HTML, Markdown, or terminal)."""
        from omni_one.packs.cfo_orchestrator import (
            CFO_HTML_CSP,
            build_cfo_brief,
            render_cfo_brief_html,
            render_cfo_brief_markdown,
            render_cfo_brief_terminal,
            verify_cfo_brief,
        )

        raw_seed = payload.get("seed", 42)
        if isinstance(raw_seed, bool):
            raise HTTPException(status_code=400, detail="seed must be an integer")
        try:
            seed = int(raw_seed) if raw_seed is not None else 42
        except (TypeError, ValueError) as exc:
            raise HTTPException(status_code=400, detail=f"Invalid seed: {raw_seed!r}") from exc

        fmt = str(payload.get("format") or "json").strip().lower()
        if fmt not in {"json", "html", "markdown", "terminal"}:
            raise HTTPException(
                status_code=400,
                detail=f"Unsupported cfo format {fmt!r}. Use json|html|markdown|terminal.",
            )

        shop = str(payload.get("shop") or "our shop")
        opening_cash_usd = (
            payload["opening_cash_usd"] if payload.get("opening_cash_usd") is not None else 850.0
        )
        income_tax_rate_pct = (
            payload["income_tax_rate_pct"]
            if payload.get("income_tax_rate_pct") is not None
            else 25.0
        )
        include_html = bool(payload.get("include_html", False))
        verify = bool(payload.get("verify", False))

        raw_proof = payload.get("proof")
        if raw_proof is not None and not isinstance(raw_proof, dict):
            raise HTTPException(status_code=400, detail="proof must be a JSON object")

        close_obj: dict[str, Any] | None = None
        proof_obj: dict[str, Any] | None = raw_proof
        use_demo = bool(payload.get("demo", True))

        if "close" in payload and payload["close"] is not None:
            raw_close = payload["close"]
            if not isinstance(raw_close, dict):
                raise HTTPException(status_code=400, detail="close must be a JSON object")
            close_obj = raw_close
            use_demo = False
        elif payload.get("close_dir") or payload.get("folder"):
            close_obj, loaded_proof = _resolve_close_and_proof_for_api(payload)
            if proof_obj is None:
                proof_obj = loaded_proof
            use_demo = False

        try:
            res = build_cfo_brief(
                close=close_obj,
                proof=proof_obj,
                demo=use_demo,
                seed=seed,
                shop=shop,
                opening_cash_usd=opening_cash_usd,
                income_tax_rate_pct=income_tax_rate_pct,
                include_html=include_html,
            )
        except (TypeError, ValueError) as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

        if verify:
            res = dict(res)
            res["verification"] = verify_cfo_brief(res)

        bump("closes_total")
        if fmt == "html":
            html_str = str(res.get("html_brief") or render_cfo_brief_html(res))
            return HTMLResponse(
                content=html_str,
                media_type="text/html; charset=utf-8",
                headers={"Content-Security-Policy": CFO_HTML_CSP},
            )
        if fmt == "markdown":
            out = dict(res)
            out["format"] = fmt
            out["rendered"] = render_cfo_brief_markdown(res)
            return out
        if fmt == "terminal":
            out = dict(res)
            out["format"] = fmt
            out["rendered"] = render_cfo_brief_terminal(res)
            return out
        return res

    @app.post(
        "/api/v1/seller/subscriptions",
        tags=["Seller OS"],
        summary="SUBSCRIPTION & RECURRING REVENUE ENGINE: exact-cent MRR/ARR waterfall, NRR/GRR, Quick Ratio & dunning queue ($0)",
    )
    async def seller_subscriptions(payload: dict = Body(default_factory=dict)):  # noqa: B008
        """Analyze recurring revenue MRR/ARR waterfall, NRR/GRR, churn, implied LTV & dunning recovery."""
        from omni_one.packs.subscription_metrics import (
            analyze_subscriptions,
            make_demo_subscription_ledger,
            render_subscriptions_markdown,
            render_subscriptions_terminal,
        )

        raw_seed = payload.get("seed", 42)
        if isinstance(raw_seed, bool):
            raise HTTPException(status_code=400, detail="seed must be an integer")
        try:
            seed = int(raw_seed) if raw_seed is not None else 42
        except (TypeError, ValueError) as exc:
            raise HTTPException(status_code=400, detail=f"Invalid seed: {raw_seed!r}") from exc

        fmt = str(payload.get("format") or "json").strip().lower()
        if fmt not in {"json", "markdown", "terminal"}:
            raise HTTPException(
                status_code=400,
                detail=f"Unsupported subscriptions format {fmt!r}. Use json|markdown|terminal.",
            )

        shop = str(payload.get("shop") or "our shop")
        period_label = str(payload.get("period_label") or "2026-11")
        gross_margin_pct = (
            payload["gross_margin_pct"] if payload.get("gross_margin_pct") is not None else 65.0
        )

        records_data: list[dict[str, Any]] | dict[str, Any]
        if "records" in payload and payload["records"] is not None:
            raw_records = payload["records"]
            if isinstance(raw_records, list):
                if not all(isinstance(it, dict) for it in raw_records):
                    raise HTTPException(
                        status_code=400, detail="records must be a list of subscription dicts"
                    )
                records_data = raw_records
            elif isinstance(raw_records, dict):
                records_data = raw_records
            else:
                raise HTTPException(
                    status_code=400,
                    detail="records must be a list of subscription dicts or a JSON object",
                )
        elif "subscriptions" in payload and payload["subscriptions"] is not None:
            raw_subs = payload["subscriptions"]
            if isinstance(raw_subs, list):
                if not all(isinstance(it, dict) for it in raw_subs):
                    raise HTTPException(
                        status_code=400, detail="subscriptions must be a list of subscription dicts"
                    )
                records_data = raw_subs
            elif isinstance(raw_subs, dict):
                records_data = raw_subs
            else:
                raise HTTPException(
                    status_code=400,
                    detail="subscriptions must be a list of subscription dicts or a JSON object",
                )
        elif payload.get("demo", True):
            records_data = make_demo_subscription_ledger(seed=seed, shop=shop)
        else:
            raise HTTPException(status_code=400, detail="Provide records or set demo=true.")

        try:
            res = analyze_subscriptions(
                records_data,
                gross_margin_pct=gross_margin_pct,
                period_label=period_label,
                shop=shop,
            )
        except (TypeError, ValueError) as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

        bump("closes_total")
        if fmt == "markdown":
            out = dict(res)
            out["format"] = fmt
            out["rendered"] = render_subscriptions_markdown(res)
            return out
        if fmt == "terminal":
            out = dict(res)
            out["format"] = fmt
            out["rendered"] = render_subscriptions_terminal(res)
            return out
        return res

    @app.post(
        "/api/v1/seller/nexus",
        tags=["Seller OS"],
        summary="US 50-STATE (+DC) ECONOMIC NEXUS MONITOR: Wayfair thresholds, sales conservation & exposure shield ($0)",
    )
    async def seller_nexus(payload: dict = Body(default_factory=dict)):  # noqa: B008
        """Audit trailing-12-month US multi-state orders across all 51 jurisdictions for economic sales-tax nexus."""
        from omni_one.packs.nexus_monitor import (
            audit_economic_nexus,
            make_demo_nexus_orders,
            render_nexus_markdown,
            render_nexus_terminal,
        )

        raw_seed = payload.get("seed", 42)
        if isinstance(raw_seed, bool):
            raise HTTPException(status_code=400, detail="seed must be an integer")
        try:
            seed = int(raw_seed) if raw_seed is not None else 42
        except (TypeError, ValueError) as exc:
            raise HTTPException(status_code=400, detail=f"Invalid seed: {raw_seed!r}") from exc

        fmt = str(payload.get("format") or "json").strip().lower()
        if fmt not in {"json", "markdown", "terminal"}:
            raise HTTPException(
                status_code=400,
                detail=f"Unsupported nexus format {fmt!r}. Use json|markdown|terminal.",
            )

        shop = str(payload.get("shop") or "our shop")
        registered_states = payload.get("registered_states")
        approaching_pct = (
            payload["approaching_pct"] if payload.get("approaching_pct") is not None else 80.0
        )

        orders_data: list[dict[str, Any]] | dict[str, Any]
        if "orders" in payload and payload["orders"] is not None:
            raw_orders = payload["orders"]
            if isinstance(raw_orders, list):
                if not all(isinstance(it, dict) for it in raw_orders):
                    raise HTTPException(
                        status_code=400, detail="orders must be a list of order dicts"
                    )
                orders_data = raw_orders
            elif isinstance(raw_orders, dict):
                orders_data = raw_orders
            else:
                raise HTTPException(
                    status_code=400,
                    detail="orders must be a list of order dicts or a JSON object",
                )
        elif "state_sales" in payload and payload["state_sales"] is not None:
            raw_ss = payload["state_sales"]
            if not isinstance(raw_ss, dict):
                raise HTTPException(
                    status_code=400,
                    detail="state_sales must be a JSON object mapping state codes to sales dicts or numbers",
                )
            normalized_states: dict[str, dict[str, Any]] = {}
            for st_key, st_val in raw_ss.items():
                if isinstance(st_val, dict):
                    normalized_states[str(st_key)] = dict(st_val)
                else:
                    normalized_states[str(st_key)] = {"gross_sales_usd": st_val}
            orders_data = {"states": normalized_states}
        elif payload.get("demo", True):
            orders_data = make_demo_nexus_orders(seed=seed, shop=shop)
        else:
            raise HTTPException(status_code=400, detail="Provide orders or set demo=true.")

        try:
            res = audit_economic_nexus(
                orders_data,
                registered_states=registered_states,
                approaching_pct=approaching_pct,
                shop=shop,
            )
        except (TypeError, ValueError) as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

        bump("closes_total")
        if fmt == "markdown":
            out = dict(res)
            out["format"] = fmt
            out["rendered"] = render_nexus_markdown(res)
            return out
        if fmt == "terminal":
            out = dict(res)
            out["format"] = fmt
            out["rendered"] = render_nexus_terminal(res)
            return out
        return res

    @app.post(
        "/api/v1/seller/payouts",
        tags=["Seller OS"],
        summary="MULTI-PROCESSOR PAYOUT RECONCILER: exact integer-cent settlement tie-out, clearing journal & exception queue ($0)",
    )
    async def seller_payouts(payload: dict = Body(default_factory=dict)):  # noqa: B008
        """Reconcile multi-processor settlement batches against bank deposits to the exact penny."""
        from omni_one.packs.payout_reconciler import (
            make_demo_payout_dataset,
            reconcile_payouts,
            render_payouts_markdown,
            render_payouts_terminal,
        )

        raw_seed = payload.get("seed", 42)
        if isinstance(raw_seed, bool):
            raise HTTPException(status_code=400, detail="seed must be an integer")
        try:
            seed = int(raw_seed) if raw_seed is not None else 42
        except (TypeError, ValueError) as exc:
            raise HTTPException(status_code=400, detail=f"Invalid seed: {raw_seed!r}") from exc

        fmt = str(payload.get("format") or "json").strip().lower()
        if fmt not in {"json", "markdown", "terminal"}:
            raise HTTPException(
                status_code=400,
                detail=f"Unsupported payouts format {fmt!r}. Use json|markdown|terminal.",
            )

        shop = str(payload.get("shop") or "our shop")

        has_deposits = False
        deposits_data: list[dict[str, Any]] | None = None
        for dep_key in ("bank_deposits", "deposits"):
            if dep_key in payload and payload[dep_key] is not None:
                raw_deps = payload[dep_key]
                if not isinstance(raw_deps, list) or not all(isinstance(it, dict) for it in raw_deps):
                    raise HTTPException(
                        status_code=400, detail=f"{dep_key} must be a list of deposit dicts"
                    )
                deposits_data = raw_deps
                has_deposits = True
                break

        batches_data: list[dict[str, Any]] | dict[str, Any]
        batch_key_found: str | None = None
        for b_key in ("batches", "payouts", "settlements"):
            if b_key in payload and payload[b_key] is not None:
                batch_key_found = b_key
                break

        if batch_key_found is not None:
            raw_batches = payload[batch_key_found]
            if isinstance(raw_batches, list):
                if not all(isinstance(it, dict) for it in raw_batches):
                    raise HTTPException(
                        status_code=400, detail=f"{batch_key_found} must be a list of settlement dicts"
                    )
                batches_data = raw_batches
            elif isinstance(raw_batches, dict):
                batches_data = raw_batches
            else:
                raise HTTPException(
                    status_code=400,
                    detail=f"{batch_key_found} must be a list of settlement dicts or a JSON object",
                )
        elif has_deposits:
            batches_data = []
        elif payload.get("demo", True):
            batches_data = make_demo_payout_dataset(seed=seed, shop=shop)
        else:
            raise HTTPException(
                status_code=400, detail="Provide batches/bank_deposits or set demo=true."
            )

        try:
            res = reconcile_payouts(batches_data, deposits_data, shop=shop)
        except (TypeError, ValueError) as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

        bump("closes_total")
        if fmt == "markdown":
            out = dict(res)
            out["format"] = fmt
            out["rendered"] = render_payouts_markdown(res)
            return out
        if fmt == "terminal":
            out = dict(res)
            out["format"] = fmt
            out["rendered"] = render_payouts_terminal(res)
            return out
        return res

    @app.post(
        "/api/v1/seller/chargebacks",
        tags=["Seller OS"],
        summary="CHARGEBACK VAMP/ECP & RETURN-FRAUD SHIELD: Visa VAMP, Mastercard ECP, zero-PII risk clustering & representment ($0)",
    )
    async def seller_chargebacks(payload: dict = Body(default_factory=dict)):  # noqa: B008
        """Audit chargebacks and returns against Visa VAMP / Mastercard ECP with salted SHA-256 PII redaction."""
        from omni_one.packs.chargeback_shield import (
            audit_chargeback_shield,
            make_demo_chargeback_events,
            render_chargeback_markdown,
            render_chargeback_terminal,
        )

        raw_seed = payload.get("seed", 42)
        if isinstance(raw_seed, bool):
            raise HTTPException(status_code=400, detail="seed must be an integer")
        try:
            seed = int(raw_seed) if raw_seed is not None else 42
        except (TypeError, ValueError) as exc:
            raise HTTPException(status_code=400, detail=f"Invalid seed: {raw_seed!r}") from exc

        fmt = str(payload.get("format") or "json").strip().lower()
        if fmt not in {"json", "markdown", "terminal"}:
            raise HTTPException(
                status_code=400,
                detail=f"Unsupported chargebacks format {fmt!r}. Use json|markdown|terminal.",
            )

        shop = str(payload.get("shop") or "our shop")
        dispute_fee_usd = (
            payload["dispute_fee_usd"] if payload.get("dispute_fee_usd") is not None else 15.0
        )
        raw_salt = payload.get("salt")
        if raw_salt is None:
            salt = "omni-one-v32"
        elif isinstance(raw_salt, str):
            salt = raw_salt
        else:
            raise HTTPException(status_code=400, detail="salt must be a string")

        events_data: list[dict[str, Any]] | dict[str, Any]
        if "events" in payload and payload["events"] is not None:
            raw_events = payload["events"]
            if isinstance(raw_events, list):
                if not all(isinstance(it, dict) for it in raw_events):
                    raise HTTPException(
                        status_code=400, detail="events must be a list of event dicts"
                    )
                events_data = raw_events
            elif isinstance(raw_events, dict):
                events_data = raw_events
            else:
                raise HTTPException(
                    status_code=400,
                    detail="events must be a list of event dicts or a JSON object",
                )
        elif "orders" in payload and payload["orders"] is not None:
            raw_orders = payload["orders"]
            if isinstance(raw_orders, list):
                if not all(isinstance(it, dict) for it in raw_orders):
                    raise HTTPException(
                        status_code=400, detail="orders must be a list of event dicts"
                    )
                events_data = raw_orders
            elif isinstance(raw_orders, dict):
                events_data = raw_orders
            else:
                raise HTTPException(
                    status_code=400,
                    detail="orders must be a list of event dicts or a JSON object",
                )
        elif payload.get("demo", True):
            events_data = make_demo_chargeback_events(seed=seed, shop=shop)
        else:
            raise HTTPException(status_code=400, detail="Provide events or set demo=true.")

        try:
            res = audit_chargeback_shield(
                events_data,
                dispute_fee_usd=dispute_fee_usd,
                salt=salt,
                shop=shop,
            )
        except (TypeError, ValueError) as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

        bump("closes_total")
        if fmt == "markdown":
            out = dict(res)
            out["format"] = fmt
            out["rendered"] = render_chargeback_markdown(res)
            return out
        if fmt == "terminal":
            out = dict(res)
            out["format"] = fmt
            out["rendered"] = render_chargeback_terminal(res)
            return out
        return res

    @app.post(
        "/api/v1/seller/statements",
        tags=["Seller OS"],
        summary="GAAP 3-STATEMENT FINANCIAL PACKAGE: exact-cent P&L, Cash Flows, Balance Sheet, 4-way 0c tie-out & strict-CSP HTML pack ($0)",
    )
    async def seller_statements(payload: dict = Body(default_factory=dict)):  # noqa: B008
        """Build a 4-way exact-cent reconciled GAAP 3-statement financial package (JSON, HTML, Markdown, or terminal)."""
        from omni_one.packs.financial_statements import (
            STATEMENTS_HTML_CSP,
            build_financial_statements,
            make_demo_financial_period,
            render_financial_statements_html,
            render_financial_statements_markdown,
            render_financial_statements_terminal,
        )

        raw_seed = payload.get("seed", 42)
        if isinstance(raw_seed, bool):
            raise HTTPException(status_code=400, detail="seed must be an integer")
        try:
            seed = int(raw_seed) if raw_seed is not None else 42
        except (TypeError, ValueError) as exc:
            raise HTTPException(status_code=400, detail=f"Invalid seed: {raw_seed!r}") from exc

        fmt = str(payload.get("format") or "json").strip().lower()
        if fmt not in {"json", "html", "markdown", "terminal"}:
            raise HTTPException(
                status_code=400,
                detail=f"Unsupported statements format {fmt!r}. Use json|html|markdown|terminal.",
            )

        shop = str(payload.get("shop") or "our shop")
        explicit_shop = str(payload["shop"]) if payload.get("shop") is not None else None
        include_html = bool(payload.get("include_html", False))

        period_sections = (
            "opening_balance_sheet",
            "income_activity",
            "working_capital_ending",
            "capital_and_financing",
        )
        period_data: dict[str, Any]
        shop_arg: str | None
        if "period_data" in payload and payload["period_data"] is not None:
            raw_pd = payload["period_data"]
            if not isinstance(raw_pd, dict):
                raise HTTPException(status_code=400, detail="period_data must be a JSON object")
            period_data = raw_pd
            shop_arg = explicit_shop
        elif any(k in payload and payload[k] is not None for k in period_sections):
            period_data = {}
            for k in ("shop", "period_label", "as_of_date", *period_sections):
                if k in payload and payload[k] is not None:
                    period_data[k] = payload[k]
            shop_arg = explicit_shop
        elif payload.get("demo", True):
            period_data = make_demo_financial_period(seed=seed, shop=shop)
            shop_arg = shop
        else:
            raise HTTPException(status_code=400, detail="Provide period_data or set demo=true.")

        try:
            res = build_financial_statements(
                period_data,
                include_html=include_html,
                shop=shop_arg,
            )
        except (TypeError, ValueError) as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

        bump("closes_total")
        if fmt == "html":
            html_str = str(res.get("html_report") or render_financial_statements_html(res))
            return HTMLResponse(
                content=html_str,
                media_type="text/html; charset=utf-8",
                headers={"Content-Security-Policy": STATEMENTS_HTML_CSP},
            )
        if fmt == "markdown":
            out = dict(res)
            out["format"] = fmt
            out["rendered"] = render_financial_statements_markdown(res)
            return out
        if fmt == "terminal":
            out = dict(res)
            out["format"] = fmt
            out["rendered"] = render_financial_statements_terminal(res)
            return out
        return res

    @app.post(
        "/api/v1/seller/rebalance",
        tags=["Seller OS"],
        summary="MULTI-WAREHOUSE INVENTORY REBALANCER: statistical safety stock, unit conservation & positive-ROI transfers ($0)",
    )
    async def seller_rebalance(payload: dict = Body(default_factory=dict)):  # noqa: B008
        """Compute statistical safety stock, ROP, and ROI-positive inter-warehouse transfer orders."""
        from omni_one.packs.warehouse_rebalancer import (
            make_demo_warehouse_network,
            plan_warehouse_rebalance,
            render_rebalance_markdown,
            render_rebalance_terminal,
        )

        raw_seed = payload.get("seed", 42)
        if isinstance(raw_seed, bool):
            raise HTTPException(status_code=400, detail="seed must be an integer")
        try:
            seed = int(raw_seed) if raw_seed is not None else 42
        except (TypeError, ValueError) as exc:
            raise HTTPException(status_code=400, detail=f"Invalid seed: {raw_seed!r}") from exc

        fmt = str(payload.get("format") or "json").strip().lower()
        if fmt not in {"json", "markdown", "terminal"}:
            raise HTTPException(
                status_code=400,
                detail=f"Unsupported rebalance format {fmt!r}. Use json|markdown|terminal.",
            )

        shop = str(payload.get("shop") or "our shop")
        service_level = (
            payload["service_level"] if payload.get("service_level") is not None else 0.95
        )
        target_cover_days = (
            payload["target_cover_days"] if payload.get("target_cover_days") is not None else 30
        )
        min_donor_cover_days = (
            payload["min_donor_cover_days"]
            if payload.get("min_donor_cover_days") is not None
            else 35
        )
        default_lane_cost_usd = (
            payload["default_lane_cost_usd"]
            if payload.get("default_lane_cost_usd") is not None
            else 2.50
        )

        lanes_data: list[dict[str, Any]] | None = None
        if "lanes" in payload and payload["lanes"] is not None:
            raw_lanes = payload["lanes"]
            if not isinstance(raw_lanes, list) or not all(isinstance(it, dict) for it in raw_lanes):
                raise HTTPException(status_code=400, detail="lanes must be a list of lane dicts")
            lanes_data = raw_lanes

        network_data: dict[str, Any] | list[dict[str, Any]]
        if "network_data" in payload and payload["network_data"] is not None:
            raw_nd = payload["network_data"]
            if isinstance(raw_nd, list):
                if not all(isinstance(it, dict) for it in raw_nd):
                    raise HTTPException(
                        status_code=400, detail="network_data list must contain node-SKU dicts"
                    )
                network_data = (
                    {"nodes": raw_nd, "lanes": lanes_data} if lanes_data is not None else raw_nd
                )
            elif isinstance(raw_nd, dict):
                if lanes_data is not None and "lanes" not in raw_nd:
                    network_data = {**raw_nd, "lanes": lanes_data}
                else:
                    network_data = raw_nd
            else:
                raise HTTPException(
                    status_code=400,
                    detail="network_data must be a JSON object or a list of node-SKU dicts",
                )
        elif "nodes" in payload and payload["nodes"] is not None:
            raw_nodes = payload["nodes"]
            if not isinstance(raw_nodes, list) or not all(isinstance(it, dict) for it in raw_nodes):
                raise HTTPException(status_code=400, detail="nodes must be a list of node-SKU dicts")
            network_data = {"nodes": raw_nodes, "lanes": lanes_data or []}
        elif "cells" in payload and payload["cells"] is not None:
            raw_cells = payload["cells"]
            if not isinstance(raw_cells, list) or not all(isinstance(it, dict) for it in raw_cells):
                raise HTTPException(status_code=400, detail="cells must be a list of node-SKU dicts")
            network_data = {"nodes": raw_cells, "lanes": lanes_data or []}
        elif payload.get("demo", True):
            network_data = make_demo_warehouse_network(seed=seed, shop=shop)
        else:
            raise HTTPException(
                status_code=400, detail="Provide network_data, nodes, or set demo=true."
            )

        try:
            res = plan_warehouse_rebalance(
                network_data,
                service_level=service_level,
                target_cover_days=target_cover_days,
                min_donor_cover_days=min_donor_cover_days,
                default_lane_cost_usd=default_lane_cost_usd,
                shop=shop,
            )
        except (TypeError, ValueError) as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

        bump("closes_total")
        if fmt == "markdown":
            out = dict(res)
            out["format"] = fmt
            out["rendered"] = render_rebalance_markdown(res)
            return out
        if fmt == "terminal":
            out = dict(res)
            out["format"] = fmt
            out["rendered"] = render_rebalance_terminal(res)
            return out
        return res

    @app.post(
        "/api/v1/seller/ar-aging",
        tags=["Seller OS"],
        summary="B2B WHOLESALE AR AGING & CECL SHIELD: 5-bucket GAAP aging, DSO, ASC 326 CECL allowance & credit holds ($0)",
    )
    async def seller_ar_aging(payload: dict = Body(default_factory=dict)):  # noqa: B008
        """Audit B2B wholesale AR aging, DSO, ASC 326 CECL bad-debt allowance, credit holds & collections queue."""
        from omni_one.packs.ar_aging import (
            audit_ar_aging,
            make_demo_ar_ledger,
            render_ar_aging_markdown,
            render_ar_aging_terminal,
        )

        raw_seed = payload.get("seed", 42)
        if isinstance(raw_seed, bool):
            raise HTTPException(status_code=400, detail="seed must be an integer")
        try:
            seed = int(raw_seed) if raw_seed is not None else 42
        except (TypeError, ValueError) as exc:
            raise HTTPException(status_code=400, detail=f"Invalid seed: {raw_seed!r}") from exc

        fmt = str(payload.get("format") or "json").strip().lower()
        if fmt not in {"json", "markdown", "terminal"}:
            raise HTTPException(
                status_code=400,
                detail=f"Unsupported ar-aging format {fmt!r}. Use json|markdown|terminal.",
            )

        shop = str(payload.get("shop") or "our shop")
        as_of_date = payload.get("as_of_date")
        period_credit_sales_usd = payload.get("period_credit_sales_usd")
        period_days = payload["period_days"] if payload.get("period_days") is not None else 30

        accounts_data: list[dict[str, Any]] | None = None
        if "accounts" in payload and payload["accounts"] is not None:
            raw_accounts = payload["accounts"]
            if not isinstance(raw_accounts, list) or not all(
                isinstance(it, dict) for it in raw_accounts
            ):
                raise HTTPException(status_code=400, detail="accounts must be a list of account dicts")
            accounts_data = raw_accounts

        ledger_data: dict[str, Any] | list[dict[str, Any]]
        if "ledger_data" in payload and payload["ledger_data"] is not None:
            raw_ld = payload["ledger_data"]
            if isinstance(raw_ld, list):
                if not all(isinstance(it, dict) for it in raw_ld):
                    raise HTTPException(
                        status_code=400, detail="ledger_data list must contain invoice dicts"
                    )
                ledger_data = (
                    {"invoices": raw_ld, "accounts": accounts_data}
                    if accounts_data is not None
                    else raw_ld
                )
            elif isinstance(raw_ld, dict):
                if accounts_data is not None and "accounts" not in raw_ld:
                    ledger_data = {**raw_ld, "accounts": accounts_data}
                else:
                    ledger_data = raw_ld
            else:
                raise HTTPException(
                    status_code=400,
                    detail="ledger_data must be a JSON object or a list of invoice dicts",
                )
        elif "invoices" in payload and payload["invoices"] is not None:
            raw_inv = payload["invoices"]
            if not isinstance(raw_inv, list) or not all(isinstance(it, dict) for it in raw_inv):
                raise HTTPException(status_code=400, detail="invoices must be a list of invoice dicts")
            ledger_data = {"invoices": raw_inv, "accounts": accounts_data or []}
        elif accounts_data is not None:
            ledger_data = {"invoices": [], "accounts": accounts_data}
        elif payload.get("demo", True):
            ledger_data = make_demo_ar_ledger(seed=seed, shop=shop)
        else:
            raise HTTPException(
                status_code=400, detail="Provide ledger_data, invoices, or set demo=true."
            )

        try:
            res = audit_ar_aging(
                ledger_data,
                as_of_date=as_of_date,
                period_credit_sales_usd=period_credit_sales_usd,
                period_days=period_days,
                shop=shop,
            )
        except (TypeError, ValueError) as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

        bump("closes_total")
        if fmt == "markdown":
            out = dict(res)
            out["format"] = fmt
            out["rendered"] = render_ar_aging_markdown(res)
            return out
        if fmt == "terminal":
            out = dict(res)
            out["format"] = fmt
            out["rendered"] = render_ar_aging_terminal(res)
            return out
        return res

    @app.post(
        "/api/v1/seller/promo-audit",
        tags=["Seller OS"],
        summary="PROMO & DISCOUNT-STACKING AUDITOR: Hamilton exact-cent coupon bleed, leak detection & remediation ($0)",
    )
    async def seller_promo_audit(payload: dict = Body(default_factory=dict)):  # noqa: B008
        """Audit promo codes, leaked coupons & discount-stacking margin erosion with exact 0c conservation."""
        from omni_one.packs.promo_auditor import (
            audit_promo_margins,
            make_demo_promo_orders,
            render_promo_markdown,
            render_promo_terminal,
        )

        raw_seed = payload.get("seed", 42)
        if isinstance(raw_seed, bool):
            raise HTTPException(status_code=400, detail="seed must be an integer")
        try:
            seed = int(raw_seed) if raw_seed is not None else 42
        except (TypeError, ValueError) as exc:
            raise HTTPException(status_code=400, detail=f"Invalid seed: {raw_seed!r}") from exc

        fmt = str(payload.get("format") or "json").strip().lower()
        if fmt not in {"json", "markdown", "terminal"}:
            raise HTTPException(
                status_code=400,
                detail=f"Unsupported promo-audit format {fmt!r}. Use json|markdown|terminal.",
            )

        shop = str(payload.get("shop") or "our shop")
        max_discount_cap_pct = (
            payload["max_discount_cap_pct"]
            if payload.get("max_discount_cap_pct") is not None
            else 25.0
        )
        min_margin_floor_pct = (
            payload["min_margin_floor_pct"]
            if payload.get("min_margin_floor_pct") is not None
            else 15.0
        )
        leak_usage_threshold = (
            payload["leak_usage_threshold"]
            if payload.get("leak_usage_threshold") is not None
            else 5
        )
        period_days = payload["period_days"] if payload.get("period_days") is not None else 7

        orders_data: list[dict[str, Any]] | dict[str, Any]
        if "orders" in payload and payload["orders"] is not None:
            raw_orders = payload["orders"]
            if isinstance(raw_orders, list):
                if not all(isinstance(it, dict) for it in raw_orders):
                    raise HTTPException(
                        status_code=400, detail="orders must be a list of order dicts"
                    )
                orders_data = raw_orders
            elif isinstance(raw_orders, dict):
                orders_data = raw_orders
            else:
                raise HTTPException(
                    status_code=400,
                    detail="orders must be a list of order dicts or a JSON object",
                )
        elif payload.get("demo", True):
            orders_data = make_demo_promo_orders(seed=seed, shop=shop)
        else:
            raise HTTPException(status_code=400, detail="Provide orders or set demo=true.")

        try:
            res = audit_promo_margins(
                orders_data,
                max_discount_cap_pct=max_discount_cap_pct,
                min_margin_floor_pct=min_margin_floor_pct,
                leak_usage_threshold=leak_usage_threshold,
                period_days=period_days,
                shop=shop,
            )
        except (TypeError, ValueError) as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

        bump("closes_total")
        if fmt == "markdown":
            out = dict(res)
            out["format"] = fmt
            out["rendered"] = render_promo_markdown(res)
            return out
        if fmt == "terminal":
            out = dict(res)
            out["format"] = fmt
            out["rendered"] = render_promo_terminal(res)
            return out
        return res

    @app.post(
        "/api/v1/seller/budget-variance",
        tags=["Seller OS"],
        summary="FP&A BUDGET-VS-ACTUALS & PRICE/VOLUME ENGINE: exact integer-cent BvA, SKU PV variance & FY reforecast ($0)",
    )
    async def seller_budget_variance(payload: dict = Body(default_factory=dict)):  # noqa: B008
        """Analyze operating Budget-vs-Actuals, SKU Price/Volume variance & FY reforecast with 3-way 0c conservation."""
        from omni_one.packs.budget_variance import (
            analyze_budget_variance,
            make_demo_budget_plan,
            render_budget_markdown,
            render_budget_terminal,
        )

        raw_seed = payload.get("seed", 42)
        if isinstance(raw_seed, bool):
            raise HTTPException(status_code=400, detail="seed must be an integer")
        try:
            seed = int(raw_seed) if raw_seed is not None else 42
        except (TypeError, ValueError) as exc:
            raise HTTPException(status_code=400, detail=f"Invalid seed: {raw_seed!r}") from exc

        fmt = str(payload.get("format") or "json").strip().lower()
        if fmt not in {"json", "markdown", "terminal"}:
            raise HTTPException(
                status_code=400,
                detail=f"Unsupported budget-variance format {fmt!r}. Use json|markdown|terminal.",
            )

        shop = str(payload.get("shop") or "our shop")
        explicit_shop = str(payload["shop"]) if payload.get("shop") is not None else None
        material_threshold_pct = (
            payload["material_threshold_pct"]
            if payload.get("material_threshold_pct") is not None
            else 5.0
        )

        lines_data: list[dict[str, Any]] | None = None
        if "lines" in payload and payload["lines"] is not None:
            raw_lines = payload["lines"]
            if not isinstance(raw_lines, list) or not all(isinstance(it, dict) for it in raw_lines):
                raise HTTPException(
                    status_code=400, detail="lines must be a list of P&L budget line dicts"
                )
            lines_data = raw_lines

        sku_pv_data: list[dict[str, Any]] | None = None
        if "sku_pv" in payload and payload["sku_pv"] is not None:
            raw_sku_pv = payload["sku_pv"]
            if not isinstance(raw_sku_pv, list) or not all(
                isinstance(it, dict) for it in raw_sku_pv
            ):
                raise HTTPException(
                    status_code=400, detail="sku_pv must be a list of SKU price/volume dicts"
                )
            sku_pv_data = raw_sku_pv

        plan_dict: dict[str, Any]
        shop_arg: str | None
        if "plan_data" in payload and payload["plan_data"] is not None:
            raw_pd = payload["plan_data"]
            if not isinstance(raw_pd, dict):
                raise HTTPException(status_code=400, detail="plan_data must be a JSON object")
            plan_dict = dict(raw_pd)
            if lines_data is not None and "lines" not in plan_dict:
                plan_dict["lines"] = lines_data
            if sku_pv_data is not None and "sku_pv" not in plan_dict:
                plan_dict["sku_pv"] = sku_pv_data
            shop_arg = explicit_shop
        elif lines_data is not None or sku_pv_data is not None:
            plan_dict = {}
            for meta_key in ("shop", "fiscal_year", "period_label", "completed_months"):
                if meta_key in payload and payload[meta_key] is not None:
                    plan_dict[meta_key] = payload[meta_key]
            if lines_data is not None:
                plan_dict["lines"] = lines_data
            if sku_pv_data is not None:
                plan_dict["sku_pv"] = sku_pv_data
            shop_arg = explicit_shop
        elif payload.get("demo", True):
            plan_dict = make_demo_budget_plan(seed=seed, shop=shop)
            shop_arg = shop
        else:
            raise HTTPException(
                status_code=400, detail="Provide plan_data, lines/sku_pv, or set demo=true."
            )

        try:
            res = analyze_budget_variance(
                plan_dict,
                material_threshold_pct=material_threshold_pct,
                shop=shop_arg,
            )
        except (TypeError, ValueError) as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

        bump("closes_total")
        if fmt == "markdown":
            out = dict(res)
            out["format"] = fmt
            out["rendered"] = render_budget_markdown(res)
            return out
        if fmt == "terminal":
            out = dict(res)
            out["format"] = fmt
            out["rendered"] = render_budget_terminal(res)
            return out
        return res

    @app.post(
        "/api/v1/seller/suppliers",
        tags=["Seller OS"],
        summary="SUPPLIER OTIF SCORECARD & COST-CREEP AUDITOR: 100-pt weighted SLA scorecard, unit cost-creep & remediation ($0)",
    )
    async def seller_suppliers(payload: dict = Body(default_factory=dict)):  # noqa: B008
        """Audit supplier OTIF, fill rate, defects & unit cost creep with 100-pt scorecard and 0c conservation."""
        from omni_one.packs.supplier_scorecard import (
            audit_supplier_scorecards,
            make_demo_supplier_pos,
            render_supplier_markdown,
            render_supplier_terminal,
        )

        raw_seed = payload.get("seed", 42)
        if isinstance(raw_seed, bool):
            raise HTTPException(status_code=400, detail="seed must be an integer")
        try:
            seed = int(raw_seed) if raw_seed is not None else 42
        except (TypeError, ValueError) as exc:
            raise HTTPException(status_code=400, detail=f"Invalid seed: {raw_seed!r}") from exc

        fmt = str(payload.get("format") or "json").strip().lower()
        if fmt not in {"json", "markdown", "terminal"}:
            raise HTTPException(
                status_code=400,
                detail=f"Unsupported suppliers format {fmt!r}. Use json|markdown|terminal.",
            )

        shop = str(payload.get("shop") or "our shop")
        creep_alert_bps = (
            payload["creep_alert_bps"] if payload.get("creep_alert_bps") is not None else 300
        )
        otif_floor_pct = (
            payload["otif_floor_pct"] if payload.get("otif_floor_pct") is not None else 90.0
        )
        defect_ceiling_pct = (
            payload["defect_ceiling_pct"] if payload.get("defect_ceiling_pct") is not None else 2.0
        )

        pos_data: list[dict[str, Any]] | dict[str, Any]
        if "pos" in payload and payload["pos"] is not None:
            raw_pos = payload["pos"]
            if isinstance(raw_pos, list):
                if not all(isinstance(it, dict) for it in raw_pos):
                    raise HTTPException(status_code=400, detail="pos must be a list of PO dicts")
                pos_data = raw_pos
            elif isinstance(raw_pos, dict):
                pos_data = raw_pos
            else:
                raise HTTPException(
                    status_code=400, detail="pos must be a list of PO dicts or a JSON object"
                )
        elif "purchase_orders" in payload and payload["purchase_orders"] is not None:
            raw_po_list = payload["purchase_orders"]
            if isinstance(raw_po_list, list):
                if not all(isinstance(it, dict) for it in raw_po_list):
                    raise HTTPException(
                        status_code=400, detail="purchase_orders must be a list of PO dicts"
                    )
                pos_data = raw_po_list
            elif isinstance(raw_po_list, dict):
                pos_data = raw_po_list
            else:
                raise HTTPException(
                    status_code=400,
                    detail="purchase_orders must be a list of PO dicts or a JSON object",
                )
        elif payload.get("demo", True):
            pos_data = make_demo_supplier_pos(seed=seed, shop=shop)
        else:
            raise HTTPException(
                status_code=400, detail="Provide pos, purchase_orders, or set demo=true."
            )

        try:
            res = audit_supplier_scorecards(
                pos_data,
                creep_alert_bps=creep_alert_bps,
                otif_floor_pct=otif_floor_pct,
                defect_ceiling_pct=defect_ceiling_pct,
                shop=shop,
            )
        except (TypeError, ValueError) as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

        bump("closes_total")
        if fmt == "markdown":
            out = dict(res)
            out["format"] = fmt
            out["rendered"] = render_supplier_markdown(res)
            return out
        if fmt == "terminal":
            out = dict(res)
            out["format"] = fmt
            out["rendered"] = render_supplier_terminal(res)
            return out
        return res

    @app.post(
        "/api/v1/seller/payroll",
        tags=["Seller OS"],
        summary="EMPLOYER PAYROLL BURDEN, COMMISSIONS & LER: wage-capped FICA/FUTA, marginal brackets & accrual journal ($0)",
    )
    async def seller_payroll(payload: dict = Body(default_factory=dict)):  # noqa: B008
        """Audit employer payroll burden, wage-capped taxes, marginal commissions, LER & balanced accrual journal."""
        from omni_one.packs.payroll_burden import (
            audit_payroll_burden,
            make_demo_payroll_roster,
            render_payroll_markdown,
            render_payroll_terminal,
        )

        raw_seed = payload.get("seed", 42)
        if isinstance(raw_seed, bool):
            raise HTTPException(status_code=400, detail="seed must be an integer")
        try:
            seed = int(raw_seed) if raw_seed is not None else 42
        except (TypeError, ValueError) as exc:
            raise HTTPException(status_code=400, detail=f"Invalid seed: {raw_seed!r}") from exc

        fmt = str(payload.get("format") or "json").strip().lower()
        if fmt not in {"json", "markdown", "terminal"}:
            raise HTTPException(
                status_code=400,
                detail=f"Unsupported payroll format {fmt!r}. Use json|markdown|terminal.",
            )

        shop = str(payload.get("shop") or "our shop")
        explicit_shop = str(payload["shop"]) if payload.get("shop") is not None else None
        net_revenue_usd = payload.get("net_revenue_usd")
        gross_profit_usd = payload.get("gross_profit_usd")

        employees_data: list[dict[str, Any]] | None = None
        if "employees" in payload and payload["employees"] is not None:
            raw_emps = payload["employees"]
            if not isinstance(raw_emps, list) or not all(isinstance(it, dict) for it in raw_emps):
                raise HTTPException(
                    status_code=400, detail="employees must be a list of employee dicts"
                )
            employees_data = raw_emps

        roster_input: dict[str, Any] | list[dict[str, Any]]
        shop_arg: str | None
        if "roster_data" in payload and payload["roster_data"] is not None:
            raw_rd = payload["roster_data"]
            if isinstance(raw_rd, dict):
                roster_dict = dict(raw_rd)
                if employees_data is not None and "employees" not in roster_dict:
                    roster_dict["employees"] = employees_data
                if payload.get("period_label") is not None and "period_label" not in roster_dict:
                    roster_dict["period_label"] = payload["period_label"]
                roster_input = roster_dict
            elif isinstance(raw_rd, list):
                if not all(isinstance(it, dict) for it in raw_rd):
                    raise HTTPException(
                        status_code=400, detail="roster_data list must contain employee dicts"
                    )
                roster_input = raw_rd
            else:
                raise HTTPException(
                    status_code=400,
                    detail="roster_data must be a JSON object or a list of employee dicts",
                )
            shop_arg = explicit_shop
        elif employees_data is not None:
            roster_dict = {"employees": employees_data}
            if payload.get("period_label") is not None:
                roster_dict["period_label"] = payload["period_label"]
            roster_input = roster_dict
            shop_arg = explicit_shop
        elif payload.get("demo", True):
            roster_input = make_demo_payroll_roster(seed=seed, shop=shop)
            shop_arg = shop
        else:
            raise HTTPException(
                status_code=400, detail="Provide roster_data, employees, or set demo=true."
            )

        try:
            res = audit_payroll_burden(
                roster_input,
                net_revenue_usd=net_revenue_usd,
                gross_profit_usd=gross_profit_usd,
                shop=shop_arg,
            )
        except (TypeError, ValueError) as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

        bump("closes_total")
        if fmt == "markdown":
            out = dict(res)
            out["format"] = fmt
            out["rendered"] = render_payroll_markdown(res)
            return out
        if fmt == "terminal":
            out = dict(res)
            out["format"] = fmt
            out["rendered"] = render_payroll_terminal(res)
            return out
        return res

    @app.post(
        "/api/v1/seller/shipping-audit",
        tags=["Seller OS"],
        summary="SHIPPING CARRIER DIM-WEIGHT & GSR AUDITOR: parcel invoice refunds, DIM traps & rate-shopping ($0)",
    )
    async def seller_shipping_audit(payload: dict = Body(default_factory=dict)):  # noqa: B008
        """Audit parcel carrier invoices for GSR late deliveries, duplicates, surcharges, DIM traps & rate-shop overpays."""
        from omni_one.packs.shipping_auditor import (
            DEFAULT_DIM_DIVISOR,
            audit_shipping_invoices,
            make_demo_shipping_invoices,
            render_shipping_markdown,
            render_shipping_terminal,
        )

        raw_seed = payload.get("seed", 42)
        if isinstance(raw_seed, bool):
            raise HTTPException(status_code=400, detail="seed must be an integer")
        try:
            seed = int(raw_seed) if raw_seed is not None else 42
        except (TypeError, ValueError) as exc:
            raise HTTPException(status_code=400, detail=f"Invalid seed: {raw_seed!r}") from exc

        fmt = str(payload.get("format") or "json").strip().lower()
        if fmt not in {"json", "markdown", "terminal"}:
            raise HTTPException(
                status_code=400,
                detail=f"Unsupported shipping-audit format {fmt!r}. Use json|markdown|terminal.",
            )

        shop = str(payload.get("shop") or "our shop")
        dim_divisor = (
            payload["dim_divisor"] if payload.get("dim_divisor") is not None else DEFAULT_DIM_DIVISOR
        )

        ship_data: list[dict[str, Any]] | dict[str, Any]
        if "shipments" in payload and payload["shipments"] is not None:
            raw_ships = payload["shipments"]
            if isinstance(raw_ships, list):
                if not all(isinstance(it, dict) for it in raw_ships):
                    raise HTTPException(
                        status_code=400, detail="shipments must be a list of shipment dicts"
                    )
                ship_data = raw_ships
            elif isinstance(raw_ships, dict):
                ship_data = raw_ships
            else:
                raise HTTPException(
                    status_code=400,
                    detail="shipments must be a list of shipment dicts or a JSON object",
                )
        elif "invoices" in payload and payload["invoices"] is not None:
            raw_invs = payload["invoices"]
            if isinstance(raw_invs, list):
                if not all(isinstance(it, dict) for it in raw_invs):
                    raise HTTPException(
                        status_code=400, detail="invoices must be a list of shipment dicts"
                    )
                ship_data = raw_invs
            elif isinstance(raw_invs, dict):
                ship_data = raw_invs
            else:
                raise HTTPException(
                    status_code=400,
                    detail="invoices must be a list of shipment dicts or a JSON object",
                )
        elif payload.get("demo", True):
            ship_data = make_demo_shipping_invoices(seed=seed, shop=shop)
        else:
            raise HTTPException(
                status_code=400, detail="Provide shipments, invoices, or set demo=true."
            )

        try:
            res = audit_shipping_invoices(
                ship_data,
                dim_divisor=dim_divisor,
                shop=shop,
            )
        except (TypeError, ValueError) as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

        bump("closes_total")
        if fmt == "markdown":
            out = dict(res)
            out["format"] = fmt
            out["rendered"] = render_shipping_markdown(res)
            return out
        if fmt == "terminal":
            out = dict(res)
            out["format"] = fmt
            out["rendered"] = render_shipping_terminal(res)
            return out
        return res

    @app.post(
        "/api/v1/seller/cap-table",
        tags=["Seller OS"],
        summary="CAP TABLE, SAFE/NOTE DILUTION & EXIT WATERFALL: coupled exact-Fraction solver, 10000 bps Hamilton & 0c Nash exits ($0)",
    )
    async def seller_cap_table(payload: dict = Body(default_factory=dict)):  # noqa: B008
        """Simulate priced equity rounds, YC Post-Money SAFEs, convertible notes, option-pool shuffle & exit waterfalls."""
        from omni_one.packs.cap_table import (
            format_cap_table_markdown,
            simulate_cap_table,
        )
        from omni_one.sdk.ops_sidecars import _render_cap_table_terminal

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
        if req.format == "markdown":
            out = dict(res)
            out["format"] = req.format
            out["rendered"] = str(res.get("rendered_markdown") or format_cap_table_markdown(res))
            return out
        if req.format == "terminal":
            out = dict(res)
            out["format"] = req.format
            out["rendered"] = _render_cap_table_terminal(res)
            return out
        return res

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
        from omni_one.sdk.ops_sidecars import _render_intercompany_terminal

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
        if req.format == "markdown":
            out = dict(res)
            out["format"] = req.format
            out["rendered"] = str(
                res.get("rendered_markdown") or format_intercompany_markdown(res)
            )
            return out
        if req.format == "terminal":
            out = dict(res)
            out["format"] = req.format
            out["rendered"] = _render_intercompany_terminal(res)
            return out
        return res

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
        from omni_one.sdk.ops_sidecars import _render_debt_covenants_terminal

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
        if req.format == "markdown":
            out = dict(res)
            out["format"] = req.format
            out["rendered"] = str(
                res.get("rendered_markdown") or format_debt_covenants_markdown(res)
            )
            return out
        if req.format == "terminal":
            out = dict(res)
            out["format"] = req.format
            out["rendered"] = _render_debt_covenants_terminal(res)
            return out
        return res

    @app.post(
        "/api/v1/seller/rev-rec",
        tags=["Seller OS"],
        summary="ASC 606 DEFERRED REVENUE WATERFALL: Hamilton 0c SSP allocation, ST/LT split & 5-way exact-cent proofs ($0)",
    )
    async def seller_rev_rec(payload: dict = Body(default_factory=dict)):  # noqa: B008
        """Run ASC 606 multi-element revenue recognition, Hamilton SSP allocation and deferred revenue waterfall."""
        from omni_one.packs.rev_rec import (
            format_rev_rec_markdown,
            run_rev_rec_waterfall,
        )
        from omni_one.sdk.ops_sidecars import _render_rev_rec_terminal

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
        if req.format == "markdown":
            out = dict(res)
            out["format"] = req.format
            out["rendered"] = str(
                res.get("rendered_markdown") or format_rev_rec_markdown(res)
            )
            return out
        if req.format == "terminal":
            out = dict(res)
            out["format"] = req.format
            out["rendered"] = _render_rev_rec_terminal(res)
            return out
        return res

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
        from omni_one.sdk.ops_sidecars import _render_treasury_sweep_terminal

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
        if req.format == "markdown":
            out = dict(res)
            out["format"] = req.format
            out["rendered"] = str(
                res.get("rendered_markdown") or format_treasury_sweep_markdown(res)
            )
            return out
        if req.format == "terminal":
            out = dict(res)
            out["format"] = req.format
            out["rendered"] = _render_treasury_sweep_terminal(res)
            return out
        return res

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
        from omni_one.sdk.ops_sidecars import _render_inventory_costing_terminal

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
        if req.format == "markdown":
            out = dict(res)
            out["format"] = req.format
            out["rendered"] = str(
                res.get("rendered_markdown") or format_inventory_costing_markdown(res)
            )
            return out
        if req.format == "terminal":
            out = dict(res)
            out["format"] = req.format
            out["rendered"] = _render_inventory_costing_terminal(res)
            return out
        return res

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
        from omni_one.sdk.ops_sidecars import _render_tax_provision_terminal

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
        if req.format == "markdown":
            out = dict(res)
            out["format"] = req.format
            out["rendered"] = str(
                res.get("rendered_markdown") or format_tax_provision_markdown(res)
            )
            return out
        if req.format == "terminal":
            out = dict(res)
            out["format"] = req.format
            out["rendered"] = _render_tax_provision_terminal(res)
            return out
        return res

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
        from omni_one.sdk.ops_sidecars import _render_board_pack_terminal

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
        if req.format == "markdown":
            out = dict(res)
            out["format"] = req.format
            out["rendered"] = str(
                res.get("rendered_markdown") or format_board_pack_markdown(res)
            )
            return out
        if req.format == "terminal":
            out = dict(res)
            out["format"] = req.format
            out["rendered"] = _render_board_pack_terminal(res)
            return out
        return res

    @app.get(
        "/api/v1/seller/checklist",
        tags=["Seller OS"],
        summary="ACTION CHECKLIST (GET): list persistent per-shop Done-List items & progress ($0)",
    )
    async def seller_checklist_get(
        shop: str = Query(default="our shop"),
        status: str | None = Query(default=None),
    ) -> dict:
        from omni_one.packs.action_checklist import ActionChecklist

        return ActionChecklist().list_items(shop, status=status)

    @app.post(
        "/api/v1/seller/checklist",
        tags=["Seller OS"],
        summary="ACTION CHECKLIST (POST): list, sync_from_close, mark_done, mark_open, or clear persistent items ($0)",
    )
    async def seller_checklist_post(payload: dict = Body(default_factory=dict)) -> dict:  # noqa: B008
        from omni_one.packs.action_checklist import ActionChecklist
        from omni_one.packs.tax_cash_reserve import compute_tax_cash_reserve

        action = str(payload.get("action") or "list").strip().lower()
        shop = str(payload.get("shop") or "our shop")
        ck = ActionChecklist()

        if action == "list":
            status = payload.get("status")
            return ck.list_items(shop, status=str(status) if status else None)
        if action == "sync_from_close":
            close_obj, _ = _resolve_close_and_proof_for_api(payload)
            tax_res = compute_tax_cash_reserve(close_obj)
            bump("closes_total")
            return ck.sync_from_close(shop, close_obj, tax_reserve=tax_res)
        if action == "mark_done":
            item_id = str(payload.get("item_id") or "").strip()
            if not item_id:
                raise HTTPException(status_code=400, detail="item_id is required for mark_done")
            try:
                return ck.mark_done(shop, item_id, note=str(payload.get("note") or ""))
            except KeyError as exc:
                raise HTTPException(status_code=404, detail=str(exc)) from exc
            except ValueError as exc:
                raise HTTPException(status_code=400, detail=str(exc)) from exc
        if action == "mark_open":
            item_id = str(payload.get("item_id") or "").strip()
            if not item_id:
                raise HTTPException(status_code=400, detail="item_id is required for mark_open")
            try:
                return ck.mark_open(shop, item_id)
            except KeyError as exc:
                raise HTTPException(status_code=404, detail=str(exc)) from exc
            except ValueError as exc:
                raise HTTPException(status_code=400, detail=str(exc)) from exc
        if action == "clear":
            return ck.clear(shop)
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported action {action!r}. Use list|sync_from_close|mark_done|mark_open|clear.",
        )

    @app.post(
        "/api/v1/seller/simulate",
        tags=["Seller OS"],
        summary="WHAT-IF SIMULATOR: counterfactual profit recovery & cash-constrained reorder optimizer ($0)",
    )
    async def seller_simulate(payload: dict = Body(default_factory=dict)) -> dict:  # noqa: B008
        """Deterministic counterfactual simulation over demo, folder, or supplied close bundle."""
        from omni_one.packs.seller_close import build_daily_close
        from omni_one.packs.seller_os import (
            build_seller_briefing,
            ingest_seller_folder,
            make_seller_demo_folder,
        )
        from omni_one.packs.seller_scenarios import run_all_scenarios
        from omni_one.packs.unit_economics import simulate_what_if

        folder = payload.get("folder")
        seed = int(payload.get("seed", 42))
        shop = str(payload.get("shop", "our shop"))
        provided_close = payload.get("close")

        if isinstance(provided_close, dict) and provided_close.get("kpis"):
            # Allow simulating directly against a client-held uploaded close (zero retention!)
            events: list[dict] = []
            for sku in provided_close.get("sku_pnl") or []:
                for ch, ch_stats in (sku.get("channels") or {}).items():
                    events.append({
                        "source": "orders",
                        "metadata": {
                            "product": sku.get("product", ""),
                            "channel": ch,
                            "qty": ch_stats.get("units", 1),
                            "gmv": ch_stats.get("gmv", 0),
                            "fees": ch_stats.get("fees", 0),
                            "shipping": 0.0,
                        },
                    })
            close_obj = provided_close
        elif folder:
            p = _resolve_folder_or_400(str(folder))
            events, _ = ingest_seller_folder(p)
            close_obj = build_daily_close(events, build_seller_briefing(events), run_all_scenarios(events), shop=shop)
        else:
            with tempfile.TemporaryDirectory() as tmp:
                d = make_seller_demo_folder(Path(tmp) / "d", seed=seed)
                events, _ = ingest_seller_folder(d)
                close_obj = build_daily_close(events, build_seller_briefing(events), run_all_scenarios(events), shop=shop)

        cash_budget = payload.get("cash_budget_usd")
        sim = simulate_what_if(
            events,
            close_obj,
            price_change_pct=float(payload.get("price_change_pct", 0.0) or 0.0),
            cogs_reduction_pct=float(payload.get("cogs_reduction_pct", 0.0) or 0.0),
            channel_shift_to_direct_pct=float(payload.get("channel_shift_to_direct_pct", 0.0) or 0.0),
            shipping_recovery_pct=float(payload.get("shipping_recovery_pct", 0.0) or 0.0),
            reply_rescue_rate=float(payload.get("reply_rescue_rate", 0.70) if payload.get("reply_rescue_rate") is not None else 0.70),
            elasticity=float(payload.get("elasticity", -0.5) if payload.get("elasticity") is not None else -0.5),
            cash_budget_usd=float(cash_budget) if cash_budget not in (None, "") else None,
        )
        bump("simulations_total")
        return sim

    @app.get(
        "/api/v1/seller/history",
        tags=["Seller OS"],
        summary="LONGITUDINAL MEMORY: close history, margin trend, zero-risk streak & supplier cost catalog ($0)",
    )
    async def seller_history(
        shop: str = Query(default="our shop"),
        limit: int = Query(default=30, ge=1, le=365),
    ) -> dict:
        from omni_one.packs.close_memory import CloseMemory

        return CloseMemory().get_history(shop=shop, limit=limit)

    @app.get("/api/v1/seller/close.csv", tags=["Seller OS"], summary="DAILY CLOSE as CSV (accountant-ready)")
    async def seller_close_csv(demo: bool = True, seed: int = 42, shop: str = "our shop", locale: str = "en"):
        from omni_one.packs.seller_close import build_daily_close, close_to_csv
        from omni_one.packs.seller_os import (
            build_seller_briefing,
            ingest_seller_folder,
            make_seller_demo_folder,
        )
        from omni_one.packs.seller_scenarios import run_all_scenarios

        with tempfile.TemporaryDirectory() as tmp:
            d = make_seller_demo_folder(Path(tmp) / "d", seed=seed)
            events, _ = ingest_seller_folder(d)
            b = build_seller_briefing(events)
            scen = run_all_scenarios(events)
            c = build_daily_close(events, b, scen, shop=shop, locale=locale)
            bump("closes_total")
            return Response(
                content=close_to_csv(c),
                media_type="text/csv",
                headers={"Content-Disposition": "attachment; filename=close.csv"},
            )


__all__ = [
    "BoardPackRequest",
    "CapTableRequest",
    "DebtCovenantsRequest",
    "IntercompanyRequest",
    "InventoryCostingRequest",
    "RevRecRequest",
    "TaxProvisionRequest",
    "TreasurySweepRequest",
    "_UPLOAD_ALLOWED_EXT",
    "_UPLOAD_MAX_FILES",
    "_UPLOAD_MAX_FILE_BYTES",
    "_UPLOAD_MAX_TOTAL_BYTES",
    "_load_close_from_path_for_api",
    "_resolve_close_and_proof_for_api",
    "_resolve_folder_or_400",
    "_safe_upload_name",
    "mount_seller_sidecar_routes",
]
