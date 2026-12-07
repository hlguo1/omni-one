"""
Omni-One MCP server v2.2 — expose Seller OS, VCP Selective-Disclosure Proofs,
Tax & Cash Reserve Vault, Double-Entry General Ledger & CPA Exports,
Cryptographic Close Diff, Morning Brief HTML Digest, Action Checklist, What-If
Simulator, Longitudinal Memory, and all 12 Closes to Claude Desktop / Claude Code /
Cursor / Windsurf.

Protocol support (stdio, zero extra dependencies):
  1. Standard MCP JSON-RPC 2.0 (protocolVersion 2024-11-05 default; 2025-03-26 negotiated):
       - initialize
       - notifications/initialized
       - ping
       - tools/list               (26 tools, full JSON Schema per tool)
       - tools/call               (standard content:[{type:"text",text:...}] + structuredContent)
       - resources/list           (5 concrete omni:// resources)
       - resources/templates/list (2 parameterized omni:// URI templates)
       - resources/read           (JSON + Markdown payloads, -32002 on unknown URI)
       - prompts/list             (4 grounded seller prompts)
       - prompts/get              (embeds Zero-LLM-Arithmetic Grounding Rule, -32602 on unknown)
  2. Legacy Omni-One line protocol (100% backward compatible):
       {"id":1,"tool":"seller_close","args":{"demo":true}}
       -> {"id":1,"ok":true,"result":{...}}

Quick setup:
  omni-one mcp install --client claude
  omni-one mcp inspect
"""
from __future__ import annotations

import base64
import contextlib
import hashlib
import json
import re
import sys
import tempfile
from pathlib import Path
from typing import Any
from urllib.parse import unquote

MCP_PROTOCOL_VERSION = "2024-11-05"
SUPPORTED_PROTOCOL_VERSIONS: tuple[str, ...] = ("2024-11-05", "2025-03-26")
SERVER_INFO = {"name": "omni-one", "version": "2.2.0"}

ZERO_LLM_ARITHMETIC_RULE = (
    "ZERO-LLM-ARITHMETIC GROUNDING RULE: Never calculate, estimate, round, or invent "
    "any dollar figure, profit margin, reorder quantity, tax reserve, or cryptographic hash "
    "in your head. Every number you present MUST be quoted verbatim from an Omni-One tool "
    "or resource output and cite its [file:line] or claim_id evidence anchor."
)

_VCP_SPEC_FALLBACK = """# Verifiable Close Protocol (VCP v1)

Deterministic, offline, $0 cryptographic integrity layer for Omni-One Daily Closes.

- Canonical JSON: RFC-8785 JCS compatible (sorted keys, compact separators, normalized floats).
- Merkle Trees: RFC-6962 domain-separated SHA-256 (`0x00 || leaf`, `0x01 || left || right`).
- Commitments: `inputs_root` (raw source files), `evidence_root` (cited claims & KPIs),
  `close_digest` (accounting payload), and `chain_hash` (longitudinal close chain).
- Selective Disclosure: O(log N) Merkle inclusion proof for a single `claim_id` (e.g.
  `kpi:true_profit`) with zero customer PII or supplier margin leakage.
"""

_URI_HISTORY_RE = re.compile(r"^omni://shop/([^/]+)/history$")
_URI_CLAIM_RE = re.compile(r"^omni://shop/([^/]+)/claim/(.+)$")


def _strip_binary_blobs(obj: Any) -> Any:
    """Remove only chart / base64 binary blobs without truncating accounting payload fields."""
    if isinstance(obj, dict):
        out: dict[str, Any] = {}
        for k, v in obj.items():
            if k == "chart":
                continue
            if k == "base64":
                out[k] = "[omitted:base64]"
            else:
                out[k] = _strip_binary_blobs(v)
        return out
    if isinstance(obj, list):
        return [_strip_binary_blobs(x) for x in obj]
    return obj


def _trim(obj: Any, max_str: int = 2000, depth: int = 0) -> Any:
    if depth > 4:
        return "[trimmed]"
    if isinstance(obj, dict):
        out = {}
        for k, v in obj.items():
            if k == "base64":
                out[k] = "[omitted:base64]"
            else:
                out[k] = _trim(v, max_str, depth + 1)
        return out
    if isinstance(obj, list):
        return [_trim(x, max_str, depth + 1) for x in obj[:30]]
    if isinstance(obj, str) and len(obj) > max_str:
        return obj[:max_str] + "…[trimmed]"
    return obj


def _resolve_safe_out_path(raw_out: str) -> Path:
    """Validate an output file path against resolve_seller_folder allowed roots."""
    from omni_one.infra.security import resolve_seller_folder

    p = Path(str(raw_out)).expanduser()
    if p.exists() and p.is_dir():
        safe_dir = resolve_seller_folder(str(p))
        return safe_dir / "morning_brief.html"
    parent = p.parent if str(p.parent) else Path(".")
    probe = parent
    while not probe.exists() and probe != probe.parent:
        probe = probe.parent
    safe_ancestor = resolve_seller_folder(str(probe))
    resolved_parent = parent.resolve()
    if resolved_parent != safe_ancestor and not resolved_parent.is_relative_to(safe_ancestor):
        raise ValueError(f"Output path escapes allowed root: {raw_out}")
    resolved_parent.mkdir(parents=True, exist_ok=True)
    return resolved_parent / p.name


def _load_close_from_path(raw_path: str) -> dict[str, Any]:
    """Safely load a close JSON object from a directory (containing close.json) or JSON file."""
    from omni_one.infra.security import resolve_seller_folder

    p = Path(str(raw_path)).expanduser()
    if p.exists() and p.is_dir():
        safe_dir = resolve_seller_folder(str(p))
        c_file = (safe_dir / "close.json").resolve()
        if not c_file.is_relative_to(safe_dir):
            raise ValueError(f"Close path escapes allowed root: {raw_path}")
    else:
        parent = p.parent if str(p.parent) else Path(".")
        safe_parent = resolve_seller_folder(str(parent))
        c_file = (safe_parent / p.name).resolve()
        if not c_file.is_relative_to(safe_parent):
            raise ValueError(f"Close path escapes allowed root: {raw_path}")
    if not c_file.exists() or not c_file.is_file():
        raise ValueError(f"close.json not found at {c_file}")
    data = json.loads(c_file.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError(f"Close file must contain a JSON object: {c_file}")
    return data


def _build_demo_close_and_proof(
    *,
    seed: int = 42,
    shop: str = "our shop",
    locale: str = "en",
) -> tuple[dict[str, Any], dict[str, Any]]:
    """Build deterministic demo Daily Close and its full VCP v1 proof."""
    from omni_one.core.proof import GENESIS_CHAIN, build_close_proof
    from omni_one.packs.seller_close import build_daily_close
    from omni_one.packs.seller_os import (
        build_seller_briefing,
        ingest_seller_folder,
        make_seller_demo_folder,
    )
    from omni_one.packs.seller_scenarios import run_all_scenarios

    with tempfile.TemporaryDirectory(prefix="omni-mcp-demo-") as tmp:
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


def _load_or_build_close_and_proof(
    args: dict[str, Any],
    *,
    prefer_latest_when_not_demo: bool = True,
) -> tuple[dict[str, Any], dict[str, Any] | None]:
    """Resolve (close, optional_full_proof) from close_dir, folder, latest store, or demo."""
    from omni_one.core.proof import GENESIS_CHAIN, build_close_proof
    from omni_one.infra.security import resolve_seller_folder
    from omni_one.infra.store import LocalStore
    from omni_one.packs.seller_close import build_daily_close
    from omni_one.packs.seller_os import build_seller_briefing, ingest_seller_folder
    from omni_one.packs.seller_scenarios import run_all_scenarios

    shop = str(args.get("shop") or "our shop")
    locale = str(args.get("locale") or "en")
    seed = int(args.get("seed", 42))

    provided_close = args.get("close")
    if isinstance(provided_close, dict) and provided_close.get("kpis") is not None:
        p_obj = args.get("proof") if isinstance(args.get("proof"), dict) else None
        return provided_close, p_obj

    close_dir = args.get("close_dir")
    if close_dir:
        cdir = resolve_seller_folder(str(close_dir))
        close_file = cdir / "close.json"
        if not close_file.exists():
            raise ValueError(f"close.json not found in {cdir}")
        c_obj = json.loads(close_file.read_text(encoding="utf-8"))
        proof_file = cdir / "proof.json"
        p_obj = json.loads(proof_file.read_text(encoding="utf-8")) if proof_file.exists() else None
        return c_obj, p_obj

    folder = args.get("folder")
    if folder:
        p = resolve_seller_folder(str(folder))
        events, _ = ingest_seller_folder(p)
        c_obj = build_daily_close(
            events,
            build_seller_briefing(events),
            run_all_scenarios(events),
            shop=shop,
            locale=locale,
            source_folder=p,
        )
        prev = str(((c_obj.get("proof") or {}).get("chain_prev")) or GENESIS_CHAIN)
        fp = build_close_proof(c_obj, events=events, source_folder=p, chain_prev=prev)
        return c_obj, fp

    if prefer_latest_when_not_demo and args.get("demo") is False:
        latest = LocalStore().load_latest_close(shop)
        if latest and isinstance(latest.get("close"), dict):
            return latest["close"], latest.get("proof")

    return _build_demo_close_and_proof(seed=seed, shop=shop, locale=locale)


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


TOOLS = {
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
}

RESOURCES: list[dict[str, str]] = [
    {
        "uri": "omni://shop/latest",
        "name": "Latest Daily Close",
        "description": "Latest persisted Daily Close summary for the default shop (or deterministic demo fallback).",
        "mimeType": "application/json",
    },
    {
        "uri": "omni://shop/checklist",
        "name": "Shop Action Checklist",
        "description": "Persistent Done-List of customer replies, urgent reorders, money leaks, and tax transfers.",
        "mimeType": "application/json",
    },
    {
        "uri": "omni://shop/tax-reserve",
        "name": "Tax & Cash Reserve Vault",
        "description": "Deterministic sales/income tax escrow, urgent restock reserve, and Safe-to-Spend cash.",
        "mimeType": "application/json",
    },
    {
        "uri": "omni://shop/ledger",
        "name": "Double-Entry General Ledger Journal",
        "description": "Balanced double-entry general ledger journal (penny-exact Decimal math + Tax Reserve Vault) for the default shop.",
        "mimeType": "application/json",
    },
    {
        "uri": "omni://vcp/spec",
        "name": "Verifiable Close Protocol (VCP v1) Spec",
        "description": "RFC-8785 JCS + RFC-6962 SHA-256 Merkle specification for proof-carrying financial closes.",
        "mimeType": "text/markdown",
    },
]

RESOURCE_TEMPLATES: list[dict[str, str]] = [
    {
        "uriTemplate": "omni://shop/{shop}/history",
        "name": "Shop Longitudinal Close History",
        "description": "Longitudinal close journal, margin trend, zero-risk streak, and persistent supplier cost catalog for {shop}.",
        "mimeType": "application/json",
    },
    {
        "uriTemplate": "omni://shop/{shop}/claim/{claim_id}",
        "name": "Selective-Disclosure Claim Proof",
        "description": "Zero-PII VCP Merkle inclusion proof for {claim_id} from {shop}'s latest close (or demo fallback).",
        "mimeType": "application/json",
    },
]

PROMPTS: dict[str, dict[str, Any]] = {
    "morning_close_briefing": {
        "description": "Run the 5-minute Morning Daily Close briefing, Tax Reserve Vault check, and Action Checklist sync.",
        "arguments": [
            {"name": "shop", "description": "Shop display name", "required": False},
            {"name": "folder", "description": "Optional local shop folder path", "required": False},
            {"name": "locale", "description": "Draft language (en|es|zh|fr|de)", "required": False},
            {"name": "cash_budget_usd", "description": "Optional working-capital cap (USD)", "required": False},
        ],
    },
    "draft_customer_replies": {
        "description": "Draft empathetic, policy-grounded replies for every P0/P1 angry customer message in the shop's close.",
        "arguments": [
            {"name": "shop", "description": "Shop display name", "required": False},
            {"name": "folder", "description": "Optional local shop folder path", "required": False},
            {"name": "locale", "description": "Reply language (en|es|zh|fr|de)", "required": False},
        ],
    },
    "draft_supplier_po": {
        "description": "Prepare a supplier reorder email & negotiation ask grounded in exact inventory velocity and invoice COGS.",
        "arguments": [
            {"name": "shop", "description": "Shop display name", "required": False},
            {"name": "folder", "description": "Optional local shop folder path", "required": False},
            {"name": "target_discount_pct", "description": "Optional volume discount ask %", "required": False},
        ],
    },
    "audit_and_prove_claim": {
        "description": "Verify a VCP close bundle and generate a zero-PII selective-disclosure proof certificate for an auditor or lender.",
        "arguments": [
            {"name": "close_dir", "description": "Optional close bundle directory containing close.json + proof.json", "required": False},
            {"name": "claim_id", "description": "Claim ID to disclose (default kpi:true_profit)", "required": False},
            {"name": "recipient", "description": "Lender, landlord, or CPA recipient name", "required": False},
        ],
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


def list_mcp_resources() -> list[dict[str, str]]:
    """Return concrete MCP resources/list descriptors."""
    return [dict(r) for r in RESOURCES]


def list_mcp_resource_templates() -> list[dict[str, str]]:
    """Return parameterized MCP resources/templates/list descriptors."""
    return [dict(t) for t in RESOURCE_TEMPLATES]


def read_mcp_resource(uri: str) -> dict[str, Any]:
    """Read a concrete or templated omni:// MCP resource. Raises KeyError if unknown."""
    from omni_one.core.proof import build_close_proof
    from omni_one.infra.store import LocalStore
    from omni_one.packs.action_checklist import ActionChecklist
    from omni_one.packs.close_memory import CloseMemory
    from omni_one.packs.proof_card import build_selective_disclosure
    from omni_one.packs.tax_cash_reserve import compute_tax_cash_reserve

    clean_uri = (uri or "").strip()

    if clean_uri == "omni://shop/latest":
        latest = LocalStore().load_latest_close("our shop")
        if latest and isinstance(latest.get("close"), dict):
            c = latest["close"]
            payload: dict[str, Any] = {
                "source": "local_store",
                "shop": c.get("shop", "our shop"),
                "date": c.get("date", ""),
                "headline": c.get("headline", ""),
                "kpis": c.get("kpis", {}),
                "health_score": c.get("health_score", {}),
                "do_today": c.get("do_today", []),
                "proof": c.get("proof", {}),
            }
        else:
            c, _ = _build_demo_close_and_proof(seed=42, shop="our shop")
            payload = {
                "source": "demo_fallback",
                "shop": c.get("shop", "our shop"),
                "date": c.get("date", ""),
                "headline": c.get("headline", ""),
                "kpis": c.get("kpis", {}),
                "health_score": c.get("health_score", {}),
                "do_today": c.get("do_today", []),
                "proof": c.get("proof", {}),
            }
        return {
            "contents": [
                {
                    "uri": clean_uri,
                    "mimeType": "application/json",
                    "text": json.dumps(payload, indent=2, default=str),
                }
            ]
        }

    if clean_uri == "omni://shop/checklist":
        payload = ActionChecklist().list_items("our shop")
        return {
            "contents": [
                {
                    "uri": clean_uri,
                    "mimeType": "application/json",
                    "text": json.dumps(payload, indent=2, default=str),
                }
            ]
        }

    if clean_uri == "omni://shop/tax-reserve":
        latest = LocalStore().load_latest_close("our shop")
        if latest and isinstance(latest.get("close"), dict):
            c = latest["close"]
            source = "local_store"
        else:
            c, _ = _build_demo_close_and_proof(seed=42, shop="our shop")
            source = "demo_fallback"
        tax = compute_tax_cash_reserve(c)
        tax["source"] = source
        return {
            "contents": [
                {
                    "uri": clean_uri,
                    "mimeType": "application/json",
                    "text": json.dumps(tax, indent=2, default=str),
                }
            ]
        }

    if clean_uri == "omni://shop/ledger":
        from omni_one.packs.accounting_ledger import build_double_entry_journal

        latest = LocalStore().load_latest_close("our shop")
        if latest and isinstance(latest.get("close"), dict):
            c = latest["close"]
            source = "local_store"
        else:
            c, _ = _build_demo_close_and_proof(seed=42, shop="our shop")
            source = "demo_fallback"
        tax = compute_tax_cash_reserve(c)
        journal = build_double_entry_journal(c, tax_reserve=tax)
        journal["source"] = source
        return {
            "contents": [
                {
                    "uri": clean_uri,
                    "mimeType": "application/json",
                    "text": json.dumps(journal, indent=2, default=str),
                }
            ]
        }

    if clean_uri == "omni://vcp/spec":
        spec_path = Path(__file__).resolve().parents[2] / "docs" / "VERIFIABLE_CLOSE_PROTOCOL.md"
        text = spec_path.read_text(encoding="utf-8") if spec_path.exists() else _VCP_SPEC_FALLBACK
        return {
            "contents": [
                {
                    "uri": clean_uri,
                    "mimeType": "text/markdown",
                    "text": text,
                }
            ]
        }

    m_hist = _URI_HISTORY_RE.match(clean_uri)
    if m_hist:
        shop = unquote(m_hist.group(1))
        hist = CloseMemory().get_history(shop)
        return {
            "contents": [
                {
                    "uri": clean_uri,
                    "mimeType": "application/json",
                    "text": json.dumps(hist, indent=2, default=str),
                }
            ]
        }

    m_claim = _URI_CLAIM_RE.match(clean_uri)
    if m_claim:
        shop = unquote(m_claim.group(1))
        claim_id = unquote(m_claim.group(2))
        latest = LocalStore().load_latest_close(shop)
        source = "local_store"
        proof_obj: dict[str, Any] | None = None
        if latest:
            if isinstance(latest.get("proof"), dict) and latest["proof"].get("claims"):
                proof_obj = latest["proof"]
            elif isinstance(latest.get("close"), dict):
                proof_obj = build_close_proof(latest["close"])
        if proof_obj is None:
            _, proof_obj = _build_demo_close_and_proof(seed=42, shop=shop)
            source = "demo_fallback"
        disclosure = build_selective_disclosure(proof_obj, claim_id)
        disclosure["source"] = source
        return {
            "contents": [
                {
                    "uri": clean_uri,
                    "mimeType": "application/json",
                    "text": json.dumps(disclosure, indent=2, default=str),
                }
            ]
        }

    raise KeyError(f"Unknown resource URI: {clean_uri}")


def list_mcp_prompts() -> list[dict[str, Any]]:
    """Return standard MCP prompts/list descriptors."""
    return [
        {
            "name": name,
            "description": spec["description"],
            "arguments": spec["arguments"],
        }
        for name, spec in PROMPTS.items()
    ]


def get_mcp_prompt(name: str, arguments: dict[str, Any] | None = None) -> dict[str, Any]:
    """Build a grounded MCP prompt payload. Raises KeyError if prompt name is unknown."""
    if name not in PROMPTS:
        raise KeyError(f"Unknown prompt: {name}")
    spec = PROMPTS[name]
    a = arguments if isinstance(arguments, dict) else {}
    shop = str(a.get("shop") or "our shop")
    folder = str(a.get("folder") or "")
    locale = str(a.get("locale") or "en")

    if name == "morning_close_briefing":
        budget = a.get("cash_budget_usd")
        budget_note = f" with cash_budget_usd={budget}" if budget not in (None, "") else ""
        folder_note = f"folder={folder!r}" if folder else "demo=True"
        text = (
            f"Run the 5-minute Morning Daily Close briefing for shop={shop!r} ({folder_note}, locale={locale!r}){budget_note}.\n"
            "1. Call `seller_close` (set `include_full_proof=True`) and `tax_cash_reserve`.\n"
            "2. Call `action_checklist` with `action='sync_from_close'` so today's actions are persisted.\n"
            "3. Summarize: Headline, True Profit & Margin %, Money at Risk, Safe-to-Spend & daily tax transfer note, "
            "urgent ORDER TODAY reorders, and open checklist item IDs.\n\n"
            f"{ZERO_LLM_ARITHMETIC_RULE}"
        )
    elif name == "draft_customer_replies":
        folder_note = f"folder={folder!r}" if folder else "demo=True"
        text = (
            f"Prepare empathetic, copy-paste customer replies for shop={shop!r} ({folder_note}, locale={locale!r}).\n"
            "1. Call `seller_close` to retrieve `reply_queue` and `kpis.money_at_risk_usd`.\n"
            "2. For each P0/P1 customer message, present the exact customer name, channel, `[file:line]` citation, "
            "and a polished reply in the requested locale without altering any order IDs, dates, or dollar values.\n"
            "3. Remind the owner to mark each sent reply done via `action_checklist(action='mark_done', item_id=...)`.\n\n"
            f"{ZERO_LLM_ARITHMETIC_RULE}"
        )
    elif name == "draft_supplier_po":
        folder_note = f"folder={folder!r}" if folder else "demo=True"
        disc = a.get("target_discount_pct")
        disc_note = (
            f" Also run `simulate_profit(cogs_reduction_pct={disc})` to show the exact projected profit lift."
            if disc not in (None, "")
            else ""
        )
        text = (
            f"Draft a ready-to-send supplier Purchase Order email for shop={shop!r} ({folder_note}).\n"
            "1. Call `seller_close` and inspect `reorder_sheet`, `reorder_plan`, and `po_draft`.\n"
            "2. Call `close_history` to check for any supplier cost drift alerts in the persisted cost catalog.\n"
            f"3. Present the supplier-ready PO preserving exact SKU quantities, days_left, unit costs, and `[file:line]` citations.{disc_note}\n\n"
            f"{ZERO_LLM_ARITHMETIC_RULE}"
        )
    else:  # audit_and_prove_claim
        close_dir = str(a.get("close_dir") or "")
        claim_id = str(a.get("claim_id") or "kpi:true_profit")
        recipient = str(a.get("recipient") or "")
        src_note = f"close_dir={close_dir!r}" if close_dir else "demo=True"
        rec_note = f" for recipient={recipient!r}" if recipient else ""
        text = (
            f"Audit the Verifiable Close Protocol (VCP v1) proof and issue a zero-PII selective-disclosure certificate "
            f"for claim_id={claim_id!r} ({src_note}){rec_note}.\n"
            "1. Call `verify_close` to confirm `verified=True`, `close_digest`, `evidence_root`, and `chain_hash`.\n"
            "2. Call `prove_claim` with `claim_id`, `recipient`, and `include_html=False` (or `True` if user asks for HTML).\n"
            "3. Report the exact verified claim value, `leaf_hash`, `evidence_root`, `merkle_path` length, and redacted fields list.\n\n"
            f"{ZERO_LLM_ARITHMETIC_RULE}"
        )

    return {
        "description": spec["description"],
        "messages": [
            {
                "role": "user",
                "content": {"type": "text", "text": text},
            }
        ],
    }


def handle_message(msg: dict[str, Any]) -> dict[str, Any] | None:
    """Handle one incoming MCP JSON-RPC 2.0 OR legacy Omni-One stdio message.

    Returns a response dict, or None for JSON-RPC notifications (no response).
    """
    tid = msg.get("id")
    is_jsonrpc = msg.get("jsonrpc") == "2.0"

    if is_jsonrpc:
        method = str(msg.get("method") or "")
        raw_params = msg.get("params")
        params: dict[str, Any] = raw_params if isinstance(raw_params, dict) else {}

        if method == "notifications/initialized" or (tid is None and method.startswith("notifications/")):
            return None

        if method == "initialize":
            req_ver = params.get("protocolVersion")
            negotiated = (
                req_ver if req_ver in SUPPORTED_PROTOCOL_VERSIONS else MCP_PROTOCOL_VERSION
            )
            return {
                "jsonrpc": "2.0",
                "id": tid,
                "result": {
                    "protocolVersion": negotiated,
                    "capabilities": {
                        "tools": {"listChanged": False},
                        "resources": {"subscribe": False, "listChanged": False},
                        "prompts": {"listChanged": False},
                    },
                    "serverInfo": SERVER_INFO,
                },
            }

        if method == "ping":
            return {"jsonrpc": "2.0", "id": tid, "result": {}}

        if method == "tools/list":
            return {"jsonrpc": "2.0", "id": tid, "result": {"tools": list_mcp_tools()}}

        if method == "tools/call":
            tool_name = str(params.get("name") or "")
            raw_tool_args = params.get("arguments")
            tool_args: dict[str, Any] = raw_tool_args if isinstance(raw_tool_args, dict) else {}
            if tool_name not in TOOLS:
                return {
                    "jsonrpc": "2.0",
                    "id": tid,
                    "error": {"code": -32602, "message": f"Unknown tool: {tool_name}"},
                }
            try:
                res = TOOLS[tool_name](tool_args)
                return {
                    "jsonrpc": "2.0",
                    "id": tid,
                    "result": {
                        "content": [{"type": "text", "text": json.dumps(res, default=str)}],
                        "structuredContent": res,
                        "isError": False,
                    },
                }
            except Exception as exc:
                return {
                    "jsonrpc": "2.0",
                    "id": tid,
                    "result": {
                        "content": [{"type": "text", "text": f"Error: {exc}"}],
                        "isError": True,
                    },
                }

        if method == "resources/list":
            return {"jsonrpc": "2.0", "id": tid, "result": {"resources": list_mcp_resources()}}

        if method == "resources/templates/list":
            return {
                "jsonrpc": "2.0",
                "id": tid,
                "result": {"resourceTemplates": list_mcp_resource_templates()},
            }

        if method == "resources/read":
            uri = str(params.get("uri") or "")
            try:
                return {"jsonrpc": "2.0", "id": tid, "result": read_mcp_resource(uri)}
            except KeyError as exc:
                return {
                    "jsonrpc": "2.0",
                    "id": tid,
                    "error": {"code": -32002, "message": str(exc)},
                }
            except Exception as exc:
                return {
                    "jsonrpc": "2.0",
                    "id": tid,
                    "error": {"code": -32603, "message": str(exc)},
                }

        if method == "prompts/list":
            return {"jsonrpc": "2.0", "id": tid, "result": {"prompts": list_mcp_prompts()}}

        if method == "prompts/get":
            prompt_name = str(params.get("name") or "")
            raw_prompt_args = params.get("arguments")
            prompt_args: dict[str, Any] = raw_prompt_args if isinstance(raw_prompt_args, dict) else {}
            try:
                return {
                    "jsonrpc": "2.0",
                    "id": tid,
                    "result": get_mcp_prompt(prompt_name, prompt_args),
                }
            except KeyError as exc:
                return {
                    "jsonrpc": "2.0",
                    "id": tid,
                    "error": {"code": -32602, "message": str(exc)},
                }

        return {
            "jsonrpc": "2.0",
            "id": tid,
            "error": {"code": -32601, "message": f"Method not found: {method}"},
        }

    # Legacy line-protocol compatibility: {"id":1,"tool":"seller_close","args":{...}}
    tool = msg.get("tool") or str(msg.get("method", "")).replace("tools/call:", "")
    args = msg.get("args", msg.get("params", {}))
    if tool not in TOOLS:
        return {"id": tid, "ok": False, "error": f"unknown tool {tool}. tools={sorted(TOOLS)}"}
    try:
        result = TOOLS[tool](args if isinstance(args, dict) else {})
        return {"id": tid, "ok": True, "result": result}
    except Exception as exc:
        return {"id": tid, "ok": False, "error": str(exc)}


def serve_stdio() -> None:
    """Serve newline-delimited JSON-RPC 2.0 + legacy protocol over stdio with stdout isolation."""
    real_stdout = sys.stdout
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        err_resp: dict[str, Any]
        try:
            parsed = json.loads(line)
        except json.JSONDecodeError as exc:
            err_resp = {
                "jsonrpc": "2.0",
                "id": None,
                "error": {"code": -32700, "message": f"Parse error: {exc}"},
            }
            real_stdout.write(json.dumps(err_resp, default=str) + "\n")
            real_stdout.flush()
            continue

        if not isinstance(parsed, dict):
            err_resp = {
                "jsonrpc": "2.0",
                "id": None,
                "error": {"code": -32600, "message": "Invalid Request: JSON message must be an object"},
            }
            real_stdout.write(json.dumps(err_resp, default=str) + "\n")
            real_stdout.flush()
            continue

        msg: dict[str, Any] = parsed
        try:
            # Isolate stdout during dispatch so accidental prints go to stderr and never break JSON-RPC framing
            sys.stdout = sys.stderr
            try:
                resp = handle_message(msg)
            finally:
                sys.stdout = real_stdout
            if resp is not None:
                real_stdout.write(json.dumps(resp, default=str) + "\n")
                real_stdout.flush()
        except Exception as exc:
            if msg.get("jsonrpc") == "2.0":
                err_resp = {
                    "jsonrpc": "2.0",
                    "id": msg.get("id"),
                    "error": {"code": -32603, "message": str(exc)},
                }
            else:
                err_resp = {"id": msg.get("id"), "ok": False, "error": str(exc)}
            real_stdout.write(json.dumps(err_resp, default=str) + "\n")
            real_stdout.flush()


if __name__ == "__main__":
    serve_stdio()
