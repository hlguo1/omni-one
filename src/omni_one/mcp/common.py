"""Shared constants, path guards, and close/proof helpers for the Omni-One MCP package."""
from __future__ import annotations

import json
import re
import tempfile
from pathlib import Path
from typing import Any

MCP_PROTOCOL_VERSION = "2024-11-05"
SUPPORTED_PROTOCOL_VERSIONS: tuple[str, ...] = ("2024-11-05", "2025-03-26")
SERVER_INFO = {"name": "omni-one", "version": "3.7.0"}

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


def _resolve_safe_out_path(
    raw_out: str,
    *,
    default_filename: str = "morning_brief.html",
) -> Path:
    """Validate an output file path against resolve_seller_folder allowed roots."""
    from omni_one.infra.security import resolve_seller_folder

    if not str(raw_out or "").strip():
        raise ValueError("Output path must be a non-empty path")
    p = Path(str(raw_out)).expanduser()
    if p.exists() and p.is_dir():
        safe_dir = resolve_seller_folder(str(p))
        return safe_dir / default_filename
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


def _resolve_safe_out_dir(raw_dir: str) -> Path:
    """Validate an output directory path against resolve_seller_folder allowed roots."""
    from omni_one.infra.security import resolve_seller_folder

    if not str(raw_dir or "").strip():
        raise ValueError("out_dir must be a non-empty path")
    p = Path(str(raw_dir)).expanduser()
    if p.exists():
        if not p.is_dir():
            raise ValueError(f"Output directory path is not a directory: {raw_dir}")
        return resolve_seller_folder(str(p))
    probe = p
    while not probe.exists() and probe != probe.parent:
        probe = probe.parent
    safe_ancestor = resolve_seller_folder(str(probe))
    resolved = p.resolve()
    if resolved != safe_ancestor and not resolved.is_relative_to(safe_ancestor):
        raise ValueError(f"Output directory escapes allowed root: {raw_dir}")
    resolved.mkdir(parents=True, exist_ok=True)
    return resolve_seller_folder(str(resolved))


def _resolve_safe_verify_target(raw_target: str) -> Path:
    """Validate an audit packet directory or .zip path against resolve_seller_folder allowed roots."""
    from omni_one.infra.security import resolve_seller_folder

    if not str(raw_target or "").strip():
        raise ValueError("verify_target must be a non-empty path")
    p = Path(str(raw_target)).expanduser()
    if p.exists() and p.is_dir():
        return resolve_seller_folder(str(p))
    parent = p.parent if str(p.parent) else Path(".")
    probe = parent
    while not probe.exists() and probe != probe.parent:
        probe = probe.parent
    safe_ancestor = resolve_seller_folder(str(probe))
    resolved = p.resolve()
    if resolved != safe_ancestor and not resolved.is_relative_to(safe_ancestor):
        raise ValueError(f"Verify target escapes allowed root: {raw_target}")
    return resolved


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


__all__ = [
    "MCP_PROTOCOL_VERSION",
    "SERVER_INFO",
    "SUPPORTED_PROTOCOL_VERSIONS",
    "ZERO_LLM_ARITHMETIC_RULE",
    "_URI_CLAIM_RE",
    "_URI_HISTORY_RE",
    "_VCP_SPEC_FALLBACK",
    "_build_demo_close_and_proof",
    "_load_close_from_path",
    "_load_or_build_close_and_proof",
    "_resolve_safe_out_dir",
    "_resolve_safe_out_path",
    "_resolve_safe_verify_target",
    "_strip_binary_blobs",
    "_trim",
]
