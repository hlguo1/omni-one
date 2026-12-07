"""
Omni-One Python SDK — $0 local-first client.
Works against live API (httpx) or in-process (no server needed).

  from omni_one.client import OmniOneClient
  c = OmniOneClient.local()          # in-process, no HTTP
  print(c.briefing_demo()["kpis"])   # GMV 274.00 / profit 169.09

  c = OmniOneClient("http://localhost:5003")
  c.briefing_demo(); c.scenarios_run(demo=True); c.health()
"""
from __future__ import annotations

import json
import tempfile
from pathlib import Path
from typing import Any


class OmniOneClient:
    def __init__(self, base_url: str | None = None, api_key: str | None = None, timeout: float = 30.0):
        self.base_url = (base_url or "").rstrip("/")
        self.api_key = api_key
        self.timeout = timeout

    @classmethod
    def local(cls) -> OmniOneClient:
        c = cls(base_url="")
        c._local = True  # type: ignore[attr-defined]
        return c

    @property
    def is_local(self) -> bool:
        return not self.base_url

    def _headers(self) -> dict[str, str]:
        return {"X-API-Key": self.api_key} if self.api_key else {}

    def _post(self, path: str, payload: dict[str, Any]) -> dict[str, Any]:
        import httpx

        with httpx.Client(timeout=self.timeout) as h:
            r = h.post(f"{self.base_url}{path}", json=payload, headers=self._headers())
            r.raise_for_status()
            return r.json()

    def _post_text(self, path: str, payload: dict[str, Any]) -> str:
        import httpx

        with httpx.Client(timeout=self.timeout) as h:
            r = h.post(f"{self.base_url}{path}", json=payload, headers=self._headers())
            r.raise_for_status()
            return r.text

    def _get(self, path: str) -> dict[str, Any]:
        import httpx

        with httpx.Client(timeout=self.timeout) as h:
            r = h.get(f"{self.base_url}{path}", headers=self._headers())
            r.raise_for_status()
            try:
                return r.json()
            except Exception:
                return {"text": r.text}

    def _local_close_and_proof(
        self,
        *,
        demo: bool = True,
        folder: str | Path | None = None,
        seed: int = 42,
        shop: str = "our shop",
        locale: str = "en",
    ) -> tuple[dict[str, Any], dict[str, Any]]:
        from omni_one.core.proof import GENESIS_CHAIN, build_close_proof
        from omni_one.packs.seller_close import build_daily_close
        from omni_one.packs.seller_os import (
            build_seller_briefing,
            ingest_seller_folder,
            make_seller_demo_folder,
        )
        from omni_one.packs.seller_scenarios import run_all_scenarios

        if folder and not demo:
            src = Path(str(folder)).expanduser()
            events, _ = ingest_seller_folder(src)
            c = build_daily_close(
                events,
                build_seller_briefing(events),
                run_all_scenarios(events),
                shop=shop,
                locale=locale,
                source_folder=src,
            )
            prev = str(((c.get("proof") or {}).get("chain_prev")) or GENESIS_CHAIN)
            fp = build_close_proof(c, events=events, source_folder=src, chain_prev=prev)
            return c, fp

        if folder:
            src = Path(str(folder)).expanduser()
            events, _ = ingest_seller_folder(src)
            c = build_daily_close(
                events,
                build_seller_briefing(events),
                run_all_scenarios(events),
                shop=shop,
                locale=locale,
                source_folder=src,
            )
            prev = str(((c.get("proof") or {}).get("chain_prev")) or GENESIS_CHAIN)
            fp = build_close_proof(c, events=events, source_folder=src, chain_prev=prev)
            return c, fp

        with tempfile.TemporaryDirectory(prefix="omni-sdk-demo-") as tmp:
            d = make_seller_demo_folder(Path(tmp) / "d", seed=seed)
            events, _ = ingest_seller_folder(d)
            c = build_daily_close(
                events,
                build_seller_briefing(events),
                run_all_scenarios(events),
                shop=shop,
                locale=locale,
                source_folder=d,
            )
            prev = str(((c.get("proof") or {}).get("chain_prev")) or GENESIS_CHAIN)
            fp = build_close_proof(c, events=events, source_folder=d, chain_prev=prev)
            return c, fp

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

    def verify_close(
        self,
        close: dict[str, Any] | None = None,
        proof: dict[str, Any] | None = None,
        close_dir: str | Path | None = None,
        folder: str | Path | None = None,
        expected_prev_chain: str | None = None,
        recompute: bool = False,
    ) -> dict[str, Any]:
        """Cryptographically verify a VCP close+proof bundle. Local or HTTP."""
        if self.is_local:
            from omni_one.core.proof import verify_close_bundle, verify_close_proof

            if close_dir is not None:
                return verify_close_bundle(
                    close_dir,
                    source_folder=folder,
                    expected_prev_chain=expected_prev_chain,
                    recompute=recompute,
                )
            if close is not None and proof is not None:
                return verify_close_proof(
                    close,
                    proof,
                    source_folder=folder,
                    expected_prev_chain=expected_prev_chain,
                    recompute=recompute,
                )
            raise ValueError("Provide either close_dir or (close, proof)")
        payload: dict[str, Any] = {
            "expected_prev_chain": expected_prev_chain,
            "recompute": recompute,
        }
        if close_dir is not None:
            payload["close_dir"] = str(close_dir)
        if folder is not None:
            payload["folder"] = str(folder)
        if close is not None:
            payload["close"] = close
        if proof is not None:
            payload["proof"] = proof
        return self._post("/api/v1/seller/verify", payload)

    def simulate_profit(
        self,
        demo: bool = True,
        folder: str | Path | None = None,
        seed: int = 42,
        shop: str = "our shop",
        price_change_pct: float = 5.0,
        cogs_reduction_pct: float = 10.0,
        channel_shift_to_direct_pct: float = 30.0,
        shipping_recovery_pct: float = 50.0,
        reply_rescue_rate: float = 0.70,
        elasticity: float = -0.5,
        cash_budget_usd: float | None = None,
    ) -> dict[str, Any]:
        """Counterfactual What-If profit & working-capital reorder simulator. Local or HTTP."""
        if self.is_local:
            from omni_one.packs.seller_close import build_daily_close
            from omni_one.packs.seller_os import (
                build_seller_briefing,
                ingest_seller_folder,
                make_seller_demo_folder,
            )
            from omni_one.packs.seller_scenarios import run_all_scenarios
            from omni_one.packs.unit_economics import simulate_what_if

            if demo or not folder:
                with tempfile.TemporaryDirectory() as tmp:
                    d = make_seller_demo_folder(Path(tmp) / "d", seed=seed)
                    events, _ = ingest_seller_folder(d)
                    c = build_daily_close(
                        events, build_seller_briefing(events), run_all_scenarios(events), shop=shop
                    )
            else:
                events, _ = ingest_seller_folder(Path(str(folder)))
                c = build_daily_close(
                    events, build_seller_briefing(events), run_all_scenarios(events), shop=shop
                )
            return simulate_what_if(
                events,
                c,
                price_change_pct=price_change_pct,
                cogs_reduction_pct=cogs_reduction_pct,
                channel_shift_to_direct_pct=channel_shift_to_direct_pct,
                shipping_recovery_pct=shipping_recovery_pct,
                reply_rescue_rate=reply_rescue_rate,
                elasticity=elasticity,
                cash_budget_usd=cash_budget_usd,
            )
        return self._post(
            "/api/v1/seller/simulate",
            {
                "folder": str(folder) if folder else None,
                "seed": seed,
                "shop": shop,
                "price_change_pct": price_change_pct,
                "cogs_reduction_pct": cogs_reduction_pct,
                "channel_shift_to_direct_pct": channel_shift_to_direct_pct,
                "shipping_recovery_pct": shipping_recovery_pct,
                "reply_rescue_rate": reply_rescue_rate,
                "elasticity": elasticity,
                "cash_budget_usd": cash_budget_usd,
            },
        )

    def close_history(self, shop: str = "our shop", limit: int = 30) -> dict[str, Any]:
        """Longitudinal close history, margin trend, zero-risk streak & supplier cost catalog."""
        if self.is_local:
            from omni_one.packs.close_memory import CloseMemory

            return CloseMemory().get_history(shop=shop, limit=limit)
        from urllib.parse import urlencode

        q = urlencode({"shop": shop, "limit": limit})
        return self._get(f"/api/v1/seller/history?{q}")

    # ---- v2.1 Sidecar Engines (Local + HTTP Parity) ----

    def prove_claim(
        self,
        claim_id: str = "kpi:true_profit",
        close_dir: str | Path | None = None,
        proof: dict[str, Any] | None = None,
        demo: bool = True,
        seed: int = 42,
        shop: str = "our shop",
        recipient: str = "",
    ) -> dict[str, Any]:
        """Build a zero-PII VCP selective-disclosure proof package for one claim. Local or HTTP."""
        if self.is_local:
            from omni_one.core.proof import build_close_proof
            from omni_one.packs.proof_card import build_selective_disclosure

            proof_obj: dict[str, Any]
            if proof is not None:
                proof_obj = proof
            elif close_dir is not None:
                cdir = Path(str(close_dir)).expanduser()
                p_file = cdir / "proof.json"
                c_file = cdir / "close.json"
                if p_file.exists():
                    proof_obj = json.loads(p_file.read_text(encoding="utf-8"))
                elif c_file.exists():
                    proof_obj = build_close_proof(json.loads(c_file.read_text(encoding="utf-8")))
                else:
                    raise FileNotFoundError(f"Neither proof.json nor close.json found in {cdir}")
            else:
                _, proof_obj = self._local_close_and_proof(demo=demo, seed=seed, shop=shop)
            return build_selective_disclosure(proof_obj, claim_id, recipient=recipient)

        payload: dict[str, Any] = {
            "claim_id": claim_id,
            "demo": demo,
            "seed": seed,
            "shop": shop,
            "recipient": recipient,
            "format": "json",
        }
        if close_dir is not None:
            payload["close_dir"] = str(close_dir)
        if proof is not None:
            payload["proof"] = proof
        return self._post("/api/v1/seller/prove", payload)

    def tax_cash_reserve(
        self,
        folder: str | Path | None = None,
        demo: bool = True,
        seed: int = 42,
        shop: str = "our shop",
        sales_tax_rate_pct: float = 0.0,
        income_tax_rate_pct: float = 25.0,
        cash_on_hand_usd: float | None = None,
        upcoming_bills_usd: float = 0.0,
        period_days: int = 7,
    ) -> dict[str, Any]:
        """Compute deterministic sales/income tax escrow, restock reserve & Safe-to-Spend cash. Local or HTTP."""
        if self.is_local:
            from omni_one.packs.tax_cash_reserve import compute_tax_cash_reserve

            c, _ = self._local_close_and_proof(demo=demo and folder is None, folder=folder, seed=seed, shop=shop)
            return compute_tax_cash_reserve(
                c,
                sales_tax_rate_pct=sales_tax_rate_pct,
                income_tax_rate_pct=income_tax_rate_pct,
                cash_on_hand_usd=cash_on_hand_usd,
                upcoming_bills_usd=upcoming_bills_usd,
                period_days=period_days,
            )
        return self._post(
            "/api/v1/seller/tax-reserve",
            {
                "folder": str(folder) if folder else None,
                "demo": demo,
                "seed": seed,
                "shop": shop,
                "sales_tax_rate_pct": sales_tax_rate_pct,
                "income_tax_rate_pct": income_tax_rate_pct,
                "cash_on_hand_usd": cash_on_hand_usd,
                "upcoming_bills_usd": upcoming_bills_usd,
                "period_days": period_days,
            },
        )

    def morning_digest_html(
        self,
        folder: str | Path | None = None,
        demo: bool = True,
        seed: int = 42,
        shop: str = "our shop",
        locale: str = "en",
        income_tax_rate_pct: float = 25.0,
        sales_tax_rate_pct: float = 0.0,
    ) -> str:
        """Render a zero-CDN, print-ready single-file HTML Morning Brief. Local or HTTP."""
        if self.is_local:
            from omni_one.packs.action_checklist import ActionChecklist
            from omni_one.packs.digest_html import render_morning_brief_html
            from omni_one.packs.tax_cash_reserve import compute_tax_cash_reserve

            c, fp = self._local_close_and_proof(
                demo=demo and folder is None, folder=folder, seed=seed, shop=shop, locale=locale
            )
            tax_res = compute_tax_cash_reserve(
                c,
                sales_tax_rate_pct=sales_tax_rate_pct,
                income_tax_rate_pct=income_tax_rate_pct,
            )
            ck = ActionChecklist().list_items(shop)
            return render_morning_brief_html(
                c,
                tax_reserve=tax_res,
                checklist=ck if ck.get("items") else None,
                proof=fp,
            )
        return self._post_text(
            "/api/v1/seller/digest.html",
            {
                "folder": str(folder) if folder else None,
                "demo": demo,
                "seed": seed,
                "shop": shop,
                "locale": locale,
                "income_tax_rate_pct": income_tax_rate_pct,
                "sales_tax_rate_pct": sales_tax_rate_pct,
            },
        )

    def checklist(
        self,
        action: str = "list",
        shop: str = "our shop",
        item_id: str | None = None,
        note: str = "",
        demo: bool = True,
        seed: int = 42,
        folder: str | Path | None = None,
    ) -> dict[str, Any]:
        """Manage persistent per-shop Action Done-List. Local or HTTP."""
        if self.is_local:
            from omni_one.packs.action_checklist import ActionChecklist
            from omni_one.packs.tax_cash_reserve import compute_tax_cash_reserve

            act = (action or "list").strip().lower()
            ck = ActionChecklist()
            if act == "list":
                return ck.list_items(shop)
            if act == "sync_from_close":
                c, _ = self._local_close_and_proof(
                    demo=demo and folder is None, folder=folder, seed=seed, shop=shop
                )
                return ck.sync_from_close(shop, c, tax_reserve=compute_tax_cash_reserve(c))
            if act == "mark_done":
                if not item_id:
                    raise ValueError("item_id is required for mark_done")
                return ck.mark_done(shop, item_id, note=note)
            if act == "mark_open":
                if not item_id:
                    raise ValueError("item_id is required for mark_open")
                return ck.mark_open(shop, item_id)
            if act == "clear":
                return ck.clear(shop)
            raise ValueError(f"Unsupported action {action!r}")

        return self._post(
            "/api/v1/seller/checklist",
            {
                "action": action,
                "shop": shop,
                "item_id": item_id,
                "note": note,
                "demo": demo,
                "seed": seed,
                "folder": str(folder) if folder else None,
            },
        )

    # ---- v2.2 Ledger & Close Diff Engines (Local + HTTP Parity) ----

    def accounting_ledger(
        self,
        demo: bool = True,
        close: dict[str, Any] | None = None,
        close_path: str | Path | None = None,
        folder: str | Path | None = None,
        seed: int = 42,
        shop: str = "",
        income_tax_rate_pct: float = 25.0,
        sales_tax_rate_pct: float = 0.0,
        include_tax_entries: bool = True,
        currency: str = "USD",
        format: str = "json",
    ) -> dict[str, Any] | str:
        """Build a balanced double-entry general ledger journal (JSON, QBO CSV, Xero CSV, or Beancount). Local or HTTP."""
        fmt = (format or "json").strip().lower()
        if fmt not in {"json", "qbo", "xero", "beancount"}:
            raise ValueError(f"Unsupported ledger format {fmt!r}. Use json|qbo|xero|beancount.")

        if self.is_local:
            from omni_one.packs.accounting_ledger import (
                build_double_entry_journal,
                journal_to_beancount,
                journal_to_qbo_csv,
                journal_to_xero_csv,
            )
            from omni_one.packs.tax_cash_reserve import compute_tax_cash_reserve

            if close is not None:
                close_obj = close
            elif close_path is not None:
                p = Path(str(close_path)).expanduser()
                c_file = p / "close.json" if p.is_dir() else p
                close_obj = json.loads(c_file.read_text(encoding="utf-8"))
            else:
                close_obj, _ = self._local_close_and_proof(
                    demo=demo and folder is None,
                    folder=folder,
                    seed=seed,
                    shop=shop or "our shop",
                )

            tax_res = (
                compute_tax_cash_reserve(
                    close_obj,
                    sales_tax_rate_pct=sales_tax_rate_pct,
                    income_tax_rate_pct=income_tax_rate_pct,
                )
                if include_tax_entries
                else None
            )
            journal = build_double_entry_journal(
                close_obj,
                tax_reserve=tax_res,
                shop=shop,
                include_tax_entries=include_tax_entries,
                currency=currency,
            )
            if fmt == "json":
                return journal
            if fmt == "qbo":
                return journal_to_qbo_csv(journal)
            if fmt == "xero":
                return journal_to_xero_csv(journal)
            return journal_to_beancount(journal)

        payload: dict[str, Any] = {
            "demo": demo,
            "seed": seed,
            "income_tax_rate_pct": income_tax_rate_pct,
            "sales_tax_rate_pct": sales_tax_rate_pct,
            "include_tax_entries": include_tax_entries,
            "currency": currency,
            "format": fmt,
        }
        if shop:
            payload["shop"] = shop
        if close is not None:
            payload["close"] = close
        if close_path is not None:
            payload["close_path"] = str(close_path)
        if folder is not None:
            payload["folder"] = str(folder)
        if fmt == "json":
            return self._post("/api/v1/seller/ledger", payload)
        return self._post_text("/api/v1/seller/ledger", payload)

    def diff_closes(
        self,
        close_a: dict[str, Any] | None = None,
        close_b: dict[str, Any] | None = None,
        path_a: str | Path | None = None,
        path_b: str | Path | None = None,
        demo: bool = True,
        label_a: str = "",
        label_b: str = "",
        format: str = "json",
    ) -> dict[str, Any] | str:
        """Compare two close bundles (JSON variance bridge, Markdown, or terminal diff). Local or HTTP."""
        fmt = (format or "json").strip().lower()
        if fmt not in {"json", "markdown", "terminal"}:
            raise ValueError(f"Unsupported diff format {fmt!r}. Use json|markdown|terminal.")

        if self.is_local:
            from omni_one.packs.close_diff import (
                diff_closes as _diff_closes,
            )
            from omni_one.packs.close_diff import (
                make_demo_diff_pair,
                render_diff_markdown,
                render_diff_terminal,
            )

            def _load_local(raw: str | Path) -> dict[str, Any]:
                p = Path(str(raw)).expanduser()
                c_file = p / "close.json" if p.is_dir() else p
                return json.loads(c_file.read_text(encoding="utf-8"))

            has_a = close_a is not None or path_a is not None
            has_b = close_b is not None or path_b is not None
            if has_a or has_b:
                if not (has_a and has_b):
                    raise ValueError("Provide both close_a/path_a and close_b/path_b, or set demo=True.")
                ca = close_a if close_a is not None else _load_local(path_a)  # type: ignore[arg-type]
                cb = close_b if close_b is not None else _load_local(path_b)  # type: ignore[arg-type]
            elif demo:
                ca, cb = make_demo_diff_pair()
            else:
                raise ValueError("Provide both close_a/path_a and close_b/path_b, or set demo=True.")

            res = _diff_closes(ca, cb, label_a=label_a, label_b=label_b)
            if fmt == "json":
                return res
            if fmt == "markdown":
                return render_diff_markdown(res)
            return render_diff_terminal(res)

        payload: dict[str, Any] = {
            "demo": demo,
            "label_a": label_a,
            "label_b": label_b,
            "format": fmt,
        }
        if close_a is not None:
            payload["close_a"] = close_a
        if close_b is not None:
            payload["close_b"] = close_b
        if path_a is not None:
            payload["path_a"] = str(path_a)
        if path_b is not None:
            payload["path_b"] = str(path_b)
        if fmt == "json":
            return self._post("/api/v1/seller/diff", payload)
        return self._post_text("/api/v1/seller/diff", payload)

    # ---- v2.3 Audit Packet & Multi-Currency FX Engines (Local + HTTP Parity) ----

    def audit_packet(
        self,
        *,
        close: dict[str, Any] | None = None,
        proof: dict[str, Any] | None = None,
        demo: bool = True,
        seed: int = 42,
        shop: str = "our shop",
        disclosure_claim_id: str = "kpi:true_profit",
        income_tax_rate_pct: float = 25.0,
        out_dir: str | Path | None = None,
        write_zip: bool = False,
        zip_path: str | Path | None = None,
        include_zip_b64: bool = False,
    ) -> dict[str, Any]:
        """Build a self-verifying CPA & SBA-lender audit packet. Local or HTTP."""
        shop_arg = shop if (close is None or shop != "our shop") else None
        if self.is_local:
            from omni_one.core.proof import GENESIS_CHAIN, build_close_proof
            from omni_one.packs.audit_packet import build_audit_packet
            from omni_one.packs.tax_cash_reserve import compute_tax_cash_reserve

            if close is not None:
                close_obj = close
                candidate_proof = proof if isinstance(proof, dict) else close_obj.get("full_proof")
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
            else:
                close_obj, proof_obj = self._local_close_and_proof(
                    demo=demo,
                    seed=seed,
                    shop=shop,
                )

            tax_res = compute_tax_cash_reserve(
                close_obj,
                income_tax_rate_pct=income_tax_rate_pct,
            )
            return build_audit_packet(
                close_obj,
                proof_obj,
                tax_reserve=tax_res,
                disclosure_claim_id=disclosure_claim_id,
                shop=shop_arg,
                out_dir=out_dir,
                write_zip=write_zip,
                zip_path=zip_path,
                include_zip_b64=include_zip_b64,
            )

        payload: dict[str, Any] = {
            "demo": demo,
            "seed": seed,
            "disclosure_claim_id": disclosure_claim_id,
            "income_tax_rate_pct": income_tax_rate_pct,
            "format": "json",
            "include_zip_b64": include_zip_b64,
        }
        if shop_arg is not None:
            payload["shop"] = shop_arg
        if close is not None:
            payload["close"] = close
        if proof is not None:
            payload["proof"] = proof
        return self._post("/api/v1/seller/audit-packet", payload)

    def verify_audit_packet(self, target: str | Path) -> dict[str, Any]:
        """Independently verify an audit packet directory or .zip archive locally."""
        from omni_one.packs.audit_packet import verify_audit_packet as _verify_audit_packet

        return _verify_audit_packet(target)

    def fx_normalize(
        self,
        *,
        close: dict[str, Any] | None = None,
        demo: bool = True,
        seed: int = 42,
        shop: str = "our shop",
        base_currency: str = "USD",
        source_currency: str = "USD",
        component_currencies: dict[str, str] | None = None,
        rates: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """Normalize a Daily Close into `base_currency` with exact Decimal arithmetic. Local or HTTP."""
        if self.is_local:
            from omni_one.packs.fx_normalize import normalize_close_currency

            if close is not None:
                close_obj = close
            else:
                close_obj, _ = self._local_close_and_proof(
                    demo=demo,
                    seed=seed,
                    shop=shop,
                )
            return normalize_close_currency(
                close_obj,
                base_currency=base_currency,
                source_currency=source_currency,
                component_currencies=component_currencies,
                rates=rates,
            )

        payload: dict[str, Any] = {
            "demo": demo,
            "seed": seed,
            "shop": shop,
            "base_currency": base_currency,
            "source_currency": source_currency,
        }
        if close is not None:
            payload["close"] = close
        if component_currencies is not None:
            payload["component_currencies"] = component_currencies
        if rates is not None:
            payload["rates"] = rates
        return self._post("/api/v1/seller/fx", payload)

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
        import math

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
