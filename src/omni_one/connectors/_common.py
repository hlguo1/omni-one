"""Shared deterministic helpers for connectors (free, stdlib only, no network/LLM)."""
from __future__ import annotations

import contextlib
import csv
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

# --- reuse seller_parse helpers with fallback ---
try:
    from omni_one.packs.seller_parse import _money_last as _sp_money_last  # type: ignore
    from omni_one.packs.seller_parse import _norm_header as _sp_norm_header  # type: ignore
    from omni_one.packs.seller_parse import _norm_product as _sp_norm_product  # type: ignore
    from omni_one.packs.seller_parse import detect_currency as _sp_detect  # type: ignore
except Exception:
    try:
        from ..packs.seller_parse import _money_last as _sp_money_last  # type: ignore
        from ..packs.seller_parse import _norm_header as _sp_norm_header  # type: ignore
        from ..packs.seller_parse import _norm_product as _sp_norm_product  # type: ignore
        from ..packs.seller_parse import detect_currency as _sp_detect  # type: ignore
    except Exception:
        _sp_money_last = None  # type: ignore
        _sp_norm_header = None  # type: ignore
        _sp_norm_product = None  # type: ignore
        _sp_detect = None  # type: ignore


def _fallback_money_last(s: str):
    if not s:
        return None
    text = str(s)
    text = re.sub(r"\b\d{4}[-/]\d{1,2}[-/]\d{1,2}\b", " ", text)
    text = re.sub(r"\b\d{1,2}[-/]\d{1,2}[-/]\d{2,4}\b", " ", text)
    t = text.replace(",", "")
    for sym in ("£", "€", "¥", "$"):
        t = t.replace(sym, " ")
    vals = []
    for m in re.finditer(r"(\d+(?:\.\d{1,2})?)", t):
        try:
            vals.append(float(m.group(1)))
        except Exception:
            continue
    return vals[-1] if vals else None


def _fallback_norm_header(h: str) -> str:
    return h.strip().lower().replace(" ", "_")


def _fallback_norm_product(s: str) -> str:
    s = (s or "").lower().strip()
    s = re.sub(r"[^a-z0-9]+", " ", s)
    s = re.sub(r"\s+", " ", s).strip()
    return s


def money_last(s: Any) -> Any:
    try:
        if _sp_money_last is not None:
            return _sp_money_last(str(s) if s is not None else "")
        return _fallback_money_last(str(s) if s is not None else "")
    except Exception:
        return _fallback_money_last(str(s) if s is not None else "")


def norm_header(h: str) -> str:
    try:
        if _sp_norm_header is not None:
            return _sp_norm_header(h)
        return _fallback_norm_header(h)
    except Exception:
        return _fallback_norm_header(h)


def norm_product(s: str) -> str:
    try:
        if _sp_norm_product is not None:
            return _sp_norm_product(s)
        return _fallback_norm_product(s)
    except Exception:
        return _fallback_norm_product(s)


DEFAULT_TS = datetime(2024, 1, 1, 0, 0, 0)

_REFUND_TOKENS = ("refund", "return", "cancel", "void", "revers", "disput", "chargeback", "failed")


def detect_currency_code(*texts: Any) -> str:
    """Detect USD/EUR/GBP via symbols/codes. Priority GBP>EUR>USD."""
    joined = " ".join(str(t or "") for t in texts)
    if "£" in joined or re.search(r"\bGBP\b", joined, re.I):
        return "GBP"
    if "€" in joined or re.search(r"\bEUR\b", joined, re.I):
        return "EUR"
    # $ or USD or default
    return "USD"


def parse_money_abs(s: Any) -> float:
    """Parse money absolute value; returns 0.0 if unparseable."""
    if s is None:
        return 0.0
    try:
        v = money_last(str(s))
        if v is None:
            return 0.0
        return abs(float(v))
    except Exception:
        return 0.0


def is_negative_amount_raw(s: Any) -> bool:
    if s is None:
        return False
    t = str(s).strip()
    if not t:
        return False
    if t.startswith("-") or t.startswith("−"):
        return bool(re.search(r"\d", t))
    if t.startswith("(") and t.endswith(")"):
        return bool(re.search(r"\d", t))
    # accounting: "-$20.00", "$-20.00", "USD -20.00", "-€20.00"
    if re.search(r"\(\s*[£€¥$]?\s*[\d,]+(?:\.\d+)?\s*\)", t):
        return True
    return bool(re.match(r"^(?:[A-Z]{3}\s*)?[£€¥$]?\s*[-−]\s*[£€¥$]?\s*[\d,]", t, re.I))


def parse_money_signed(s: Any) -> float:
    """Parse signed money amount; returns 0.0 if blank or unparseable."""
    if s is None or isinstance(s, bool):
        return 0.0
    if isinstance(s, (int, float)):
        val = float(s)
        return 0.0 if val == 0.0 else round(val, 2)
    abs_val = parse_money_abs(s)
    if abs_val == 0.0:
        return 0.0
    return round(-abs_val if is_negative_amount_raw(s) else abs_val, 2)


def parse_qty(s: Any, default: int = 1) -> int:
    if s is None or str(s).strip() == "":
        return default
    t = str(s).strip()
    # handle "(2)" accounting negative
    neg = False
    if t.startswith("(") and t.endswith(")"):
        neg = True
        t = t[1:-1]
    m = re.search(r"-?\d+", t)
    if not m:
        return default
    try:
        v = int(m.group(0))
        if neg:
            v = -abs(v)
        if v == 0:
            return default
        return v
    except Exception:
        return default


_TZ_ABBR_RE = re.compile(r"\s+(?:UTC|GMT|PDT|PST|EDT|EST|CDT|CST|MDT|MST|BST|CET|CEST|IST|JST|AEST|AEDT)$", re.I)
_TZ_OFFSET_RE = re.compile(r"\s*[+-]\d{2}:?\d{2}$")


def parse_date(s: Any) -> datetime:
    """Deterministic date parse: ISO, MM/DD/YYYY, DD/MM/YYYY, Month DD YYYY (+TZ), epoch, epoch-ms."""
    if s is None:
        return DEFAULT_TS
    t = str(s).strip()
    if not t:
        return DEFAULT_TS
    # epoch: pure digits (optionally with decimal / spaces)
    t_nospace = t.replace(" ", "").replace(",", "")
    # epoch-ms (13 digits) or epoch seconds (10 digits); also handle float
    if re.fullmatch(r"\d{10}(\.\d+)?", t_nospace):
        try:
            return datetime.fromtimestamp(float(t_nospace), tz=timezone.utc).replace(tzinfo=None)
        except Exception:
            pass
    if re.fullmatch(r"\d{13}(\.\d+)?", t_nospace):
        try:
            return datetime.fromtimestamp(float(t_nospace) / 1000.0, tz=timezone.utc).replace(tzinfo=None)
        except Exception:
            pass
    # also handle 9-13 digit ints generically: >=1e12 -> ms else seconds
    if re.fullmatch(r"\d{9,13}", t_nospace):
        try:
            v = int(t_nospace)
            if v >= 100000000000:  # 12+ digits -> ms
                return datetime.fromtimestamp(v / 1000.0, tz=timezone.utc).replace(tzinfo=None)
            return datetime.fromtimestamp(float(v), tz=timezone.utc).replace(tzinfo=None)
        except Exception:
            pass
    # strip trailing Z / timezone abbreviation / numeric offset for uniform wall-clock naive datetime
    t_clean = _TZ_ABBR_RE.sub("", t).strip()
    t_clean = _TZ_OFFSET_RE.sub("", t_clean).strip()
    t_iso = t_clean.replace("Z", "").strip()
    # try ISO & standard numeric formats
    iso_fmts = (
        "%Y-%m-%dT%H:%M:%S", "%Y-%m-%d %H:%M:%S", "%Y-%m-%dT%H:%M",
        "%Y-%m-%d %H:%M", "%Y-%m-%d", "%Y/%m/%d",
        "%Y-%m-%dT%H:%M:%S.%f", "%Y-%m-%d %H:%M:%S.%f",
        "%Y/%m/%d %H:%M:%S", "%Y/%m/%d %H:%M",
        "%m/%d/%Y %H:%M:%S", "%m/%d/%Y %H:%M",
        "%d/%m/%Y %H:%M:%S", "%d/%m/%Y %H:%M",
        "%m-%d-%Y", "%d-%m-%Y", "%Y.%m.%d", "%d.%m.%Y",
    )
    for fmt in iso_fmts:
        try:
            return datetime.strptime(t_iso, fmt)
        except Exception:
            try:
                return datetime.strptime(t_iso[: len("2024-09-10 12:00:00") + 4], fmt)
            except Exception:
                continue
    # month-name formats (Amazon Date Range "Sep 10, 2024 12:34:56 PM PDT", Etsy "Sep 10, 2024", etc.)
    month_fmts = (
        "%b %d, %Y %I:%M:%S %p",
        "%B %d, %Y %I:%M:%S %p",
        "%b %d, %Y %I:%M %p",
        "%B %d, %Y %I:%M %p",
        "%b %d, %Y %H:%M:%S",
        "%B %d, %Y %H:%M:%S",
        "%b %d, %Y %H:%M",
        "%b %d, %Y",
        "%B %d, %Y",
        "%d %b %Y %H:%M:%S",
        "%d %b %Y %I:%M:%S %p",
        "%d %b %Y",
    )
    for fmt in month_fmts:
        try:
            return datetime.strptime(t_clean, fmt)
        except Exception:
            continue
    # slash dates with heuristic MM/DD vs DD/MM
    m = re.match(r"^(\d{1,2})[/\-.](\d{1,2})[/\-.](\d{2,4})(?:\s+(\d{1,2}):(\d{2})(?::(\d{2}))?)?$", t_clean)
    if m:
        try:
            a, b = int(m.group(1)), int(m.group(2))
            c = m.group(3)
            year = int(c) if len(c) == 4 else (2000 + int(c) if int(c) < 70 else 1900 + int(c))
            # heuristic: a>12 -> DD/MM, b>12 -> MM/DD, else MM/DD (US default)
            if a > 12 and b <= 12:
                day, month = a, b
            elif b > 12 and a <= 12:
                month, day = a, b
            elif a > 12 and b > 12:
                return DEFAULT_TS
            else:
                month, day = a, b
            hh = int(m.group(4)) if m.group(4) else 0
            mm = int(m.group(5)) if m.group(5) else 0
            ss = int(m.group(6)) if m.group(6) else 0
            return datetime(year, month, day, hh, mm, ss)
        except Exception:
            pass
    # try fromisoformat last
    try:
        dt = datetime.fromisoformat(t.replace("Z", "+00:00"))
        return dt.replace(tzinfo=None)
    except Exception:
        pass
    return DEFAULT_TS


def header_priority_map(fieldnames: list[str], aliases: dict[str, str]) -> dict[str, int]:
    """Return deterministic priority rank per raw column (smaller rank wins)."""
    alias_prio: dict[str, int] = {}
    target_vals = set(aliases.values())
    for pos, k in enumerate(aliases.keys()):
        kl = k.strip().lower()
        rank = pos * 10
        alias_prio.setdefault(kl, rank)
        alias_prio.setdefault(kl.replace(" ", "_"), rank)
        alias_prio.setdefault(kl.replace("_", " "), rank)
    for pos, (k, v) in enumerate(aliases.items()):
        with contextlib.suppress(Exception):
            nh = norm_header(k)
            if nh and nh not in alias_prio and nh not in target_vals and (nh not in KNOWN_CANONICAL or v == nh):
                alias_prio[nh] = 50_000 + pos

    out: dict[str, int] = {}
    for col_idx, raw in enumerate(fieldnames or []):
        if raw is None:
            continue
        key = str(raw)
        low = key.strip().lower()
        if low in alias_prio:
            out[key] = alias_prio[low]
            continue
        us = low.replace(" ", "_")
        if us in alias_prio:
            out[key] = alias_prio[us]
            continue
        sp = low.replace("_", " ")
        if sp in alias_prio:
            out[key] = alias_prio[sp]
            continue
        try:
            nh = norm_header(key)
            out[key] = alias_prio.get(nh, 100_000 + col_idx)
        except Exception:
            out[key] = 100_000 + col_idx
    return out


def canon_row_by_priority(
    row: dict[str, Any],
    fmap: dict[str, str],
    aliases: dict[str, str],
    prio_map: dict[str, int] | None = None,
) -> dict[str, str]:
    """Canonicalize a row deterministically by alias priority instead of column order."""
    if prio_map is None:
        prio_map = header_priority_map(list(row.keys()), aliases)
    norm: dict[str, str] = {}
    best_prio: dict[str, int] = {}
    for col_idx, (raw, val) in enumerate(row.items()):
        if raw is None:
            continue
        key = str(raw)
        canon = fmap.get(key, norm_header(key))
        s = "" if val is None else str(val).strip()
        p = prio_map.get(key, 100_000 + col_idx)
        if not s:
            norm.setdefault(canon, "")
            continue
        cur_p = best_prio.get(canon)
        if cur_p is None or p < cur_p:
            norm[canon] = s
            best_prio[canon] = p
    return norm


def canonicalize_headers(fieldnames: list[str], aliases: dict[str, str]) -> dict[str, str]:
    """Map raw header -> canonical. Aliases keys matched case-insensitively + normalized."""
    # build normalized alias lookup; exact keys take precedence over norm_header
    alias_norm: dict[str, str] = {}
    target_vals = set(aliases.values())
    for k, v in aliases.items():
        kl = k.strip().lower()
        alias_norm[kl] = v
        alias_norm[kl.replace(" ", "_")] = v
        alias_norm[kl.replace("_", " ")] = v
    for k, v in aliases.items():
        with contextlib.suppress(Exception):
            nh = norm_header(k)
            if nh and nh not in alias_norm and nh not in target_vals and (nh not in KNOWN_CANONICAL or v == nh):
                alias_norm[nh] = v
    out: dict[str, str] = {}
    for raw in fieldnames or []:
        if raw is None:
            continue
        key = str(raw)
        low = key.strip().lower()
        if low in alias_norm:
            out[key] = alias_norm[low]
            continue
        us = low.replace(" ", "_")
        if us in alias_norm:
            out[key] = alias_norm[us]
            continue
        sp = low.replace("_", " ")
        if sp in alias_norm:
            out[key] = alias_norm[sp]
            continue
        try:
            nh = norm_header(key)
            if nh in alias_norm:
                out[key] = alias_norm[nh]
                continue
            out[key] = nh
        except Exception:
            out[key] = low.replace(" ", "_")
    return out


KNOWN_CANONICAL = {
    "order_id", "date", "product", "qty", "gmv", "gmv_unit", "fees", "shipping",
    "customer", "status", "type", "currency", "amount", "total", "price",
    "net", "gross", "item", "sku",
}


def has_known_fields(field_map: dict[str, str]) -> bool:
    vals = set(field_map.values())
    # direct canonical
    if vals & KNOWN_CANONICAL:
        return True
    # seller_parse norm_header already maps to order_id/date/qty/gmv/fees/shipping/product/customer/status
    return bool(vals & {"order_id", "date", "qty", "gmv", "fees", "shipping", "product", "customer", "status"})


def is_refund(
    type_raw: str,
    status_raw: str,
    qty_raw: Any,
    gmv_raw: Any,
    qty_parsed: int,
    *,
    treat_negative_gmv_as_refund: bool = True,
) -> bool:
    tl = (type_raw or "").lower()
    sl = (status_raw or "").lower()
    for tok in _REFUND_TOKENS:
        if tok in tl or tok in sl:
            return True
    if qty_parsed < 0:
        return True
    if is_negative_amount_raw(qty_raw):
        return True
    return bool(treat_negative_gmv_as_refund and is_negative_amount_raw(gmv_raw))


_PREAMBLE_HEADER_TOKENS = {
    "date/time", "date time", "settlement id", "order id", "transaction id",
    "balance_transaction_id", "reporting_category", "sale date",
    "financial status", "created_utc", "available_on_utc", "sku",
}


def _sniff_csv_delimiter(sample_lines: list[str], forced: str | None = None) -> str:
    if forced:
        return forced
    sample = "\n".join(sample_lines[:20])
    try:
        dialect = csv.Sniffer().sniff(sample, delimiters=",;\t|")
        return dialect.delimiter
    except Exception:
        candidates = [",", ";", "\t", "|"]
        best = ","
        best_n = 0
        for d in candidates:
            n = sum(ln.count(d) for ln in sample_lines[:20])
            if n > best_n:
                best_n = n
                best = d
        return best


def read_csv_rows_with_lines(path: Any) -> tuple[list[str], list[tuple[int, dict[str, Any]]]]:
    """Read CSV preserving 1-indexed physical starting line numbers for every record."""
    p = Path(str(path))
    raw = p.read_bytes()
    try:
        text = raw.decode("utf-8-sig")
    except Exception:
        text = raw.decode("utf-8", errors="ignore")
    if not text.strip():
        return [], []

    all_lines = text.splitlines()
    ne_indices = [idx for idx, ln in enumerate(all_lines) if ln.strip()]
    if not ne_indices:
        return [], []

    forced_delim: str | None = None
    first_text = all_lines[ne_indices[0]].strip()
    if len(first_text) == 5 and first_text.lower().startswith("sep=") and first_text[4] in ",;\t|":
        forced_delim = first_text[4]
        ne_indices = ne_indices[1:]
        if not ne_indices:
            return [], []

    ne_sample_lines = [all_lines[i] for i in ne_indices[:25]]
    delimiter = _sniff_csv_delimiter(ne_sample_lines, forced=forced_delim)

    header_line_idx = ne_indices[0]
    try:
        first_cols = next(csv.reader([all_lines[header_line_idx]], delimiter=delimiter), [])
    except Exception:
        first_cols = []

    if len(first_cols) < 4 and len(ne_indices) > 1:
        for pos in range(1, min(len(ne_indices), 25)):
            cand_line = all_lines[ne_indices[pos]]
            cand_delim = _sniff_csv_delimiter([all_lines[i] for i in ne_indices[pos : pos + 10]], forced=forced_delim)
            try:
                cand_cols = next(csv.reader([cand_line], delimiter=cand_delim), [])
            except Exception:
                cand_cols = []
            if len(cand_cols) >= 5:
                norm_cells = {str(c).strip().lower() for c in cand_cols}
                hint_hits = len(norm_cells & _PREAMBLE_HEADER_TOKENS)
                same_width_next = False
                if pos + 1 < len(ne_indices):
                    try:
                        next_cols = next(csv.reader([all_lines[ne_indices[pos + 1]]], delimiter=cand_delim), [])
                        same_width_next = len(next_cols) == len(cand_cols)
                    except Exception:
                        same_width_next = False
                if hint_hits >= 2 or same_width_next:
                    header_line_idx = ne_indices[pos]
                    delimiter = cand_delim
                    break

    try:
        # Keep line endings so csv.reader handles embedded newlines and reports exact line_num offsets
        body_iter = (ln + "\n" for ln in all_lines[header_line_idx:])
        reader = csv.reader(body_iter, delimiter=delimiter)
        raw_header = next(reader, None)
        if not raw_header:
            return [], []
        fns = [str(fn).lstrip("\ufeff").strip() for fn in raw_header]
        max_line = max(len(all_lines), 1)
        prev_line_num = reader.line_num
        out_rows: list[tuple[int, dict[str, Any]]] = []
        while True:
            phys_line = min(header_line_idx + prev_line_num + 1, max_line)
            try:
                rec = next(reader)
            except StopIteration:
                break
            prev_line_num = reader.line_num
            if not rec or not any(str(c or "").strip() for c in rec):
                continue
            nd: dict[str, Any] = {}
            for col_i, fn in enumerate(fns):
                nd[fn] = rec[col_i] if col_i < len(rec) else None
            if not any(str(v or "").strip() for v in nd.values()):
                continue
            out_rows.append((phys_line, nd))
        return fns, out_rows
    except Exception:
        return [], []


def read_csv_rows(path: Any) -> tuple[list[str], list[dict[str, Any]]]:
    """Read CSV with BOM strip, preamble skip, and delimiter sniff (, ; tab pipe). Never raises for bad content."""
    fns, line_rows = read_csv_rows_with_lines(path)
    return fns, [r for _, r in line_rows]


def build_event(
    channel: str,
    source_file: str,
    line: int,
    ts: datetime,
    order_id: str,
    product: str,
    qty: int,
    gmv: float,
    fees: float,
    shipping: float,
    customer: str,
    status: str,
    signal: str,
    currency: str,
    *,
    fees_estimated: bool = False,
    is_completed_sale: bool | None = None,
    sku: str = "",
    extra_meta: dict[str, Any] | None = None,
) -> dict[str, Any]:
    net = round(gmv - fees - shipping, 2)
    oid = order_id or f"line{line}"
    completed = bool(is_completed_sale) if is_completed_sale is not None else (signal in ("order", "order_gmv") and qty > 0)
    meta: dict[str, Any] = {
        "source_file": source_file,
        "line": line,
        "signal": signal,
        "product": product,
        "qty": qty,
        "gmv": gmv,
        "fees": fees,
        "shipping": shipping,
        "net": net,
        "customer": customer,
        "status": status,
        "citation": f"[{source_file}:{line}] {product} qty{qty} gmv${gmv} fees${fees} net${net:.2f}",
        "currency": currency,
        "channel": channel,
        "order_id": oid,
        "fees_estimated": bool(fees_estimated),
        "is_completed_sale": completed,
    }
    if sku:
        meta["sku"] = sku
    if extra_meta:
        for k, v in extra_meta.items():
            if k not in meta:
                meta[k] = v
    return {
        "timestamp": ts,
        "source": "orders",
        "entity_id": f"order:{channel}:{oid}:{line}",
        "value": gmv,
        "metadata": meta,
    }
