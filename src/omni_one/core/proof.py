"""
Verifiable Close Protocol (VCP v1) — Proof-Carrying Deterministic Financial Close.
==================================================================================
Zero-dependency, offline, $0 cryptographic integrity layer for Omni-One closes.

Why this exists:
  AI-generated financial summaries suffer from the trust gap: accountants,
  lenders, and founders cannot tell whether a profit number was hallucinated,
  manually altered, or faithfully computed from unaltered raw exports.

What VCP guarantees mathematically (pure SHA-256, RFC-6962 domain separation):
  1. inputs_root    — Merkle root over every raw source file (path, bytes, sha256)
  2. evidence_root  — Merkle root over every extracted [file:line] claim & KPI
  3. close_digest   — Canonical SHA-256 over the deterministic accounting payload
  4. chain_hash     — Hash-chained link to the shop's prior close (GENESIS on day 1)
  5. Selective Disclosure — O(log N) Merkle inclusion proofs so a seller can prove
     a single KPI (e.g. true_profit or GMV) against evidence_root without exposing
     customer names, DMs, or supplier margins.

Independent verification:
  verify_close_bundle(close_dir, source_folder=..., expected_prev_chain=..., recompute=...)
  detects tampered close.json numbers, modified source CSVs, broken [file:line]
  citations, or deleted/altered historical chain links.
"""
from __future__ import annotations

import hashlib
import json
import math
import re
from pathlib import Path
from typing import Any

VCP_VERSION = "vcp-1.0"
GENESIS_CHAIN = "GENESIS"

_LEAF_PREFIX = b"\x00"
_NODE_PREFIX = b"\x01"
_EMPTY_ROOT = hashlib.sha256(b"OMNI-ONE:VCP:EMPTY").hexdigest()
_CITATION_FILE_LINE_RE = re.compile(r"\[([^\[\]:]+):(\d+)\]")


def _jcs_float_to_str(value: float) -> str:
    """Format finite IEEE-754 double per RFC 8785 §3.2.2.3 / ECMAScript Number::toString."""
    if not math.isfinite(value):
        raise ValueError(f"RFC 8785 JCS forbids non-finite float: {value!r}")
    if value == 0.0:
        return "0"
    sign = "-" if value < 0.0 else ""
    abs_val = -value if value < 0.0 else value
    rep = repr(abs_val)
    if "e" in rep or "E" in rep:
        mant, exp_s = rep.lower().split("e", 1)
        exp = int(exp_s)
    else:
        mant = rep
        exp = 0
    if "." in mant:
        dot = mant.index(".")
        frac_len = len(mant) - dot - 1
        mant_digits = mant[:dot] + mant[dot + 1:]
    else:
        frac_len = 0
        mant_digits = mant
    exp_total = exp - frac_len
    stripped = mant_digits.lstrip("0")
    if not stripped:
        return "0"
    digits = stripped.rstrip("0")
    trailing = len(stripped) - len(digits)
    exp_total += trailing
    k = len(digits)
    n = exp_total + k  # value = 0.<digits> * 10^n

    if k <= n <= 21:
        core = digits + ("0" * (n - k))
    elif 0 < n <= 21:
        core = f"{digits[:n]}.{digits[n:]}"
    elif -6 < n <= 0:
        core = f"0.{'0' * (-n)}{digits}"
    else:
        exp_out = n - 1
        exp_sign = "+" if exp_out >= 0 else ""
        core = f"{digits}e{exp_sign}{exp_out}" if k == 1 else f"{digits[0]}.{digits[1:]}e{exp_sign}{exp_out}"
    return f"{sign}{core}"


def _serialize_jcs(obj: Any) -> str:
    """Serialize Python value into RFC 8785 JCS canonical JSON string."""
    if obj is None:
        return "null"
    if isinstance(obj, bool):
        return "true" if obj else "false"
    if isinstance(obj, int):
        return str(obj)
    if isinstance(obj, float):
        return _jcs_float_to_str(obj)
    if isinstance(obj, str):
        return json.dumps(obj, ensure_ascii=False)
    if isinstance(obj, dict):
        items = sorted(((str(k), v) for k, v in obj.items()), key=lambda kv: kv[0].encode("utf-16-be"))
        parts = [f"{json.dumps(k, ensure_ascii=False)}:{_serialize_jcs(v)}" for k, v in items]
        return "{" + ",".join(parts) + "}"
    if isinstance(obj, (list, tuple)):
        return "[" + ",".join(_serialize_jcs(v) for v in obj) + "]"
    return json.dumps(str(obj), ensure_ascii=False)


def canonical_json(obj: Any) -> str:
    """Canonical deterministic JSON string compliant with RFC 8785 (JCS)."""
    return _serialize_jcs(obj)


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def hash_leaf(data: bytes | str) -> str:
    """Domain-separated Merkle leaf hash: SHA-256(0x00 || payload)."""
    raw = data.encode("utf-8") if isinstance(data, str) else data
    return hashlib.sha256(_LEAF_PREFIX + raw).hexdigest()


def hash_node(left_hex: str, right_hex: str) -> str:
    """Domain-separated Merkle internal node hash: SHA-256(0x01 || left || right)."""
    return hashlib.sha256(
        _NODE_PREFIX + bytes.fromhex(left_hex) + bytes.fromhex(right_hex)
    ).hexdigest()


def merkle_root(leaf_hashes: list[str]) -> str:
    """Compute binary Merkle root per RFC 6962 §2.1 (largest power-of-two split k < n)."""
    n = len(leaf_hashes)
    if n == 0:
        return _EMPTY_ROOT
    if n == 1:
        return leaf_hashes[0]
    k = 1 << ((n - 1).bit_length() - 1)
    return hash_node(merkle_root(leaf_hashes[:k]), merkle_root(leaf_hashes[k:]))


def merkle_proof(leaf_hashes: list[str], index: int) -> list[dict[str, str]]:
    """Build O(log N) bottom-up Merkle inclusion proof path per RFC 6962 §2.1."""
    n = len(leaf_hashes)
    if not leaf_hashes or index < 0 or index >= n:
        raise IndexError(f"leaf index {index} out of range (n={n})")
    if n == 1:
        return []
    k = 1 << ((n - 1).bit_length() - 1)
    if index < k:
        path = merkle_proof(leaf_hashes[:k], index)
        path.append({"side": "right", "hash": merkle_root(leaf_hashes[k:])})
        return path
    path = merkle_proof(leaf_hashes[k:], index - k)
    path.append({"side": "left", "hash": merkle_root(leaf_hashes[:k])})
    return path


def verify_merkle_proof(leaf_hash: str, path: list[dict[str, str]], expected_root: str) -> bool:
    """Verify a Merkle inclusion proof against `expected_root`."""
    try:
        cur = str(leaf_hash)
        for step in path:
            side = step.get("side")
            sib = str(step.get("hash", ""))
            if side == "right":
                cur = hash_node(cur, sib)
            elif side == "left":
                cur = hash_node(sib, cur)
            else:
                return False
        return cur == expected_root
    except Exception:
        return False


def build_input_manifest(folder: str | Path) -> list[dict[str, Any]]:
    """Hash every source file in `folder` in deterministic sorted POSIX order."""
    root = Path(folder)
    if not root.exists() or not root.is_dir():
        return []
    entries: list[dict[str, Any]] = []
    for p in sorted(root.rglob("*"), key=lambda x: x.relative_to(root).as_posix()):
        if not p.is_file():
            continue
        rel = p.relative_to(root).as_posix()
        if any(part.startswith(".") for part in Path(rel).parts):
            continue
        try:
            raw = p.read_bytes()
        except OSError:
            continue
        # Line count for text-like files; 0 for binary images
        if p.suffix.lower() in {".jpg", ".jpeg", ".png", ".webp", ".heic", ".pdf", ".zip"}:
            line_count = 0
        else:
            line_count = len(raw.splitlines())
        entries.append({
            "path": rel,
            "bytes": len(raw),
            "sha256": sha256_bytes(raw),
            "lines": line_count,
        })
    return entries


def close_accounting_payload(close: dict[str, Any]) -> dict[str, Any]:
    """Extract canonical deterministic accounting body of a close bundle.

    Excludes volatile metadata (wall-clock date/generated_at, embedded proof,
    ingest_report paths, memory history) so re-running the same inputs yields
    an identical `close_digest`.
    """
    payload: dict[str, Any] = {
        "shop": close.get("shop", ""),
        "locale": close.get("locale", "en"),
        "headline": close.get("headline", ""),
        "kpis": close.get("kpis", {}),
        "do_today": close.get("do_today", []),
        "reorder_sheet": close.get("reorder_sheet", []),
        "reply_queue": close.get("reply_queue", []),
        "money_leaks": close.get("money_leaks", []),
        "listing_fixes": close.get("listing_fixes", []),
        "po_draft": close.get("po_draft", ""),
    }
    if "sku_pnl" in close:
        payload["sku_pnl"] = close["sku_pnl"]
    if "payout_reconciliation" in close:
        payload["payout_reconciliation"] = close["payout_reconciliation"]
    if "health_score" in close:
        payload["health_score"] = close["health_score"]
    return payload


def compute_close_digest(close: dict[str, Any]) -> str:
    """Canonical SHA-256 digest of a close bundle's deterministic accounting state."""
    return sha256_text(canonical_json(close_accounting_payload(close)))


def _parse_citation_ref(citation: str) -> tuple[str, int | None]:
    """Extract (filename, line_no) from a '[file.csv:12] ...' citation string."""
    m = _CITATION_FILE_LINE_RE.search(str(citation or ""))
    if not m:
        return "", None
    try:
        return m.group(1).strip(), int(m.group(2))
    except ValueError:
        return m.group(1).strip(), None


def extract_evidence_claims(
    close: dict[str, Any],
    events: list[dict[str, Any]] | None = None,
    *,
    max_events: int | None = None,
) -> list[dict[str, Any]]:
    """Build deterministic ordered list of verifiable claims from close + events."""
    claims: list[dict[str, Any]] = []

    kpis = close.get("kpis") or {}
    for k in sorted(kpis.keys()):
        claims.append({
            "claim_id": f"kpi:{k}",
            "kind": "kpi",
            "metric": k,
            "value": kpis[k],
            "citation": "[close:kpis]",
            "source_file": "",
            "line": None,
        })

    for i, row in enumerate(close.get("reorder_sheet") or []):
        cite = str(row.get("citation", ""))
        sf, ln = _parse_citation_ref(cite)
        claims.append({
            "claim_id": f"reorder:{i}",
            "kind": "reorder",
            "metric": str(row.get("product", "")),
            "value": {
                "on_hand": row.get("on_hand"),
                "sold_7d": row.get("sold_7d"),
                "days_left": row.get("days_left"),
                "reorder_qty": row.get("reorder_qty"),
                "urgency": row.get("urgency"),
            },
            "citation": cite,
            "source_file": sf,
            "line": ln,
        })

    for i, q in enumerate(close.get("reply_queue") or []):
        cite = str(q.get("citation", ""))
        sf, ln = _parse_citation_ref(cite)
        claims.append({
            "claim_id": f"reply:{i}",
            "kind": "reply",
            "metric": str(q.get("channel", "")),
            "value": {"priority": q.get("priority"), "customer": q.get("customer")},
            "citation": cite,
            "source_file": sf,
            "line": ln,
        })

    for i, lk in enumerate(close.get("money_leaks") or []):
        cite = str(lk.get("evidence", ""))
        sf, ln = _parse_citation_ref(cite)
        claims.append({
            "claim_id": f"leak:{i}",
            "kind": "leak",
            "metric": str(lk.get("leak", "")),
            "value": {"amount_usd": lk.get("amount_usd"), "note": lk.get("note")},
            "citation": cite,
            "source_file": sf,
            "line": ln,
        })

    for i, sku in enumerate(close.get("sku_pnl") or []):
        cite = str(sku.get("citation", ""))
        sf, ln = _parse_citation_ref(cite)
        claims.append({
            "claim_id": f"sku:{i}:{sku.get('sku_norm', sku.get('product', i))}",
            "kind": "sku_pnl",
            "metric": str(sku.get("product", "")),
            "value": {
                "units_sold": sku.get("units_sold"),
                "gmv": sku.get("gmv"),
                "cogs": sku.get("cogs"),
                "true_profit": sku.get("true_profit"),
                "margin_pct": sku.get("margin_pct"),
                "quadrant": sku.get("quadrant"),
            },
            "citation": cite,
            "source_file": sf,
            "line": ln,
        })

    rec = close.get("payout_reconciliation")
    if isinstance(rec, dict) and rec:
        claims.append({
            "claim_id": "reconciliation:payout",
            "kind": "reconciliation",
            "metric": "payout_reconciliation",
            "value": {
                "status": rec.get("status"),
                "orders_total": rec.get("orders_total"),
                "payouts_total": rec.get("payouts_total"),
                "net_orders": rec.get("net_orders"),
                "net_payouts": rec.get("net_payouts"),
                "delta": rec.get("delta"),
                "fees_estimated": bool((close.get("kpis") or {}).get("fees_estimated", False)),
            },
            "citation": "[close:payout_reconciliation]",
            "source_file": "",
            "line": None,
        })

    if events:
        selected_events = events if max_events is None else events[:max_events]
        for i, ev in enumerate(selected_events):
            md = ev.get("metadata") or {}
            cite = str(md.get("citation", ""))
            sf = str(md.get("source_file", ""))
            ln = md.get("line")
            if not sf and cite:
                sf, ln = _parse_citation_ref(cite)
            claims.append({
                "claim_id": f"event:{i}",
                "kind": f"event:{ev.get('source', 'unknown')}",
                "metric": str(md.get("signal", ev.get("source", ""))),
                "value": ev.get("value") if isinstance(ev.get("value"), (int, float)) else str(ev.get("value", ""))[:120],
                "citation": cite,
                "source_file": sf,
                "line": int(ln) if isinstance(ln, (int, float)) and not isinstance(ln, bool) else None,
            })

    return claims


def compute_chain_hash(
    chain_prev: str,
    close_digest: str,
    evidence_root: str,
    inputs_root: str,
    shop: str,
    date_str: str,
    claim_count: int | None = None,
    input_files_count: int | None = None,
) -> str:
    """Compute longitudinal hash-chain digest linking today's close to `chain_prev`."""
    body: dict[str, Any] = {
        "chain_prev": chain_prev or GENESIS_CHAIN,
        "close_digest": close_digest,
        "evidence_root": evidence_root,
        "inputs_root": inputs_root,
        "shop": shop,
        "date": date_str,
    }
    if claim_count is not None:
        body["claim_count"] = int(claim_count)
    if input_files_count is not None:
        body["input_files_count"] = int(input_files_count)
    return sha256_text(canonical_json(body))


def build_close_proof(
    close: dict[str, Any],
    events: list[dict[str, Any]] | None = None,
    source_folder: str | Path | None = None,
    chain_prev: str = GENESIS_CHAIN,
) -> dict[str, Any]:
    """Generate a full VCP v1 cryptographic proof receipt for a close bundle."""
    manifest = build_input_manifest(source_folder) if source_folder else []
    manifest_leaves = [hash_leaf(canonical_json(entry)) for entry in manifest]
    inputs_root = merkle_root(manifest_leaves)

    claims = extract_evidence_claims(close, events=events)
    claim_leaves = [hash_leaf(canonical_json(c)) for c in claims]
    evidence_root = merkle_root(claim_leaves)

    close_digest = compute_close_digest(close)
    shop = str(close.get("shop", ""))
    date_str = str(close.get("date", ""))
    prev = chain_prev or GENESIS_CHAIN
    chain_hash = compute_chain_hash(
        prev,
        close_digest,
        evidence_root,
        inputs_root,
        shop,
        date_str,
        claim_count=len(claims),
        input_files_count=len(manifest),
    )

    events_total = len(events) if events is not None else 0
    events_sealed = sum(1 for c in claims if str(c.get("claim_id", "")).startswith("event:"))
    events_truncated = max(0, events_total - events_sealed)
    kpis = close.get("kpis") or {}
    rec = close.get("payout_reconciliation")
    rec_status = str(rec.get("status", "UNKNOWN")) if isinstance(rec, dict) and rec else "NONE"

    return {
        "vcp_version": VCP_VERSION,
        "algorithm": "SHA-256-Merkle-RFC6962",
        "shop": shop,
        "date": date_str,
        "inputs_root": inputs_root,
        "evidence_root": evidence_root,
        "close_digest": close_digest,
        "chain_prev": prev,
        "chain_hash": chain_hash,
        "input_files_count": len(manifest),
        "claim_count": len(claims),
        "events_total": events_total,
        "events_sealed": events_sealed,
        "events_truncated": events_truncated,
        "fees_estimated": bool(kpis.get("fees_estimated", False)),
        "payout_reconciliation_status": rec_status,
        "input_manifest": manifest,
        "claims": claims,
        "leaf_hashes": claim_leaves,
        "deterministic": True,
        "llm_arithmetic": False,
    }


def proof_summary(proof: dict[str, Any]) -> dict[str, Any]:
    """Compact VCP summary suitable for embedding inside close.json."""
    summary = {
        "vcp_version": proof.get("vcp_version", VCP_VERSION),
        "algorithm": proof.get("algorithm", "SHA-256-Merkle-RFC6962"),
        "inputs_root": proof.get("inputs_root", _EMPTY_ROOT),
        "evidence_root": proof.get("evidence_root", _EMPTY_ROOT),
        "close_digest": proof.get("close_digest", ""),
        "chain_prev": proof.get("chain_prev", GENESIS_CHAIN),
        "chain_hash": proof.get("chain_hash", ""),
        "input_files_count": int(proof.get("input_files_count", 0)),
        "claim_count": int(proof.get("claim_count", 0)),
        "deterministic": True,
        "llm_arithmetic": False,
    }
    for key in (
        "events_total",
        "events_sealed",
        "events_truncated",
        "fees_estimated",
        "payout_reconciliation_status",
    ):
        if key in proof:
            summary[key] = proof[key]
    return summary


def prove_claim(proof: dict[str, Any], claim_id: str) -> dict[str, Any]:
    """Produce a selective-disclosure Merkle inclusion proof for one claim_id.

    Allows proving e.g. `kpi:true_profit` against `evidence_root` without
    sharing any other claims, customer DMs, or supplier pricing.
    """
    claims = proof.get("claims") or []
    leaves = proof.get("leaf_hashes") or [hash_leaf(canonical_json(c)) for c in claims]
    for idx, claim in enumerate(claims):
        if claim.get("claim_id") == claim_id:
            return {
                "vcp_version": proof.get("vcp_version", VCP_VERSION),
                "claim": claim,
                "leaf_index": idx,
                "leaf_hash": leaves[idx],
                "merkle_path": merkle_proof(leaves, idx),
                "evidence_root": proof.get("evidence_root"),
                "close_digest": proof.get("close_digest"),
                "shop": proof.get("shop"),
                "date": proof.get("date"),
            }
    raise KeyError(f"claim_id not found in proof: {claim_id}")


def verify_claim_disclosure(disclosure: dict[str, Any]) -> dict[str, Any]:
    """Verify a selective-disclosure claim package against its embedded evidence_root."""
    claim = disclosure.get("claim")
    expected_root = str(disclosure.get("evidence_root", ""))
    claimed_leaf = str(disclosure.get("leaf_hash", ""))
    path = disclosure.get("merkle_path") or []
    computed_leaf = hash_leaf(canonical_json(claim))
    leaf_ok = computed_leaf == claimed_leaf
    merkle_ok = verify_merkle_proof(computed_leaf, path, expected_root) if leaf_ok else False
    return {
        "verified": bool(leaf_ok and merkle_ok),
        "claim_id": (claim or {}).get("claim_id") if isinstance(claim, dict) else None,
        "leaf_hash_ok": leaf_ok,
        "merkle_inclusion_ok": merkle_ok,
        "evidence_root": expected_root,
    }


def verify_close_proof(
    close: dict[str, Any],
    proof: dict[str, Any],
    source_folder: str | Path | None = None,
    expected_prev_chain: str | None = None,
    recompute: bool = False,
    expected_chain_hash: str | None = None,
) -> dict[str, Any]:
    """Independently verify a close dict + proof dict (+ optional raw folder).

    Returns:
      {
        "verified": bool,
        "vcp_version": str,
        "checks": [{"name": str, "ok": bool, "detail": str}, ...],
        "tampered": [str, ...],
        "trust_scope": "externally_anchored" | "self_consistent_bundle_only",
        "trust_note": str,
        "summary": str,
      }
    """
    checks: list[dict[str, Any]] = []
    tampered: list[str] = []

    def _add(name: str, ok: bool, detail: str) -> None:
        checks.append({"name": name, "ok": bool(ok), "detail": detail})
        if not ok:
            tampered.append(name)

    # 1. Close accounting digest check
    recomputed_digest = compute_close_digest(close)
    proof_digest = str(proof.get("close_digest", ""))
    _add(
        "close_digest",
        bool(proof_digest) and recomputed_digest == proof_digest,
        f"computed={recomputed_digest[:16]} expected={proof_digest[:16]}",
    )

    # 2. Embedded close.proof parity (if embedded)
    embedded = close.get("proof")
    if isinstance(embedded, dict) and embedded.get("close_digest"):
        emb_ok = (
            embedded.get("close_digest") == proof_digest
            and embedded.get("evidence_root") == proof.get("evidence_root")
            and embedded.get("chain_hash") == proof.get("chain_hash")
        )
        _add(
            "embedded_proof_parity",
            emb_ok,
            "close.proof matches proof.json" if emb_ok else "close.proof disagrees with proof.json",
        )

    # 3. Evidence Merkle root & claim count check (when full claims present)
    claims = proof.get("claims")
    expected_ev_root = str(proof.get("evidence_root", ""))
    raw_claim_count = proof.get("claim_count")
    valid_claim_count = isinstance(raw_claim_count, int) and not isinstance(raw_claim_count, bool)
    if isinstance(claims, list):
        recomputed_leaves = [hash_leaf(canonical_json(c)) for c in claims]
        recomputed_ev_root = merkle_root(recomputed_leaves)
        _add(
            "evidence_merkle_root",
            recomputed_ev_root == expected_ev_root,
            f"claims={len(claims)} root={recomputed_ev_root[:16]}",
        )
        _add(
            "claim_count_match",
            valid_claim_count and raw_claim_count == len(claims),
            f"claimed={raw_claim_count} actual={len(claims)}",
        )
    else:
        _add(
            "evidence_merkle_root",
            bool(expected_ev_root),
            f"summary-only proof (root={expected_ev_root[:16]})",
        )

    # 4. Input manifest Merkle root & file count check
    manifest = proof.get("input_manifest")
    expected_in_root = str(proof.get("inputs_root", ""))
    raw_files_count = proof.get("input_files_count")
    valid_files_count = isinstance(raw_files_count, int) and not isinstance(raw_files_count, bool)
    if isinstance(manifest, list):
        recomputed_in_leaves = [hash_leaf(canonical_json(e)) for e in manifest]
        recomputed_in_root = merkle_root(recomputed_in_leaves)
        _add(
            "inputs_merkle_root",
            recomputed_in_root == expected_in_root,
            f"files={len(manifest)} root={recomputed_in_root[:16]}",
        )
        _add(
            "input_files_count_match",
            valid_files_count and raw_files_count == len(manifest),
            f"claimed={raw_files_count} actual={len(manifest)}",
        )

    # 5. Chain hash integrity
    prev = str(proof.get("chain_prev", GENESIS_CHAIN))
    claim_count_arg = raw_claim_count if valid_claim_count else None
    files_count_arg = raw_files_count if valid_files_count else None
    recomputed_chain = compute_chain_hash(
        prev,
        proof_digest,
        expected_ev_root,
        expected_in_root,
        str(proof.get("shop", close.get("shop", ""))),
        str(proof.get("date", close.get("date", ""))),
        claim_count=claim_count_arg,
        input_files_count=files_count_arg,
    )
    proof_chain = str(proof.get("chain_hash", ""))
    _add(
        "chain_hash",
        bool(proof_chain) and recomputed_chain == proof_chain,
        f"prev={prev[:12]} head={recomputed_chain[:16]}",
    )

    if expected_prev_chain is not None:
        _add(
            "chain_continuity",
            prev == expected_prev_chain,
            f"expected_prev={expected_prev_chain[:16]} actual_prev={prev[:16]}",
        )

    if expected_chain_hash is not None:
        _add(
            "external_anchor",
            bool(proof_chain) and proof_chain == expected_chain_hash,
            f"expected={expected_chain_hash[:16]} actual={proof_chain[:16]}",
        )

    # 6. Raw source folder verification (file hashes + [file:line] citations + optional recompute)
    if source_folder is not None:
        src = Path(source_folder)
        if not src.exists() or not src.is_dir():
            _add("source_folder_exists", False, f"folder not found: {src}")
        else:
            live_manifest = build_input_manifest(src)
            live_in_root = merkle_root([hash_leaf(canonical_json(e)) for e in live_manifest])
            if isinstance(manifest, list) and manifest:
                live_by_path = {e["path"]: e for e in live_manifest}
                mismatches: list[str] = []
                for entry in manifest:
                    p_rel = entry["path"]
                    if p_rel not in live_by_path:
                        mismatches.append(f"missing:{p_rel}")
                    elif live_by_path[p_rel]["sha256"] != entry["sha256"]:
                        mismatches.append(f"modified:{p_rel}")
                extra = sorted(set(live_by_path) - {e["path"] for e in manifest})
                for ex in extra:
                    mismatches.append(f"added:{ex}")
                _add(
                    "source_files_unchanged",
                    not mismatches and live_in_root == expected_in_root,
                    "all source files match SHA-256 manifest"
                    if not mismatches
                    else f"drift: {', '.join(mismatches[:5])}",
                )

            # Verify [file:line] citations resolve inside source_folder
            files_by_name: dict[str, Path] = {}
            for p in src.rglob("*"):
                if p.is_file():
                    files_by_name.setdefault(p.name, p)
                    files_by_name[p.relative_to(src).as_posix()] = p
            checked_cites = 0
            broken_cites: list[str] = []
            for claim in (claims or []):
                sf = str(claim.get("source_file", "") or "")
                ln = claim.get("line")
                if not sf or ln is None:
                    continue
                checked_cites += 1
                target = files_by_name.get(sf)
                if target is None:
                    broken_cites.append(f"{sf}:{ln}(missing)")
                    continue
                # Binary image citations reference OCR lines, not raw image newlines
                if target.suffix.lower() in {".jpg", ".jpeg", ".png", ".webp", ".pdf"}:
                    if int(ln) < 1:
                        broken_cites.append(f"{sf}:{ln}(bad_line)")
                    continue
                try:
                    n_lines = len(target.read_text(encoding="utf-8", errors="ignore").splitlines())
                    if int(ln) < 1 or int(ln) > max(n_lines, 1):
                        broken_cites.append(f"{sf}:{ln}(max={n_lines})")
                except OSError:
                    broken_cites.append(f"{sf}:{ln}(unreadable)")
            _add(
                "citations_grounded",
                not broken_cites,
                f"verified {checked_cites} [file:line] citations"
                if not broken_cites
                else f"broken: {', '.join(broken_cites[:5])}",
            )

            # Optional deterministic re-execution check
            if recompute:
                from omni_one.packs.seller_close import build_daily_close
                from omni_one.packs.seller_os import build_seller_briefing, ingest_seller_folder
                from omni_one.packs.seller_scenarios import run_all_scenarios

                live_events, _ = ingest_seller_folder(src)
                live_brief = build_seller_briefing(live_events)
                live_scen = run_all_scenarios(live_events)
                live_close = build_daily_close(
                    live_events,
                    live_brief,
                    live_scen,
                    date_str=str(close.get("date", "")),
                    shop=str(close.get("shop", "our shop")),
                    locale=str(close.get("locale", "en")),
                    source_folder=src,
                )
                live_digest = compute_close_digest(live_close)
                orig_k = close.get("kpis") or {}
                live_k = live_close.get("kpis") or {}
                kpi_diffs = [
                    k for k in ("gmv", "fees", "shipping", "net", "cogs", "true_profit", "orders")
                    if orig_k.get(k) != live_k.get(k)
                ]
                _add(
                    "deterministic_recomputation",
                    live_digest == proof_digest and not kpi_diffs,
                    "bit-for-bit deterministic parity confirmed"
                    if (live_digest == proof_digest and not kpi_diffs)
                    else f"recompute mismatch kpis={kpi_diffs} digest={live_digest[:16]}",
                )

    verified = all(c["ok"] for c in checks)
    passed_n = sum(1 for c in checks if c["ok"])
    if expected_chain_hash is not None:
        trust_scope = "externally_anchored"
        trust_note = (
            "Chain head matches caller-supplied external anchor; tampering with any historical "
            "input, claim, or close state is cryptographically detectable."
        )
    else:
        trust_scope = "self_consistent_bundle_only"
        trust_note = (
            "Verified internal bundle consistency only (no external chain-head anchor provided). "
            "An actor controlling both close.json and proof.json can re-sign a fabricated bundle; "
            "supply expected_chain_hash for independent tamper resistance."
        )
    summary = (
        f"VERIFIED ({passed_n}/{len(checks)} checks passed · digest {proof_digest[:12]} · root {expected_ev_root[:12]})"
        if verified
        else f"TAMPERED / FAILED ({len(tampered)} failed: {', '.join(tampered)})"
    )
    return {
        "verified": verified,
        "vcp_version": proof.get("vcp_version", VCP_VERSION),
        "checks": checks,
        "tampered": tampered,
        "close_digest": proof_digest,
        "evidence_root": expected_ev_root,
        "inputs_root": expected_in_root,
        "chain_hash": proof_chain,
        "trust_scope": trust_scope,
        "trust_note": trust_note,
        "summary": summary,
    }


def verify_close_bundle(
    close_dir: str | Path,
    source_folder: str | Path | None = None,
    expected_prev_chain: str | None = None,
    recompute: bool = False,
    expected_chain_hash: str | None = None,
) -> dict[str, Any]:
    """Load `close.json` + `proof.json` from a close bundle dir and verify them."""
    d = Path(close_dir)
    close_path = d / "close.json"
    proof_path = d / "proof.json"
    if not close_path.exists():
        return {
            "verified": False,
            "checks": [{"name": "close_json_exists", "ok": False, "detail": f"missing {close_path}"}],
            "tampered": ["close_json_exists"],
            "summary": f"FAILED: missing {close_path}",
        }
    close = json.loads(close_path.read_text(encoding="utf-8"))
    if proof_path.exists():
        proof = json.loads(proof_path.read_text(encoding="utf-8"))
    elif isinstance(close.get("proof"), dict):
        proof = dict(close["proof"])
    else:
        return {
            "verified": False,
            "checks": [{"name": "proof_exists", "ok": False, "detail": "missing proof.json and close.proof"}],
            "tampered": ["proof_exists"],
            "summary": "FAILED: bundle has no proof.json or embedded proof",
        }
    return verify_close_proof(
        close,
        proof,
        source_folder=source_folder,
        expected_prev_chain=expected_prev_chain,
        recompute=recompute,
        expected_chain_hash=expected_chain_hash,
    )


__all__ = [
    "VCP_VERSION",
    "GENESIS_CHAIN",
    "canonical_json",
    "sha256_bytes",
    "sha256_text",
    "hash_leaf",
    "hash_node",
    "merkle_root",
    "merkle_proof",
    "verify_merkle_proof",
    "build_input_manifest",
    "close_accounting_payload",
    "compute_close_digest",
    "compute_chain_hash",
    "extract_evidence_claims",
    "build_close_proof",
    "proof_summary",
    "prove_claim",
    "verify_claim_disclosure",
    "verify_close_proof",
    "verify_close_bundle",
]
