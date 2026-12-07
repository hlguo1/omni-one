"""MCP JSON-RPC 2.0 and legacy stdio line-protocol dispatcher for Omni-One."""
from __future__ import annotations

import json
import sys
from typing import Any

from omni_one.mcp.common import (
    MCP_PROTOCOL_VERSION,
    SERVER_INFO,
    SUPPORTED_PROTOCOL_VERSIONS,
)
from omni_one.mcp.prompts import get_mcp_prompt, list_mcp_prompts
from omni_one.mcp.resources import (
    list_mcp_resource_templates,
    list_mcp_resources,
    read_mcp_resource,
)
from omni_one.mcp.tools import TOOLS, list_mcp_tools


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


__all__ = [
    "handle_message",
    "serve_stdio",
]
