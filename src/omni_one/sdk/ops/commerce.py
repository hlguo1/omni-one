"""Omni-One Python SDK commerce & storefront operations mixin (sentinel, notify, fees, cohorts, pricing, landed-cost, dead-stock, ad-ROAS, rebalance, promos, suppliers, shipping)."""
from __future__ import annotations

import math
from pathlib import Path
from typing import Any

from omni_one.sdk.transport import OmniOneTransportBase


class CommerceOpsMixin(OmniOneTransportBase):
    """Storefront operations, pricing, merchandising, inventory, marketing & fulfillment SDK methods."""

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


__all__ = ["CommerceOpsMixin"]
