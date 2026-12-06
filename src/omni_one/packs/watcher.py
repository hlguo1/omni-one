"""
Folder Watcher & Debounced Auto-Close Sidecar Engine.
=====================================================
Watches a local seller drop folder (e.g. ~/Downloads/shop_exports) and runs
the full deterministic Daily Close + VCP proof + Morning Brief HTML bundle
ONLY when folder contents actually change and settle (2 identical fingerprints
`debounce_sec` apart).

Safety guarantees:
- Blocks dangerous system roots (/etc, /proc, /sys, /root, /, etc.).
- Rejects `out_dir` inside `watch_dir` to prevent infinite close loops.
- Ignores dotfiles, temp/partial downloads (.tmp, .part, .crdownload, .download),
  Office lock files (~$*), __pycache__, and symlinks escaping `folder.resolve()`.
- Persists last-closed state hash in LocalStore KV + lock-free latest snapshot.
"""
from __future__ import annotations

import hashlib
import os
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any

from omni_one.core.proof import GENESIS_CHAIN, build_close_proof
from omni_one.infra.store import LocalStore, get_store, safe_shop_slug, stable_id
from omni_one.packs.seller_close import build_daily_close, write_close_bundle
from omni_one.packs.seller_os import ingest_seller_folder

_IGNORED_SUFFIXES: frozenset[str] = frozenset(
    {".tmp", ".part", ".crdownload", ".download", ".swp", ".swx", ".bak"}
)
_IGNORED_DIR_NAMES: frozenset[str] = frozenset({"__pycache__"})
_BLOCKED_SYSTEM_ROOTS: tuple[str, ...] = (
    "/etc",
    "/private/etc",
    "/proc",
    "/sys",
    "/root",
    "/var/root",
    "/dev",
    "/boot",
)
_MAX_CONTENT_HASH_BYTES = 10 * 1024 * 1024  # 10 MB


def _is_ignored_filename(name: str) -> bool:
    if not name or name.startswith(".") or name.startswith("~$") or name.endswith("~"):
        return True
    low = name.lower()
    return any(low.endswith(suf) for suf in _IGNORED_SUFFIXES)


def _is_inside(candidate: Path, root: Path) -> bool:
    return candidate == root or candidate.is_relative_to(root)


def compute_folder_state_hash(
    folder: Path | str,
    exclude_dir: Path | None = None,
) -> tuple[str, list[str]]:
    """Compute a deterministic state hash + sorted relative file list for `folder`.

    Ignores dotfiles, temp/partial download files (.tmp, .part, .crdownload,
    .download), Office lock files (~$*), __pycache__, symlinks escaping
    `folder.resolve()`, and `exclude_dir` if nested inside `folder`.
    """
    root = Path(folder).expanduser().resolve()
    excl = Path(exclude_dir).expanduser().resolve() if exclude_dir is not None else None
    if not root.exists() or not root.is_dir():
        raise ValueError(f"Watch folder not found or not a directory: {folder}")

    entries: list[tuple[str, str]] = []
    for cur_dir, dirnames, filenames in os.walk(root, followlinks=False):
        cur_path = Path(cur_dir)

        # Prune ignored/hidden/excluded/escaping subdirectories in-place
        kept_dirs: list[str] = []
        for dname in sorted(dirnames):
            if dname.startswith(".") or dname in _IGNORED_DIR_NAMES:
                continue
            dpath = cur_path / dname
            if dpath.is_symlink():
                # Never traverse symlinked directories (prevents escape & cycles)
                continue
            try:
                d_resolved = dpath.resolve()
            except OSError:
                continue
            if not _is_inside(d_resolved, root):
                continue
            if excl is not None and _is_inside(d_resolved, excl):
                continue
            kept_dirs.append(dname)
        dirnames[:] = kept_dirs

        for fname in sorted(filenames):
            if _is_ignored_filename(fname):
                continue
            fpath = cur_path / fname
            if fpath.is_symlink():
                try:
                    resolved = fpath.resolve(strict=True)
                except OSError:
                    continue
                if not _is_inside(resolved, root) or not resolved.is_file():
                    continue
            else:
                try:
                    resolved = fpath.resolve()
                except OSError:
                    continue
                if not _is_inside(resolved, root):
                    continue
            if excl is not None and _is_inside(resolved, excl):
                continue

            try:
                rel = fpath.relative_to(root).as_posix()
            except ValueError:
                continue
            if any(part.startswith(".") or part in _IGNORED_DIR_NAMES for part in Path(rel).parts):
                continue

            try:
                st = resolved.stat()
                if st.st_size <= _MAX_CONTENT_HASH_BYTES:
                    content_hash = hashlib.sha256(resolved.read_bytes()).hexdigest()
                    sig = f"{rel}:{st.st_size}:{content_hash}"
                else:
                    sig = f"{rel}:{st.st_size}:{st.st_mtime_ns}"
            except OSError:
                continue
            entries.append((rel, sig))

    entries.sort(key=lambda pair: pair[0])
    files = [rel for rel, _ in entries]
    digest = hashlib.sha256("\n".join(sig for _, sig in entries).encode("utf-8")).hexdigest()
    return digest, files


def _check_not_system_root(raw_path: Path, resolved_path: Path, label: str) -> None:
    for p in (raw_path, resolved_path):
        s = str(p)
        if s == "/":
            raise ValueError(f"{label} cannot be filesystem root '/'")
        for blocked in _BLOCKED_SYSTEM_ROOTS:
            bp = Path(blocked)
            if p == bp or p.is_relative_to(bp):
                raise ValueError(f"{label} points to blocked system path: {p}")


def validate_watch_paths(watch_dir: Path | str, out_dir: Path | str) -> None:
    """Validate watch and output directories against system roots and infinite loops."""
    raw_watch = Path(watch_dir).expanduser()
    raw_out = Path(out_dir).expanduser()
    try:
        watch_resolved = raw_watch.resolve()
        out_resolved = raw_out.resolve()
    except OSError as exc:
        raise ValueError(f"Invalid watch/output path: {exc}") from exc

    _check_not_system_root(raw_watch, watch_resolved, "watch_dir")
    _check_not_system_root(raw_out, out_resolved, "out_dir")

    if not watch_resolved.exists() or not watch_resolved.is_dir():
        raise ValueError(f"watch_dir does not exist or is not a directory: {watch_dir}")

    if _is_inside(out_resolved, watch_resolved):
        raise ValueError(
            f"out_dir ({out_resolved}) cannot be equal to or inside watch_dir ({watch_resolved}) "
            "— writing bundles inside the watched folder would trigger an infinite close loop."
        )


def _watch_kv_key(shop: str, watch_resolved: Path) -> str:
    return f"watch_state:{safe_shop_slug(shop)}:{stable_id(str(watch_resolved))}"


def run_watch_once(
    folder: Path | str,
    out_dir: Path | str,
    *,
    shop: str = "our shop",
    locale: str = "en",
    cash_budget_usd: float | None = None,
    remember: bool = True,
    include_digest: bool = True,
    store: LocalStore | None = None,
) -> dict[str, Any]:
    """Run one deterministic change-detection pass and execute close if folder changed."""
    watch_p = Path(folder).expanduser().resolve()
    out_p = Path(out_dir).expanduser().resolve()
    validate_watch_paths(watch_p, out_p)

    st = store if store is not None else get_store()
    state_hash, files = compute_folder_state_hash(watch_p, exclude_dir=out_p)
    kv_key = _watch_kv_key(shop, watch_p)
    prev_hash = st.kv_get(kv_key)

    if prev_hash == state_hash:
        return {
            "status": "unchanged",
            "changed": False,
            "shop": shop,
            "folder": str(watch_p),
            "out_dir": str(out_p),
            "state_hash": state_hash,
            "file_count": len(files),
            "files": files,
        }

    events, _ingest_report = ingest_seller_folder(watch_p)
    close = build_daily_close(
        events,
        shop=shop,
        locale=locale,
        source_folder=watch_p,
        cash_budget_usd=cash_budget_usd,
        remember=remember,
        memory_store=st if remember else None,
    )
    chain_prev = str((close.get("proof") or {}).get("chain_prev") or GENESIS_CHAIN)
    full_proof = build_close_proof(
        close,
        events=events,
        source_folder=watch_p,
        chain_prev=chain_prev,
    )
    paths = write_close_bundle(
        close,
        out_p,
        events=events,
        source_folder=watch_p,
        full_proof=full_proof,
        include_html=include_digest,
    )
    st.save_latest_close(shop, close, proof=full_proof)
    st.kv_set(kv_key, state_hash)

    return {
        "status": "closed",
        "changed": True,
        "shop": shop,
        "folder": str(watch_p),
        "out_dir": str(out_p),
        "state_hash": state_hash,
        "previous_hash": prev_hash,
        "file_count": len(files),
        "files": files,
        "headline": close.get("headline", ""),
        "kpis": close.get("kpis", {}),
        "paths": paths,
        "close_digest": str((close.get("proof") or {}).get("close_digest") or ""),
    }


def watch_folder(
    folder: Path | str,
    out_dir: Path | str,
    *,
    shop: str = "our shop",
    locale: str = "en",
    cash_budget_usd: float | None = None,
    remember: bool = True,
    include_digest: bool = True,
    poll_interval_sec: float = 2.0,
    debounce_sec: float = 0.5,
    max_cycles: int | None = None,
    store: LocalStore | None = None,
    on_cycle: Callable[[dict[str, Any]], None] | None = None,
) -> dict[str, Any]:
    """Debounced polling loop requiring 2 identical fingerprints `debounce_sec` apart."""
    watch_p = Path(folder).expanduser().resolve()
    out_p = Path(out_dir).expanduser().resolve()
    validate_watch_paths(watch_p, out_p)

    st = store if store is not None else get_store()
    kv_key = _watch_kv_key(shop, watch_p)
    last_known_hash = st.kv_get(kv_key)

    cycles = 0
    closes_run = 0
    skips = 0
    last_result: dict[str, Any] | None = None
    stopped_by = "completed"

    try:
        while max_cycles is None or cycles < max_cycles:
            cycles += 1
            h1, files1 = compute_folder_state_hash(watch_p, exclude_dir=out_p)
            if h1 == last_known_hash:
                res: dict[str, Any] = {
                    "status": "unchanged",
                    "changed": False,
                    "shop": shop,
                    "folder": str(watch_p),
                    "out_dir": str(out_p),
                    "state_hash": h1,
                    "file_count": len(files1),
                    "files": files1,
                }
                skips += 1
            else:
                if debounce_sec > 0:
                    time.sleep(debounce_sec)
                h2, files2 = compute_folder_state_hash(watch_p, exclude_dir=out_p)
                if h1 != h2:
                    res = {
                        "status": "debouncing",
                        "changed": False,
                        "shop": shop,
                        "folder": str(watch_p),
                        "out_dir": str(out_p),
                        "state_hash": h2,
                        "file_count": len(files2),
                        "files": files2,
                    }
                    skips += 1
                else:
                    res = run_watch_once(
                        watch_p,
                        out_p,
                        shop=shop,
                        locale=locale,
                        cash_budget_usd=cash_budget_usd,
                        remember=remember,
                        include_digest=include_digest,
                        store=st,
                    )
                    last_known_hash = res["state_hash"]
                    if res.get("changed"):
                        closes_run += 1
                    else:
                        skips += 1

            last_result = res
            if on_cycle is not None:
                on_cycle(res)

            if (max_cycles is None or cycles < max_cycles) and poll_interval_sec > 0:
                time.sleep(poll_interval_sec)
    except KeyboardInterrupt:
        stopped_by = "keyboard_interrupt"

    return {
        "status": "stopped",
        "stopped_by": stopped_by,
        "cycles": cycles,
        "closes_run": closes_run,
        "skips": skips,
        "last_result": last_result,
    }


__all__ = [
    "compute_folder_state_hash",
    "validate_watch_paths",
    "run_watch_once",
    "watch_folder",
]
