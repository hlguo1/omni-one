"""Omni-One Python SDK corporate finance, tax, treasury & accounting operations mixin (portfolio, runway, tax-season, CFO brief, subscriptions, nexus, payouts, chargebacks, 3-statements, AR aging, BvA, payroll)."""
from __future__ import annotations

from pathlib import Path
from typing import Any

from omni_one.sdk.transport import OmniOneTransportBase


class CorporateOpsMixin(OmniOneTransportBase):
    """Corporate accounting, FP&A, tax compliance, payouts, payroll & CFO brief SDK methods."""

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


__all__ = ["CorporateOpsMixin"]
