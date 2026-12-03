"""
Omni-One MCP server — expose Seller OS, VCP Verification, What-If Simulator,
Longitudinal Memory, and all 12 Closes to Claude Desktop / Cursor / Windsurf.

Protocol support (stdio, zero extra dependencies):
  1. Standard MCP JSON-RPC 2.0 (protocolVersion 2024-11-05):
       - initialize
       - notifications/initialized
       - ping
       - tools/list   (full JSON Schema per tool)
       - tools/call   (standard content:[{type:"text",text:...}] response)
  2. Legacy Omni-One line protocol (100% backward compatible):
       {"id":1,"tool":"seller_close","args":{"demo":true}}
       -> {"id":1,"ok":true,"result":{...}}

Claude Desktop config (~/.claude.json):
  {"mcpServers":{"omni-one":{"command":"python3","args":["-m","omni_one.mcp_server"],"cwd":"/path/to/omni-one","env":{"PYTHONPATH":"src"}}}}
"""
from __future__ import annotations

import base64
import json
import sys
import tempfile
from pathlib import Path
from typing import Any

MCP_PROTOCOL_VERSION = "2024-11-05"
SERVER_INFO = {"name": "omni-one", "version": "2.0.0"}


def tool_seller_briefing(args: dict) -> dict:
    seed = int(args.get("seed", 42))
    folder = args.get("folder")
    from omni_one.packs.seller_os import build_seller_briefing, ingest_seller_folder, make_seller_demo_folder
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


def tool_seller_scenarios(args: dict) -> dict:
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


def tool_seller_operations(args: dict) -> dict:
    seed = int(args.get("seed", 42))
    from omni_one.engine.governance import AuditLog, ingest_workshop
    from omni_one.engine.ontology import ObjectTypeDef, Ontology, PropertyDef
    from omni_one.engine.workshop import WorkshopApp
    from omni_one.packs.seller_os import build_seller_briefing, ingest_seller_folder, make_seller_demo_folder
    with tempfile.TemporaryDirectory() as tmp:
        d = make_seller_demo_folder(Path(tmp) / "d", seed=seed)
        events, _ = ingest_seller_folder(d)
        b = build_seller_briefing(events)
        onto = Ontology("mcp")
        onto.define_object_type(ObjectTypeDef(
            api_name="Product", display_name="Product", primary_key="sku", title_property="name",
            properties=[PropertyDef(name="sku", type="string", required=True)],
        ))
        wapp = WorkshopApp(onto, "mcp")
        try:
            from omni_one.packs.seller_scenarios import run_all_scenarios, scenarios_to_workshop
            scen = run_all_scenarios(events)
            scenarios_to_workshop(scen, wapp)
        except Exception:
            pass
        audit = AuditLog("mcp")
        ingest_workshop(audit, wapp)
        return {
            "kpis": b["kpis"], "workshop": wapp.stats(),
            "governance": audit.stats(), "verified": audit.verify(), "free": True,
        }


def tool_seller_close(args: dict) -> dict:
    seed = int(args.get("seed", 42))
    shop = str(args.get("shop", "our shop"))
    locale = str(args.get("locale", "en"))
    folder = args.get("folder")
    cash_budget = args.get("cash_budget_usd")
    remember = bool(args.get("remember", False))
    from omni_one.packs.seller_close import build_daily_close
    from omni_one.packs.seller_os import build_seller_briefing, ingest_seller_folder, make_seller_demo_folder
    from omni_one.packs.seller_scenarios import run_all_scenarios
    if folder:
        from omni_one.infra.security import resolve_seller_folder
        p = resolve_seller_folder(str(folder))
        events, _ = ingest_seller_folder(p)
        b = build_seller_briefing(events)
        scen = run_all_scenarios(events)
        c = build_daily_close(
            events, b, scen, shop=shop, locale=locale, source_folder=p,
            cash_budget_usd=float(cash_budget) if cash_budget is not None else None,
            remember=remember,
        )
    else:
        with tempfile.TemporaryDirectory() as tmp:
            d = make_seller_demo_folder(Path(tmp) / "d", seed=seed)
            events, _ = ingest_seller_folder(d)
            b = build_seller_briefing(events)
            scen = run_all_scenarios(events)
            c = build_daily_close(
                events, b, scen, shop=shop, locale=locale, source_folder=d,
                cash_budget_usd=float(cash_budget) if cash_budget is not None else None,
                remember=remember,
            )
    c.pop("po_draft", None)
    return _trim(c)


def tool_verify_close(args: dict) -> dict:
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
        return _trim(verify_close_bundle(cdir, source_folder=sdir, expected_prev_chain=expected_prev, recompute=recompute))
    close_obj = args.get("close")
    proof_obj = args.get("proof")
    if isinstance(close_obj, dict) and isinstance(proof_obj, dict):
        return _trim(verify_close_proof(close_obj, proof_obj, expected_prev_chain=expected_prev))
    # Default demo self-check so callers with `{}` see live VCP verification
    from omni_one.core.proof import build_close_proof
    from omni_one.packs.seller_close import build_daily_close
    from omni_one.packs.seller_os import build_seller_briefing, ingest_seller_folder, make_seller_demo_folder
    from omni_one.packs.seller_scenarios import run_all_scenarios
    with tempfile.TemporaryDirectory() as tmp:
        d = make_seller_demo_folder(Path(tmp) / "d", seed=int(args.get("seed", 42)))
        events, _ = ingest_seller_folder(d)
        c = build_daily_close(events, build_seller_briefing(events), run_all_scenarios(events), source_folder=d)
        fp = build_close_proof(c, events=events, source_folder=d)
        return _trim(verify_close_proof(c, fp, source_folder=d, recompute=True))


def tool_simulate_profit(args: dict) -> dict:
    """Run deterministic counterfactual What-If profit & working-capital simulation."""
    from omni_one.packs.seller_close import build_daily_close
    from omni_one.packs.seller_os import build_seller_briefing, ingest_seller_folder, make_seller_demo_folder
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
    close = build_daily_close(events, build_seller_briefing(events), run_all_scenarios(events), shop=shop)
    sim = simulate_what_if(
        events,
        close,
        price_change_pct=float(args.get("price_change_pct", 5.0)),
        cogs_reduction_pct=float(args.get("cogs_reduction_pct", 10.0)),
        channel_shift_to_direct_pct=float(args.get("channel_shift_to_direct_pct", 30.0)),
        shipping_recovery_pct=float(args.get("shipping_recovery_pct", 50.0)),
        reply_rescue_rate=float(args.get("reply_rescue_rate", 0.70)),
        elasticity=float(args.get("elasticity", -0.5)),
        cash_budget_usd=float(args["cash_budget_usd"]) if args.get("cash_budget_usd") is not None else None,
    )
    return _trim(sim)


def tool_close_history(args: dict) -> dict:
    """Return longitudinal close history, margin trend, streak, and supplier cost catalog."""
    from omni_one.packs.close_memory import CloseMemory
    shop = str(args.get("shop", "our shop"))
    limit = int(args.get("limit", 30))
    return _trim(CloseMemory().get_history(shop, limit=limit))


def tool_pipeline_close(args: dict) -> dict:
    seed = int(args.get("seed", 42))
    from omni_one.packs.pipeline_close import DEMO_RECORDS, build_pipeline_close
    return _trim(build_pipeline_close(DEMO_RECORDS(seed)))


def tool_vision_close(args: dict) -> dict:
    from omni_one.packs.vision_close import build_vision_close, make_demo_image
    b64 = args.get("image_base64", "")
    data = base64.b64decode(b64) if b64 else make_demo_image("receipt")
    c = build_vision_close(data, filename=args.get("filename", "demo_receipt.png"))
    c.pop("chart", None)
    return _trim(c)


def tool_micro_close(args: dict) -> dict:
    seed = int(args.get("seed", 42))
    from omni_one.packs._labs.micro_biz import build_briefing, ingest_folder, make_demo_folder
    from omni_one.packs.micro_close import build_micro_close
    with tempfile.TemporaryDirectory() as tmp:
        d = make_demo_folder(Path(tmp) / "m", seed=seed)
        events, _ = ingest_folder(d)
        return _trim(build_micro_close(
            events, build_briefing(events),
            shop=str(args.get("shop", "Maya's Tacos")),
            locale=str(args.get("locale", "en")),
        ))


def tool_revops_close(args: dict) -> dict:
    from omni_one.packs.revops_close import build_revops_close
    return _trim(build_revops_close(None, n=int(args.get("n", 20)), seed=int(args.get("seed", 42))))


def tool_ops_close(args: dict) -> dict:
    seed = int(args.get("seed", 42))
    from omni_one.packs.ops_close import build_ops_close
    from omni_one.packs.seller_os import build_seller_briefing, ingest_seller_folder, make_seller_demo_folder
    from omni_one.packs.seller_scenarios import run_all_scenarios
    with tempfile.TemporaryDirectory() as tmp:
        d = make_seller_demo_folder(Path(tmp) / "d", seed=seed)
        events, _ = ingest_seller_folder(d)
        return _trim(build_ops_close(
            events, build_seller_briefing(events), run_all_scenarios(events),
            namespace=str(args.get("namespace", "ops-daily")),
        ))


def tool_returns_close(args: dict) -> dict:
    seed = int(args.get("seed", 42))
    from omni_one.packs.returns_close import DEMO_RETURNS, build_returns_close
    return _trim(build_returns_close(DEMO_RETURNS(seed)))


def tool_cashflow_close(args: dict) -> dict:
    seed = int(args.get("seed", 42))
    from omni_one.packs.cashflow_close import build_cashflow_close
    return _trim(build_cashflow_close(None, None, seed=seed))


def tool_reputation_close(args: dict) -> dict:
    seed = int(args.get("seed", 42))
    from omni_one.packs.reputation_close import DEMO_REVIEWS, build_reputation_close
    return _trim(build_reputation_close(
        DEMO_REVIEWS(seed), seed=seed, shop=str(args.get("shop", "our shop"))
    ))


def tool_forecast_close(args: dict) -> dict:
    seed = int(args.get("seed", 42))
    from omni_one.packs.forecast_close import DEMO_SKUS, build_forecast_close
    return _trim(build_forecast_close(DEMO_SKUS(seed), seed=seed))


def tool_rollup_close(args: dict) -> dict:
    seed = int(args.get("seed", 42))
    from omni_one.packs.rollup_close import DEMO_SHOPS, build_rollup_close
    return _trim(build_rollup_close(DEMO_SHOPS(seed), seed=seed))


def tool_auto(args: dict) -> dict:
    from omni_one.packs.auto_close import run_auto
    folder = args.get("folder")
    return _trim(run_auto(
        folder, out=tempfile.mkdtemp(prefix="omni-auto-"),
        seed=int(args.get("seed", 42)),
        shop=str(args.get("shop", "our shop")),
        deep=bool(args.get("deep", False)),
    ))


def tool_pipeline_analyze(args: dict) -> dict:
    records = args.get("records", [])
    from omni_one.core.cache import SemanticCache
    from omni_one.core.data_processing_pipeline import MultiLayerDataPipeline
    from omni_one.core.model_router import ModelRouter
    pipe = MultiLayerDataPipeline(model_router=ModelRouter(), cache=SemanticCache())
    results, _ = pipe.process_batch(records)
    return {
        "records_processed": len(records), "metrics": pipe.get_metrics_summary(),
        "sample_bypass": [bool(getattr(r, "llm_bypassed", True)) for r in results[:3]],
    }


def tool_vision_analyze(args: dict) -> dict:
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
        "description": "Run the 5-minute Daily Close (true profit, SKU unit economics, reorder+PO, reply drafts, payout reconciliation, profit playbooks, VCP SHA-256 Merkle proof).",
        "inputSchema": {
            "type": "object",
            "properties": {
                "demo": {"type": "boolean", "default": True},
                "folder": {"type": "string", "description": "Local shop folder inside allowed inbox or /tmp"},
                "shop": {"type": "string", "default": "our shop"},
                "locale": {"type": "string", "enum": ["en", "es", "zh", "fr", "de"], "default": "en"},
                "seed": {"type": "integer", "default": 42},
                "cash_budget_usd": {"type": "number", "description": "Optional working-capital cap for optimal reorder allocation"},
                "remember": {"type": "boolean", "default": False, "description": "Record close in longitudinal DuckDB/JSON chain & cost catalog"},
            },
        },
    },
    "verify_close": {
        "description": "Cryptographically verify a Verifiable Close Protocol (VCP v1) close + proof bundle (SHA-256 Merkle roots, close digest, source files, [file:line] citations, optional deterministic recomputation).",
        "inputSchema": {
            "type": "object",
            "properties": {
                "close_dir": {"type": "string"},
                "folder": {"type": "string"},
                "recompute": {"type": "boolean", "default": False},
                "expected_prev_chain": {"type": "string"},
                "close": {"type": "object"},
                "proof": {"type": "object"},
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
    "seller_briefing": {
        "description": "Build a deterministic Seller OS briefing (GMV, true profit, stockout risk, at-risk messages, citations).",
        "inputSchema": {"type": "object", "properties": {"demo": {"type": "boolean"}, "folder": {"type": "string"}, "seed": {"type": "integer"}}},
    },
    "seller_scenarios": {
        "description": "Run all 12 practical seller scenario detectors with stable IDs and [file:line] citations.",
        "inputSchema": {"type": "object", "properties": {"folder": {"type": "string"}, "seed": {"type": "integer"}}},
    },
    "seller_operations": {
        "description": "Run full methodology loop: briefing -> ontology twin -> Workshop queue -> hash-chained governance audit.",
        "inputSchema": {"type": "object", "properties": {"seed": {"type": "integer"}}},
    },
    "auto": {
        "description": "Sniff a shop folder and automatically run the matching closes with cited reasons.",
        "inputSchema": {"type": "object", "properties": {"folder": {"type": "string"}, "shop": {"type": "string"}, "seed": {"type": "integer"}, "deep": {"type": "boolean"}}},
    },
    "pipeline_analyze": {
        "description": "Process raw records through the 4-layer deterministic-first pipeline with bypass/cost/evidence telemetry.",
        "inputSchema": {"type": "object", "properties": {"records": {"type": "array", "items": {"type": "object"}}}},
    },
    "vision_analyze": {
        "description": "Run offline local OCR (Tesseract) + chart detection (OpenCV) + pipeline analysis on a base64 image.",
        "inputSchema": {"type": "object", "properties": {"image_base64": {"type": "string"}, "filename": {"type": "string"}}, "required": ["image_base64"]},
    },
}


def list_mcp_tools() -> list[dict[str, Any]]:
    """Return standard MCP tools/list descriptors for every registered tool."""
    out: list[dict[str, Any]] = []
    for name in TOOLS:
        meta = TOOL_SCHEMAS.get(name) or {
            "description": f"Run Omni-One deterministic tool `{name}` ($0, offline).",
            "inputSchema": {
                "type": "object",
                "properties": {"seed": {"type": "integer", "default": 42}},
            },
        }
        out.append({
            "name": name,
            "description": meta["description"],
            "inputSchema": meta["inputSchema"],
        })
    return out


def _trim(obj, max_str: int = 2000, depth: int = 0):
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


def handle_message(msg: dict[str, Any]) -> dict[str, Any] | None:
    """Handle one incoming MCP JSON-RPC 2.0 OR legacy Omni-One stdio message.

    Returns a response dict, or None for JSON-RPC notifications (no response).
    """
    tid = msg.get("id")
    is_jsonrpc = msg.get("jsonrpc") == "2.0"

    if is_jsonrpc:
        method = str(msg.get("method") or "")
        params = msg.get("params") if isinstance(msg.get("params"), dict) else {}

        if method == "notifications/initialized" or (tid is None and method.startswith("notifications/")):
            return None

        if method == "initialize":
            return {
                "jsonrpc": "2.0",
                "id": tid,
                "result": {
                    "protocolVersion": MCP_PROTOCOL_VERSION,
                    "capabilities": {"tools": {"listChanged": False}},
                    "serverInfo": SERVER_INFO,
                },
            }

        if method == "ping":
            return {"jsonrpc": "2.0", "id": tid, "result": {}}

        if method == "tools/list":
            return {"jsonrpc": "2.0", "id": tid, "result": {"tools": list_mcp_tools()}}

        if method == "tools/call":
            tool_name = str(params.get("name") or "")
            tool_args = params.get("arguments") if isinstance(params.get("arguments"), dict) else {}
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
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        msg: dict[str, Any] = {}
        try:
            msg = json.loads(line)
            resp = handle_message(msg)
            if resp is not None:
                sys.stdout.write(json.dumps(resp, default=str) + "\n")
                sys.stdout.flush()
        except Exception as exc:
            err_resp: dict[str, Any]
            if msg.get("jsonrpc") == "2.0":
                err_resp = {"jsonrpc": "2.0", "id": msg.get("id"), "error": {"code": -32603, "message": str(exc)}}
            else:
                err_resp = {"id": msg.get("id"), "ok": False, "error": str(exc)}
            sys.stdout.write(json.dumps(err_resp, default=str) + "\n")
            sys.stdout.flush()


if __name__ == "__main__":
    serve_stdio()
