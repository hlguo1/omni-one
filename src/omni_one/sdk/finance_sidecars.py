"""Omni-One Python SDK v2.0-v2.3 finance, proof, ledger, audit-packet & FX sidecars mixin."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from omni_one.sdk.transport import OmniOneTransportBase


class FinanceSidecarsMixin(OmniOneTransportBase):
    """VCP proof verification, profit simulation, close memory, selective disclosure, tax reserve, digest, checklist, ledger, diff, audit packets & FX."""

    def verify_close(
        self,
        close: dict[str, Any] | None = None,
        proof: dict[str, Any] | None = None,
        close_dir: str | Path | None = None,
        folder: str | Path | None = None,
        expected_prev_chain: str | None = None,
        recompute: bool = False,
        expected_chain_hash: str | None = None,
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
                    expected_chain_hash=expected_chain_hash,
                )
            if close is not None and proof is not None:
                return verify_close_proof(
                    close,
                    proof,
                    source_folder=folder,
                    expected_prev_chain=expected_prev_chain,
                    recompute=recompute,
                    expected_chain_hash=expected_chain_hash,
                )
            raise ValueError("Provide either close_dir or (close, proof)")
        payload: dict[str, Any] = {
            "expected_prev_chain": expected_prev_chain,
            "recompute": recompute,
        }
        if expected_chain_hash is not None:
            payload["expected_chain_hash"] = expected_chain_hash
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
            import tempfile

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
                if close_a is not None:
                    ca = close_a
                else:
                    assert path_a is not None
                    ca = _load_local(path_a)
                if close_b is not None:
                    cb = close_b
                else:
                    assert path_b is not None
                    cb = _load_local(path_b)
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


__all__ = [
    "FinanceSidecarsMixin",
]
