"""
Omni-One REST API domain close routes (`/api/v1/{domain}/close` + `/api/v1/auto/close`).

Registers all 11 non-seller domain close endpoints (pipeline, vision, micro,
revenue, ops, returns, cashflow, reputation, forecast, rollup, auto) in
canonical order. $0, offline-first.
"""
from __future__ import annotations

import tempfile
from pathlib import Path

from fastapi import FastAPI

from omni_one.api.routes.meta import bump


def mount_domain_close_routes(app: FastAPI) -> None:
    """Register all 11 domain close routes + `/api/v1/auto/close` onto `app`."""

    @app.post("/api/v1/pipeline/close", tags=["Ops"], summary="PIPELINE CLOSE: evidence + cost + verdict ($0)")
    async def pipeline_close(payload: dict) -> dict:
        from omni_one.packs.pipeline_close import DEMO_RECORDS, build_pipeline_close

        c = build_pipeline_close(DEMO_RECORDS(int(payload.get("seed", 42))))
        bump("pipeline_closes_total")
        return c

    @app.post("/api/v1/vision/close", tags=["Vision"], summary="VISION CLOSE: photo -> OCR + COGS + evidence ($0)")
    async def vision_close(payload: dict) -> dict:
        """Demo bundle (no upload). For uploads use POST /api/v1/vision/analyze."""
        from omni_one.packs.vision_close import build_vision_close, make_demo_image

        c = build_vision_close(make_demo_image("receipt"), filename="demo_receipt.png")
        bump("vision_closes_total")
        return c

    @app.post("/api/v1/micro/close", tags=["Verticals"], summary="MICRO CLOSE: taco-shop ritual ($0)")
    async def micro_close(payload: dict) -> dict:
        from omni_one.packs._labs.micro_biz import build_briefing, ingest_folder, make_demo_folder
        from omni_one.packs.micro_close import build_micro_close

        seed = int(payload.get("seed", 42))
        with tempfile.TemporaryDirectory() as tmp:
            d = make_demo_folder(Path(tmp) / "m", seed=seed)
            events, _ = ingest_folder(d)
            c = build_micro_close(
                events, build_briefing(events),
                shop=str(payload.get("shop", "Maya's Tacos")),
                locale=str(payload.get("locale", "en")),
            )
            bump("micro_closes_total")
            return c

    @app.post("/api/v1/revenue/close", tags=["Verticals"], summary="REVOPS CLOSE: pipeline review ($0)")
    async def revenue_close(payload: dict) -> dict:
        from omni_one.packs.revops_close import build_revops_close

        c = build_revops_close(None, n=int(payload.get("n", 20)), seed=int(payload.get("seed", 42)))
        bump("revops_closes_total")
        return c

    @app.post("/api/v1/ops/close", tags=["Ops"], summary="OPS CLOSE: methodology loop bundle ($0)")
    async def ops_close(payload: dict) -> dict:
        from omni_one.packs.ops_close import build_ops_close
        from omni_one.packs.seller_os import (
            build_seller_briefing,
            ingest_seller_folder,
            make_seller_demo_folder,
        )
        from omni_one.packs.seller_scenarios import run_all_scenarios

        seed = int(payload.get("seed", 42))
        with tempfile.TemporaryDirectory() as tmp:
            d = make_seller_demo_folder(Path(tmp) / "d", seed=seed)
            events, _ = ingest_seller_folder(d)
            c = build_ops_close(
                events, build_seller_briefing(events), run_all_scenarios(events),
                namespace=str(payload.get("namespace", "ops-daily")),
            )
            bump("ops_closes_total")
            return c

    @app.post("/api/v1/returns/close", tags=["Verticals"], summary="RETURNS CLOSE: refund leaks + restock ($0)")
    async def returns_close(payload: dict) -> dict:
        from omni_one.packs.returns_close import DEMO_RETURNS, build_returns_close

        c = build_returns_close(DEMO_RETURNS(int(payload.get("seed", 42))))
        bump("returns_closes_total")
        return c

    @app.post("/api/v1/cashflow/close", tags=["Verticals"], summary="CASHFLOW CLOSE: payouts + runway ($0)")
    async def cashflow_close(payload: dict) -> dict:
        from omni_one.packs.cashflow_close import build_cashflow_close

        c = build_cashflow_close(None, None, seed=int(payload.get("seed", 42)))
        bump("cashflow_closes_total")
        return c

    @app.post("/api/v1/reputation/close", tags=["Verticals"], summary="REPUTATION CLOSE: reply queue ($0)")
    async def reputation_close(payload: dict) -> dict:
        from omni_one.packs.reputation_close import DEMO_REVIEWS, build_reputation_close

        c = build_reputation_close(
            DEMO_REVIEWS(int(payload.get("seed", 42))),
            seed=int(payload.get("seed", 42)),
            shop=str(payload.get("shop", "our shop")),
        )
        bump("reputation_closes_total")
        return c

    @app.post("/api/v1/forecast/close", tags=["Verticals"], summary="FORECAST CLOSE: stockouts + PO ($0)")
    async def forecast_close(payload: dict) -> dict:
        from omni_one.packs.forecast_close import DEMO_SKUS, build_forecast_close

        c = build_forecast_close(DEMO_SKUS(int(payload.get("seed", 42))), seed=int(payload.get("seed", 42)))
        bump("forecast_closes_total")
        return c

    @app.post("/api/v1/rollup/close", tags=["Verticals"], summary="ROLLUP CLOSE: portfolio ranking ($0)")
    async def rollup_close(payload: dict) -> dict:
        from omni_one.packs.rollup_close import DEMO_SHOPS, build_rollup_close

        c = build_rollup_close(DEMO_SHOPS(int(payload.get("seed", 42))), seed=int(payload.get("seed", 42)))
        bump("rollup_closes_total")
        return c

    @app.post("/api/v1/auto/close", tags=["Ops"], summary="AUTO: sniff folder -> run the right closes ($0)")
    async def auto_close(payload: dict) -> dict:
        from omni_one.packs.auto_close import run_auto

        folder = payload.get("folder")
        with tempfile.TemporaryDirectory(prefix="omni-auto-") as tmp:
            s = run_auto(
                folder,
                out=tmp,
                seed=int(payload.get("seed", 42)),
                shop=str(payload.get("shop", "our shop")),
                deep=bool(payload.get("deep", False)),
            )
        bump("auto_runs_total")
        return s


__all__ = ["mount_domain_close_routes"]
