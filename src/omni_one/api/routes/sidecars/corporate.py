"""Omni-One REST API corporate finance, tax, VCP proof, ledger, treasury & FP&A routes."""
from __future__ import annotations

import json
import re
from typing import Any

from fastapi import Body, FastAPI, HTTPException
from fastapi.responses import HTMLResponse, PlainTextResponse, Response

from omni_one.api.routes.meta import bump
from omni_one.api.routes.sidecars.common import (
    _load_close_from_path_for_api,
    _resolve_close_and_proof_for_api,
    _resolve_folder_or_400,
)


def mount_corporate_sidecar_routes(app: FastAPI) -> None:
    """Register VCP proof/verify, ledger, tax, CFO brief, payouts, statements & FP&A routes onto `app`."""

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
        expected_chain = payload.get("expected_chain_hash")
        recompute = bool(payload.get("recompute", False))

        if close_dir:
            cdir = _resolve_folder_or_400(str(close_dir))
            sdir = _resolve_folder_or_400(str(source_folder)) if source_folder else None
            res = verify_close_bundle(
                cdir,
                source_folder=sdir,
                expected_prev_chain=expected_prev,
                recompute=recompute,
                expected_chain_hash=expected_chain,
            )
            bump("close_verifies_total")
            return res

        close_obj = payload.get("close")
        proof_obj = payload.get("proof")
        if isinstance(close_obj, dict) and isinstance(proof_obj, dict):
            res = verify_close_proof(
                close_obj,
                proof_obj,
                expected_prev_chain=expected_prev,
                expected_chain_hash=expected_chain,
            )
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


__all__ = ["mount_corporate_sidecar_routes"]
