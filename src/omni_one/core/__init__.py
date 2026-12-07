"""Core business logic and utilities for Omni-One."""

from __future__ import annotations

import importlib
from typing import Any

_LAZY_EXPORTS: dict[str, tuple[str, str]] = {
    "ModelRouter": (".model_router", "ModelRouter"),
    "RAGEngine": (".rag_engine", "RAGEngine"),
    "CacheManager": (".cache", "CacheManager"),
    "SemanticCache": (".cache", "SemanticCache"),
    "TaskManager": (".async_tasks", "app"),
}

__all__ = [
    "ModelRouter",
    "RAGEngine",
    "CacheManager",
    "SemanticCache",
    "TaskManager",
]


def __getattr__(name: str) -> Any:
    """Lazily resolve core exports (PEP 562)."""
    if name in _LAZY_EXPORTS:
        module_name, attr_name = _LAZY_EXPORTS[name]
        try:
            module = importlib.import_module(module_name, __name__)
            value = getattr(module, attr_name)
        except Exception:
            value = None
        globals()[name] = value
        return value
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


def __dir__() -> list[str]:
    """Include lazy exports in dir(omni_one.core)."""
    return sorted(set(globals()) | set(__all__))

