"""
Self-Verifying CPA & SBA-Lender Audit Packet (Pure Deterministic Sidecar).
==========================================================================
Packages a sealed Omni-One Daily Close, VCP v1 cryptographic proof, selective
disclosure certificate, Morning Brief HTML digest, balanced double-entry
general ledger exports (QuickBooks Online, Xero, Beancount), and a zero-dependency
standalone Python verifier (`verify.py`) into a tamper-evident folder and/or
bit-for-bit reproducible `.zip` archive.

Design guarantees:
- Pure sidecar: NEVER mutates `close`, `proof`, or `tax_reserve` inputs.
- Zero third-party dependencies, zero LLM arithmetic, 100% offline, $0.
- 100% deterministic outputs: identical inputs ALWAYS produce bit-for-bit
  identical files, `packet_merkle_root`, and `.zip` SHA-256 bytes.
- Independent offline verification: `verify.py` uses ONLY Python 3.10+ stdlib
  (`argparse`, `hashlib`, `json`, `pathlib`, `sys`) and NEVER imports `omni_one`.
- Defense-in-depth verification across 5 independent layers:
    1. Per-file byte size & SHA-256 manifest (+ missing/unexpected file checks)
    2. RFC-6962 domain-separated `packet_merkle_root` over manifest records
    3. RFC-8785 JCS canonical `close_digest` + VCP proof/chain integrity
    4. Selective-disclosure RFC-6962 Merkle inclusion proof against `evidence_root`
    5. Double-entry general ledger integer-cent balance recomputation
"""
from __future__ import annotations

import base64
import contextlib
import io
import json
import re
import stat
import zipfile
from datetime import date
from pathlib import Path
from typing import Any, TypeGuard

from omni_one.core.proof import (
    GENESIS_CHAIN,
    VCP_VERSION,
    canonical_json,
    compute_chain_hash,
    compute_close_digest,
    extract_evidence_claims,
    hash_leaf,
    merkle_root,
    sha256_bytes,
    verify_claim_disclosure,
)
from omni_one.packs.accounting_ledger import (
    build_double_entry_journal,
    journal_to_beancount,
    journal_to_qbo_csv,
    journal_to_xero_csv,
)
from omni_one.packs.digest_html import render_morning_brief_html
from omni_one.packs.proof_card import (
    build_selective_disclosure,
    list_available_claims,
    render_proof_certificate_html,
)
from omni_one.packs.seller_close import close_to_csv
from omni_one.packs.tax_cash_reserve import compute_tax_cash_reserve

PACKET_VERSION = "omni-audit-packet-1.0"

_FIXED_ZIP_DATE_TIME: tuple[int, int, int, int, int, int] = (2025, 1, 1, 0, 0, 0)
_ISO_DATE_RE = re.compile(r"^(\d{4}-\d{2}-\d{2})")
_WIN_DRIVE_RE = re.compile(r"^[A-Za-z]:")
_MAX_ZIP_FILE_BYTES = 50 * 1024 * 1024
_MAX_ZIP_TOTAL_BYTES = 100 * 1024 * 1024

_REQUIRED_PACKET_FILES: tuple[str, ...] = (
    "VERIFY_README.txt",
    "certificate.html",
    "close.csv",
    "close.json",
    "disclosure_proof.json",
    "ledger/close.beancount",
    "ledger/journal.json",
    "ledger/qbo_journal.csv",
    "ledger/xero_journal.csv",
    "morning_brief.html",
    "proof.json",
    "verify.py",
)

_STANDALONE_VERIFIER_SOURCE = '''#!/usr/bin/env python3
"""
Omni-One Self-Verifying CPA & SBA-Lender Audit Packet — Standalone Verifier.
============================================================================
Zero-dependency, 100% offline verification script (Python 3.10+ stdlib only).

Usage:
    python3 verify.py
    python3 verify.py --json
    python3 verify.py --dir /path/to/audit_packet

Exit codes:
    0 -> VERIFIED (all cryptographic, manifest, disclosure, and ledger checks passed)
    1 -> FAILED / TAMPERED (one or more checks failed)
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

sys.dont_write_bytecode = True

PACKET_VERSION = "omni-audit-packet-1.0"
GENESIS_CHAIN = "GENESIS"
_LEAF_PREFIX = b"\\x00"
_NODE_PREFIX = b"\\x01"
_EMPTY_ROOT = hashlib.sha256(b"OMNI-ONE:VCP:EMPTY").hexdigest()
_REQUIRED_FILES = (
    "VERIFY_README.txt",
    "certificate.html",
    "close.csv",
    "close.json",
    "disclosure_proof.json",
    "ledger/close.beancount",
    "ledger/journal.json",
    "ledger/qbo_journal.csv",
    "ledger/xero_journal.csv",
    "morning_brief.html",
    "proof.json",
    "verify.py",
)


def _jcs_float_to_str(value: float) -> str:
    if value != value or value == float("inf") or value == float("-inf"):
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
    n = exp_total + k

    if k <= n <= 21:
        core = digits + ("0" * (n - k))
    elif 0 < n <= 21:
        core = f"{digits[:n]}.{digits[n:]}"
    elif -6 < n <= 0:
        core = f"0.{'0' * (-n)}{digits}"
    else:
        exp_out = n - 1
        exp_sign = "+" if exp_out >= 0 else ""
        if k == 1:
            core = f"{digits}e{exp_sign}{exp_out}"
        else:
            core = f"{digits[0]}.{digits[1:]}e{exp_sign}{exp_out}"
    return f"{sign}{core}"


def _serialize_jcs(obj: object) -> str:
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


def _canonical_json(obj: object) -> str:
    return _serialize_jcs(obj)


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _hash_leaf(data: bytes | str) -> str:
    raw = data.encode("utf-8") if isinstance(data, str) else data
    return hashlib.sha256(_LEAF_PREFIX + raw).hexdigest()


def _hash_node(left_hex: str, right_hex: str) -> str:
    return hashlib.sha256(
        _NODE_PREFIX + bytes.fromhex(left_hex) + bytes.fromhex(right_hex)
    ).hexdigest()


def _merkle_root(leaf_hashes: list[str]) -> str:
    n = len(leaf_hashes)
    if n == 0:
        return _EMPTY_ROOT
    if n == 1:
        return leaf_hashes[0]
    k = 1 << ((n - 1).bit_length() - 1)
    return _hash_node(_merkle_root(leaf_hashes[:k]), _merkle_root(leaf_hashes[k:]))


def _verify_merkle_proof(
    leaf_hash: str,
    path: list[dict[str, object]],
    expected_root: str,
) -> bool:
    try:
        cur = str(leaf_hash)
        for step in path:
            if not isinstance(step, dict):
                return False
            side = step.get("side")
            sib = str(step.get("hash", ""))
            if side == "right":
                cur = _hash_node(cur, sib)
            elif side == "left":
                cur = _hash_node(sib, cur)
            else:
                return False
        return bool(expected_root) and cur == expected_root
    except Exception:
        return False


def _close_accounting_payload(close: dict[str, object]) -> dict[str, object]:
    payload: dict[str, object] = {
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


def _compute_close_digest(close: dict[str, object]) -> str:
    return _sha256_text(_canonical_json(_close_accounting_payload(close)))


def _compute_chain_hash(
    chain_prev: str,
    close_digest: str,
    evidence_root: str,
    inputs_root: str,
    shop: str,
    date_str: str,
    claim_count: int | None = None,
    input_files_count: int | None = None,
) -> str:
    body: dict[str, object] = {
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
    return _sha256_text(_canonical_json(body))


def _is_safe_rel_path(rel_path: str) -> bool:
    if not rel_path or "\\x00" in rel_path or "\\\\" in rel_path:
        return False
    if rel_path.startswith("/"):
        return False
    if len(rel_path) >= 2 and rel_path[1] == ":" and rel_path[0].isalpha():
        return False
    parts = rel_path.split("/")
    return all(part not in ("", ".", "..") for part in parts)


def _is_non_neg_int(value: object) -> bool:
    return isinstance(value, int) and not isinstance(value, bool) and value >= 0


def verify_directory(packet_dir: Path, expected_chain_hash: str | None = None) -> dict[str, object]:
    root = packet_dir.resolve()
    checks: list[dict[str, object]] = []
    tampered_files: list[str] = []
    missing_files: list[str] = []
    unexpected_files: list[str] = []

    def _add(name: str, ok: bool, detail: str) -> None:
        checks.append({"name": name, "ok": bool(ok), "detail": detail})

    if not root.exists() or not root.is_dir():
        _add("target_exists", False, f"directory not found: {packet_dir}")
        return {
            "verified": False,
            "target": str(packet_dir),
            "packet_version": "",
            "shop": "",
            "date": "",
            "packet_merkle_root": "",
            "vcp": {},
            "checks": checks,
            "tampered_files": tampered_files,
            "missing_files": missing_files,
            "unexpected_files": unexpected_files,
            "summary": f"TAMPERED / FAILED (directory not found: {packet_dir})",
        }

    manifest_path = root / "manifest.json"
    if not manifest_path.is_file():
        missing_files.append("manifest.json")
        _add("manifest_valid", False, "missing manifest.json")
        return {
            "verified": False,
            "target": str(packet_dir),
            "packet_version": "",
            "shop": "",
            "date": "",
            "packet_merkle_root": "",
            "vcp": {},
            "checks": checks,
            "tampered_files": tampered_files,
            "missing_files": missing_files,
            "unexpected_files": unexpected_files,
            "summary": "TAMPERED / FAILED (missing manifest.json)",
        }

    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    except Exception as exc:
        tampered_files.append("manifest.json")
        _add("manifest_valid", False, f"invalid manifest.json: {exc}")
        return {
            "verified": False,
            "target": str(packet_dir),
            "packet_version": "",
            "shop": "",
            "date": "",
            "packet_merkle_root": "",
            "vcp": {},
            "checks": checks,
            "tampered_files": tampered_files,
            "missing_files": missing_files,
            "unexpected_files": unexpected_files,
            "summary": "TAMPERED / FAILED (corrupt manifest.json)",
        }

    if not isinstance(manifest, dict):
        tampered_files.append("manifest.json")
        _add("manifest_valid", False, "manifest.json root is not an object")
        return {
            "verified": False,
            "target": str(packet_dir),
            "packet_version": "",
            "shop": "",
            "date": "",
            "packet_merkle_root": "",
            "vcp": {},
            "checks": checks,
            "tampered_files": tampered_files,
            "missing_files": missing_files,
            "unexpected_files": unexpected_files,
            "summary": "TAMPERED / FAILED (manifest.json must be JSON object)",
        }

    packet_version = str(manifest.get("packet_version") or "")
    shop = str(manifest.get("shop") or "")
    close_date = str(manifest.get("date") or "")
    expected_merkle_root = str(manifest.get("packet_merkle_root") or "")
    manifest_vcp = manifest.get("vcp") if isinstance(manifest.get("vcp"), dict) else {}
    manifest_files_raw = manifest.get("files")

    manifest_entries: list[dict[str, object]] = []
    manifest_errors: list[str] = []
    if packet_version != PACKET_VERSION:
        manifest_errors.append(f"unexpected packet_version={packet_version!r}")
    if not isinstance(manifest_files_raw, list) or not manifest_files_raw:
        manifest_errors.append("manifest.files must be a non-empty list")
    else:
        seen_paths: set[str] = set()
        for entry in manifest_files_raw:
            if not isinstance(entry, dict):
                manifest_errors.append("non-object entry in manifest.files")
                continue
            rel = str(entry.get("path") or "")
            if not _is_safe_rel_path(rel) or rel == "manifest.json":
                manifest_errors.append(f"unsafe manifest path: {rel!r}")
                continue
            if rel in seen_paths:
                manifest_errors.append(f"duplicate manifest path: {rel}")
                continue
            if not _is_non_neg_int(entry.get("bytes")):
                manifest_errors.append(f"invalid byte count for {rel}")
                continue
            sha = str(entry.get("sha256") or "")
            if len(sha) != 64:
                manifest_errors.append(f"invalid sha256 for {rel}")
                continue
            seen_paths.add(rel)
            manifest_entries.append({"path": rel, "bytes": int(entry["bytes"]), "sha256": sha})
        paths_list = [str(e["path"]) for e in manifest_entries]
        if paths_list != sorted(paths_list):
            manifest_errors.append("manifest.files paths are not sorted")
        for req in _REQUIRED_FILES:
            if req not in seen_paths:
                manifest_errors.append(f"required file absent from manifest: {req}")

    _add(
        "manifest_valid",
        not manifest_errors,
        f"version={packet_version} files={len(manifest_entries)}"
        if not manifest_errors
        else "; ".join(manifest_errors[:5]),
    )

    # 1. Verify every file listed in manifest.json & detect unexpected files
    live_blobs: dict[str, bytes] = {}
    live_records: list[dict[str, object]] = []
    for entry in manifest_entries:
        rel = str(entry["path"])
        raw_target = root / rel
        if raw_target.is_symlink():
            tampered_files.append(rel)
            continue
        target_file = raw_target.resolve()
        try:
            target_file.relative_to(root)
        except ValueError:
            tampered_files.append(rel)
            continue
        if not target_file.is_file():
            missing_files.append(rel)
            continue
        raw = target_file.read_bytes()
        live_blobs[rel] = raw
        actual_sha = _sha256_bytes(raw)
        actual_size = len(raw)
        live_records.append({"path": rel, "bytes": actual_size, "sha256": actual_sha})
        if actual_size != int(entry["bytes"]) or actual_sha != str(entry["sha256"]):
            tampered_files.append(rel)

    listed_set = {str(e["path"]) for e in manifest_entries}
    for p in sorted(root.rglob("*"), key=lambda x: x.relative_to(root).as_posix()):
        if not p.is_file() and not p.is_symlink():
            continue
        rel = p.relative_to(root).as_posix()
        if rel == "manifest.json":
            continue
        if "__pycache__" in Path(rel).parts:
            continue
        if rel not in listed_set:
            unexpected_files.append(rel)

    tampered_files.sort()
    missing_files.sort()
    unexpected_files.sort()

    files_ok = (
        bool(manifest_entries)
        and not tampered_files
        and not missing_files
        and not unexpected_files
    )
    if files_ok:
        files_detail = f"all {len(manifest_entries)} files match exact byte size and SHA-256"
    else:
        parts: list[str] = []
        if missing_files:
            parts.append(f"missing={','.join(missing_files)}")
        if tampered_files:
            parts.append(f"tampered={','.join(tampered_files)}")
        if unexpected_files:
            parts.append(f"unexpected={','.join(unexpected_files)}")
        files_detail = "; ".join(parts) or "manifest has no file entries"
    _add("manifest_files", files_ok, files_detail)

    # 2. Recompute RFC-6962 packet_merkle_root
    manifest_leaves = [_hash_leaf(_canonical_json(e)) for e in manifest_entries]
    recomputed_manifest_root = _merkle_root(manifest_leaves)
    live_root = (
        _merkle_root([_hash_leaf(_canonical_json(r)) for r in live_records])
        if len(live_records) == len(manifest_entries) and manifest_entries
        else ""
    )
    merkle_ok = (
        bool(expected_merkle_root)
        and recomputed_manifest_root == expected_merkle_root
        and live_root == expected_merkle_root
    )
    _add(
        "packet_merkle_root",
        merkle_ok,
        f"root={recomputed_manifest_root[:16]} ({len(manifest_entries)} leaves)"
        if merkle_ok
        else (
            f"expected={expected_merkle_root[:16]} "
            f"manifest_root={recomputed_manifest_root[:16]} live_root={live_root[:16]}"
        ),
    )

    # Helper to load JSON files from live_blobs
    def _load_json_blob(rel: str) -> dict[str, object] | None:
        raw_bytes = live_blobs.get(rel)
        if raw_bytes is None:
            return None
        try:
            loaded = json.loads(raw_bytes.decode("utf-8"))
            return loaded if isinstance(loaded, dict) else None
        except Exception:
            return None

    close_data = _load_json_blob("close.json")
    proof_data = _load_json_blob("proof.json")
    disclosure_data = _load_json_blob("disclosure_proof.json")
    journal_data = _load_json_blob("ledger/journal.json")

    # 3. Recompute RFC-8785 JCS close_digest over close.json
    if close_data is None or proof_data is None:
        _add("close_digest", False, "close.json or proof.json missing/unreadable")
    else:
        computed_close_digest = _compute_close_digest(close_data)
        proof_close_digest = str(proof_data.get("close_digest") or "")
        manifest_close_digest = str(manifest_vcp.get("close_digest") or "")
        embedded_proof = close_data.get("proof")
        embedded_ok = True
        if isinstance(embedded_proof, dict) and embedded_proof.get("close_digest"):
            embedded_ok = str(embedded_proof.get("close_digest")) == computed_close_digest
        digest_ok = (
            bool(proof_close_digest)
            and computed_close_digest == proof_close_digest
            and computed_close_digest == manifest_close_digest
            and embedded_ok
        )
        _add(
            "close_digest",
            digest_ok,
            f"computed={computed_close_digest[:16]} proof={proof_close_digest[:16]} manifest={manifest_close_digest[:16]}",
        )

    # 4. Verify VCP proof internal Merkle roots & chain hash
    if proof_data is None or close_data is None:
        _add("vcp_proof_integrity", False, "proof.json or close.json missing/unreadable")
    else:
        vcp_issues: list[str] = []
        ev_root = str(proof_data.get("evidence_root") or "")
        in_root = str(proof_data.get("inputs_root") or "")
        p_digest = str(proof_data.get("close_digest") or "")
        p_prev = str(proof_data.get("chain_prev") or GENESIS_CHAIN)
        p_chain = str(proof_data.get("chain_hash") or "")

        if ev_root != str(manifest_vcp.get("evidence_root") or ""):
            vcp_issues.append("evidence_root != manifest.vcp")
        if in_root != str(manifest_vcp.get("inputs_root") or ""):
            vcp_issues.append("inputs_root != manifest.vcp")
        if p_prev != str(manifest_vcp.get("chain_prev") or ""):
            vcp_issues.append("chain_prev != manifest.vcp")
        if p_chain != str(manifest_vcp.get("chain_hash") or ""):
            vcp_issues.append("chain_hash != manifest.vcp")

        claims_raw = proof_data.get("claims")
        raw_cc = proof_data.get("claim_count")
        cc_arg = raw_cc if _is_non_neg_int(raw_cc) else None
        if isinstance(claims_raw, list):
            recomputed_ev = _merkle_root([_hash_leaf(_canonical_json(c)) for c in claims_raw])
            if recomputed_ev != ev_root:
                vcp_issues.append("recomputed claims evidence_root mismatch")
            if cc_arg is None or cc_arg != len(claims_raw):
                vcp_issues.append(f"claim_count ({raw_cc}) != len(claims) ({len(claims_raw)})")

        in_manifest_raw = proof_data.get("input_manifest")
        raw_fc = proof_data.get("input_files_count")
        fc_arg = raw_fc if _is_non_neg_int(raw_fc) else None
        if isinstance(in_manifest_raw, list):
            recomputed_in = _merkle_root([_hash_leaf(_canonical_json(e)) for e in in_manifest_raw])
            if recomputed_in != in_root:
                vcp_issues.append("recomputed input_manifest inputs_root mismatch")
            if fc_arg is None or fc_arg != len(in_manifest_raw):
                vcp_issues.append(f"input_files_count ({raw_fc}) != len(input_manifest) ({len(in_manifest_raw)})")

        recomputed_chain = _compute_chain_hash(
            p_prev,
            p_digest,
            ev_root,
            in_root,
            str(proof_data.get("shop", close_data.get("shop", ""))),
            str(proof_data.get("date", close_data.get("date", ""))),
            claim_count=int(cc_arg) if cc_arg is not None else None,
            input_files_count=int(fc_arg) if fc_arg is not None else None,
        )
        if not p_chain or recomputed_chain != p_chain:
            vcp_issues.append("chain_hash recomputation mismatch")

        _add(
            "vcp_proof_integrity",
            not vcp_issues,
            f"evidence_root={ev_root[:16]} chain_hash={p_chain[:16]}"
            if not vcp_issues
            else "; ".join(vcp_issues),
        )
        if expected_chain_hash is not None:
            _add(
                "external_anchor",
                bool(p_chain) and p_chain == expected_chain_hash,
                f"expected={expected_chain_hash[:16]} actual={p_chain[:16]}",
            )

    # 5. Verify disclosure_proof.json RFC-6962 Merkle inclusion proof
    if disclosure_data is None or proof_data is None:
        _add("disclosure_merkle_proof", False, "disclosure_proof.json or proof.json missing/unreadable")
    else:
        claim = disclosure_data.get("claim")
        claimed_leaf = str(disclosure_data.get("leaf_hash") or "")
        disc_root = str(disclosure_data.get("evidence_root") or "")
        merkle_path_raw = disclosure_data.get("merkle_path")
        proof_ev_root = str(proof_data.get("evidence_root") or "")
        manifest_ev_root = str(manifest_vcp.get("evidence_root") or "")

        if not isinstance(claim, dict) or not isinstance(merkle_path_raw, list):
            _add("disclosure_merkle_proof", False, "disclosure_proof.json missing claim or merkle_path")
        else:
            computed_leaf = _hash_leaf(_canonical_json(claim))
            leaf_ok = bool(claimed_leaf) and computed_leaf == claimed_leaf
            path_ok = (
                _verify_merkle_proof(computed_leaf, merkle_path_raw, disc_root)
                if leaf_ok
                else False
            )
            anchor_ok = (
                bool(disc_root)
                and disc_root == proof_ev_root
                and disc_root == manifest_ev_root
            )
            disc_digest = str(disclosure_data.get("close_digest") or "")
            digest_match = not disc_digest or disc_digest == str(proof_data.get("close_digest") or "")
            disc_ok = leaf_ok and path_ok and anchor_ok and digest_match
            claim_id = str(claim.get("claim_id") or "")
            _add(
                "disclosure_merkle_proof",
                disc_ok,
                f"claim={claim_id} depth={len(merkle_path_raw)} root={disc_root[:16]}"
                if disc_ok
                else (
                    f"claim={claim_id} leaf_ok={leaf_ok} path_ok={path_ok} "
                    f"anchor_ok={anchor_ok} digest_match={digest_match}"
                ),
            )

    # 6. Verify ledger/journal.json double-entry integer-cent balance
    if journal_data is None:
        _add("ledger_double_entry_balance", False, "ledger/journal.json missing/unreadable")
    else:
        entries = journal_data.get("entries")
        ledger_issues: list[str] = []
        sum_debits = 0
        sum_credits = 0
        if not isinstance(entries, list):
            ledger_issues.append("journal.entries is not a list")
        else:
            for idx, item in enumerate(entries):
                if not isinstance(item, dict):
                    ledger_issues.append(f"entry[{idx}] is not an object")
                    continue
                dc = item.get("debit_cents")
                cc = item.get("credit_cents")
                if not _is_non_neg_int(dc) or not _is_non_neg_int(cc):
                    ledger_issues.append(f"entry[{idx}] has invalid debit_cents/credit_cents")
                    continue
                if "debit_usd" in item:
                    d_usd = item["debit_usd"]
                    if (
                        isinstance(d_usd, bool)
                        or not isinstance(d_usd, (int, float))
                        or round(float(d_usd), 2) != round(int(dc) / 100.0, 2)
                    ):
                        ledger_issues.append(f"entry[{idx}] debit_usd disagrees with debit_cents")
                if "credit_usd" in item:
                    c_usd = item["credit_usd"]
                    if (
                        isinstance(c_usd, bool)
                        or not isinstance(c_usd, (int, float))
                        or round(float(c_usd), 2) != round(int(cc) / 100.0, 2)
                    ):
                        ledger_issues.append(f"entry[{idx}] credit_usd disagrees with credit_cents")
                sum_debits += int(dc)
                sum_credits += int(cc)

            if sum_debits != sum_credits:
                ledger_issues.append(f"debits ({sum_debits}) != credits ({sum_credits})")
            if journal_data.get("total_debits_cents") != sum_debits:
                ledger_issues.append(
                    f"total_debits_cents ({journal_data.get('total_debits_cents')}) != sum ({sum_debits})"
                )
            if journal_data.get("total_credits_cents") != sum_credits:
                ledger_issues.append(
                    f"total_credits_cents ({journal_data.get('total_credits_cents')}) != sum ({sum_credits})"
                )
            if journal_data.get("balanced") is not True:
                ledger_issues.append("journal.balanced is not True")
            if journal_data.get("entry_count") != len(entries):
                ledger_issues.append(
                    f"entry_count ({journal_data.get('entry_count')}) != len(entries) ({len(entries)})"
                )

            manifest_ledger = manifest.get("ledger_summary")
            if isinstance(manifest_ledger, dict):
                if manifest_ledger.get("total_debits_cents") != sum_debits:
                    ledger_issues.append("manifest.ledger_summary.total_debits_cents mismatch")
                if manifest_ledger.get("total_credits_cents") != sum_credits:
                    ledger_issues.append("manifest.ledger_summary.total_credits_cents mismatch")
                if manifest_ledger.get("balanced") is not True:
                    ledger_issues.append("manifest.ledger_summary.balanced is not True")

            vcp_anchor = journal_data.get("vcp_anchor")
            if isinstance(vcp_anchor, dict) and proof_data is not None:
                if str(vcp_anchor.get("close_digest") or "") != str(proof_data.get("close_digest") or ""):
                    ledger_issues.append("journal.vcp_anchor.close_digest mismatch")
                if str(vcp_anchor.get("evidence_root") or "") != str(proof_data.get("evidence_root") or ""):
                    ledger_issues.append("journal.vcp_anchor.evidence_root mismatch")

        _add(
            "ledger_double_entry_balance",
            not ledger_issues,
            f"balanced=True debits={sum_debits}c credits={sum_credits}c entries={len(entries) if isinstance(entries, list) else 0}"
            if not ledger_issues
            else "; ".join(ledger_issues[:5]),
        )

    trust_scope = "externally_anchored" if expected_chain_hash is not None else "self_consistent_bundle_only"
    verified = all(bool(c["ok"]) for c in checks)
    passed_n = sum(1 for c in checks if c["ok"])
    failed_names = [str(c["name"]) for c in checks if not c["ok"]]
    summary = (
        f"VERIFIED ({passed_n}/{len(checks)} checks passed | merkle {expected_merkle_root[:12]} | "
        f"close {str(manifest_vcp.get('close_digest') or '')[:12]})"
        if verified
        else f"TAMPERED / FAILED ({len(failed_names)}/{len(checks)} failed: {', '.join(failed_names)})"
    )
    return {
        "verified": verified,
        "target": str(packet_dir),
        "packet_version": packet_version,
        "shop": shop,
        "date": close_date,
        "packet_merkle_root": expected_merkle_root,
        "vcp": manifest_vcp,
        "trust_scope": trust_scope,
        "checks": checks,
        "tampered_files": tampered_files,
        "missing_files": missing_files,
        "unexpected_files": unexpected_files,
        "summary": summary,
    }


def _render_human(report: dict[str, object]) -> str:
    bar = "=" * 72
    sep = "-" * 72
    status = "PASS — CRYPTOGRAPHICALLY VERIFIED" if report.get("verified") else "FAIL — TAMPER OR INTEGRITY ERROR DETECTED"
    lines = [
        bar,
        f"OMNI-ONE AUDIT PACKET VERIFIER | {status}",
        bar,
        f"  Target:             {report.get('target', '')}",
        f"  Packet Version:     {report.get('packet_version', '')}",
        f"  Shop / Date:        {report.get('shop', '')} ({report.get('date', '')})",
        f"  Packet Merkle Root: {report.get('packet_merkle_root', '')}",
        f"  Trust Scope:        {report.get('trust_scope', 'self_consistent_bundle_only')}",
        "",
        "VERIFICATION CHECKS",
        sep,
    ]
    checks = report.get("checks")
    if isinstance(checks, list):
        for chk in checks:
            if not isinstance(chk, dict):
                continue
            tag = "[PASS]" if chk.get("ok") else "[FAIL]"
            lines.append(f"  {tag} {str(chk.get('name', '')):<28} {chk.get('detail', '')}")
    for label, key in (
        ("Missing Files", "missing_files"),
        ("Tampered Files", "tampered_files"),
        ("Unexpected Files", "unexpected_files"),
    ):
        vals = report.get(key)
        if isinstance(vals, list) and vals:
            lines.append(f"  ! {label}: {', '.join(str(v) for v in vals)}")
    lines.extend([sep, f"  {report.get('summary', '')}", bar])
    return "\\n".join(lines) + "\\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Verify an Omni-One CPA & SBA-Lender Audit Packet offline with zero dependencies."
    )
    parser.add_argument(
        "--dir",
        dest="packet_dir",
        default=None,
        help="Path to audit packet directory (default: directory containing verify.py).",
    )
    parser.add_argument(
        "--expected-chain-hash",
        dest="expected_chain_hash",
        default=None,
        help="Optional external anchor chain_hash for independent tamper verification.",
    )
    parser.add_argument(
        "--json",
        dest="as_json",
        action="store_true",
        help="Emit machine-readable JSON verification report.",
    )
    args = parser.parse_args(argv)
    target = Path(args.packet_dir) if args.packet_dir else Path(__file__).resolve().parent
    report = verify_directory(target, expected_chain_hash=args.expected_chain_hash)
    if args.as_json:
        print(json.dumps(report, indent=2, sort_keys=True, ensure_ascii=False))
    else:
        sys.stdout.write(_render_human(report))
    return 0 if report.get("verified") else 1


if __name__ == "__main__":
    raise SystemExit(main())
'''


def render_standalone_verifier_py() -> str:
    """Return the zero-dependency standalone Python 3.10+ verifier script (`verify.py`)."""
    return _STANDALONE_VERIFIER_SOURCE


def _as_dict(value: Any) -> dict[str, Any]:
    return value if isinstance(value, dict) else {}


def _is_non_neg_int(value: Any) -> TypeGuard[int]:
    return isinstance(value, int) and not isinstance(value, bool) and value >= 0


def _is_safe_rel_path(rel_path: str) -> bool:
    if not rel_path or "\x00" in rel_path or "\\" in rel_path:
        return False
    if rel_path.startswith("/") or _WIN_DRIVE_RE.match(rel_path):
        return False
    parts = rel_path.split("/")
    return all(part not in ("", ".", "..") for part in parts)


def _resolve_iso_date(close: dict[str, Any], proof: dict[str, Any]) -> tuple[str, date]:
    for raw in (close.get("date"), proof.get("date")):
        candidate = str(raw or "").strip()
        match = _ISO_DATE_RE.match(candidate)
        if match:
            iso_str = match.group(1)
            try:
                return iso_str, date.fromisoformat(iso_str)
            except ValueError:
                pass
    today_val = date.today()
    return today_val.isoformat(), today_val


def _select_disclosure(
    close: dict[str, Any],
    proof: dict[str, Any],
    disclosure_claim_id: str,
    resolved_date: str,
) -> tuple[str, dict[str, Any]]:
    """Build a deterministic selective-disclosure package, falling back to first available claim."""
    working_proof: dict[str, Any] = proof
    available = list_available_claims(working_proof)

    # If a summary-only proof was supplied without `claims`, reconstruct claims if root matches.
    if not available:
        candidate_claims = extract_evidence_claims(close)
        candidate_leaves = [hash_leaf(canonical_json(c)) for c in candidate_claims]
        if candidate_claims and merkle_root(candidate_leaves) == str(proof.get("evidence_root") or ""):
            working_proof = {
                **proof,
                "claims": candidate_claims,
                "leaf_hashes": candidate_leaves,
                "claim_count": len(candidate_claims),
            }
            available = list_available_claims(working_proof)

    if not available:
        empty_disclosure: dict[str, Any] = {
            "vcp_version": str(proof.get("vcp_version") or VCP_VERSION),
            "claim": None,
            "leaf_index": None,
            "leaf_hash": "",
            "merkle_path": [],
            "evidence_root": str(proof.get("evidence_root") or ""),
            "close_digest": str(proof.get("close_digest") or ""),
            "shop": str(proof.get("shop") or close.get("shop") or ""),
            "date": resolved_date,
            "recipient": "",
            "issued_at": f"{resolved_date}T00:00:00+00:00",
            "verified": False,
            "total_claims_in_close": 0,
            "redacted_fields": [
                "customer_names",
                "customer_dms",
                "reviews",
                "other_claims",
                "supplier_pricing",
                "order_line_items",
            ],
        }
        return "", empty_disclosure

    available_ids = [str(c.get("claim_id") or "") for c in available]
    selected_id = disclosure_claim_id if disclosure_claim_id in available_ids else available_ids[0]
    disclosure = dict(build_selective_disclosure(working_proof, selected_id))
    # Replace wall-clock timestamp with deterministic date-anchored ISO-8601 timestamp
    # so repeated builds produce bit-for-bit identical disclosure_proof.json and certificate.html.
    disclosure["issued_at"] = f"{resolved_date}T00:00:00+00:00"
    return selected_id, disclosure


def _render_verify_readme(
    *,
    shop: str,
    close_date: str,
    vcp: dict[str, Any],
    disclosure_claim_id: str,
    ledger_summary: dict[str, Any],
) -> str:
    close_digest = str(vcp.get("close_digest") or "")
    evidence_root = str(vcp.get("evidence_root") or "")
    chain_hash = str(vcp.get("chain_hash") or "")
    debits_usd = float(ledger_summary.get("total_debits_usd", 0.0) or 0.0)
    credits_usd = float(ledger_summary.get("total_credits_usd", 0.0) or 0.0)
    entry_count = int(ledger_summary.get("entry_count", 0) or 0)

    lines = [
        "========================================================================",
        "OMNI-ONE SELF-VERIFYING CPA & SBA-LENDER AUDIT PACKET",
        "========================================================================",
        f"Packet Version : {PACKET_VERSION}",
        f"Shop           : {shop}",
        f"Close Date     : {close_date}",
        f"Close Digest   : {close_digest}",
        f"Evidence Root  : {evidence_root}",
        f"Chain Hash     : {chain_hash}",
        f"Ledger Balance : Debits ${debits_usd:,.2f} == Credits ${credits_usd:,.2f} ({entry_count} entries)",
        f"Disclosed KPI  : {disclosure_claim_id or '(none)'}",
        "",
        "30-SECOND OFFLINE VERIFICATION (ZERO INSTALLS REQUIRED)",
        "------------------------------------------------------------------------",
        "1. Unzip this packet (if received as a .zip) into any folder.",
        "2. Open a terminal in that folder and run:",
        "",
        "       python3 verify.py",
        "",
        "   For machine-readable JSON output (auditor pipelines / compliance logs):",
        "",
        "       python3 verify.py --json",
        "",
        "3. Exit code 0 = PASS (cryptographically verified, zero tampering).",
        "   Exit code 1 = FAIL (missing, altered, or unbalanced records detected).",
        "",
        "   `verify.py` uses ONLY Python 3.10+ standard library modules",
        "   (argparse, hashlib, json, pathlib, sys). No internet, no pip install,",
        "   and no Omni-One software is required.",
        "",
        "WHAT `verify.py` MATHEMATICALLY PROVES",
        "------------------------------------------------------------------------",
        "1. File Manifest Integrity   : Every packet file matches exact byte size",
        "                               and SHA-256 hash; no files missing or added.",
        "2. Packet Merkle Root        : RFC-6962 binary Merkle root over all file",
        "                               records matches manifest.json.",
        "3. Close Accounting Digest   : RFC-8785 JCS canonical SHA-256 over",
        "                               close.json matches proof.json & manifest.",
        "4. Selective-Disclosure Proof: RFC-6962 Merkle inclusion path for",
        "                               disclosure_proof.json verifies to",
        "                               evidence_root (zero customer PII exposed).",
        "5. Double-Entry Balance      : Re-sums every integer-cent debit and credit",
        "                               in ledger/journal.json to confirm exact",
        "                               penny parity (Debits == Credits).",
        "",
        "PACKET CONTENTS",
        "------------------------------------------------------------------------",
        "  manifest.json            Signed-style SHA-256 inventory & Merkle root",
        "  verify.py                Zero-dependency offline Python verifier",
        "  VERIFY_README.txt        This 30-second CPA & lender guide",
        "  close.json               Full deterministic financial close payload",
        "  close.csv                Spreadsheet-ready KPI & operations export",
        "  proof.json               Full VCP v1 cryptographic receipt & claims",
        "  disclosure_proof.json    Single-KPI Merkle inclusion proof (zero PII)",
        "  certificate.html         Offline browser-verifiable proof certificate",
        "  morning_brief.html       Print-ready executive & cash-reserve brief",
        "  ledger/journal.json      Balanced double-entry general ledger (cents)",
        "  ledger/qbo_journal.csv   QuickBooks Online journal import CSV",
        "  ledger/xero_journal.csv  Xero manual journal import CSV",
        "  ledger/close.beancount   Plain-text Beancount ledger transaction",
        "========================================================================",
        "",
    ]
    return "\n".join(lines)


def _build_deterministic_zip_bytes(file_blobs: dict[str, bytes]) -> bytes:
    """Pack `file_blobs` into a bit-for-bit reproducible ZIP archive."""
    buf = io.BytesIO()
    with zipfile.ZipFile(
        buf,
        mode="w",
        compression=zipfile.ZIP_DEFLATED,
        compresslevel=6,
    ) as zf:
        for rel_path in sorted(file_blobs.keys()):
            raw = file_blobs[rel_path]
            info = zipfile.ZipInfo(filename=rel_path, date_time=_FIXED_ZIP_DATE_TIME)
            info.compress_type = zipfile.ZIP_DEFLATED
            info.create_system = 3  # Unix
            mode = 0o755 if rel_path == "verify.py" else 0o644
            info.external_attr = (stat.S_IFREG | mode) << 16
            zf.writestr(info, raw, compress_type=zipfile.ZIP_DEFLATED, compresslevel=6)
    return buf.getvalue()


def _assemble_packet_artifacts(
    close: dict[str, Any],
    proof: dict[str, Any],
    *,
    tax_reserve: dict[str, Any] | None = None,
    disclosure_claim_id: str = "kpi:true_profit",
    shop: str | None = None,
) -> tuple[dict[str, bytes], dict[str, Any]]:
    """Pure in-memory assembly of all packet file blobs and manifest metadata."""
    resolved_date, resolved_date_obj = _resolve_iso_date(close, proof)
    resolved_shop = (
        str(shop).strip()
        if shop is not None and str(shop).strip()
        else str(close.get("shop") or proof.get("shop") or "our shop").strip() or "our shop"
    )

    # Non-mutating view of close for file output (exclude oversized `full_proof` if present)
    close_for_file: dict[str, Any] = {k: v for k, v in close.items() if k != "full_proof"}

    # Non-mutating view of close for ledger builder so VCP anchor matches supplied `proof`
    embedded_proof = _as_dict(close.get("proof"))
    close_for_ledger: dict[str, Any] = {
        **close,
        "proof": {
            **embedded_proof,
            "evidence_root": str(proof.get("evidence_root") or embedded_proof.get("evidence_root") or ""),
            "close_digest": str(proof.get("close_digest") or embedded_proof.get("close_digest") or ""),
        },
    }

    journal = build_double_entry_journal(
        close_for_ledger,
        tax_reserve=tax_reserve,
        shop=resolved_shop,
        date_str=resolved_date,
    )

    # Deterministic tax reserve for morning brief when caller did not pass one
    brief_tax_reserve = (
        tax_reserve
        if tax_reserve is not None
        else compute_tax_cash_reserve(close, today=resolved_date_obj)
    )

    selected_claim_id, disclosure = _select_disclosure(
        close,
        proof,
        disclosure_claim_id,
        resolved_date,
    )

    vcp_anchors: dict[str, Any] = {
        "vcp_version": str(proof.get("vcp_version") or VCP_VERSION),
        "close_digest": str(proof.get("close_digest") or ""),
        "evidence_root": str(proof.get("evidence_root") or ""),
        "inputs_root": str(proof.get("inputs_root") or ""),
        "chain_prev": str(proof.get("chain_prev") or GENESIS_CHAIN),
        "chain_hash": str(proof.get("chain_hash") or ""),
    }

    ledger_summary: dict[str, Any] = {
        "balanced": bool(journal.get("balanced")),
        "total_debits_cents": int(journal.get("total_debits_cents", 0)),
        "total_credits_cents": int(journal.get("total_credits_cents", 0)),
        "total_debits_usd": float(journal.get("total_debits_usd", 0.0)),
        "total_credits_usd": float(journal.get("total_credits_usd", 0.0)),
        "entry_count": int(journal.get("entry_count", 0)),
    }

    text_files: dict[str, str] = {
        "close.json": json.dumps(close_for_file, indent=2, sort_keys=True, ensure_ascii=False, default=str) + "\n",
        "close.csv": close_to_csv(close),
        "proof.json": json.dumps(proof, indent=2, sort_keys=True, ensure_ascii=False, default=str) + "\n",
        "disclosure_proof.json": json.dumps(disclosure, indent=2, sort_keys=True, ensure_ascii=False, default=str) + "\n",
        "certificate.html": render_proof_certificate_html(disclosure),
        "morning_brief.html": render_morning_brief_html(
            close,
            tax_reserve=brief_tax_reserve,
            proof=proof,
        ),
        "ledger/journal.json": json.dumps(journal, indent=2, sort_keys=True, ensure_ascii=False, default=str) + "\n",
        "ledger/qbo_journal.csv": journal_to_qbo_csv(journal),
        "ledger/xero_journal.csv": journal_to_xero_csv(journal),
        "ledger/close.beancount": journal_to_beancount(journal),
        "VERIFY_README.txt": _render_verify_readme(
            shop=resolved_shop,
            close_date=resolved_date,
            vcp=vcp_anchors,
            disclosure_claim_id=selected_claim_id,
            ledger_summary=ledger_summary,
        ),
        "verify.py": render_standalone_verifier_py(),
    }

    file_blobs: dict[str, bytes] = {
        rel_path: content.encode("utf-8")
        for rel_path, content in sorted(text_files.items())
    }

    manifest_files: list[dict[str, Any]] = [
        {
            "path": rel_path,
            "bytes": len(file_blobs[rel_path]),
            "sha256": sha256_bytes(file_blobs[rel_path]),
        }
        for rel_path in sorted(file_blobs.keys())
    ]

    leaf_hashes = [hash_leaf(canonical_json(entry)) for entry in manifest_files]
    packet_merkle_root = merkle_root(leaf_hashes)

    manifest: dict[str, Any] = {
        "packet_version": PACKET_VERSION,
        "shop": resolved_shop,
        "date": resolved_date,
        "file_count": len(manifest_files),
        "files": manifest_files,
        "packet_merkle_root": packet_merkle_root,
        "vcp": vcp_anchors,
        "disclosure_claim_id": selected_claim_id,
        "ledger_summary": ledger_summary,
    }

    manifest_bytes = (
        json.dumps(manifest, indent=2, sort_keys=True, ensure_ascii=False, default=str) + "\n"
    ).encode("utf-8")
    all_blobs: dict[str, bytes] = {**file_blobs, "manifest.json": manifest_bytes}

    return all_blobs, manifest


def build_audit_packet(
    close: dict[str, Any],
    proof: dict[str, Any],
    *,
    tax_reserve: dict[str, Any] | None = None,
    disclosure_claim_id: str = "kpi:true_profit",
    shop: str | None = None,
    out_dir: str | Path | None = None,
    write_zip: bool = False,
    zip_path: str | Path | None = None,
    include_zip_b64: bool = False,
) -> dict[str, Any]:
    """Build a self-verifying CPA & SBA-lender audit packet (directory and/or deterministic ZIP).

    Pure sidecar: never mutates `close`, `proof`, or `tax_reserve`.
    """
    all_blobs, manifest = _assemble_packet_artifacts(
        close,
        proof,
        tax_reserve=tax_reserve,
        disclosure_claim_id=disclosure_claim_id,
        shop=shop,
    )

    out_path: Path | None = None
    if out_dir is not None:
        out_path = Path(out_dir)
        out_path.mkdir(parents=True, exist_ok=True)
        # Write all content files first, then manifest.json LAST
        for rel_path in sorted(p for p in all_blobs if p != "manifest.json"):
            dest = out_path / rel_path
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(all_blobs[rel_path])
            if rel_path == "verify.py":
                with contextlib.suppress(OSError):
                    dest.chmod(0o755)
        (out_path / "manifest.json").write_bytes(all_blobs["manifest.json"])

    resolved_zip_path: Path | None = None
    if zip_path is not None:
        resolved_zip_path = Path(zip_path)
    elif write_zip and out_path is not None:
        resolved_zip_path = out_path.parent / f"{out_path.name}.zip"

    zip_sha256: str | None = None
    zip_size_bytes: int | None = None
    zip_b64: str | None = None
    if write_zip or resolved_zip_path is not None or include_zip_b64:
        zip_bytes = _build_deterministic_zip_bytes(all_blobs)
        zip_sha256 = sha256_bytes(zip_bytes)
        zip_size_bytes = len(zip_bytes)
        if resolved_zip_path is not None:
            resolved_zip_path.parent.mkdir(parents=True, exist_ok=True)
            resolved_zip_path.write_bytes(zip_bytes)
        if include_zip_b64:
            zip_b64 = base64.b64encode(zip_bytes).decode("ascii")

    result: dict[str, Any] = {
        "packet_version": manifest["packet_version"],
        "shop": manifest["shop"],
        "date": manifest["date"],
        "packet_merkle_root": manifest["packet_merkle_root"],
        "vcp": manifest["vcp"],
        "disclosure_claim_id": manifest["disclosure_claim_id"],
        "ledger_summary": manifest["ledger_summary"],
        "file_count": manifest["file_count"],
        "total_bytes": sum(len(b) for b in all_blobs.values()),
        "files": manifest["files"],
        "manifest": manifest,
        "manifest_sha256": sha256_bytes(all_blobs["manifest.json"]),
        "out_dir": str(out_path) if out_path is not None else None,
        "zip_path": str(resolved_zip_path) if resolved_zip_path is not None else None,
        "zip_sha256": zip_sha256,
        "zip_size_bytes": zip_size_bytes,
        "deterministic": True,
        "offline": True,
        "free": True,
    }
    if include_zip_b64:
        result["zip_bytes_b64"] = zip_b64
    return result


def build_audit_packet_zip_bytes(
    close: dict[str, Any],
    proof: dict[str, Any],
    *,
    tax_reserve: dict[str, Any] | None = None,
    disclosure_claim_id: str = "kpi:true_profit",
    shop: str | None = None,
) -> tuple[bytes, dict[str, Any]]:
    """Build deterministic in-memory ZIP bytes + metadata without touching disk."""
    all_blobs, manifest = _assemble_packet_artifacts(
        close,
        proof,
        tax_reserve=tax_reserve,
        disclosure_claim_id=disclosure_claim_id,
        shop=shop,
    )
    zip_bytes = _build_deterministic_zip_bytes(all_blobs)
    meta: dict[str, Any] = {
        "packet_version": manifest["packet_version"],
        "shop": manifest["shop"],
        "date": manifest["date"],
        "packet_merkle_root": manifest["packet_merkle_root"],
        "vcp": manifest["vcp"],
        "disclosure_claim_id": manifest["disclosure_claim_id"],
        "ledger_summary": manifest["ledger_summary"],
        "file_count": manifest["file_count"],
        "total_bytes": sum(len(b) for b in all_blobs.values()),
        "files": manifest["files"],
        "manifest": manifest,
        "manifest_sha256": sha256_bytes(all_blobs["manifest.json"]),
        "out_dir": None,
        "zip_path": None,
        "zip_sha256": sha256_bytes(zip_bytes),
        "zip_size_bytes": len(zip_bytes),
        "deterministic": True,
        "offline": True,
        "free": True,
    }
    return zip_bytes, meta


def _verify_blobs(
    *,
    target: str,
    target_kind: str,
    blobs: dict[str, bytes],
    pre_checks: list[dict[str, Any]] | None = None,
    expected_chain_hash: str | None = None,
) -> dict[str, Any]:
    """Run all 5 independent verification layers over an in-memory map of packet files."""
    checks: list[dict[str, Any]] = list(pre_checks or [])
    tampered_files: list[str] = []
    missing_files: list[str] = []
    unexpected_files: list[str] = []

    def _add(name: str, ok: bool, detail: str) -> None:
        checks.append({"name": name, "ok": bool(ok), "detail": detail})

    if "manifest.json" not in blobs:
        missing_files.append("manifest.json")
        _add("manifest_valid", False, "missing manifest.json")
        return {
            "verified": False,
            "target": target,
            "target_kind": target_kind,
            "packet_version": "",
            "shop": "",
            "date": "",
            "packet_merkle_root": "",
            "vcp": {},
            "checks": checks,
            "tampered_files": tampered_files,
            "missing_files": missing_files,
            "unexpected_files": unexpected_files,
            "summary": "TAMPERED / FAILED (missing manifest.json)",
        }

    try:
        manifest = json.loads(blobs["manifest.json"].decode("utf-8"))
    except Exception as exc:
        tampered_files.append("manifest.json")
        _add("manifest_valid", False, f"corrupt manifest.json: {exc}")
        return {
            "verified": False,
            "target": target,
            "target_kind": target_kind,
            "packet_version": "",
            "shop": "",
            "date": "",
            "packet_merkle_root": "",
            "vcp": {},
            "checks": checks,
            "tampered_files": tampered_files,
            "missing_files": missing_files,
            "unexpected_files": unexpected_files,
            "summary": "TAMPERED / FAILED (corrupt manifest.json)",
        }

    if not isinstance(manifest, dict):
        tampered_files.append("manifest.json")
        _add("manifest_valid", False, "manifest.json root must be a JSON object")
        return {
            "verified": False,
            "target": target,
            "target_kind": target_kind,
            "packet_version": "",
            "shop": "",
            "date": "",
            "packet_merkle_root": "",
            "vcp": {},
            "checks": checks,
            "tampered_files": tampered_files,
            "missing_files": missing_files,
            "unexpected_files": unexpected_files,
            "summary": "TAMPERED / FAILED (manifest.json must be JSON object)",
        }

    packet_version = str(manifest.get("packet_version") or "")
    shop = str(manifest.get("shop") or "")
    close_date = str(manifest.get("date") or "")
    expected_merkle_root = str(manifest.get("packet_merkle_root") or "")
    manifest_vcp = _as_dict(manifest.get("vcp"))
    manifest_files_raw = manifest.get("files")

    manifest_entries: list[dict[str, Any]] = []
    manifest_errors: list[str] = []
    if packet_version != PACKET_VERSION:
        manifest_errors.append(f"unexpected packet_version={packet_version!r}")
    if not isinstance(manifest_files_raw, list) or not manifest_files_raw:
        manifest_errors.append("manifest.files must be a non-empty list")
    else:
        seen_paths: set[str] = set()
        for entry in manifest_files_raw:
            if not isinstance(entry, dict):
                manifest_errors.append("non-object entry in manifest.files")
                continue
            rel = str(entry.get("path") or "")
            if not _is_safe_rel_path(rel) or rel == "manifest.json":
                manifest_errors.append(f"unsafe manifest path: {rel!r}")
                continue
            if rel in seen_paths:
                manifest_errors.append(f"duplicate manifest path: {rel}")
                continue
            if not _is_non_neg_int(entry.get("bytes")):
                manifest_errors.append(f"invalid byte count for {rel}")
                continue
            sha = str(entry.get("sha256") or "")
            if len(sha) != 64:
                manifest_errors.append(f"invalid sha256 for {rel}")
                continue
            seen_paths.add(rel)
            manifest_entries.append({"path": rel, "bytes": int(entry["bytes"]), "sha256": sha})
        paths_list = [str(e["path"]) for e in manifest_entries]
        if paths_list != sorted(paths_list):
            manifest_errors.append("manifest.files paths are not sorted")
        for req in _REQUIRED_PACKET_FILES:
            if req not in seen_paths:
                manifest_errors.append(f"required file absent from manifest: {req}")

    _add(
        "manifest_valid",
        not manifest_errors,
        f"version={packet_version} files={len(manifest_entries)}"
        if not manifest_errors
        else "; ".join(manifest_errors[:5]),
    )

    # 1. File size + SHA-256 verification & unexpected file detection
    live_records: list[dict[str, Any]] = []
    for entry in manifest_entries:
        rel = str(entry["path"])
        if rel not in blobs:
            missing_files.append(rel)
            continue
        raw = blobs[rel]
        actual_sha = sha256_bytes(raw)
        actual_size = len(raw)
        live_records.append({"path": rel, "bytes": actual_size, "sha256": actual_sha})
        if actual_size != int(entry["bytes"]) or actual_sha != str(entry["sha256"]):
            tampered_files.append(rel)

    listed_set = {str(e["path"]) for e in manifest_entries}
    for rel in sorted(blobs.keys()):
        if rel != "manifest.json" and rel not in listed_set:
            unexpected_files.append(rel)

    tampered_files.sort()
    missing_files.sort()
    unexpected_files.sort()

    files_ok = (
        bool(manifest_entries)
        and not tampered_files
        and not missing_files
        and not unexpected_files
    )
    if files_ok:
        files_detail = f"all {len(manifest_entries)} files match exact byte size and SHA-256"
    else:
        parts: list[str] = []
        if missing_files:
            parts.append(f"missing={','.join(missing_files)}")
        if tampered_files:
            parts.append(f"tampered={','.join(tampered_files)}")
        if unexpected_files:
            parts.append(f"unexpected={','.join(unexpected_files)}")
        files_detail = "; ".join(parts) or "manifest has no file entries"
    _add("manifest_files", files_ok, files_detail)

    # 2. RFC-6962 packet_merkle_root
    recomputed_manifest_root = merkle_root(
        [hash_leaf(canonical_json(e)) for e in manifest_entries]
    )
    live_root = (
        merkle_root([hash_leaf(canonical_json(r)) for r in live_records])
        if len(live_records) == len(manifest_entries) and manifest_entries
        else ""
    )
    merkle_ok = (
        bool(expected_merkle_root)
        and recomputed_manifest_root == expected_merkle_root
        and live_root == expected_merkle_root
    )
    _add(
        "packet_merkle_root",
        merkle_ok,
        f"root={recomputed_manifest_root[:16]} ({len(manifest_entries)} leaves)"
        if merkle_ok
        else (
            f"expected={expected_merkle_root[:16]} "
            f"manifest_root={recomputed_manifest_root[:16]} live_root={live_root[:16]}"
        ),
    )

    def _load_json_blob(rel: str) -> dict[str, Any] | None:
        raw_bytes = blobs.get(rel)
        if raw_bytes is None:
            return None
        try:
            loaded = json.loads(raw_bytes.decode("utf-8"))
            return loaded if isinstance(loaded, dict) else None
        except Exception:
            return None

    close_data = _load_json_blob("close.json")
    proof_data = _load_json_blob("proof.json")
    disclosure_data = _load_json_blob("disclosure_proof.json")
    journal_data = _load_json_blob("ledger/journal.json")

    # 3. RFC-8785 JCS close_digest
    if close_data is None or proof_data is None:
        _add("close_digest", False, "close.json or proof.json missing/unreadable")
    else:
        computed_close_digest = compute_close_digest(close_data)
        proof_close_digest = str(proof_data.get("close_digest") or "")
        manifest_close_digest = str(manifest_vcp.get("close_digest") or "")
        embedded_proof = close_data.get("proof")
        embedded_ok = True
        if isinstance(embedded_proof, dict) and embedded_proof.get("close_digest"):
            embedded_ok = str(embedded_proof.get("close_digest")) == computed_close_digest
        digest_ok = (
            bool(proof_close_digest)
            and computed_close_digest == proof_close_digest
            and computed_close_digest == manifest_close_digest
            and embedded_ok
        )
        _add(
            "close_digest",
            digest_ok,
            f"computed={computed_close_digest[:16]} proof={proof_close_digest[:16]} manifest={manifest_close_digest[:16]}",
        )

    # 4. VCP proof internal Merkle roots & chain hash
    if proof_data is None or close_data is None:
        _add("vcp_proof_integrity", False, "proof.json or close.json missing/unreadable")
    else:
        vcp_issues: list[str] = []
        ev_root = str(proof_data.get("evidence_root") or "")
        in_root = str(proof_data.get("inputs_root") or "")
        p_digest = str(proof_data.get("close_digest") or "")
        p_prev = str(proof_data.get("chain_prev") or GENESIS_CHAIN)
        p_chain = str(proof_data.get("chain_hash") or "")

        if ev_root != str(manifest_vcp.get("evidence_root") or ""):
            vcp_issues.append("evidence_root != manifest.vcp")
        if in_root != str(manifest_vcp.get("inputs_root") or ""):
            vcp_issues.append("inputs_root != manifest.vcp")
        if p_prev != str(manifest_vcp.get("chain_prev") or ""):
            vcp_issues.append("chain_prev != manifest.vcp")
        if p_chain != str(manifest_vcp.get("chain_hash") or ""):
            vcp_issues.append("chain_hash != manifest.vcp")

        claims_raw = proof_data.get("claims")
        raw_cc = proof_data.get("claim_count")
        cc_arg = raw_cc if _is_non_neg_int(raw_cc) else None
        if isinstance(claims_raw, list):
            recomputed_ev = merkle_root([hash_leaf(canonical_json(c)) for c in claims_raw])
            if recomputed_ev != ev_root:
                vcp_issues.append("recomputed claims evidence_root mismatch")
            if cc_arg is None or cc_arg != len(claims_raw):
                vcp_issues.append(f"claim_count ({raw_cc}) != len(claims) ({len(claims_raw)})")

        in_manifest_raw = proof_data.get("input_manifest")
        raw_fc = proof_data.get("input_files_count")
        fc_arg = raw_fc if _is_non_neg_int(raw_fc) else None
        if isinstance(in_manifest_raw, list):
            recomputed_in = merkle_root([hash_leaf(canonical_json(e)) for e in in_manifest_raw])
            if recomputed_in != in_root:
                vcp_issues.append("recomputed input_manifest inputs_root mismatch")
            if fc_arg is None or fc_arg != len(in_manifest_raw):
                vcp_issues.append(f"input_files_count ({raw_fc}) != len(input_manifest) ({len(in_manifest_raw)})")

        recomputed_chain = compute_chain_hash(
            p_prev,
            p_digest,
            ev_root,
            in_root,
            str(proof_data.get("shop", close_data.get("shop", ""))),
            str(proof_data.get("date", close_data.get("date", ""))),
            claim_count=int(cc_arg) if cc_arg is not None else None,
            input_files_count=int(fc_arg) if fc_arg is not None else None,
        )
        if not p_chain or recomputed_chain != p_chain:
            vcp_issues.append("chain_hash recomputation mismatch")

        _add(
            "vcp_proof_integrity",
            not vcp_issues,
            f"evidence_root={ev_root[:16]} chain_hash={p_chain[:16]}"
            if not vcp_issues
            else "; ".join(vcp_issues),
        )
        if expected_chain_hash is not None:
            _add(
                "external_anchor",
                bool(p_chain) and p_chain == expected_chain_hash,
                f"expected={expected_chain_hash[:16]} actual={p_chain[:16]}",
            )

    # 5. Selective-disclosure Merkle inclusion proof
    if disclosure_data is None or proof_data is None:
        _add("disclosure_merkle_proof", False, "disclosure_proof.json or proof.json missing/unreadable")
    else:
        claim = disclosure_data.get("claim")
        disc_root = str(disclosure_data.get("evidence_root") or "")
        proof_ev_root = str(proof_data.get("evidence_root") or "")
        manifest_ev_root = str(manifest_vcp.get("evidence_root") or "")
        if not isinstance(claim, dict):
            _add("disclosure_merkle_proof", False, "disclosure_proof.json missing claim object")
        else:
            disc_res = verify_claim_disclosure(disclosure_data)
            anchor_ok = (
                bool(disc_root)
                and disc_root == proof_ev_root
                and disc_root == manifest_ev_root
            )
            disc_digest = str(disclosure_data.get("close_digest") or "")
            digest_match = not disc_digest or disc_digest == str(proof_data.get("close_digest") or "")
            disc_ok = bool(disc_res.get("verified")) and anchor_ok and digest_match
            path_len = len(disclosure_data.get("merkle_path") or [])
            claim_id = str(claim.get("claim_id") or "")
            _add(
                "disclosure_merkle_proof",
                disc_ok,
                f"claim={claim_id} depth={path_len} root={disc_root[:16]}"
                if disc_ok
                else (
                    f"claim={claim_id} leaf_ok={disc_res.get('leaf_hash_ok')} "
                    f"merkle_ok={disc_res.get('merkle_inclusion_ok')} "
                    f"anchor_ok={anchor_ok} digest_match={digest_match}"
                ),
            )

    # 6. Double-entry general ledger integer-cent balance
    if journal_data is None:
        _add("ledger_double_entry_balance", False, "ledger/journal.json missing/unreadable")
    else:
        entries = journal_data.get("entries")
        ledger_issues: list[str] = []
        sum_debits = 0
        sum_credits = 0
        if not isinstance(entries, list):
            ledger_issues.append("journal.entries is not a list")
        else:
            for idx, item in enumerate(entries):
                if not isinstance(item, dict):
                    ledger_issues.append(f"entry[{idx}] is not an object")
                    continue
                dc = item.get("debit_cents")
                cc = item.get("credit_cents")
                if not _is_non_neg_int(dc) or not _is_non_neg_int(cc):
                    ledger_issues.append(f"entry[{idx}] has invalid debit_cents/credit_cents")
                    continue
                if "debit_usd" in item:
                    d_usd = item["debit_usd"]
                    if (
                        isinstance(d_usd, bool)
                        or not isinstance(d_usd, (int, float))
                        or round(float(d_usd), 2) != round(int(dc) / 100.0, 2)
                    ):
                        ledger_issues.append(f"entry[{idx}] debit_usd disagrees with debit_cents")
                if "credit_usd" in item:
                    c_usd = item["credit_usd"]
                    if (
                        isinstance(c_usd, bool)
                        or not isinstance(c_usd, (int, float))
                        or round(float(c_usd), 2) != round(int(cc) / 100.0, 2)
                    ):
                        ledger_issues.append(f"entry[{idx}] credit_usd disagrees with credit_cents")
                sum_debits += int(dc)
                sum_credits += int(cc)

            if sum_debits != sum_credits:
                ledger_issues.append(f"debits ({sum_debits}) != credits ({sum_credits})")
            if journal_data.get("total_debits_cents") != sum_debits:
                ledger_issues.append(
                    f"total_debits_cents ({journal_data.get('total_debits_cents')}) != sum ({sum_debits})"
                )
            if journal_data.get("total_credits_cents") != sum_credits:
                ledger_issues.append(
                    f"total_credits_cents ({journal_data.get('total_credits_cents')}) != sum ({sum_credits})"
                )
            if journal_data.get("balanced") is not True:
                ledger_issues.append("journal.balanced is not True")
            if journal_data.get("entry_count") != len(entries):
                ledger_issues.append(
                    f"entry_count ({journal_data.get('entry_count')}) != len(entries) ({len(entries)})"
                )

            manifest_ledger = manifest.get("ledger_summary")
            if isinstance(manifest_ledger, dict):
                if manifest_ledger.get("total_debits_cents") != sum_debits:
                    ledger_issues.append("manifest.ledger_summary.total_debits_cents mismatch")
                if manifest_ledger.get("total_credits_cents") != sum_credits:
                    ledger_issues.append("manifest.ledger_summary.total_credits_cents mismatch")
                if manifest_ledger.get("balanced") is not True:
                    ledger_issues.append("manifest.ledger_summary.balanced is not True")

            vcp_anchor = journal_data.get("vcp_anchor")
            if isinstance(vcp_anchor, dict) and proof_data is not None:
                if str(vcp_anchor.get("close_digest") or "") != str(proof_data.get("close_digest") or ""):
                    ledger_issues.append("journal.vcp_anchor.close_digest mismatch")
                if str(vcp_anchor.get("evidence_root") or "") != str(proof_data.get("evidence_root") or ""):
                    ledger_issues.append("journal.vcp_anchor.evidence_root mismatch")

        _add(
            "ledger_double_entry_balance",
            not ledger_issues,
            f"balanced=True debits={sum_debits}c credits={sum_credits}c entries={len(entries) if isinstance(entries, list) else 0}"
            if not ledger_issues
            else "; ".join(ledger_issues[:5]),
        )

    trust_scope = "externally_anchored" if expected_chain_hash is not None else "self_consistent_bundle_only"
    verified = all(bool(c["ok"]) for c in checks)
    passed_n = sum(1 for c in checks if c["ok"])
    failed_names = [str(c["name"]) for c in checks if not c["ok"]]
    summary = (
        f"VERIFIED ({passed_n}/{len(checks)} checks passed | merkle {expected_merkle_root[:12]} | "
        f"close {str(manifest_vcp.get('close_digest') or '')[:12]})"
        if verified
        else f"TAMPERED / FAILED ({len(failed_names)}/{len(checks)} failed: {', '.join(failed_names)})"
    )
    return {
        "verified": verified,
        "target": target,
        "target_kind": target_kind,
        "packet_version": packet_version,
        "shop": shop,
        "date": close_date,
        "packet_merkle_root": expected_merkle_root,
        "vcp": manifest_vcp,
        "trust_scope": trust_scope,
        "checks": checks,
        "tampered_files": tampered_files,
        "missing_files": missing_files,
        "unexpected_files": unexpected_files,
        "summary": summary,
    }


def _load_directory_blobs(root: Path) -> tuple[dict[str, bytes], list[dict[str, Any]]]:
    resolved_root = root.resolve()
    blobs: dict[str, bytes] = {}
    safety_issues: list[str] = []
    for p in sorted(resolved_root.rglob("*"), key=lambda x: x.relative_to(resolved_root).as_posix()):
        rel = p.relative_to(resolved_root).as_posix()
        if "__pycache__" in Path(rel).parts:
            continue
        if p.is_symlink():
            safety_issues.append(f"symlink rejected: {rel}")
            continue
        if not p.is_file():
            continue
        try:
            p.resolve().relative_to(resolved_root)
        except ValueError:
            safety_issues.append(f"path escapes packet root: {rel}")
            continue
        blobs[rel] = p.read_bytes()

    pre_checks: list[dict[str, Any]] = []
    if safety_issues:
        pre_checks.append(
            {
                "name": "directory_path_safety",
                "ok": False,
                "detail": "; ".join(safety_issues[:5]),
            }
        )
    return blobs, pre_checks


def _load_zip_blobs(zip_file: Path) -> tuple[dict[str, bytes] | None, list[dict[str, Any]]]:
    """Read ZIP members purely in memory with strict zip-slip, symlink, and size guards."""
    blobs: dict[str, bytes] = {}
    safety_issues: list[str] = []
    seen_names: set[str] = set()
    total_size = 0

    try:
        with zipfile.ZipFile(zip_file, mode="r") as zf:
            infos = zf.infolist()
            for info in infos:
                name = info.filename
                if info.is_dir():
                    clean_dir = name.rstrip("/")
                    if clean_dir and not _is_safe_rel_path(clean_dir):
                        safety_issues.append(f"unsafe zip directory entry: {name!r}")
                    continue
                if not _is_safe_rel_path(name):
                    safety_issues.append(f"unsafe zip path (zip-slip blocked): {name!r}")
                    continue
                if name in seen_names:
                    safety_issues.append(f"duplicate zip member: {name}")
                    continue
                mode = (info.external_attr >> 16) & 0o170000
                if stat.S_ISLNK(mode):
                    safety_issues.append(f"symlink rejected in zip: {name}")
                    continue
                if info.file_size > _MAX_ZIP_FILE_BYTES:
                    safety_issues.append(f"zip member exceeds size limit: {name} ({info.file_size}B)")
                    continue
                total_size += info.file_size
                if total_size > _MAX_ZIP_TOTAL_BYTES:
                    safety_issues.append(f"zip total uncompressed size exceeds limit ({total_size}B)")
                    break
                seen_names.add(name)

            if safety_issues:
                return None, [
                    {
                        "name": "zip_path_safety",
                        "ok": False,
                        "detail": "; ".join(safety_issues[:5]),
                    }
                ]

            for info in infos:
                if info.is_dir():
                    continue
                data = zf.read(info)
                if len(data) > _MAX_ZIP_FILE_BYTES:
                    return None, [
                        {
                            "name": "zip_path_safety",
                            "ok": False,
                            "detail": f"decompressed member exceeds limit: {info.filename}",
                        }
                    ]
                blobs[info.filename] = data
    except (zipfile.BadZipFile, OSError, RuntimeError) as exc:
        return None, [
            {
                "name": "zip_readable",
                "ok": False,
                "detail": f"failed to read zip archive: {exc}",
            }
        ]

    return blobs, [
        {
            "name": "zip_path_safety",
            "ok": True,
            "detail": f"validated {len(blobs)} zip entries (no traversal/symlinks)",
        }
    ]


def verify_audit_packet(
    target: str | Path,
    expected_chain_hash: str | None = None,
) -> dict[str, Any]:
    """Independently verify an Omni-One audit packet directory or `.zip` archive."""
    p = Path(target)
    target_str = str(target)
    if not p.exists():
        return {
            "verified": False,
            "target": target_str,
            "target_kind": "missing",
            "packet_version": "",
            "shop": "",
            "date": "",
            "packet_merkle_root": "",
            "vcp": {},
            "checks": [{"name": "target_exists", "ok": False, "detail": f"path not found: {target_str}"}],
            "tampered_files": [],
            "missing_files": [],
            "unexpected_files": [],
            "summary": f"TAMPERED / FAILED (target not found: {target_str})",
        }

    if p.is_dir():
        blobs, pre_checks = _load_directory_blobs(p)
        return _verify_blobs(
            target=target_str,
            target_kind="directory",
            blobs=blobs,
            pre_checks=pre_checks,
            expected_chain_hash=expected_chain_hash,
        )

    if p.is_file() and (p.suffix.lower() == ".zip" or zipfile.is_zipfile(p)):
        zip_blobs, pre_checks = _load_zip_blobs(p)
        if zip_blobs is None:
            failed = [str(c["name"]) for c in pre_checks if not c["ok"]]
            return {
                "verified": False,
                "target": target_str,
                "target_kind": "zip",
                "packet_version": "",
                "shop": "",
                "date": "",
                "packet_merkle_root": "",
                "vcp": {},
                "checks": pre_checks,
                "tampered_files": [],
                "missing_files": [],
                "unexpected_files": [],
                "summary": f"TAMPERED / FAILED ({', '.join(failed) or 'invalid zip'})",
            }
        return _verify_blobs(
            target=target_str,
            target_kind="zip",
            blobs=zip_blobs,
            pre_checks=pre_checks,
            expected_chain_hash=expected_chain_hash,
        )

    return {
        "verified": False,
        "target": target_str,
        "target_kind": "invalid",
        "packet_version": "",
        "shop": "",
        "date": "",
        "packet_merkle_root": "",
        "vcp": {},
        "checks": [
            {
                "name": "target_valid",
                "ok": False,
                "detail": f"target must be a directory or .zip archive: {target_str}",
            }
        ],
        "tampered_files": [],
        "missing_files": [],
        "unexpected_files": [],
        "summary": f"TAMPERED / FAILED (unsupported target: {target_str})",
    }


def render_audit_packet_terminal(result: dict[str, Any]) -> str:
    """Render a crisp ASCII/UTF-8 terminal summary for a build or verification result."""
    bar = "=" * 72
    sep = "-" * 72

    # Verification result rendering
    if "checks" in result:
        verified = bool(result.get("verified"))
        status = "PASS — CRYPTOGRAPHICALLY VERIFIED" if verified else "FAIL — TAMPER / INTEGRITY ERROR"
        vcp = _as_dict(result.get("vcp"))
        lines: list[str] = [
            bar,
            f"OMNI-ONE AUDIT PACKET VERIFICATION | {status}",
            bar,
            f"  Target:             {result.get('target', '')}",
            f"  Packet Version:     {result.get('packet_version', '')}",
            f"  Shop / Date:        {result.get('shop', '')} ({result.get('date', '')})",
            f"  Packet Merkle Root: {result.get('packet_merkle_root', '')}",
            f"  Close Digest:       {vcp.get('close_digest', '')}",
            f"  Evidence Root:      {vcp.get('evidence_root', '')}",
            "",
            "CHECKS",
            sep,
        ]
        for chk in result.get("checks") or []:
            if not isinstance(chk, dict):
                continue
            tag = "[PASS]" if chk.get("ok") else "[FAIL]"
            lines.append(f"  {tag} {str(chk.get('name', '')):<28} {chk.get('detail', '')}")
        for label, key in (
            ("Missing Files", "missing_files"),
            ("Tampered Files", "tampered_files"),
            ("Unexpected Files", "unexpected_files"),
        ):
            vals = result.get(key) or []
            if vals:
                lines.append(f"  ! {label}: {', '.join(str(v) for v in vals)}")
        lines.extend([sep, f"  {result.get('summary', '')}", bar])
        return "\n".join(lines) + "\n"

    # Build result rendering
    shop = str(result.get("shop") or "our shop")
    close_date = str(result.get("date") or "")
    vcp = _as_dict(result.get("vcp"))
    ledger = _as_dict(result.get("ledger_summary"))
    files = list(result.get("files") or [])
    debits_usd = float(ledger.get("total_debits_usd", 0.0) or 0.0)
    credits_usd = float(ledger.get("total_credits_usd", 0.0) or 0.0)
    balanced_lbl = "BALANCED" if ledger.get("balanced") else "UNBALANCED"

    lines = [
        bar,
        f"OMNI-ONE SELF-VERIFYING AUDIT PACKET | {shop} ({close_date})",
        bar,
        f"  Packet Version:     {result.get('packet_version', PACKET_VERSION)}",
        f"  Packet Merkle Root: {result.get('packet_merkle_root', '')}",
        f"  Disclosed Claim:    {result.get('disclosure_claim_id', '')}",
        f"  Double-Entry GL:    {balanced_lbl} | Debits ${debits_usd:,.2f} == Credits ${credits_usd:,.2f} "
        f"({int(ledger.get('entry_count', 0) or 0)} entries)",
        "",
        "VCP CRYPTOGRAPHIC ANCHORS",
        sep,
        f"  close_digest : {vcp.get('close_digest', '')}",
        f"  evidence_root: {vcp.get('evidence_root', '')}",
        f"  inputs_root  : {vcp.get('inputs_root', '')}",
        f"  chain_hash   : {vcp.get('chain_hash', '')}",
        "",
        f"INCLUDED FILES ({len(files)} + manifest.json)",
        sep,
    ]
    for entry in files:
        if not isinstance(entry, dict):
            continue
        lines.append(
            f"  {str(entry.get('path', '')):<26} {int(entry.get('bytes', 0) or 0):>8} B  "
            f"sha256:{str(entry.get('sha256', ''))[:16]}..."
        )
    lines.extend(["", "ARTIFACTS & VERIFICATION", sep])
    if result.get("out_dir"):
        lines.append(f"  Directory : {result['out_dir']}")
    if result.get("zip_path"):
        lines.append(f"  ZIP File  : {result['zip_path']}")
    if result.get("zip_sha256"):
        lines.append(
            f"  ZIP SHA256: {result['zip_sha256']} ({int(result.get('zip_size_bytes', 0) or 0):,} B)"
        )
    lines.extend(
        [
            "  Verify    : python3 verify.py  (zero installs, 100% offline)",
            bar,
        ]
    )
    return "\n".join(lines) + "\n"


__all__ = [
    "PACKET_VERSION",
    "build_audit_packet",
    "build_audit_packet_zip_bytes",
    "render_audit_packet_terminal",
    "render_standalone_verifier_py",
    "verify_audit_packet",
]
