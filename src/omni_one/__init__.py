"""Omni-One: Deterministic-first local intelligence platform.

Combines a four-layer deterministic data-processing pipeline, verifiable
cryptographic proof chains, ontology modeling, and gated AI synthesis.
"""

from __future__ import annotations

import importlib
from typing import Any

__version__ = "1.0.0"
__author__ = "Omni-One Team"
__description__ = "Deterministic-first local intelligence platform"

_LAZY_EXPORTS: dict[str, tuple[str, str]] = {
    "app": (".server", "app"),
    "ModelRouter": (".core.model_router", "ModelRouter"),
    "RAGEngine": (".core.rag_engine", "RAGEngine"),
    "CacheManager": (".core.cache", "SemanticCache"),
    "SemanticCache": (".core.cache", "SemanticCache"),
    "TaskManager": (".core.async_tasks", "app"),
}

__all__ = [
    "app",
    "ModelRouter",
    "RAGEngine",
    "CacheManager",
    "SemanticCache",
    "TaskManager",
]


def __getattr__(name: str) -> Any:
    """Lazily resolve top-level package exports (PEP 562)."""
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
    """Include lazy exports in dir(omni_one) for interactive discovery."""
    return sorted(set(globals()) | set(__all__))

