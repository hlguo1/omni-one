"""MCP tool handlers and explicit JSON Schemas for Omni-One v4.0 (60 tools)."""
from __future__ import annotations

import base64
import contextlib
import hashlib
import json
import math
import tempfile
from collections.abc import Callable
from datetime import date as _date
from pathlib import Path
from typing import Any

from omni_one.mcp.common import (
    _build_demo_close_and_proof,
    _load_close_from_path,
    _load_or_build_close_and_proof,
    _resolve_safe_out_dir,
    _resolve_safe_out_path,
    _resolve_safe_verify_target,
    _strip_binary_blobs,
    _trim,
)
from omni_one.packs.cash_runway import SUPPORTED_SUPPLIER_TERMS
from omni_one.packs.fx_normalize import SUPPORTED_CURRENCIES
from omni_one.packs.landed_cost import SUPPORTED_ALLOCATION_BASES
from omni_one.packs.notify_formats import SUPPORTED_CHANNELS

_SUPPORTED_CURRENCY_CODES: list[str] = sorted(SUPPORTED_CURRENCIES)
_SUPPORTED_NOTIFY_CHANNELS: list[str] = list(SUPPORTED_CHANNELS)
_SUPPORTED_SUPPLIER_TERMS: list[str] = list(SUPPORTED_SUPPLIER_TERMS)
_SUPPORTED_ALLOCATION_BASES: list[str] = list(SUPPORTED_ALLOCATION_BASES)


def tool_seller_briefing(args: dict[str, Any]) -> dict[str, Any]:
    seed = int(args.get("seed", 42))
    folder = args.get("folder")
    from omni_one.packs.seller_os import (
        build_seller_briefing,
        ingest_seller_folder,
        make_seller_demo_folder,
    )

    if args.get("demo", True) and not folder:
        with tempfile.TemporaryDirectory() as tmp:
            d = make_seller_demo_folder(Path(tmp) / "d", seed=seed)
            events, report = ingest_seller_folder(d)
            b = build_seller_briefing(events)
            b["ingest_report"].update(report)
            b["ingest_report"]["demo"] = True
            return _trim(b)
    from omni_one.infra.security import resolve_seller_folder

    p = resolve_seller_folder(str(folder))
    events, report = ingest_seller_folder(p)
    b = build_seller_briefing(events)
    b["ingest_report"].update(report)
    return _trim(b)


def tool_seller_scenarios(args: dict[str, Any]) -> dict[str, Any]:
    seed = int(args.get("seed", 42))
    folder = args.get("folder")
    from omni_one.packs.seller_os import ingest_seller_folder, make_seller_demo_folder
    from omni_one.packs.seller_scenarios import run_all_scenarios

    if folder:
        from omni_one.infra.security import resolve_seller_folder

        events, _ = ingest_seller_folder(resolve_seller_folder(str(folder)))
    else:
        with tempfile.TemporaryDirectory() as tmp:
            d = make_seller_demo_folder(Path(tmp) / "d", seed=seed)
            events, _ = ingest_seller_folder(d)
    scen = run_all_scenarios(events)
    scen["decisions"] = scen["decisions"][:20]
    return scen


def tool_seller_operations(args: dict[str, Any]) -> dict[str, Any]:
    seed = int(args.get("seed", 42))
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
        onto = Ontology("mcp")
        onto.define_object_type(
            ObjectTypeDef(
                api_name="Product",
                display_name="Product",
                primary_key="sku",
                title_property="name",
                properties=[PropertyDef(name="sku", type="string", required=True)],
            )
        )
        wapp = WorkshopApp(onto, "mcp")
        with contextlib.suppress(Exception):
            from omni_one.packs.seller_scenarios import run_all_scenarios, scenarios_to_workshop

            scen = run_all_scenarios(events)
            scenarios_to_workshop(scen, wapp)
        audit = AuditLog("mcp")
        ingest_workshop(audit, wapp)
        return {
            "kpis": b["kpis"],
            "workshop": wapp.stats(),
            "governance": audit.stats(),
            "verified": audit.verify(),
            "free": True,
        }


def tool_seller_close(args: dict[str, Any]) -> dict[str, Any]:
    seed = int(args.get("seed", 42))
    shop = str(args.get("shop", "our shop"))
    locale = str(args.get("locale", "en"))
    folder = args.get("folder")
    cash_budget = args.get("cash_budget_usd")
    remember = bool(args.get("remember", False))
    include_full_proof = bool(args.get("include_full_proof", False))

    from omni_one.core.proof import GENESIS_CHAIN, build_close_proof
    from omni_one.packs.seller_close import build_daily_close
    from omni_one.packs.seller_os import (
        build_seller_briefing,
        ingest_seller_folder,
        make_seller_demo_folder,
    )
    from omni_one.packs.seller_scenarios import run_all_scenarios

    if folder:
        from omni_one.infra.security import resolve_seller_folder

        p = resolve_seller_folder(str(folder))
        events, _ = ingest_seller_folder(p)
        b = build_seller_briefing(events)
        scen = run_all_scenarios(events)
        c = build_daily_close(
            events,
            b,
            scen,
            shop=shop,
            locale=locale,
            source_folder=p,
            cash_budget_usd=float(cash_budget) if cash_budget is not None else None,
            remember=remember,
        )
        if include_full_proof:
            prev = str(((c.get("proof") or {}).get("chain_prev")) or GENESIS_CHAIN)
            c["full_proof"] = build_close_proof(c, events=events, source_folder=p, chain_prev=prev)
    else:
        with tempfile.TemporaryDirectory() as tmp:
            d = make_seller_demo_folder(Path(tmp) / "d", seed=seed)
            events, _ = ingest_seller_folder(d)
            b = build_seller_briefing(events)
            scen = run_all_scenarios(events)
            c = build_daily_close(
                events,
                b,
                scen,
                shop=shop,
                locale=locale,
                source_folder=d,
                cash_budget_usd=float(cash_budget) if cash_budget is not None else None,
                remember=remember,
            )
            if include_full_proof:
                prev = str(((c.get("proof") or {}).get("chain_prev")) or GENESIS_CHAIN)
                c["full_proof"] = build_close_proof(c, events=events, source_folder=d, chain_prev=prev)
    # Preserve po_draft and full accounting payload so close_digest parity holds in verify_close!
    return _strip_binary_blobs(c)


def tool_verify_close(args: dict[str, Any]) -> dict[str, Any]:
    """Cryptographically verify a VCP close+proof pair or close bundle directory."""
    from omni_one.core.proof import verify_close_bundle, verify_close_proof

    close_dir = args.get("close_dir")
    source_folder = args.get("folder")
    recompute = bool(args.get("recompute", False))
    expected_prev = args.get("expected_prev_chain")
    if close_dir:
        from omni_one.infra.security import resolve_seller_folder

        cdir = resolve_seller_folder(str(close_dir))
        sdir = resolve_seller_folder(str(source_folder)) if source_folder else None
        return _trim(
            verify_close_bundle(
                cdir,
                source_folder=sdir,
                expected_prev_chain=expected_prev,
                recompute=recompute,
            )
        )
    close_obj = args.get("close")
    proof_obj = args.get("proof")
    if isinstance(close_obj, dict) and isinstance(proof_obj, dict):
        return _trim(verify_close_proof(close_obj, proof_obj, expected_prev_chain=expected_prev))
    # Default demo self-check so callers with `{}` see live VCP verification
    from omni_one.core.proof import build_close_proof
    from omni_one.packs.seller_close import build_daily_close
    from omni_one.packs.seller_os import (
        build_seller_briefing,
        ingest_seller_folder,
        make_seller_demo_folder,
    )
    from omni_one.packs.seller_scenarios import run_all_scenarios

    with tempfile.TemporaryDirectory() as tmp:
        d = make_seller_demo_folder(Path(tmp) / "d", seed=int(args.get("seed", 42)))
        events, _ = ingest_seller_folder(d)
        c = build_daily_close(
            events, build_seller_briefing(events), run_all_scenarios(events), source_folder=d
        )
        fp = build_close_proof(c, events=events, source_folder=d)
        return _trim(verify_close_proof(c, fp, source_folder=d, recompute=True))


def tool_simulate_profit(args: dict[str, Any]) -> dict[str, Any]:
    """Run deterministic counterfactual What-If profit & working-capital simulation."""
    from omni_one.packs.seller_close import build_daily_close
    from omni_one.packs.seller_os import (
        build_seller_briefing,
        ingest_seller_folder,
        make_seller_demo_folder,
    )
    from omni_one.packs.seller_scenarios import run_all_scenarios
    from omni_one.packs.unit_economics import simulate_what_if

    folder = args.get("folder")
    seed = int(args.get("seed", 42))
    shop = str(args.get("shop", "our shop"))
    if folder:
        from omni_one.infra.security import resolve_seller_folder

        events, _ = ingest_seller_folder(resolve_seller_folder(str(folder)))
    else:
        with tempfile.TemporaryDirectory() as tmp:
            d = make_seller_demo_folder(Path(tmp) / "d", seed=seed)
            events, _ = ingest_seller_folder(d)
    close = build_daily_close(
        events, build_seller_briefing(events), run_all_scenarios(events), shop=shop
    )
    sim = simulate_what_if(
        events,
        close,
        price_change_pct=float(args.get("price_change_pct", 5.0)),
        cogs_reduction_pct=float(args.get("cogs_reduction_pct", 10.0)),
        channel_shift_to_direct_pct=float(args.get("channel_shift_to_direct_pct", 30.0)),
        shipping_recovery_pct=float(args.get("shipping_recovery_pct", 50.0)),
        reply_rescue_rate=float(args.get("reply_rescue_rate", 0.70)),
        elasticity=float(args.get("elasticity", -0.5)),
        cash_budget_usd=(
            float(args["cash_budget_usd"]) if args.get("cash_budget_usd") is not None else None
        ),
    )
    return _trim(sim)


def tool_close_history(args: dict[str, Any]) -> dict[str, Any]:
    """Return longitudinal close history, margin trend, streak, and supplier cost catalog."""
    from omni_one.packs.close_memory import CloseMemory

    shop = str(args.get("shop", "our shop"))
    limit = int(args.get("limit", 30))
    return _trim(CloseMemory().get_history(shop, limit=limit))


def tool_prove_claim(args: dict[str, Any]) -> dict[str, Any]:
    """Build a zero-PII VCP selective-disclosure Merkle inclusion proof for a single claim."""
    from omni_one.core.proof import build_close_proof
    from omni_one.infra.security import resolve_seller_folder
    from omni_one.infra.store import LocalStore
    from omni_one.packs.proof_card import (
        build_selective_disclosure,
        list_available_claims,
        render_proof_certificate_html,
    )

    claim_id = str(args.get("claim_id") or "kpi:true_profit")
    recipient = str(args.get("recipient") or "")
    shop = str(args.get("shop") or "our shop")
    seed = int(args.get("seed", 42))

    proof_obj: dict[str, Any] | None = None
    if isinstance(args.get("proof"), dict):
        proof_obj = args["proof"]
    elif args.get("close_dir"):
        cdir = resolve_seller_folder(str(args["close_dir"]))
        p_file = cdir / "proof.json"
        c_file = cdir / "close.json"
        if p_file.exists():
            proof_obj = json.loads(p_file.read_text(encoding="utf-8"))
        elif c_file.exists():
            proof_obj = build_close_proof(json.loads(c_file.read_text(encoding="utf-8")))
        else:
            raise ValueError(f"Neither proof.json nor close.json found in {cdir}")
    elif args.get("demo") is False:
        latest = LocalStore().load_latest_close(shop)
        if latest:
            if isinstance(latest.get("proof"), dict) and latest["proof"].get("claims"):
                proof_obj = latest["proof"]
            elif isinstance(latest.get("close"), dict):
                proof_obj = build_close_proof(latest["close"])
        if proof_obj is None:
            _, proof_obj = _build_demo_close_and_proof(seed=seed, shop=shop)
    else:
        _, proof_obj = _build_demo_close_and_proof(seed=seed, shop=shop)

    if bool(args.get("list_claims", False)):
        claims = list_available_claims(proof_obj)
        return {
            "shop": proof_obj.get("shop", shop),
            "date": proof_obj.get("date", ""),
            "evidence_root": proof_obj.get("evidence_root", ""),
            "claim_count": len(claims),
            "claims": claims,
        }

    disclosure = build_selective_disclosure(proof_obj, claim_id, recipient=recipient)
    if bool(args.get("include_html", False)):
        disclosure["html"] = render_proof_certificate_html(disclosure)
    return disclosure


def tool_tax_cash_reserve(args: dict[str, Any]) -> dict[str, Any]:
    """Compute deterministic tax escrow, urgent restock reserve, and Safe-to-Spend cash."""
    from omni_one.packs.tax_cash_reserve import compute_tax_cash_reserve

    close_obj, _ = _load_or_build_close_and_proof(args)
    cash_raw = args.get("cash_on_hand_usd")
    cash_val = float(cash_raw) if cash_raw not in (None, "") else None
    return compute_tax_cash_reserve(
        close_obj,
        sales_tax_rate_pct=float(args.get("sales_tax_rate_pct", 0.0) or 0.0),
        income_tax_rate_pct=float(
            args.get("income_tax_rate_pct", 25.0)
            if args.get("income_tax_rate_pct") is not None
            else 25.0
        ),
        cash_on_hand_usd=cash_val,
        upcoming_bills_usd=float(args.get("upcoming_bills_usd", 0.0) or 0.0),
        period_days=int(args.get("period_days", 7) or 7),
    )


def tool_morning_digest(args: dict[str, Any]) -> dict[str, Any]:
    """Render a zero-CDN, CSP-hardened single-file HTML Morning Brief digest."""
    from omni_one.infra.store import atomic_write_text
    from omni_one.packs.action_checklist import ActionChecklist
    from omni_one.packs.digest_html import render_morning_brief_html
    from omni_one.packs.tax_cash_reserve import compute_tax_cash_reserve

    close_obj, proof_obj = _load_or_build_close_and_proof(args)
    shop = str(args.get("shop") or close_obj.get("shop") or "our shop")
    cash_raw = args.get("cash_on_hand_usd")
    cash_val = float(cash_raw) if cash_raw not in (None, "") else None
    tax_reserve = compute_tax_cash_reserve(
        close_obj,
        sales_tax_rate_pct=float(args.get("sales_tax_rate_pct", 0.0) or 0.0),
        income_tax_rate_pct=float(
            args.get("income_tax_rate_pct", 25.0)
            if args.get("income_tax_rate_pct") is not None
            else 25.0
        ),
        cash_on_hand_usd=cash_val,
    )
    ck = ActionChecklist().list_items(shop)
    html_str = render_morning_brief_html(
        close_obj,
        tax_reserve=tax_reserve,
        checklist=ck if ck.get("items") else None,
        proof=proof_obj,
    )

    written_path: str | None = None
    raw_out = args.get("out_path")
    if raw_out:
        safe_out = _resolve_safe_out_path(str(raw_out))
        written_path = atomic_write_text(safe_out, html_str)

    raw_bytes = html_str.encode("utf-8")
    out: dict[str, Any] = {
        "bytes": len(raw_bytes),
        "sha256": hashlib.sha256(raw_bytes).hexdigest(),
        "headline": str(close_obj.get("headline") or ""),
        "health_score": (close_obj.get("health_score") or {}).get("score"),
        "safe_to_spend": tax_reserve.get("safe_to_spend_from_period_usd"),
        "out_path": written_path,
    }
    if bool(args.get("include_html", False)):
        out["html"] = html_str
    return out


def tool_action_checklist(args: dict[str, Any]) -> dict[str, Any]:
    """Manage persistent per-shop Action Done-List (list, sync_from_close, mark_done, mark_open, clear)."""
    from omni_one.packs.action_checklist import ActionChecklist
    from omni_one.packs.tax_cash_reserve import compute_tax_cash_reserve

    action = str(args.get("action") or "list").strip().lower()
    shop = str(args.get("shop") or "our shop")
    ck = ActionChecklist()

    if action == "list":
        status = args.get("status")
        return ck.list_items(shop, status=str(status) if status else None)
    if action == "sync_from_close":
        close_obj, _ = _load_or_build_close_and_proof(args)
        tax_reserve = compute_tax_cash_reserve(close_obj)
        return ck.sync_from_close(shop, close_obj, tax_reserve=tax_reserve)
    if action == "mark_done":
        item_id = str(args.get("item_id") or "").strip()
        if not item_id:
            raise ValueError("item_id is required for action='mark_done'")
        return ck.mark_done(shop, item_id, note=str(args.get("note") or ""))
    if action == "mark_open":
        item_id = str(args.get("item_id") or "").strip()
        if not item_id:
            raise ValueError("item_id is required for action='mark_open'")
        return ck.mark_open(shop, item_id)
    if action == "clear":
        return ck.clear(shop)
    raise ValueError(
        f"Unsupported checklist action {action!r}. Use list|sync_from_close|mark_done|mark_open|clear."
    )


def tool_accounting_ledger(args: dict[str, Any]) -> dict[str, Any]:
    """Build a balanced double-entry general ledger journal (JSON, QBO CSV, Xero CSV, or Beancount)."""
    from omni_one.packs.accounting_ledger import (
        build_double_entry_journal,
        journal_to_beancount,
        journal_to_qbo_csv,
        journal_to_xero_csv,
    )
    from omni_one.packs.tax_cash_reserve import compute_tax_cash_reserve

    provided_close = args.get("close")
    if isinstance(provided_close, dict) and provided_close.get("kpis") is not None:
        close_obj = provided_close
    elif args.get("close_path"):
        close_obj = _load_close_from_path(str(args["close_path"]))
    else:
        close_obj, _ = _load_or_build_close_and_proof(args)

    include_tax = bool(args.get("include_tax_entries", True))
    sales_tax = float(args.get("sales_tax_rate_pct", 0.0) or 0.0)
    income_tax = float(
        args["income_tax_rate_pct"] if args.get("income_tax_rate_pct") is not None else 25.0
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
        shop=str(args.get("shop") or ""),
        include_tax_entries=include_tax,
        currency=str(args.get("currency") or "USD"),
    )

    fmt = str(args.get("format") or "json").strip().lower()
    if fmt == "json":
        return journal
    if fmt == "qbo":
        content = journal_to_qbo_csv(journal)
    elif fmt == "xero":
        content = journal_to_xero_csv(journal)
    elif fmt == "beancount":
        content = journal_to_beancount(journal)
    else:
        raise ValueError(f"Unsupported ledger format {fmt!r}. Use json|qbo|xero|beancount.")

    return {
        "format": fmt,
        "journal_id": journal["journal_id"],
        "shop": journal["shop"],
        "date": journal["date"],
        "balanced": journal["balanced"],
        "entry_count": journal["entry_count"],
        "total_debits_usd": journal["total_debits_usd"],
        "total_credits_usd": journal["total_credits_usd"],
        "tax_entries_included": journal["tax_entries_included"],
        "vcp_anchor": journal["vcp_anchor"],
        "content": content,
    }


def tool_diff_closes(args: dict[str, Any]) -> dict[str, Any]:
    """Compare two close bundles with exact profit variance bridge, SKU movers, and VCP chain audit."""
    from omni_one.packs.close_diff import (
        diff_closes,
        make_demo_diff_pair,
        render_diff_markdown,
        render_diff_terminal,
    )

    raw_a = args.get("close_a")
    raw_b = args.get("close_b")
    path_a = args.get("path_a")
    path_b = args.get("path_b")

    has_a = isinstance(raw_a, dict) or bool(path_a)
    has_b = isinstance(raw_b, dict) or bool(path_b)

    if has_a or has_b:
        if not (has_a and has_b):
            raise ValueError("Provide both close_a/path_a and close_b/path_b, or set demo=True.")
        close_a = raw_a if isinstance(raw_a, dict) else _load_close_from_path(str(path_a))
        close_b = raw_b if isinstance(raw_b, dict) else _load_close_from_path(str(path_b))
    elif args.get("demo", True):
        close_a, close_b = make_demo_diff_pair()
    else:
        raise ValueError("Provide both close_a/path_a and close_b/path_b, or set demo=True.")

    diff_res = diff_closes(
        close_a,
        close_b,
        label_a=str(args.get("label_a") or ""),
        label_b=str(args.get("label_b") or ""),
    )

    fmt = str(args.get("format") or "json").strip().lower()
    if fmt == "json":
        return diff_res
    if fmt == "markdown":
        content = render_diff_markdown(diff_res)
    elif fmt == "terminal":
        content = render_diff_terminal(diff_res)
    else:
        raise ValueError(f"Unsupported diff format {fmt!r}. Use json|markdown|terminal.")

    return {
        "format": fmt,
        "label_a": diff_res["label_a"],
        "label_b": diff_res["label_b"],
        "headline": diff_res["headline"],
        "vcp_chain": diff_res["vcp_chain"],
        "content": content,
    }


def tool_audit_packet(args: dict[str, Any]) -> dict[str, Any]:
    """Build or cryptographically verify a Self-Verifying CPA & SBA-Lender Audit Packet."""
    from omni_one.core.proof import build_close_proof
    from omni_one.infra.security import resolve_seller_folder
    from omni_one.packs.audit_packet import build_audit_packet, verify_audit_packet

    verify_target = args.get("verify_target")
    if verify_target:
        safe_target = _resolve_safe_verify_target(str(verify_target))
        return verify_audit_packet(safe_target)

    close_obj, proof_obj = _load_or_build_close_and_proof(args)
    if proof_obj is None:
        proof_obj = build_close_proof(close_obj)

    tax_reserve: dict[str, Any] | None = None
    if isinstance(args.get("tax_reserve"), dict):
        tax_reserve = args["tax_reserve"]
    elif (
        bool(args.get("include_tax_entries", False))
        or args.get("sales_tax_rate_pct") is not None
        or args.get("income_tax_rate_pct") is not None
        or args.get("cash_on_hand_usd") not in (None, "")
        or args.get("upcoming_bills_usd") is not None
    ):
        from omni_one.packs.tax_cash_reserve import compute_tax_cash_reserve

        cash_raw = args.get("cash_on_hand_usd")
        cash_val = float(cash_raw) if cash_raw not in (None, "") else None
        ref_date: _date | None = None
        raw_date = str(close_obj.get("date") or proof_obj.get("date") or "").strip()
        if len(raw_date) >= 10:
            with contextlib.suppress(ValueError):
                ref_date = _date.fromisoformat(raw_date[:10])
        tax_reserve = compute_tax_cash_reserve(
            close_obj,
            sales_tax_rate_pct=float(args.get("sales_tax_rate_pct", 0.0) or 0.0),
            income_tax_rate_pct=float(
                args["income_tax_rate_pct"] if args.get("income_tax_rate_pct") is not None else 25.0
            ),
            cash_on_hand_usd=cash_val,
            upcoming_bills_usd=float(args.get("upcoming_bills_usd", 0.0) or 0.0),
            period_days=int(args.get("period_days", 7) or 7),
            today=ref_date,
        )

    safe_out_dir: Path | None = None
    raw_out_dir = args.get("out_dir")
    if raw_out_dir:
        safe_out_dir = _resolve_safe_out_dir(str(raw_out_dir))

    safe_zip_path: Path | None = None
    raw_zip_path = args.get("zip_path")
    if raw_zip_path:
        raw_zip_str = str(raw_zip_path)
        zip_p = Path(raw_zip_str).expanduser()
        if zip_p.exists() and zip_p.is_dir():
            safe_zip_dir = resolve_seller_folder(str(zip_p))
            safe_zip_path = safe_zip_dir / "audit_packet.zip"
        else:
            safe_zip_path = _resolve_safe_out_path(raw_zip_str)
            if safe_zip_path.is_symlink() or not safe_zip_path.resolve().is_relative_to(
                safe_zip_path.parent.resolve()
            ):
                raise ValueError(f"Output zip_path escapes allowed root: {raw_zip_path}")

    shop_override = str(args["shop"]).strip() if args.get("shop") else None
    pkt = build_audit_packet(
        close_obj,
        proof_obj,
        tax_reserve=tax_reserve,
        disclosure_claim_id=str(args.get("disclosure_claim_id") or "kpi:true_profit"),
        shop=shop_override,
        out_dir=safe_out_dir,
        write_zip=bool(args.get("write_zip", False)),
        zip_path=safe_zip_path,
    )

    return {
        "packet_version": pkt["packet_version"],
        "shop": pkt["shop"],
        "date": pkt["date"],
        "packet_merkle_root": pkt["packet_merkle_root"],
        "disclosure_claim_id": pkt["disclosure_claim_id"],
        "file_count": pkt["file_count"],
        "total_bytes": pkt["total_bytes"],
        "vcp": pkt["vcp"],
        "ledger_summary": pkt["ledger_summary"],
        "files": pkt["files"],
        "manifest_sha256": pkt["manifest_sha256"],
        "out_dir": pkt["out_dir"],
        "zip_path": pkt["zip_path"],
        "zip_sha256": pkt["zip_sha256"],
        "zip_size_bytes": pkt["zip_size_bytes"],
        "deterministic": pkt["deterministic"],
        "offline": pkt["offline"],
        "free": pkt["free"],
    }


def tool_fx_normalize(args: dict[str, Any]) -> dict[str, Any]:
    """Normalize a Daily Close into a base currency with exact Decimal minor-unit arithmetic."""
    from omni_one.packs.fx_normalize import (
        normalize_close_currency,
        render_fx_markdown,
        render_fx_terminal,
    )

    provided_close = args.get("close")
    if isinstance(provided_close, dict) and provided_close.get("kpis") is not None:
        close_obj = provided_close
    elif args.get("close_path"):
        close_obj = _load_close_from_path(str(args["close_path"]))
    else:
        close_obj, _ = _load_or_build_close_and_proof(args)

    kwargs: dict[str, Any] = {
        "base_currency": str(args.get("base_currency") or "USD"),
        "source_currency": str(args.get("source_currency") or "USD"),
        "component_currencies": args.get("component_currencies"),
        "rates": args.get("rates"),
    }
    if args.get("rates_source"):
        kwargs["rates_source"] = str(args["rates_source"])
    if args.get("snapshot_date"):
        kwargs["snapshot_date"] = str(args["snapshot_date"])

    report = normalize_close_currency(close_obj, **kwargs)
    out: dict[str, Any] = dict(report)
    out["kpis_base"] = report["normalized_kpis"]

    fmt = str(args.get("format") or "json").strip().lower()
    if fmt == "json":
        return out
    if fmt == "markdown":
        out["format"] = fmt
        out["content"] = render_fx_markdown(report)
        return out
    if fmt == "terminal":
        out["format"] = fmt
        out["content"] = render_fx_terminal(report)
        return out
    raise ValueError(f"Unsupported FX format {fmt!r}. Use json|markdown|terminal.")


def tool_margin_sentinel(args: dict[str, Any]) -> dict[str, Any]:
    """Analyze a longitudinal close series for margin drift, cost creep, and VCP chain integrity."""
    from omni_one.packs.close_memory import CloseMemory
    from omni_one.packs.margin_sentinel import (
        analyze_margin_sentinel,
        make_demo_sentinel_series,
        render_sentinel_markdown,
        render_sentinel_terminal,
    )

    shop = str(args.get("shop") or "our shop")
    raw_min_hist = args.get("min_history", 3)
    if isinstance(raw_min_hist, bool):
        raise ValueError("min_history must be an integer >= 1")
    min_history = int(raw_min_hist if raw_min_hist is not None else 3)
    if min_history < 1:
        raise ValueError("min_history must be >= 1")

    raw_series = args.get("series") if "series" in args else args.get("history")
    series: list[dict[str, Any]]
    if raw_series is not None:
        if not isinstance(raw_series, list) or not all(isinstance(item, dict) for item in raw_series):
            raise ValueError("series must be a list of close or history dicts")
        series = raw_series
    else:
        raw_days = args.get("days", 14)
        if isinstance(raw_days, bool):
            raise ValueError("days must be an integer >= 1")
        days = int(raw_days if raw_days is not None else 14)
        if days < 1:
            raise ValueError("days must be >= 1")
        raw_seed = args.get("seed", 42)
        if isinstance(raw_seed, bool):
            raise ValueError("seed must be an integer")
        seed = int(raw_seed if raw_seed is not None else 42)
        inject_drift = bool(args.get("inject_drift", True))
        demo_flag = args.get("demo")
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
    fmt = str(args.get("format") or "json").strip().lower()
    if fmt == "json":
        return report
    if fmt == "markdown":
        out = dict(report)
        out["format"] = fmt
        out["content"] = render_sentinel_markdown(report)
        return out
    if fmt == "terminal":
        out = dict(report)
        out["format"] = fmt
        out["content"] = render_sentinel_terminal(report)
        return out
    raise ValueError(f"Unsupported sentinel format {fmt!r}. Use json|markdown|terminal.")


def tool_notify_payload(args: dict[str, Any]) -> dict[str, Any]:
    """Build a deterministic Slack, Discord, Microsoft Teams, or Email notification payload."""
    from omni_one.packs.close_memory import CloseMemory
    from omni_one.packs.margin_sentinel import (
        analyze_margin_sentinel,
        make_demo_sentinel_series,
    )
    from omni_one.packs.notify_formats import build_notification_payload
    from omni_one.packs.tax_cash_reserve import compute_tax_cash_reserve

    channel = str(args.get("channel") if args.get("channel") is not None else "slack")
    close_obj, proof_obj = _load_or_build_close_and_proof(args)
    shop_override = str(args["shop"]).strip() if args.get("shop") else None
    eff_shop = shop_override or str(close_obj.get("shop") or "our shop")

    tax_reserve: dict[str, Any] | None = None
    if isinstance(args.get("tax_reserve"), dict):
        tax_reserve = args["tax_reserve"]
    elif bool(args.get("include_tax_reserve", True)):
        sales_tax = float(args.get("sales_tax_rate_pct", 0.0) or 0.0)
        income_tax = float(
            args["income_tax_rate_pct"] if args.get("income_tax_rate_pct") is not None else 25.0
        )
        tax_reserve = compute_tax_cash_reserve(
            close_obj,
            sales_tax_rate_pct=sales_tax,
            income_tax_rate_pct=income_tax,
        )

    sentinel_obj: dict[str, Any] | None = None
    if isinstance(args.get("sentinel"), dict):
        sentinel_obj = args["sentinel"]
    elif bool(args.get("include_sentinel", False)):
        if args.get("demo") is False:
            s_series = list(CloseMemory().get_history(shop=eff_shop, limit=60).get("series") or [])
        else:
            s_series = make_demo_sentinel_series(
                seed=int(args.get("seed", 42) if args.get("seed") is not None else 42),
                days=int(args.get("days", 14) if args.get("days") is not None else 14),
                shop=eff_shop,
                inject_drift=bool(args.get("inject_drift", True)),
            )
        sentinel_obj = analyze_margin_sentinel(s_series, shop=eff_shop)

    return build_notification_payload(
        close_obj,
        channel=channel,
        tax_reserve=tax_reserve,
        proof=proof_obj,
        sentinel=sentinel_obj,
        shop=shop_override,
    )


def tool_fee_audit(args: dict[str, Any]) -> dict[str, Any]:
    """Audit marketplace & payment-processor fees against published/custom schedules and draft dispute tickets."""
    from omni_one.infra.security import resolve_seller_folder
    from omni_one.packs.fee_auditor import (
        audit_marketplace_fees,
        make_demo_fee_audit_events,
        render_fee_audit_markdown,
        render_fee_audit_terminal,
    )
    from omni_one.packs.seller_os import ingest_seller_folder

    shop = str(args.get("shop") or "our shop")

    raw_seed = args.get("seed", 42)
    if isinstance(raw_seed, bool):
        raise ValueError("seed must be an integer")
    seed = int(raw_seed if raw_seed is not None else 42)

    raw_tol_usd = args.get("tolerance_usd", 0.05)
    if isinstance(raw_tol_usd, bool):
        raise ValueError("tolerance_usd must be a non-negative number")
    tolerance_usd = float(raw_tol_usd if raw_tol_usd is not None else 0.05)
    if tolerance_usd < 0:
        raise ValueError("tolerance_usd must be >= 0")

    raw_tol_bps = args.get("tolerance_bps", 25)
    if isinstance(raw_tol_bps, bool):
        raise ValueError("tolerance_bps must be a non-negative integer")
    tolerance_bps = int(raw_tol_bps if raw_tol_bps is not None else 25)
    if tolerance_bps < 0:
        raise ValueError("tolerance_bps must be >= 0")

    raw_period_days = args.get("period_days", 1)
    if isinstance(raw_period_days, bool):
        raise ValueError("period_days must be an integer >= 1")
    period_days = int(raw_period_days if raw_period_days is not None else 1)
    if period_days < 1:
        raise ValueError("period_days must be >= 1")

    schedules = args.get("schedules")
    if schedules is not None and not isinstance(schedules, dict):
        raise ValueError("schedules must be a dict mapping channel names to schedule dicts")

    data: list[dict[str, Any]] | dict[str, Any]
    if "events" in args and args["events"] is not None:
        raw_events = args["events"]
        if not isinstance(raw_events, list) or not all(isinstance(item, dict) for item in raw_events):
            raise ValueError("events must be a list of event dicts")
        data = raw_events
    elif "close" in args and args["close"] is not None:
        raw_close = args["close"]
        if not isinstance(raw_close, dict):
            raise ValueError("close must be a dict")
        data = raw_close
    elif args.get("folder"):
        safe_folder = resolve_seller_folder(str(args["folder"]))
        events, _ = ingest_seller_folder(safe_folder)
        data = events
    elif args.get("demo", True):
        data = make_demo_fee_audit_events(seed=seed, shop=shop)
    else:
        raise ValueError("Provide events, close, folder, or set demo=True.")

    report = audit_marketplace_fees(
        data,
        schedules=schedules,
        tolerance_usd=tolerance_usd,
        tolerance_bps=tolerance_bps,
        period_days=period_days,
        shop=shop,
    )

    fmt = str(args.get("format") or "json").strip().lower()
    if fmt == "json":
        return report
    if fmt == "markdown":
        out = dict(report)
        out["format"] = fmt
        out["content"] = render_fee_audit_markdown(report)
        return out
    if fmt == "terminal":
        out = dict(report)
        out["format"] = fmt
        out["content"] = render_fee_audit_terminal(report)
        return out
    raise ValueError(f"Unsupported fee_audit format {fmt!r}. Use json|markdown|terminal.")


def tool_portfolio_consolidate(args: dict[str, Any]) -> dict[str, Any]:
    """Consolidate multi-shop, multi-currency daily closes with RFC-6962 Merkle roll-up & verification."""
    from omni_one.packs.portfolio_consolidator import (
        consolidate_portfolio,
        make_demo_portfolio,
        render_portfolio_markdown,
        render_portfolio_terminal,
        verify_portfolio_rollup,
    )

    raw_seed = args.get("seed", 42)
    if isinstance(raw_seed, bool):
        raise ValueError("seed must be an integer")
    seed = int(raw_seed if raw_seed is not None else 42)

    base_currency = str(args.get("base_currency") or "USD")
    rates = args.get("rates")
    if rates is not None and not isinstance(rates, dict):
        raise ValueError("rates must be a dict mapping currency codes to rates")

    intercompany_eliminations = args.get("intercompany_eliminations")
    include_ledger = bool(args.get("include_ledger", True))
    portfolio_name = str(args.get("portfolio_name") or "Consolidated Portfolio")

    shops: list[dict[str, Any]]
    if "shops" in args and args["shops"] is not None:
        raw_shops = args["shops"]
        if not isinstance(raw_shops, list):
            raise ValueError("shops must be a list of shop entry dicts.")
        shops = raw_shops
    elif args.get("demo", True):
        shops = make_demo_portfolio(seed=seed)
    else:
        raise ValueError("Provide shops list or set demo=True.")

    report = consolidate_portfolio(
        shops,
        base_currency=base_currency,
        rates=rates,
        intercompany_eliminations=intercompany_eliminations,
        include_ledger=include_ledger,
        portfolio_name=portfolio_name,
    )
    out: dict[str, Any] = dict(report)
    out["verification"] = verify_portfolio_rollup(report)

    fmt = str(args.get("format") or "json").strip().lower()
    if fmt == "json":
        return out
    if fmt == "markdown":
        out["format"] = fmt
        out["content"] = render_portfolio_markdown(report)
        return out
    if fmt == "terminal":
        out["format"] = fmt
        out["content"] = render_portfolio_terminal(report)
        return out
    raise ValueError(f"Unsupported portfolio_consolidate format {fmt!r}. Use json|markdown|terminal.")


def tool_cash_runway(args: dict[str, Any]) -> dict[str, Any]:
    """Simulate working-capital cash runway, payout lags, safe owner draw, and supplier payment-terms what-if lift."""
    from omni_one.packs.cash_runway import (
        make_demo_runway_scenario,
        render_runway_markdown,
        render_runway_terminal,
        simulate_cash_runway,
    )

    raw_seed = args.get("seed", 42)
    if isinstance(raw_seed, bool):
        raise ValueError("seed must be an integer")
    seed = int(raw_seed if raw_seed is not None else 42)

    shop_override = str(args["shop"]).strip() if args.get("shop") else None
    is_demo_scenario = False
    scenario: dict[str, Any] = {}

    if "close" in args and args["close"] is not None:
        raw_close = args["close"]
        if not isinstance(raw_close, dict):
            raise ValueError("close must be a dict")
        close_obj = raw_close
    elif args.get("folder") or args.get("close_dir"):
        close_obj, _ = _load_or_build_close_and_proof(args)
    elif args.get("demo", True):
        scenario = make_demo_runway_scenario(seed=seed, shop=shop_override or "our shop")
        close_obj = scenario["close"]
        is_demo_scenario = True
    else:
        raise ValueError("Provide close, close_dir, folder, or set demo=True.")

    opening_cash_usd = (
        args["opening_cash_usd"]
        if args.get("opening_cash_usd") is not None
        else (scenario["opening_cash_usd"] if is_demo_scenario else 2500.0)
    )
    horizon_days = args["horizon_days"] if args.get("horizon_days") is not None else 30
    payout_lag_days = (
        args["payout_lag_days"]
        if args.get("payout_lag_days") is not None
        else (scenario["payout_lag_days"] if is_demo_scenario else 2)
    )
    supplier_terms = (
        args["supplier_terms"] if args.get("supplier_terms") is not None else "NET0"
    )
    fixed_bills = (
        args["fixed_bills"]
        if args.get("fixed_bills") is not None
        else (scenario["fixed_bills"] if is_demo_scenario else None)
    )
    tax_reserve = args.get("tax_reserve")
    quarterly_tax_day = args.get("quarterly_tax_day", 15)
    safety_buffer_usd = (
        args["safety_buffer_usd"] if args.get("safety_buffer_usd") is not None else 500.0
    )

    report = simulate_cash_runway(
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

    fmt = str(args.get("format") or "json").strip().lower()
    if fmt == "json":
        return report
    if fmt == "markdown":
        out = dict(report)
        out["format"] = fmt
        out["content"] = render_runway_markdown(report)
        return out
    if fmt == "terminal":
        out = dict(report)
        out["format"] = fmt
        out["content"] = render_runway_terminal(report)
        return out
    raise ValueError(f"Unsupported cash_runway format {fmt!r}. Use json|markdown|terminal.")


def tool_cohort_ltv(args: dict[str, Any]) -> dict[str, Any]:
    """Analyze privacy-safe (zero-PII) customer cohort retention, 6-segment RFM, LTV:CAC, and win-back queue."""
    from omni_one.infra.security import resolve_seller_folder
    from omni_one.packs.cohort_ltv import (
        analyze_customer_cohorts,
        make_demo_cohort_events,
        render_cohort_markdown,
        render_cohort_terminal,
    )
    from omni_one.packs.seller_os import ingest_seller_folder

    shop = str(args.get("shop") or "our shop")

    raw_seed = args.get("seed", 42)
    if isinstance(raw_seed, bool):
        raise ValueError("seed must be an integer")
    seed = int(raw_seed if raw_seed is not None else 42)

    raw_cac = args.get("cac_usd", 18.0)
    if isinstance(raw_cac, bool):
        raise ValueError("cac_usd must be a non-negative finite number")
    cac_usd = float(raw_cac if raw_cac is not None else 18.0)
    if not math.isfinite(cac_usd) or cac_usd < 0:
        raise ValueError("cac_usd must be a non-negative finite number")

    raw_cogs_pct = args.get("cogs_fallback_pct", 30.0)
    if isinstance(raw_cogs_pct, bool):
        raise ValueError("cogs_fallback_pct must be between 0 and 100")
    cogs_fallback_pct = float(raw_cogs_pct if raw_cogs_pct is not None else 30.0)
    if not math.isfinite(cogs_fallback_pct) or not (0.0 <= cogs_fallback_pct <= 100.0):
        raise ValueError("cogs_fallback_pct must be between 0 and 100")

    raw_ref_date = args.get("reference_date")
    if raw_ref_date is not None and not isinstance(raw_ref_date, str):
        raise ValueError("reference_date must be an ISO date string or None")
    reference_date: str | None = raw_ref_date.strip() if isinstance(raw_ref_date, str) and raw_ref_date.strip() else None

    events: list[dict[str, Any]]
    if "events" in args and args["events"] is not None:
        raw_events = args["events"]
        if not isinstance(raw_events, list) or not all(isinstance(item, dict) for item in raw_events):
            raise ValueError("events must be a list of event dicts")
        events = raw_events
    elif args.get("folder"):
        safe_folder = resolve_seller_folder(str(args["folder"]))
        events, _ = ingest_seller_folder(safe_folder)
    elif args.get("demo", True):
        events = make_demo_cohort_events(seed=seed, shop=shop)
    else:
        raise ValueError("Provide events, folder, or set demo=True.")

    report = analyze_customer_cohorts(
        events,
        cac_usd=cac_usd,
        reference_date=reference_date,
        cogs_fallback_pct=cogs_fallback_pct,
        shop=shop,
    )

    fmt = str(args.get("format") or "json").strip().lower()
    if fmt == "json":
        return report
    if fmt == "markdown":
        out = dict(report)
        out["format"] = fmt
        out["content"] = render_cohort_markdown(report)
        return out
    if fmt == "terminal":
        out = dict(report)
        out["format"] = fmt
        out["content"] = render_cohort_terminal(report)
        return out
    raise ValueError(f"Unsupported cohort_ltv format {fmt!r}. Use json|markdown|terminal.")


def tool_tax_season(args: dict[str, Any]) -> dict[str, Any]:
    """Reconcile Form 1099-K Box 1a to IRS Schedule C (Lines 1-31), SE/income taxes, and 4-quarter 1040-ES vouchers."""
    from omni_one.packs.tax_season import (
        make_demo_tax_season_inputs,
        reconcile_1099k_schedule_c,
        render_tax_season_markdown,
        render_tax_season_terminal,
        schedule_c_to_csv,
    )

    raw_seed = args.get("seed", 42)
    if isinstance(raw_seed, bool):
        raise ValueError("seed must be an integer")
    seed = int(raw_seed if raw_seed is not None else 42)

    shop = str(args.get("shop") or "our shop")
    is_demo = False
    demo_inputs: dict[str, Any] = {}
    closes_data: list[dict[str, Any]] | dict[str, Any]

    if "closes" in args and args["closes"] is not None:
        raw_closes = args["closes"]
        if not isinstance(raw_closes, list) or not all(isinstance(item, dict) for item in raw_closes):
            raise ValueError("closes must be a list of close dicts")
        closes_data = raw_closes
    elif "close" in args and args["close"] is not None:
        raw_close = args["close"]
        if not isinstance(raw_close, dict):
            raise ValueError("close must be a dict")
        closes_data = raw_close
    elif args.get("folder") or args.get("close_dir"):
        close_obj, _ = _load_or_build_close_and_proof(args)
        closes_data = close_obj
    elif args.get("demo", True):
        demo_inputs = make_demo_tax_season_inputs(seed=seed, shop=shop)
        closes_data = demo_inputs["closes"]
        is_demo = True
    else:
        raise ValueError("Provide closes, close, close_dir, folder, or set demo=True.")

    form_1099k_gross_usd = (
        args["form_1099k_gross_usd"]
        if args.get("form_1099k_gross_usd") is not None
        else (demo_inputs["form_1099k_gross_usd"] if is_demo else None)
    )
    tax_year = (
        args["tax_year"]
        if args.get("tax_year") is not None
        else (demo_inputs["tax_year"] if is_demo else 2026)
    )
    sales_tax_passthrough_usd = (
        args["sales_tax_passthrough_usd"]
        if args.get("sales_tax_passthrough_usd") is not None
        else (demo_inputs["sales_tax_passthrough_usd"] if is_demo else 0.0)
    )
    returns_allowances_usd = (
        args["returns_allowances_usd"]
        if args.get("returns_allowances_usd") is not None
        else (demo_inputs["returns_allowances_usd"] if is_demo else 0.0)
    )
    other_deductions = (
        args["other_deductions"]
        if args.get("other_deductions") is not None
        else (demo_inputs["other_deductions"] if is_demo else None)
    )
    home_office_usd = (
        args["home_office_usd"]
        if args.get("home_office_usd") is not None
        else (demo_inputs["home_office_usd"] if is_demo else 0.0)
    )
    federal_marginal_pct = (
        args["federal_marginal_pct"]
        if args.get("federal_marginal_pct") is not None
        else (demo_inputs["federal_marginal_pct"] if is_demo else 22.0)
    )
    state_tax_pct = (
        args["state_tax_pct"]
        if args.get("state_tax_pct") is not None
        else (demo_inputs["state_tax_pct"] if is_demo else 5.0)
    )
    tax_vault_balance_usd = (
        args["tax_vault_balance_usd"]
        if args.get("tax_vault_balance_usd") is not None
        else (demo_inputs["tax_vault_balance_usd"] if is_demo else 0.0)
    )

    report = reconcile_1099k_schedule_c(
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

    fmt = str(args.get("format") or "json").strip().lower()
    if fmt == "json":
        return report
    if fmt == "markdown":
        out = dict(report)
        rendered = render_tax_season_markdown(report)
        out["format"] = fmt
        out["content"] = rendered
        out["rendered"] = rendered
        return out
    if fmt == "terminal":
        out = dict(report)
        rendered = render_tax_season_terminal(report)
        out["format"] = fmt
        out["content"] = rendered
        out["rendered"] = rendered
        return out
    if fmt == "csv":
        out = dict(report)
        csv_text = schedule_c_to_csv(report)
        out["format"] = fmt
        out["content"] = csv_text
        out["schedule_c_csv"] = csv_text
        return out
    raise ValueError(f"Unsupported tax_season format {fmt!r}. Use json|markdown|terminal|csv.")


def tool_pricing_optimizer(args: dict[str, Any]) -> dict[str, Any]:
    """Compute exact-Decimal break-even floors, elasticity-optimal SKU charm prices, and 2-pack/3-pack bundle lifts."""
    from omni_one.packs.pricing_optimizer import (
        optimize_sku_pricing,
        render_pricing_markdown,
        render_pricing_terminal,
    )

    raw_seed = args.get("seed", 42)
    if isinstance(raw_seed, bool):
        raise ValueError("seed must be an integer")
    int(raw_seed if raw_seed is not None else 42)

    if "close" in args and args["close"] is not None:
        raw_close = args["close"]
        if not isinstance(raw_close, dict):
            raise ValueError("close must be a dict")
        close_obj = raw_close
    else:
        close_obj, _ = _load_or_build_close_and_proof(args)

    shop_override = str(args["shop"]).strip() if args.get("shop") else None
    target_margin_pct = args["target_margin_pct"] if args.get("target_margin_pct") is not None else 55.0
    min_margin_floor_pct = (
        args["min_margin_floor_pct"] if args.get("min_margin_floor_pct") is not None else 25.0
    )
    default_elasticity = (
        args["default_elasticity"] if args.get("default_elasticity") is not None else -1.35
    )
    elasticity_by_sku = args.get("elasticity_by_sku")
    max_price_increase_pct = (
        args["max_price_increase_pct"] if args.get("max_price_increase_pct") is not None else 20.0
    )
    max_price_cut_pct = (
        args["max_price_cut_pct"] if args.get("max_price_cut_pct") is not None else 15.0
    )
    fixed_tx_fee_usd = args["fixed_tx_fee_usd"] if args.get("fixed_tx_fee_usd") is not None else 0.30
    bundle_2pack_discount_pct = (
        args["bundle_2pack_discount_pct"] if args.get("bundle_2pack_discount_pct") is not None else 8.0
    )
    bundle_3pack_discount_pct = (
        args["bundle_3pack_discount_pct"] if args.get("bundle_3pack_discount_pct") is not None else 12.0
    )

    report = optimize_sku_pricing(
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

    fmt = str(args.get("format") or "json").strip().lower()
    if fmt == "json":
        return report
    if fmt == "markdown":
        out = dict(report)
        rendered = render_pricing_markdown(report)
        out["format"] = fmt
        out["content"] = rendered
        out["rendered"] = rendered
        return out
    if fmt == "terminal":
        out = dict(report)
        rendered = render_pricing_terminal(report)
        out["format"] = fmt
        out["content"] = rendered
        out["rendered"] = rendered
        return out
    raise ValueError(f"Unsupported pricing_optimizer format {fmt!r}. Use json|markdown|terminal.")


def tool_landed_cost(args: dict[str, Any]) -> dict[str, Any]:
    """Compute Hamilton largest-remainder exact-cent landed costs, margin illusion (bps), and tariff stress tests."""
    from omni_one.packs.landed_cost import (
        compute_landed_costs,
        make_demo_landed_shipment,
        render_landed_cost_markdown,
        render_landed_cost_terminal,
    )

    raw_seed = args.get("seed", 42)
    if isinstance(raw_seed, bool):
        raise ValueError("seed must be an integer")
    seed = int(raw_seed if raw_seed is not None else 42)

    shop = str(args.get("shop") or "our shop")
    is_demo = False
    demo_inputs: dict[str, Any] = {}
    items_data: list[dict[str, Any]]

    if "items" in args and args["items"] is not None:
        raw_items = args["items"]
        if not isinstance(raw_items, list) or not all(isinstance(item, dict) for item in raw_items):
            raise ValueError("items must be a list of item dicts")
        items_data = raw_items
    elif args.get("demo", True):
        demo_inputs = make_demo_landed_shipment(seed=seed, shop=shop)
        items_data = demo_inputs["items"]
        is_demo = True
    else:
        raise ValueError("Provide items or set demo=True.")

    freight_usd = (
        args["freight_usd"]
        if args.get("freight_usd") is not None
        else (demo_inputs["freight_usd"] if is_demo else 0.0)
    )
    insurance_usd = (
        args["insurance_usd"]
        if args.get("insurance_usd") is not None
        else (demo_inputs["insurance_usd"] if is_demo else 0.0)
    )
    brokerage_usd = (
        args["brokerage_usd"]
        if args.get("brokerage_usd") is not None
        else (demo_inputs["brokerage_usd"] if is_demo else 0.0)
    )
    packaging_usd = (
        args["packaging_usd"]
        if args.get("packaging_usd") is not None
        else (demo_inputs["packaging_usd"] if is_demo else 0.0)
    )
    receiving_3pl_usd = (
        args["receiving_3pl_usd"]
        if args.get("receiving_3pl_usd") is not None
        else (demo_inputs["receiving_3pl_usd"] if is_demo else 0.0)
    )
    allocation_basis = (
        args["allocation_basis"]
        if args.get("allocation_basis") is not None
        else (demo_inputs["allocation_basis"] if is_demo else "value")
    )
    tariff_shock_pcts = (
        args["tariff_shock_pcts"]
        if args.get("tariff_shock_pcts") is not None
        else (demo_inputs["tariff_shock_pcts"] if is_demo else (0.0, 10.0, 25.0, 50.0))
    )
    target_margin_pct = (
        args["target_margin_pct"]
        if args.get("target_margin_pct") is not None
        else (demo_inputs["target_margin_pct"] if is_demo else 50.0)
    )
    fee_rate_pct = (
        args["fee_rate_pct"]
        if args.get("fee_rate_pct") is not None
        else (demo_inputs["fee_rate_pct"] if is_demo else 8.5)
    )
    raw_shipment_id = args.get("shipment_id")
    if raw_shipment_id is not None and str(raw_shipment_id).strip():
        shipment_id = str(raw_shipment_id)
    else:
        shipment_id = str(demo_inputs["shipment_id"]) if is_demo else "SHIP-001"

    report = compute_landed_costs(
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

    fmt = str(args.get("format") or "json").strip().lower()
    if fmt == "json":
        return report
    if fmt == "markdown":
        out = dict(report)
        rendered = render_landed_cost_markdown(report)
        out["format"] = fmt
        out["content"] = rendered
        out["rendered"] = rendered
        return out
    if fmt == "terminal":
        out = dict(report)
        rendered = render_landed_cost_terminal(report)
        out["format"] = fmt
        out["content"] = rendered
        out["rendered"] = rendered
        return out
    raise ValueError(f"Unsupported landed_cost format {fmt!r}. Use json|markdown|terminal.")


def tool_dead_stock(args: dict[str, Any]) -> dict[str, Any]:
    """Audit inventory dead-stock aging, carrying-cost bleed, GMROI, and 5-tier cash-positive liquidation ladder."""
    from omni_one.packs.dead_stock import (
        analyze_dead_stock,
        make_demo_dead_stock_items,
        render_dead_stock_markdown,
        render_dead_stock_terminal,
    )

    raw_seed = args.get("seed", 42)
    if isinstance(raw_seed, bool):
        raise ValueError("seed must be an integer")
    seed = int(raw_seed if raw_seed is not None else 42)

    shop = str(args.get("shop") or "our shop")
    data: list[dict[str, Any]] | dict[str, Any]

    raw_inv_key: str | None = None
    for cand_key in ("inventory_items", "items", "inventory"):
        if cand_key in args and args[cand_key] is not None:
            raw_inv_key = cand_key
            break

    if raw_inv_key is not None:
        raw_items = args[raw_inv_key]
        if not isinstance(raw_items, list) or not all(isinstance(item, dict) for item in raw_items):
            raise ValueError(f"{raw_inv_key} must be a list of inventory item dicts")
        data = raw_items
    elif "close" in args and args["close"] is not None:
        raw_close = args["close"]
        if not isinstance(raw_close, dict):
            raise ValueError("close must be a dict")
        data = raw_close
    elif args.get("folder") or args.get("close_dir"):
        close_obj, _ = _load_or_build_close_and_proof(args)
        data = close_obj
    elif args.get("demo", True):
        data = make_demo_dead_stock_items(seed=seed, shop=shop)
    else:
        raise ValueError("Provide inventory_items, items, close, close_dir, folder, or set demo=True.")

    monthly_carrying_cost_pct = (
        args["monthly_carrying_cost_pct"]
        if args.get("monthly_carrying_cost_pct") is not None
        else 2.0
    )
    fee_rate_pct = args["fee_rate_pct"] if args.get("fee_rate_pct") is not None else 8.5
    shipping_per_unit_usd = (
        args["shipping_per_unit_usd"] if args.get("shipping_per_unit_usd") is not None else 4.50
    )
    holding_horizon_months = (
        args["holding_horizon_months"] if args.get("holding_horizon_months") is not None else 6
    )
    markdown_tiers_pct = (
        args["markdown_tiers_pct"]
        if args.get("markdown_tiers_pct") is not None
        else (0.0, 15.0, 25.0, 40.0, 60.0)
    )

    report = analyze_dead_stock(
        data,
        monthly_carrying_cost_pct=monthly_carrying_cost_pct,
        fee_rate_pct=fee_rate_pct,
        shipping_per_unit_usd=shipping_per_unit_usd,
        holding_horizon_months=holding_horizon_months,
        markdown_tiers_pct=markdown_tiers_pct,
        shop=shop,
    )

    fmt = str(args.get("format") or "json").strip().lower()
    if fmt == "json":
        return report
    if fmt == "markdown":
        out = dict(report)
        rendered = render_dead_stock_markdown(report)
        out["format"] = fmt
        out["content"] = rendered
        out["rendered"] = rendered
        return out
    if fmt == "terminal":
        out = dict(report)
        rendered = render_dead_stock_terminal(report)
        out["format"] = fmt
        out["content"] = rendered
        out["rendered"] = rendered
        return out
    raise ValueError(f"Unsupported dead_stock format {fmt!r}. Use json|markdown|terminal.")


def tool_ad_roas(args: dict[str, Any]) -> dict[str, Any]:
    """Analyze multi-channel ad-spend POAS, break-even ROAS & zero-sum Hamilton stop-loss reallocation."""
    from omni_one.packs.ad_roas import (
        analyze_ad_roas,
        make_demo_ad_campaigns,
        render_ad_roas_markdown,
        render_ad_roas_terminal,
    )

    raw_seed = args.get("seed", 42)
    if isinstance(raw_seed, bool):
        raise ValueError("seed must be an integer")
    seed = int(raw_seed if raw_seed is not None else 42)

    fmt = str(args.get("format") or "json").strip().lower()
    if fmt not in {"json", "markdown", "terminal"}:
        raise ValueError(f"Unsupported ad_roas format {fmt!r}. Use json|markdown|terminal.")

    shop = str(args.get("shop") or "our shop")
    campaigns_data: list[dict[str, Any]]
    if "campaigns" in args and args["campaigns"] is not None:
        raw_campaigns = args["campaigns"]
        if not isinstance(raw_campaigns, list) or not all(
            isinstance(item, dict) for item in raw_campaigns
        ):
            raise ValueError("campaigns must be a list of campaign dicts")
        campaigns_data = raw_campaigns
    elif args.get("demo", True):
        campaigns_data = make_demo_ad_campaigns(seed=seed, shop=shop)
    else:
        raise ValueError("Provide campaigns or set demo=True.")

    close_obj: dict[str, Any] | None = None
    if "close" in args and args["close"] is not None:
        raw_close = args["close"]
        if not isinstance(raw_close, dict):
            raise ValueError("close must be a dict")
        close_obj = raw_close
    elif args.get("folder") or args.get("close_dir"):
        close_obj, _ = _load_or_build_close_and_proof(args)

    contribution_margin_pct = args.get("contribution_margin_pct")
    target_profit_margin_pct = (
        args["target_profit_margin_pct"]
        if args.get("target_profit_margin_pct") is not None
        else 15.0
    )
    period_days = args["period_days"] if args.get("period_days") is not None else 7

    report = analyze_ad_roas(
        campaigns_data,
        contribution_margin_pct=contribution_margin_pct,
        close=close_obj,
        target_profit_margin_pct=target_profit_margin_pct,
        period_days=period_days,
        shop=shop,
    )

    if fmt == "json":
        return report
    out = dict(report)
    rendered = (
        render_ad_roas_markdown(report)
        if fmt == "markdown"
        else render_ad_roas_terminal(report)
    )
    out["format"] = fmt
    out["content"] = rendered
    out["rendered"] = rendered
    return out


def tool_cfo_brief(args: dict[str, Any]) -> dict[str, Any]:
    """Orchestrate 10 deterministic engines into a Merkle-sealed Autonomous CFO Decision Brief."""
    from omni_one.infra.store import atomic_write_text
    from omni_one.packs.cfo_orchestrator import (
        build_cfo_brief,
        render_cfo_brief_html,
        render_cfo_brief_markdown,
        render_cfo_brief_terminal,
        verify_cfo_brief,
    )

    raw_seed = args.get("seed", 42)
    if isinstance(raw_seed, bool):
        raise ValueError("seed must be an integer")
    seed = int(raw_seed if raw_seed is not None else 42)

    fmt = str(args.get("format") or "json").strip().lower()
    if fmt not in {"json", "markdown", "terminal", "html"}:
        raise ValueError(f"Unsupported cfo_brief format {fmt!r}. Use json|markdown|terminal|html.")

    shop = str(args.get("shop") or "our shop")
    opening_cash_usd = (
        args["opening_cash_usd"] if args.get("opening_cash_usd") is not None else 850.0
    )
    income_tax_rate_pct = (
        args["income_tax_rate_pct"] if args.get("income_tax_rate_pct") is not None else 25.0
    )
    include_html = bool(args.get("include_html", False))
    verify_flag = True if args.get("verify") is None else bool(args.get("verify"))

    raw_proof = args.get("proof")
    if raw_proof is not None and not isinstance(raw_proof, dict):
        raise ValueError("proof must be a dict")

    close_obj: dict[str, Any] | None = None
    proof_obj: dict[str, Any] | None = raw_proof
    use_demo = bool(args.get("demo", True))

    if "close" in args and args["close"] is not None:
        raw_close = args["close"]
        if not isinstance(raw_close, dict):
            raise ValueError("close must be a dict")
        close_obj = raw_close
        use_demo = False
    elif args.get("folder") or args.get("close_dir"):
        close_obj, loaded_proof = _load_or_build_close_and_proof(args)
        if proof_obj is None:
            proof_obj = loaded_proof
        use_demo = False

    brief = build_cfo_brief(
        close=close_obj,
        proof=proof_obj,
        demo=use_demo,
        seed=seed,
        shop=shop,
        opening_cash_usd=opening_cash_usd,
        income_tax_rate_pct=income_tax_rate_pct,
        include_html=include_html,
    )

    out: dict[str, Any] = dict(brief)
    if verify_flag:
        out["verification"] = verify_cfo_brief(brief)

    raw_html_out = args.get("html_out")
    if raw_html_out:
        safe_out = _resolve_safe_out_path(str(raw_html_out), default_filename="cfo_brief.html")
        html_doc = str(brief.get("html_brief") or render_cfo_brief_html(brief))
        written_path = atomic_write_text(safe_out, html_doc)
        raw_bytes = html_doc.encode("utf-8")
        out["html_out"] = written_path
        out["html_bytes"] = len(raw_bytes)
        out["html_sha256"] = hashlib.sha256(raw_bytes).hexdigest()

    if fmt == "json":
        return out
    if fmt == "markdown":
        rendered = render_cfo_brief_markdown(brief)
        out["format"] = fmt
        out["content"] = rendered
        out["rendered"] = rendered
        return out
    if fmt == "terminal":
        rendered = render_cfo_brief_terminal(brief)
        out["format"] = fmt
        out["content"] = rendered
        out["rendered"] = rendered
        return out
    rendered_html = str(brief.get("html_brief") or render_cfo_brief_html(brief))
    out["format"] = fmt
    out["content"] = rendered_html
    out["rendered"] = rendered_html
    out["html_brief"] = rendered_html
    return out


def tool_subscriptions(args: dict[str, Any]) -> dict[str, Any]:
    """Analyze recurring revenue MRR/ARR waterfall, NRR/GRR, Quick Ratio, implied LTV & dunning recovery."""
    from omni_one.packs.subscription_metrics import (
        analyze_subscriptions,
        make_demo_subscription_ledger,
        render_subscriptions_markdown,
        render_subscriptions_terminal,
    )

    raw_seed = args.get("seed", 42)
    if isinstance(raw_seed, bool):
        raise ValueError("seed must be an integer")
    seed = int(raw_seed if raw_seed is not None else 42)

    fmt = str(args.get("format") or "json").strip().lower()
    if fmt not in {"json", "markdown", "terminal"}:
        raise ValueError(f"Unsupported subscriptions format {fmt!r}. Use json|markdown|terminal.")

    shop = str(args.get("shop") or "our shop")
    period_label = str(args.get("period_label") or "2026-11")
    gross_margin_pct = (
        args["gross_margin_pct"] if args.get("gross_margin_pct") is not None else 65.0
    )

    records_data: list[dict[str, Any]] | dict[str, Any]
    if "records" in args and args["records"] is not None:
        raw_records = args["records"]
        if isinstance(raw_records, list):
            if not all(isinstance(item, dict) for item in raw_records):
                raise ValueError("records must be a list of subscription dicts")
            records_data = raw_records
        elif isinstance(raw_records, dict):
            records_data = raw_records
        else:
            raise ValueError("records must be a list of subscription dicts or a wrapper dict")
    elif "subscriptions" in args and args["subscriptions"] is not None:
        raw_subs = args["subscriptions"]
        if isinstance(raw_subs, list):
            if not all(isinstance(item, dict) for item in raw_subs):
                raise ValueError("subscriptions must be a list of subscription dicts")
            records_data = raw_subs
        elif isinstance(raw_subs, dict):
            records_data = raw_subs
        else:
            raise ValueError("subscriptions must be a list of subscription dicts or a wrapper dict")
    elif args.get("demo", True):
        records_data = make_demo_subscription_ledger(seed=seed, shop=shop)
    else:
        raise ValueError("Provide records or set demo=True.")

    report = analyze_subscriptions(
        records_data,
        gross_margin_pct=gross_margin_pct,
        period_label=period_label,
        shop=shop,
    )

    if fmt == "json":
        return report
    out = dict(report)
    rendered = (
        render_subscriptions_markdown(report)
        if fmt == "markdown"
        else render_subscriptions_terminal(report)
    )
    out["format"] = fmt
    out["content"] = rendered
    out["rendered"] = rendered
    return out


def tool_nexus(args: dict[str, Any]) -> dict[str, Any]:
    """Audit trailing-12-month US multi-state orders across all 51 jurisdictions for Wayfair economic sales-tax nexus."""
    from omni_one.packs.nexus_monitor import (
        audit_economic_nexus,
        make_demo_nexus_orders,
        render_nexus_markdown,
        render_nexus_terminal,
    )

    raw_seed = args.get("seed", 42)
    if isinstance(raw_seed, bool):
        raise ValueError("seed must be an integer")
    seed = int(raw_seed if raw_seed is not None else 42)

    fmt = str(args.get("format") or "json").strip().lower()
    if fmt not in {"json", "markdown", "terminal"}:
        raise ValueError(f"Unsupported nexus format {fmt!r}. Use json|markdown|terminal.")

    shop = str(args.get("shop") or "our shop")
    registered_states = args.get("registered_states")
    approaching_pct = args["approaching_pct"] if args.get("approaching_pct") is not None else 80.0

    orders_data: list[dict[str, Any]] | dict[str, Any]
    if "orders" in args and args["orders"] is not None:
        raw_orders = args["orders"]
        if isinstance(raw_orders, list):
            if not all(isinstance(item, dict) for item in raw_orders):
                raise ValueError("orders must be a list of order dicts")
            orders_data = raw_orders
        elif isinstance(raw_orders, dict):
            orders_data = raw_orders
        else:
            raise ValueError("orders must be a list of order dicts or a wrapper dict")
    elif "state_sales" in args and args["state_sales"] is not None:
        raw_ss = args["state_sales"]
        if not isinstance(raw_ss, dict):
            raise ValueError("state_sales must be a dict mapping state codes to sales dicts or numbers")
        normalized_states: dict[str, dict[str, Any]] = {}
        for st_key, st_val in raw_ss.items():
            if isinstance(st_val, dict):
                normalized_states[str(st_key)] = dict(st_val)
            else:
                normalized_states[str(st_key)] = {"gross_sales_usd": st_val}
        orders_data = {"states": normalized_states}
    elif args.get("demo", True):
        orders_data = make_demo_nexus_orders(seed=seed, shop=shop)
    else:
        raise ValueError("Provide orders or set demo=True.")

    report = audit_economic_nexus(
        orders_data,
        registered_states=registered_states,
        approaching_pct=approaching_pct,
        shop=shop,
    )

    if fmt == "json":
        return report
    out = dict(report)
    rendered = render_nexus_markdown(report) if fmt == "markdown" else render_nexus_terminal(report)
    out["format"] = fmt
    out["content"] = rendered
    out["rendered"] = rendered
    return out


def tool_payouts(args: dict[str, Any]) -> dict[str, Any]:
    """Reconcile multi-processor settlement batches against bank deposits to the exact penny."""
    from omni_one.packs.payout_reconciler import (
        make_demo_payout_dataset,
        reconcile_payouts,
        render_payouts_markdown,
        render_payouts_terminal,
    )

    raw_seed = args.get("seed", 42)
    if isinstance(raw_seed, bool):
        raise ValueError("seed must be an integer")
    seed = int(raw_seed if raw_seed is not None else 42)

    fmt = str(args.get("format") or "json").strip().lower()
    if fmt not in {"json", "markdown", "terminal"}:
        raise ValueError(f"Unsupported payouts format {fmt!r}. Use json|markdown|terminal.")

    shop = str(args.get("shop") or "our shop")

    has_deposits = False
    deposits_data: list[dict[str, Any]] | None = None
    for dep_key in ("bank_deposits", "deposits"):
        if dep_key in args and args[dep_key] is not None:
            raw_deps = args[dep_key]
            if not isinstance(raw_deps, list) or not all(isinstance(it, dict) for it in raw_deps):
                raise ValueError(f"{dep_key} must be a list of bank deposit dicts")
            deposits_data = raw_deps
            has_deposits = True
            break

    batches_data: list[dict[str, Any]] | dict[str, Any]
    batch_key_found: str | None = None
    for b_key in ("batches", "payouts", "settlements"):
        if b_key in args and args[b_key] is not None:
            batch_key_found = b_key
            break

    if batch_key_found is not None:
        raw_batches = args[batch_key_found]
        if isinstance(raw_batches, list):
            if not all(isinstance(it, dict) for it in raw_batches):
                raise ValueError(f"{batch_key_found} must be a list of settlement dicts")
            batches_data = raw_batches
        elif isinstance(raw_batches, dict):
            batches_data = raw_batches
        else:
            raise ValueError(
                f"{batch_key_found} must be a list of settlement dicts or a wrapper dict"
            )
    elif has_deposits:
        batches_data = []
    elif args.get("demo", True):
        batches_data = make_demo_payout_dataset(seed=seed, shop=shop)
    else:
        raise ValueError("Provide batches/bank_deposits or set demo=True.")

    report = reconcile_payouts(batches_data, deposits_data, shop=shop)

    if fmt == "json":
        return report
    out = dict(report)
    rendered = (
        render_payouts_markdown(report) if fmt == "markdown" else render_payouts_terminal(report)
    )
    out["format"] = fmt
    out["content"] = rendered
    out["rendered"] = rendered
    return out


def tool_chargebacks(args: dict[str, Any]) -> dict[str, Any]:
    """Audit Visa VAMP / Mastercard ECP chargeback compliance, return fraud, SKU defects & open representment."""
    from omni_one.packs.chargeback_shield import (
        audit_chargeback_shield,
        make_demo_chargeback_events,
        render_chargeback_markdown,
        render_chargeback_terminal,
    )

    raw_seed = args.get("seed", 42)
    if isinstance(raw_seed, bool):
        raise ValueError("seed must be an integer")
    seed = int(raw_seed if raw_seed is not None else 42)

    fmt = str(args.get("format") or "json").strip().lower()
    if fmt not in {"json", "markdown", "terminal"}:
        raise ValueError(f"Unsupported chargebacks format {fmt!r}. Use json|markdown|terminal.")

    shop = str(args.get("shop") or "our shop")
    dispute_fee_usd = (
        args["dispute_fee_usd"] if args.get("dispute_fee_usd") is not None else 15.0
    )
    raw_salt = args.get("salt")
    if raw_salt is None:
        salt = "omni-one-v32"
    elif isinstance(raw_salt, str):
        salt = raw_salt
    else:
        raise ValueError("salt must be a string")

    events_data: list[dict[str, Any]] | dict[str, Any]
    if "events" in args and args["events"] is not None:
        raw_events = args["events"]
        if isinstance(raw_events, list):
            if not all(isinstance(it, dict) for it in raw_events):
                raise ValueError("events must be a list of event dicts")
            events_data = raw_events
        elif isinstance(raw_events, dict):
            events_data = raw_events
        else:
            raise ValueError("events must be a list of event dicts or a wrapper dict")
    elif "orders" in args and args["orders"] is not None:
        raw_orders = args["orders"]
        if isinstance(raw_orders, list):
            if not all(isinstance(it, dict) for it in raw_orders):
                raise ValueError("orders must be a list of event dicts")
            events_data = raw_orders
        elif isinstance(raw_orders, dict):
            events_data = raw_orders
        else:
            raise ValueError("orders must be a list of event dicts or a wrapper dict")
    elif args.get("demo", True):
        events_data = make_demo_chargeback_events(seed=seed, shop=shop)
    else:
        raise ValueError("Provide events or set demo=True.")

    report = audit_chargeback_shield(
        events_data,
        dispute_fee_usd=dispute_fee_usd,
        salt=salt,
        shop=shop,
    )

    if fmt == "json":
        return report
    out = dict(report)
    rendered = (
        render_chargeback_markdown(report)
        if fmt == "markdown"
        else render_chargeback_terminal(report)
    )
    out["format"] = fmt
    out["content"] = rendered
    out["rendered"] = rendered
    return out


def tool_statements(args: dict[str, Any]) -> dict[str, Any]:
    """Build a 4-way reconciled GAAP 3-statement financial package (P&L, Cash Flows, Balance Sheet & ratios)."""
    from omni_one.infra.store import atomic_write_text
    from omni_one.packs.financial_statements import (
        build_financial_statements,
        make_demo_financial_period,
        render_financial_statements_html,
        render_financial_statements_markdown,
        render_financial_statements_terminal,
    )

    raw_seed = args.get("seed", 42)
    if isinstance(raw_seed, bool):
        raise ValueError("seed must be an integer")
    seed = int(raw_seed if raw_seed is not None else 42)

    fmt = str(args.get("format") or "json").strip().lower()
    if fmt not in {"json", "markdown", "terminal", "html"}:
        raise ValueError(
            f"Unsupported statements format {fmt!r}. Use json|markdown|terminal|html."
        )

    shop = str(args.get("shop") or "our shop")
    explicit_shop = str(args["shop"]) if args.get("shop") is not None else None
    include_html = bool(args.get("include_html", False))

    period_sections = (
        "opening_balance_sheet",
        "income_activity",
        "working_capital_ending",
        "capital_and_financing",
    )
    period_data: dict[str, Any]
    shop_arg: str | None
    if "period_data" in args and args["period_data"] is not None:
        raw_pd = args["period_data"]
        if not isinstance(raw_pd, dict):
            raise ValueError("period_data must be a dict")
        period_data = raw_pd
        shop_arg = explicit_shop
    elif any(k in args and args[k] is not None for k in period_sections):
        period_data = {}
        for k in ("shop", "period_label", "as_of_date", *period_sections):
            if k in args and args[k] is not None:
                period_data[k] = args[k]
        shop_arg = explicit_shop
    elif args.get("demo", True):
        period_data = make_demo_financial_period(seed=seed, shop=shop)
        shop_arg = shop
    else:
        raise ValueError("Provide period_data or set demo=True.")

    report = build_financial_statements(
        period_data,
        include_html=include_html,
        shop=shop_arg,
    )

    out: dict[str, Any] = dict(report)
    raw_html_out = args.get("html_out")
    if raw_html_out:
        safe_out = _resolve_safe_out_path(str(raw_html_out), default_filename="statements.html")
        html_doc = str(report.get("html_report") or render_financial_statements_html(report))
        written_path = atomic_write_text(safe_out, html_doc)
        raw_bytes = html_doc.encode("utf-8")
        out["html_out"] = written_path
        out["html_bytes"] = len(raw_bytes)
        out["html_sha256"] = hashlib.sha256(raw_bytes).hexdigest()

    if fmt == "json":
        return out
    if fmt == "markdown":
        rendered = render_financial_statements_markdown(report)
        out["format"] = fmt
        out["content"] = rendered
        out["rendered"] = rendered
        return out
    if fmt == "terminal":
        rendered = render_financial_statements_terminal(report)
        out["format"] = fmt
        out["content"] = rendered
        out["rendered"] = rendered
        return out
    rendered_html = str(report.get("html_report") or render_financial_statements_html(report))
    out["format"] = fmt
    out["content"] = rendered_html
    out["rendered"] = rendered_html
    out["html_report"] = rendered_html
    return out


def tool_rebalance(args: dict[str, Any]) -> dict[str, Any]:
    """Compute statistical safety stock, ROP, and ROI-positive inter-warehouse transfer orders."""
    from omni_one.packs.warehouse_rebalancer import (
        make_demo_warehouse_network,
        plan_warehouse_rebalance,
        render_rebalance_markdown,
        render_rebalance_terminal,
    )

    raw_seed = args.get("seed", 42)
    if isinstance(raw_seed, bool):
        raise ValueError("seed must be an integer")
    seed = int(raw_seed if raw_seed is not None else 42)

    fmt = str(args.get("format") or "json").strip().lower()
    if fmt not in {"json", "markdown", "terminal"}:
        raise ValueError(f"Unsupported rebalance format {fmt!r}. Use json|markdown|terminal.")

    shop = str(args.get("shop") or "our shop")
    service_level = args["service_level"] if args.get("service_level") is not None else 0.95
    target_cover_days = (
        args["target_cover_days"] if args.get("target_cover_days") is not None else 30
    )
    min_donor_cover_days = (
        args["min_donor_cover_days"] if args.get("min_donor_cover_days") is not None else 35
    )
    default_lane_cost_usd = (
        args["default_lane_cost_usd"] if args.get("default_lane_cost_usd") is not None else 2.50
    )

    lanes_data: list[dict[str, Any]] | None = None
    if "lanes" in args and args["lanes"] is not None:
        raw_lanes = args["lanes"]
        if not isinstance(raw_lanes, list) or not all(isinstance(it, dict) for it in raw_lanes):
            raise ValueError("lanes must be a list of lane dicts")
        lanes_data = raw_lanes

    network_data: dict[str, Any] | list[dict[str, Any]]
    if "network_data" in args and args["network_data"] is not None:
        raw_nd = args["network_data"]
        if isinstance(raw_nd, list):
            if not all(isinstance(it, dict) for it in raw_nd):
                raise ValueError("network_data list must contain node-SKU dicts")
            network_data = (
                {"nodes": raw_nd, "lanes": lanes_data} if lanes_data is not None else raw_nd
            )
        elif isinstance(raw_nd, dict):
            if lanes_data is not None and "lanes" not in raw_nd:
                network_data = {**raw_nd, "lanes": lanes_data}
            else:
                network_data = raw_nd
        else:
            raise ValueError("network_data must be a dict or a list of node-SKU dicts")
    elif "nodes" in args and args["nodes"] is not None:
        raw_nodes = args["nodes"]
        if not isinstance(raw_nodes, list) or not all(isinstance(it, dict) for it in raw_nodes):
            raise ValueError("nodes must be a list of node-SKU dicts")
        network_data = {"nodes": raw_nodes, "lanes": lanes_data or []}
    elif "cells" in args and args["cells"] is not None:
        raw_cells = args["cells"]
        if not isinstance(raw_cells, list) or not all(isinstance(it, dict) for it in raw_cells):
            raise ValueError("cells must be a list of node-SKU dicts")
        network_data = {"nodes": raw_cells, "lanes": lanes_data or []}
    elif args.get("demo", True):
        network_data = make_demo_warehouse_network(seed=seed, shop=shop)
    else:
        raise ValueError("Provide network_data, nodes, or set demo=True.")

    report = plan_warehouse_rebalance(
        network_data,
        service_level=service_level,
        target_cover_days=target_cover_days,
        min_donor_cover_days=min_donor_cover_days,
        default_lane_cost_usd=default_lane_cost_usd,
        shop=shop,
    )

    if fmt == "json":
        return report
    out = dict(report)
    rendered = (
        render_rebalance_markdown(report) if fmt == "markdown" else render_rebalance_terminal(report)
    )
    out["format"] = fmt
    out["content"] = rendered
    out["rendered"] = rendered
    return out


def tool_ar_aging(args: dict[str, Any]) -> dict[str, Any]:
    """Audit B2B wholesale AR aging, DSO, ASC 326 CECL allowance, credit holds & collections queue."""
    from omni_one.packs.ar_aging import (
        audit_ar_aging,
        make_demo_ar_ledger,
        render_ar_aging_markdown,
        render_ar_aging_terminal,
    )

    raw_seed = args.get("seed", 42)
    if isinstance(raw_seed, bool):
        raise ValueError("seed must be an integer")
    seed = int(raw_seed if raw_seed is not None else 42)

    fmt = str(args.get("format") or "json").strip().lower()
    if fmt not in {"json", "markdown", "terminal"}:
        raise ValueError(f"Unsupported ar_aging format {fmt!r}. Use json|markdown|terminal.")

    shop = str(args.get("shop") or "our shop")
    as_of_date = args.get("as_of_date")
    period_credit_sales_usd = args.get("period_credit_sales_usd")
    period_days = args["period_days"] if args.get("period_days") is not None else 30

    accounts_data: list[dict[str, Any]] | None = None
    if "accounts" in args and args["accounts"] is not None:
        raw_accounts = args["accounts"]
        if not isinstance(raw_accounts, list) or not all(
            isinstance(it, dict) for it in raw_accounts
        ):
            raise ValueError("accounts must be a list of account dicts")
        accounts_data = raw_accounts

    ledger_data: dict[str, Any] | list[dict[str, Any]]
    if "ledger_data" in args and args["ledger_data"] is not None:
        raw_ld = args["ledger_data"]
        if isinstance(raw_ld, list):
            if not all(isinstance(it, dict) for it in raw_ld):
                raise ValueError("ledger_data list must contain invoice dicts")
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
            raise ValueError("ledger_data must be a dict or a list of invoice dicts")
    elif "invoices" in args and args["invoices"] is not None:
        raw_inv = args["invoices"]
        if not isinstance(raw_inv, list) or not all(isinstance(it, dict) for it in raw_inv):
            raise ValueError("invoices must be a list of invoice dicts")
        ledger_data = {"invoices": raw_inv, "accounts": accounts_data or []}
    elif accounts_data is not None:
        ledger_data = {"invoices": [], "accounts": accounts_data}
    elif args.get("demo", True):
        ledger_data = make_demo_ar_ledger(seed=seed, shop=shop)
    else:
        raise ValueError("Provide ledger_data, invoices, or set demo=True.")

    report = audit_ar_aging(
        ledger_data,
        as_of_date=as_of_date,
        period_credit_sales_usd=period_credit_sales_usd,
        period_days=period_days,
        shop=shop,
    )

    if fmt == "json":
        return report
    out = dict(report)
    rendered = (
        render_ar_aging_markdown(report) if fmt == "markdown" else render_ar_aging_terminal(report)
    )
    out["format"] = fmt
    out["content"] = rendered
    out["rendered"] = rendered
    return out


def tool_promo_audit(args: dict[str, Any]) -> dict[str, Any]:
    """Audit promo codes, leaked coupons & discount-stacking margin erosion with exact Hamilton apportionment."""
    from omni_one.packs.promo_auditor import (
        audit_promo_margins,
        make_demo_promo_orders,
        render_promo_markdown,
        render_promo_terminal,
    )

    raw_seed = args.get("seed", 42)
    if isinstance(raw_seed, bool):
        raise ValueError("seed must be an integer")
    seed = int(raw_seed if raw_seed is not None else 42)

    fmt = str(args.get("format") or "json").strip().lower()
    if fmt not in {"json", "markdown", "terminal"}:
        raise ValueError(f"Unsupported promo_audit format {fmt!r}. Use json|markdown|terminal.")

    shop = str(args.get("shop") or "our shop")
    max_discount_cap_pct = (
        args["max_discount_cap_pct"] if args.get("max_discount_cap_pct") is not None else 25.0
    )
    min_margin_floor_pct = (
        args["min_margin_floor_pct"] if args.get("min_margin_floor_pct") is not None else 15.0
    )
    leak_usage_threshold = (
        args["leak_usage_threshold"] if args.get("leak_usage_threshold") is not None else 5
    )
    period_days = args["period_days"] if args.get("period_days") is not None else 7

    orders_data: list[dict[str, Any]] | dict[str, Any]
    if "orders" in args and args["orders"] is not None:
        raw_orders = args["orders"]
        if isinstance(raw_orders, list):
            if not all(isinstance(it, dict) for it in raw_orders):
                raise ValueError("orders must be a list of order dicts")
            orders_data = raw_orders
        elif isinstance(raw_orders, dict):
            orders_data = raw_orders
        else:
            raise ValueError("orders must be a list of order dicts or a wrapper dict")
    elif args.get("demo", True):
        orders_data = make_demo_promo_orders(seed=seed, shop=shop)
    else:
        raise ValueError("Provide orders or set demo=True.")

    report = audit_promo_margins(
        orders_data,
        max_discount_cap_pct=max_discount_cap_pct,
        min_margin_floor_pct=min_margin_floor_pct,
        leak_usage_threshold=leak_usage_threshold,
        period_days=period_days,
        shop=shop,
    )

    if fmt == "json":
        return report
    out = dict(report)
    rendered = render_promo_markdown(report) if fmt == "markdown" else render_promo_terminal(report)
    out["format"] = fmt
    out["content"] = rendered
    out["rendered"] = rendered
    return out


def tool_budget_variance(args: dict[str, Any]) -> dict[str, Any]:
    """Analyze operating Budget-vs-Actuals, SKU Price/Volume variance, and full-year reforecast with 3-way 0c conservation."""
    from omni_one.packs.budget_variance import (
        analyze_budget_variance,
        make_demo_budget_plan,
        render_budget_markdown,
        render_budget_terminal,
    )

    raw_seed = args.get("seed", 42)
    if isinstance(raw_seed, bool):
        raise ValueError("seed must be an integer")
    seed = int(raw_seed if raw_seed is not None else 42)

    fmt = str(args.get("format") or "json").strip().lower()
    if fmt not in {"json", "markdown", "terminal"}:
        raise ValueError(
            f"Unsupported budget_variance format {fmt!r}. Use json|markdown|terminal."
        )

    shop = str(args.get("shop") or "our shop")
    explicit_shop = str(args["shop"]) if args.get("shop") is not None else None
    material_threshold_pct = (
        args["material_threshold_pct"] if args.get("material_threshold_pct") is not None else 5.0
    )

    lines_data: list[dict[str, Any]] | None = None
    if "lines" in args and args["lines"] is not None:
        raw_lines = args["lines"]
        if not isinstance(raw_lines, list) or not all(isinstance(it, dict) for it in raw_lines):
            raise ValueError("lines must be a list of P&L budget line dicts")
        lines_data = raw_lines

    sku_pv_data: list[dict[str, Any]] | None = None
    if "sku_pv" in args and args["sku_pv"] is not None:
        raw_sku_pv = args["sku_pv"]
        if not isinstance(raw_sku_pv, list) or not all(isinstance(it, dict) for it in raw_sku_pv):
            raise ValueError("sku_pv must be a list of SKU price/volume dicts")
        sku_pv_data = raw_sku_pv

    plan_dict: dict[str, Any]
    shop_arg: str | None
    if "plan_data" in args and args["plan_data"] is not None:
        raw_pd = args["plan_data"]
        if not isinstance(raw_pd, dict):
            raise ValueError("plan_data must be a dict")
        plan_dict = dict(raw_pd)
        if lines_data is not None and "lines" not in plan_dict:
            plan_dict["lines"] = lines_data
        if sku_pv_data is not None and "sku_pv" not in plan_dict:
            plan_dict["sku_pv"] = sku_pv_data
        shop_arg = explicit_shop
    elif lines_data is not None or sku_pv_data is not None:
        plan_dict = {}
        for meta_key in ("shop", "fiscal_year", "period_label", "completed_months"):
            if meta_key in args and args[meta_key] is not None:
                plan_dict[meta_key] = args[meta_key]
        if lines_data is not None:
            plan_dict["lines"] = lines_data
        if sku_pv_data is not None:
            plan_dict["sku_pv"] = sku_pv_data
        shop_arg = explicit_shop
    elif args.get("demo", True):
        plan_dict = make_demo_budget_plan(seed=seed, shop=shop)
        shop_arg = shop
    else:
        raise ValueError("Provide plan_data, lines/sku_pv, or set demo=True.")

    report = analyze_budget_variance(
        plan_dict,
        material_threshold_pct=material_threshold_pct,
        shop=shop_arg,
    )

    if fmt == "json":
        return report
    out = dict(report)
    rendered = render_budget_markdown(report) if fmt == "markdown" else render_budget_terminal(report)
    out["format"] = fmt
    out["content"] = rendered
    out["rendered"] = rendered
    return out


def tool_suppliers(args: dict[str, Any]) -> dict[str, Any]:
    """Audit supplier OTIF, fill rate, defect rates & unit cost creep with 100-pt scorecard and 0c conservation."""
    from omni_one.packs.supplier_scorecard import (
        audit_supplier_scorecards,
        make_demo_supplier_pos,
        render_supplier_markdown,
        render_supplier_terminal,
    )

    raw_seed = args.get("seed", 42)
    if isinstance(raw_seed, bool):
        raise ValueError("seed must be an integer")
    seed = int(raw_seed if raw_seed is not None else 42)

    fmt = str(args.get("format") or "json").strip().lower()
    if fmt not in {"json", "markdown", "terminal"}:
        raise ValueError(f"Unsupported suppliers format {fmt!r}. Use json|markdown|terminal.")

    shop = str(args.get("shop") or "our shop")
    creep_alert_bps = args["creep_alert_bps"] if args.get("creep_alert_bps") is not None else 300
    otif_floor_pct = args["otif_floor_pct"] if args.get("otif_floor_pct") is not None else 90.0
    defect_ceiling_pct = (
        args["defect_ceiling_pct"] if args.get("defect_ceiling_pct") is not None else 2.0
    )

    pos_data: list[dict[str, Any]] | dict[str, Any]
    if "pos" in args and args["pos"] is not None:
        raw_pos = args["pos"]
        if isinstance(raw_pos, list):
            if not all(isinstance(it, dict) for it in raw_pos):
                raise ValueError("pos must be a list of PO dicts")
            pos_data = raw_pos
        elif isinstance(raw_pos, dict):
            pos_data = raw_pos
        else:
            raise ValueError("pos must be a list of PO dicts or a wrapper dict")
    elif "purchase_orders" in args and args["purchase_orders"] is not None:
        raw_po_list = args["purchase_orders"]
        if isinstance(raw_po_list, list):
            if not all(isinstance(it, dict) for it in raw_po_list):
                raise ValueError("purchase_orders must be a list of PO dicts")
            pos_data = raw_po_list
        elif isinstance(raw_po_list, dict):
            pos_data = raw_po_list
        else:
            raise ValueError("purchase_orders must be a list of PO dicts or a wrapper dict")
    elif args.get("demo", True):
        pos_data = make_demo_supplier_pos(seed=seed, shop=shop)
    else:
        raise ValueError("Provide pos, purchase_orders, or set demo=True.")

    report = audit_supplier_scorecards(
        pos_data,
        creep_alert_bps=creep_alert_bps,
        otif_floor_pct=otif_floor_pct,
        defect_ceiling_pct=defect_ceiling_pct,
        shop=shop,
    )

    if fmt == "json":
        return report
    out = dict(report)
    rendered = (
        render_supplier_markdown(report) if fmt == "markdown" else render_supplier_terminal(report)
    )
    out["format"] = fmt
    out["content"] = rendered
    out["rendered"] = rendered
    return out


def tool_payroll(args: dict[str, Any]) -> dict[str, Any]:
    """Audit employer payroll burden, wage-capped taxes, marginal commissions, LER & balanced accrual journal."""
    from omni_one.packs.payroll_burden import (
        audit_payroll_burden,
        make_demo_payroll_roster,
        render_payroll_markdown,
        render_payroll_terminal,
    )

    raw_seed = args.get("seed", 42)
    if isinstance(raw_seed, bool):
        raise ValueError("seed must be an integer")
    seed = int(raw_seed if raw_seed is not None else 42)

    fmt = str(args.get("format") or "json").strip().lower()
    if fmt not in {"json", "markdown", "terminal"}:
        raise ValueError(f"Unsupported payroll format {fmt!r}. Use json|markdown|terminal.")

    shop = str(args.get("shop") or "our shop")
    explicit_shop = str(args["shop"]) if args.get("shop") is not None else None
    net_revenue_usd = args.get("net_revenue_usd")
    gross_profit_usd = args.get("gross_profit_usd")

    employees_data: list[dict[str, Any]] | None = None
    if "employees" in args and args["employees"] is not None:
        raw_emps = args["employees"]
        if not isinstance(raw_emps, list) or not all(isinstance(it, dict) for it in raw_emps):
            raise ValueError("employees must be a list of employee dicts")
        employees_data = raw_emps

    roster_input: dict[str, Any] | list[dict[str, Any]]
    shop_arg: str | None
    if "roster_data" in args and args["roster_data"] is not None:
        raw_rd = args["roster_data"]
        if isinstance(raw_rd, dict):
            roster_dict = dict(raw_rd)
            if employees_data is not None and "employees" not in roster_dict:
                roster_dict["employees"] = employees_data
            if args.get("period_label") is not None and "period_label" not in roster_dict:
                roster_dict["period_label"] = args["period_label"]
            roster_input = roster_dict
        elif isinstance(raw_rd, list):
            if not all(isinstance(it, dict) for it in raw_rd):
                raise ValueError("roster_data list must contain employee dicts")
            roster_input = raw_rd
        else:
            raise ValueError("roster_data must be a dict or a list of employee dicts")
        shop_arg = explicit_shop
    elif employees_data is not None:
        roster_dict = {"employees": employees_data}
        if args.get("period_label") is not None:
            roster_dict["period_label"] = args["period_label"]
        roster_input = roster_dict
        shop_arg = explicit_shop
    elif args.get("demo", True):
        roster_input = make_demo_payroll_roster(seed=seed, shop=shop)
        shop_arg = shop
    else:
        raise ValueError("Provide roster_data, employees, or set demo=True.")

    report = audit_payroll_burden(
        roster_input,
        net_revenue_usd=net_revenue_usd,
        gross_profit_usd=gross_profit_usd,
        shop=shop_arg,
    )

    if fmt == "json":
        return report
    out = dict(report)
    rendered = render_payroll_markdown(report) if fmt == "markdown" else render_payroll_terminal(report)
    out["format"] = fmt
    out["content"] = rendered
    out["rendered"] = rendered
    return out


def tool_shipping_audit(args: dict[str, Any]) -> dict[str, Any]:
    """Audit parcel shipping invoices for GSR late deliveries, duplicates, surcharges, DIM traps & rate-shop overpays."""
    from omni_one.packs.shipping_auditor import (
        DEFAULT_DIM_DIVISOR,
        audit_shipping_invoices,
        make_demo_shipping_invoices,
        render_shipping_markdown,
        render_shipping_terminal,
    )

    raw_seed = args.get("seed", 42)
    if isinstance(raw_seed, bool):
        raise ValueError("seed must be an integer")
    seed = int(raw_seed if raw_seed is not None else 42)

    fmt = str(args.get("format") or "json").strip().lower()
    if fmt not in {"json", "markdown", "terminal"}:
        raise ValueError(
            f"Unsupported shipping_audit format {fmt!r}. Use json|markdown|terminal."
        )

    shop = str(args.get("shop") or "our shop")
    dim_divisor = args["dim_divisor"] if args.get("dim_divisor") is not None else DEFAULT_DIM_DIVISOR

    ship_data: list[dict[str, Any]] | dict[str, Any]
    if "shipments" in args and args["shipments"] is not None:
        raw_ships = args["shipments"]
        if isinstance(raw_ships, list):
            if not all(isinstance(it, dict) for it in raw_ships):
                raise ValueError("shipments must be a list of shipment dicts")
            ship_data = raw_ships
        elif isinstance(raw_ships, dict):
            ship_data = raw_ships
        else:
            raise ValueError("shipments must be a list of shipment dicts or a wrapper dict")
    elif "invoices" in args and args["invoices"] is not None:
        raw_invs = args["invoices"]
        if isinstance(raw_invs, list):
            if not all(isinstance(it, dict) for it in raw_invs):
                raise ValueError("invoices must be a list of shipment dicts")
            ship_data = raw_invs
        elif isinstance(raw_invs, dict):
            ship_data = raw_invs
        else:
            raise ValueError("invoices must be a list of shipment dicts or a wrapper dict")
    elif args.get("demo", True):
        ship_data = make_demo_shipping_invoices(seed=seed, shop=shop)
    else:
        raise ValueError("Provide shipments, invoices, or set demo=True.")

    report = audit_shipping_invoices(
        ship_data,
        dim_divisor=dim_divisor,
        shop=shop,
    )

    if fmt == "json":
        return report
    out = dict(report)
    rendered = (
        render_shipping_markdown(report) if fmt == "markdown" else render_shipping_terminal(report)
    )
    out["format"] = fmt
    out["content"] = rendered
    out["rendered"] = rendered
    return out


def tool_cap_table(args: dict[str, Any]) -> dict[str, Any]:
    """Simulate priced equity financing rounds, YC Post-Money SAFEs, convertible notes, option-pool shuffle & exit waterfalls."""
    from omni_one.packs.cap_table import (
        format_cap_table_markdown,
        simulate_cap_table,
    )
    from omni_one.sdk.ops_sidecars import _render_cap_table_terminal

    raw_seed = args.get("seed", 42)
    if isinstance(raw_seed, bool):
        raise ValueError("seed must be an integer")
    int(raw_seed if raw_seed is not None else 42)

    fmt = str(args.get("format") or "json").strip().lower()
    if fmt not in {"json", "markdown", "terminal"}:
        raise ValueError(f"Unsupported cap_table format {fmt!r}. Use json|markdown|terminal.")

    raw_demo = args.get("demo", True)
    if raw_demo is not None and not isinstance(raw_demo, bool):
        raise ValueError("demo must be a boolean")
    demo_flag = True if raw_demo is None else raw_demo

    raw_shop = args.get("shop_name") if args.get("shop_name") is not None else args.get("shop")
    if raw_shop is not None and not isinstance(raw_shop, str):
        raise ValueError("shop_name must be a string")
    shop_name = raw_shop if raw_shop is not None else "our shop"

    raw_round = args.get("round_name")
    if raw_round is not None and not isinstance(raw_round, str):
        raise ValueError("round_name must be a string")
    round_name = raw_round if raw_round is not None else "Series A"

    raw_part = args.get("participating_preferred")
    if raw_part is not None and not isinstance(raw_part, bool):
        raise ValueError("participating_preferred must be a boolean")

    raw_exits = args.get("exit_valuations_usd")
    if raw_exits is not None and not isinstance(raw_exits, list):
        raise ValueError("exit_valuations_usd must be a list of numbers")

    payload_obj: dict[str, Any] | None
    use_demo: bool
    if "cap_table_payload" in args and args["cap_table_payload"] is not None:
        raw_payload = args["cap_table_payload"]
        if not isinstance(raw_payload, dict):
            raise ValueError("cap_table_payload must be a dict")
        payload_obj = raw_payload
        use_demo = False
    elif any(
        k in args and args[k] is not None
        for k in ("pre_round_holders", "existing_holders", "holders")
    ):
        payload_obj = {}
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
            if k in args and args[k] is not None:
                payload_obj[k] = args[k]
        use_demo = False
    elif demo_flag:
        payload_obj = None
        use_demo = True
    else:
        raise ValueError("Provide cap_table_payload or set demo=True.")

    report = simulate_cap_table(
        payload_obj,
        demo=use_demo,
        shop_name=shop_name,
        round_name=round_name,
        pre_money_valuation_usd=args.get("pre_money_valuation_usd"),
        new_money_usd=args.get("new_money_usd"),
        target_option_pool_pct=args.get("target_option_pool_pct"),
        exit_valuations_usd=raw_exits,
        liquidation_preference_multiple=args.get("liquidation_preference_multiple"),
        participating_preferred=raw_part,
    )

    if fmt == "json":
        return report
    out = dict(report)
    rendered = (
        str(report.get("rendered_markdown") or format_cap_table_markdown(report))
        if fmt == "markdown"
        else _render_cap_table_terminal(report)
    )
    out["format"] = fmt
    out["content"] = rendered
    out["rendered"] = rendered
    return out


def tool_intercompany(args: dict[str, Any]) -> dict[str, Any]:
    """Consolidate multi-entity group financials under ASC 830 FX translation & ASC 810 intercompany eliminations."""
    from omni_one.packs.intercompany_consolidation import (
        consolidate_intercompany,
        format_intercompany_markdown,
    )
    from omni_one.sdk.ops_sidecars import _render_intercompany_terminal

    raw_seed = args.get("seed", 42)
    if isinstance(raw_seed, bool):
        raise ValueError("seed must be an integer")
    int(raw_seed if raw_seed is not None else 42)

    fmt = str(args.get("format") or "json").strip().lower()
    if fmt not in {"json", "markdown", "terminal"}:
        raise ValueError(f"Unsupported intercompany format {fmt!r}. Use json|markdown|terminal.")

    raw_demo = args.get("demo", True)
    if raw_demo is not None and not isinstance(raw_demo, bool):
        raise ValueError("demo must be a boolean")
    demo_flag = True if raw_demo is None else raw_demo

    raw_group = args.get("group_name")
    if raw_group is not None and not isinstance(raw_group, str):
        raise ValueError("group_name must be a string")
    group_name = raw_group if raw_group is not None else "Omni-One Holdings Inc."

    raw_ccy = (
        args.get("reporting_currency")
        if args.get("reporting_currency") is not None
        else args.get("currency")
    )
    if raw_ccy is not None and not isinstance(raw_ccy, str):
        raise ValueError("reporting_currency must be a string")
    reporting_currency = raw_ccy if raw_ccy is not None else "USD"

    raw_period = args.get("period")
    if raw_period is not None and not isinstance(raw_period, str):
        raise ValueError("period must be a string")
    period = raw_period if raw_period is not None else "2026-Q4"

    payload_obj: dict[str, Any] | None
    use_demo: bool
    if "consolidation_payload" in args and args["consolidation_payload"] is not None:
        raw_payload = args["consolidation_payload"]
        if not isinstance(raw_payload, dict):
            raise ValueError("consolidation_payload must be a dict")
        payload_obj = raw_payload
        use_demo = False
    elif "entities" in args and args["entities"] is not None:
        payload_obj = {}
        for k in (
            "group_name",
            "reporting_currency",
            "period",
            "entities",
            "intercompany_pairs",
        ):
            if k in args and args[k] is not None:
                payload_obj[k] = args[k]
        use_demo = False
    elif demo_flag:
        payload_obj = None
        use_demo = True
    else:
        raise ValueError("Provide consolidation_payload or set demo=True.")

    report = consolidate_intercompany(
        payload_obj,
        demo=use_demo,
        group_name=group_name,
        reporting_currency=reporting_currency,
        period=period,
    )

    if fmt == "json":
        return report
    out = dict(report)
    rendered = (
        str(report.get("rendered_markdown") or format_intercompany_markdown(report))
        if fmt == "markdown"
        else _render_intercompany_terminal(report)
    )
    out["format"] = fmt
    out["content"] = rendered
    out["rendered"] = rendered
    return out


def tool_debt_covenants(args: dict[str, Any]) -> dict[str, Any]:
    """Audit multi-facility debt amortization, bank covenants, hidden RBF effective APR & SOFR rate shocks."""
    from omni_one.packs.debt_covenants import (
        audit_debt_covenants,
        format_debt_covenants_markdown,
    )
    from omni_one.sdk.ops_sidecars import _render_debt_covenants_terminal

    raw_seed = args.get("seed", 42)
    if isinstance(raw_seed, bool):
        raise ValueError("seed must be an integer")
    int(raw_seed if raw_seed is not None else 42)

    fmt = str(args.get("format") or "json").strip().lower()
    if fmt not in {"json", "markdown", "terminal"}:
        raise ValueError(
            f"Unsupported debt_covenants format {fmt!r}. Use json|markdown|terminal."
        )

    raw_demo = args.get("demo", True)
    if raw_demo is not None and not isinstance(raw_demo, bool):
        raise ValueError("demo must be a boolean")
    demo_flag = True if raw_demo is None else raw_demo

    raw_shop = args.get("shop_name") if args.get("shop_name") is not None else args.get("shop")
    if raw_shop is not None and not isinstance(raw_shop, str):
        raise ValueError("shop_name must be a string")
    shop_name = raw_shop if raw_shop is not None else "our shop"

    raw_period = args.get("period")
    if raw_period is not None and not isinstance(raw_period, str):
        raise ValueError("period must be a string")
    period = raw_period if raw_period is not None else "2026-Q4"

    raw_shock = args.get("sofr_shock_bps", 0)
    if isinstance(raw_shock, bool):
        raise ValueError("sofr_shock_bps must be an integer")
    if raw_shock is None:
        sofr_shock_bps = 0
    elif isinstance(raw_shock, int):
        sofr_shock_bps = raw_shock
    elif isinstance(raw_shock, float):
        if not math.isfinite(raw_shock) or not raw_shock.is_integer():
            raise ValueError(f"sofr_shock_bps must be an integer, got {raw_shock!r}")
        sofr_shock_bps = int(raw_shock)
    else:
        sofr_shock_bps = int(raw_shock)

    payload_obj: dict[str, Any] | None
    use_demo: bool
    if "debt_payload" in args and args["debt_payload"] is not None:
        raw_payload = args["debt_payload"]
        if not isinstance(raw_payload, dict):
            raise ValueError("debt_payload must be a dict")
        payload_obj = raw_payload
        use_demo = False
    elif "facilities" in args and args["facilities"] is not None:
        payload_obj = {}
        for k in (
            "shop_name",
            "period",
            "financial_metrics",
            "metrics",
            "facilities",
            "covenants",
        ):
            if k in args and args[k] is not None:
                payload_obj[k] = args[k]
        use_demo = False
    elif demo_flag:
        payload_obj = None
        use_demo = True
    else:
        raise ValueError("Provide debt_payload or set demo=True.")

    report = audit_debt_covenants(
        payload_obj,
        demo=use_demo,
        shop_name=shop_name,
        period=period,
        sofr_shock_bps=sofr_shock_bps,
    )

    if fmt == "json":
        return report
    out = dict(report)
    rendered = (
        str(report.get("rendered_markdown") or format_debt_covenants_markdown(report))
        if fmt == "markdown"
        else _render_debt_covenants_terminal(report)
    )
    out["format"] = fmt
    out["content"] = rendered
    out["rendered"] = rendered
    return out


def tool_rev_rec(args: dict[str, Any]) -> dict[str, Any]:
    """Run ASC 606 multi-element revenue recognition, Hamilton SSP allocation & deferred revenue waterfall."""
    from omni_one.packs.rev_rec import (
        format_rev_rec_markdown,
        run_rev_rec_waterfall,
    )
    from omni_one.sdk.ops_sidecars import _render_rev_rec_terminal

    raw_seed = args.get("seed", 42)
    if isinstance(raw_seed, bool):
        raise ValueError("seed must be an integer")
    int(raw_seed if raw_seed is not None else 42)

    fmt = str(args.get("format") or "json").strip().lower()
    if fmt not in {"json", "markdown", "terminal"}:
        raise ValueError(f"Unsupported rev_rec format {fmt!r}. Use json|markdown|terminal.")

    raw_demo = args.get("demo", True)
    if raw_demo is not None and not isinstance(raw_demo, bool):
        raise ValueError("demo must be a boolean")
    demo_flag = True if raw_demo is None else raw_demo

    raw_shop = args.get("shop_name") if args.get("shop_name") is not None else args.get("shop")
    if raw_shop is not None and not isinstance(raw_shop, str):
        raise ValueError("shop_name must be a string")
    shop_name = raw_shop if raw_shop is not None else "our shop"

    raw_period = (
        args.get("report_period")
        if args.get("report_period") is not None
        else args.get("period")
    )
    if raw_period is not None and not isinstance(raw_period, str):
        raise ValueError("report_period must be a string")
    report_period = raw_period if raw_period is not None else "2026-12"

    payload_obj: dict[str, Any] | None
    use_demo: bool
    if "rev_rec_payload" in args and args["rev_rec_payload"] is not None:
        raw_payload = args["rev_rec_payload"]
        if not isinstance(raw_payload, dict):
            raise ValueError("rev_rec_payload must be a dict")
        payload_obj = raw_payload
        use_demo = False
    elif "contracts" in args and args["contracts"] is not None:
        payload_obj = {}
        for k in (
            "shop_name",
            "report_period",
            "horizon_start",
            "horizon_end",
            "contracts",
        ):
            if k in args and args[k] is not None:
                payload_obj[k] = args[k]
        use_demo = False
    elif demo_flag:
        payload_obj = None
        use_demo = True
    else:
        raise ValueError("Provide rev_rec_payload or set demo=True.")

    report = run_rev_rec_waterfall(
        payload_obj,
        demo=use_demo,
        shop_name=shop_name,
        report_period=report_period,
    )

    if fmt == "json":
        return report
    out = dict(report)
    rendered = (
        str(report.get("rendered_markdown") or format_rev_rec_markdown(report))
        if fmt == "markdown"
        else _render_rev_rec_terminal(report)
    )
    out["format"] = fmt
    out["content"] = rendered
    out["rendered"] = rendered
    return out


def tool_treasury_sweep(args: dict[str, Any]) -> dict[str, Any]:
    """Optimize corporate treasury FDIC $250k per-charter sweep, T+0 liquidity floor & US T-Bill yield ladder."""
    from omni_one.packs.treasury_sweep import (
        format_treasury_sweep_markdown,
        optimize_treasury_sweep,
    )
    from omni_one.sdk.ops_sidecars import _render_treasury_sweep_terminal

    raw_seed = args.get("seed", 42)
    if isinstance(raw_seed, bool):
        raise ValueError("seed must be an integer")
    int(raw_seed if raw_seed is not None else 42)

    fmt = str(args.get("format") or "json").strip().lower()
    if fmt not in {"json", "markdown", "terminal"}:
        raise ValueError(
            f"Unsupported treasury_sweep format {fmt!r}. Use json|markdown|terminal."
        )

    raw_demo = args.get("demo", True)
    if raw_demo is not None and not isinstance(raw_demo, bool):
        raise ValueError("demo must be a boolean")
    demo_flag = True if raw_demo is None else raw_demo

    raw_shop = args.get("shop_name") if args.get("shop_name") is not None else args.get("shop")
    if raw_shop is not None and not isinstance(raw_shop, str):
        raise ValueError("shop_name must be a string")
    shop_name = raw_shop if raw_shop is not None else "our shop"

    raw_as_of = args.get("as_of_date")
    if raw_as_of is not None and not isinstance(raw_as_of, str):
        raise ValueError("as_of_date must be a string")
    as_of_date = raw_as_of if raw_as_of is not None else "2026-12-07"

    raw_state_tax = args.get("state_tax_rate_pct")
    state_tax_rate_pct: float | None = None
    if raw_state_tax is not None:
        if isinstance(raw_state_tax, bool) or not isinstance(raw_state_tax, (int, float)):
            raise ValueError("state_tax_rate_pct must be a finite number")
        f_state = float(raw_state_tax)
        if not math.isfinite(f_state):
            raise ValueError("state_tax_rate_pct must be finite")
        state_tax_rate_pct = f_state

    raw_fed_tax = args.get("federal_tax_rate_pct")
    federal_tax_rate_pct: float | None = None
    if raw_fed_tax is not None:
        if isinstance(raw_fed_tax, bool) or not isinstance(raw_fed_tax, (int, float)):
            raise ValueError("federal_tax_rate_pct must be a finite number")
        f_fed = float(raw_fed_tax)
        if not math.isfinite(f_fed):
            raise ValueError("federal_tax_rate_pct must be finite")
        federal_tax_rate_pct = f_fed

    payload_obj: dict[str, Any] | None
    use_demo: bool
    if "treasury_payload" in args and args["treasury_payload"] is not None:
        raw_payload = args["treasury_payload"]
        if not isinstance(raw_payload, dict):
            raise ValueError("treasury_payload must be a dict")
        payload_obj = raw_payload
        use_demo = False
    elif "accounts" in args and args["accounts"] is not None:
        payload_obj = {}
        for k in (
            "shop_name",
            "as_of_date",
            "policy",
            "accounts",
            "destinations",
        ):
            if k in args and args[k] is not None:
                payload_obj[k] = args[k]
        use_demo = False
    elif demo_flag:
        payload_obj = None
        use_demo = True
    else:
        raise ValueError("Provide treasury_payload or set demo=True.")

    report = optimize_treasury_sweep(
        payload_obj,
        demo=use_demo,
        shop_name=shop_name,
        as_of_date=as_of_date,
        state_tax_rate_pct=state_tax_rate_pct,
        federal_tax_rate_pct=federal_tax_rate_pct,
    )

    if fmt == "json":
        return report
    out = dict(report)
    rendered = (
        str(report.get("rendered_markdown") or format_treasury_sweep_markdown(report))
        if fmt == "markdown"
        else _render_treasury_sweep_terminal(report)
    )
    out["format"] = fmt
    out["content"] = rendered
    out["rendered"] = rendered
    return out


def tool_inventory_costing(args: dict[str, Any]) -> dict[str, Any]:
    """Audit ASC 330 perpetual FIFO/LIFO/WAC inventory valuation, LIFO Reserve duality & LCNRV write-downs."""
    from omni_one.packs.inventory_costing import (
        audit_inventory_costing,
        format_inventory_costing_markdown,
    )
    from omni_one.sdk.ops_sidecars import _render_inventory_costing_terminal

    raw_seed = args.get("seed", 42)
    if isinstance(raw_seed, bool):
        raise ValueError("seed must be an integer")
    int(raw_seed if raw_seed is not None else 42)

    fmt = str(args.get("format") or "json").strip().lower()
    if fmt not in {"json", "markdown", "terminal"}:
        raise ValueError(
            f"Unsupported inventory_costing format {fmt!r}. Use json|markdown|terminal."
        )

    raw_demo = args.get("demo", True)
    if raw_demo is not None and not isinstance(raw_demo, bool):
        raise ValueError("demo must be a boolean")
    demo_flag = True if raw_demo is None else raw_demo

    raw_shop = args.get("shop_name") if args.get("shop_name") is not None else args.get("shop")
    if raw_shop is not None and not isinstance(raw_shop, str):
        raise ValueError("shop_name must be a string")
    shop_name = raw_shop if raw_shop is not None else "our shop"

    raw_period = args.get("period")
    if raw_period is not None and not isinstance(raw_period, str):
        raise ValueError("period must be a string")
    period = raw_period if raw_period is not None else "2026-Q4"

    raw_method = (
        args.get("reporting_method")
        if args.get("reporting_method") is not None
        else args.get("method")
    )
    if raw_method is not None and not isinstance(raw_method, str):
        raise ValueError("reporting_method must be a string")
    reporting_method = raw_method if raw_method is not None else "FIFO"

    raw_tax = (
        args.get("marginal_tax_rate_pct")
        if args.get("marginal_tax_rate_pct") is not None
        else args.get("tax_rate_pct")
    )
    marginal_tax_rate_pct: float | None = None
    if raw_tax is not None:
        if isinstance(raw_tax, bool) or not isinstance(raw_tax, (int, float)):
            raise ValueError("marginal_tax_rate_pct must be a finite number")
        f_tax = float(raw_tax)
        if not math.isfinite(f_tax):
            raise ValueError("marginal_tax_rate_pct must be finite")
        marginal_tax_rate_pct = f_tax

    payload_obj: dict[str, Any] | None
    use_demo: bool
    if "costing_payload" in args and args["costing_payload"] is not None:
        raw_payload = args["costing_payload"]
        if not isinstance(raw_payload, dict):
            raise ValueError("costing_payload must be a dict")
        payload_obj = raw_payload
        use_demo = False
    elif "skus" in args and args["skus"] is not None:
        payload_obj = {}
        for k in (
            "shop_name",
            "period",
            "reporting_method",
            "marginal_tax_rate_pct",
            "skus",
        ):
            if k in args and args[k] is not None:
                payload_obj[k] = args[k]
        use_demo = False
    elif demo_flag:
        payload_obj = None
        use_demo = True
    else:
        raise ValueError("Provide costing_payload or set demo=True.")

    report = audit_inventory_costing(
        payload_obj,
        demo=use_demo,
        shop_name=shop_name,
        period=period,
        reporting_method=reporting_method,
        marginal_tax_rate_pct=marginal_tax_rate_pct,
    )

    if fmt == "json":
        return report
    out = dict(report)
    rendered = (
        str(report.get("rendered_markdown") or format_inventory_costing_markdown(report))
        if fmt == "markdown"
        else _render_inventory_costing_terminal(report)
    )
    out["format"] = fmt
    out["content"] = rendered
    out["rendered"] = rendered
    return out


def tool_tax_provision(args: dict[str, Any]) -> dict[str, Any]:
    """Compute ASC 740 corporate tax provision, Schedule M-1, IRC §41 R&D credit & IRC §6655 safe harbor."""
    from omni_one.packs.tax_provision import (
        compute_tax_provision,
        format_tax_provision_markdown,
    )
    from omni_one.sdk.ops_sidecars import _render_tax_provision_terminal

    raw_seed = args.get("seed", 42)
    if isinstance(raw_seed, bool):
        raise ValueError("seed must be an integer")
    int(raw_seed if raw_seed is not None else 42)

    fmt = str(args.get("format") or "json").strip().lower()
    if fmt not in {"json", "markdown", "terminal"}:
        raise ValueError(
            f"Unsupported tax_provision format {fmt!r}. Use json|markdown|terminal."
        )

    raw_demo = args.get("demo", True)
    if raw_demo is not None and not isinstance(raw_demo, bool):
        raise ValueError("demo must be a boolean")
    demo_flag = True if raw_demo is None else raw_demo

    raw_shop = args.get("shop_name") if args.get("shop_name") is not None else args.get("shop")
    if raw_shop is not None and not isinstance(raw_shop, str):
        raise ValueError("shop_name must be a string")
    shop_name = raw_shop if raw_shop is not None else "our shop"

    raw_year = args.get("tax_year")
    if raw_year is not None:
        if isinstance(raw_year, bool) or not isinstance(raw_year, int):
            raise ValueError("tax_year must be an integer")
        tax_year = raw_year
    else:
        tax_year = 2026

    raw_fed = args.get("federal_rate_pct")
    federal_rate_pct: float | None = None
    if raw_fed is not None:
        if isinstance(raw_fed, bool) or not isinstance(raw_fed, (int, float)):
            raise ValueError("federal_rate_pct must be a finite number")
        f_fed = float(raw_fed)
        if not math.isfinite(f_fed):
            raise ValueError("federal_rate_pct must be finite")
        federal_rate_pct = f_fed

    raw_state = args.get("state_rate_pct")
    state_rate_pct: float | None = None
    if raw_state is not None:
        if isinstance(raw_state, bool) or not isinstance(raw_state, (int, float)):
            raise ValueError("state_rate_pct must be a finite number")
        f_state = float(raw_state)
        if not math.isfinite(f_state):
            raise ValueError("state_rate_pct must be finite")
        state_rate_pct = f_state

    payload_obj: dict[str, Any] | None
    use_demo: bool
    if "tax_payload" in args and args["tax_payload"] is not None:
        raw_payload = args["tax_payload"]
        if not isinstance(raw_payload, dict):
            raise ValueError("tax_payload must be a dict")
        payload_obj = raw_payload
        use_demo = False
    elif any(
        k in args and args[k] is not None
        for k in (
            "pre_tax_book_income_usd",
            "pre_tax_book_income_cents",
            "book_income_usd",
            "book_income_cents",
        )
    ):
        payload_obj = {}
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
            if k in args and args[k] is not None:
                payload_obj[k] = args[k]
        use_demo = False
    elif demo_flag:
        payload_obj = None
        use_demo = True
    else:
        raise ValueError("Provide tax_payload or set demo=True.")

    report = compute_tax_provision(
        payload_obj,
        demo=use_demo,
        shop_name=shop_name,
        tax_year=tax_year,
        federal_rate_pct=federal_rate_pct,
        state_rate_pct=state_rate_pct,
    )

    if fmt == "json":
        return report
    out = dict(report)
    rendered = (
        str(report.get("rendered_markdown") or format_tax_provision_markdown(report))
        if fmt == "markdown"
        else _render_tax_provision_terminal(report)
    )
    out["format"] = fmt
    out["content"] = rendered
    out["rendered"] = rendered
    return out


def tool_board_pack(args: dict[str, Any]) -> dict[str, Any]:
    """Orchestrate 8 canonical corporate-finance engines into a Merkle-of-Merkles Board Pack."""
    from omni_one.infra.store import atomic_write_text
    from omni_one.packs.board_pack import (
        format_board_pack_markdown,
        generate_board_pack,
        render_board_pack_html,
    )
    from omni_one.sdk.ops_sidecars import _render_board_pack_terminal

    raw_seed = args.get("seed", 42)
    if isinstance(raw_seed, bool):
        raise ValueError("seed must be an integer")
    int(raw_seed if raw_seed is not None else 42)

    fmt = str(args.get("format") or "json").strip().lower()
    if fmt not in {"json", "markdown", "terminal", "html"}:
        raise ValueError(
            f"Unsupported board_pack format {fmt!r}. Use json|markdown|terminal|html."
        )

    raw_demo = args.get("demo", True)
    if raw_demo is not None and not isinstance(raw_demo, bool):
        raise ValueError("demo must be a boolean")
    demo_flag = True if raw_demo is None else raw_demo

    raw_company = args.get("company_name")
    if raw_company is not None and not isinstance(raw_company, str):
        raise ValueError("company_name must be a string")
    company_name = raw_company if raw_company is not None else "Omni-One Holdings Inc."

    raw_quarter = args.get("quarter")
    if raw_quarter is not None and not isinstance(raw_quarter, str):
        raise ValueError("quarter must be a string")
    quarter = raw_quarter if raw_quarter is not None else "2026-Q4"

    raw_prepared = args.get("prepared_for")
    if raw_prepared is not None and not isinstance(raw_prepared, str):
        raise ValueError("prepared_for must be a string")
    prepared_for = (
        raw_prepared
        if raw_prepared is not None
        else "Board of Directors & Institutional Investors"
    )

    raw_include_html = args.get("include_html", True)
    if raw_include_html is not None and not isinstance(raw_include_html, bool):
        raise ValueError("include_html must be a boolean")
    include_html = True if raw_include_html is None else raw_include_html

    payload_obj: dict[str, Any] | None
    use_demo: bool
    if "board_payload" in args and args["board_payload"] is not None:
        raw_payload = args["board_payload"]
        if not isinstance(raw_payload, dict):
            raise ValueError("board_payload must be a dict")
        payload_obj = raw_payload
        use_demo = False
    elif "engine_inputs" in args and args["engine_inputs"] is not None:
        raw_ei = args["engine_inputs"]
        if not isinstance(raw_ei, dict):
            raise ValueError("engine_inputs must be a dict")
        payload_obj = {}
        for k in ("company_name", "quarter", "prepared_for", "engine_inputs"):
            if k in args and args[k] is not None:
                payload_obj[k] = args[k]
        use_demo = False
    elif demo_flag:
        payload_obj = None
        use_demo = True
    else:
        raise ValueError("Provide board_payload or set demo=True.")

    report = generate_board_pack(
        payload_obj,
        demo=use_demo,
        company_name=company_name,
        quarter=quarter,
        prepared_for=prepared_for,
        include_html=include_html or (fmt == "html"),
    )

    out: dict[str, Any] = dict(report)
    raw_html_out = args.get("html_out")
    if raw_html_out:
        safe_out = _resolve_safe_out_path(str(raw_html_out), default_filename="board_pack.html")
        html_doc = str(report.get("rendered_html") or render_board_pack_html(report))
        written_path = atomic_write_text(safe_out, html_doc)
        raw_bytes = html_doc.encode("utf-8")
        out["html_out"] = written_path
        out["html_bytes"] = len(raw_bytes)
        out["html_sha256"] = hashlib.sha256(raw_bytes).hexdigest()

    if fmt == "json":
        return out
    if fmt == "markdown":
        rendered = str(report.get("rendered_markdown") or format_board_pack_markdown(report))
    elif fmt == "terminal":
        rendered = _render_board_pack_terminal(report)
    else:
        rendered = str(report.get("rendered_html") or render_board_pack_html(report))
    out["format"] = fmt
    out["content"] = rendered
    out["rendered"] = rendered
    return out


def tool_pipeline_close(args: dict[str, Any]) -> dict[str, Any]:
    seed = int(args.get("seed", 42))
    from omni_one.packs.pipeline_close import DEMO_RECORDS, build_pipeline_close

    return _trim(build_pipeline_close(DEMO_RECORDS(seed)))


def tool_vision_close(args: dict[str, Any]) -> dict[str, Any]:
    from omni_one.packs.vision_close import build_vision_close, make_demo_image

    b64 = args.get("image_base64", "")
    data = base64.b64decode(b64) if b64 else make_demo_image("receipt")
    c = build_vision_close(data, filename=args.get("filename", "demo_receipt.png"))
    c.pop("chart", None)
    return _trim(c)


def tool_micro_close(args: dict[str, Any]) -> dict[str, Any]:
    seed = int(args.get("seed", 42))
    from omni_one.packs._labs.micro_biz import build_briefing, ingest_folder, make_demo_folder
    from omni_one.packs.micro_close import build_micro_close

    with tempfile.TemporaryDirectory() as tmp:
        d = make_demo_folder(Path(tmp) / "m", seed=seed)
        events, _ = ingest_folder(d)
        return _trim(
            build_micro_close(
                events,
                build_briefing(events),
                shop=str(args.get("shop", "Maya's Tacos")),
                locale=str(args.get("locale", "en")),
            )
        )


def tool_revops_close(args: dict[str, Any]) -> dict[str, Any]:
    from omni_one.packs.revops_close import build_revops_close

    return _trim(build_revops_close(None, n=int(args.get("n", 20)), seed=int(args.get("seed", 42))))


def tool_ops_close(args: dict[str, Any]) -> dict[str, Any]:
    seed = int(args.get("seed", 42))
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
        return _trim(
            build_ops_close(
                events,
                build_seller_briefing(events),
                run_all_scenarios(events),
                namespace=str(args.get("namespace", "ops-daily")),
            )
        )


def tool_returns_close(args: dict[str, Any]) -> dict[str, Any]:
    seed = int(args.get("seed", 42))
    from omni_one.packs.returns_close import DEMO_RETURNS, build_returns_close

    return _trim(build_returns_close(DEMO_RETURNS(seed)))


def tool_cashflow_close(args: dict[str, Any]) -> dict[str, Any]:
    seed = int(args.get("seed", 42))
    from omni_one.packs.cashflow_close import build_cashflow_close

    return _trim(build_cashflow_close(None, None, seed=seed))


def tool_reputation_close(args: dict[str, Any]) -> dict[str, Any]:
    seed = int(args.get("seed", 42))
    from omni_one.packs.reputation_close import DEMO_REVIEWS, build_reputation_close

    return _trim(
        build_reputation_close(
            DEMO_REVIEWS(seed), seed=seed, shop=str(args.get("shop", "our shop"))
        )
    )


def tool_forecast_close(args: dict[str, Any]) -> dict[str, Any]:
    seed = int(args.get("seed", 42))
    from omni_one.packs.forecast_close import DEMO_SKUS, build_forecast_close

    return _trim(build_forecast_close(DEMO_SKUS(seed), seed=seed))


def tool_rollup_close(args: dict[str, Any]) -> dict[str, Any]:
    seed = int(args.get("seed", 42))
    from omni_one.packs.rollup_close import DEMO_SHOPS, build_rollup_close

    return _trim(build_rollup_close(DEMO_SHOPS(seed), seed=seed))


def tool_auto(args: dict[str, Any]) -> dict[str, Any]:
    from omni_one.packs.auto_close import run_auto

    folder = args.get("folder")
    with tempfile.TemporaryDirectory(prefix="omni-auto-") as tmp:
        return _trim(
            run_auto(
                folder,
                out=tmp,
                seed=int(args.get("seed", 42)),
                shop=str(args.get("shop", "our shop")),
                deep=bool(args.get("deep", False)),
            )
        )


def tool_pipeline_analyze(args: dict[str, Any]) -> dict[str, Any]:
    records = args.get("records", [])
    from omni_one.core.cache import SemanticCache
    from omni_one.core.data_processing_pipeline import MultiLayerDataPipeline
    from omni_one.core.model_router import ModelRouter

    pipe = MultiLayerDataPipeline(model_router=ModelRouter(), cache=SemanticCache())
    results, _ = pipe.process_batch(records)
    return {
        "records_processed": len(records),
        "metrics": pipe.get_metrics_summary(),
        "sample_bypass": [bool(getattr(r, "llm_bypassed", True)) for r in results[:3]],
    }


def tool_vision_analyze(args: dict[str, Any]) -> dict[str, Any]:
    b64 = args.get("image_base64", "")
    filename = args.get("filename", "upload.png")
    data = base64.b64decode(b64) if b64 else b""
    if not data:
        return {"ok": False, "error": "image_base64 required"}
    from omni_one.core.vision import analyze_photo

    r = analyze_photo(data, filename=filename, run_pipeline=True)
    r.pop("chart", None)
    return _trim(r)


TOOLS: dict[str, Callable[[dict[str, Any]], dict[str, Any]]] = {
    "seller_briefing": tool_seller_briefing,
    "seller_scenarios": tool_seller_scenarios,
    "seller_operations": tool_seller_operations,
    "seller_close": tool_seller_close,
    "verify_close": tool_verify_close,
    "simulate_profit": tool_simulate_profit,
    "close_history": tool_close_history,
    "prove_claim": tool_prove_claim,
    "tax_cash_reserve": tool_tax_cash_reserve,
    "morning_digest": tool_morning_digest,
    "action_checklist": tool_action_checklist,
    "accounting_ledger": tool_accounting_ledger,
    "diff_closes": tool_diff_closes,
    "audit_packet": tool_audit_packet,
    "fx_normalize": tool_fx_normalize,
    "margin_sentinel": tool_margin_sentinel,
    "notify_payload": tool_notify_payload,
    "fee_audit": tool_fee_audit,
    "portfolio_consolidate": tool_portfolio_consolidate,
    "cash_runway": tool_cash_runway,
    "cohort_ltv": tool_cohort_ltv,
    "tax_season": tool_tax_season,
    "pricing_optimizer": tool_pricing_optimizer,
    "landed_cost": tool_landed_cost,
    "dead_stock": tool_dead_stock,
    "ad_roas": tool_ad_roas,
    "cfo_brief": tool_cfo_brief,
    "subscriptions": tool_subscriptions,
    "nexus": tool_nexus,
    "payouts": tool_payouts,
    "chargebacks": tool_chargebacks,
    "statements": tool_statements,
    "rebalance": tool_rebalance,
    "ar_aging": tool_ar_aging,
    "promo_audit": tool_promo_audit,
    "budget_variance": tool_budget_variance,
    "suppliers": tool_suppliers,
    "payroll": tool_payroll,
    "shipping_audit": tool_shipping_audit,
    "cap_table": tool_cap_table,
    "intercompany": tool_intercompany,
    "debt_covenants": tool_debt_covenants,
    "rev_rec": tool_rev_rec,
    "treasury_sweep": tool_treasury_sweep,
    "inventory_costing": tool_inventory_costing,
    "tax_provision": tool_tax_provision,
    "board_pack": tool_board_pack,
    "pipeline_close": tool_pipeline_close,
    "vision_close": tool_vision_close,
    "micro_close": tool_micro_close,
    "revops_close": tool_revops_close,
    "ops_close": tool_ops_close,
    "returns_close": tool_returns_close,
    "cashflow_close": tool_cashflow_close,
    "reputation_close": tool_reputation_close,
    "forecast_close": tool_forecast_close,
    "rollup_close": tool_rollup_close,
    "auto": tool_auto,
    "pipeline_analyze": tool_pipeline_analyze,
    "vision_analyze": tool_vision_analyze,
}

TOOL_SCHEMAS: dict[str, dict[str, Any]] = {
    "seller_close": {
        "description": "Run the 5-minute Daily Close (true profit, SKU unit economics, reorder+PO, reply drafts, payout reconciliation, profit playbooks, VCP SHA-256 Merkle proof). Preserves full accounting payload & po_draft for digest parity.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "demo": {"type": "boolean", "default": True},
                "folder": {"type": "string", "description": "Local shop folder inside allowed inbox or /tmp"},
                "shop": {"type": "string", "default": "our shop"},
                "locale": {"type": "string", "enum": ["en", "es", "zh", "fr", "de"], "default": "en"},
                "seed": {"type": "integer", "default": 42},
                "cash_budget_usd": {"type": "number", "description": "Optional working-capital cap for optimal reorder allocation"},
                "remember": {"type": "boolean", "default": False, "description": "Record close in longitudinal DuckDB/JSON chain, cost catalog & latest snapshot"},
                "include_full_proof": {"type": "boolean", "default": False, "description": "Attach full VCP proof (claims + leaf hashes) so output pipes directly into verify_close"},
            },
        },
    },
    "verify_close": {
        "description": "Cryptographically verify a Verifiable Close Protocol (VCP v1) close + proof bundle (SHA-256 Merkle roots, close digest, source files, [file:line] citations, optional deterministic recomputation).",
        "inputSchema": {
            "type": "object",
            "properties": {
                "close_dir": {"type": "string", "description": "Directory containing close.json + proof.json"},
                "folder": {"type": "string", "description": "Optional raw source folder for SHA-256 file + citation check"},
                "recompute": {"type": "boolean", "default": False},
                "expected_prev_chain": {"type": "string"},
                "close": {"type": "object", "description": "In-memory close dict (from seller_close)"},
                "proof": {"type": "object", "description": "In-memory full VCP proof dict (from seller_close include_full_proof=True)"},
                "seed": {"type": "integer", "default": 42},
            },
        },
    },
    "simulate_profit": {
        "description": "Deterministic counterfactual What-If profit simulator and cash-constrained reorder optimizer over a shop's exact order ledger.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "folder": {"type": "string"},
                "shop": {"type": "string", "default": "our shop"},
                "seed": {"type": "integer", "default": 42},
                "price_change_pct": {"type": "number", "default": 5.0},
                "cogs_reduction_pct": {"type": "number", "default": 10.0},
                "channel_shift_to_direct_pct": {"type": "number", "default": 30.0},
                "shipping_recovery_pct": {"type": "number", "default": 50.0},
                "reply_rescue_rate": {"type": "number", "default": 0.7},
                "elasticity": {"type": "number", "default": -0.5},
                "cash_budget_usd": {"type": "number"},
            },
        },
    },
    "close_history": {
        "description": "Retrieve longitudinal close history, margin trend, zero-risk streak, hash-chain continuity status, and persistent supplier cost catalog for a shop.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "shop": {"type": "string", "default": "our shop"},
                "limit": {"type": "integer", "default": 30},
            },
        },
    },
    "prove_claim": {
        "description": "Create a zero-PII VCP selective-disclosure Merkle inclusion proof (or list available claims) for a single KPI/claim such as kpi:true_profit or kpi:gmv, optionally with a standalone offline-verifying HTML certificate card.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "claim_id": {"type": "string", "default": "kpi:true_profit", "description": "Claim ID to disclose (e.g. kpi:true_profit, kpi:gmv, kpi:margin_pct)"},
                "close_dir": {"type": "string", "description": "Optional close bundle directory containing proof.json"},
                "proof": {"type": "object", "description": "Optional full VCP proof object"},
                "demo": {"type": "boolean", "default": True},
                "seed": {"type": "integer", "default": 42},
                "shop": {"type": "string", "default": "our shop"},
                "recipient": {"type": "string", "default": "", "description": "Optional recipient label on certificate (e.g. 'First Community Bank')"},
                "list_claims": {"type": "boolean", "default": False, "description": "If true, return all available claim_ids instead of a single disclosure"},
                "include_html": {"type": "boolean", "default": False, "description": "If true, attach standalone zero-CDN HTML certificate card"},
            },
        },
    },
    "tax_cash_reserve": {
        "description": "Compute deterministic Sales Tax Escrow, Quarterly Income Tax Reserve, Urgent Restock Reserve, Dispute Buffer, next IRS quarterly due date, and Safe-to-Spend cash from a shop's Daily Close.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "folder": {"type": "string", "description": "Local shop folder inside allowed inbox or /tmp"},
                "demo": {"type": "boolean", "default": True},
                "seed": {"type": "integer", "default": 42},
                "shop": {"type": "string", "default": "our shop"},
                "sales_tax_rate_pct": {"type": "number", "default": 0.0, "description": "Sales tax rate % (clamped 0..25)"},
                "income_tax_rate_pct": {"type": "number", "default": 25.0, "description": "Estimated income tax reserve % on true profit (clamped 0..60)"},
                "cash_on_hand_usd": {"type": "number", "description": "Optional current bank cash balance to compute owner draw & cash shortfall"},
                "upcoming_bills_usd": {"type": "number", "default": 0.0},
                "period_days": {"type": "integer", "default": 7},
            },
        },
    },
    "morning_digest": {
        "description": "Generate a zero-CDN, CSP-hardened, print-ready single-file HTML Morning Brief (inline SVG Health Gauge, P&L-to-Safe-to-Spend Waterfall, SKU Quadrants, Tax Vault, copy-paste replies & PO, VCP receipt).",
        "inputSchema": {
            "type": "object",
            "properties": {
                "folder": {"type": "string"},
                "close_dir": {"type": "string"},
                "demo": {"type": "boolean", "default": True},
                "seed": {"type": "integer", "default": 42},
                "shop": {"type": "string", "default": "our shop"},
                "locale": {"type": "string", "enum": ["en", "es", "zh", "fr", "de"], "default": "en"},
                "sales_tax_rate_pct": {"type": "number", "default": 0.0},
                "income_tax_rate_pct": {"type": "number", "default": 25.0},
                "cash_on_hand_usd": {"type": "number"},
                "out_path": {"type": "string", "description": "Optional output HTML file path inside allowed roots"},
                "include_html": {"type": "boolean", "default": False, "description": "Include raw HTML string in tool result"},
            },
        },
    },
    "action_checklist": {
        "description": "Read or update a shop's persistent lock-free Action Done-List (priority customer replies, urgent reorders, money leaks, and tax transfers) across days.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "action": {
                    "type": "string",
                    "enum": ["list", "sync_from_close", "mark_done", "mark_open", "clear"],
                    "default": "list",
                },
                "shop": {"type": "string", "default": "our shop"},
                "item_id": {"type": "string", "description": "Item ID or unambiguous prefix (required for mark_done / mark_open)"},
                "note": {"type": "string", "default": "", "description": "Optional completion note (e.g. 'Sent tracking #9400')"},
                "folder": {"type": "string"},
                "demo": {"type": "boolean", "default": True},
                "seed": {"type": "integer", "default": 42},
            },
        },
    },
    "seller_briefing": {
        "description": "Build a deterministic Seller OS briefing (GMV, true profit, stockout risk, at-risk messages, [file:line] citations).",
        "inputSchema": {
            "type": "object",
            "properties": {
                "demo": {"type": "boolean", "default": True},
                "folder": {"type": "string"},
                "seed": {"type": "integer", "default": 42},
            },
        },
    },
    "seller_scenarios": {
        "description": "Run all 12 practical seller scenario detectors with stable IDs and [file:line] citations.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "folder": {"type": "string"},
                "seed": {"type": "integer", "default": 42},
            },
        },
    },
    "seller_operations": {
        "description": "Run full methodology loop: briefing -> ontology twin -> Workshop queue -> hash-chained governance audit.",
        "inputSchema": {
            "type": "object",
            "properties": {"seed": {"type": "integer", "default": 42}},
        },
    },
    "pipeline_close": {
        "description": "Run the 4-layer deterministic Pipeline Close (evidence ledger, bypass rate, cost verdict, $0).",
        "inputSchema": {
            "type": "object",
            "properties": {"seed": {"type": "integer", "default": 42}},
        },
    },
    "vision_close": {
        "description": "Run offline Vision Close on a base64 receipt/invoice photo (or synthetic demo receipt): Tesseract OCR + COGS + numbers.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "image_base64": {"type": "string", "description": "Optional base64-encoded image bytes"},
                "filename": {"type": "string", "default": "demo_receipt.png"},
            },
        },
    },
    "micro_close": {
        "description": "Run Micro-Business Daily Close (food/retail shop ritual: revenue, buys, win-backs, vendor SMS, multi-locale).",
        "inputSchema": {
            "type": "object",
            "properties": {
                "seed": {"type": "integer", "default": 42},
                "shop": {"type": "string", "default": "Maya's Tacos"},
                "locale": {"type": "string", "enum": ["en", "es"], "default": "en"},
            },
        },
    },
    "revops_close": {
        "description": "Run RevOps Pipeline Close (account tiers, churn dollars at risk, call sheet, top recovery plays).",
        "inputSchema": {
            "type": "object",
            "properties": {
                "n": {"type": "integer", "default": 20, "description": "Number of synthetic accounts"},
                "seed": {"type": "integer", "default": 42},
            },
        },
    },
    "ops_close": {
        "description": "Run Ops Methodology Close (Foundry -> Ontology -> Workshop -> AIP -> hash-chained Governance Audit).",
        "inputSchema": {
            "type": "object",
            "properties": {
                "seed": {"type": "integer", "default": 42},
                "namespace": {"type": "string", "default": "ops-daily"},
            },
        },
    },
    "returns_close": {
        "description": "Run Returns & Refunds Close (refund leaks by reason, restock recovery, customer reply drafts).",
        "inputSchema": {
            "type": "object",
            "properties": {"seed": {"type": "integer", "default": 42}},
        },
    },
    "cashflow_close": {
        "description": "Run Cash-Flow Close (expected payouts in, upcoming bills out, deterministic runway days).",
        "inputSchema": {
            "type": "object",
            "properties": {"seed": {"type": "integer", "default": 42}},
        },
    },
    "reputation_close": {
        "description": "Run Reputation & Reviews Close (star rating repair, gripe themes, prioritized review reply queue).",
        "inputSchema": {
            "type": "object",
            "properties": {
                "seed": {"type": "integer", "default": 42},
                "shop": {"type": "string", "default": "our shop"},
            },
        },
    },
    "forecast_close": {
        "description": "Run Inventory Forecast Close (stockout dates, safety stock targets, prioritized supplier PO).",
        "inputSchema": {
            "type": "object",
            "properties": {"seed": {"type": "integer", "default": 42}},
        },
    },
    "rollup_close": {
        "description": "Run Multi-Shop Portfolio Rollup Close (cross-shop GMV/profit ranking and portfolio plays).",
        "inputSchema": {
            "type": "object",
            "properties": {"seed": {"type": "integer", "default": 42}},
        },
    },
    "auto": {
        "description": "Sniff a shop folder and automatically run the matching closes with cited reasons.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "folder": {"type": "string"},
                "shop": {"type": "string", "default": "our shop"},
                "seed": {"type": "integer", "default": 42},
                "deep": {"type": "boolean", "default": False},
            },
        },
    },
    "pipeline_analyze": {
        "description": "Process raw records through the 4-layer deterministic-first pipeline with bypass/cost/evidence telemetry.",
        "inputSchema": {
            "type": "object",
            "properties": {"records": {"type": "array", "items": {"type": "object"}}},
        },
    },
    "vision_analyze": {
        "description": "Run offline local OCR (Tesseract) + chart detection (OpenCV) + pipeline analysis on a base64 image.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "image_base64": {"type": "string"},
                "filename": {"type": "string", "default": "upload.png"},
            },
            "required": ["image_base64"],
        },
    },
    "accounting_ledger": {
        "description": "Build a penny-exact, mathematically balanced double-entry general ledger journal from a Daily Close (JSON, QuickBooks Online CSV, Xero Manual Journal CSV, or Beancount plain-text ledger).",
        "inputSchema": {
            "type": "object",
            "properties": {
                "demo": {"type": "boolean", "default": True},
                "close": {"type": "object", "description": "Optional in-memory close dict (from seller_close)"},
                "close_path": {"type": "string", "description": "Optional close directory (containing close.json) or JSON file path inside allowed roots"},
                "income_tax_rate_pct": {"type": "number", "default": 25.0, "description": "Estimated income tax reserve % on true profit (0..60)"},
                "sales_tax_rate_pct": {"type": "number", "default": 0.0, "description": "Sales tax escrow rate % (0..25)"},
                "include_tax_entries": {"type": "boolean", "default": True, "description": "Include Tax Reserve Vault double-entry lines"},
                "format": {"type": "string", "enum": ["json", "qbo", "xero", "beancount"], "default": "json"},
                "shop": {"type": "string", "description": "Optional shop display name override"},
                "seed": {"type": "integer", "default": 42},
                "currency": {"type": "string", "default": "USD"},
            },
        },
    },
    "diff_closes": {
        "description": "Cryptographic Close Diff ('git diff' for financial closes): exact integer-cent profit variance bridge, per-SKU profit/margin movers, urgent reorder deltas, and VCP hash-chain continuity audit.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "demo": {"type": "boolean", "default": True, "description": "Compare deterministic 2-day VCP-chained demo close pair"},
                "close_a": {"type": "object", "description": "Optional baseline close dict"},
                "close_b": {"type": "object", "description": "Optional comparison close dict"},
                "path_a": {"type": "string", "description": "Optional baseline close directory or close.json path inside allowed roots"},
                "path_b": {"type": "string", "description": "Optional comparison close directory or close.json path inside allowed roots"},
                "format": {"type": "string", "enum": ["json", "markdown", "terminal"], "default": "json"},
                "label_a": {"type": "string", "description": "Optional display label for close_a"},
                "label_b": {"type": "string", "description": "Optional display label for close_b"},
            },
        },
    },
    "audit_packet": {
        "description": "Build or cryptographically verify a Self-Verifying CPA & SBA-Lender Audit Packet (12 deterministic files + manifest.json with RFC-6962 packet_merkle_root, zero-dep verify.py, QBO/Xero/Beancount ledgers, VCP proof, selective-disclosure certificate, optional reproducible .zip).",
        "inputSchema": {
            "type": "object",
            "properties": {
                "verify_target": {
                    "type": "string",
                    "description": "Optional path to an existing audit packet folder or .zip archive (inside allowed roots) to cryptographically verify instead of building",
                },
                "demo": {"type": "boolean", "default": True},
                "folder": {"type": "string", "description": "Local shop folder inside allowed inbox or /tmp"},
                "close_dir": {"type": "string", "description": "Optional close bundle directory containing close.json + proof.json"},
                "close": {"type": "object", "description": "Optional in-memory close dict (from seller_close)"},
                "proof": {"type": "object", "description": "Optional in-memory full VCP proof dict"},
                "shop": {"type": "string", "default": "our shop"},
                "locale": {"type": "string", "enum": ["en", "es", "zh", "fr", "de"], "default": "en"},
                "seed": {"type": "integer", "default": 42},
                "disclosure_claim_id": {
                    "type": "string",
                    "default": "kpi:true_profit",
                    "description": "VCP claim ID to embed in disclosure_proof.json and certificate.html",
                },
                "include_tax_entries": {
                    "type": "boolean",
                    "default": False,
                    "description": "Compute and attach deterministic Tax Reserve Vault entries to the double-entry ledger",
                },
                "sales_tax_rate_pct": {"type": "number", "description": "Optional sales tax escrow rate % (0..25)"},
                "income_tax_rate_pct": {"type": "number", "description": "Optional income tax reserve % on true profit (0..60)"},
                "cash_on_hand_usd": {"type": "number", "description": "Optional current bank cash balance for Tax Reserve Vault"},
                "upcoming_bills_usd": {"type": "number", "description": "Optional upcoming bills (USD) for Tax Reserve Vault"},
                "tax_reserve": {"type": "object", "description": "Optional precomputed Tax Reserve Vault dict"},
                "out_dir": {
                    "type": "string",
                    "description": "Optional output directory (inside allowed roots) to write all packet files + manifest.json",
                },
                "write_zip": {
                    "type": "boolean",
                    "default": False,
                    "description": "Build a bit-for-bit reproducible .zip archive (computes zip_sha256; writes to zip_path or <out_dir>.zip)",
                },
                "zip_path": {
                    "type": "string",
                    "description": "Optional output .zip file path inside allowed roots",
                },
            },
        },
    },
    "fx_normalize": {
        "description": "Normalize an Omni-One Daily Close into a single reporting base currency with exact Decimal minor-unit arithmetic (zero penny/yen drift), cross-border component currencies (EUR sales, GBP shipping, CNY COGS), FX exposure breakdown, 5-point sensitivity matrix, and [fx:FROM->TO@RATE] citations.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "demo": {"type": "boolean", "default": True},
                "folder": {"type": "string", "description": "Local shop folder inside allowed inbox or /tmp"},
                "close_dir": {"type": "string", "description": "Optional close bundle directory containing close.json"},
                "close_path": {"type": "string", "description": "Optional close directory or close.json path inside allowed roots"},
                "close": {"type": "object", "description": "Optional in-memory close dict (from seller_close)"},
                "shop": {"type": "string", "default": "our shop"},
                "seed": {"type": "integer", "default": 42},
                "base_currency": {
                    "type": "string",
                    "enum": _SUPPORTED_CURRENCY_CODES,
                    "default": "USD",
                    "description": "Target reporting currency code (12 supported ISO-4217 currencies)",
                },
                "source_currency": {
                    "type": "string",
                    "enum": _SUPPORTED_CURRENCY_CODES,
                    "default": "USD",
                    "description": "Default source currency code for close KPIs",
                },
                "component_currencies": {
                    "type": "object",
                    "description": "Optional per-component source currency overrides for cross-border P&L (keys: gmv, fees, shipping, cogs)",
                    "properties": {
                        "gmv": {"type": "string", "enum": _SUPPORTED_CURRENCY_CODES},
                        "fees": {"type": "string", "enum": _SUPPORTED_CURRENCY_CODES},
                        "shipping": {"type": "string", "enum": _SUPPORTED_CURRENCY_CODES},
                        "cogs": {"type": "string", "enum": _SUPPORTED_CURRENCY_CODES},
                    },
                },
                "rates": {
                    "type": "object",
                    "description": "Optional FX rate overrides mapping currency code -> USD per 1 unit (e.g. {'EUR': '1.10'})",
                },
                "rates_source": {
                    "type": "string",
                    "description": "Optional provenance label for supplied FX rates",
                },
                "snapshot_date": {
                    "type": "string",
                    "description": "Optional ISO date label for FX rate snapshot",
                },
                "format": {
                    "type": "string",
                    "enum": ["json", "markdown", "terminal"],
                    "default": "json",
                },
            },
        },
    },
    "margin_sentinel": {
        "description": "Run longitudinal MAD/IQR/OLS Margin Sentinel early-warning drift analysis (margin erosion, fee/shipping/COGS creep, GMV velocity drop, risk exposure surge) with non-overlapping 30-day dollar drag estimates and VCP cryptographic hash-chain audit.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "series": {
                    "type": "array",
                    "items": {"type": "object"},
                    "description": "Optional chronological list of Daily Close or CloseMemory history dicts to analyze",
                },
                "shop": {"type": "string", "default": "our shop"},
                "demo": {
                    "type": "boolean",
                    "description": "If true, analyze deterministic demo series; if false, analyze persisted CloseMemory history only; if omitted, uses persisted history when available else demo fallback",
                },
                "seed": {"type": "integer", "default": 42},
                "days": {"type": "integer", "default": 14, "description": "Number of demo days to synthesize (>= 1)"},
                "inject_drift": {
                    "type": "boolean",
                    "default": True,
                    "description": "When generating demo series, inject silent late-period fee & COGS creep",
                },
                "min_history": {
                    "type": "integer",
                    "default": 3,
                    "description": "Minimum close observations required before anomaly detectors activate",
                },
                "format": {
                    "type": "string",
                    "enum": ["json", "markdown", "terminal"],
                    "default": "json",
                },
            },
        },
    },
    "notify_payload": {
        "description": "Format an Omni-One Daily Close into a deterministic, zero-network webhook or digest payload for Slack Block Kit, Discord Embeds, Microsoft Teams AdaptiveCard v1.4, or Email (inline-CSS HTML + plain text) with verbatim [file:line] citations and VCP proof anchors.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "channel": {
                    "type": "string",
                    "enum": _SUPPORTED_NOTIFY_CHANNELS,
                    "default": "slack",
                    "description": "Target notification channel: slack | discord | teams | email",
                },
                "demo": {"type": "boolean", "default": True},
                "folder": {"type": "string", "description": "Local shop folder inside allowed inbox or /tmp"},
                "close_dir": {"type": "string", "description": "Optional close bundle directory containing close.json + proof.json"},
                "close": {"type": "object", "description": "Optional in-memory Daily Close dict"},
                "proof": {"type": "object", "description": "Optional in-memory VCP proof dict"},
                "shop": {"type": "string", "default": "our shop"},
                "locale": {"type": "string", "enum": ["en", "es", "zh", "fr", "de"], "default": "en"},
                "seed": {"type": "integer", "default": 42},
                "include_tax_reserve": {
                    "type": "boolean",
                    "default": True,
                    "description": "Compute and attach deterministic Tax & Cash Reserve Vault summary",
                },
                "income_tax_rate_pct": {"type": "number", "default": 25.0},
                "sales_tax_rate_pct": {"type": "number", "default": 0.0},
                "tax_reserve": {"type": "object", "description": "Optional precomputed Tax Reserve Vault dict"},
                "sentinel": {"type": "object", "description": "Optional Margin Sentinel report dict to embed as an alert banner"},
                "include_sentinel": {
                    "type": "boolean",
                    "default": False,
                    "description": "If true and sentinel is omitted, compute and attach Margin Sentinel early-warning alerts",
                },
            },
        },
    },
    "fee_audit": {
        "description": "Audit marketplace and payment-processor fees across 8 platforms (Shopify, Etsy, Amazon, Stripe, PayPal, Square, TikTok, eBay) using exact Decimal math, surfacing recoverable 30-day/annual leakage and copy-paste dispute tickets anchored to [file:line] citations.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "demo": {"type": "boolean", "default": True},
                "seed": {"type": "integer", "default": 42},
                "shop": {"type": "string", "default": "our shop"},
                "folder": {"type": "string", "description": "Local shop folder inside allowed inbox or /tmp"},
                "events": {
                    "type": "array",
                    "items": {"type": "object"},
                    "description": "Optional list of Seller OS order/payout event dicts",
                },
                "close": {"type": "object", "description": "Optional sealed Daily Close dict fallback"},
                "schedules": {
                    "type": "object",
                    "description": "Optional custom fee schedule overrides mapping channel -> {rate_pct, fixed_usd, label, notes}",
                },
                "tolerance_usd": {
                    "type": "number",
                    "default": 0.05,
                    "description": "Minimum USD overcharge per order required to flag an overcharge",
                },
                "tolerance_bps": {
                    "type": "integer",
                    "default": 25,
                    "description": "Minimum excess basis points required to flag an overcharge",
                },
                "period_days": {
                    "type": "integer",
                    "default": 1,
                    "description": "Period length in days for 30-day and annual recovery projections",
                },
                "format": {
                    "type": "string",
                    "enum": ["json", "markdown", "terminal"],
                    "default": "json",
                },
            },
        },
    },
    "portfolio_consolidate": {
        "description": "Consolidate multiple cross-border shop Daily Closes into one base currency with exact Decimal minor-unit arithmetic, symmetric intercompany eliminations, RFC-6962 portfolio_merkle_root + cryptographic verification, capital allocation rankings, and balanced consolidated double-entry ledger.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "demo": {"type": "boolean", "default": True},
                "seed": {"type": "integer", "default": 42},
                "shops": {
                    "type": "array",
                    "items": {"type": "object"},
                    "description": "Optional list of shop entries ({shop, currency, close, proof?, tax_reserve?, component_currencies?})",
                },
                "base_currency": {
                    "type": "string",
                    "enum": _SUPPORTED_CURRENCY_CODES,
                    "default": "USD",
                    "description": "Target reporting currency code (12 supported ISO-4217 currencies)",
                },
                "rates": {
                    "type": "object",
                    "description": "Optional FX rate overrides mapping currency code -> USD per 1 unit",
                },
                "intercompany_eliminations": {
                    "type": "array",
                    "items": {"type": "object"},
                    "description": "Optional inter-brand transfer eliminations ({from_shop, to_shop, amount, currency?, memo?})",
                },
                "include_ledger": {
                    "type": "boolean",
                    "default": True,
                    "description": "Attach balanced consolidated double-entry ledger + QBO/Xero/Beancount exports",
                },
                "portfolio_name": {
                    "type": "string",
                    "default": "Consolidated Portfolio",
                    "description": "Display name for the consolidated portfolio report",
                },
                "format": {
                    "type": "string",
                    "enum": ["json", "markdown", "terminal"],
                    "default": "json",
                },
            },
        },
    },
    "cash_runway": {
        "description": "Simulate day-by-day working-capital cash-flow runway (1..365d) in exact Decimal integer cents (conservation_verified on every day) with marketplace payout lags, fixed bills, quarterly tax remittance, max safe owner draw today, ranked [runway:day_N] alerts, and 4-term supplier payment what-if lift (NET0/SPLIT_50_50/NET15/NET30).",
        "inputSchema": {
            "type": "object",
            "properties": {
                "demo": {"type": "boolean", "default": True},
                "seed": {"type": "integer", "default": 42},
                "shop": {"type": "string", "default": "our shop"},
                "folder": {"type": "string", "description": "Local shop folder inside allowed inbox or /tmp"},
                "close_dir": {"type": "string", "description": "Optional close bundle directory containing close.json"},
                "close": {"type": "object", "description": "Optional in-memory Daily Close dict"},
                "opening_cash_usd": {
                    "type": "number",
                    "description": "Opening bank cash balance in USD (defaults to $850 on demo, $2500 on close/folder)",
                },
                "horizon_days": {
                    "type": "integer",
                    "default": 30,
                    "description": "Forecast horizon in days (1..365)",
                },
                "payout_lag_days": {
                    "type": "integer",
                    "description": "Marketplace payout settlement lag in days (defaults to 3d on demo, 2d on close/folder)",
                },
                "supplier_terms": {
                    "type": "string",
                    "enum": _SUPPORTED_SUPPLIER_TERMS,
                    "default": "NET0",
                    "description": "Active supplier payment terms: NET0 | SPLIT_50_50 | NET15 | NET30",
                },
                "fixed_bills": {
                    "type": "array",
                    "items": {"type": "object"},
                    "description": "Optional fixed recurring bills list ([{name, amount_usd, day}])",
                },
                "tax_reserve": {
                    "type": "object",
                    "description": "Optional precomputed Tax & Cash Reserve Vault dict",
                },
                "quarterly_tax_day": {
                    "type": ["integer", "null"],
                    "default": 15,
                    "description": "Day within horizon when quarterly tax remittance hits (or null to disable)",
                },
                "safety_buffer_usd": {
                    "type": "number",
                    "default": 500.0,
                    "description": "Minimum operating cash safety floor in USD",
                },
                "format": {
                    "type": "string",
                    "enum": ["json", "markdown", "terminal"],
                    "default": "json",
                },
            },
        },
    },
    "cohort_ltv": {
        "description": "Run privacy-safe (zero-PII, SHA-256 pseudonymized cust_<12hex>) customer cohort retention analysis, repeat-purchase rate, exact gross-profit LTV:CAC & payback orders, 6-segment RFM partitioning, and cited win-back priority queue preserving verbatim [file:line] citations.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "demo": {"type": "boolean", "default": True},
                "seed": {"type": "integer", "default": 42},
                "shop": {"type": "string", "default": "our shop"},
                "folder": {"type": "string", "description": "Local shop folder inside allowed inbox or /tmp"},
                "events": {
                    "type": "array",
                    "items": {"type": "object"},
                    "description": "Optional list of Seller OS order event dicts",
                },
                "cac_usd": {
                    "type": "number",
                    "default": 18.0,
                    "description": "Customer Acquisition Cost in USD for LTV:CAC & payback calculation",
                },
                "reference_date": {
                    "type": ["string", "null"],
                    "description": "Optional ISO reference date (YYYY-MM-DD) for recency calculation (defaults to max order date)",
                },
                "cogs_fallback_pct": {
                    "type": "number",
                    "default": 30.0,
                    "description": "Fallback COGS % of GMV when order rows omit explicit COGS/unit_cost (0..100)",
                },
                "format": {
                    "type": "string",
                    "enum": ["json", "markdown", "terminal"],
                    "default": "json",
                },
            },
        },
    },
    "tax_season": {
        "description": "Reconcile marketplace IRS Form 1099-K Box 1a gross receipts against Omni-One Daily Closes into exact integer-cent IRS Schedule C (Lines 1-31) net profit, CP2000 variance audit, Schedule SE + federal/state tax liability estimate, exact 4-quarter Form 1040-ES vouchers, Tax Reserve Vault funding gap, and CPA-importable CSV export.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "demo": {"type": "boolean", "default": True},
                "seed": {"type": "integer", "default": 42},
                "shop": {"type": "string", "default": "our shop"},
                "folder": {"type": "string", "description": "Local shop folder inside allowed inbox or /tmp"},
                "close_dir": {"type": "string", "description": "Optional close bundle directory containing close.json"},
                "close": {"type": "object", "description": "Optional single Daily Close dict"},
                "closes": {
                    "type": "array",
                    "items": {"type": "object"},
                    "description": "Optional list of Daily Close dicts to aggregate across a tax year",
                },
                "form_1099k_gross_usd": {
                    "type": ["number", "null"],
                    "description": "Reported Form 1099-K Box 1a gross receipts in USD (defaults to expected gross when omitted)",
                },
                "tax_year": {
                    "type": "integer",
                    "default": 2026,
                    "description": "IRS tax year (>= 2000)",
                },
                "sales_tax_passthrough_usd": {
                    "type": "number",
                    "default": 0.0,
                    "description": "Marketplace-collected sales tax included in 1099-K Box 1a (Schedule C Line 23)",
                },
                "returns_allowances_usd": {
                    "type": "number",
                    "default": 0.0,
                    "description": "Refunds, returns, and chargeback allowances (Schedule C Line 2)",
                },
                "other_deductions": {
                    "type": "array",
                    "items": {"type": "object"},
                    "description": "Optional itemized Schedule C Line 27b business deductions ([{name, amount_usd, category?, citation?}])",
                },
                "home_office_usd": {
                    "type": "number",
                    "default": 0.0,
                    "description": "Schedule C Line 30 home office deduction (Form 8829 / simplified method)",
                },
                "federal_marginal_pct": {
                    "type": "number",
                    "default": 22.0,
                    "description": "Federal marginal income tax rate % (0..60)",
                },
                "state_tax_pct": {
                    "type": "number",
                    "default": 5.0,
                    "description": "State income tax rate % (0..25)",
                },
                "tax_vault_balance_usd": {
                    "type": "number",
                    "default": 0.0,
                    "description": "Current Tax Reserve Vault balance in USD for coverage & funding gap analysis",
                },
                "format": {
                    "type": "string",
                    "enum": ["json", "markdown", "terminal", "csv"],
                    "default": "json",
                },
            },
        },
    },
    "pricing_optimizer": {
        "description": "Run exact-Decimal unit-economics SKU pricing & shipping-amortized bundle optimization: break-even floors, minimum margin floors, target-margin prices, constant-elasticity optimal charm prices (.99/.95/.00) within safe guardrails, and 2-pack/3-pack bundle profit lifts preserving verbatim [file:line] citations.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "demo": {"type": "boolean", "default": True},
                "seed": {"type": "integer", "default": 42},
                "shop": {"type": "string", "default": "our shop"},
                "folder": {"type": "string", "description": "Local shop folder inside allowed inbox or /tmp"},
                "close_dir": {"type": "string", "description": "Optional close bundle directory containing close.json"},
                "close": {"type": "object", "description": "Optional in-memory Daily Close dict (with sku_pnl or kpis)"},
                "target_margin_pct": {
                    "type": "number",
                    "default": 55.0,
                    "description": "Target net contribution margin % (0 < target < 95)",
                },
                "min_margin_floor_pct": {
                    "type": "number",
                    "default": 25.0,
                    "description": "Minimum acceptable contribution margin floor % (0 <= floor < 95)",
                },
                "default_elasticity": {
                    "type": "number",
                    "default": -1.35,
                    "description": "Default constant price elasticity of demand (must be strictly < -1.0)",
                },
                "elasticity_by_sku": {
                    "type": "object",
                    "description": "Optional per-SKU elasticity overrides mapping SKU/product name -> float (< -1.0)",
                },
                "max_price_increase_pct": {
                    "type": "number",
                    "default": 20.0,
                    "description": "Maximum allowed single-step price increase % (>= 0)",
                },
                "max_price_cut_pct": {
                    "type": "number",
                    "default": 15.0,
                    "description": "Maximum allowed single-step price cut % (0 <= cut < 90)",
                },
                "fixed_tx_fee_usd": {
                    "type": "number",
                    "default": 0.30,
                    "description": "Fixed per-order payment processor fee in USD (>= 0)",
                },
                "bundle_2pack_discount_pct": {
                    "type": "number",
                    "default": 8.0,
                    "description": "Discount % off 2x optimal unit price for shipping-amortized 2-pack bundles (0..90)",
                },
                "bundle_3pack_discount_pct": {
                    "type": "number",
                    "default": 12.0,
                    "description": "Discount % off 3x optimal unit price for shipping-amortized 3-pack bundles (0..90)",
                },
                "format": {
                    "type": "string",
                    "enum": ["json", "markdown", "terminal"],
                    "default": "json",
                },
            },
        },
    },
    "landed_cost": {
        "description": "Compute penny-exact per-SKU landed costs using Hamilton largest-remainder integer-cent apportionment across value/weight/units/volume (0c residual), quantify naive-vs-true margin illusion (bps), run customs/tariff shock stress tests with exact margin-defending retail prices, and emit a CloseMemory cost_catalog_patch with [landed:<shipment_id>:<sku>] citations.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "demo": {"type": "boolean", "default": True},
                "seed": {"type": "integer", "default": 42},
                "shop": {"type": "string", "default": "our shop"},
                "items": {
                    "type": "array",
                    "items": {"type": "object"},
                    "description": "Optional shipment line items ([{sku?, product, units, factory_unit_cost_usd, retail_price_usd, category?, weight_kg?, volume_cbm?, tariff_pct?, citation?}])",
                },
                "freight_usd": {
                    "type": "number",
                    "description": "Shared inbound freight cost in USD (>= 0; defaults to $420 on demo, $0 on custom items)",
                },
                "insurance_usd": {
                    "type": "number",
                    "description": "Shared marine/transit insurance cost in USD (>= 0; defaults to $65 on demo, $0 on custom items)",
                },
                "brokerage_usd": {
                    "type": "number",
                    "description": "Shared customs brokerage fee in USD (>= 0; defaults to $145 on demo, $0 on custom items)",
                },
                "packaging_usd": {
                    "type": "number",
                    "description": "Shared inbound packaging/palletizing cost in USD (>= 0; defaults to $110 on demo, $0 on custom items)",
                },
                "receiving_3pl_usd": {
                    "type": "number",
                    "description": "Shared 3PL warehouse receiving cost in USD (>= 0; defaults to $90 on demo, $0 on custom items)",
                },
                "allocation_basis": {
                    "type": "string",
                    "enum": _SUPPORTED_ALLOCATION_BASES,
                    "default": "value",
                    "description": "Hamilton apportionment weight basis: value | weight | units | volume",
                },
                "tariff_shock_pcts": {
                    "type": "array",
                    "items": {"type": "number"},
                    "description": "Tariff percentage-point shock scenarios to stress-test (default [0.0, 10.0, 25.0, 50.0])",
                },
                "target_margin_pct": {
                    "type": "number",
                    "default": 50.0,
                    "description": "Target landed margin % to defend (0 < target < 90)",
                },
                "fee_rate_pct": {
                    "type": "number",
                    "default": 8.5,
                    "description": "Marketplace & payment processing fee rate % (0 <= fee < 50)",
                },
                "shipment_id": {
                    "type": "string",
                    "description": "Optional shipment identifier for [landed:<shipment_id>:<sku>] provenance citations",
                },
                "format": {
                    "type": "string",
                    "enum": ["json", "markdown", "terminal"],
                    "default": "json",
                },
            },
        },
    },
    "dead_stock": {
        "description": "Audit inventory aging (FAST_MOVER/HEALTHY/OVERSTOCK/SLOW_MOVER/DEAD_STOCK), trapped working capital with exact integer-cent capital conservation, monthly/annual carrying-cost bleed, GMROI, cash-positive clearance floor, and 5-tier liquidation markdown ladders preserving verbatim [file:line] citations.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "demo": {"type": "boolean", "default": True},
                "seed": {"type": "integer", "default": 42},
                "shop": {"type": "string", "default": "our shop"},
                "inventory_items": {
                    "type": "array",
                    "items": {"type": "object"},
                    "description": "Optional list of inventory SKU dicts ([{sku?, product, on_hand, daily_velocity?, sold_7d?, unit_cogs_usd, retail_price_usd, supplier?, citation?}])",
                },
                "items": {
                    "type": "array",
                    "items": {"type": "object"},
                    "description": "Alias for inventory_items: list of inventory SKU dicts",
                },
                "close": {
                    "type": "object",
                    "description": "Optional in-memory Daily Close dict (merges sku_pnl + reorder_sheet)",
                },
                "close_dir": {
                    "type": "string",
                    "description": "Optional close bundle directory containing close.json inside allowed roots",
                },
                "folder": {
                    "type": "string",
                    "description": "Optional local shop folder inside allowed inbox or /tmp",
                },
                "monthly_carrying_cost_pct": {
                    "type": "number",
                    "default": 2.0,
                    "description": "Monthly inventory carrying cost % of trapped capital (0 <= rate <= 25)",
                },
                "fee_rate_pct": {
                    "type": "number",
                    "default": 8.5,
                    "description": "Marketplace & payment fee rate % on clearance sales (0 <= rate < 50)",
                },
                "shipping_per_unit_usd": {
                    "type": "number",
                    "default": 4.5,
                    "description": "Outbound fulfillment & shipping cost per unit in USD (>= 0)",
                },
                "holding_horizon_months": {
                    "type": "integer",
                    "default": 6,
                    "description": "Liquidation & carrying-cost avoidance horizon in months (1..36)",
                },
                "markdown_tiers_pct": {
                    "type": "array",
                    "items": {"type": "number"},
                    "description": "Markdown discount percentages to evaluate (default [0.0, 15.0, 25.0, 40.0, 60.0])",
                },
                "format": {
                    "type": "string",
                    "enum": ["json", "markdown", "terminal"],
                    "default": "json",
                },
            },
        },
    },
    "ad_roas": {
        "description": "Analyze multi-channel ad-spend POAS (Profit on Ad Spend), exact Break-Even ROAS, Target ROAS, 4-tier stop-loss verdicts (SCALE/OPTIMIZE/CAP_BUDGET/PAUSE_IMMEDIATELY), and zero-sum Hamilton largest-remainder budget reallocation with exact integer-cent budget conservation and verbatim [file:line] citations.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "demo": {"type": "boolean", "default": True},
                "seed": {"type": "integer", "default": 42},
                "shop": {"type": "string", "default": "our shop"},
                "campaigns": {
                    "type": "array",
                    "items": {"type": "object"},
                    "description": "Optional list of ad campaign dicts ([{campaign_id?, channel, name?, spend_usd, attributed_revenue_usd, orders?, clicks?, citation?}])",
                },
                "contribution_margin_pct": {
                    "type": ["number", "null"],
                    "description": "Explicit contribution margin % (0 < m <= 100); if omitted, derived from close or defaults to 55.0%",
                },
                "close": {
                    "type": "object",
                    "description": "Optional in-memory Daily Close dict to derive exact contribution margin % from KPIs",
                },
                "close_dir": {
                    "type": "string",
                    "description": "Optional close bundle directory containing close.json inside allowed roots",
                },
                "folder": {
                    "type": "string",
                    "description": "Optional local shop folder inside allowed inbox or /tmp to derive contribution margin %",
                },
                "target_profit_margin_pct": {
                    "type": "number",
                    "default": 15.0,
                    "description": "Target net profit margin % after ad spend (0 <= t < contribution_margin_pct)",
                },
                "period_days": {
                    "type": "integer",
                    "default": 7,
                    "description": "Measurement window in days (>= 1) for 30-day profit lift projection",
                },
                "format": {
                    "type": "string",
                    "enum": ["json", "markdown", "terminal"],
                    "default": "json",
                },
            },
        },
    },
    "cfo_brief": {
        "description": "Orchestrate 10 deterministic Omni-One financial, treasury, pricing, landed-cost, fee-audit, cohort, and dead-stock engines into a unified Autonomous CFO Decision Brief sealed with an RFC-6962 SHA-256 Merkle root (cfo_brief_merkle_root), 5-pillar CFO Health Score (0-100), exact 30-day dollar impact conservation, independent cryptographic verification, and optional zero-CDN strict-CSP executive HTML board pack.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "demo": {"type": "boolean", "default": True},
                "seed": {"type": "integer", "default": 42},
                "shop": {"type": "string", "default": "our shop"},
                "close": {
                    "type": "object",
                    "description": "Optional in-memory Daily Close dict",
                },
                "proof": {
                    "type": "object",
                    "description": "Optional in-memory VCP v1 proof dict matching close",
                },
                "close_dir": {
                    "type": "string",
                    "description": "Optional close bundle directory containing close.json + proof.json inside allowed roots",
                },
                "folder": {
                    "type": "string",
                    "description": "Optional local shop folder inside allowed inbox or /tmp",
                },
                "opening_cash_usd": {
                    "type": "number",
                    "default": 850.0,
                    "description": "Opening operating cash balance in USD for Tax Vault & Cash Runway engines",
                },
                "income_tax_rate_pct": {
                    "type": "number",
                    "default": 25.0,
                    "description": "Estimated income tax reserve rate % (0..60)",
                },
                "include_html": {
                    "type": "boolean",
                    "default": False,
                    "description": "Attach zero-CDN strict-CSP executive board HTML in html_brief",
                },
                "verify": {
                    "type": "boolean",
                    "default": True,
                    "description": "Run independent verify_cfo_brief cryptographic Merkle & conservation verification and attach verification result",
                },
                "html_out": {
                    "type": "string",
                    "description": "Optional output HTML file path inside allowed roots to write cfo_brief.html",
                },
                "format": {
                    "type": "string",
                    "enum": ["json", "markdown", "terminal", "html"],
                    "default": "json",
                },
            },
        },
    },
    "subscriptions": {
        "description": "Compute penny-exact integer-cent recurring-revenue MRR/ARR waterfall (starting + new + expansion + reactivation - contraction - churned == ending with mrr_conservation_verified), bounded GRR/NRR, Logo & Revenue Churn %, Quick Ratio, ARPU, Gross-Margin Implied LTV, plan breakdown, and prioritized failed-payment dunning recovery queue with verbatim [subs:row] citations.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "demo": {"type": "boolean", "default": True},
                "seed": {"type": "integer", "default": 42},
                "records": {
                    "type": "array",
                    "items": {"type": "object"},
                    "description": "Optional list of subscriber period records ([{subscriber_id?, plan?, status?, prev_mrr_usd?, curr_mrr_usd?, failed_payment_attempts?, days_past_due?, months_active?, citation?}])",
                },
                "gross_margin_pct": {
                    "type": "number",
                    "default": 65.0,
                    "description": "Gross margin % used for Implied LTV calculation (0 < gross_margin_pct <= 100)",
                },
                "period_label": {
                    "type": "string",
                    "default": "2026-11",
                    "description": "Reporting period label (e.g. '2026-11')",
                },
                "shop": {"type": "string", "default": "our shop"},
                "format": {
                    "type": "string",
                    "enum": ["json", "markdown", "terminal"],
                    "default": "json",
                },
            },
        },
    },
    "nexus": {
        "description": "Audit trailing-12-month US multi-state orders across all 51 jurisdictions (50 states + DC) against statutory South Dakota v. Wayfair economic sales-tax thresholds (SALES_ONLY, SALES_OR_TXNS, NY SALES_AND_TXNS, and AK/DE/MT/NH/OR NO_STATE_SALES_TAX) with exact cross-state gross sales conservation (sales_conservation_verified), conservative unregistered back-tax exposure, and prioritized state registration queue.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "demo": {"type": "boolean", "default": True},
                "seed": {"type": "integer", "default": 42},
                "orders": {
                    "type": "array",
                    "items": {"type": "object"},
                    "description": "Optional list of multi-state order or rollup dicts ([{order_id?, state, gross_sales_usd, taxable_sales_usd?, order_count?, citation?}])",
                },
                "registered_states": {
                    "type": ["array", "null"],
                    "items": {"type": "string"},
                    "description": "Optional list of US state codes or names where the seller is already registered to collect & remit sales tax (e.g. ['NY', 'CA'])",
                },
                "approaching_pct": {
                    "type": "number",
                    "default": 80.0,
                    "description": "Warning threshold % for APPROACHING status (0 < approaching_pct < 100)",
                },
                "shop": {"type": "string", "default": "our shop"},
                "format": {
                    "type": "string",
                    "enum": ["json", "markdown", "terminal"],
                    "default": "json",
                },
            },
        },
    },
    "payouts": {
        "description": "Reconcile multi-processor payment settlements (Shopify Payments, Stripe, Amazon Seller, PayPal, Square, Etsy, TikTok Shop) against bank deposits to the exact penny (reconciliation_conservation_verified, 0c drift), emit a balanced CPA double-entry clearing-account journal (debits == credits), and prioritize SHORT_PAID, UNMATCHED_DEPOSIT, OVER_PAID, IN_TRANSIT, and RESERVE_HELD exceptions with verbatim [payout:row]/[bank:row] citations.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "demo": {"type": "boolean", "default": True},
                "seed": {"type": "integer", "default": 42},
                "batches": {
                    "type": "array",
                    "items": {"type": "object"},
                    "description": "Optional list of processor settlement batch dicts ([{payout_id?, processor, settlement_date?, order_count?, gross_sales_usd, refunds_usd?, processor_fees_usd?, chargebacks_usd?, shipping_labels_usd?, reserve_held_usd?, reserve_released_usd?, citation?}])",
                },
                "bank_deposits": {
                    "type": "array",
                    "items": {"type": "object"},
                    "description": "Optional list of bank deposit dicts ([{deposit_id?, payout_id?, processor, deposit_date?, amount_usd, bank_account?, citation?}])",
                },
                "shop": {"type": "string", "default": "our shop"},
                "format": {
                    "type": "string",
                    "enum": ["json", "markdown", "terminal"],
                    "default": "json",
                },
            },
        },
    },
    "chargebacks": {
        "description": "Audit e-commerce orders, returns, and chargebacks against Visa VAMP (65 bps warn / 90 bps breach / 180 bps excessive) and Mastercard ECP (100 bps breach / 180 bps excessive) thresholds with exact integer-cent loss conservation (loss_conservation_verified), salted SHA-256 zero-PII customer risk clustering (pii_redacted: true), high-defect SKU radar, and prioritized open representment queue with verbatim [orders:row]/[disputes:row] citations.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "demo": {"type": "boolean", "default": True},
                "seed": {"type": "integer", "default": 42},
                "events": {
                    "type": "array",
                    "items": {"type": "object"},
                    "description": "Optional list of order/return/chargeback event dicts ([{event_id?, event_type: ORDER|RETURN|CHARGEBACK, order_count?, amount_usd, sku?, customer_email?, reason_code?, dispute_status?: OPEN|WON|LOST, has_avs_match?, has_delivery_proof?, citation?}])",
                },
                "dispute_fee_usd": {
                    "type": "number",
                    "default": 15.0,
                    "description": "Non-refundable card-network dispute fee per chargeback in USD (>= 0)",
                },
                "salt": {
                    "type": "string",
                    "default": "omni-one-v32",
                    "description": "Salt for salted SHA-256 customer PII pseudonymization (cust_<12hex>)",
                },
                "shop": {"type": "string", "default": "our shop"},
                "format": {
                    "type": "string",
                    "enum": ["json", "markdown", "terminal"],
                    "default": "json",
                },
            },
        },
    },
    "statements": {
        "description": "Build a 4-way exact-cent reconciled GAAP 3-statement financial package (Income Statement, ASC 230 Indirect Statement of Cash Flows, Comparative Opening vs. Ending Balance Sheet) asserting 0c drift across Assets == Liabilities + Equity, Retained Earnings rollforward, Cash Flow bridge, and Delta Assets == Delta Liabilities + Delta Equity, plus safe lender/investor ratios and optional zero-CDN strict-CSP printable HTML lender pack.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "demo": {"type": "boolean", "default": True},
                "seed": {"type": "integer", "default": 42},
                "period_data": {
                    "type": "object",
                    "description": "Optional accounting period dict ({shop?, period_label?, as_of_date?, opening_balance_sheet, income_activity, working_capital_ending?, capital_and_financing?})",
                },
                "include_html": {
                    "type": "boolean",
                    "default": False,
                    "description": "Attach zero-CDN strict-CSP printable HTML lender pack in html_report",
                },
                "html_out": {
                    "type": "string",
                    "description": "Optional output HTML file path inside allowed roots to write statements.html",
                },
                "shop": {"type": "string", "default": "our shop"},
                "format": {
                    "type": "string",
                    "enum": ["json", "markdown", "terminal", "html"],
                    "default": "json",
                },
            },
        },
    },
    "rebalance": {
        "description": "Compute exact Decimal.sqrt() statistical safety stock, reorder points, cell health (CRITICAL_STOCKOUT/REORDER_NEEDED/HEALTHY/EXCESS_DONOR), and greedy minimum-cost positive-ROI inter-warehouse transfer orders asserting exact per-SKU unit conservation (unit_conservation_verified) and exact integer-cent financial conservation (financial_conservation_verified).",
        "inputSchema": {
            "type": "object",
            "properties": {
                "demo": {"type": "boolean", "default": True},
                "seed": {"type": "integer", "default": 42},
                "network_data": {
                    "type": ["object", "array"],
                    "description": "Optional warehouse network dict ({shop?, nodes: [...], lanes?: [...]}) or flat array of node-SKU inventory cell dicts",
                },
                "nodes": {
                    "type": "array",
                    "items": {"type": "object"},
                    "description": "Optional list of (node_id, sku) inventory cell dicts ([{node_id, region?, sku, sku_name?, on_hand, daily_demand, daily_std_dev?, lead_time_days?, unit_price_usd, unit_cost_usd, citation?}])",
                },
                "lanes": {
                    "type": "array",
                    "items": {"type": "object"},
                    "description": "Optional list of inter-warehouse shipping lane dicts ([{from_node, to_node, unit_transfer_cost_usd, transit_days?}])",
                },
                "service_level": {
                    "type": "number",
                    "default": 0.95,
                    "description": "Target cycle service level for statistical safety stock (0.90, 0.95, 0.98, 0.99 or within (0.5, 0.999))",
                },
                "target_cover_days": {
                    "type": "integer",
                    "default": 30,
                    "description": "Target post-transfer days of cover for deficit nodes (>= 1)",
                },
                "min_donor_cover_days": {
                    "type": "integer",
                    "default": 35,
                    "description": "Minimum days of cover a donor node must retain after shipping surplus (>= target_cover_days)",
                },
                "default_lane_cost_usd": {
                    "type": "number",
                    "default": 2.50,
                    "description": "Fallback per-unit inter-warehouse transfer cost in USD when no explicit lane is provided (>= 0)",
                },
                "shop": {"type": "string", "default": "our shop"},
                "format": {
                    "type": "string",
                    "enum": ["json", "markdown", "terminal"],
                    "default": "json",
                },
            },
        },
    },
    "ar_aging": {
        "description": "Audit B2B wholesale accounts receivable aging across 5 GAAP buckets (CURRENT, DAYS_1_30, DAYS_31_60, DAYS_61_90, DAYS_OVER_90), Days Sales Outstanding (DSO), ASC 326 CECL bad-debt allowance with exact 0c integer-cent conservation (ar_conservation_verified, allowance_conservation_verified), automated account credit-shield holds (CREDIT_HOLD/OVER_LIMIT/PAST_DUE_STOP/WATCH/HEALTHY), and a prioritized collections queue preserving verbatim [ar:row] citations.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "demo": {"type": "boolean", "default": True},
                "seed": {"type": "integer", "default": 42},
                "ledger_data": {
                    "type": ["object", "array"],
                    "description": "Optional structured B2B AR ledger dict ({shop?, as_of_date?, period_credit_sales_usd?, period_days?, accounts?: [...], invoices: [...]}) or flat array of invoice dicts",
                },
                "invoices": {
                    "type": "array",
                    "items": {"type": "object"},
                    "description": "Optional list of B2B wholesale invoice dicts ([{invoice_id?, account_id, account_name?, issue_date?, due_date, terms?, amount_usd, paid_usd?, citation?}])",
                },
                "accounts": {
                    "type": "array",
                    "items": {"type": "object"},
                    "description": "Optional list of wholesale buyer account dicts ([{account_id, account_name?, credit_limit_usd?, terms?, credit_hold?}])",
                },
                "as_of_date": {
                    "type": ["string", "null"],
                    "description": "Optional valuation date in ISO format YYYY-MM-DD (overrides ledger_data.as_of_date)",
                },
                "period_credit_sales_usd": {
                    "type": ["number", "null"],
                    "description": "Optional period credit sales in USD (>= 0) for DSO calculation",
                },
                "period_days": {
                    "type": "integer",
                    "default": 30,
                    "description": "DSO measurement window in days (>= 1)",
                },
                "shop": {"type": "string", "default": "our shop"},
                "format": {
                    "type": "string",
                    "enum": ["json", "markdown", "terminal"],
                    "default": "json",
                },
            },
        },
    },
    "promo_audit": {
        "description": "Audit promo codes, leaked restricted VIP/staff coupons, and unguarded multi-code discount stacking using exact integer-cent Decimal unit economics and exact rational Hamilton Largest-Remainder apportionment asserting 0c conservation (discount_conservation_verified, profit_conservation_verified), per-code verdicts (NEGATIVE_MARGIN_BLEED/LEAKED_CODE_SPIKE/STACKING_ABUSE/BELOW_MARGIN_FLOOR/HEALTHY_GROWTH), and a prioritized remediation action queue preserving verbatim [orders:row] citations.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "demo": {"type": "boolean", "default": True},
                "seed": {"type": "integer", "default": 42},
                "orders": {
                    "type": ["array", "object"],
                    "description": "Optional list of order dicts ([{order_id?, gross_price_usd, discount_usd?, cogs_usd?, shipping_usd?, fee_usd?, promo_codes?, is_restricted?, citation?}]) or wrapper dict ({shop?, restricted_codes?: [...], orders: [...]})",
                },
                "max_discount_cap_pct": {
                    "type": "number",
                    "default": 25.0,
                    "description": "Maximum allowed effective discount cap % of gross price (0 <= cap <= 100)",
                },
                "min_margin_floor_pct": {
                    "type": "number",
                    "default": 15.0,
                    "description": "Minimum post-discount net margin floor % (0 <= floor <= 100)",
                },
                "leak_usage_threshold": {
                    "type": "integer",
                    "default": 5,
                    "description": "Minimum redemptions to flag a restricted promo code as LEAKED_CODE_SPIKE (>= 1)",
                },
                "period_days": {
                    "type": "integer",
                    "default": 7,
                    "description": "Audit window in days (>= 1) used for 30-day margin savings projection",
                },
                "shop": {"type": "string", "default": "our shop"},
                "format": {
                    "type": "string",
                    "enum": ["json", "markdown", "terminal"],
                    "default": "json",
                },
            },
        },
    },
    "budget_variance": {
        "description": "Analyze FP&A operating Budget-vs-Actuals (BvA), exact SKU Price/Volume variance decomposition (volume_variance + price_variance == total_variance), and Full-Year Net Income Reforecast Bridge asserting exact 3-way 0c integer-cent conservation (variance_conservation_verified, pv_conservation_verified, reforecast_conservation_verified) with ranked material variance drivers, CFO action recommendations, and verbatim [bva:row]/[pv:row] citations.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "demo": {"type": "boolean", "default": True},
                "seed": {"type": "integer", "default": 42},
                "plan_data": {
                    "type": "object",
                    "description": "Optional structured FP&A operating budget plan dict ({shop?, fiscal_year?, period_label?, completed_months?, lines: [...], sku_pv?: [...]})",
                },
                "lines": {
                    "type": "array",
                    "items": {"type": "object"},
                    "description": "Optional list of P&L budget line dicts ([{line_id?, name?, kind: REVENUE|EXPENSE, category?, ytd_budget_usd, ytd_actual_usd, remaining_budget_usd?, citation?}])",
                },
                "sku_pv": {
                    "type": "array",
                    "items": {"type": "object"},
                    "description": "Optional list of SKU price/volume dicts ([{sku?, name?, budget_units, actual_units, budget_price_usd, actual_price_usd, citation?}])",
                },
                "material_threshold_pct": {
                    "type": "number",
                    "default": 5.0,
                    "description": "Minimum absolute variance % to flag a P&L line as a material driver (>= 0)",
                },
                "shop": {"type": "string", "default": "our shop"},
                "format": {
                    "type": "string",
                    "enum": ["json", "markdown", "terminal"],
                    "default": "json",
                },
            },
        },
    },
    "suppliers": {
        "description": "Audit supplier performance with a deterministic 100-point weighted OTIF/fill-rate/quality/cost-discipline scorecard (35/20/25/20 pts, grades A-F, verdicts DUAL_SOURCE_URGENT/NEGOTIATE_REBATE/AUDIT_QUALITY/MONITOR/PREFERRED_PARTNER) and exact integer-cent unit cost-creep & defect-loss accounting asserting 0c conservation (creep_conservation_verified, score_conservation_verified) plus a prioritized procurement remediation queue with verbatim [po:row] citations.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "demo": {"type": "boolean", "default": True},
                "seed": {"type": "integer", "default": 42},
                "pos": {
                    "type": ["array", "object"],
                    "description": "Optional list of purchase order dicts ([{po_id?, supplier_id, supplier_name?, sku?, ordered_qty, received_qty, defect_qty?, promised_lead_days, actual_lead_days, contract_unit_cost_usd, actual_unit_cost_usd, citation?}]) or wrapper dict ({shop?, pos: [...]})",
                },
                "purchase_orders": {
                    "type": ["array", "object"],
                    "description": "Alias for pos: optional list of purchase order dicts or wrapper dict",
                },
                "creep_alert_bps": {
                    "type": "integer",
                    "default": 300,
                    "description": "Unit cost-creep alert threshold in basis points (>= 0)",
                },
                "otif_floor_pct": {
                    "type": "number",
                    "default": 90.0,
                    "description": "Minimum acceptable supplier OTIF SLA floor % (0 <= pct <= 100)",
                },
                "defect_ceiling_pct": {
                    "type": "number",
                    "default": 2.0,
                    "description": "Maximum acceptable supplier defect rate ceiling % (0 <= pct <= 100)",
                },
                "shop": {"type": "string", "default": "our shop"},
                "format": {
                    "type": "string",
                    "enum": ["json", "markdown", "terminal"],
                    "default": "json",
                },
            },
        },
    },
    "payroll": {
        "description": "Audit fully-loaded employer payroll burden, statutory wage-capped employer taxes (FICA Social Security 6.2% up to $168,600 cap, Medicare 1.45%, FUTA/SUTA 3.4% up to $7,000 cap, Workers' Comp 1.2%), zero-cliff marginal-bracket sales commissions with refund clawback netting, Labor Efficiency Ratio (LER), and balanced double-entry payroll accrual journal (6100/6110/6120 DR vs 2100/2110 CR) asserting exact 0c integer-cent conservation (payroll_conservation_verified, journal_balanced) with verbatim [payroll:row] citations.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "demo": {"type": "boolean", "default": True},
                "seed": {"type": "integer", "default": 42},
                "roster_data": {
                    "type": ["object", "array"],
                    "description": "Optional structured payroll roster dict ({shop?, period_label?, net_revenue_usd?, gross_profit_usd?, employees: [...]}) or flat list of employee dicts",
                },
                "employees": {
                    "type": "array",
                    "items": {"type": "object"},
                    "description": "Optional list of employee dicts ([{employee_id?, name?, role?, department?, fte?, is_direct_labor?, base_pay_usd, overtime_pay_usd?, gross_sales_usd?, refund_clawback_usd?, benefits_match_usd?, ytd_wages_prior_usd?, citation?}])",
                },
                "net_revenue_usd": {
                    "type": "number",
                    "description": "Optional period net revenue (USD >= 0) for Payroll % of Revenue and Rev/FTE metrics",
                },
                "gross_profit_usd": {
                    "type": "number",
                    "description": "Optional period gross profit (USD) for Labor Efficiency Ratio (LER = Gross Profit / Direct Labor)",
                },
                "shop": {"type": "string", "default": "our shop"},
                "format": {
                    "type": "string",
                    "enum": ["json", "markdown", "terminal"],
                    "default": "json",
                },
            },
        },
    },
    "shipping_audit": {
        "description": "Audit parcel carrier invoices (UPS, FedEx, USPS, DHL) for Guaranteed Service Refund (GSR) late deliveries, duplicate billed tracking lines, erroneous accessorial surcharges, exact ROUND_CEILING dimensional-weight (DIM) traps (ceil(L*W*H/dim_divisor)), and rate-shopping overpays, asserting non-double-counted recovery bounds (claimable_refund + optimization_savings <= billed) and exact 0c integer-cent conservation (shipping_conservation_verified) with ready-to-file carrier claim tickets and verbatim [ship:row] citations.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "demo": {"type": "boolean", "default": True},
                "seed": {"type": "integer", "default": 42},
                "shipments": {
                    "type": ["array", "object"],
                    "description": "Optional list of parcel shipment dicts ([{shipment_id?, tracking_number?, carrier, service?, actual_weight_lbs, length_in, width_in, height_in, billed_usd, is_guaranteed_service?, delivered_late_minutes?, is_duplicate_charge?, disputed_surcharge_usd?, rightsized_cost_usd?, optimal_alt_carrier?, optimal_alt_cost_usd?, citation?}]) or wrapper dict ({shop?, shipments: [...]})",
                },
                "invoices": {
                    "type": ["array", "object"],
                    "description": "Alias for shipments: optional list of parcel shipment/invoice dicts or wrapper dict",
                },
                "dim_divisor": {
                    "type": "integer",
                    "default": 139,
                    "description": "Carrier DIM-weight divisor (positive integer, default 139)",
                },
                "shop": {"type": "string", "default": "our shop"},
                "format": {
                    "type": "string",
                    "enum": ["json", "markdown", "terminal"],
                    "default": "json",
                },
            },
        },
    },
    "cap_table": {
        "description": "Simulate a priced equity financing round with coupled YC Post-Money SAFEs, convertible notes (exact simple accrued interest), pre-closing option-pool shuffle, and iterative rational Nash convert-vs-preference liquidation waterfalls (captable-1.0), asserting exact integer share conservation (share_conservation_verified), Hamilton 10000 bps ownership conservation (ownership_conservation_verified), 0c exit proceeds conservation across all exit scenarios (exit_conservation_verified), and an RFC-6962 SHA-256 cap_table_merkle_root.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "demo": {"type": "boolean", "default": True},
                "seed": {"type": "integer", "default": 42},
                "cap_table_payload": {
                    "type": "object",
                    "description": "Optional structured cap table payload dict ({shop_name?, round_name?, pre_round_holders: [...], safes?: [...], convertible_notes?: [...], round_terms: {...}, new_investors?: [...], exit_valuations_usd?: [...]})",
                },
                "shop_name": {"type": "string", "default": "our shop"},
                "round_name": {"type": "string", "default": "Series A"},
                "pre_money_valuation_usd": {
                    "type": "number",
                    "description": "Optional override for pre-money valuation in USD (> 0)",
                },
                "new_money_usd": {
                    "type": "number",
                    "description": "Optional override for new priced-round investment in USD (>= 0)",
                },
                "target_option_pool_pct": {
                    "type": "number",
                    "description": "Optional override for target post-closing unallocated option pool percentage (0 <= pct < 100)",
                },
                "exit_valuations_usd": {
                    "type": "array",
                    "items": {"type": "number"},
                    "description": "Optional list of exit valuations in USD (>= 0) for liquidation waterfall simulation",
                },
                "liquidation_preference_multiple": {
                    "type": "number",
                    "description": "Optional override for liquidation preference multiple (>= 0, e.g. 1.0 or 2.0)",
                },
                "participating_preferred": {
                    "type": "boolean",
                    "description": "Optional override enabling participating preferred (double-dip) liquidation preference",
                },
                "format": {
                    "type": "string",
                    "enum": ["json", "markdown", "terminal"],
                    "default": "json",
                },
            },
        },
    },
    "intercompany": {
        "description": "Consolidate multi-entity holding-group financials under ASC 830 Current Rate Method FX translation (avg IS, closing BS A/L, historical equity + exact CTA plug without masking locally unbalanced entities) and balanced ASC 810 double-entry intercompany eliminations (sales, royalties, unrealized inventory profit on both IS & BS, AR/AP, loans, and transparent 1190 suspense mismatch isolation), asserting 5-way 0c conservation (all_entities_balanced, eliminations_balanced, consolidated_balanced, consolidation_conservation_verified, cta_conservation_verified) and an RFC-6962 SHA-256 consolidation_merkle_root.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "demo": {"type": "boolean", "default": True},
                "seed": {"type": "integer", "default": 42},
                "consolidation_payload": {
                    "type": "object",
                    "description": "Optional structured multi-entity consolidation payload dict ({group_name?, reporting_currency?, period?, entities: [...], intercompany_pairs?: [...]})",
                },
                "group_name": {"type": "string", "default": "Omni-One Holdings Inc."},
                "reporting_currency": {"type": "string", "default": "USD"},
                "period": {"type": "string", "default": "2026-Q4"},
                "format": {
                    "type": "string",
                    "enum": ["json", "markdown", "terminal"],
                    "default": "json",
                },
            },
        },
    },
    "debt_covenants": {
        "description": "Audit multi-facility corporate debt schedules (TERM_LOAN, REVOLVER, RBF, EQUIPMENT_LEASE), bank credit-agreement covenants (DSCR, FCCR, LEVERAGE_RATIO, MIN_LIQUIDITY, CURRENT_RATIO) with exact dollar EBITDA cushion, hidden RBF factor-fee effective APR/EAR, and +0/+100/+200/+300 bps SOFR interest-rate stress ladders (debt-1.0), asserting penny-exact 0c amortization payoff (amortization_conservation_verified), exact debt-service conservation (debt_service_conservation_verified), balanced monthly CPA debt-service journal (journal_balanced), and an RFC-6962 SHA-256 debt_merkle_root.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "demo": {"type": "boolean", "default": True},
                "seed": {"type": "integer", "default": 42},
                "debt_payload": {
                    "type": "object",
                    "description": "Optional structured debt & covenants payload dict ({shop_name?, period?, financial_metrics: {...}, facilities: [...], covenants?: [...]})",
                },
                "shop_name": {"type": "string", "default": "our shop"},
                "period": {"type": "string", "default": "2026-Q4"},
                "sofr_shock_bps": {
                    "type": "integer",
                    "default": 0,
                    "description": "SOFR rate shock in basis points applied to floating-rate facilities (e.g. 0, 100, 200, 300)",
                },
                "format": {
                    "type": "string",
                    "enum": ["json", "markdown", "terminal"],
                    "default": "json",
                },
            },
        },
    },
    "rev_rec": {
        "description": "Run deterministic ASC 606 multi-element revenue recognition and deferred revenue waterfalls (revrec-1.0) with Step 4 Hamilton Largest-Remainder Standalone Selling Price (SSP) allocation, exact 0c POINT_IN_TIME / MILESTONE / RATABLE_MONTHLY / GIFT_CARD_BREAKAGE schedules, monthly Beg + Bill - CM - Rec == End rollforward conservation, Short-Term (<=12m) vs Long-Term (>12m) balance sheet liability split, balanced CPA ASC 606 journal entries, 5-way 0c conservation proofs (ssp_conservation_verified, recognition_conservation_verified, rollforward_conservation_verified, liability_split_verified, journal_balanced), and an RFC-6962 SHA-256 revrec_merkle_root.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "demo": {"type": "boolean", "default": True},
                "seed": {"type": "integer", "default": 42},
                "rev_rec_payload": {
                    "type": "object",
                    "description": "Optional structured ASC 606 rev-rec payload dict ({shop_name?, report_period?, horizon_start?, horizon_end?, contracts: [...]})",
                },
                "shop_name": {"type": "string", "default": "our shop"},
                "report_period": {
                    "type": "string",
                    "default": "2026-12",
                    "description": "Reporting month in YYYY-MM format (default '2026-12')",
                },
                "format": {
                    "type": "string",
                    "enum": ["json", "markdown", "terminal"],
                    "default": "json",
                },
            },
        },
    },
    "treasury_sweep": {
        "description": "Optimize multi-bank corporate cash FDIC $250k per-charter sweeps, T+0 operating liquidity floors, 31 U.S.C. § 3124 state-tax-exempt US Treasury Tax-Equivalent Yield (TEY), and 31 CFR Part 356 Appendix B ACT/360 US T-Bill yield ladders (treasury-1.0), asserting 5-way 0c conservation proofs (sweep_conservation_verified, transfer_conservation_verified, fdic_compliance_verified, liquidity_floor_verified, journal_balanced), balanced CPA treasury transfer GL entries, and an RFC-6962 SHA-256 treasury_merkle_root.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "demo": {"type": "boolean", "default": True},
                "seed": {"type": "integer", "default": 42},
                "treasury_payload": {
                    "type": "object",
                    "description": "Optional structured treasury payload dict ({shop_name?, as_of_date?, policy?: {...}, accounts: [...], destinations?: [...]})",
                },
                "shop_name": {"type": "string", "default": "our shop"},
                "as_of_date": {
                    "type": "string",
                    "default": "2026-12-07",
                    "description": "Valuation and transfer settlement date in YYYY-MM-DD format (default '2026-12-07')",
                },
                "state_tax_rate_pct": {
                    "type": "number",
                    "description": "Optional marginal state/local income tax rate override in percent (0-50) for US Treasury state-tax-exemption TEY math",
                },
                "federal_tax_rate_pct": {
                    "type": "number",
                    "description": "Optional marginal federal income tax rate override in percent (0-60)",
                },
                "format": {
                    "type": "string",
                    "enum": ["json", "markdown", "terminal"],
                    "default": "json",
                },
            },
        },
    },
    "inventory_costing": {
        "description": "Audit ASC 330 perpetual inventory valuation and COGS cost-flow simultaneously across FIFO, LIFO, and Moving Weighted-Average Cost (WEIGHTED_AVERAGE) with ASC 330-10-35 Lower of Cost or Net Realizable Value (LCNRV) write-down testing and LIFO Reserve tax-shield disclosure (invcost-1.0), asserting 5-way 0c conservation proofs (gafs_conservation_verified, unit_conservation_verified, lifo_reserve_verified, lcnrv_conservation_verified, journal_balanced), balanced CPA inventory GL entries, and an RFC-6962 SHA-256 invcost_merkle_root.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "demo": {"type": "boolean", "default": True},
                "seed": {"type": "integer", "default": 42},
                "costing_payload": {
                    "type": "object",
                    "description": "Optional structured ASC 330 inventory costing payload dict ({shop_name?, period?, reporting_method?, marginal_tax_rate_pct?, skus: [...]})",
                },
                "shop_name": {"type": "string", "default": "our shop"},
                "period": {
                    "type": "string",
                    "default": "2026-Q4",
                    "description": "Reporting period label (default '2026-Q4')",
                },
                "reporting_method": {
                    "type": "string",
                    "enum": ["FIFO", "LIFO", "WEIGHTED_AVERAGE"],
                    "default": "FIFO",
                    "description": "Active reporting cost-flow method (all 3 methods are always evaluated side-by-side)",
                },
                "marginal_tax_rate_pct": {
                    "type": "number",
                    "description": "Optional marginal tax rate override in percent (0-100) for LIFO Reserve tax-shield computation",
                },
                "format": {
                    "type": "string",
                    "enum": ["json", "markdown", "terminal"],
                    "default": "json",
                },
            },
        },
    },
    "tax_provision": {
        "description": "Compute ASC 740 corporate income tax provision, Schedule M-1 book-to-tax reconciliation, IRC §164 state tax deductibility (combined enacted rate), DTA/DTL & valuation allowance, ASC 740-10-50-12 ETR reconciliation bridge, IRC §41 Alternative Simplified R&D Credit (14%/6% ASC & $500k QSB payroll-tax offset cap), and IRC §6655 Hamilton Largest-Remainder quarterly safe-harbor schedule (taxprov-1.0), asserting 5-way 0c proofs (m1_bridge_verified, provision_conservation_verified, etr_reconciliation_verified, quarterly_schedule_verified, journal_balanced), balanced CPA ASC 740 journal entries, and an RFC-6962 SHA-256 taxprov_merkle_root.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "demo": {"type": "boolean", "default": True},
                "seed": {"type": "integer", "default": 42},
                "tax_payload": {
                    "type": "object",
                    "description": "Optional structured ASC 740 tax provision payload dict ({shop_name?, tax_year?, pre_tax_book_income_usd, federal_statutory_rate_pct?, blended_state_rate_pct?, permanent_differences?, temporary_differences?, rd_credit?, estimated_payments?, valuation_allowance_pct?})",
                },
                "pre_tax_book_income_usd": {
                    "type": "number",
                    "description": "Optional top-level GAAP pre-tax book income in USD (shorthand; automatically enforces demo=False)",
                },
                "shop_name": {"type": "string", "default": "our shop"},
                "tax_year": {
                    "type": "integer",
                    "default": 2026,
                    "description": "Corporate tax year (1900-2999, default 2026)",
                },
                "federal_rate_pct": {
                    "type": "number",
                    "description": "Optional federal statutory corporate income tax rate override in percent (0-100, default 21.0)",
                },
                "state_rate_pct": {
                    "type": "number",
                    "description": "Optional blended state/local corporate income tax rate override in percent (0-100)",
                },
                "format": {
                    "type": "string",
                    "enum": ["json", "markdown", "terminal"],
                    "default": "json",
                },
            },
        },
    },
    "board_pack": {
        "description": "Orchestrate 8 canonical deterministic Omni-One corporate-finance engines live (GAAP 3-Statements, Recurring Revenue Subscriptions, Cash Runway, Cap Table, Debt Covenants, Corporate Treasury FDIC Sweep, ASC 606 RevRec, Multi-Entity ASC 830 Intercompany Consolidation) into a cryptographically sealed Board Pack & Governance Packet (boardpack-1.0), computing a transparent 100-point Board Readiness rubric & grade, ranked dollar-quantified board resolutions with verbatim citations, a depth-3 RFC-6962 Merkle-of-Merkles provenance chain with O(log 8) inclusion proofs (board_pack_merkle_root), and an optional zero-CDN strict-CSP printable HTML executive packet.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "demo": {"type": "boolean", "default": True},
                "seed": {"type": "integer", "default": 42},
                "board_payload": {
                    "type": "object",
                    "description": "Optional structured Board Pack payload dict ({company_name?, quarter?, prepared_for?, engine_inputs?: {...}})",
                },
                "engine_inputs": {
                    "type": "object",
                    "description": "Optional per-pillar engine override map shorthand (automatically enforces demo=False)",
                },
                "company_name": {"type": "string", "default": "Omni-One Holdings Inc."},
                "quarter": {
                    "type": "string",
                    "default": "2026-Q4",
                    "description": "Board reporting quarter label (default '2026-Q4')",
                },
                "prepared_for": {
                    "type": "string",
                    "default": "Board of Directors & Institutional Investors",
                    "description": "Board packet recipient header",
                },
                "include_html": {
                    "type": "boolean",
                    "default": True,
                    "description": "Attach zero-CDN strict-CSP printable HTML executive packet in rendered_html (default true)",
                },
                "html_out": {
                    "type": "string",
                    "description": "Optional output HTML file path inside allowed roots to write board_pack.html",
                },
                "format": {
                    "type": "string",
                    "enum": ["json", "markdown", "terminal", "html"],
                    "default": "json",
                },
            },
        },
    },
}


def list_mcp_tools() -> list[dict[str, Any]]:
    """Return standard MCP tools/list descriptors for every registered tool."""
    out: list[dict[str, Any]] = []
    for name in TOOLS:
        meta = TOOL_SCHEMAS[name]
        out.append(
            {
                "name": name,
                "description": meta["description"],
                "inputSchema": meta["inputSchema"],
            }
        )
    return out


__all__ = [
    "TOOLS",
    "TOOL_SCHEMAS",
    "list_mcp_tools",
    "tool_accounting_ledger",
    "tool_action_checklist",
    "tool_ad_roas",
    "tool_ar_aging",
    "tool_audit_packet",
    "tool_auto",
    "tool_board_pack",
    "tool_budget_variance",
    "tool_cap_table",
    "tool_cash_runway",
    "tool_cashflow_close",
    "tool_cfo_brief",
    "tool_chargebacks",
    "tool_close_history",
    "tool_cohort_ltv",
    "tool_dead_stock",
    "tool_debt_covenants",
    "tool_diff_closes",
    "tool_fee_audit",
    "tool_forecast_close",
    "tool_fx_normalize",
    "tool_intercompany",
    "tool_inventory_costing",
    "tool_landed_cost",
    "tool_margin_sentinel",
    "tool_micro_close",
    "tool_morning_digest",
    "tool_nexus",
    "tool_notify_payload",
    "tool_ops_close",
    "tool_payouts",
    "tool_payroll",
    "tool_pipeline_analyze",
    "tool_pipeline_close",
    "tool_portfolio_consolidate",
    "tool_pricing_optimizer",
    "tool_promo_audit",
    "tool_prove_claim",
    "tool_rebalance",
    "tool_reputation_close",
    "tool_returns_close",
    "tool_rev_rec",
    "tool_revops_close",
    "tool_rollup_close",
    "tool_seller_briefing",
    "tool_seller_close",
    "tool_seller_operations",
    "tool_seller_scenarios",
    "tool_shipping_audit",
    "tool_simulate_profit",
    "tool_statements",
    "tool_subscriptions",
    "tool_suppliers",
    "tool_tax_cash_reserve",
    "tool_tax_provision",
    "tool_tax_season",
    "tool_treasury_sweep",
    "tool_verify_close",
    "tool_vision_analyze",
    "tool_vision_close",
]
