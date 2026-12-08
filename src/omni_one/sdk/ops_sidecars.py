"""Omni-One Python SDK v2.4-v3.7 operational, treasury, pricing, landed-cost, liquidation, ad-ROAS, CFO orchestration, subscriptions, US economic nexus, payout reconciliation, chargeback shield, GAAP 3-statement financials, multi-warehouse rebalancer, B2B wholesale AR aging, promo margin auditor, FP&A budget variance, supplier OTIF scorecard, employer payroll burden, shipping DIM/GSR auditor, startup cap table & multi-entity ASC 830 intercompany consolidation sidecars mixin."""
from __future__ import annotations

import math
from collections.abc import Sequence
from decimal import Decimal
from pathlib import Path
from typing import Any

from omni_one.sdk.transport import OmniOneTransportBase


class OpsSidecarsMixin(OmniOneTransportBase):
    """Margin sentinel, notifications, fee audit, portfolio consolidation, cash runway, cohorts, tax season, pricing, landed costs, dead stock, ad-ROAS, autonomous CFO brief, subscriptions, US economic nexus, payout reconciliation, chargeback shield, GAAP 3-statement financials, multi-warehouse rebalancer, B2B wholesale AR aging, promo margin auditor, FP&A budget variance, supplier OTIF scorecard, employer payroll burden, shipping DIM/GSR auditor, startup cap table & multi-entity ASC 830 intercompany consolidation."""

    # ---- v2.4 Margin Sentinel & Notification Payloads (Local + HTTP Parity) ----

    def margin_sentinel(
        self,
        *,
        series: list[dict[str, Any]] | None = None,
        shop: str = "our shop",
        demo: bool = True,
        seed: int = 42,
        days: int = 14,
        inject_drift: bool = True,
        min_history: int = 3,
    ) -> dict[str, Any]:
        """Run longitudinal MAD/IQR/OLS Margin Sentinel drift & VCP chain audit. Local or HTTP."""
        if isinstance(days, bool) or days < 1:
            raise ValueError("days must be >= 1")
        if isinstance(min_history, bool) or min_history < 1:
            raise ValueError("min_history must be >= 1")
        if series is not None and (
            not isinstance(series, list) or not all(isinstance(item, dict) for item in series)
        ):
            raise ValueError("series must be a list of close or history dicts")

        if self.is_local:
            from omni_one.packs.close_memory import CloseMemory
            from omni_one.packs.margin_sentinel import (
                analyze_margin_sentinel,
                make_demo_sentinel_series,
            )

            target_series: list[dict[str, Any]]
            if series is not None:
                target_series = series
            elif demo:
                target_series = make_demo_sentinel_series(
                    seed=seed,
                    days=days,
                    shop=shop,
                    inject_drift=inject_drift,
                )
            else:
                target_series = list(CloseMemory().get_history(shop=shop, limit=60).get("series") or [])
            return analyze_margin_sentinel(target_series, shop=shop, min_history=min_history)

        payload: dict[str, Any] = {
            "shop": shop,
            "demo": demo,
            "seed": seed,
            "days": days,
            "inject_drift": inject_drift,
            "min_history": min_history,
        }
        if series is not None:
            payload["series"] = series
        return self._post("/api/v1/seller/sentinel", payload)

    def notify_payload(
        self,
        *,
        channel: str = "slack",
        close: dict[str, Any] | None = None,
        proof: dict[str, Any] | None = None,
        demo: bool = True,
        seed: int = 42,
        shop: str = "our shop",
        folder: str | Path | None = None,
        include_tax_reserve: bool = True,
        income_tax_rate_pct: float = 25.0,
        sales_tax_rate_pct: float = 0.0,
        tax_reserve: dict[str, Any] | None = None,
        sentinel: dict[str, Any] | None = None,
        include_sentinel: bool = False,
    ) -> dict[str, Any]:
        """Build deterministic Slack, Discord, MS Teams, or Email close notification payload. Local or HTTP."""
        shop_arg = shop if (close is None or shop != "our shop") else None
        if self.is_local:
            from omni_one.packs.close_memory import CloseMemory
            from omni_one.packs.margin_sentinel import (
                analyze_margin_sentinel,
                make_demo_sentinel_series,
            )
            from omni_one.packs.notify_formats import build_notification_payload
            from omni_one.packs.tax_cash_reserve import compute_tax_cash_reserve

            if close is not None:
                close_obj = close
                proof_obj: dict[str, Any] | None = proof
            else:
                close_obj, proof_obj = self._local_close_and_proof(
                    demo=demo and folder is None,
                    folder=folder,
                    seed=seed,
                    shop=shop,
                )

            tax_obj: dict[str, Any] | None
            if tax_reserve is not None:
                tax_obj = tax_reserve
            elif include_tax_reserve:
                tax_obj = compute_tax_cash_reserve(
                    close_obj,
                    sales_tax_rate_pct=sales_tax_rate_pct,
                    income_tax_rate_pct=income_tax_rate_pct,
                )
            else:
                tax_obj = None

            eff_shop = shop_arg or str(close_obj.get("shop") or "our shop")
            sentinel_obj: dict[str, Any] | None
            if sentinel is not None:
                sentinel_obj = sentinel
            elif include_sentinel:
                if demo:
                    s_series = make_demo_sentinel_series(
                        seed=seed,
                        days=14,
                        shop=eff_shop,
                        inject_drift=True,
                    )
                else:
                    s_series = list(CloseMemory().get_history(shop=eff_shop, limit=60).get("series") or [])
                sentinel_obj = analyze_margin_sentinel(s_series, shop=eff_shop)
            else:
                sentinel_obj = None

            return build_notification_payload(
                close_obj,
                channel=channel,
                tax_reserve=tax_obj,
                proof=proof_obj,
                sentinel=sentinel_obj,
                shop=shop_arg,
            )

        payload: dict[str, Any] = {
            "channel": channel,
            "demo": demo,
            "seed": seed,
            "include_tax_reserve": include_tax_reserve,
            "income_tax_rate_pct": income_tax_rate_pct,
            "sales_tax_rate_pct": sales_tax_rate_pct,
            "include_sentinel": include_sentinel,
        }
        if shop_arg is not None:
            payload["shop"] = shop_arg
        if close is not None:
            payload["close"] = close
        if proof is not None:
            payload["proof"] = proof
        if folder is not None:
            payload["folder"] = str(folder)
        if tax_reserve is not None:
            payload["tax_reserve"] = tax_reserve
        if sentinel is not None:
            payload["sentinel"] = sentinel
        return self._post("/api/v1/seller/notify", payload)

    # ---- v2.5 Marketplace Fee Auditor & Multi-Shop Portfolio Consolidation (Local + HTTP Parity) ----

    def fee_audit(
        self,
        *,
        events: list[dict[str, Any]] | None = None,
        close: dict[str, Any] | None = None,
        folder: str | Path | None = None,
        demo: bool = True,
        seed: int = 42,
        shop: str = "our shop",
        schedules: dict[str, dict[str, Any]] | None = None,
        tolerance_usd: float = 0.05,
        tolerance_bps: int = 25,
        period_days: int = 1,
    ) -> dict[str, Any]:
        """Audit marketplace/processor fees against published/custom schedules and draft dispute tickets. Local or HTTP."""
        if isinstance(seed, bool):
            raise ValueError("seed must be an integer")
        if isinstance(tolerance_usd, bool) or tolerance_usd < 0:
            raise ValueError("tolerance_usd must be >= 0")
        if isinstance(tolerance_bps, bool) or tolerance_bps < 0:
            raise ValueError("tolerance_bps must be >= 0")
        if isinstance(period_days, bool) or period_days < 1:
            raise ValueError("period_days must be >= 1")
        if schedules is not None and not isinstance(schedules, dict):
            raise ValueError("schedules must be a dict mapping channel names to schedule dicts")
        if events is not None and (
            not isinstance(events, list) or not all(isinstance(item, dict) for item in events)
        ):
            raise ValueError("events must be a list of event dicts")
        if close is not None and not isinstance(close, dict):
            raise ValueError("close must be a dict")

        if self.is_local:
            from omni_one.packs.fee_auditor import (
                audit_marketplace_fees,
                make_demo_fee_audit_events,
            )
            from omni_one.packs.seller_os import ingest_seller_folder

            data: list[dict[str, Any]] | dict[str, Any]
            if events is not None:
                data = events
            elif close is not None:
                data = close
            elif folder is not None:
                ingested_events, _ = ingest_seller_folder(Path(str(folder)).expanduser())
                data = ingested_events
            elif demo:
                data = make_demo_fee_audit_events(seed=seed, shop=shop)
            else:
                raise ValueError("Provide events, close, folder, or set demo=True.")

            return audit_marketplace_fees(
                data,
                schedules=schedules,
                tolerance_usd=tolerance_usd,
                tolerance_bps=tolerance_bps,
                period_days=period_days,
                shop=shop,
            )

        payload: dict[str, Any] = {
            "demo": demo,
            "seed": seed,
            "shop": shop,
            "tolerance_usd": tolerance_usd,
            "tolerance_bps": tolerance_bps,
            "period_days": period_days,
        }
        if events is not None:
            payload["events"] = events
        if close is not None:
            payload["close"] = close
        if folder is not None:
            payload["folder"] = str(folder)
        if schedules is not None:
            payload["schedules"] = schedules
        return self._post("/api/v1/seller/fee-audit", payload)

    def consolidate_portfolio(
        self,
        *,
        shops: list[dict[str, Any]] | None = None,
        demo: bool = True,
        seed: int = 42,
        base_currency: str = "USD",
        rates: dict[str, Any] | None = None,
        intercompany_eliminations: list[dict[str, Any]] | None = None,
        include_ledger: bool = True,
        portfolio_name: str = "Consolidated Portfolio",
        verify: bool = False,
    ) -> dict[str, Any]:
        """Consolidate multi-shop multi-currency closes with RFC-6962 portfolio Merkle root. Local or HTTP."""
        if isinstance(seed, bool):
            raise ValueError("seed must be an integer")
        if shops is not None and not isinstance(shops, list):
            raise ValueError("shops must be a list of shop entry dicts.")

        if self.is_local:
            from omni_one.packs.portfolio_consolidator import (
                consolidate_portfolio as _consolidate_portfolio,
            )
            from omni_one.packs.portfolio_consolidator import (
                make_demo_portfolio,
                verify_portfolio_rollup,
            )

            target_shops: list[dict[str, Any]]
            if shops is not None:
                target_shops = shops
            elif demo:
                target_shops = make_demo_portfolio(seed=seed)
            else:
                raise ValueError("Provide shops list or set demo=True.")

            res = _consolidate_portfolio(
                target_shops,
                base_currency=base_currency,
                rates=rates,
                intercompany_eliminations=intercompany_eliminations,
                include_ledger=include_ledger,
                portfolio_name=portfolio_name,
            )
            if verify:
                out = dict(res)
                out["verification"] = verify_portfolio_rollup(res)
                return out
            return res

        payload: dict[str, Any] = {
            "demo": demo,
            "seed": seed,
            "base_currency": base_currency,
            "include_ledger": include_ledger,
            "portfolio_name": portfolio_name,
            "verify": verify,
        }
        if shops is not None:
            payload["shops"] = shops
        if rates is not None:
            payload["rates"] = rates
        if intercompany_eliminations is not None:
            payload["intercompany_eliminations"] = intercompany_eliminations
        return self._post("/api/v1/seller/portfolio", payload)

    # ---- v2.6 Working-Capital Cash Runway & Customer Cohort / LTV (Local + HTTP Parity) ----

    def simulate_cash_runway(
        self,
        *,
        close: dict[str, Any] | None = None,
        folder: str | Path | None = None,
        demo: bool = True,
        seed: int = 42,
        shop: str = "our shop",
        opening_cash_usd: float | None = None,
        horizon_days: int = 30,
        payout_lag_days: int | None = None,
        supplier_terms: str = "NET0",
        fixed_bills: list[dict[str, Any]] | None = None,
        tax_reserve: dict[str, Any] | None = None,
        quarterly_tax_day: int | None = 15,
        safety_buffer_usd: float = 500.0,
    ) -> dict[str, Any]:
        """Simulate working-capital cash runway, payout lags, safe owner draw & supplier terms. Local or HTTP."""
        if isinstance(seed, bool):
            raise ValueError("seed must be an integer")
        if close is not None and not isinstance(close, dict):
            raise ValueError("close must be a dict")

        shop_arg = shop if (close is None or shop != "our shop") else None

        if self.is_local:
            from omni_one.packs.cash_runway import (
                make_demo_runway_scenario,
            )
            from omni_one.packs.cash_runway import (
                simulate_cash_runway as _simulate_cash_runway,
            )

            is_demo_scenario = False
            scenario: dict[str, Any] = {}
            if close is not None:
                close_obj = close
            elif folder is not None:
                close_obj, _ = self._local_close_and_proof(
                    demo=False,
                    folder=folder,
                    seed=seed,
                    shop=shop,
                )
            elif demo:
                scenario = make_demo_runway_scenario(seed=seed, shop=shop)
                close_obj = scenario["close"]
                is_demo_scenario = True
            else:
                raise ValueError("Provide close, folder, or set demo=True.")

            resolved_opening = (
                opening_cash_usd
                if opening_cash_usd is not None
                else (float(scenario["opening_cash_usd"]) if is_demo_scenario else 2500.0)
            )
            resolved_lag = (
                payout_lag_days
                if payout_lag_days is not None
                else (int(scenario["payout_lag_days"]) if is_demo_scenario else 2)
            )
            resolved_bills = (
                fixed_bills
                if fixed_bills is not None
                else (scenario["fixed_bills"] if is_demo_scenario else None)
            )

            return _simulate_cash_runway(
                close_obj,
                opening_cash_usd=resolved_opening,
                horizon_days=horizon_days,
                payout_lag_days=resolved_lag,
                supplier_terms=supplier_terms,
                fixed_bills=resolved_bills,
                tax_reserve=tax_reserve,
                quarterly_tax_day=quarterly_tax_day,
                safety_buffer_usd=safety_buffer_usd,
                shop=shop_arg,
            )

        payload: dict[str, Any] = {
            "demo": demo,
            "seed": seed,
            "horizon_days": horizon_days,
            "supplier_terms": supplier_terms,
            "quarterly_tax_day": quarterly_tax_day,
            "safety_buffer_usd": safety_buffer_usd,
        }
        if shop_arg is not None:
            payload["shop"] = shop_arg
        if close is not None:
            payload["close"] = close
        if folder is not None:
            payload["folder"] = str(folder)
        if opening_cash_usd is not None:
            payload["opening_cash_usd"] = opening_cash_usd
        if payout_lag_days is not None:
            payload["payout_lag_days"] = payout_lag_days
        if fixed_bills is not None:
            payload["fixed_bills"] = fixed_bills
        if tax_reserve is not None:
            payload["tax_reserve"] = tax_reserve
        return self._post("/api/v1/seller/runway", payload)

    def analyze_cohorts(
        self,
        *,
        events: list[dict[str, Any]] | None = None,
        folder: str | Path | None = None,
        demo: bool = True,
        seed: int = 42,
        shop: str = "our shop",
        cac_usd: float = 18.0,
        reference_date: str | None = None,
        cogs_fallback_pct: float = 30.0,
    ) -> dict[str, Any]:
        """Run privacy-safe (zero-PII) customer cohort retention, 6-segment RFM & LTV:CAC analysis. Local or HTTP."""
        if isinstance(seed, bool):
            raise ValueError("seed must be an integer")
        if isinstance(cac_usd, bool) or not math.isfinite(cac_usd) or cac_usd < 0:
            raise ValueError("cac_usd must be a non-negative finite number")
        if (
            isinstance(cogs_fallback_pct, bool)
            or not math.isfinite(cogs_fallback_pct)
            or not (0.0 <= cogs_fallback_pct <= 100.0)
        ):
            raise ValueError("cogs_fallback_pct must be between 0 and 100")
        if reference_date is not None and not isinstance(reference_date, str):
            raise ValueError("reference_date must be an ISO date string or None")
        if events is not None and (
            not isinstance(events, list) or not all(isinstance(item, dict) for item in events)
        ):
            raise ValueError("events must be a list of event dicts")

        if self.is_local:
            from omni_one.packs.cohort_ltv import (
                analyze_customer_cohorts,
                make_demo_cohort_events,
            )
            from omni_one.packs.seller_os import ingest_seller_folder

            target_events: list[dict[str, Any]]
            if events is not None:
                target_events = events
            elif folder is not None:
                target_events, _ = ingest_seller_folder(Path(str(folder)).expanduser())
            elif demo:
                target_events = make_demo_cohort_events(seed=seed, shop=shop)
            else:
                raise ValueError("Provide events, folder, or set demo=True.")

            return analyze_customer_cohorts(
                target_events,
                cac_usd=cac_usd,
                reference_date=reference_date,
                cogs_fallback_pct=cogs_fallback_pct,
                shop=shop,
            )

        payload: dict[str, Any] = {
            "demo": demo,
            "seed": seed,
            "shop": shop,
            "cac_usd": cac_usd,
            "cogs_fallback_pct": cogs_fallback_pct,
        }
        if events is not None:
            payload["events"] = events
        if folder is not None:
            payload["folder"] = str(folder)
        if reference_date is not None:
            payload["reference_date"] = reference_date
        return self._post("/api/v1/seller/cohorts", payload)

    # ---- v2.7 Tax-Season 1099-K/Schedule C & SKU Pricing Optimizer (Local + HTTP Parity) ----

    def reconcile_tax_season(
        self,
        *,
        closes: list[dict[str, Any]] | None = None,
        close: dict[str, Any] | None = None,
        folder: str | Path | None = None,
        demo: bool = True,
        seed: int = 42,
        shop: str = "our shop",
        form_1099k_gross_usd: float | None = None,
        tax_year: int | None = None,
        sales_tax_passthrough_usd: float | None = None,
        returns_allowances_usd: float | None = None,
        other_deductions: list[dict[str, Any]] | None = None,
        home_office_usd: float | None = None,
        federal_marginal_pct: float | None = None,
        state_tax_pct: float | None = None,
        tax_vault_balance_usd: float | None = None,
        format: str = "json",
    ) -> dict[str, Any] | str:
        """Reconcile IRS Form 1099-K Box 1a to Schedule C (Lines 1-31) & Form 1040-ES vouchers. Local or HTTP."""
        if isinstance(seed, bool):
            raise ValueError("seed must be an integer")
        if closes is not None and (
            not isinstance(closes, list) or not all(isinstance(item, dict) for item in closes)
        ):
            raise ValueError("closes must be a list of close dicts")
        if close is not None and not isinstance(close, dict):
            raise ValueError("close must be a dict")

        fmt = (format or "json").strip().lower()
        if fmt not in {"json", "csv", "markdown", "terminal"}:
            raise ValueError(f"Unsupported tax-season format {fmt!r}. Use json|csv|markdown|terminal.")

        if self.is_local:
            from omni_one.packs.tax_season import (
                make_demo_tax_season_inputs,
                reconcile_1099k_schedule_c,
                render_tax_season_markdown,
                render_tax_season_terminal,
                schedule_c_to_csv,
            )

            is_demo = False
            demo_inputs: dict[str, Any] = {}
            closes_data: list[dict[str, Any]] | dict[str, Any]
            if closes is not None:
                closes_data = closes
            elif close is not None:
                closes_data = close
            elif folder is not None:
                close_obj, _ = self._local_close_and_proof(
                    demo=False,
                    folder=folder,
                    seed=seed,
                    shop=shop,
                )
                closes_data = close_obj
            elif demo:
                demo_inputs = make_demo_tax_season_inputs(seed=seed, shop=shop)
                closes_data = demo_inputs["closes"]
                is_demo = True
            else:
                raise ValueError("Provide closes, close, folder, or set demo=True.")

            res = reconcile_1099k_schedule_c(
                closes_data,
                form_1099k_gross_usd=(
                    form_1099k_gross_usd
                    if form_1099k_gross_usd is not None
                    else (demo_inputs["form_1099k_gross_usd"] if is_demo else None)
                ),
                tax_year=(
                    tax_year
                    if tax_year is not None
                    else (int(demo_inputs["tax_year"]) if is_demo else 2026)
                ),
                sales_tax_passthrough_usd=(
                    sales_tax_passthrough_usd
                    if sales_tax_passthrough_usd is not None
                    else (float(demo_inputs["sales_tax_passthrough_usd"]) if is_demo else 0.0)
                ),
                returns_allowances_usd=(
                    returns_allowances_usd
                    if returns_allowances_usd is not None
                    else (float(demo_inputs["returns_allowances_usd"]) if is_demo else 0.0)
                ),
                other_deductions=(
                    other_deductions
                    if other_deductions is not None
                    else (demo_inputs["other_deductions"] if is_demo else None)
                ),
                home_office_usd=(
                    home_office_usd
                    if home_office_usd is not None
                    else (float(demo_inputs["home_office_usd"]) if is_demo else 0.0)
                ),
                federal_marginal_pct=(
                    federal_marginal_pct
                    if federal_marginal_pct is not None
                    else (float(demo_inputs["federal_marginal_pct"]) if is_demo else 22.0)
                ),
                state_tax_pct=(
                    state_tax_pct
                    if state_tax_pct is not None
                    else (float(demo_inputs["state_tax_pct"]) if is_demo else 5.0)
                ),
                tax_vault_balance_usd=(
                    tax_vault_balance_usd
                    if tax_vault_balance_usd is not None
                    else (float(demo_inputs["tax_vault_balance_usd"]) if is_demo else 0.0)
                ),
                shop=shop,
            )
            if fmt == "csv":
                return schedule_c_to_csv(res)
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

        payload: dict[str, Any] = {
            "demo": demo,
            "seed": seed,
            "shop": shop,
            "format": fmt,
        }
        if closes is not None:
            payload["closes"] = closes
        if close is not None:
            payload["close"] = close
        if folder is not None:
            payload["folder"] = str(folder)
        if form_1099k_gross_usd is not None:
            payload["form_1099k_gross_usd"] = form_1099k_gross_usd
        if tax_year is not None:
            payload["tax_year"] = tax_year
        if sales_tax_passthrough_usd is not None:
            payload["sales_tax_passthrough_usd"] = sales_tax_passthrough_usd
        if returns_allowances_usd is not None:
            payload["returns_allowances_usd"] = returns_allowances_usd
        if other_deductions is not None:
            payload["other_deductions"] = other_deductions
        if home_office_usd is not None:
            payload["home_office_usd"] = home_office_usd
        if federal_marginal_pct is not None:
            payload["federal_marginal_pct"] = federal_marginal_pct
        if state_tax_pct is not None:
            payload["state_tax_pct"] = state_tax_pct
        if tax_vault_balance_usd is not None:
            payload["tax_vault_balance_usd"] = tax_vault_balance_usd

        if fmt == "csv":
            return self._post_text("/api/v1/seller/tax-season", payload)
        return self._post("/api/v1/seller/tax-season", payload)

    def optimize_pricing(
        self,
        *,
        close: dict[str, Any] | None = None,
        folder: str | Path | None = None,
        demo: bool = True,
        seed: int = 42,
        shop: str = "our shop",
        target_margin_pct: float = 55.0,
        min_margin_floor_pct: float = 25.0,
        default_elasticity: float = -1.35,
        elasticity_by_sku: dict[str, float] | None = None,
        max_price_increase_pct: float = 20.0,
        max_price_cut_pct: float = 15.0,
        fixed_tx_fee_usd: float = 0.30,
        bundle_2pack_discount_pct: float = 8.0,
        bundle_3pack_discount_pct: float = 12.0,
        format: str = "json",
    ) -> dict[str, Any]:
        """Run exact-Decimal SKU pricing & shipping-amortized 2-pack/3-pack bundle optimization. Local or HTTP."""
        if isinstance(seed, bool):
            raise ValueError("seed must be an integer")
        if close is not None and not isinstance(close, dict):
            raise ValueError("close must be a dict")

        fmt = (format or "json").strip().lower()
        if fmt not in {"json", "markdown", "terminal"}:
            raise ValueError(f"Unsupported pricing format {fmt!r}. Use json|markdown|terminal.")

        shop_arg = shop if (close is None or shop != "our shop") else None

        if self.is_local:
            from omni_one.packs.pricing_optimizer import (
                optimize_sku_pricing,
                render_pricing_markdown,
                render_pricing_terminal,
            )

            if close is not None:
                close_obj = close
            elif folder is not None:
                close_obj, _ = self._local_close_and_proof(
                    demo=False,
                    folder=folder,
                    seed=seed,
                    shop=shop,
                )
            elif demo:
                close_obj, _ = self._local_close_and_proof(
                    demo=True,
                    seed=seed,
                    shop=shop,
                )
            else:
                raise ValueError("Provide close, folder, or set demo=True.")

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
                shop=shop_arg,
            )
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

        payload: dict[str, Any] = {
            "demo": demo,
            "seed": seed,
            "target_margin_pct": target_margin_pct,
            "min_margin_floor_pct": min_margin_floor_pct,
            "default_elasticity": default_elasticity,
            "max_price_increase_pct": max_price_increase_pct,
            "max_price_cut_pct": max_price_cut_pct,
            "fixed_tx_fee_usd": fixed_tx_fee_usd,
            "bundle_2pack_discount_pct": bundle_2pack_discount_pct,
            "bundle_3pack_discount_pct": bundle_3pack_discount_pct,
            "format": fmt,
        }
        if shop_arg is not None:
            payload["shop"] = shop_arg
        if close is not None:
            payload["close"] = close
        if folder is not None:
            payload["folder"] = str(folder)
        if elasticity_by_sku is not None:
            payload["elasticity_by_sku"] = elasticity_by_sku
        return self._post("/api/v1/seller/pricing", payload)

    # ---- v2.8 Landed-Cost & Dead-Stock Liquidation Engines (Local + HTTP Parity) ----

    def compute_landed_costs(
        self,
        *,
        items: list[dict[str, Any]] | None = None,
        demo: bool = True,
        seed: int = 42,
        shop: str = "our shop",
        freight_usd: float | None = None,
        insurance_usd: float | None = None,
        brokerage_usd: float | None = None,
        packaging_usd: float | None = None,
        receiving_3pl_usd: float | None = None,
        allocation_basis: str = "value",
        tariff_shock_pcts: tuple[float, ...] | list[float] | None = None,
        target_margin_pct: float = 50.0,
        fee_rate_pct: float = 8.5,
        shipment_id: str | None = None,
        format: str = "json",
    ) -> dict[str, Any]:
        """Compute penny-exact landed costs, margin illusion (bps), tariff stress tests & cost_catalog_patch. Local or HTTP."""
        if isinstance(seed, bool):
            raise ValueError("seed must be an integer")
        if items is not None and (
            not isinstance(items, list) or not all(isinstance(it, dict) for it in items)
        ):
            raise ValueError("items must be a list of item dicts")

        fmt = (format or "json").strip().lower()
        if fmt not in {"json", "markdown", "terminal"}:
            raise ValueError(f"Unsupported landed-cost format {fmt!r}. Use json|markdown|terminal.")

        if self.is_local:
            from omni_one.packs.landed_cost import (
                compute_landed_costs as _compute_landed_costs,
            )
            from omni_one.packs.landed_cost import (
                make_demo_landed_shipment,
                render_landed_cost_markdown,
                render_landed_cost_terminal,
            )

            is_demo = False
            demo_inputs: dict[str, Any] = {}
            target_items: list[dict[str, Any]]
            if items is not None:
                target_items = items
            elif demo:
                demo_inputs = make_demo_landed_shipment(seed=seed, shop=shop)
                target_items = demo_inputs["items"]
                is_demo = True
            else:
                raise ValueError("Provide items or set demo=True.")

            resolved_shipment_id = (
                str(shipment_id)
                if shipment_id is not None and str(shipment_id).strip()
                else (str(demo_inputs["shipment_id"]) if is_demo else "SHIP-001")
            )
            res = _compute_landed_costs(
                target_items,
                freight_usd=(
                    freight_usd
                    if freight_usd is not None
                    else (float(demo_inputs["freight_usd"]) if is_demo else 0.0)
                ),
                insurance_usd=(
                    insurance_usd
                    if insurance_usd is not None
                    else (float(demo_inputs["insurance_usd"]) if is_demo else 0.0)
                ),
                brokerage_usd=(
                    brokerage_usd
                    if brokerage_usd is not None
                    else (float(demo_inputs["brokerage_usd"]) if is_demo else 0.0)
                ),
                packaging_usd=(
                    packaging_usd
                    if packaging_usd is not None
                    else (float(demo_inputs["packaging_usd"]) if is_demo else 0.0)
                ),
                receiving_3pl_usd=(
                    receiving_3pl_usd
                    if receiving_3pl_usd is not None
                    else (float(demo_inputs["receiving_3pl_usd"]) if is_demo else 0.0)
                ),
                allocation_basis=allocation_basis,
                tariff_shock_pcts=(
                    tariff_shock_pcts
                    if tariff_shock_pcts is not None
                    else (demo_inputs["tariff_shock_pcts"] if is_demo else (0.0, 10.0, 25.0, 50.0))
                ),
                target_margin_pct=target_margin_pct,
                fee_rate_pct=fee_rate_pct,
                shipment_id=resolved_shipment_id,
                shop=shop,
            )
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

        payload: dict[str, Any] = {
            "demo": demo,
            "seed": seed,
            "shop": shop,
            "allocation_basis": allocation_basis,
            "target_margin_pct": target_margin_pct,
            "fee_rate_pct": fee_rate_pct,
            "format": fmt,
        }
        if items is not None:
            payload["items"] = items
        if freight_usd is not None:
            payload["freight_usd"] = freight_usd
        if insurance_usd is not None:
            payload["insurance_usd"] = insurance_usd
        if brokerage_usd is not None:
            payload["brokerage_usd"] = brokerage_usd
        if packaging_usd is not None:
            payload["packaging_usd"] = packaging_usd
        if receiving_3pl_usd is not None:
            payload["receiving_3pl_usd"] = receiving_3pl_usd
        if tariff_shock_pcts is not None:
            payload["tariff_shock_pcts"] = list(tariff_shock_pcts)
        if shipment_id is not None:
            payload["shipment_id"] = shipment_id
        return self._post("/api/v1/seller/landed-cost", payload)

    def analyze_dead_stock(
        self,
        *,
        inventory_items: list[dict[str, Any]] | None = None,
        items: list[dict[str, Any]] | None = None,
        close: dict[str, Any] | None = None,
        folder: str | Path | None = None,
        demo: bool = True,
        seed: int = 42,
        shop: str = "our shop",
        monthly_carrying_cost_pct: float = 2.0,
        fee_rate_pct: float = 8.5,
        shipping_per_unit_usd: float = 4.50,
        holding_horizon_months: int = 6,
        markdown_tiers_pct: tuple[float, ...] | list[float] = (0.0, 15.0, 25.0, 40.0, 60.0),
        format: str = "json",
    ) -> dict[str, Any]:
        """Analyze inventory dead-stock aging, carrying bleed, GMROI & 5-tier markdown liquidation ladder. Local or HTTP."""
        if isinstance(seed, bool):
            raise ValueError("seed must be an integer")
        supplied_items = inventory_items if inventory_items is not None else items
        if supplied_items is not None and (
            not isinstance(supplied_items, list)
            or not all(isinstance(it, dict) for it in supplied_items)
        ):
            raise ValueError("inventory_items must be a list of inventory item dicts")
        if close is not None and not isinstance(close, dict):
            raise ValueError("close must be a dict")

        fmt = (format or "json").strip().lower()
        if fmt not in {"json", "markdown", "terminal"}:
            raise ValueError(f"Unsupported dead-stock format {fmt!r}. Use json|markdown|terminal.")

        if self.is_local:
            from omni_one.packs.dead_stock import (
                analyze_dead_stock as _analyze_dead_stock,
            )
            from omni_one.packs.dead_stock import (
                make_demo_dead_stock_items,
                render_dead_stock_markdown,
                render_dead_stock_terminal,
            )

            data: list[dict[str, Any]] | dict[str, Any]
            if supplied_items is not None:
                data = supplied_items
            elif close is not None:
                data = close
            elif folder is not None:
                close_obj, _ = self._local_close_and_proof(
                    demo=False,
                    folder=folder,
                    seed=seed,
                    shop=shop,
                )
                data = close_obj
            elif demo:
                data = make_demo_dead_stock_items(seed=seed, shop=shop)
            else:
                raise ValueError("Provide inventory_items, items, close, folder, or set demo=True.")

            res = _analyze_dead_stock(
                data,
                monthly_carrying_cost_pct=monthly_carrying_cost_pct,
                fee_rate_pct=fee_rate_pct,
                shipping_per_unit_usd=shipping_per_unit_usd,
                holding_horizon_months=holding_horizon_months,
                markdown_tiers_pct=markdown_tiers_pct,
                shop=shop,
            )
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

        payload: dict[str, Any] = {
            "demo": demo,
            "seed": seed,
            "shop": shop,
            "monthly_carrying_cost_pct": monthly_carrying_cost_pct,
            "fee_rate_pct": fee_rate_pct,
            "shipping_per_unit_usd": shipping_per_unit_usd,
            "holding_horizon_months": holding_horizon_months,
            "markdown_tiers_pct": list(markdown_tiers_pct),
            "format": fmt,
        }
        if inventory_items is not None:
            payload["inventory_items"] = inventory_items
        elif items is not None:
            payload["items"] = items
        if close is not None:
            payload["close"] = close
        if folder is not None:
            payload["folder"] = str(folder)
        return self._post("/api/v1/seller/dead-stock", payload)

    # ---- v3.0 Ad-Spend POAS Stop-Loss Reallocator & Autonomous CFO Orchestrator (Local + HTTP Parity) ----

    def analyze_ad_roas(
        self,
        *,
        campaigns: list[dict[str, Any]] | None = None,
        contribution_margin_pct: float | None = None,
        close: dict[str, Any] | None = None,
        folder: str | Path | None = None,
        demo: bool = True,
        seed: int = 42,
        shop: str = "our shop",
        target_profit_margin_pct: float = 15.0,
        period_days: int = 7,
        format: str = "json",
    ) -> dict[str, Any]:
        """Analyze multi-channel ad-spend POAS, break-even ROAS & zero-sum Hamilton reallocation. Local or HTTP."""
        if isinstance(seed, bool):
            raise ValueError("seed must be an integer")
        if campaigns is not None and (
            not isinstance(campaigns, list) or not all(isinstance(it, dict) for it in campaigns)
        ):
            raise ValueError("campaigns must be a list of campaign dicts")
        if close is not None and not isinstance(close, dict):
            raise ValueError("close must be a dict")

        fmt = (format or "json").strip().lower()
        if fmt not in {"json", "markdown", "terminal"}:
            raise ValueError(f"Unsupported ad-roas format {fmt!r}. Use json|markdown|terminal.")

        if self.is_local:
            from omni_one.packs.ad_roas import (
                analyze_ad_roas as _analyze_ad_roas,
            )
            from omni_one.packs.ad_roas import (
                make_demo_ad_campaigns,
                render_ad_roas_markdown,
                render_ad_roas_terminal,
            )

            target_campaigns: list[dict[str, Any]]
            if campaigns is not None:
                target_campaigns = campaigns
            elif demo:
                target_campaigns = make_demo_ad_campaigns(seed=seed, shop=shop)
            else:
                raise ValueError("Provide campaigns or set demo=True.")

            close_obj: dict[str, Any] | None = None
            if close is not None:
                close_obj = close
            elif folder is not None:
                close_obj, _ = self._local_close_and_proof(
                    demo=False,
                    folder=folder,
                    seed=seed,
                    shop=shop,
                )

            res = _analyze_ad_roas(
                target_campaigns,
                contribution_margin_pct=contribution_margin_pct,
                close=close_obj,
                target_profit_margin_pct=target_profit_margin_pct,
                period_days=period_days,
                shop=shop,
            )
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

        payload: dict[str, Any] = {
            "demo": demo,
            "seed": seed,
            "shop": shop,
            "target_profit_margin_pct": target_profit_margin_pct,
            "period_days": period_days,
            "format": fmt,
        }
        if campaigns is not None:
            payload["campaigns"] = campaigns
        if contribution_margin_pct is not None:
            payload["contribution_margin_pct"] = contribution_margin_pct
        if close is not None:
            payload["close"] = close
        if folder is not None:
            payload["folder"] = str(folder)
        return self._post("/api/v1/seller/ad-roas", payload)

    def cfo_brief(
        self,
        *,
        close: dict[str, Any] | None = None,
        proof: dict[str, Any] | None = None,
        folder: str | Path | None = None,
        demo: bool = True,
        seed: int = 42,
        shop: str = "our shop",
        opening_cash_usd: float = 850.0,
        income_tax_rate_pct: float = 25.0,
        include_html: bool = False,
        verify: bool = False,
        format: str = "json",
    ) -> dict[str, Any] | str:
        """Orchestrate 10 deterministic engines into a Merkle-sealed Autonomous CFO Decision Brief. Local or HTTP."""
        if isinstance(seed, bool):
            raise ValueError("seed must be an integer")
        if close is not None and not isinstance(close, dict):
            raise ValueError("close must be a dict")
        if proof is not None and not isinstance(proof, dict):
            raise ValueError("proof must be a dict")

        fmt = (format or "json").strip().lower()
        if fmt not in {"json", "html", "markdown", "terminal"}:
            raise ValueError(f"Unsupported cfo format {fmt!r}. Use json|html|markdown|terminal.")

        if self.is_local:
            from omni_one.packs.cfo_orchestrator import (
                build_cfo_brief,
                render_cfo_brief_html,
                render_cfo_brief_markdown,
                render_cfo_brief_terminal,
                verify_cfo_brief,
            )

            close_obj: dict[str, Any] | None = None
            proof_obj: dict[str, Any] | None = proof
            use_demo = demo

            if close is not None:
                close_obj = close
                use_demo = False
            elif folder is not None:
                close_obj, loaded_proof = self._local_close_and_proof(
                    demo=False,
                    folder=folder,
                    seed=seed,
                    shop=shop,
                )
                if proof_obj is None:
                    proof_obj = loaded_proof
                use_demo = False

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
            if verify:
                res = dict(res)
                res["verification"] = verify_cfo_brief(res)

            if fmt == "html":
                return str(res.get("html_brief") or render_cfo_brief_html(res))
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

        payload: dict[str, Any] = {
            "demo": demo,
            "seed": seed,
            "shop": shop,
            "opening_cash_usd": opening_cash_usd,
            "income_tax_rate_pct": income_tax_rate_pct,
            "include_html": include_html,
            "verify": verify,
            "format": fmt,
        }
        if close is not None:
            payload["close"] = close
        if proof is not None:
            payload["proof"] = proof
        if folder is not None:
            payload["folder"] = str(folder)

        if fmt == "html":
            return self._post_text("/api/v1/seller/cfo", payload)
        return self._post("/api/v1/seller/cfo", payload)

    # ---- v3.1 Subscription Recurring Revenue & US 51-Jurisdiction Economic Nexus (Local + HTTP Parity) ----

    def analyze_subscriptions(
        self,
        *,
        records: list[dict[str, Any]] | dict[str, Any] | None = None,
        demo: bool = True,
        seed: int = 42,
        gross_margin_pct: float = 65.0,
        period_label: str = "2026-11",
        shop: str = "our shop",
        format: str = "json",
    ) -> dict[str, Any]:
        """Analyze recurring-revenue MRR/ARR waterfall, NRR/GRR, Quick Ratio, LTV & dunning recovery. Local or HTTP."""
        if isinstance(seed, bool):
            raise ValueError("seed must be an integer")
        if records is not None:
            if isinstance(records, list):
                if not all(isinstance(it, dict) for it in records):
                    raise ValueError("records must be a list of subscription dicts")
            elif not isinstance(records, dict):
                raise ValueError("records must be a list of subscription dicts or a wrapper dict")

        fmt = (format or "json").strip().lower()
        if fmt not in {"json", "markdown", "terminal"}:
            raise ValueError(
                f"Unsupported subscriptions format {fmt!r}. Use json|markdown|terminal."
            )

        if self.is_local:
            from omni_one.packs.subscription_metrics import (
                analyze_subscriptions as _analyze_subscriptions,
            )
            from omni_one.packs.subscription_metrics import (
                make_demo_subscription_ledger,
                render_subscriptions_markdown,
                render_subscriptions_terminal,
            )

            target_records: list[dict[str, Any]] | dict[str, Any]
            if records is not None:
                target_records = records
            elif demo:
                target_records = make_demo_subscription_ledger(seed=seed, shop=shop)
            else:
                raise ValueError("Provide records or set demo=True.")

            res = _analyze_subscriptions(
                target_records,
                gross_margin_pct=gross_margin_pct,
                period_label=period_label,
                shop=shop,
            )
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

        payload: dict[str, Any] = {
            "demo": demo,
            "seed": seed,
            "gross_margin_pct": gross_margin_pct,
            "period_label": period_label,
            "shop": shop,
            "format": fmt,
        }
        if records is not None:
            payload["records"] = records
        return self._post("/api/v1/seller/subscriptions", payload)

    def audit_nexus(
        self,
        *,
        orders: list[dict[str, Any]] | dict[str, Any] | None = None,
        demo: bool = True,
        seed: int = 42,
        registered_states: list[str] | None = None,
        approaching_pct: float = 80.0,
        shop: str = "our shop",
        format: str = "json",
    ) -> dict[str, Any]:
        """Audit trailing-12-month US multi-state orders across all 51 jurisdictions for Wayfair economic nexus. Local or HTTP."""
        if isinstance(seed, bool):
            raise ValueError("seed must be an integer")
        if orders is not None:
            if isinstance(orders, list):
                if not all(isinstance(it, dict) for it in orders):
                    raise ValueError("orders must be a list of order dicts")
            elif not isinstance(orders, dict):
                raise ValueError("orders must be a list of order dicts or a wrapper dict")

        fmt = (format or "json").strip().lower()
        if fmt not in {"json", "markdown", "terminal"}:
            raise ValueError(f"Unsupported nexus format {fmt!r}. Use json|markdown|terminal.")

        if self.is_local:
            from omni_one.packs.nexus_monitor import (
                audit_economic_nexus,
                make_demo_nexus_orders,
                render_nexus_markdown,
                render_nexus_terminal,
            )

            target_orders: list[dict[str, Any]] | dict[str, Any]
            if orders is not None:
                target_orders = orders
            elif demo:
                target_orders = make_demo_nexus_orders(seed=seed, shop=shop)
            else:
                raise ValueError("Provide orders or set demo=True.")

            res = audit_economic_nexus(
                target_orders,
                registered_states=registered_states,
                approaching_pct=approaching_pct,
                shop=shop,
            )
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

        payload: dict[str, Any] = {
            "demo": demo,
            "seed": seed,
            "approaching_pct": approaching_pct,
            "shop": shop,
            "format": fmt,
        }
        if orders is not None:
            payload["orders"] = orders
        if registered_states is not None:
            payload["registered_states"] = list(registered_states)
        return self._post("/api/v1/seller/nexus", payload)

    # ---- v3.2 Multi-Processor Payout Reconciliation & Chargeback VAMP/ECP Shield (Local + HTTP Parity) ----

    def reconcile_payouts(
        self,
        *,
        batches: list[dict[str, Any]] | dict[str, Any] | None = None,
        bank_deposits: list[dict[str, Any]] | None = None,
        demo: bool = True,
        seed: int = 42,
        shop: str = "our shop",
        format: str = "json",
    ) -> dict[str, Any]:
        """Reconcile multi-processor settlement batches against bank deposits to the exact penny. Local or HTTP."""
        if isinstance(seed, bool):
            raise ValueError("seed must be an integer")
        if batches is not None:
            if isinstance(batches, list):
                if not all(isinstance(it, dict) for it in batches):
                    raise ValueError("batches must be a list of settlement dicts")
            elif not isinstance(batches, dict):
                raise ValueError("batches must be a list of settlement dicts or a wrapper dict")
        if bank_deposits is not None and (
            not isinstance(bank_deposits, list)
            or not all(isinstance(it, dict) for it in bank_deposits)
        ):
            raise ValueError("bank_deposits must be a list of deposit dicts")

        fmt = (format or "json").strip().lower()
        if fmt not in {"json", "markdown", "terminal"}:
            raise ValueError(f"Unsupported payouts format {fmt!r}. Use json|markdown|terminal.")

        if self.is_local:
            from omni_one.packs.payout_reconciler import (
                make_demo_payout_dataset,
                render_payouts_markdown,
                render_payouts_terminal,
            )
            from omni_one.packs.payout_reconciler import (
                reconcile_payouts as _reconcile_payouts,
            )

            target_batches: list[dict[str, Any]] | dict[str, Any]
            target_deposits: list[dict[str, Any]] | None = bank_deposits
            if batches is not None:
                target_batches = batches
            elif bank_deposits is not None:
                target_batches = []
            elif demo:
                target_batches = make_demo_payout_dataset(seed=seed, shop=shop)
                target_deposits = None
            else:
                raise ValueError("Provide batches/bank_deposits or set demo=True.")

            res = _reconcile_payouts(target_batches, target_deposits, shop=shop)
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

        payload: dict[str, Any] = {
            "demo": demo,
            "seed": seed,
            "shop": shop,
            "format": fmt,
        }
        if batches is not None:
            payload["batches"] = batches
        if bank_deposits is not None:
            payload["bank_deposits"] = bank_deposits
        return self._post("/api/v1/seller/payouts", payload)

    def audit_chargebacks(
        self,
        *,
        events: list[dict[str, Any]] | dict[str, Any] | None = None,
        demo: bool = True,
        seed: int = 42,
        dispute_fee_usd: float = 15.0,
        salt: str = "omni-one-v32",
        shop: str = "our shop",
        format: str = "json",
    ) -> dict[str, Any]:
        """Audit chargebacks and returns against Visa VAMP / Mastercard ECP with salted SHA-256 PII redaction. Local or HTTP."""
        if isinstance(seed, bool):
            raise ValueError("seed must be an integer")
        if not isinstance(salt, str):
            raise ValueError("salt must be a string")
        if events is not None:
            if isinstance(events, list):
                if not all(isinstance(it, dict) for it in events):
                    raise ValueError("events must be a list of event dicts")
            elif not isinstance(events, dict):
                raise ValueError("events must be a list of event dicts or a wrapper dict")

        fmt = (format or "json").strip().lower()
        if fmt not in {"json", "markdown", "terminal"}:
            raise ValueError(
                f"Unsupported chargebacks format {fmt!r}. Use json|markdown|terminal."
            )

        if self.is_local:
            from omni_one.packs.chargeback_shield import (
                audit_chargeback_shield,
                make_demo_chargeback_events,
                render_chargeback_markdown,
                render_chargeback_terminal,
            )

            target_events: list[dict[str, Any]] | dict[str, Any]
            if events is not None:
                target_events = events
            elif demo:
                target_events = make_demo_chargeback_events(seed=seed, shop=shop)
            else:
                raise ValueError("Provide events or set demo=True.")

            res = audit_chargeback_shield(
                target_events,
                dispute_fee_usd=dispute_fee_usd,
                salt=salt,
                shop=shop,
            )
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

        payload: dict[str, Any] = {
            "demo": demo,
            "seed": seed,
            "dispute_fee_usd": dispute_fee_usd,
            "salt": salt,
            "shop": shop,
            "format": fmt,
        }
        if events is not None:
            payload["events"] = events
        return self._post("/api/v1/seller/chargebacks", payload)

    # ---- v3.3 GAAP 3-Statement Financial Package & Multi-Warehouse Rebalancer (Local + HTTP Parity) ----

    def build_financial_statements(
        self,
        *,
        period_data: dict[str, Any] | None = None,
        demo: bool = True,
        seed: int = 42,
        include_html: bool = False,
        shop: str = "our shop",
        format: str = "json",
    ) -> dict[str, Any] | str:
        """Build a 4-way exact-cent reconciled GAAP 3-statement financial package. Local or HTTP."""
        if isinstance(seed, bool):
            raise ValueError("seed must be an integer")
        if period_data is not None and not isinstance(period_data, dict):
            raise ValueError("period_data must be a dict")

        fmt = (format or "json").strip().lower()
        if fmt not in {"json", "html", "markdown", "terminal"}:
            raise ValueError(
                f"Unsupported statements format {fmt!r}. Use json|html|markdown|terminal."
            )

        shop_arg = shop if (period_data is None or shop != "our shop") else None

        if self.is_local:
            from omni_one.packs.financial_statements import (
                build_financial_statements as _build_financial_statements,
            )
            from omni_one.packs.financial_statements import (
                make_demo_financial_period,
                render_financial_statements_html,
                render_financial_statements_markdown,
                render_financial_statements_terminal,
            )

            target_period: dict[str, Any]
            if period_data is not None:
                target_period = period_data
            elif demo:
                target_period = make_demo_financial_period(seed=seed, shop=shop)
            else:
                raise ValueError("Provide period_data or set demo=True.")

            res = _build_financial_statements(
                target_period,
                include_html=include_html,
                shop=shop_arg,
            )
            if fmt == "html":
                return str(res.get("html_report") or render_financial_statements_html(res))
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

        payload: dict[str, Any] = {
            "demo": demo,
            "seed": seed,
            "include_html": include_html,
            "format": fmt,
        }
        if shop_arg is not None:
            payload["shop"] = shop_arg
        if period_data is not None:
            payload["period_data"] = period_data
        if fmt == "html":
            return self._post_text("/api/v1/seller/statements", payload)
        return self._post("/api/v1/seller/statements", payload)

    def plan_warehouse_rebalance(
        self,
        *,
        network_data: dict[str, Any] | list[dict[str, Any]] | None = None,
        nodes: list[dict[str, Any]] | None = None,
        lanes: list[dict[str, Any]] | None = None,
        demo: bool = True,
        seed: int = 42,
        service_level: float = 0.95,
        target_cover_days: int = 30,
        min_donor_cover_days: int = 35,
        default_lane_cost_usd: float = 2.50,
        shop: str = "our shop",
        format: str = "json",
    ) -> dict[str, Any]:
        """Compute statistical safety stock, ROP, and ROI-positive inter-warehouse transfers. Local or HTTP."""
        if isinstance(seed, bool):
            raise ValueError("seed must be an integer")
        if network_data is not None:
            if isinstance(network_data, list):
                if not all(isinstance(it, dict) for it in network_data):
                    raise ValueError("network_data list must contain node-SKU dicts")
            elif not isinstance(network_data, dict):
                raise ValueError("network_data must be a dict or a list of node-SKU dicts")
        if nodes is not None and (
            not isinstance(nodes, list) or not all(isinstance(it, dict) for it in nodes)
        ):
            raise ValueError("nodes must be a list of node-SKU dicts")
        if lanes is not None and (
            not isinstance(lanes, list) or not all(isinstance(it, dict) for it in lanes)
        ):
            raise ValueError("lanes must be a list of lane dicts")

        fmt = (format or "json").strip().lower()
        if fmt not in {"json", "markdown", "terminal"}:
            raise ValueError(
                f"Unsupported rebalance format {fmt!r}. Use json|markdown|terminal."
            )

        if self.is_local:
            from omni_one.packs.warehouse_rebalancer import (
                make_demo_warehouse_network,
                render_rebalance_markdown,
                render_rebalance_terminal,
            )
            from omni_one.packs.warehouse_rebalancer import (
                plan_warehouse_rebalance as _plan_warehouse_rebalance,
            )

            target_network: dict[str, Any] | list[dict[str, Any]]
            if network_data is not None:
                if isinstance(network_data, list):
                    target_network = (
                        {"nodes": network_data, "lanes": lanes}
                        if lanes is not None
                        else network_data
                    )
                elif lanes is not None and "lanes" not in network_data:
                    target_network = {**network_data, "lanes": lanes}
                else:
                    target_network = network_data
            elif nodes is not None:
                target_network = {"nodes": nodes, "lanes": lanes or []}
            elif demo:
                target_network = make_demo_warehouse_network(seed=seed, shop=shop)
            else:
                raise ValueError("Provide network_data, nodes, or set demo=True.")

            res = _plan_warehouse_rebalance(
                target_network,
                service_level=service_level,
                target_cover_days=target_cover_days,
                min_donor_cover_days=min_donor_cover_days,
                default_lane_cost_usd=default_lane_cost_usd,
                shop=shop,
            )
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

        payload: dict[str, Any] = {
            "demo": demo,
            "seed": seed,
            "service_level": service_level,
            "target_cover_days": target_cover_days,
            "min_donor_cover_days": min_donor_cover_days,
            "default_lane_cost_usd": default_lane_cost_usd,
            "shop": shop,
            "format": fmt,
        }
        if network_data is not None:
            payload["network_data"] = network_data
        if nodes is not None:
            payload["nodes"] = nodes
        if lanes is not None:
            payload["lanes"] = lanes
        return self._post("/api/v1/seller/rebalance", payload)

    # ---- v3.4 B2B Wholesale AR Aging & Promo Margin Auditor (Local + HTTP Parity) ----

    def audit_ar_aging(
        self,
        *,
        ledger_data: dict[str, Any] | list[dict[str, Any]] | None = None,
        invoices: list[dict[str, Any]] | None = None,
        accounts: list[dict[str, Any]] | None = None,
        demo: bool = True,
        seed: int = 42,
        as_of_date: str | None = None,
        period_credit_sales_usd: float | None = None,
        period_days: int = 30,
        shop: str = "our shop",
        format: str = "json",
    ) -> dict[str, Any]:
        """Audit B2B wholesale AR aging, DSO, ASC 326 CECL allowance & automated credit holds. Local or HTTP."""
        if isinstance(seed, bool):
            raise ValueError("seed must be an integer")
        if ledger_data is not None:
            if isinstance(ledger_data, list):
                if not all(isinstance(it, dict) for it in ledger_data):
                    raise ValueError("ledger_data list must contain invoice dicts")
            elif not isinstance(ledger_data, dict):
                raise ValueError("ledger_data must be a dict or a list of invoice dicts")
        if invoices is not None and (
            not isinstance(invoices, list) or not all(isinstance(it, dict) for it in invoices)
        ):
            raise ValueError("invoices must be a list of invoice dicts")
        if accounts is not None and (
            not isinstance(accounts, list) or not all(isinstance(it, dict) for it in accounts)
        ):
            raise ValueError("accounts must be a list of account dicts")

        fmt = (format or "json").strip().lower()
        if fmt not in {"json", "markdown", "terminal"}:
            raise ValueError(
                f"Unsupported ar-aging format {fmt!r}. Use json|markdown|terminal."
            )

        if self.is_local:
            from omni_one.packs.ar_aging import (
                audit_ar_aging as _audit_ar_aging,
            )
            from omni_one.packs.ar_aging import (
                make_demo_ar_ledger,
                render_ar_aging_markdown,
                render_ar_aging_terminal,
            )

            target_ledger: dict[str, Any] | list[dict[str, Any]]
            if ledger_data is not None:
                if isinstance(ledger_data, list):
                    target_ledger = (
                        {"invoices": ledger_data, "accounts": accounts}
                        if accounts is not None
                        else ledger_data
                    )
                elif accounts is not None and "accounts" not in ledger_data:
                    target_ledger = {**ledger_data, "accounts": accounts}
                else:
                    target_ledger = ledger_data
            elif invoices is not None:
                target_ledger = {"invoices": invoices, "accounts": accounts or []}
            elif accounts is not None:
                target_ledger = {"invoices": [], "accounts": accounts}
            elif demo:
                target_ledger = make_demo_ar_ledger(seed=seed, shop=shop)
            else:
                raise ValueError("Provide ledger_data, invoices, or set demo=True.")

            res = _audit_ar_aging(
                target_ledger,
                as_of_date=as_of_date,
                period_credit_sales_usd=period_credit_sales_usd,
                period_days=period_days,
                shop=shop,
            )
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

        payload: dict[str, Any] = {
            "demo": demo,
            "seed": seed,
            "period_days": period_days,
            "shop": shop,
            "format": fmt,
        }
        if ledger_data is not None:
            payload["ledger_data"] = ledger_data
        if invoices is not None:
            payload["invoices"] = invoices
        if accounts is not None:
            payload["accounts"] = accounts
        if as_of_date is not None:
            payload["as_of_date"] = as_of_date
        if period_credit_sales_usd is not None:
            payload["period_credit_sales_usd"] = period_credit_sales_usd
        return self._post("/api/v1/seller/ar-aging", payload)

    def audit_promo_margins(
        self,
        *,
        orders: list[dict[str, Any]] | dict[str, Any] | None = None,
        demo: bool = True,
        seed: int = 42,
        max_discount_cap_pct: float = 25.0,
        min_margin_floor_pct: float = 15.0,
        leak_usage_threshold: int = 5,
        period_days: int = 7,
        shop: str = "our shop",
        format: str = "json",
    ) -> dict[str, Any]:
        """Audit promo codes, leaked coupons & discount-stacking margin erosion with 0c conservation. Local or HTTP."""
        if isinstance(seed, bool):
            raise ValueError("seed must be an integer")
        if orders is not None:
            if isinstance(orders, list):
                if not all(isinstance(it, dict) for it in orders):
                    raise ValueError("orders must be a list of order dicts")
            elif not isinstance(orders, dict):
                raise ValueError("orders must be a list of order dicts or a wrapper dict")

        fmt = (format or "json").strip().lower()
        if fmt not in {"json", "markdown", "terminal"}:
            raise ValueError(
                f"Unsupported promo-audit format {fmt!r}. Use json|markdown|terminal."
            )

        if self.is_local:
            from omni_one.packs.promo_auditor import (
                audit_promo_margins as _audit_promo_margins,
            )
            from omni_one.packs.promo_auditor import (
                make_demo_promo_orders,
                render_promo_markdown,
                render_promo_terminal,
            )

            target_orders: list[dict[str, Any]] | dict[str, Any]
            if orders is not None:
                target_orders = orders
            elif demo:
                target_orders = make_demo_promo_orders(seed=seed, shop=shop)
            else:
                raise ValueError("Provide orders or set demo=True.")

            res = _audit_promo_margins(
                target_orders,
                max_discount_cap_pct=max_discount_cap_pct,
                min_margin_floor_pct=min_margin_floor_pct,
                leak_usage_threshold=leak_usage_threshold,
                period_days=period_days,
                shop=shop,
            )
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

        payload: dict[str, Any] = {
            "demo": demo,
            "seed": seed,
            "max_discount_cap_pct": max_discount_cap_pct,
            "min_margin_floor_pct": min_margin_floor_pct,
            "leak_usage_threshold": leak_usage_threshold,
            "period_days": period_days,
            "shop": shop,
            "format": fmt,
        }
        if orders is not None:
            payload["orders"] = orders
        return self._post("/api/v1/seller/promo-audit", payload)

    # ---- v3.5 FP&A Budget Variance & Supplier OTIF Scorecard (Local + HTTP Parity) ----

    def analyze_budget_variance(
        self,
        *,
        plan_data: dict[str, Any] | None = None,
        lines: list[dict[str, Any]] | None = None,
        sku_pv: list[dict[str, Any]] | None = None,
        demo: bool = True,
        seed: int = 42,
        material_threshold_pct: float = 5.0,
        shop: str = "our shop",
        format: str = "json",
    ) -> dict[str, Any]:
        """Analyze FP&A operating Budget-vs-Actuals, SKU Price/Volume & FY reforecast with 0c conservation. Local or HTTP."""
        if isinstance(seed, bool):
            raise ValueError("seed must be an integer")
        if plan_data is not None and not isinstance(plan_data, dict):
            raise ValueError("plan_data must be a dict")
        if lines is not None and (
            not isinstance(lines, list) or not all(isinstance(it, dict) for it in lines)
        ):
            raise ValueError("lines must be a list of P&L budget line dicts")
        if sku_pv is not None and (
            not isinstance(sku_pv, list) or not all(isinstance(it, dict) for it in sku_pv)
        ):
            raise ValueError("sku_pv must be a list of SKU price/volume dicts")

        fmt = (format or "json").strip().lower()
        if fmt not in {"json", "markdown", "terminal"}:
            raise ValueError(
                f"Unsupported budget-variance format {fmt!r}. Use json|markdown|terminal."
            )

        has_explicit = plan_data is not None or lines is not None or sku_pv is not None
        shop_arg: str | None = shop if (not has_explicit or shop != "our shop") else None

        if self.is_local:
            from omni_one.packs.budget_variance import (
                analyze_budget_variance as _analyze_budget_variance,
            )
            from omni_one.packs.budget_variance import (
                make_demo_budget_plan,
                render_budget_markdown,
                render_budget_terminal,
            )

            target_plan: dict[str, Any]
            if plan_data is not None:
                target_plan = dict(plan_data)
                if lines is not None and "lines" not in target_plan:
                    target_plan["lines"] = lines
                if sku_pv is not None and "sku_pv" not in target_plan:
                    target_plan["sku_pv"] = sku_pv
            elif lines is not None or sku_pv is not None:
                target_plan = {}
                if lines is not None:
                    target_plan["lines"] = lines
                if sku_pv is not None:
                    target_plan["sku_pv"] = sku_pv
            elif demo:
                target_plan = make_demo_budget_plan(seed=seed, shop=shop)
            else:
                raise ValueError("Provide plan_data, lines/sku_pv, or set demo=True.")

            res = _analyze_budget_variance(
                target_plan,
                material_threshold_pct=material_threshold_pct,
                shop=shop_arg,
            )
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

        payload: dict[str, Any] = {
            "demo": demo,
            "seed": seed,
            "material_threshold_pct": material_threshold_pct,
            "format": fmt,
        }
        if shop_arg is not None:
            payload["shop"] = shop_arg
        if plan_data is not None:
            payload["plan_data"] = plan_data
        if lines is not None:
            payload["lines"] = lines
        if sku_pv is not None:
            payload["sku_pv"] = sku_pv
        return self._post("/api/v1/seller/budget-variance", payload)

    def audit_suppliers(
        self,
        *,
        pos: list[dict[str, Any]] | dict[str, Any] | None = None,
        purchase_orders: list[dict[str, Any]] | dict[str, Any] | None = None,
        demo: bool = True,
        seed: int = 42,
        creep_alert_bps: int = 300,
        otif_floor_pct: float = 90.0,
        defect_ceiling_pct: float = 2.0,
        shop: str = "our shop",
        format: str = "json",
    ) -> dict[str, Any]:
        """Audit supplier OTIF scorecards, defect loss & unit cost creep with 0c conservation. Local or HTTP."""
        if isinstance(seed, bool):
            raise ValueError("seed must be an integer")
        if pos is not None:
            if isinstance(pos, list):
                if not all(isinstance(it, dict) for it in pos):
                    raise ValueError("pos must be a list of PO dicts")
            elif not isinstance(pos, dict):
                raise ValueError("pos must be a list of PO dicts or a wrapper dict")
        if purchase_orders is not None:
            if isinstance(purchase_orders, list):
                if not all(isinstance(it, dict) for it in purchase_orders):
                    raise ValueError("purchase_orders must be a list of PO dicts")
            elif not isinstance(purchase_orders, dict):
                raise ValueError("purchase_orders must be a list of PO dicts or a wrapper dict")

        fmt = (format or "json").strip().lower()
        if fmt not in {"json", "markdown", "terminal"}:
            raise ValueError(
                f"Unsupported suppliers format {fmt!r}. Use json|markdown|terminal."
            )

        if self.is_local:
            from omni_one.packs.supplier_scorecard import (
                audit_supplier_scorecards as _audit_supplier_scorecards,
            )
            from omni_one.packs.supplier_scorecard import (
                make_demo_supplier_pos,
                render_supplier_markdown,
                render_supplier_terminal,
            )

            target_pos: list[dict[str, Any]] | dict[str, Any]
            if pos is not None:
                target_pos = pos
            elif purchase_orders is not None:
                target_pos = purchase_orders
            elif demo:
                target_pos = make_demo_supplier_pos(seed=seed, shop=shop)
            else:
                raise ValueError("Provide pos, purchase_orders, or set demo=True.")

            res = _audit_supplier_scorecards(
                target_pos,
                creep_alert_bps=creep_alert_bps,
                otif_floor_pct=otif_floor_pct,
                defect_ceiling_pct=defect_ceiling_pct,
                shop=shop,
            )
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

        payload: dict[str, Any] = {
            "demo": demo,
            "seed": seed,
            "creep_alert_bps": creep_alert_bps,
            "otif_floor_pct": otif_floor_pct,
            "defect_ceiling_pct": defect_ceiling_pct,
            "shop": shop,
            "format": fmt,
        }
        if pos is not None:
            payload["pos"] = pos
        if purchase_orders is not None:
            payload["purchase_orders"] = purchase_orders
        return self._post("/api/v1/seller/suppliers", payload)

    # ---- v3.6 Employer Payroll Burden & Shipping DIM/GSR Auditor (Local + HTTP Parity) ----

    def audit_payroll_burden(
        self,
        *,
        roster_data: dict[str, Any] | list[dict[str, Any]] | None = None,
        employees: list[dict[str, Any]] | None = None,
        demo: bool = True,
        seed: int = 42,
        net_revenue_usd: float | None = None,
        gross_profit_usd: float | None = None,
        shop: str = "our shop",
        format: str = "json",
    ) -> dict[str, Any]:
        """Audit employer payroll burden, wage-capped taxes, marginal commissions, LER & accrual journal. Local or HTTP."""
        if isinstance(seed, bool):
            raise ValueError("seed must be an integer")
        if roster_data is not None:
            if isinstance(roster_data, list):
                if not all(isinstance(it, dict) for it in roster_data):
                    raise ValueError("roster_data list must contain employee dicts")
            elif not isinstance(roster_data, dict):
                raise ValueError("roster_data must be a dict or a list of employee dicts")
        if employees is not None and (
            not isinstance(employees, list) or not all(isinstance(it, dict) for it in employees)
        ):
            raise ValueError("employees must be a list of employee dicts")

        fmt = (format or "json").strip().lower()
        if fmt not in {"json", "markdown", "terminal"}:
            raise ValueError(
                f"Unsupported payroll format {fmt!r}. Use json|markdown|terminal."
            )

        has_explicit = roster_data is not None or employees is not None
        shop_arg: str | None = shop if (not has_explicit or shop != "our shop") else None

        if self.is_local:
            from omni_one.packs.payroll_burden import (
                audit_payroll_burden as _audit_payroll_burden,
            )
            from omni_one.packs.payroll_burden import (
                make_demo_payroll_roster,
                render_payroll_markdown,
                render_payroll_terminal,
            )

            target_roster: dict[str, Any] | list[dict[str, Any]]
            if roster_data is not None:
                if isinstance(roster_data, dict):
                    roster_dict = dict(roster_data)
                    if employees is not None and "employees" not in roster_dict:
                        roster_dict["employees"] = employees
                    target_roster = roster_dict
                else:
                    target_roster = roster_data
            elif employees is not None:
                target_roster = {"employees": employees}
            elif demo:
                target_roster = make_demo_payroll_roster(seed=seed, shop=shop)
            else:
                raise ValueError("Provide roster_data, employees, or set demo=True.")

            res = _audit_payroll_burden(
                target_roster,
                net_revenue_usd=net_revenue_usd,
                gross_profit_usd=gross_profit_usd,
                shop=shop_arg,
            )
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

        payload: dict[str, Any] = {
            "demo": demo,
            "seed": seed,
            "format": fmt,
        }
        if shop_arg is not None:
            payload["shop"] = shop_arg
        if roster_data is not None:
            payload["roster_data"] = roster_data
        if employees is not None:
            payload["employees"] = employees
        if net_revenue_usd is not None:
            payload["net_revenue_usd"] = net_revenue_usd
        if gross_profit_usd is not None:
            payload["gross_profit_usd"] = gross_profit_usd
        return self._post("/api/v1/seller/payroll", payload)

    def audit_shipping_invoices(
        self,
        *,
        shipments: list[dict[str, Any]] | dict[str, Any] | None = None,
        invoices: list[dict[str, Any]] | dict[str, Any] | None = None,
        demo: bool = True,
        seed: int = 42,
        dim_divisor: int = 139,
        shop: str = "our shop",
        format: str = "json",
    ) -> dict[str, Any]:
        """Audit parcel shipping invoices for GSR late deliveries, duplicates, surcharges, DIM traps & rate-shop overpays. Local or HTTP."""
        if isinstance(seed, bool):
            raise ValueError("seed must be an integer")
        if shipments is not None:
            if isinstance(shipments, list):
                if not all(isinstance(it, dict) for it in shipments):
                    raise ValueError("shipments must be a list of shipment dicts")
            elif not isinstance(shipments, dict):
                raise ValueError("shipments must be a list of shipment dicts or a wrapper dict")
        if invoices is not None:
            if isinstance(invoices, list):
                if not all(isinstance(it, dict) for it in invoices):
                    raise ValueError("invoices must be a list of shipment dicts")
            elif not isinstance(invoices, dict):
                raise ValueError("invoices must be a list of shipment dicts or a wrapper dict")

        fmt = (format or "json").strip().lower()
        if fmt not in {"json", "markdown", "terminal"}:
            raise ValueError(
                f"Unsupported shipping-audit format {fmt!r}. Use json|markdown|terminal."
            )

        if self.is_local:
            from omni_one.packs.shipping_auditor import (
                audit_shipping_invoices as _audit_shipping_invoices,
            )
            from omni_one.packs.shipping_auditor import (
                make_demo_shipping_invoices,
                render_shipping_markdown,
                render_shipping_terminal,
            )

            target_shipments: list[dict[str, Any]] | dict[str, Any]
            if shipments is not None:
                target_shipments = shipments
            elif invoices is not None:
                target_shipments = invoices
            elif demo:
                target_shipments = make_demo_shipping_invoices(seed=seed, shop=shop)
            else:
                raise ValueError("Provide shipments, invoices, or set demo=True.")

            res = _audit_shipping_invoices(
                target_shipments,
                dim_divisor=dim_divisor,
                shop=shop,
            )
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

        payload: dict[str, Any] = {
            "demo": demo,
            "seed": seed,
            "dim_divisor": dim_divisor,
            "shop": shop,
            "format": fmt,
        }
        if shipments is not None:
            payload["shipments"] = shipments
        if invoices is not None:
            payload["invoices"] = invoices
        return self._post("/api/v1/seller/shipping-audit", payload)

    # ---- v3.7 Startup Cap Table & Multi-Entity ASC 830 Intercompany Consolidation (Local + HTTP Parity) ----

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

    # ---- v3.8 Debt Covenants & ASC 606 Revenue Recognition Waterfall (Local + HTTP Parity) ----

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

    # ---- v3.9 Corporate Treasury FDIC Sweep & ASC 330 Inventory Costing (Local + HTTP Parity) ----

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

    # ---- v4.0 ASC 740 Tax Provision & 8-Engine Board Pack Orchestrator (Local + HTTP Parity) ----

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


def _fmt_money_usd(amount: Any, *, signed: bool = False) -> str:
    val = float(amount or 0.0)
    if not math.isfinite(val):
        return "$0.00"
    if signed:
        prefix = "+" if val >= 0 else "-"
        return f"{prefix}${abs(val):,.2f}"
    prefix = "-" if val < 0 else ""
    return f"{prefix}${abs(val):,.2f}"


def _fmt_ratio_opt(value: Any, *, signed: bool = False) -> str:
    if value is None or isinstance(value, bool):
        return "N/A"
    try:
        val = float(value)
    except (TypeError, ValueError):
        return "N/A"
    if not math.isfinite(val):
        return "N/A"
    return f"{val:+.2f}x" if signed else f"{val:.2f}x"


def _fmt_pct_opt(value: Any) -> str:
    if value is None or isinstance(value, bool):
        return "N/A"
    try:
        val = float(value)
    except (TypeError, ValueError):
        return "N/A"
    if not math.isfinite(val):
        return "N/A"
    return f"{val:.2f}%"


def _dict_or_empty(value: Any) -> dict[str, Any]:
    return value if isinstance(value, dict) else {}


def _render_cap_table_terminal(result: dict[str, Any]) -> str:
    """Render a deterministic plain-text executive terminal summary for a `captable-1.0` result."""
    rt = _dict_or_empty(result.get("round_terms"))
    conversions = [c for c in (result.get("instrument_conversions") or []) if isinstance(c, dict)]
    holders = [h for h in (result.get("post_round_holders") or []) if isinstance(h, dict)]
    exits = [sc for sc in (result.get("exit_waterfall") or []) if isinstance(sc, dict)]
    alerts = [a for a in (result.get("alerts") or []) if isinstance(a, dict)]

    shop = str(result.get("shop_name") or "our shop")
    rnd = str(result.get("round_name") or "Series A")
    status = str(result.get("status") or "HEALTHY")
    schema = str(result.get("schema_version") or "captable-1.0")
    merkle = str(result.get("cap_table_merkle_root") or "")

    share_ok = "VERIFIED" if bool(result.get("share_conservation_verified")) else "FAILED"
    own_ok = "VERIFIED (10000 bps)" if bool(result.get("ownership_conservation_verified")) else "FAILED"
    exit_ok = "VERIFIED (0c)" if bool(result.get("exit_conservation_verified")) else "FAILED"

    lines: list[str] = [
        "==============================================================================",
        f"OMNI-ONE CAP TABLE, SAFE/NOTE DILUTION & EXIT WATERFALL — {shop} ({rnd})",
        "==============================================================================",
        f"Status: {status} | Schema: {schema} | Proofs: Shares={share_ok}, Ownership={own_ok}, Exits={exit_ok}",
        (
            f"Valuation: Pre {_fmt_money_usd(rt.get('pre_money_valuation_usd'))} + "
            f"New {_fmt_money_usd(rt.get('new_money_usd'))} = "
            f"Post {_fmt_money_usd(rt.get('post_money_valuation_usd'))} "
            f"@ ${float(rt.get('price_per_share_usd', 0.0) or 0.0):,.4f}/sh"
        ),
        (
            f"Shares: Pre {int(rt.get('total_pre_round_shares', 0) or 0):,} + "
            f"Pool Top-Up {int(rt.get('option_pool_top_up_shares', 0) or 0):,} + "
            f"SAFEs {int(rt.get('safe_conversion_shares', 0) or 0):,} + "
            f"Notes {int(rt.get('note_conversion_shares', 0) or 0):,} + "
            f"New {int(rt.get('new_investor_shares', 0) or 0):,} = "
            f"{int(rt.get('total_fully_diluted_shares', 0) or 0):,} FD"
        ),
        (
            f"Founders: {float(rt.get('founder_pre_pct', 0.0) or 0.0):.2f}% -> "
            f"{float(rt.get('founder_post_pct', 0.0) or 0.0):.2f}% "
            f"(-{float(rt.get('founder_dilution_pct', 0.0) or 0.0):.2f} pp) | "
            f"Pool: {float(rt.get('actual_unallocated_pool_pct', 0.0) or 0.0):.2f}% "
            f"(target {float(rt.get('target_option_pool_pct', 0.0) or 0.0):.2f}%)"
        ),
        (
            f"Preference: {float(rt.get('liquidation_preference_multiple', 1.0) or 1.0):.2f}x "
            f"{'Participating' if bool(rt.get('participating_preferred', False)) else 'Non-Participating'} | "
            f"Stack {_fmt_money_usd(rt.get('total_liquidation_preference_usd'))}"
        ),
        "",
        f"Convertible Conversions ({len(conversions)}):",
    ]
    for c in conversions:
        lines.append(
            f"  - {c.get('instrument_id')} {c.get('name')} [{c.get('conversion_trigger')}]: "
            f"{_fmt_money_usd(c.get('converting_balance_usd'))} @ "
            f"${float(c.get('effective_price_usd', 0.0) or 0.0):,.4f}/sh -> "
            f"{int(c.get('shares_issued', 0) or 0):,} sh ({float(c.get('post_round_ownership_pct', 0.0) or 0.0):.2f}%)"
        )
    lines.append("")
    lines.append(f"Post-Round Cap Table ({len(holders)} holders):")
    for h in holders:
        lines.append(
            f"  - {h.get('name')} [{h.get('share_class')}]: "
            f"{int(h.get('shares', 0) or 0):,} sh | "
            f"{float(h.get('ownership_pct', 0.0) or 0.0):.2f}% "
            f"({float(h.get('dilution_pct', 0.0) or 0.0):+.2f} pp) | "
            f"Value {_fmt_money_usd(h.get('post_money_value_usd'))}"
        )
    lines.append("")
    lines.append(f"Exit Waterfall ({len(exits)} scenarios):")
    for sc in exits:
        lines.append(
            f"  - {sc.get('scenario_label')} ({_fmt_money_usd(sc.get('exit_valuation_usd'))}): "
            f"Pref {_fmt_money_usd(sc.get('preferred_payout_usd'))} | "
            f"Common {_fmt_money_usd(sc.get('common_payout_usd'))} | "
            f"Founders {_fmt_money_usd(sc.get('founder_payout_usd'))} "
            f"({float(sc.get('founder_payout_pct', 0.0) or 0.0):.2f}%)"
        )
    if alerts:
        lines.append("")
        lines.append(f"Alerts ({len(alerts)}):")
        for a in alerts:
            lines.append(f"  - [{a.get('severity')}] {a.get('code')}: {a.get('title')}")
    lines.append("")
    lines.append(f"Cap Table Merkle Root (RFC-6962): {merkle}")
    return "\n".join(lines) + "\n"


def _render_intercompany_terminal(result: dict[str, Any]) -> str:
    """Render a deterministic plain-text executive terminal summary for an `interco-1.0` result."""
    group = str(result.get("group_name") or "Omni-One Holdings Inc.")
    period = str(result.get("period") or "2026-Q4")
    ccy = str(result.get("reporting_currency") or "USD")
    status = str(result.get("status") or "CONSOLIDATED_CLEAN")
    schema = str(result.get("schema_version") or "interco-1.0")
    merkle = str(result.get("consolidation_merkle_root") or "")

    entities = [e for e in (result.get("entities") or []) if isinstance(e, dict)]
    elims = [e for e in (result.get("eliminations") or []) if isinstance(e, dict)]
    mismatches = [m for m in (result.get("mismatches") or []) if isinstance(m, dict)]
    alerts = [a for a in (result.get("alerts") or []) if isinstance(a, dict)]

    comb_is = _dict_or_empty(result.get("combined_income_statement"))
    cons_is = _dict_or_empty(result.get("consolidated_income_statement"))
    cons_bs = _dict_or_empty(result.get("consolidated_balance_sheet"))

    def _b(flag: Any) -> str:
        return "PASS" if bool(flag) else "FAIL"

    lines: list[str] = [
        "==============================================================================",
        f"OMNI-ONE MULTI-ENTITY INTERCOMPANY & ASC 830 FX CONSOLIDATION — {group}",
        "==============================================================================",
        f"Status: {status} | Period: {period} | Currency: {ccy} | Entities: {len(entities)} | Schema: {schema}",
        (
            f"Income Statement: Combined Rev {_fmt_money_usd(comb_is.get('total_revenue_usd'))} -> "
            f"Consolidated Rev {_fmt_money_usd(cons_is.get('total_revenue_usd'))} | "
            f"Net Income {_fmt_money_usd(cons_is.get('net_income_usd'))}"
        ),
        (
            f"Balance Sheet: Assets {_fmt_money_usd(cons_bs.get('total_assets_usd'))} == "
            f"Liabilities {_fmt_money_usd(cons_bs.get('total_liabilities_usd'))} + "
            f"Equity {_fmt_money_usd(cons_bs.get('total_equity_usd'))} "
            f"(Imbalance {_fmt_money_usd(cons_bs.get('imbalance_usd'))})"
        ),
        (
            f"Eliminations & FX: Total Elim {_fmt_money_usd(result.get('total_eliminations_usd'))} "
            f"({len(elims)} entries) | UIP Deferred {_fmt_money_usd(result.get('unrealized_inventory_profit_usd'))} | "
            f"Total CTA {_fmt_money_usd(result.get('total_cta_usd'), signed=True)} | "
            f"Mismatches: {len(mismatches)} ({_fmt_money_usd(result.get('total_mismatch_usd'))})"
        ),
        (
            f"5-Way 0c Proofs: Entities={_b(result.get('all_entities_balanced'))} | "
            f"Elims={_b(result.get('eliminations_balanced'))} | "
            f"ConsBS={_b(result.get('consolidated_balanced'))} | "
            f"LineCons={_b(result.get('consolidation_conservation_verified'))} | "
            f"CTA={_b(result.get('cta_conservation_verified'))}"
        ),
        "",
        f"Legal Entities ({len(entities)}):",
    ]
    for ent in entities:
        e_is = _dict_or_empty(ent.get("translated_income_statement"))
        e_bs = _dict_or_empty(ent.get("translated_balance_sheet"))
        lines.append(
            f"  - {ent.get('entity_id')} ({ent.get('name')}, {ent.get('functional_currency')}): "
            f"Rev {_fmt_money_usd(e_is.get('total_revenue_usd'))} | "
            f"NI {_fmt_money_usd(e_is.get('net_income_usd'))} | "
            f"Assets {_fmt_money_usd(e_bs.get('total_assets_usd'))} | "
            f"CTA {_fmt_money_usd(ent.get('cta_usd'), signed=True)} | "
            f"Balanced={'YES' if ent.get('balanced') else 'NO'}"
        )
    if mismatches:
        lines.append("")
        lines.append(f"Reciprocal Mismatches ({len(mismatches)}):")
        for mm in mismatches:
            lines.append(
                f"  - {mm.get('pair_id')} ({mm.get('pair_type')}): "
                f"{mm.get('seller_entity_id')} {_fmt_money_usd(mm.get('seller_amount_usd'))} vs "
                f"{mm.get('buyer_entity_id')} {_fmt_money_usd(mm.get('buyer_amount_usd'))} | "
                f"Diff {_fmt_money_usd(mm.get('difference_usd'), signed=True)} ({mm.get('resolution')})"
            )
    if alerts:
        lines.append("")
        lines.append(f"Audit Alerts ({len(alerts)}):")
        for a in alerts:
            lines.append(f"  - [{str(a.get('severity') or '').upper()}] {a.get('code')}: {a.get('message')}")
    lines.append("")
    lines.append(f"Consolidation Merkle Root (RFC-6962): {merkle}")
    return "\n".join(lines) + "\n"


def _render_debt_covenants_terminal(result: dict[str, Any]) -> str:
    """Render a deterministic plain-text executive terminal summary for a `debt-1.0` result."""
    shop = str(result.get("shop_name") or "our shop")
    period = str(result.get("period") or "2026-Q4")
    status = str(result.get("status") or "COMPLIANT")
    schema = str(result.get("schema_version") or "debt-1.0")
    merkle = str(result.get("debt_merkle_root") or "")
    raw_shock = result.get("sofr_shock_bps", 0)
    shock_bps = int(raw_shock) if isinstance(raw_shock, int) and not isinstance(raw_shock, bool) else 0
    shock_str = f"{'+' if shock_bps >= 0 else '-'}{abs(shock_bps)} bps"

    ps = _dict_or_empty(result.get("portfolio_summary"))
    facilities = [f for f in (result.get("facilities") or []) if isinstance(f, dict)]
    covenants = [c for c in (result.get("covenant_results") or []) if isinstance(c, dict)]
    shocks = [s for s in (result.get("rate_shock_scenarios") or []) if isinstance(s, dict)]
    alerts = [a for a in (result.get("alerts") or []) if isinstance(a, dict)]

    def _b(flag: Any) -> str:
        return "VERIFIED" if bool(flag) else "FAILED"

    lines: list[str] = [
        "==============================================================================",
        f"OMNI-ONE DEBT SCHEDULE, CREDIT FACILITIES & BANK COVENANTS — {shop} ({period})",
        "==============================================================================",
        (
            f"Status: {status} | SOFR Shock: {shock_str} | Facilities: {len(facilities)} | "
            f"Schema: {schema}"
        ),
        (
            f"3-Way 0c Proofs: Amort={_b(result.get('amortization_conservation_verified'))} | "
            f"DebtService={_b(result.get('debt_service_conservation_verified'))} | "
            f"CPA Journal={_b(result.get('journal_balanced'))} "
            f"(DR {_fmt_money_usd(result.get('total_debits_usd'))} == CR {_fmt_money_usd(result.get('total_credits_usd'))})"
        ),
        (
            f"Portfolio: Total Debt {_fmt_money_usd(ps.get('total_debt_usd'))} "
            f"(Wtd APR {_fmt_pct_opt(ps.get('weighted_avg_rate_pct'))} | "
            f"Floating {_fmt_money_usd(ps.get('floating_debt_usd'))} [{_fmt_pct_opt(ps.get('floating_debt_share_pct'))}])"
        ),
        (
            f"NTM Debt Service: {_fmt_money_usd(ps.get('annual_debt_service_usd'))} "
            f"(Principal {_fmt_money_usd(ps.get('annual_principal_usd'))} + "
            f"Interest {_fmt_money_usd(ps.get('annual_interest_usd'))} + "
            f"Fees {_fmt_money_usd(ps.get('annual_fees_usd'))})"
        ),
        (
            f"Coverage & Liquidity: DSCR {_fmt_ratio_opt(ps.get('dscr'))} | "
            f"FCCR {_fmt_ratio_opt(ps.get('fccr'))} | "
            f"Leverage {_fmt_ratio_opt(ps.get('leverage_ratio'))} | "
            f"Current {_fmt_ratio_opt(ps.get('current_ratio'))} | "
            f"Cash {_fmt_money_usd(ps.get('cash_usd'))} | "
            f"Revolver Avail {_fmt_money_usd(ps.get('revolver_availability_usd'))}"
        ),
        (
            f"EBITDA Cushion: {_fmt_money_usd(ps.get('ebitda_cushion_usd'), signed=True)} "
            f"(LTM EBITDA {_fmt_money_usd(ps.get('ebitda_usd'))}, "
            f"Binding={ps.get('binding_ebitda_covenant') or 'NONE'})"
        ),
        "",
        f"Credit Facilities ({len(facilities)}):",
    ]
    for fac in facilities:
        lines.append(
            f"  - {fac.get('facility_id')} {fac.get('name')} [{fac.get('facility_type')}]: "
            f"Principal {_fmt_money_usd(fac.get('opening_principal_usd'))} | "
            f"Eff APR {_fmt_pct_opt(fac.get('effective_apr_pct'))} | "
            f"NTM Debt Svc {_fmt_money_usd(fac.get('annual_debt_service_usd'))}"
        )
    lines.append("")
    lines.append(f"Bank Covenants ({len(covenants)}):")
    for cov in covenants:
        unit = str(cov.get("unit") or "x")
        if unit == "usd":
            act_s = _fmt_money_usd(cov.get("actual")) if cov.get("actual") is not None else "N/A"
            thr_s = _fmt_money_usd(cov.get("threshold"))
            hd_s = (
                _fmt_money_usd(cov.get("headroom"), signed=True)
                if cov.get("headroom") is not None
                else "N/A"
            )
        else:
            act_s = _fmt_ratio_opt(cov.get("actual"))
            thr_s = _fmt_ratio_opt(cov.get("threshold"))
            hd_s = _fmt_ratio_opt(cov.get("headroom"), signed=True)
        lines.append(
            f"  - {cov.get('code')} ({cov.get('operator')} {thr_s}): "
            f"Actual {act_s} | Headroom {hd_s} [{cov.get('status')}]"
        )
    if shocks:
        lines.append("")
        lines.append(f"SOFR Rate-Shock Stress Ladder ({len(shocks)} scenarios):")
        for sc in shocks:
            active_tag = " *" if bool(sc.get("is_active_scenario")) else ""
            flip_tag = " [FLIPS TO BREACH]" if bool(sc.get("flips_to_breach")) else ""
            lines.append(
                f"  - {sc.get('label')}{active_tag} (SOFR {_fmt_pct_opt(sc.get('effective_sofr_pct'))}): "
                f"Delta Int {_fmt_money_usd(sc.get('annual_interest_delta_usd'), signed=True)} | "
                f"DSCR {_fmt_ratio_opt(sc.get('dscr'))} | FCCR {_fmt_ratio_opt(sc.get('fccr'))} | "
                f"[{sc.get('status')}]{flip_tag}"
            )
    if alerts:
        lines.append("")
        lines.append(f"Credit & Covenant Alerts ({len(alerts)}):")
        for a in alerts:
            lines.append(f"  - [{a.get('severity')}] {a.get('code')}: {a.get('title')}")
    lines.append("")
    lines.append(f"Debt Merkle Root (RFC-6962): {merkle}")
    return "\n".join(lines) + "\n"


def _render_rev_rec_terminal(result: dict[str, Any]) -> str:
    """Render a deterministic plain-text executive terminal summary for a `revrec-1.0` result."""
    shop = str(result.get("shop_name") or "our shop")
    report_period = str(result.get("report_period") or "2026-12")
    status = str(result.get("status") or "AUDIT_READY")
    schema = str(result.get("schema_version") or "revrec-1.0")
    merkle = str(result.get("revrec_merkle_root") or "")

    ps = _dict_or_empty(result.get("period_summary"))
    contracts = [c for c in (result.get("contracts") or []) if isinstance(c, dict)]
    journal = [j for j in (result.get("journal_entries") or []) if isinstance(j, dict)]
    alerts = [a for a in (result.get("alerts") or []) if isinstance(a, dict)]

    h_start = str(ps.get("horizon_start") or result.get("horizon_start") or report_period)
    h_end = str(ps.get("horizon_end") or result.get("horizon_end") or report_period)
    h_months = int(ps.get("horizon_months") or result.get("horizon_months") or 0)

    def _b(flag: Any) -> str:
        return "VERIFIED" if bool(flag) else "FAILED"

    lines: list[str] = [
        "==============================================================================",
        f"OMNI-ONE ASC 606 DEFERRED REVENUE WATERFALL — {shop} ({report_period})",
        "==============================================================================",
        (
            f"Status: {status} | Period: {report_period} | Horizon: {h_start} -> {h_end} ({h_months} mo) | "
            f"Contracts: {len(contracts)} | Schema: {schema}"
        ),
        (
            f"Rollforward ({report_period}): Beg {_fmt_money_usd(ps.get('beginning_deferred_usd'))} + "
            f"Billings {_fmt_money_usd(ps.get('period_billings_usd'))} - "
            f"CM {_fmt_money_usd(ps.get('period_credit_memos_usd'))} - "
            f"Recognized {_fmt_money_usd(ps.get('period_recognized_usd'))} "
            f"(Breakage {_fmt_money_usd(ps.get('period_breakage_recognized_usd'))}) = "
            f"Ending {_fmt_money_usd(ps.get('ending_deferred_usd'))}"
        ),
        (
            f"Balance Sheet Split: Short-Term (<=12m) {_fmt_money_usd(ps.get('short_term_deferred_usd'))} "
            f"({_fmt_pct_opt(ps.get('short_term_deferred_pct'))}) + "
            f"Long-Term (>12m) {_fmt_money_usd(ps.get('long_term_deferred_usd'))} "
            f"({_fmt_pct_opt(ps.get('long_term_deferred_pct'))}) == "
            f"{_fmt_money_usd(ps.get('ending_deferred_usd'))}"
        ),
        (
            f"Portfolio Metrics: Net TCV {_fmt_money_usd(ps.get('total_contract_value_usd'))} | "
            f"Cum Rec {_fmt_money_usd(ps.get('cumulative_recognized_usd'))} | "
            f"RPO Backlog {_fmt_money_usd(ps.get('remaining_backlog_usd'))} | "
            f"Book-to-Bill {_fmt_ratio_opt(ps.get('book_to_bill_ratio'))}"
        ),
        (
            f"5-Way 0c Proofs: SSP={_b(result.get('ssp_conservation_verified'))} | "
            f"Recog={_b(result.get('recognition_conservation_verified'))} | "
            f"Rollfwd={_b(result.get('rollforward_conservation_verified'))} | "
            f"ST/LT={_b(result.get('liability_split_verified'))} | "
            f"Journal={_b(result.get('journal_balanced'))} "
            f"({len(journal)} entries, DR {_fmt_money_usd(result.get('total_debits_usd'))} == CR {_fmt_money_usd(result.get('total_credits_usd'))})"
        ),
        "",
        f"Contracts ({len(contracts)}):",
    ]
    for c in contracts:
        lines.append(
            f"  - {c.get('contract_id')} ({c.get('customer_name')}, billed {c.get('billing_period')}): "
            f"Net {_fmt_money_usd(c.get('net_transaction_price_usd'))} | "
            f"Period Rec {_fmt_money_usd(c.get('period_recognized_usd'))} | "
            f"End Def {_fmt_money_usd(c.get('ending_deferred_usd'))} "
            f"(ST {_fmt_money_usd(c.get('short_term_deferred_usd'))} / LT {_fmt_money_usd(c.get('long_term_deferred_usd'))})"
        )
    if alerts:
        lines.append("")
        lines.append(f"CPA Audit Alerts ({len(alerts)}):")
        for a in alerts:
            scope = a.get("contract_id") or "PORTFOLIO"
            lines.append(
                f"  - [{str(a.get('severity') or '').upper()}] {a.get('code')} ({scope}): {a.get('message')}"
            )
    lines.append("")
    lines.append(f"RevRec Merkle Root (RFC-6962): {merkle}")
    return "\n".join(lines) + "\n"


def _render_treasury_sweep_terminal(result: dict[str, Any]) -> str:
    """Render a deterministic plain-text executive terminal summary for a `treasury-1.0` result."""
    shop = str(result.get("shop_name") or "our shop")
    as_of = str(result.get("as_of_date") or "2026-12-07")
    status = str(result.get("status") or "OPTIMIZED")
    schema = str(result.get("schema_version") or "treasury-1.0")
    merkle = str(result.get("treasury_merkle_root") or "")

    pol = _dict_or_empty(result.get("policy"))
    pre = _dict_or_empty(result.get("pre_sweep_summary"))
    post = _dict_or_empty(result.get("post_sweep_summary"))
    allocs = [a for a in (result.get("post_sweep_allocations") or []) if isinstance(a, dict)]
    transfers = [t for t in (result.get("transfers") or []) if isinstance(t, dict)]
    journal = [j for j in (result.get("journal_entries") or []) if isinstance(j, dict)]
    alerts = [a for a in (result.get("alerts") or []) if isinstance(a, dict)]

    raw_bps = post.get("yield_pickup_bps", 0)
    pickup_bps = int(raw_bps) if isinstance(raw_bps, int) and not isinstance(raw_bps, bool) else 0
    bps_str = f"{'+' if pickup_bps >= 0 else '-'}{abs(pickup_bps)} bps"

    def _b(flag: Any) -> str:
        return "VERIFIED" if bool(flag) else "FAILED"

    lines: list[str] = [
        "==============================================================================",
        f"OMNI-ONE CORPORATE TREASURY, FDIC SWEEP & T-BILL LADDER — {shop} ({as_of})",
        "==============================================================================",
        (
            f"Status: {status} | As-Of: {as_of} | Total Cash: {_fmt_money_usd(pre.get('total_cash_usd'))} | "
            f"FDIC Cap/Charter: {_fmt_money_usd(pol.get('fdic_cap_per_charter_usd'))} | Schema: {schema}"
        ),
        (
            f"FDIC Exposure: Uninsured {_fmt_money_usd(pre.get('uninsured_exposure_usd'))} "
            f"({_fmt_pct_opt(pre.get('uninsured_pct'))}) -> "
            f"{_fmt_money_usd(post.get('uninsured_exposure_usd'))} "
            f"({_fmt_pct_opt(post.get('uninsured_pct'))}) | "
            f"T+0 Liquid {_fmt_money_usd(post.get('t0_liquid_cash_usd'))} "
            f"(Floor {_fmt_money_usd(pol.get('effective_liquidity_floor_usd'))})"
        ),
        (
            f"Yield & Tax (Fed {_fmt_pct_opt(pol.get('federal_tax_rate_pct'))} / "
            f"State {_fmt_pct_opt(pol.get('state_tax_rate_pct'))}): "
            f"APY {_fmt_pct_opt(pre.get('blended_apy_pct'))} -> {_fmt_pct_opt(post.get('blended_apy_pct'))} "
            f"({bps_str}) | State TEY {_fmt_pct_opt(post.get('tax_equivalent_apy_pct'))}"
        ),
        (
            f"Annual Yield Lift: {_fmt_money_usd(post.get('incremental_gross_yield_usd'), signed=True)}/yr gross "
            f"({_fmt_money_usd(post.get('incremental_after_tax_yield_usd'), signed=True)}/yr after-tax) | "
            f"State Tax Saved {_fmt_money_usd(post.get('state_tax_saved_usd'))}/yr | "
            f"WAM {float(post.get('weighted_avg_maturity_days') or 0.0):.2f}d"
        ),
        (
            f"5-Way 0c Proofs: Sweep={_b(result.get('sweep_conservation_verified'))} | "
            f"Transfers={_b(result.get('transfer_conservation_verified'))} | "
            f"FDIC={_b(result.get('fdic_compliance_verified'))} | "
            f"Liquidity={_b(result.get('liquidity_floor_verified'))} | "
            f"Journal={_b(result.get('journal_balanced'))} "
            f"({len(journal)} entries, DR {_fmt_money_usd(result.get('total_debits_usd'))} == CR {_fmt_money_usd(result.get('total_credits_usd'))})"
        ),
        "",
        f"Post-Sweep Allocations ({len(allocs)}):",
    ]
    for alloc in allocs:
        bal = float(alloc.get("balance_usd") or 0.0)
        if bal <= 0.0 and float(alloc.get("pre_balance_usd") or 0.0) <= 0.0:
            continue
        lines.append(
            f"  - {alloc.get('account_id')} {alloc.get('name')} [{alloc.get('account_type')}]: "
            f"Post {_fmt_money_usd(alloc.get('balance_usd'))} "
            f"(Delta {_fmt_money_usd(alloc.get('net_change_usd'), signed=True)}) | "
            f"APY {_fmt_pct_opt(alloc.get('apy_pct'))} | TEY {_fmt_pct_opt(alloc.get('tax_equivalent_apy_pct'))} | "
            f"Uninsured {_fmt_money_usd(alloc.get('uninsured_usd'))}"
        )
    if transfers:
        lines.append("")
        lines.append(
            f"Sweep Transfers ({len(transfers)}, Total {_fmt_money_usd(post.get('total_transferred_usd'))}):"
        )
        for xf in transfers:
            lines.append(
                f"  - {xf.get('transfer_id')}: {xf.get('from_account_id')} -> {xf.get('to_account_id')} "
                f"{_fmt_money_usd(xf.get('amount_usd'))} [{xf.get('settlement_rail')}, {xf.get('settlement_timing')}]"
            )
    if alerts:
        lines.append("")
        lines.append(f"Treasury Risk & Tax Alerts ({len(alerts)}):")
        for a in alerts:
            lines.append(
                f"  - [{str(a.get('severity') or '').upper()}] {a.get('code')} ({a.get('scope') or 'PORTFOLIO'}): {a.get('title')}"
            )
    lines.append("")
    lines.append(f"Treasury Merkle Root (RFC-6962): {merkle}")
    return "\n".join(lines) + "\n"


def _render_inventory_costing_terminal(result: dict[str, Any]) -> str:
    """Render a deterministic plain-text executive terminal summary for an `invcost-1.0` result."""
    shop = str(result.get("shop_name") or "our shop")
    period = str(result.get("period") or "2026-Q4")
    method = str(result.get("reporting_method") or "FIFO")
    status = str(result.get("status") or "AUDIT_READY")
    schema = str(result.get("schema_version") or "invcost-1.0")
    merkle = str(result.get("invcost_merkle_root") or "")

    rs = _dict_or_empty(result.get("reporting_summary"))
    comp = _dict_or_empty(result.get("method_comparison"))
    skus = [s for s in (result.get("skus") or []) if isinstance(s, dict)]
    journal = [j for j in (result.get("journal_entries") or []) if isinstance(j, dict)]
    alerts = [a for a in (result.get("alerts") or []) if isinstance(a, dict)]

    def _b(flag: Any) -> str:
        return "VERIFIED" if bool(flag) else "FAILED"

    lines: list[str] = [
        "==============================================================================",
        f"OMNI-ONE ASC 330 INVENTORY VALUATION & COGS AUDIT — {shop} ({period})",
        "==============================================================================",
        (
            f"Status: {status} | Period: {period} | Active Method: {method} | "
            f"SKUs: {len(skus)} | Tax Rate: {_fmt_pct_opt(result.get('marginal_tax_rate_pct'))} | Schema: {schema}"
        ),
        (
            f"GAFS Rollforward ({method}): Open {_fmt_money_usd(rs.get('opening_inventory_usd'))} + "
            f"Purch {_fmt_money_usd(rs.get('purchases_usd'))} = GAFS {_fmt_money_usd(rs.get('gafs_usd'))} "
            f"({int(rs.get('gafs_units') or 0)} units) -> COGS {_fmt_money_usd(rs.get('cogs_usd'))} + "
            f"Gross End {_fmt_money_usd(rs.get('gross_ending_inventory_usd'))}"
        ),
        (
            f"LCNRV & LIFO Reserve: Write-Down {_fmt_money_usd(rs.get('lcnrv_writedown_usd'))} -> "
            f"Net Ending {_fmt_money_usd(rs.get('net_ending_inventory_usd'))} | "
            f"LIFO Reserve {_fmt_money_usd(result.get('lifo_reserve_usd'), signed=True)} | "
            f"LIFO Tax Shield {_fmt_money_usd(result.get('lifo_tax_shield_usd'), signed=True)}"
        ),
        (
            f"5-Way 0c Proofs: GAFS={_b(result.get('gafs_conservation_verified'))} | "
            f"Units={_b(result.get('unit_conservation_verified'))} | "
            f"LIFO Duality={_b(result.get('lifo_reserve_verified'))} | "
            f"LCNRV={_b(result.get('lcnrv_conservation_verified'))} | "
            f"Journal={_b(result.get('journal_balanced'))} "
            f"({len(journal)} entries, DR {_fmt_money_usd(result.get('total_debits_usd'))} == CR {_fmt_money_usd(result.get('total_credits_usd'))})"
        ),
        "",
        "3-Method Cost-Flow Comparison (FIFO vs LIFO vs WEIGHTED_AVERAGE):",
    ]
    for m_name in ("FIFO", "LIFO", "WEIGHTED_AVERAGE"):
        mrow = _dict_or_empty(comp.get(m_name))
        if not mrow:
            continue
        active_tag = " [ACTIVE]" if m_name == method else ""
        lines.append(
            f"  - {m_name}{active_tag}: COGS {_fmt_money_usd(mrow.get('cogs_usd'))} | "
            f"Gross End {_fmt_money_usd(mrow.get('gross_ending_inventory_usd'))} | "
            f"LCNRV Write-Down {_fmt_money_usd(mrow.get('lcnrv_writedown_usd'))} | "
            f"Net End {_fmt_money_usd(mrow.get('net_ending_inventory_usd'))}"
        )
    lines.append("")
    lines.append(f"Per-SKU Valuation ({len(skus)} SKU(s)):")
    for s in skus:
        lines.append(
            f"  - {s.get('sku')} ({s.get('name')}): End {int(s.get('ending_units') or 0)}u | "
            f"GAFS {_fmt_money_usd(s.get('gafs_usd'))} | "
            f"Gross End {_fmt_money_usd(s.get('gross_ending_inventory_usd'))} | "
            f"Write-Down {_fmt_money_usd(s.get('lcnrv_writedown_usd'))} | "
            f"Net End {_fmt_money_usd(s.get('net_ending_inventory_usd'))} | "
            f"LIFO Res {_fmt_money_usd(s.get('lifo_reserve_usd'), signed=True)}"
        )
    if alerts:
        lines.append("")
        lines.append(f"ASC 330 Audit Alerts ({len(alerts)}):")
        for a in alerts:
            scope = a.get("sku") or "PORTFOLIO"
            lines.append(
                f"  - [{str(a.get('severity') or '').upper()}] {a.get('code')} ({scope}): {a.get('title')}"
            )
    lines.append("")
    lines.append(f"InvCost Merkle Root (RFC-6962): {merkle}")
    return "\n".join(lines) + "\n"


def _render_tax_provision_terminal(result: dict[str, Any]) -> str:
    """Render a deterministic plain-text executive terminal summary for a `taxprov-1.0` result."""
    shop = str(result.get("shop_name") or "our shop")
    tax_year = int(result.get("tax_year") or 2026)
    status = str(result.get("status") or "PROVISION_READY")
    schema = str(result.get("schema_version") or "taxprov-1.0")
    merkle = str(result.get("taxprov_merkle_root") or "")

    ps = _dict_or_empty(result.get("provision_summary"))
    rd = _dict_or_empty(result.get("rd_credit_detail"))
    est = _dict_or_empty(result.get("estimated_tax_summary"))
    q_sched = [q for q in (result.get("quarterly_schedule") or []) if isinstance(q, dict)]
    journal = [j for j in (result.get("journal_entries") or []) if isinstance(j, dict)]
    alerts = [a for a in (result.get("alerts") or []) if isinstance(a, dict)]

    def _b(flag: Any) -> str:
        return "VERIFIED" if bool(flag) else "FAILED"

    raw_comb_bps = ps.get("etr_vs_combined_bps")
    bps_str = (
        f"{'+' if int(raw_comb_bps) >= 0 else '-'}{abs(int(raw_comb_bps))} bps"
        if isinstance(raw_comb_bps, int) and not isinstance(raw_comb_bps, bool)
        else "N/A"
    )

    lines: list[str] = [
        "==============================================================================",
        f"OMNI-ONE ASC 740 CORPORATE TAX PROVISION & R&D CREDIT — {shop} (TY {tax_year})",
        "==============================================================================",
        (
            f"Status: {status} | Tax Year: {tax_year} | "
            f"Rates: Fed {_fmt_pct_opt(ps.get('federal_statutory_rate_pct'))} + "
            f"State {_fmt_pct_opt(ps.get('blended_state_rate_pct'))} "
            f"(Combined {float(ps.get('combined_statutory_rate_pct') or 0.0):.3f}%) | Schema: {schema}"
        ),
        (
            f"Schedule M-1 Bridge: Pre-Tax Book {_fmt_money_usd(ps.get('pre_tax_book_income_usd'))} | "
            f"Perm {_fmt_money_usd(ps.get('net_permanent_diff_usd'), signed=True)} | "
            f"Temp {_fmt_money_usd(ps.get('net_temporary_diff_usd'), signed=True)} -> "
            f"Taxable {_fmt_money_usd(ps.get('taxable_income_usd'))} "
            f"(Fed Taxable {_fmt_money_usd(ps.get('federal_taxable_income_usd'))})"
        ),
        (
            f"ASC 740 Provision: Current {_fmt_money_usd(ps.get('current_tax_net_usd'))} "
            f"(Gross {_fmt_money_usd(ps.get('current_tax_gross_usd'))}) + "
            f"Deferred {_fmt_money_usd(ps.get('net_deferred_tax_expense_usd'), signed=True)} = "
            f"Total {_fmt_money_usd(ps.get('total_tax_provision_usd'))} | "
            f"ETR {_fmt_pct_opt(ps.get('effective_tax_rate_pct'))} ({bps_str} vs combined) | "
            f"Net Income {_fmt_money_usd(ps.get('net_income_after_tax_usd'))}"
        ),
        (
            f"DTA/DTL & IRC §41 R&D: DTA {_fmt_money_usd(ps.get('total_dta_usd'))} / "
            f"DTL {_fmt_money_usd(ps.get('total_dtl_usd'))} | "
            f"R&D Credit {_fmt_money_usd(rd.get('gross_credit_usd'))} ({rd.get('method') or 'NONE'}, "
            f"Applied {_fmt_money_usd(rd.get('income_tax_credit_applied_current_usd'))}, "
            f"QSB Payroll {_fmt_money_usd(rd.get('qsb_payroll_offset_applied_usd'))})"
        ),
        (
            f"IRC §6655 Safe Harbor ({est.get('safe_harbor_method') or 'NONE'}): "
            f"Required {_fmt_money_usd(est.get('required_annual_safe_harbor_usd'))} | "
            f"Paid YTD {_fmt_money_usd(est.get('total_payments_made_ytd_usd'))} | "
            f"Q4 Cash Due {_fmt_money_usd(est.get('q4_cash_due_usd'))} | "
            f"Extension True-Up {_fmt_money_usd(est.get('extension_true_up_due_usd'))}"
        ),
        (
            f"5-Way 0c Proofs: M1={_b(result.get('m1_bridge_verified'))} | "
            f"Provision={_b(result.get('provision_conservation_verified'))} | "
            f"ETR={_b(result.get('etr_reconciliation_verified'))} | "
            f"Quarterly={_b(result.get('quarterly_schedule_verified'))} | "
            f"Journal={_b(result.get('journal_balanced'))} "
            f"({len(journal)} entries, DR {_fmt_money_usd(result.get('total_debits_usd'))} == CR {_fmt_money_usd(result.get('total_credits_usd'))})"
        ),
    ]
    if q_sched:
        lines.append("")
        lines.append(f"IRC §6655 Quarterly Installment Schedule ({len(q_sched)} quarters):")
        for q in q_sched:
            lines.append(
                f"  - {q.get('quarter')} ({q.get('due_date')}): "
                f"Req {_fmt_money_usd(q.get('required_usd'))} | "
                f"Paid {_fmt_money_usd(q.get('paid_usd'))} | "
                f"Rem Due {_fmt_money_usd(q.get('remaining_due_usd'))} [{q.get('status')}]"
            )
    if alerts:
        lines.append("")
        lines.append(f"ASC 740 Tax Alerts ({len(alerts)}):")
        for a in alerts:
            lines.append(
                f"  - [{str(a.get('severity') or '').upper()}] {a.get('code')} "
                f"({a.get('scope') or 'TAX_PROVISION'}): {a.get('title')}"
            )
    lines.append("")
    lines.append(f"TaxProv Merkle Root (RFC-6962): {merkle}")
    return "\n".join(lines) + "\n"


def _render_board_pack_terminal(result: dict[str, Any]) -> str:
    """Render a deterministic plain-text executive terminal summary for a `boardpack-1.0` result."""
    company = str(result.get("company_name") or "Omni-One Holdings Inc.")
    quarter = str(result.get("quarter") or "2026-Q4")
    prepared_for = str(result.get("prepared_for") or "Board of Directors & Institutional Investors")
    status = str(result.get("status") or "BOARD_READY")
    schema = str(result.get("schema_version") or "boardpack-1.0")
    score = int(result.get("governance_score") or 0)
    grade = str(result.get("governance_grade") or "F")
    merkle = str(result.get("board_pack_merkle_root") or "")

    kpis = _dict_or_empty(result.get("executive_kpis"))
    pillars = [p for p in (result.get("pillars") or []) if isinstance(p, dict)]
    resolutions = [r for r in (result.get("board_resolutions") or []) if isinstance(r, dict)]
    merkle_chain = _dict_or_empty(result.get("merkle_chain"))

    def _b(flag: Any) -> str:
        return "VERIFIED" if bool(flag) else "FAILED"

    csp_label = (
        "VERIFIED"
        if bool(result.get("strict_csp_html_verified"))
        else ("OMITTED" if not result.get("rendered_html") else "FAILED")
    )

    lines: list[str] = [
        "==============================================================================",
        f"OMNI-ONE 8-ENGINE BOARD PACK & MERKLE-OF-MERKLES GOVERNANCE — {company} ({quarter})",
        "==============================================================================",
        (
            f"Status: {status} | Grade: {grade} ({score}/100) | Quarter: {quarter} | "
            f"Prepared For: {prepared_for} | Schema: {schema}"
        ),
        (
            f"Executive KPIs: GAAP Net Rev {_fmt_money_usd(kpis.get('gaap_net_revenue_usd'))} "
            f"(EBITDA {_fmt_money_usd(kpis.get('gaap_ebitda_usd'))}) | "
            f"Consolidated Rev {_fmt_money_usd(kpis.get('consolidated_revenue_usd'))} | "
            f"ARR {_fmt_money_usd(kpis.get('arr_usd'))} (NRR {_fmt_pct_opt(kpis.get('nrr_pct'))})"
        ),
        (
            f"Capital & Risk: Treasury Cash {_fmt_money_usd(kpis.get('treasury_total_cash_usd'))} "
            f"(Pre-Sweep Uninsured {_fmt_money_usd(kpis.get('pre_sweep_uninsured_usd'))}) | "
            f"Total Debt {_fmt_money_usd(kpis.get('total_debt_usd'))} "
            f"(DSCR {_fmt_ratio_opt(kpis.get('dscr'))}) | "
            f"ASC 606 Deferred {_fmt_money_usd(kpis.get('deferred_revenue_ending_usd'))}"
        ),
        (
            f"Master Governance Proofs: SubEngines({len(pillars)}/8)={_b(result.get('all_subengines_verified'))} | "
            f"Rubric(100pt)={_b(result.get('governance_score_valid'))} | "
            f"MerkleChain(depth={int(merkle_chain.get('tree_depth') or 3)})={_b(result.get('merkle_chain_verified'))} | "
            f"StrictCSP-HTML={csp_label}"
        ),
        "",
        f"8-Pillar Governance Scorecard ({score}/100, Grade {grade}):",
    ]
    for p in pillars:
        ep = int(p.get("earned_points") or 0)
        mp = int(p.get("max_points") or 0)
        ac = int(p.get("alert_count") or 0)
        p_root = str(p.get("merkle_root") or "")[:12]
        lines.append(
            f"  - {p.get('pillar_name')} ({p.get('pillar_id')}): "
            f"{ep}/{mp} pts | {p.get('status')} | "
            f"{'PASS' if p.get('verified') else 'FAIL'} | {ac} alert(s) | root {p_root}"
        )
    if resolutions:
        lines.append("")
        lines.append(
            f"Prioritized Board Resolutions ({len(resolutions)}, "
            f"Exposure {_fmt_money_usd(kpis.get('total_resolution_exposure_usd'))}):"
        )
        for idx, res_item in enumerate(resolutions, 1):
            lines.append(
                f"  - #{int(res_item.get('rank') or idx)} [{str(res_item.get('severity') or '').upper()}] "
                f"{res_item.get('resolution_id')} ({res_item.get('pillar_id')}): "
                f"{_fmt_money_usd(res_item.get('impact_usd'))} — {res_item.get('title')} "
                f"{res_item.get('citation') or ''}"
            )
    lines.append("")
    lines.append(f"Board Pack Merkle-of-Merkles Root (RFC-6962): {merkle}")
    return "\n".join(lines) + "\n"


__all__ = [
    "OpsSidecarsMixin",
    "_render_board_pack_terminal",
    "_render_cap_table_terminal",
    "_render_debt_covenants_terminal",
    "_render_intercompany_terminal",
    "_render_inventory_costing_terminal",
    "_render_rev_rec_terminal",
    "_render_tax_provision_terminal",
    "_render_treasury_sweep_terminal",
]
