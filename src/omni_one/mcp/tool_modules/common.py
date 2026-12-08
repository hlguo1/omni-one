"""Shared constants and input-validation helpers for Omni-One MCP tool modules."""
from __future__ import annotations

import math
from collections.abc import Callable
from typing import Any

from omni_one.packs.cash_runway import SUPPORTED_SUPPLIER_TERMS
from omni_one.packs.fx_normalize import SUPPORTED_CURRENCIES
from omni_one.packs.landed_cost import SUPPORTED_ALLOCATION_BASES
from omni_one.packs.notify_formats import SUPPORTED_CHANNELS

_SUPPORTED_CURRENCY_CODES: list[str] = sorted(SUPPORTED_CURRENCIES)
_SUPPORTED_NOTIFY_CHANNELS: list[str] = list(SUPPORTED_CHANNELS)
_SUPPORTED_SUPPLIER_TERMS: list[str] = list(SUPPORTED_SUPPLIER_TERMS)
_SUPPORTED_ALLOCATION_BASES: list[str] = list(SUPPORTED_ALLOCATION_BASES)


def _validate_seed(args: dict[str, Any]) -> int:
    raw_seed = args.get("seed", 42)
    if isinstance(raw_seed, bool):
        raise ValueError("seed must be an integer")
    return int(raw_seed if raw_seed is not None else 42)


def _validate_format(
    args: dict[str, Any],
    tool_label: str,
    *,
    allowed: tuple[str, ...] = ("json", "markdown", "terminal"),
) -> str:
    fmt = str(args.get("format") or "json").strip().lower()
    if fmt not in allowed:
        raise ValueError(f"Unsupported {tool_label} format {fmt!r}. Use {'|'.join(allowed)}.")
    return fmt


def _validate_demo_flag(args: dict[str, Any]) -> bool:
    raw_demo = args.get("demo", True)
    if raw_demo is not None and not isinstance(raw_demo, bool):
        raise ValueError("demo must be a boolean")
    return True if raw_demo is None else raw_demo


def _validate_str_field(
    args: dict[str, Any],
    key: str,
    default: str,
    *,
    fallback_key: str | None = None,
) -> str:
    raw = args.get(key)
    if raw is None and fallback_key is not None:
        raw = args.get(fallback_key)
    if raw is not None and not isinstance(raw, str):
        raise ValueError(f"{key} must be a string")
    return raw if raw is not None else default


def _validate_opt_bool(args: dict[str, Any], key: str) -> bool | None:
    raw = args.get(key)
    if raw is not None and not isinstance(raw, bool):
        raise ValueError(f"{key} must be a boolean")
    return raw


def _validate_opt_int(args: dict[str, Any], key: str, default: int) -> int:
    raw = args.get(key)
    if raw is None:
        return default
    if isinstance(raw, bool) or not isinstance(raw, int):
        raise ValueError(f"{key} must be an integer")
    return raw


def _validate_opt_finite_float(
    args: dict[str, Any],
    key: str,
    *,
    fallback_key: str | None = None,
) -> float | None:
    raw = args.get(key)
    if raw is None and fallback_key is not None:
        raw = args.get(fallback_key)
    if raw is None:
        return None
    if isinstance(raw, bool) or not isinstance(raw, (int, float)):
        raise ValueError(f"{key} must be a finite number")
    val = float(raw)
    if not math.isfinite(val):
        raise ValueError(f"{key} must be finite")
    return val


def _require_dict_arg(args: dict[str, Any], key: str) -> dict[str, Any]:
    raw = args[key]
    if not isinstance(raw, dict):
        raise ValueError(f"{key} must be a dict")
    return raw


def _format_report_output(
    report: dict[str, Any],
    fmt: str,
    format_markdown_fn: Callable[[dict[str, Any]], str],
    render_terminal_fn: Callable[[dict[str, Any]], str],
) -> dict[str, Any]:
    if fmt == "json":
        return report
    out = dict(report)
    rendered = (
        str(report.get("rendered_markdown") or format_markdown_fn(report))
        if fmt == "markdown"
        else render_terminal_fn(report)
    )
    out["format"] = fmt
    out["content"] = rendered
    out["rendered"] = rendered
    return out


__all__ = [
    "_SUPPORTED_ALLOCATION_BASES",
    "_SUPPORTED_CURRENCY_CODES",
    "_SUPPORTED_NOTIFY_CHANNELS",
    "_SUPPORTED_SUPPLIER_TERMS",
    "_format_report_output",
    "_require_dict_arg",
    "_validate_demo_flag",
    "_validate_format",
    "_validate_opt_bool",
    "_validate_opt_finite_float",
    "_validate_opt_int",
    "_validate_seed",
    "_validate_str_field",
]
