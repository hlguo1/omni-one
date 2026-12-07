"""Omni-One Python SDK core Seller OS workflows & 12 domain closes mixin."""
from __future__ import annotations

import tempfile
from pathlib import Path
from typing import Any

from omni_one.sdk.transport import OmniOneTransportBase


class CoreClosesMixin(OmniOneTransportBase):
    """Seller OS briefing/scenarios/ops, daily close, 10 domain closes, and auto sniffer."""

    # ---- Seller OS ----
    def briefing_demo(self, seed: int = 42) -> dict[str, Any]:
        if self.is_local:
            from omni_one.packs.seller_os import (
                build_seller_briefing,
                ingest_seller_folder,
                make_seller_demo_folder,
            )

            with tempfile.TemporaryDirectory() as tmp:
                d = make_seller_demo_folder(Path(tmp) / "d", seed=seed)
                events, _ = ingest_seller_folder(d)
                return build_seller_briefing(events)
        return self._post("/api/v1/seller/briefing", {"demo": True, "seed": seed})

    def briefing_folder(self, folder: str | Path, seed: int = 42) -> dict[str, Any]:
        if self.is_local:
            from omni_one.packs.seller_os import build_seller_briefing, ingest_seller_folder

            events, report = ingest_seller_folder(Path(folder))
            b = build_seller_briefing(events)
            b["ingest_report"].update(report)
            return b
        return self._post("/api/v1/seller/briefing", {"folder": str(folder), "seed": seed})

    def scenarios_run(self, demo: bool = True, folder: str | None = None, seed: int = 42) -> dict[str, Any]:
        if self.is_local:
            from omni_one.packs.seller_os import ingest_seller_folder, make_seller_demo_folder
            from omni_one.packs.seller_scenarios import run_all_scenarios

            if demo or not folder:
                with tempfile.TemporaryDirectory() as tmp:
                    d = make_seller_demo_folder(Path(tmp) / "d", seed=seed)
                    events, _ = ingest_seller_folder(d)
                    return run_all_scenarios(events)
            events, _ = ingest_seller_folder(Path(str(folder)))
            return run_all_scenarios(events)
        return self._post("/api/v1/seller/scenarios/run", {"demo": demo, "folder": folder, "seed": seed})

    def operations(self, seed: int = 42) -> dict[str, Any]:
        if self.is_local:
            from omni_one.engine.governance import AuditLog, ingest_workshop
            from omni_one.engine.ontology import ObjectTypeDef, Ontology, PropertyDef
            from omni_one.engine.workshop import WorkshopApp
            from omni_one.packs.seller_os import (
                build_seller_briefing,
                ingest_seller_folder,
                make_seller_demo_folder,
            )

            with tempfile.TemporaryDirectory() as tmp:
                d = make_seller_demo_folder(Path(tmp) / "d", seed=seed)
                events, _ = ingest_seller_folder(d)
                b = build_seller_briefing(events)
                onto = Ontology("sdk")
                onto.define_object_type(
                    ObjectTypeDef(
                        api_name="Product",
                        display_name="Product",
                        primary_key="sku",
                        title_property="name",
                        properties=[PropertyDef(name="sku", type="string", required=True)],
                    )
                )
                wapp = WorkshopApp(onto, "sdk")
                audit = AuditLog("sdk")
                ingest_workshop(audit, wapp)
                return {"briefing_kpis": b["kpis"], "workshop": wapp.stats(), "governance": audit.stats()}
        return self._post("/api/v1/seller/operations", {"demo": True, "seed": seed})

    def analyze(self, records: list[dict[str, Any]]) -> dict[str, Any]:
        if self.is_local:
            from omni_one.core.cache import SemanticCache
            from omni_one.core.data_processing_pipeline import MultiLayerDataPipeline
            from omni_one.core.model_router import ModelRouter

            pipe = MultiLayerDataPipeline(model_router=ModelRouter(), cache=SemanticCache())
            pipe.process_batch(records)
            return {"records_processed": len(records), "metrics": pipe.get_metrics_summary()}
        return self._post("/api/v1/analyze", {"records": records})

    def health(self) -> dict[str, Any]:
        if self.is_local:
            return {"status": "alive", "mode": "local", "service": "omni-one"}
        return self._get("/health")

    def export_csv(self, demo: bool = True, folder: str | None = None, seed: int = 42) -> str:
        b = self.briefing_demo(seed) if (demo or not folder) else self.briefing_folder(str(folder), seed)
        from omni_one.packs.seller_export import briefing_to_csv

        return briefing_to_csv(b)

    def close(
        self,
        demo: bool = True,
        folder: str | None = None,
        seed: int = 42,
        shop: str = "our shop",
        locale: str = "en",
    ) -> dict[str, Any]:
        """Daily Close bundle (profit, reorder+PO, reply drafts, leaks). Local or HTTP."""
        if self.is_local:
            from omni_one.packs.seller_close import build_daily_close
            from omni_one.packs.seller_os import (
                build_seller_briefing,
                ingest_seller_folder,
                make_seller_demo_folder,
            )
            from omni_one.packs.seller_scenarios import run_all_scenarios

            if demo or not folder:
                with tempfile.TemporaryDirectory() as tmp:
                    d = make_seller_demo_folder(Path(tmp) / "d", seed=seed)
                    events, _ = ingest_seller_folder(d)
                    b = build_seller_briefing(events)
                    scen = run_all_scenarios(events)
                    return build_daily_close(events, b, scen, shop=shop, locale=locale)
            events, _ = ingest_seller_folder(Path(str(folder)))
            b = build_seller_briefing(events)
            scen = run_all_scenarios(events)
            return build_daily_close(events, b, scen, shop=shop, locale=locale)
        return self._post(
            "/api/v1/seller/close",
            {"demo": demo, "folder": folder, "seed": seed, "shop": shop, "locale": locale},
        )

    def pipeline_close(self, seed: int = 42) -> dict[str, Any]:
        """Pipeline evidence+cost+verdict bundle. Local or HTTP."""
        if self.is_local:
            from omni_one.packs.pipeline_close import DEMO_RECORDS, build_pipeline_close

            return build_pipeline_close(DEMO_RECORDS(seed))
        return self._post("/api/v1/pipeline/close", {"seed": seed})

    def vision_close(self, image_bytes: bytes | None = None, filename: str = "demo_receipt.png") -> dict[str, Any]:
        """Vision OCR+numbers+COGS bundle. Local bytes or HTTP demo bundle (uploads: use vision_analyze)."""
        if self.is_local:
            from omni_one.packs.vision_close import build_vision_close, make_demo_image

            data = image_bytes or make_demo_image("receipt")
            return build_vision_close(data, filename=filename or "demo_receipt.png")
        if image_bytes:
            from omni_one.packs.vision_close import build_vision_close as _b

            return _b(image_bytes, filename=filename or "upload.png")
        return self._post("/api/v1/vision/close", {})

    def micro_close(
        self,
        demo: bool = True,
        seed: int = 42,
        shop: str = "Maya's Tacos",
        locale: str = "en",
    ) -> dict[str, Any]:
        """Micro-biz daily ritual bundle. Local or HTTP."""
        if self.is_local:
            from omni_one.packs._labs.micro_biz import build_briefing, ingest_folder, make_demo_folder
            from omni_one.packs.micro_close import build_micro_close

            with tempfile.TemporaryDirectory() as tmp:
                d = make_demo_folder(Path(tmp) / "m", seed=seed)
                events, _ = ingest_folder(d)
                return build_micro_close(events, build_briefing(events), shop=shop, locale=locale)
        return self._post("/api/v1/micro/close", {"demo": demo, "seed": seed, "shop": shop, "locale": locale})

    def revops_close(self, n: int = 20, seed: int = 42) -> dict[str, Any]:
        """RevOps pipeline-review bundle. Local or HTTP."""
        if self.is_local:
            from omni_one.packs.revops_close import build_revops_close

            return build_revops_close(None, n=n, seed=seed)
        return self._post("/api/v1/revenue/close", {"n": n, "seed": seed})

    def ops_close(self, seed: int = 42, namespace: str = "ops-daily") -> dict[str, Any]:
        """Methodology-loop bundle (foundry->audit, verified). Local or HTTP."""
        if self.is_local:
            from omni_one.packs.ops_close import build_ops_close
            from omni_one.packs.seller_os import (
                build_seller_briefing,
                ingest_seller_folder,
                make_seller_demo_folder,
            )
            from omni_one.packs.seller_scenarios import run_all_scenarios

            with tempfile.TemporaryDirectory() as tmp:
                d = make_seller_demo_folder(Path(tmp) / "d", seed=seed)
                events, _ = ingest_seller_folder(d)
                return build_ops_close(
                    events, build_seller_briefing(events), run_all_scenarios(events), namespace=namespace
                )
        return self._post("/api/v1/ops/close", {"seed": seed, "namespace": namespace})

    def returns_close(self, seed: int = 42) -> dict[str, Any]:
        """Refund leaks + restock + drafts. Local or HTTP."""
        if self.is_local:
            from omni_one.packs.returns_close import DEMO_RETURNS, build_returns_close

            return build_returns_close(DEMO_RETURNS(seed))
        return self._post("/api/v1/returns/close", {"seed": seed})

    def cashflow_close(self, seed: int = 42) -> dict[str, Any]:
        """Payouts in, bills out, runway. Local or HTTP."""
        if self.is_local:
            from omni_one.packs.cashflow_close import build_cashflow_close

            return build_cashflow_close(None, None, seed=seed)
        return self._post("/api/v1/cashflow/close", {"seed": seed})

    def reputation_close(self, seed: int = 42, shop: str = "our shop") -> dict[str, Any]:
        """Reply queue + star repair. Local or HTTP."""
        if self.is_local:
            from omni_one.packs.reputation_close import DEMO_REVIEWS, build_reputation_close

            return build_reputation_close(DEMO_REVIEWS(seed), seed=seed, shop=shop)
        return self._post("/api/v1/reputation/close", {"seed": seed, "shop": shop})

    def forecast_close(self, seed: int = 42) -> dict[str, Any]:
        """Stockout dates + safety stock + PO. Local or HTTP."""
        if self.is_local:
            from omni_one.packs.forecast_close import DEMO_SKUS, build_forecast_close

            return build_forecast_close(DEMO_SKUS(seed), seed=seed)
        return self._post("/api/v1/forecast/close", {"seed": seed})

    def rollup_close(self, seed: int = 42) -> dict[str, Any]:
        """Portfolio ranking + cross-shop plays. Local or HTTP."""
        if self.is_local:
            from omni_one.packs.rollup_close import DEMO_SHOPS, build_rollup_close

            return build_rollup_close(DEMO_SHOPS(seed), seed=seed)
        return self._post("/api/v1/rollup/close", {"seed": seed})

    def auto(
        self,
        folder: str | None = None,
        seed: int = 42,
        shop: str = "our shop",
        deep: bool = False,
    ) -> dict[str, Any]:
        """Sniff folder -> run the right closes -> plan + headlines. Local or HTTP."""
        if self.is_local:
            from omni_one.packs.auto_close import run_auto

            with tempfile.TemporaryDirectory(prefix="omni-auto-") as tmp:
                return run_auto(folder, out=tmp, seed=seed, shop=shop, deep=deep)
        return self._post("/api/v1/auto/close", {"folder": folder, "seed": seed, "shop": shop, "deep": deep})


__all__ = [
    "CoreClosesMixin",
]
