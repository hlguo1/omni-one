"""
Local Store — free, local-first persistence for very small businesses.
======================================================================
Single owner of ./data persistence:

  ./data/omni.duckdb        — ontology / workshop / ledger / briefing cache (if duckdb installed)
  ./data/parquet/*.parquet  — bulk snapshots via Foundry (optional)
  ./data/audit.jsonl        — append-only hash-chained audit (survives restart)
  ./data/inbox/             — ONLY allowed folder root for seller uploads (path-traversal guard)

Design:
- stdlib only by default; duckdb/pandas are optional and lazy.
- All file writes are atomic (tmp + os.replace + fsync).
- All in-memory mutations guarded by RLock.
- Never raises on missing optional deps — degrades to JSON files.

This is the industry-advanced bit without the industry bill:
idempotent, restart-safe, auditable, $0.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import tempfile
import threading
import time
from collections.abc import Callable
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional


_lock = threading.RLock()

# --- paths ---------------------------------------------------------------

def get_data_root(explicit: Optional[str] = None) -> Path:
    """Resolve data root: OMNI_DATA_DIR > ./data (repo root aware)."""
    if explicit:
        p = Path(explicit).expanduser()
    else:
        env = os.getenv("OMNI_DATA_DIR") or os.getenv("DUCKDB_PATH_PARENT")
        if env:
            # DUCKDB_PATH may be a file; use its parent
            ep = Path(env).expanduser()
            p = ep.parent if ep.suffix in (".duckdb", ".db") else ep
        else:
            # src/omni_one/infra/store.py -> repo root = parents[3]
            here = Path(__file__).resolve()
            try:
                repo = here.parents[3]
            except IndexError:
                repo = Path.cwd()
            p = repo / "data"
    p.mkdir(parents=True, exist_ok=True)
    return p


def get_duckdb_path(explicit: Optional[str] = None) -> Path:
    env = explicit or os.getenv("DUCKDB_PATH")
    if env:
        ep = Path(env).expanduser()
        ep.parent.mkdir(parents=True, exist_ok=True)
        return ep
    return get_data_root() / "omni.duckdb"


def get_audit_path(explicit: Optional[str] = None) -> Path:
    env = explicit or os.getenv("AUDIT_PATH")
    if env:
        ap = Path(env).expanduser()
        ap.parent.mkdir(parents=True, exist_ok=True)
        return ap
    return get_data_root() / "audit.jsonl"


def get_inbox_root(explicit: Optional[str] = None) -> Path:
    env = explicit or os.getenv("ALLOWED_ROOT") or os.getenv("SELLER_INBOX")
    base = Path(env).expanduser() if env else get_data_root() / "inbox"
    base.mkdir(parents=True, exist_ok=True)
    return base


# --- atomic writes -------------------------------------------------------

def atomic_write_bytes(path: Path | str, data: bytes) -> str:
    """Atomic write: tmp in same dir + fsync + os.replace. Crash-safe."""
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=str(p.parent), prefix=p.name + ".tmp.")
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(data)
            f.flush()
            try:
                os.fsync(f.fileno())
            except Exception:
                pass
        os.replace(tmp, p)
    finally:
        try:
            if os.path.exists(tmp):
                os.unlink(tmp)
        except Exception:
            pass
    return str(p)


def atomic_write_text(path: Path | str, text: str, encoding: str = "utf-8") -> str:
    return atomic_write_bytes(Path(path), text.encode(encoding))


def atomic_write_json(path: Path | str, obj: Any) -> str:
    return atomic_write_text(Path(path), json.dumps(obj, indent=2, default=str))


def append_jsonl(path: Path | str, obj: Dict[str, Any]) -> Dict[str, Any]:
    """Append one JSON line with fsync. Thread-safe via module lock."""
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    line = json.dumps(obj, default=str) + "\n"
    with _lock:
        with open(p, "a", encoding="utf-8") as f:
            f.write(line)
            f.flush()
            try:
                os.fsync(f.fileno())
            except Exception:
                pass
    return obj


def read_jsonl(path: Path | str, limit: int = 10000) -> List[Dict[str, Any]]:
    p = Path(path)
    if not p.exists():
        return []
    out: List[Dict[str, Any]] = []
    with open(p, encoding="utf-8", errors="ignore") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                out.append(json.loads(line))
            except Exception:
                continue
            if len(out) >= limit:
                break
    return out


def stable_id(*parts: str) -> str:
    """Deterministic id: sha256 hex 16 of joined parts."""
    h = hashlib.sha256("|".join(str(x) for x in parts).encode()).hexdigest()
    return h[:16]


def safe_shop_slug(shop: str) -> str:
    """Path-traversal-safe, collision-resistant directory slug for a shop name."""
    raw = (shop or "our shop").strip() or "our shop"
    base = re.sub(r"[^a-z0-9]+", "-", raw.lower()).strip("-")[:48] or "shop"
    suffix = stable_id(raw.lower())[:8]
    return f"{base}-{suffix}"


def _is_transient_lock_error(exc: Exception) -> bool:
    """Return True if an exception looks like transient DuckDB file/write lock contention."""
    msg = str(exc).lower()
    return any(
        tok in msg
        for tok in (
            "lock",
            "busy",
            "conflict",
            "database is locked",
            "could not set lock",
            "conflicting lock",
        )
    )


def folder_fingerprint(folder: Path) -> str:
    """Hash of file names + mtimes + sizes (cheap staleness check, no content read)."""
    folder = Path(folder)
    items: List[str] = []
    try:
        for p in sorted(folder.rglob("*")):
            if p.is_dir():
                continue
            try:
                st = p.stat()
                items.append(f"{p.relative_to(folder)}:{st.st_size}:{int(st.st_mtime)}")
            except Exception:
                continue
    except Exception:
        pass
    return hashlib.sha256("\n".join(items).encode()).hexdigest()[:16]


# --- DuckDB-backed KV store (optional, degrades to JSON) -----------------

class LocalStore:
    """Tiny persisted KV + tables. DuckDB if available, else JSON files.

    Tables (duckdb):
      kv(key TEXT PRIMARY KEY, value TEXT, updated_at TEXT)
      cost_ledger(seq INTEGER, at TEXT, label TEXT, amount_usd REAL, meta TEXT)
      briefing_cache(folder_hash TEXT PRIMARY KEY, at TEXT, briefing TEXT)
      workshop_decisions(id TEXT PRIMARY KEY, data TEXT, updated_at TEXT)
      ontology_objects(otype TEXT, pk TEXT, data TEXT, updated_at TEXT, PRIMARY KEY(otype, pk))
    """

    def __init__(self, data_root: Optional[str | Path] = None, duckdb_path: Optional[str | Path] = None):
        self.data_root = Path(data_root) if data_root else get_data_root()
        self.data_root.mkdir(parents=True, exist_ok=True)
        self.duckdb_path = Path(duckdb_path) if duckdb_path else get_duckdb_path()
        self._lock = threading.RLock()
        self._con = None
        self._duck_ok = False
        self._json_fallback = self.data_root / "kv.json"
        try:
            import duckdb  # type: ignore
            self._duckdb = duckdb
            con = None
            for attempt in range(3):
                try:
                    con = duckdb.connect(str(self.duckdb_path))
                    break
                except Exception as exc:
                    if attempt < 2 and _is_transient_lock_error(exc):
                        time.sleep(0.02 * (2 ** attempt))
                        continue
                    raise
            self._con = con
            self._init_schema()
            self._duck_ok = True
        except Exception:
            self._duckdb = None  # type: ignore
            self._con = None
            self._duck_ok = False

    def _duck_write(
        self,
        fn: Callable[[], Any],
        retries: int = 3,
        base_delay: float = 0.02,
    ) -> Any:
        """Execute a DuckDB write with brief exponential backoff on transient lock contention."""
        for attempt in range(max(1, retries)):
            try:
                return fn()
            except Exception as exc:
                if attempt < retries - 1 and _is_transient_lock_error(exc):
                    time.sleep(base_delay * (2 ** attempt))
                    continue
                raise

    @property
    def backend(self) -> str:
        return "duckdb" if self._duck_ok else "json"

    def _init_schema(self) -> None:
        assert self._con is not None
        with self._lock:
            self._con.execute("CREATE TABLE IF NOT EXISTS kv(key TEXT PRIMARY KEY, value TEXT, updated_at TEXT)")
            self._con.execute("CREATE TABLE IF NOT EXISTS cost_ledger(seq INTEGER, at TEXT, label TEXT, amount_usd DOUBLE, meta TEXT)")
            self._con.execute("CREATE TABLE IF NOT EXISTS briefing_cache(folder_hash TEXT PRIMARY KEY, at TEXT, briefing TEXT)")
            self._con.execute("CREATE TABLE IF NOT EXISTS workshop_decisions(id TEXT PRIMARY KEY, data TEXT, updated_at TEXT)")
            self._con.execute("CREATE TABLE IF NOT EXISTS ontology_objects(otype TEXT, pk TEXT, data TEXT, updated_at TEXT, PRIMARY KEY(otype, pk))")
            self._con.execute(
                "CREATE TABLE IF NOT EXISTS close_history("
                "shop TEXT, seq INTEGER, date TEXT, chain_hash TEXT, chain_prev TEXT, "
                "close_digest TEXT, data TEXT, recorded_at TEXT, PRIMARY KEY(shop, seq))"
            )
            self._con.execute(
                "CREATE TABLE IF NOT EXISTS supplier_cost_catalog("
                "shop TEXT, sku_norm TEXT, product TEXT, unit_cost DOUBLE, "
                "supplier TEXT, citation TEXT, seen_date TEXT, updated_at TEXT, "
                "PRIMARY KEY(shop, sku_norm))"
            )

    # -- kv --
    def kv_get(self, key: str) -> Optional[str]:
        with self._lock:
            if self._duck_ok and self._con is not None:
                try:
                    row = self._con.execute("SELECT value FROM kv WHERE key=?", [key]).fetchone()
                    return row[0] if row else None
                except Exception:
                    return None
            try:
                if self._json_fallback.exists():
                    data = json.loads(self._json_fallback.read_text(encoding="utf-8"))
                    return data.get(key)
            except Exception:
                pass
            return None

    def kv_set(self, key: str, value: str) -> None:
        now = datetime.now().isoformat()
        with self._lock:
            if self._duck_ok and self._con is not None:
                try:
                    self._duck_write(
                        lambda: self._con.execute(  # type: ignore[union-attr]
                            "INSERT INTO kv(key, value, updated_at) VALUES(?,?,?) "
                            "ON CONFLICT(key) DO UPDATE SET value=excluded.value, updated_at=excluded.updated_at",
                            [key, value, now],
                        )
                    )
                    return
                except Exception:
                    pass
            # JSON fallback (atomic)
            try:
                data: Dict[str, Any] = {}
                if self._json_fallback.exists():
                    try:
                        data = json.loads(self._json_fallback.read_text(encoding="utf-8"))
                    except Exception:
                        data = {}
                data[key] = value
                atomic_write_json(self._json_fallback, data)
            except Exception:
                pass

    # -- cost ledger --
    def ledger_append(self, label: str, amount_usd: float, meta: Optional[Dict[str, Any]] = None) -> int:
        now = datetime.now().isoformat()
        with self._lock:
            if self._duck_ok and self._con is not None:
                try:
                    def _write_ledger() -> int:
                        assert self._con is not None
                        row = self._con.execute("SELECT COALESCE(MAX(seq),0) FROM cost_ledger").fetchone()
                        s = int(row[0] or 0) + 1
                        self._con.execute(
                            "INSERT INTO cost_ledger(seq, at, label, amount_usd, meta) VALUES(?,?,?,?,?)",
                            [s, now, label, float(amount_usd), json.dumps(meta or {}, default=str)],
                        )
                        return s

                    return int(self._duck_write(_write_ledger))
                except Exception:
                    pass
            # JSONL fallback
            seq = len(read_jsonl(self.data_root / "cost_ledger.jsonl")) + 1
            append_jsonl(self.data_root / "cost_ledger.jsonl", {"seq": seq, "at": now, "label": label, "amount_usd": amount_usd, "meta": meta or {}})
            return seq

    def ledger_total(self) -> float:
        with self._lock:
            if self._duck_ok and self._con is not None:
                try:
                    row = self._con.execute("SELECT COALESCE(SUM(amount_usd),0) FROM cost_ledger").fetchone()
                    return float(row[0] or 0.0)
                except Exception:
                    pass
            total = 0.0
            for e in read_jsonl(self.data_root / "cost_ledger.jsonl", limit=100000):
                try:
                    total += float(e.get("amount_usd", 0) or 0)
                except Exception:
                    continue
            return total

    # -- briefing cache --
    def briefing_get(self, folder_hash: str, max_age_s: int = 3600) -> Optional[Dict[str, Any]]:
        with self._lock:
            raw: Optional[str] = None
            at: Optional[str] = None
            if self._duck_ok and self._con is not None:
                try:
                    row = self._con.execute("SELECT at, briefing FROM briefing_cache WHERE folder_hash=?", [folder_hash]).fetchone()
                    if row:
                        at, raw = row[0], row[1]
                except Exception:
                    raw = None
            else:
                p = self.data_root / "briefing_cache" / f"{folder_hash}.json"
                if p.exists():
                    try:
                        payload = json.loads(p.read_text(encoding="utf-8"))
                        at, raw = payload.get("at"), json.dumps(payload.get("briefing", {}))
                    except Exception:
                        raw = None
            if not raw:
                return None
            try:
                age = (datetime.now() - datetime.fromisoformat(str(at))).total_seconds() if at else 1e9
                if age > max_age_s:
                    return None
                return json.loads(raw)
            except Exception:
                return None

    def briefing_put(self, folder_hash: str, briefing: Dict[str, Any]) -> None:
        now = datetime.now().isoformat()
        blob = json.dumps(briefing, default=str)
        with self._lock:
            if self._duck_ok and self._con is not None:
                try:
                    self._duck_write(
                        lambda: self._con.execute(  # type: ignore[union-attr]
                            "INSERT INTO briefing_cache(folder_hash, at, briefing) VALUES(?,?,?) "
                            "ON CONFLICT(folder_hash) DO UPDATE SET at=excluded.at, briefing=excluded.briefing",
                            [folder_hash, now, blob],
                        )
                    )
                    return
                except Exception:
                    pass
            p = self.data_root / "briefing_cache" / f"{folder_hash}.json"
            atomic_write_json(p, {"at": now, "briefing": briefing})

    # -- workshop decisions --
    def workshop_save(self, decisions: Dict[str, Dict[str, Any]]) -> None:
        now = datetime.now().isoformat()
        with self._lock:
            if self._duck_ok and self._con is not None:
                try:
                    def _write_workshop() -> None:
                        assert self._con is not None
                        for did, d in decisions.items():
                            self._con.execute(
                                "INSERT INTO workshop_decisions(id, data, updated_at) VALUES(?,?,?) "
                                "ON CONFLICT(id) DO UPDATE SET data=excluded.data, updated_at=excluded.updated_at",
                                [did, json.dumps(d, default=str), now],
                            )

                    self._duck_write(_write_workshop)
                    return
                except Exception:
                    pass
            atomic_write_json(self.data_root / "workshop.json", {"at": now, "decisions": decisions})

    def workshop_load(self) -> Dict[str, Dict[str, Any]]:
        with self._lock:
            if self._duck_ok and self._con is not None:
                try:
                    rows = self._con.execute("SELECT id, data FROM workshop_decisions").fetchall()
                    return {r[0]: json.loads(r[1]) for r in rows}
                except Exception:
                    pass
            p = self.data_root / "workshop.json"
            if p.exists():
                try:
                    return json.loads(p.read_text(encoding="utf-8")).get("decisions", {})
                except Exception:
                    return {}
            return {}

    # -- ontology objects --
    def ontology_save(self, objects: Dict[str, Dict[str, Dict[str, Any]]]) -> None:
        now = datetime.now().isoformat()
        with self._lock:
            if self._duck_ok and self._con is not None:
                try:
                    def _write_ontology() -> None:
                        assert self._con is not None
                        for otype, mp in objects.items():
                            for pk, od in mp.items():
                                self._con.execute(
                                    "INSERT INTO ontology_objects(otype, pk, data, updated_at) VALUES(?,?,?,?) "
                                    "ON CONFLICT(otype, pk) DO UPDATE SET data=excluded.data, updated_at=excluded.updated_at",
                                    [otype, pk, json.dumps(od, default=str), now],
                                )

                    self._duck_write(_write_ontology)
                    return
                except Exception:
                    pass
            atomic_write_json(self.data_root / "ontology_objects.json", {"at": now, "objects": objects})

    def ontology_load(self) -> Dict[str, Dict[str, Dict[str, Any]]]:
        with self._lock:
            if self._duck_ok and self._con is not None:
                try:
                    rows = self._con.execute("SELECT otype, pk, data FROM ontology_objects").fetchall()
                    out: Dict[str, Dict[str, Dict[str, Any]]] = {}
                    for otype, pk, data in rows:
                        out.setdefault(otype, {})[pk] = json.loads(data)
                    if out:
                        return out
                except Exception:
                    pass
            p = self.data_root / "ontology_objects.json"
            if p.exists():
                try:
                    return json.loads(p.read_text(encoding="utf-8")).get("objects", {})
                except Exception:
                    return {}
            return {}

    # -- close history (longitudinal close journal) --
    def close_history_append(
        self,
        shop: str,
        date_str: str,
        chain_hash: str,
        chain_prev: str,
        close_digest: str,
        record: Dict[str, Any],
    ) -> int:
        now = datetime.now().isoformat()
        shop_key = (shop or "our shop").strip()
        with self._lock:
            if self._duck_ok and self._con is not None:
                try:
                    def _write_hist() -> int:
                        assert self._con is not None
                        row = self._con.execute(
                            "SELECT COALESCE(MAX(seq), 0) FROM close_history WHERE shop=?",
                            [shop_key],
                        ).fetchone()
                        s = int(row[0] or 0) + 1
                        self._con.execute(
                            "INSERT INTO close_history(shop, seq, date, chain_hash, chain_prev, close_digest, data, recorded_at) "
                            "VALUES(?,?,?,?,?,?,?,?)",
                            [shop_key, s, date_str, chain_hash, chain_prev, close_digest, json.dumps(record, default=str), now],
                        )
                        return s

                    return int(self._duck_write(_write_hist))
                except Exception:
                    pass
            p = self.data_root / "close_history.json"
            all_hist: Dict[str, List[Dict[str, Any]]] = {}
            if p.exists():
                try:
                    all_hist = json.loads(p.read_text(encoding="utf-8"))
                except Exception:
                    all_hist = {}
            entries = list(all_hist.get(shop_key, []))
            seq = len(entries) + 1
            entries.append({
                "seq": seq,
                "date": date_str,
                "chain_hash": chain_hash,
                "chain_prev": chain_prev,
                "close_digest": close_digest,
                "data": record,
                "recorded_at": now,
            })
            all_hist[shop_key] = entries[-365:]
            atomic_write_json(p, all_hist)
            return seq

    def close_history_list(self, shop: str, limit: int = 30) -> List[Dict[str, Any]]:
        shop_key = (shop or "our shop").strip()
        with self._lock:
            if self._duck_ok and self._con is not None:
                try:
                    rows = self._con.execute(
                        "SELECT seq, date, chain_hash, chain_prev, close_digest, data, recorded_at "
                        "FROM close_history WHERE shop=? ORDER BY seq ASC",
                        [shop_key],
                    ).fetchall()
                    out = [
                        {
                            "seq": int(r[0]),
                            "date": str(r[1]),
                            "chain_hash": str(r[2]),
                            "chain_prev": str(r[3]),
                            "close_digest": str(r[4]),
                            "data": json.loads(r[5]),
                            "recorded_at": str(r[6]),
                        }
                        for r in rows
                    ]
                    return out[-limit:] if limit > 0 else out
                except Exception:
                    pass
            p = self.data_root / "close_history.json"
            if p.exists():
                try:
                    all_hist = json.loads(p.read_text(encoding="utf-8"))
                    entries = list(all_hist.get(shop_key, []))
                    return entries[-limit:] if limit > 0 else entries
                except Exception:
                    return []
            return []

    # -- persistent supplier cost catalog --
    def cost_catalog_upsert(
        self,
        shop: str,
        sku_norm: str,
        product: str,
        unit_cost: float,
        supplier: str = "",
        citation: str = "",
        seen_date: str = "",
    ) -> None:
        now = datetime.now().isoformat()
        shop_key = (shop or "our shop").strip()
        with self._lock:
            if self._duck_ok and self._con is not None:
                try:
                    self._duck_write(
                        lambda: self._con.execute(  # type: ignore[union-attr]
                            "INSERT INTO supplier_cost_catalog(shop, sku_norm, product, unit_cost, supplier, citation, seen_date, updated_at) "
                            "VALUES(?,?,?,?,?,?,?,?) "
                            "ON CONFLICT(shop, sku_norm) DO UPDATE SET "
                            "product=excluded.product, unit_cost=excluded.unit_cost, supplier=excluded.supplier, "
                            "citation=excluded.citation, seen_date=excluded.seen_date, updated_at=excluded.updated_at",
                            [shop_key, sku_norm, product, float(unit_cost), supplier, citation, seen_date, now],
                        )
                    )
                    return
                except Exception:
                    pass
            p = self.data_root / "supplier_cost_catalog.json"
            data: Dict[str, Dict[str, Dict[str, Any]]] = {}
            if p.exists():
                try:
                    data = json.loads(p.read_text(encoding="utf-8"))
                except Exception:
                    data = {}
            data.setdefault(shop_key, {})[sku_norm] = {
                "product": product,
                "unit_cost": round(float(unit_cost), 4),
                "supplier": supplier,
                "citation": citation,
                "seen_date": seen_date,
                "updated_at": now,
            }
            atomic_write_json(p, data)

    def cost_catalog_get(self, shop: str) -> Dict[str, Dict[str, Any]]:
        shop_key = (shop or "our shop").strip()
        with self._lock:
            if self._duck_ok and self._con is not None:
                try:
                    rows = self._con.execute(
                        "SELECT sku_norm, product, unit_cost, supplier, citation, seen_date, updated_at "
                        "FROM supplier_cost_catalog WHERE shop=?",
                        [shop_key],
                    ).fetchall()
                    return {
                        str(r[0]): {
                            "product": str(r[1]),
                            "unit_cost": float(r[2]),
                            "supplier": str(r[3]),
                            "citation": str(r[4]),
                            "seen_date": str(r[5]),
                            "updated_at": str(r[6]),
                        }
                        for r in rows
                    }
                except Exception:
                    pass
            p = self.data_root / "supplier_cost_catalog.json"
            if p.exists():
                try:
                    return dict(json.loads(p.read_text(encoding="utf-8")).get(shop_key, {}))
                except Exception:
                    return {}
            return {}

    # -- lock-free atomic JSON latest-close snapshots --
    def _latest_shop_dir(self, shop: str) -> tuple[str, str, Path]:
        shop_key = (shop or "our shop").strip() or "our shop"
        slug = safe_shop_slug(shop_key)
        base = (self.data_root / "latest").resolve()
        snap_dir = (base / slug).resolve()
        if snap_dir != base and not snap_dir.is_relative_to(base):
            raise ValueError(f"Unsafe shop snapshot path for {shop_key!r}")
        return shop_key, slug, snap_dir

    def save_latest_close(
        self,
        shop: str,
        close: dict[str, Any],
        proof: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """Atomically persist latest close (+ optional proof) as lock-free JSON."""
        shop_key, slug, snap_dir = self._latest_shop_dir(shop or str(close.get("shop") or "our shop"))
        snap_dir.mkdir(parents=True, exist_ok=True)
        close_path = snap_dir / "close.json"
        atomic_write_json(close_path, close)
        proof_path: str | None = None
        if proof is not None:
            p_file = snap_dir / "proof.json"
            atomic_write_json(p_file, proof)
            proof_path = str(p_file)
        kpis = close.get("kpis") or {}
        meta = {
            "shop": shop_key,
            "slug": slug,
            "date": str(close.get("date", "")),
            "headline": str(close.get("headline", "")),
            "updated_at": datetime.now(timezone.utc).isoformat(),
            "has_proof": proof is not None,
            "gmv": kpis.get("gmv"),
            "true_profit": kpis.get("true_profit"),
            "margin_pct": kpis.get("margin_pct"),
            "money_at_risk_usd": kpis.get("money_at_risk_usd"),
            "close_digest": str((proof or close.get("proof") or {}).get("close_digest", "")),
        }
        atomic_write_json(snap_dir / "meta.json", meta)
        return {
            "shop": shop_key,
            "slug": slug,
            "close_path": str(close_path),
            "proof_path": proof_path,
        }

    def load_latest_close(self, shop: str) -> dict[str, Any] | None:
        """Load lock-free latest close + optional proof snapshot for `shop`, or None."""
        _, _, snap_dir = self._latest_shop_dir(shop)
        close_path = snap_dir / "close.json"
        if not close_path.exists():
            return None
        try:
            close_obj = json.loads(close_path.read_text(encoding="utf-8"))
        except Exception:
            return None
        proof_obj: dict[str, Any] | None = None
        proof_path = snap_dir / "proof.json"
        if proof_path.exists():
            try:
                proof_obj = json.loads(proof_path.read_text(encoding="utf-8"))
            except Exception:
                proof_obj = None
        return {"close": close_obj, "proof": proof_obj}

    def _history_shop_names(self) -> list[str]:
        """List distinct shop names recorded in close_history."""
        names: set[str] = set()
        with self._lock:
            if self._duck_ok and self._con is not None:
                try:
                    rows = self._con.execute("SELECT DISTINCT shop FROM close_history").fetchall()
                    for r in rows:
                        if r and r[0]:
                            names.add(str(r[0]))
                except Exception:
                    pass
            p = self.data_root / "close_history.json"
            if p.exists():
                try:
                    all_hist = json.loads(p.read_text(encoding="utf-8"))
                    if isinstance(all_hist, dict):
                        names.update(str(k) for k in all_hist if k)
                except Exception:
                    pass
        return sorted(names)

    def list_latest_shops(self) -> list[dict[str, Any]]:
        """List shops with latest atomic close snapshot and close_history metadata."""
        shops_by_name: dict[str, dict[str, Any]] = {}
        latest_root = self.data_root / "latest"
        if latest_root.exists() and latest_root.is_dir():
            for child in sorted(latest_root.iterdir()):
                if not child.is_dir():
                    continue
                close_file = child / "close.json"
                if not close_file.exists():
                    continue
                meta: dict[str, Any] = {}
                meta_file = child / "meta.json"
                if meta_file.exists():
                    try:
                        meta = json.loads(meta_file.read_text(encoding="utf-8"))
                    except Exception:
                        meta = {}
                if not meta.get("shop"):
                    try:
                        c_data = json.loads(close_file.read_text(encoding="utf-8"))
                        kpis = c_data.get("kpis") or {}
                        meta = {
                            "shop": str(c_data.get("shop") or child.name),
                            "slug": child.name,
                            "date": str(c_data.get("date", "")),
                            "headline": str(c_data.get("headline", "")),
                            "gmv": kpis.get("gmv"),
                            "true_profit": kpis.get("true_profit"),
                            "margin_pct": kpis.get("margin_pct"),
                            "money_at_risk_usd": kpis.get("money_at_risk_usd"),
                            "close_digest": str((c_data.get("proof") or {}).get("close_digest", "")),
                        }
                    except Exception:
                        continue
                shop_name = str(meta.get("shop") or child.name).strip()
                proof_file = child / "proof.json"
                shops_by_name[shop_name] = {
                    "shop": shop_name,
                    "slug": str(meta.get("slug") or child.name),
                    "has_latest": True,
                    "close_path": str(close_file),
                    "proof_path": str(proof_file) if proof_file.exists() else None,
                    "date": str(meta.get("date", "")),
                    "updated_at": meta.get("updated_at"),
                    "headline": str(meta.get("headline", "")),
                    "gmv": meta.get("gmv"),
                    "true_profit": meta.get("true_profit"),
                    "margin_pct": meta.get("margin_pct"),
                    "money_at_risk_usd": meta.get("money_at_risk_usd"),
                    "close_digest": str(meta.get("close_digest", "")),
                }

        for shop_name in self._history_shop_names():
            if shop_name not in shops_by_name:
                shops_by_name[shop_name] = {
                    "shop": shop_name,
                    "slug": safe_shop_slug(shop_name),
                    "has_latest": False,
                    "close_path": None,
                    "proof_path": None,
                    "date": "",
                    "updated_at": None,
                    "headline": "",
                    "gmv": None,
                    "true_profit": None,
                    "margin_pct": None,
                    "money_at_risk_usd": None,
                    "close_digest": "",
                }

        out: list[dict[str, Any]] = []
        for shop_name in sorted(shops_by_name, key=lambda s: s.lower()):
            entry = dict(shops_by_name[shop_name])
            hist = self.close_history_list(shop_name, limit=0)
            latest_h = hist[-1] if hist else None
            entry["close_history"] = {
                "count": len(hist),
                "latest_seq": int(latest_h["seq"]) if latest_h else 0,
                "latest_date": str(latest_h.get("date", "")) if latest_h else "",
                "latest_chain_hash": str(latest_h.get("chain_hash", "")) if latest_h else "",
                "latest_recorded_at": str(latest_h.get("recorded_at", "")) if latest_h else "",
            }
            if not entry["date"] and latest_h:
                entry["date"] = str(latest_h.get("date", ""))
            out.append(entry)
        return out

    def close(self) -> None:
        with self._lock:
            try:
                if self._con is not None:
                    self._con.close()
            except Exception:
                pass
            self._con = None


_global_store: Optional[LocalStore] = None
_global_lock = threading.RLock()


def get_store(data_root: Optional[str | Path] = None) -> LocalStore:
    """Process-wide singleton LocalStore."""
    global _global_store
    with _global_lock:
        if _global_store is None:
            _global_store = LocalStore(data_root=data_root)
        return _global_store


__all__ = [
    "LocalStore", "get_store", "get_data_root", "get_duckdb_path", "get_audit_path",
    "get_inbox_root", "atomic_write_bytes", "atomic_write_text", "atomic_write_json",
    "append_jsonl", "read_jsonl", "stable_id", "safe_shop_slug", "folder_fingerprint",
]
