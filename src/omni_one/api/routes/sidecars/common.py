"""Shared upload, close-resolution, formatting, and HTTP 400 validation helpers for Omni-One REST sidecar routes."""
from __future__ import annotations

import json
import math
import re
import tempfile
from collections.abc import Callable
from pathlib import Path
from typing import Any

from fastapi import HTTPException

_UPLOAD_ALLOWED_EXT = {
    ".csv",
    ".tsv",
    ".txt",
    ".json",
    ".eml",
    ".md",
    ".log",
    ".jpg",
    ".jpeg",
    ".png",
    ".webp",
    ".pdf",
}
_UPLOAD_MAX_FILES = 25
_UPLOAD_MAX_TOTAL_BYTES = 10 * 1024 * 1024  # 10 MB total
_UPLOAD_MAX_FILE_BYTES = 5 * 1024 * 1024  # 5 MB per file


def _safe_upload_name(raw: str, idx: int) -> str:
    base = Path(str(raw or f"file_{idx}.csv")).name
    clean = re.sub(r"[^A-Za-z0-9._\-]", "_", base).lstrip(".")
    return clean[:120] or f"file_{idx}.csv"


def _resolve_folder_or_400(folder: str) -> Path:
    from omni_one.infra.security import resolve_seller_folder as _resolve

    try:
        return _resolve(str(folder))
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


def _load_close_from_path_for_api(raw_path: str) -> dict[str, Any]:
    """Safely load a close JSON object from a directory (containing close.json) or JSON file."""
    p = Path(str(raw_path)).expanduser()
    if p.exists() and p.is_dir():
        safe_dir = _resolve_folder_or_400(str(p))
        c_file = (safe_dir / "close.json").resolve()
        if not c_file.is_relative_to(safe_dir):
            raise HTTPException(status_code=400, detail=f"Close path escapes allowed root: {raw_path}")
    else:
        parent = p.parent if str(p.parent) else Path(".")
        safe_parent = _resolve_folder_or_400(str(parent))
        c_file = (safe_parent / p.name).resolve()
        if not c_file.is_relative_to(safe_parent):
            raise HTTPException(status_code=400, detail=f"Close path escapes allowed root: {raw_path}")
    if not c_file.exists() or not c_file.is_file():
        raise HTTPException(status_code=400, detail=f"close.json not found at {c_file}")
    try:
        data = json.loads(c_file.read_text(encoding="utf-8"))
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"Invalid close JSON: {exc}") from exc
    if not isinstance(data, dict):
        raise HTTPException(status_code=400, detail=f"Close file must contain a JSON object: {c_file}")
    return data


def _resolve_close_and_proof_for_api(
    payload: dict[str, Any],
) -> tuple[dict[str, Any], dict[str, Any] | None]:
    """Resolve (close, optional_full_proof) from close, close_dir, folder, latest store, or demo."""
    from omni_one.core.proof import GENESIS_CHAIN, build_close_proof
    from omni_one.infra.store import LocalStore
    from omni_one.packs.seller_close import build_daily_close
    from omni_one.packs.seller_os import (
        build_seller_briefing,
        ingest_seller_folder,
        make_seller_demo_folder,
    )
    from omni_one.packs.seller_scenarios import run_all_scenarios

    shop = str(payload.get("shop") or "our shop")
    locale = str(payload.get("locale") or "en")
    seed = int(payload.get("seed", 42))

    provided_close = payload.get("close")
    if isinstance(provided_close, dict) and provided_close.get("kpis") is not None:
        provided_proof = payload.get("proof") if isinstance(payload.get("proof"), dict) else None
        return provided_close, provided_proof

    close_dir = payload.get("close_dir")
    if close_dir:
        cdir = _resolve_folder_or_400(str(close_dir))
        c_file = cdir / "close.json"
        if not c_file.exists():
            raise HTTPException(status_code=400, detail=f"close.json not found in {cdir}")
        c_obj = json.loads(c_file.read_text(encoding="utf-8"))
        p_file = cdir / "proof.json"
        p_obj = json.loads(p_file.read_text(encoding="utf-8")) if p_file.exists() else None
        return c_obj, p_obj

    folder = payload.get("folder")
    if folder:
        p = _resolve_folder_or_400(str(folder))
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

    if payload.get("demo") is False:
        latest = LocalStore().load_latest_close(shop)
        if latest and isinstance(latest.get("close"), dict):
            return latest["close"], latest.get("proof")

    with tempfile.TemporaryDirectory(prefix="omni-api-demo-") as tmp:
        d = make_seller_demo_folder(Path(tmp) / "d", seed=seed)
        events, _ = ingest_seller_folder(d)
        c_obj = build_daily_close(
            events,
            build_seller_briefing(events),
            run_all_scenarios(events),
            shop=shop,
            locale=locale,
            source_folder=d,
        )
        prev = str(((c_obj.get("proof") or {}).get("chain_prev")) or GENESIS_CHAIN)
        fp = build_close_proof(c_obj, events=events, source_folder=d, chain_prev=prev)
        return c_obj, fp


def _parse_seed(payload: dict[str, Any]) -> int:
    raw_seed = payload.get("seed", 42)
    if isinstance(raw_seed, bool):
        raise HTTPException(status_code=400, detail="seed must be an integer")
    try:
        return int(raw_seed) if raw_seed is not None else 42
    except (TypeError, ValueError) as exc:
        raise HTTPException(status_code=400, detail=f"Invalid seed: {raw_seed!r}") from exc


def _parse_format(
    payload: dict[str, Any],
    engine_label: str,
    *,
    allowed: tuple[str, ...] = ("json", "markdown", "terminal"),
) -> str:
    fmt = str(payload.get("format") or "json").strip().lower()
    if fmt not in allowed:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported {engine_label} format {fmt!r}. Use {'|'.join(allowed)}.",
        )
    return fmt


def _as_bool(payload: dict[str, Any], key: str, *, default: bool) -> bool:
    raw = payload.get(key, default)
    if raw is not None and not isinstance(raw, bool):
        raise HTTPException(status_code=400, detail=f"{key} must be a boolean")
    return default if raw is None else raw


def _as_opt_bool(payload: dict[str, Any], key: str) -> bool | None:
    raw = payload.get(key)
    if raw is not None and not isinstance(raw, bool):
        raise HTTPException(status_code=400, detail=f"{key} must be a boolean")
    return raw


def _as_str_field(
    payload: dict[str, Any],
    key: str,
    default: str,
    *,
    fallback_key: str | None = None,
) -> str:
    raw = payload.get(key)
    if raw is None and fallback_key is not None:
        raw = payload.get(fallback_key)
    if raw is not None and not isinstance(raw, str):
        raise HTTPException(status_code=400, detail=f"{key} must be a string")
    return raw if raw is not None else default


def _as_opt_int(payload: dict[str, Any], key: str, default: int) -> int:
    raw = payload.get(key)
    if raw is None:
        return default
    if isinstance(raw, bool) or not isinstance(raw, int):
        raise HTTPException(status_code=400, detail=f"{key} must be an integer")
    return raw


def _as_optional_float(
    payload: dict[str, Any],
    key: str,
    *,
    fallback_key: str | None = None,
) -> float | None:
    raw = payload.get(key)
    if raw is None and fallback_key is not None:
        raw = payload.get(fallback_key)
    if raw is None:
        return None
    if isinstance(raw, bool) or not isinstance(raw, (int, float)):
        raise HTTPException(status_code=400, detail=f"{key} must be a finite number")
    val = float(raw)
    if not math.isfinite(val):
        raise HTTPException(status_code=400, detail=f"{key} must be finite")
    return val


def _require_mapping(payload: dict[str, Any], key: str) -> dict[str, Any]:
    raw = payload[key]
    if not isinstance(raw, dict):
        raise HTTPException(status_code=400, detail=f"{key} must be a JSON object")
    return raw


def _format_sidecar_response(
    res: dict[str, Any],
    fmt: str,
    format_markdown_fn: Callable[[dict[str, Any]], str],
    render_terminal_fn: Callable[[dict[str, Any]], str],
) -> dict[str, Any]:
    if fmt == "markdown":
        out = dict(res)
        out["format"] = fmt
        out["rendered"] = str(res.get("rendered_markdown") or format_markdown_fn(res))
        return out
    if fmt == "terminal":
        out = dict(res)
        out["format"] = fmt
        out["rendered"] = render_terminal_fn(res)
        return out
    return res


__all__ = [
    "_UPLOAD_ALLOWED_EXT",
    "_UPLOAD_MAX_FILES",
    "_UPLOAD_MAX_FILE_BYTES",
    "_UPLOAD_MAX_TOTAL_BYTES",
    "_as_bool",
    "_as_opt_bool",
    "_as_opt_int",
    "_as_optional_float",
    "_as_str_field",
    "_format_sidecar_response",
    "_load_close_from_path_for_api",
    "_parse_format",
    "_parse_seed",
    "_require_mapping",
    "_resolve_close_and_proof_for_api",
    "_resolve_folder_or_400",
    "_safe_upload_name",
]
