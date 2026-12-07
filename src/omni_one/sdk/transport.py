"""Omni-One Python SDK transport base & local/HTTP dispatch helpers.

Provides `OmniOneTransportBase` (aliased as `OmniOneTransportMixin`), inherited
by every SDK domain mixin so static type checkers (`mypy`) resolve `self.is_local`,
`self._post`, `self._post_text`, `self._get`, and `self._local_close_and_proof`
cleanly without type-checker suppression comments. All heavy dependencies (`httpx`,
domain packs) remain function-local for sub-0.25s cold imports.
"""
from __future__ import annotations

import tempfile
from pathlib import Path
from typing import Any, TypeVar

_TClient = TypeVar("_TClient", bound="OmniOneTransportBase")


class OmniOneTransportBase:
    """Shared transport and local-mode foundation for `OmniOneClient` mixins."""

    base_url: str
    api_key: str | None
    timeout: float
    _local: bool

    def __init__(
        self,
        base_url: str | None = None,
        api_key: str | None = None,
        timeout: float = 30.0,
    ) -> None:
        self.base_url = (base_url or "").rstrip("/")
        self.api_key = api_key
        self.timeout = timeout
        self._local = not self.base_url

    @classmethod
    def local(cls: type[_TClient]) -> _TClient:
        c = cls(base_url="")
        c._local = True
        return c

    @property
    def is_local(self) -> bool:
        return not self.base_url

    def _headers(self) -> dict[str, str]:
        return {"X-API-Key": self.api_key} if self.api_key else {}

    def _post(self, path: str, payload: dict[str, Any]) -> dict[str, Any]:
        import httpx

        with httpx.Client(timeout=self.timeout) as h:
            r = h.post(f"{self.base_url}{path}", json=payload, headers=self._headers())
            r.raise_for_status()
            return r.json()

    def _post_text(self, path: str, payload: dict[str, Any]) -> str:
        import httpx

        with httpx.Client(timeout=self.timeout) as h:
            r = h.post(f"{self.base_url}{path}", json=payload, headers=self._headers())
            r.raise_for_status()
            return r.text

    def _get(self, path: str) -> dict[str, Any]:
        import httpx

        with httpx.Client(timeout=self.timeout) as h:
            r = h.get(f"{self.base_url}{path}", headers=self._headers())
            r.raise_for_status()
            try:
                return r.json()
            except Exception:
                return {"text": r.text}

    def _local_close_and_proof(
        self,
        *,
        demo: bool = True,
        folder: str | Path | None = None,
        seed: int = 42,
        shop: str = "our shop",
        locale: str = "en",
    ) -> tuple[dict[str, Any], dict[str, Any]]:
        from omni_one.core.proof import GENESIS_CHAIN, build_close_proof
        from omni_one.packs.seller_close import build_daily_close
        from omni_one.packs.seller_os import (
            build_seller_briefing,
            ingest_seller_folder,
            make_seller_demo_folder,
        )
        from omni_one.packs.seller_scenarios import run_all_scenarios

        if folder:
            src = Path(str(folder)).expanduser()
            events, _ = ingest_seller_folder(src)
            c = build_daily_close(
                events,
                build_seller_briefing(events),
                run_all_scenarios(events),
                shop=shop,
                locale=locale,
                source_folder=src,
            )
            prev = str(((c.get("proof") or {}).get("chain_prev")) or GENESIS_CHAIN)
            fp = build_close_proof(c, events=events, source_folder=src, chain_prev=prev)
            return c, fp

        with tempfile.TemporaryDirectory(prefix="omni-sdk-demo-") as tmp:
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


OmniOneTransportMixin = OmniOneTransportBase

__all__ = [
    "OmniOneTransportBase",
    "OmniOneTransportMixin",
]
