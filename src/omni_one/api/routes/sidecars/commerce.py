"""Omni-One REST API Seller OS core close, upload, digest, checklist & commerce ops routes."""
from __future__ import annotations

import math
import tempfile
from pathlib import Path
from typing import Any

from fastapi import Body, FastAPI, File, Form, HTTPException, Query, UploadFile
from fastapi.responses import HTMLResponse, PlainTextResponse, Response

from omni_one.api.routes.meta import bump
from omni_one.api.routes.sidecars.common import (
    _UPLOAD_ALLOWED_EXT,
    _UPLOAD_MAX_FILE_BYTES,
    _UPLOAD_MAX_FILES,
    _UPLOAD_MAX_TOTAL_BYTES,
    _parse_format,
    _parse_seed,
    _resolve_close_and_proof_for_api,
    _resolve_folder_or_400,
    _safe_upload_name,
)


def mount_commerce_sidecar_routes(app: FastAPI) -> None:
    """Register Seller OS daily close, digest, checklist, simulation & commerce ops routes onto `app`."""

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

        seed = _parse_seed(payload)
        fmt = _parse_format(payload, "rebalance")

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

        seed = _parse_seed(payload)
        fmt = _parse_format(payload, "promo-audit")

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

        seed = _parse_seed(payload)
        fmt = _parse_format(payload, "suppliers")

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

        seed = _parse_seed(payload)
        fmt = _parse_format(payload, "shipping-audit")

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


__all__ = ["mount_commerce_sidecar_routes"]
