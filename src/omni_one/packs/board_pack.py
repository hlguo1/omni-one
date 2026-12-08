"""
Deterministic 8-Engine Board Deck & Investor Governance Orchestrator (`boardpack-1.0`).
=======================================================================================
Institutional board-ready governance packet orchestrator for Omni-One v4.0.0: executes
all 8 canonical deterministic financial, SaaS, liquidity, equity, credit, treasury,
ASC 606 revenue recognition, and multi-entity consolidation engines live in a single
offline `$0` pass, seals every pillar's cryptographic root into an RFC-6962 binary
Merkle-of-Merkles provenance chain (`board_pack_merkle_root`), computes a transparent
100-point weighted Board Readiness Score & Grade (`A`/`B`/`C`/`D`/`F`), ranks
dollar-quantified Board Resolutions deterministically, and renders both GitHub-flavored
Markdown and a Zero-CDN, Strict-CSP Printable HTML Executive Board Packet.

Orchestrated 8 Canonical Pillars (Weighted 100-Point Rubric):
  1. `financial_statements`       (15 pts) — GAAP 3-Statement Financials & 4-Way Tie-Out
  2. `subscription_metrics`       (12 pts) — Recurring Revenue MRR/ARR, NRR/GRR & Dunning
  3. `cash_runway`                (13 pts) — Working-Capital Cash Runway & Liquidity Survival
  4. `cap_table`                  (12 pts) — Cap Table, SAFE/Note Dilution & Founder Control
  5. `debt_covenants`             (15 pts) — Debt Schedule, Bank Covenants & SOFR Stress Test
  6. `treasury_sweep`             (11 pts) — Corporate Treasury, FDIC Safety & T-Bill Yield
  7. `rev_rec`                    (11 pts) — ASC 606 Deferred Revenue Waterfall & Audit Readiness
  8. `intercompany_consolidation` (11 pts) — Multi-Entity Elimination, Consolidation & FX CTA
  Total Max Points: 15 + 12 + 13 + 12 + 15 + 11 + 11 + 11 = 100 pts (verified every run).

Design guarantees:
- Pure Python stdlib-only (plus internal pure-stdlib Omni-One packs), offline, `$0` LLM spend.
- Pure sidecar: deep-copies `board_payload` immediately and NEVER mutates caller inputs.
- Python 3.10-3.12 compatible (`datetime.now(timezone.utc)`), zero `# type: ignore`.
- Cryptographic RFC-6962 Merkle-of-Merkles (`0x00` leaf / `0x01` internal node) over all
  8 canonical pillar commitments (5 native `*_merkle_root` + 3 deterministic RFC-6962
  canonical SHA-256 digests excluding volatile timestamps) with `O(log N)` inclusion proofs.
- Zero-CDN, Strict-CSP (`default-src 'none'; style-src 'unsafe-inline'; img-src data:;`)
  printable HTML executive packet with inline SVG 8-pillar Governance Scorecard chart.
"""
from __future__ import annotations

import copy
import hashlib
import html
import json
import math
import re
from datetime import datetime, timezone
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation
from typing import Any

from omni_one.packs.cap_table import demo_cap_table_payload, simulate_cap_table
from omni_one.packs.cash_runway import make_demo_runway_scenario, simulate_cash_runway
from omni_one.packs.debt_covenants import audit_debt_covenants, demo_debt_covenants_payload
from omni_one.packs.financial_statements import (
    build_financial_statements,
    make_demo_financial_period,
)
from omni_one.packs.intercompany_consolidation import (
    consolidate_intercompany,
    demo_intercompany_payload,
)
from omni_one.packs.rev_rec import demo_rev_rec_payload, run_rev_rec_waterfall
from omni_one.packs.subscription_metrics import (
    analyze_subscriptions,
    make_demo_subscription_ledger,
)
from omni_one.packs.treasury_sweep import (
    demo_treasury_sweep_payload,
    optimize_treasury_sweep,
)

SCHEMA_VERSION = "boardpack-1.0"
BOARD_PACK_SCHEMA_VERSION = SCHEMA_VERSION
BOARD_PACK_HTML_CSP = "default-src 'none'; style-src 'unsafe-inline'; img-src data:;"

PILLAR_ENGINE_IDS: tuple[str, ...] = (
    "financial_statements",
    "subscription_metrics",
    "cash_runway",
    "cap_table",
    "debt_covenants",
    "treasury_sweep",
    "rev_rec",
    "intercompany_consolidation",
)

PILLAR_WEIGHTS: dict[str, int] = {
    "financial_statements": 15,
    "subscription_metrics": 12,
    "cash_runway": 13,
    "cap_table": 12,
    "debt_covenants": 15,
    "treasury_sweep": 11,
    "rev_rec": 11,
    "intercompany_consolidation": 11,
}

BOARD_PACK_STATUSES: tuple[str, ...] = (
    "BOARD_READY",
    "ACTION_ITEMS_REQUIRED",
    "CRITICAL_GOVERNANCE_ALERT",
)

GOVERNANCE_GRADES: tuple[str, ...] = ("A", "B", "C", "D", "F")

RESOLUTION_SEVERITIES: tuple[str, ...] = ("CRITICAL", "HIGH", "MEDIUM", "INFO")

_SEVERITY_RANK: dict[str, int] = {sev: idx for idx, sev in enumerate(RESOLUTION_SEVERITIES)}

_PILLAR_META: dict[str, dict[str, str]] = {
    "financial_statements": {
        "name": "GAAP 3-Statement Financials",
        "short_name": "GAAP Financials",
        "category": "GAAP Financial Reporting",
        "color": "#2563eb",
        "owner": "CFO & Audit Committee",
    },
    "subscription_metrics": {
        "name": "Recurring Revenue & Retention",
        "short_name": "Subscriptions",
        "category": "SaaS & Recurring Revenue",
        "color": "#0891b2",
        "owner": "VP Revenue & RevOps",
    },
    "cash_runway": {
        "name": "Working-Capital Cash Runway",
        "short_name": "Cash Runway",
        "category": "Short-Term Liquidity",
        "color": "#059669",
        "owner": "CFO & Supply Chain Lead",
    },
    "cap_table": {
        "name": "Cap Table & Equity Governance",
        "short_name": "Cap Table",
        "category": "Equity & Dilution",
        "color": "#7c3aed",
        "owner": "CEO, General Counsel & Board",
    },
    "debt_covenants": {
        "name": "Debt Facilities & Bank Covenants",
        "short_name": "Debt Covenants",
        "category": "Credit & Covenant Risk",
        "color": "#dc2626",
        "owner": "CFO & Treasury Committee",
    },
    "treasury_sweep": {
        "name": "Corporate Treasury & FDIC Sweep",
        "short_name": "Treasury Sweep",
        "category": "Treasury & Counterparty Safety",
        "color": "#d97706",
        "owner": "CFO & Corporate Treasurer",
    },
    "rev_rec": {
        "name": "ASC 606 Revenue Recognition",
        "short_name": "ASC 606 RevRec",
        "category": "Revenue Accounting & Audit",
        "color": "#4f46e5",
        "owner": "Controller & Audit Committee",
    },
    "intercompany_consolidation": {
        "name": "Multi-Entity Consolidation & FX",
        "short_name": "Consolidation",
        "category": "Group Consolidation & FX",
        "color": "#0d9488",
        "owner": "Group Controller",
    },
}

_NATIVE_MERKLE_ROOT_FIELDS: dict[str, str] = {
    "cap_table": "cap_table_merkle_root",
    "debt_covenants": "debt_merkle_root",
    "treasury_sweep": "treasury_merkle_root",
    "rev_rec": "revrec_merkle_root",
    "intercompany_consolidation": "consolidation_merkle_root",
}

_VOLATILE_HASH_KEYS: frozenset[str] = frozenset(
    {"generated_at", "timestamp", "created_at", "rendered_html", "html_report"}
)

_DEFAULT_COMPANY_NAME = "Omni-One Holdings Inc."
_DEFAULT_QUARTER = "2026-Q4"
_DEFAULT_PREPARED_FOR = "Board of Directors & Institutional Investors"
_DEFAULT_DEMO_SEED = 42

_LEAF_PREFIX = b"\x00"
_NODE_PREFIX = b"\x01"
_EMPTY_MERKLE_ROOT = hashlib.sha256(b"OMNI-ONE:BOARDPACK:EMPTY").hexdigest()

_CENT = Decimal("0.01")
_HUNDRED = Decimal(100)
_HEX64_RE = re.compile(r"^[0-9a-f]{64}$")
_EXTERNAL_URL_RE = re.compile(r"(?:https?:)?//", re.IGNORECASE)
_JPEG_REF_RE = re.compile(r"\.jpe?g\b", re.IGNORECASE)
_DISALLOWED_HTML_TAG_RE = re.compile(r"<\s*(?:script|link|iframe|object|embed)\b", re.IGNORECASE)


# ---------------------------------------------------------------------------
# Sanitization, Decimal/Cent Formatting & Strict Validation Helpers
# ---------------------------------------------------------------------------


def _as_dict(value: Any) -> dict[str, Any]:
    return value if isinstance(value, dict) else {}


def _clean_single_line(text: Any) -> str:
    return " ".join(str(text or "").replace("\r", " ").replace("\n", " ").split())


def _md_escape(text: Any) -> str:
    return _clean_single_line(text).replace("|", "\\|")


def _esc(val: Any) -> str:
    return (
        html.escape("" if val is None else str(val), quote=True)
        .replace("\u2028", "&#8232;")
        .replace("\u2029", "&#8233;")
    )


def _is_hex64(value: Any) -> bool:
    return isinstance(value, str) and bool(_HEX64_RE.match(value))


def _parse_strict_bool(value: Any, name: str) -> bool:
    if not isinstance(value, bool):
        raise ValueError(f"{name} must be a bool, got {type(value).__name__}")
    return value


def _parse_non_empty_str(value: Any, name: str) -> str:
    if not isinstance(value, str):
        raise ValueError(f"{name} must be a non-empty string, got {type(value).__name__}")
    cleaned = _clean_single_line(value)
    if not cleaned:
        raise ValueError(f"{name} must not be empty or whitespace")
    return cleaned


def _to_decimal(value: Any) -> Decimal:
    if value is None or isinstance(value, bool):
        return Decimal(0)
    if isinstance(value, Decimal):
        return value if value.is_finite() else Decimal(0)
    if isinstance(value, int):
        return Decimal(value)
    if isinstance(value, float):
        if not math.isfinite(value):
            return Decimal(0)
        return Decimal(str(value))
    raw = str(value).strip().replace(",", "")
    if raw.startswith("$"):
        raw = raw[1:].strip()
    if not raw:
        return Decimal(0)
    try:
        dec = Decimal(raw)
    except (InvalidOperation, ValueError):
        return Decimal(0)
    return dec if dec.is_finite() else Decimal(0)


def _to_cents(value: Any) -> int:
    dec = _to_decimal(value)
    return int(dec.quantize(_CENT, rounding=ROUND_HALF_UP) * _HUNDRED)


def _int_cents(mapping: dict[str, Any], cents_key: str, usd_key: str | None = None) -> int:
    raw = mapping.get(cents_key)
    if isinstance(raw, int) and not isinstance(raw, bool):
        return raw
    if usd_key is not None and usd_key in mapping:
        return _to_cents(mapping.get(usd_key))
    return 0


def _cents_to_usd(cents: int) -> float:
    if cents == 0:
        return 0.0
    return float(Decimal(cents) / _HUNDRED)


def _fmt_usd(cents: int, *, signed: bool = False) -> str:
    abs_val = abs(Decimal(cents)) / _HUNDRED
    if signed:
        prefix = "+" if cents >= 0 else "-"
        return f"{prefix}${abs_val:,.2f}"
    prefix = "-" if cents < 0 else ""
    return f"{prefix}${abs_val:,.2f}"


def _fmt_pct(value: float | None) -> str:
    if value is None or not math.isfinite(value):
        return "N/A"
    return f"{value:.2f}%"


def _fmt_ratio(value: float | None) -> str:
    if value is None or not math.isfinite(value):
        return "N/A"
    return f"{value:.2f}x"


def _grade_for_score(score: int) -> str:
    """Map deterministic 0..100 Board Readiness Score to institutional letter grade A/B/C/D/F."""
    if score >= 90:
        return "A"
    if score >= 80:
        return "B"
    if score >= 70:
        return "C"
    if score >= 60:
        return "D"
    return "F"


# ---------------------------------------------------------------------------
# RFC-8785 JCS Canonicalization & RFC-6962 SHA-256 Merkle Primitives
# ---------------------------------------------------------------------------


def _jcs_normalize(obj: Any) -> Any:
    """RFC-8785 (JCS) compatible normalization for deterministic cross-runtime hashing."""
    if isinstance(obj, bool) or obj is None:
        return obj
    if isinstance(obj, Decimal):
        if obj == 0:
            return 0
        if obj == obj.to_integral_value() and abs(obj) < Decimal("1e15"):
            return int(obj)
        return float(obj)
    if isinstance(obj, float):
        if obj == 0.0:
            return 0
        if obj.is_integer() and abs(obj) < 1e15:
            return int(obj)
        return obj
    if isinstance(obj, dict):
        return {str(k): _jcs_normalize(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [_jcs_normalize(v) for v in obj]
    return obj


def _strip_volatile_fields(obj: Any) -> Any:
    """Recursively drop volatile timestamp/HTML keys before hashing legacy engine outputs."""
    if isinstance(obj, dict):
        return {
            str(k): _strip_volatile_fields(v)
            for k, v in obj.items()
            if str(k) not in _VOLATILE_HASH_KEYS
        }
    if isinstance(obj, (list, tuple)):
        return [_strip_volatile_fields(v) for v in obj]
    return obj


def _canonical_json(obj: Any) -> str:
    return json.dumps(
        _jcs_normalize(obj),
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
        default=str,
    )


def _hash_leaf(data: bytes | str) -> str:
    """RFC-6962 domain-separated Merkle leaf hash: SHA-256(0x00 || payload)."""
    raw = data.encode("utf-8") if isinstance(data, str) else data
    return hashlib.sha256(_LEAF_PREFIX + raw).hexdigest()


def _hash_node(left_hex: str, right_hex: str) -> str:
    """RFC-6962 domain-separated Merkle internal node hash: SHA-256(0x01 || left || right)."""
    return hashlib.sha256(
        _NODE_PREFIX + bytes.fromhex(left_hex) + bytes.fromhex(right_hex)
    ).hexdigest()


def _merkle_root(leaf_hashes: list[str]) -> str:
    """Compute binary RFC-6962 Merkle root from an ordered list of 64-hex leaf hashes."""
    if not leaf_hashes:
        return _EMPTY_MERKLE_ROOT
    level = list(leaf_hashes)
    while len(level) > 1:
        if len(level) % 2 == 1:
            level.append(level[-1])
        next_level: list[str] = []
        for idx in range(0, len(level), 2):
            next_level.append(_hash_node(level[idx], level[idx + 1]))
        level = next_level
    return level[0]


def _merkle_proof(leaf_hashes: list[str], index: int) -> list[dict[str, str]]:
    """Build O(log N) RFC-6962 Merkle inclusion proof path for leaf at `index`."""
    if not leaf_hashes or index < 0 or index >= len(leaf_hashes):
        raise IndexError(f"leaf index {index} out of range (n={len(leaf_hashes)})")
    path: list[dict[str, str]] = []
    level = list(leaf_hashes)
    idx = index
    while len(level) > 1:
        if len(level) % 2 == 1:
            level.append(level[-1])
        if idx % 2 == 0:
            path.append({"side": "right", "hash": level[idx + 1]})
        else:
            path.append({"side": "left", "hash": level[idx - 1]})
        next_level: list[str] = []
        for i in range(0, len(level), 2):
            next_level.append(_hash_node(level[i], level[i + 1]))
        level = next_level
        idx //= 2
    return path


def _verify_merkle_proof(leaf_hash: str, path: list[dict[str, str]], expected_root: str) -> bool:
    """Verify an RFC-6962 Merkle inclusion proof against `expected_root`."""
    if not _is_hex64(leaf_hash) or not _is_hex64(expected_root):
        return False
    cur = leaf_hash
    for step in path:
        if not isinstance(step, dict):
            return False
        side = step.get("side")
        sib = step.get("hash")
        if not _is_hex64(sib):
            return False
        if side == "right":
            cur = _hash_node(cur, str(sib))
        elif side == "left":
            cur = _hash_node(str(sib), cur)
        else:
            return False
    return cur == expected_root


def _derive_child_merkle_root(engine_id: str, engine_result: dict[str, Any]) -> tuple[str, str]:
    """Extract native 64-hex `*_merkle_root` or compute RFC-6962 canonical SHA-256 digest."""
    native_field = _NATIVE_MERKLE_ROOT_FIELDS.get(engine_id)
    if native_field is not None:
        native_val = engine_result.get(native_field)
        if _is_hex64(native_val):
            return str(native_val), f"native:{native_field}"

    cleaned = _strip_volatile_fields(engine_result)
    digest = _hash_leaf(
        _canonical_json(
            {
                "engine_id": engine_id,
                "schema_version": str(engine_result.get("schema_version") or ""),
                "payload": cleaned,
            }
        )
    )
    return digest, "derived:rfc6962_canonical_sha256"


# ---------------------------------------------------------------------------
# Deterministic Canonical Demo Payload
# ---------------------------------------------------------------------------


def demo_board_pack_payload() -> dict[str, Any]:
    """Return the complete deterministic 8-engine Board Pack demo payload.

    Populates `engine_inputs` with the canonical deterministic fixture for every
    pillar engine so callers can run the full demo out of the box or mutate any
    single engine input (e.g., by 1 cent) to test scenario sensitivity.
    """
    return {
        "company_name": _DEFAULT_COMPANY_NAME,
        "quarter": _DEFAULT_QUARTER,
        "prepared_for": _DEFAULT_PREPARED_FOR,
        "engine_inputs": {
            "financial_statements": make_demo_financial_period(
                seed=_DEFAULT_DEMO_SEED,
                shop=_DEFAULT_COMPANY_NAME,
            ),
            "subscription_metrics": make_demo_subscription_ledger(
                seed=_DEFAULT_DEMO_SEED,
                shop=_DEFAULT_COMPANY_NAME,
            ),
            "cash_runway": make_demo_runway_scenario(
                seed=_DEFAULT_DEMO_SEED,
                shop=_DEFAULT_COMPANY_NAME,
            ),
            "cap_table": demo_cap_table_payload(),
            "debt_covenants": demo_debt_covenants_payload(),
            "treasury_sweep": demo_treasury_sweep_payload(),
            "rev_rec": demo_rev_rec_payload(),
            "intercompany_consolidation": demo_intercompany_payload(),
        },
    }


# ---------------------------------------------------------------------------
# Per-Engine Live Execution Dispatchers
# ---------------------------------------------------------------------------


def _run_financial_statements(override: Any, *, company_name: str) -> tuple[dict[str, Any], bool]:
    if override is None:
        payload = make_demo_financial_period(seed=_DEFAULT_DEMO_SEED, shop=company_name)
        return build_financial_statements(payload, include_html=False, shop=company_name), False
    if not isinstance(override, dict):
        raise ValueError(
            f"engine_inputs.financial_statements must be a dict, got {type(override).__name__}"
        )
    return build_financial_statements(override, include_html=False, shop=company_name), True


def _run_subscription_metrics(override: Any, *, company_name: str) -> tuple[dict[str, Any], bool]:
    if override is None:
        records = make_demo_subscription_ledger(seed=_DEFAULT_DEMO_SEED, shop=company_name)
        return analyze_subscriptions(records, shop=company_name), False
    if isinstance(override, list):
        return analyze_subscriptions(override, shop=company_name), True
    if isinstance(override, dict):
        gm_raw = override.get("gross_margin_pct", 65.0)
        period_raw = str(override.get("period_label") or "2026-11")
        return (
            analyze_subscriptions(
                override,
                gross_margin_pct=gm_raw,
                period_label=period_raw,
                shop=company_name,
            ),
            True,
        )
    raise ValueError(
        "engine_inputs.subscription_metrics must be a list of subscriber dicts or a dict, "
        f"got {type(override).__name__}"
    )


def _run_cash_runway(override: Any, *, company_name: str) -> tuple[dict[str, Any], bool]:
    if override is None:
        scenario = make_demo_runway_scenario(seed=_DEFAULT_DEMO_SEED, shop=company_name)
        return simulate_cash_runway(**scenario), False
    if not isinstance(override, dict):
        raise ValueError(f"engine_inputs.cash_runway must be a dict, got {type(override).__name__}")
    if "close" in override:
        allowed_keys = {
            "close",
            "opening_cash_usd",
            "horizon_days",
            "payout_lag_days",
            "supplier_terms",
            "fixed_bills",
            "tax_reserve",
            "quarterly_tax_day",
            "safety_buffer_usd",
            "shop",
        }
        unknown = sorted(set(override.keys()) - allowed_keys)
        if unknown:
            raise ValueError(
                f"engine_inputs.cash_runway has unsupported parameter(s): {', '.join(unknown)}"
            )
        kwargs = dict(override)
        kwargs["shop"] = company_name
        return simulate_cash_runway(**kwargs), True
    return simulate_cash_runway(override, shop=company_name), True


def _run_cap_table(override: Any, *, company_name: str) -> tuple[dict[str, Any], bool]:
    if override is None:
        return simulate_cap_table(demo=True, shop_name=company_name), False
    if not isinstance(override, dict):
        raise ValueError(f"engine_inputs.cap_table must be a dict, got {type(override).__name__}")
    return simulate_cap_table(override, demo=False, shop_name=company_name), True


def _run_debt_covenants(
    override: Any,
    *,
    company_name: str,
    quarter: str,
) -> tuple[dict[str, Any], bool]:
    if override is None:
        return audit_debt_covenants(demo=True, shop_name=company_name, period=quarter), False
    if not isinstance(override, dict):
        raise ValueError(
            f"engine_inputs.debt_covenants must be a dict, got {type(override).__name__}"
        )
    sofr_shock = override.get("sofr_shock_bps", 0)
    resolved_period = str(override.get("period") or quarter)
    return (
        audit_debt_covenants(
            override,
            demo=False,
            shop_name=company_name,
            period=resolved_period,
            sofr_shock_bps=sofr_shock,
        ),
        True,
    )


def _run_treasury_sweep(override: Any, *, company_name: str) -> tuple[dict[str, Any], bool]:
    if override is None:
        return optimize_treasury_sweep(demo=True, shop_name=company_name), False
    if not isinstance(override, dict):
        raise ValueError(
            f"engine_inputs.treasury_sweep must be a dict, got {type(override).__name__}"
        )
    return optimize_treasury_sweep(override, demo=False, shop_name=company_name), True


def _run_rev_rec(override: Any, *, company_name: str) -> tuple[dict[str, Any], bool]:
    if override is None:
        return run_rev_rec_waterfall(demo=True, shop_name=company_name), False
    if not isinstance(override, dict):
        raise ValueError(f"engine_inputs.rev_rec must be a dict, got {type(override).__name__}")
    return run_rev_rec_waterfall(override, demo=False, shop_name=company_name), True


def _run_intercompany(
    override: Any,
    *,
    company_name: str,
    quarter: str,
) -> tuple[dict[str, Any], bool]:
    if override is None:
        return (
            consolidate_intercompany(demo=True, group_name=company_name, period=quarter),
            False,
        )
    if not isinstance(override, dict):
        raise ValueError(
            f"engine_inputs.intercompany_consolidation must be a dict, got {type(override).__name__}"
        )
    resolved_period = str(override.get("period") or quarter)
    return (
        consolidate_intercompany(
            override,
            demo=False,
            group_name=company_name,
            period=resolved_period,
        ),
        True,
    )


# ---------------------------------------------------------------------------
# Per-Pillar Extraction, 100-Point Governance Rubric & Resolution Synthesis
# ---------------------------------------------------------------------------


def _make_criterion(criterion: str, earned: int, max_pts: int, detail: str) -> dict[str, Any]:
    return {
        "criterion": criterion,
        "earned": int(earned),
        "max": int(max_pts),
        "passed": int(earned) == int(max_pts),
        "detail": _clean_single_line(detail),
    }


def _make_resolution(
    *,
    resolution_id: str,
    pillar_id: str,
    severity: str,
    title: str,
    impact_usd_cents: int,
    recommended_motion: str,
    target_timeline: str,
    citation: str,
) -> dict[str, Any]:
    sev = severity.upper()
    if sev not in _SEVERITY_RANK:
        sev = "MEDIUM"
    cents = max(0, int(impact_usd_cents))
    return {
        "resolution_id": resolution_id,
        "pillar_id": pillar_id,
        "severity": sev,
        "severity_rank": _SEVERITY_RANK[sev],
        "title": _clean_single_line(title),
        "impact_usd_cents": cents,
        "impact_usd": _cents_to_usd(cents),
        "recommended_motion": _clean_single_line(recommended_motion),
        "owner": _PILLAR_META[pillar_id]["owner"],
        "target_timeline": _clean_single_line(target_timeline),
        "citation": _clean_single_line(citation),
    }


def _best_runway_term_relief(runway: dict[str, Any]) -> tuple[str | None, int, int]:
    """Return `(best_term, lift_cents, new_trough_cents)` for the best supplier-term relief."""
    active_terms = str(runway.get("supplier_terms") or "NET0")
    active_trough_c = _int_cents(runway, "trough_balance_cents", "trough_balance_usd")
    buffer_c = _int_cents(runway, "safety_buffer_cents", "safety_buffer_usd")
    what_if = _as_dict(runway.get("what_if_terms"))

    best: tuple[str, int, int] | None = None
    for term in ("NET15", "NET30", "SPLIT_50_50", "NET0"):
        if term == active_terms:
            continue
        row = _as_dict(what_if.get(term))
        if not row:
            continue
        cand_trough = _int_cents(row, "trough_balance_cents", "trough_balance_usd")
        lift = cand_trough - active_trough_c
        if lift <= 0:
            continue
        if best is None:
            best = (term, lift, cand_trough)
            continue
        _, best_lift, best_trough = best
        cand_ok = cand_trough >= buffer_c
        best_ok = best_trough >= buffer_c
        if (cand_ok and not best_ok) or (cand_ok == best_ok and lift > best_lift):
            best = (term, lift, cand_trough)
    if best is None:
        return None, 0, active_trough_c
    return best


def _evaluate_financial_statements(
    res: dict[str, Any],
    *,
    used_override: bool,
) -> tuple[dict[str, Any], dict[str, Any], list[dict[str, Any]]]:
    pillar_id = "financial_statements"
    max_pts = PILLAR_WEIGHTS[pillar_id]
    inc = _as_dict(res.get("income_statement"))
    bs = _as_dict(res.get("balance_sheet"))
    cf = _as_dict(res.get("cash_flow_statement"))
    ratios = _as_dict(res.get("ratios"))

    checks = {
        "balance_sheet_balanced": bool(res.get("balance_sheet_balanced")),
        "retained_earnings_reconciled": bool(res.get("retained_earnings_reconciled")),
        "cash_flow_reconciled": bool(res.get("cash_flow_reconciled")),
        "three_statement_tied_out": bool(res.get("three_statement_tied_out")),
    }
    verified = all(checks.values())

    net_rev_c = _int_cents(inc, "net_revenue_cents", "net_revenue_usd")
    gp_c = _int_cents(inc, "gross_profit_cents", "gross_profit_usd")
    ebitda_c = _int_cents(inc, "ebitda_cents", "ebitda_usd")
    net_inc_c = _int_cents(inc, "net_income_cents", "net_income_usd")
    ocf_c = _int_cents(cf, "operating_cash_flow_cents", "operating_cash_flow_usd")
    fcf_c = _int_cents(cf, "free_cash_flow_cents", "free_cash_flow_usd")
    end_cash_c = _int_cents(bs, "cash_cents", "cash_usd")
    tot_assets_c = _int_cents(bs, "total_assets_cents", "total_assets_usd")
    tot_equity_c = _int_cents(bs, "total_equity_cents", "total_equity_usd")
    cur_ratio = ratios.get("current_ratio")
    gross_margin_pct = float(ratios.get("gross_margin_pct") or 0.0)
    ebitda_margin_pct = float(ratios.get("ebitda_margin_pct") or 0.0)
    net_margin_pct = float(ratios.get("net_margin_pct") or 0.0)

    if not verified:
        status = "TIE_OUT_FAILURE"
    elif net_inc_c < 0 or ocf_c < 0 or (isinstance(cur_ratio, (int, float)) and cur_ratio < 1.0):
        status = "WATCH"
    else:
        status = "TIED_OUT_CLEAN"

    # Weighted 15-pt breakdown: 7 (tie-out) + 3 (profitability) + 3 (OCF+FCF) + 2 (liquidity) = 15
    tie_pts = 7 if verified else 0
    if net_inc_c > 0:
        prof_pts = 3
        prof_detail = f"Positive GAAP Net Income {_fmt_usd(net_inc_c)} ({net_margin_pct:.2f}%)"
    elif ebitda_c > 0:
        prof_pts = 1
        prof_detail = f"Positive EBITDA {_fmt_usd(ebitda_c)} but GAAP Net Loss {_fmt_usd(net_inc_c)}"
    else:
        prof_pts = 0
        prof_detail = f"Operating loss: EBITDA {_fmt_usd(ebitda_c)}, Net Income {_fmt_usd(net_inc_c)}"

    ocf_pts = 2 if ocf_c > 0 else 0
    fcf_pts = 1 if fcf_c > 0 else 0
    cf_pts = ocf_pts + fcf_pts
    cf_detail = f"OCF {_fmt_usd(ocf_c)}, FCF {_fmt_usd(fcf_c)}"

    if isinstance(cur_ratio, (int, float)) and cur_ratio >= 1.5:
        liq_pts = 2
        liq_detail = f"Current ratio {cur_ratio:.2f}x (>= 1.50x target)"
    elif isinstance(cur_ratio, (int, float)) and cur_ratio >= 1.0:
        liq_pts = 1
        liq_detail = f"Current ratio {cur_ratio:.2f}x (1.00x-1.49x watch band)"
    elif cur_ratio is None:
        liq_pts = 2
        liq_detail = "Zero current liabilities (unencumbered short-term liquidity)"
    else:
        liq_pts = 0
        liq_detail = f"Current ratio {float(cur_ratio):.2f}x (< 1.00x working-capital deficit)"

    breakdown = [
        _make_criterion(
            "4-Way GAAP Tie-Out (BS/RE/CF/Cross-Tie)",
            tie_pts,
            7,
            "All 4 GAAP tie-out identities verified at 0c drift" if verified else "3-statement tie-out failure detected",
        ),
        _make_criterion("GAAP Profitability (Net Income & EBITDA)", prof_pts, 3, prof_detail),
        _make_criterion("Cash Flow Generation (OCF & FCF)", cf_pts, 3, cf_detail),
        _make_criterion("Balance Sheet Liquidity (Current Ratio)", liq_pts, 2, liq_detail),
    ]
    earned = sum(b["earned"] for b in breakdown)

    resolutions: list[dict[str, Any]] = []
    crit_alerts = 0
    high_alerts = 0
    med_alerts = 0
    if not verified:
        crit_alerts += 1
        imb = abs(_int_cents(bs, "imbalance_cents"))
        resolutions.append(
            _make_resolution(
                resolution_id="RES-FS-TIEOUT-RECONCILE",
                pillar_id=pillar_id,
                severity="CRITICAL",
                title="Resolve GAAP 3-Statement tie-out failure prior to investor distribution",
                impact_usd_cents=max(imb, abs(tot_assets_c - tot_equity_c)),
                recommended_motion=(
                    "Halt board financial release until Balance Sheet, Retained Earnings, "
                    "and Statement of Cash Flows tie out with exact 0c variance."
                ),
                target_timeline="Immediate (0-3 Days)",
                citation="[financial_statements:tie_out]",
            )
        )
    if net_inc_c < 0:
        high_alerts += 1
        resolutions.append(
            _make_resolution(
                resolution_id="RES-FS-NET-LOSS-PLAN",
                pillar_id=pillar_id,
                severity="HIGH",
                title=f"Approve profitability recovery plan for {_fmt_usd(abs(net_inc_c))} GAAP net loss",
                impact_usd_cents=abs(net_inc_c),
                recommended_motion=(
                    f"Direct management to deliver an OpEx & gross-margin bridge closing the "
                    f"{_fmt_usd(abs(net_inc_c))} quarterly net loss (gross margin {gross_margin_pct:.2f}%)."
                ),
                target_timeline="Within 14 Days",
                citation="[financial_statements:income_statement]",
            )
        )
    if ocf_c < 0:
        high_alerts += 1
        resolutions.append(
            _make_resolution(
                resolution_id="RES-FS-NEG-OCF-BRIDGE",
                pillar_id=pillar_id,
                severity="HIGH",
                title=f"Remediate {_fmt_usd(abs(ocf_c))} negative Operating Cash Flow",
                impact_usd_cents=abs(ocf_c),
                recommended_motion=(
                    f"Tighten AR collections and inventory turns to reverse {_fmt_usd(abs(ocf_c))} "
                    "operating cash burn."
                ),
                target_timeline="Within 14 Days",
                citation="[financial_statements:cash_flow_statement]",
            )
        )
    if isinstance(cur_ratio, (int, float)) and cur_ratio < 1.0:
        med_alerts += 1
        wc_c = abs(min(0, _int_cents(ratios, "working_capital_cents", "working_capital_usd")))
        resolutions.append(
            _make_resolution(
                resolution_id="RES-FS-WORKING-CAPITAL",
                pillar_id=pillar_id,
                severity="MEDIUM",
                title=f"Restore current ratio above 1.00x (currently {cur_ratio:.2f}x)",
                impact_usd_cents=wc_c,
                recommended_motion=(
                    f"Eliminate {_fmt_usd(wc_c)} net working-capital deficit via short-term liability "
                    "restructuring or cash retention."
                ),
                target_timeline="Within 30 Days",
                citation="[financial_statements:ratios]",
            )
        )

    alert_count = crit_alerts + high_alerts + med_alerts
    child_root, root_source = _derive_child_merkle_root(pillar_id, res)
    kpis = {
        "net_revenue_cents": net_rev_c,
        "net_revenue_usd": _cents_to_usd(net_rev_c),
        "gross_profit_cents": gp_c,
        "gross_profit_usd": _cents_to_usd(gp_c),
        "gross_margin_pct": round(gross_margin_pct, 2),
        "ebitda_cents": ebitda_c,
        "ebitda_usd": _cents_to_usd(ebitda_c),
        "ebitda_margin_pct": round(ebitda_margin_pct, 2),
        "net_income_cents": net_inc_c,
        "net_income_usd": _cents_to_usd(net_inc_c),
        "operating_cash_flow_cents": ocf_c,
        "operating_cash_flow_usd": _cents_to_usd(ocf_c),
        "free_cash_flow_cents": fcf_c,
        "free_cash_flow_usd": _cents_to_usd(fcf_c),
        "ending_cash_cents": end_cash_c,
        "ending_cash_usd": _cents_to_usd(end_cash_c),
        "total_assets_cents": tot_assets_c,
        "total_assets_usd": _cents_to_usd(tot_assets_c),
        "total_equity_cents": tot_equity_c,
        "total_equity_usd": _cents_to_usd(tot_equity_c),
        "current_ratio": cur_ratio,
    }
    pillar = {
        "pillar_id": pillar_id,
        "engine_id": pillar_id,
        "pillar_name": _PILLAR_META[pillar_id]["name"],
        "category": _PILLAR_META[pillar_id]["category"],
        "schema_version": str(res.get("schema_version") or "statements-1.0"),
        "status": status,
        "verified": verified,
        "verification_checks": checks,
        "earned_points": earned,
        "max_points": max_pts,
        "score_pct": round(earned / max_pts * 100.0, 2),
        "alert_count": alert_count,
        "critical_alert_count": crit_alerts,
        "high_alert_count": high_alerts,
        "merkle_root": child_root,
        "merkle_root_source": root_source,
        "kpis": kpis,
        "summary": _clean_single_line(res.get("summary") or f"Net Rev {_fmt_usd(net_rev_c)} | EBITDA {_fmt_usd(ebitda_c)}"),
        "used_custom_override": used_override,
    }
    rubric = {
        "pillar_id": pillar_id,
        "pillar_name": _PILLAR_META[pillar_id]["name"],
        "status": status,
        "max_points": max_pts,
        "earned_points": earned,
        "deducted_points": max_pts - earned,
        "score_pct": round(earned / max_pts * 100.0, 2),
        "verified": verified,
        "rationale": "; ".join(f"{b['criterion']} ({b['earned']}/{b['max']})" for b in breakdown),
        "breakdown": breakdown,
    }
    return pillar, rubric, resolutions


def _evaluate_subscription_metrics(
    res: dict[str, Any],
    *,
    used_override: bool,
) -> tuple[dict[str, Any], dict[str, Any], list[dict[str, Any]]]:
    pillar_id = "subscription_metrics"
    max_pts = PILLAR_WEIGHTS[pillar_id]
    status = str(res.get("status") or "NO_DATA")
    checks = {"mrr_conservation_verified": bool(res.get("mrr_conservation_verified"))}
    verified = all(checks.values())

    mrr_c = _int_cents(res, "ending_mrr_cents", "ending_mrr_usd")
    arr_c = _int_cents(res, "arr_cents", "arr_usd")
    net_new_mrr_c = _int_cents(res, "net_new_mrr_cents", "net_new_mrr_usd")
    churned_mrr_c = _int_cents(res, "churned_mrr_cents", "churned_mrr_usd")
    contraction_mrr_c = _int_cents(res, "contraction_mrr_cents", "contraction_mrr_usd")
    dunning_mrr_c = _int_cents(res, "dunning_at_risk_mrr_cents", "dunning_at_risk_mrr_usd")
    dunning_arr_c = _int_cents(res, "dunning_at_risk_arr_cents", "dunning_at_risk_arr_usd")
    dunning_cnt = int(res.get("dunning_subscribers", 0) or 0)
    nrr_pct = float(res.get("nrr_pct", 0.0) or 0.0)
    grr_pct = float(res.get("grr_pct", 0.0) or 0.0)
    quick_ratio = res.get("quick_ratio")
    dunning_share_pct = round((dunning_mrr_c / mrr_c) * 100.0, 2) if mrr_c > 0 else 0.0

    # Weighted 12-pt breakdown: 3 (MRR conservation) + 5 (health status) + 2 (GRR) + 2 (dunning) = 12
    cons_pts = 3 if verified else 0
    status_pts_map = {
        "HYPERGROWTH": 5,
        "HEALTHY": 5,
        "STABLE": 4,
        "CHURN_ALERT": 2,
        "CONTRACTION_RISK": 1,
        "NO_DATA": 0,
    }
    health_pts = status_pts_map.get(status, 2)
    grr_pts = 2 if grr_pct >= 90.0 else (1 if grr_pct >= 80.0 else 0)
    if dunning_mrr_c == 0:
        dun_pts = 2
        dun_detail = "Zero MRR at risk in dunning"
    elif dunning_share_pct < 10.0:
        dun_pts = 1
        dun_detail = f"{dunning_cnt} dunning account(s): {_fmt_usd(dunning_mrr_c)}/mo ({dunning_share_pct:.2f}% MRR)"
    else:
        dun_pts = 0
        dun_detail = f"Elevated dunning exposure: {dunning_cnt} account(s), {_fmt_usd(dunning_arr_c)} ARR ({dunning_share_pct:.2f}% MRR)"

    breakdown = [
        _make_criterion(
            "MRR Waterfall Conservation",
            cons_pts,
            3,
            "Exact integer-cent MRR waterfall conserved" if verified else "MRR waterfall conservation failed",
        ),
        _make_criterion(
            "Recurring Growth & Retention Posture",
            health_pts,
            5,
            f"Status {status} (NRR {nrr_pct:.2f}%, Quick Ratio {quick_ratio})",
        ),
        _make_criterion("Gross Revenue Retention (GRR)", grr_pts, 2, f"GRR {grr_pct:.2f}% (target >= 90.00%)"),
        _make_criterion("Involuntary Churn & Dunning Hygiene", dun_pts, 2, dun_detail),
    ]
    earned = sum(b["earned"] for b in breakdown)

    resolutions: list[dict[str, Any]] = []
    crit_alerts = 0
    high_alerts = 0
    dunning_queue = [r for r in (res.get("dunning_recovery_queue") or []) if isinstance(r, dict)]
    alert_count = len(dunning_queue)

    if not verified:
        crit_alerts += 1
        alert_count += 1
        resolutions.append(
            _make_resolution(
                resolution_id="RES-SUBS-MRR-CONSERVATION",
                pillar_id=pillar_id,
                severity="CRITICAL",
                title="Reconcile subscription MRR waterfall conservation discrepancy",
                impact_usd_cents=arr_c,
                recommended_motion="Audit subscription billing ledger until starting + net new MRR == ending MRR at 0c drift.",
                target_timeline="Immediate (0-5 Days)",
                citation="[subscription_metrics:waterfall]",
            )
        )
    if status in ("CONTRACTION_RISK", "CHURN_ALERT"):
        alert_count += 1
        sev = "HIGH" if status == "CONTRACTION_RISK" else "MEDIUM"
        if sev == "HIGH":
            high_alerts += 1
        churn_arr_c = max(0, (churned_mrr_c + contraction_mrr_c) * 12)
        resolutions.append(
            _make_resolution(
                resolution_id="RES-SUBS-RETENTION-SAVE",
                pillar_id=pillar_id,
                severity=sev,
                title=f"Launch retention intervention for {status} (NRR {nrr_pct:.2f}%, GRR {grr_pct:.2f}%)",
                impact_usd_cents=churn_arr_c,
                recommended_motion=(
                    f"Deploy executive save plays targeting {_fmt_usd(churn_arr_c)} annualized "
                    "churn & contraction drag."
                ),
                target_timeline="Within 14 Days",
                citation="[subscription_metrics:retention]",
            )
        )
    if dunning_arr_c > 0:
        sev = "HIGH" if dunning_share_pct >= 15.0 else "MEDIUM"
        if sev == "HIGH":
            high_alerts += 1
        resolutions.append(
            _make_resolution(
                resolution_id="RES-SUBS-DUNNING-RECOVERY",
                pillar_id=pillar_id,
                severity=sev,
                title=(
                    f"Recover {dunning_cnt} past-due dunning subscriber(s) "
                    f"({_fmt_usd(dunning_arr_c)} ARR / {dunning_share_pct:.2f}% MRR)"
                ),
                impact_usd_cents=dunning_arr_c,
                recommended_motion=(
                    f"Authorize smart card-updater & multi-touch dunning outreach across {dunning_cnt} "
                    f"past-due account(s) to protect {_fmt_usd(dunning_mrr_c)}/mo MRR ({_fmt_usd(dunning_arr_c)} ARR)."
                ),
                target_timeline="Immediate (0-7 Days)" if sev == "HIGH" else "Within 14 Days",
                citation="[subscription_metrics:dunning_recovery_queue]",
            )
        )

    child_root, root_source = _derive_child_merkle_root(pillar_id, res)
    kpis = {
        "ending_mrr_cents": mrr_c,
        "ending_mrr_usd": _cents_to_usd(mrr_c),
        "net_new_mrr_cents": net_new_mrr_c,
        "net_new_mrr_usd": _cents_to_usd(net_new_mrr_c),
        "arr_cents": arr_c,
        "arr_usd": _cents_to_usd(arr_c),
        "nrr_pct": round(nrr_pct, 2),
        "grr_pct": round(grr_pct, 2),
        "quick_ratio": quick_ratio,
        "active_subscribers": int(res.get("active_subscribers", 0) or 0),
        "dunning_subscribers": dunning_cnt,
        "dunning_at_risk_arr_cents": dunning_arr_c,
        "dunning_at_risk_arr_usd": _cents_to_usd(dunning_arr_c),
    }
    pillar = {
        "pillar_id": pillar_id,
        "engine_id": pillar_id,
        "pillar_name": _PILLAR_META[pillar_id]["name"],
        "category": _PILLAR_META[pillar_id]["category"],
        "schema_version": str(res.get("schema_version") or "subscriptions-1.0"),
        "status": status,
        "verified": verified,
        "verification_checks": checks,
        "earned_points": earned,
        "max_points": max_pts,
        "score_pct": round(earned / max_pts * 100.0, 2),
        "alert_count": alert_count,
        "critical_alert_count": crit_alerts,
        "high_alert_count": high_alerts,
        "merkle_root": child_root,
        "merkle_root_source": root_source,
        "kpis": kpis,
        "summary": _clean_single_line(res.get("summary") or f"ARR {_fmt_usd(arr_c)} | NRR {nrr_pct:.2f}%"),
        "used_custom_override": used_override,
    }
    rubric = {
        "pillar_id": pillar_id,
        "pillar_name": _PILLAR_META[pillar_id]["name"],
        "status": status,
        "max_points": max_pts,
        "earned_points": earned,
        "deducted_points": max_pts - earned,
        "score_pct": round(earned / max_pts * 100.0, 2),
        "verified": verified,
        "rationale": "; ".join(f"{b['criterion']} ({b['earned']}/{b['max']})" for b in breakdown),
        "breakdown": breakdown,
    }
    return pillar, rubric, resolutions


def _evaluate_cash_runway(
    res: dict[str, Any],
    *,
    used_override: bool,
) -> tuple[dict[str, Any], dict[str, Any], list[dict[str, Any]]]:
    pillar_id = "cash_runway"
    max_pts = PILLAR_WEIGHTS[pillar_id]
    status = str(res.get("status") or "COMFORTABLE")
    checks = {"conservation_verified": bool(res.get("conservation_verified"))}
    verified = all(checks.values())

    opening_c = _int_cents(res, "opening_cash_cents", "opening_cash_usd")
    trough_c = _int_cents(res, "trough_balance_cents", "trough_balance_usd")
    ending_c = _int_cents(res, "ending_balance_cents", "ending_balance_usd")
    buffer_c = _int_cents(res, "safety_buffer_cents", "safety_buffer_usd")
    safe_draw_c = _int_cents(
        res, "max_safe_owner_draw_today_cents", "max_safe_owner_draw_today_usd"
    )
    trough_day = int(res.get("trough_day", 1) or 1)
    trough_date = str(res.get("trough_date") or "")
    cash_pos = bool(res.get("cash_positive_all_days"))
    active_terms = str(res.get("supplier_terms") or "NET0")
    best_term, best_lift_c, best_new_trough_c = _best_runway_term_relief(res)

    alerts = [a for a in (res.get("alerts") or []) if isinstance(a, dict)]
    crit_alerts = sum(1 for a in alerts if str(a.get("severity") or "").upper() == "CRITICAL")
    high_alerts = sum(1 for a in alerts if str(a.get("severity") or "").upper() == "HIGH")

    # Weighted 13-pt breakdown: 3 (conservation) + 8 (liquidity status) + 2 (buffer headroom) = 13
    cons_pts = 3 if verified else 0
    if status == "COMFORTABLE" and cash_pos:
        liq_pts = 8
        liq_detail = f"COMFORTABLE liquidity across full {int(res.get('horizon_days', 30) or 30)}d horizon (trough {_fmt_usd(trough_c)})"
    elif status == "TIGHT" and cash_pos:
        liq_pts = 5
        liq_detail = f"TIGHT liquidity: trough {_fmt_usd(trough_c)} on Day {trough_day} dips below {_fmt_usd(buffer_c)} safety floor"
    else:
        liq_pts = 1
        liq_detail = f"SQUEEZE_RISK: cash deficit {_fmt_usd(trough_c)} projected on Day {trough_day} ({trough_date})"

    if safe_draw_c > 0:
        headroom_pts = 2
        headroom_detail = f"Positive safety-buffer headroom ({_fmt_usd(safe_draw_c)} safe draw)"
    elif trough_c >= 0:
        headroom_pts = 1
        headroom_detail = f"Cash positive ({_fmt_usd(trough_c)} trough) but zero buffer headroom"
    else:
        headroom_pts = 0
        headroom_detail = f"Negative trough ({_fmt_usd(trough_c)}) with $0.00 safe owner draw"

    breakdown = [
        _make_criterion(
            "Daily Cash Ledger Conservation",
            cons_pts,
            3,
            "30-day cash rollforward conserved at 0c drift" if verified else "Cash ledger conservation failed",
        ),
        _make_criterion("Short-Term Solvency & Runway Cushion", liq_pts, 8, liq_detail),
        _make_criterion("Operating Safety-Buffer Headroom", headroom_pts, 2, headroom_detail),
    ]
    earned = sum(b["earned"] for b in breakdown)

    resolutions: list[dict[str, Any]] = []
    if status == "SQUEEZE_RISK" or not cash_pos:
        deficit_c = abs(min(0, trough_c))
        impact_c = max(best_lift_c, deficit_c)
        if best_term is not None:
            motion = (
                f"Freeze discretionary draws at $0.00 and negotiate supplier PO terms from "
                f"{active_terms} to {best_term} (+{_fmt_usd(best_lift_c)} trough lift -> "
                f"{_fmt_usd(best_new_trough_c)}) before Day {trough_day}."
            )
        else:
            motion = (
                f"Freeze discretionary draws at $0.00 and bridge {_fmt_usd(deficit_c)} projected "
                f"cash deficit prior to Day {trough_day} ({trough_date})."
            )
        resolutions.append(
            _make_resolution(
                resolution_id="RES-RUNWAY-DEFICIT-BRIDGE",
                pillar_id=pillar_id,
                severity="CRITICAL",
                title=(
                    f"Prevent projected Day-{trough_day} cash deficit ({_fmt_usd(trough_c)} trough "
                    f"vs {_fmt_usd(buffer_c)} floor)"
                ),
                impact_usd_cents=impact_c,
                recommended_motion=motion,
                target_timeline="Immediate (0-3 Days)",
                citation=f"[cash_runway:day_{trough_day}]",
            )
        )
    elif status == "TIGHT":
        gap_c = max(0, buffer_c - trough_c)
        impact_c = max(gap_c, best_lift_c)
        motion = (
            f"Shift supplier POs from {active_terms} to {best_term} (+{_fmt_usd(best_lift_c)} trough relief) "
            f"to restore {_fmt_usd(buffer_c)} operating floor."
            if best_term is not None
            else f"Retain {_fmt_usd(gap_c)} in operating cash to protect the {_fmt_usd(buffer_c)} safety floor."
        )
        resolutions.append(
            _make_resolution(
                resolution_id="RES-RUNWAY-BUFFER-RESTORE",
                pillar_id=pillar_id,
                severity="HIGH",
                title=f"Restore {_fmt_usd(gap_c)} safety-buffer shortfall on Day {trough_day}",
                impact_usd_cents=impact_c,
                recommended_motion=motion,
                target_timeline="Immediate (0-7 Days)",
                citation=f"[cash_runway:day_{trough_day}]",
            )
        )

    child_root, root_source = _derive_child_merkle_root(pillar_id, res)
    kpis = {
        "opening_cash_cents": opening_c,
        "opening_cash_usd": _cents_to_usd(opening_c),
        "trough_balance_cents": trough_c,
        "trough_balance_usd": _cents_to_usd(trough_c),
        "trough_day": trough_day,
        "trough_date": trough_date,
        "ending_balance_cents": ending_c,
        "ending_balance_usd": _cents_to_usd(ending_c),
        "safety_buffer_cents": buffer_c,
        "safety_buffer_usd": _cents_to_usd(buffer_c),
        "cash_positive_all_days": cash_pos,
        "supplier_terms": active_terms,
        "best_term_alternative": best_term,
        "best_term_lift_cents": best_lift_c,
    }
    pillar = {
        "pillar_id": pillar_id,
        "engine_id": pillar_id,
        "pillar_name": _PILLAR_META[pillar_id]["name"],
        "category": _PILLAR_META[pillar_id]["category"],
        "schema_version": str(res.get("schema_version") or "runway-1.0"),
        "status": status,
        "verified": verified,
        "verification_checks": checks,
        "earned_points": earned,
        "max_points": max_pts,
        "score_pct": round(earned / max_pts * 100.0, 2),
        "alert_count": len(alerts),
        "critical_alert_count": crit_alerts,
        "high_alert_count": high_alerts,
        "merkle_root": child_root,
        "merkle_root_source": root_source,
        "kpis": kpis,
        "summary": _clean_single_line(res.get("summary") or f"{status}: trough {_fmt_usd(trough_c)}"),
        "used_custom_override": used_override,
    }
    rubric = {
        "pillar_id": pillar_id,
        "pillar_name": _PILLAR_META[pillar_id]["name"],
        "status": status,
        "max_points": max_pts,
        "earned_points": earned,
        "deducted_points": max_pts - earned,
        "score_pct": round(earned / max_pts * 100.0, 2),
        "verified": verified,
        "rationale": "; ".join(f"{b['criterion']} ({b['earned']}/{b['max']})" for b in breakdown),
        "breakdown": breakdown,
    }
    return pillar, rubric, resolutions


def _evaluate_cap_table(
    res: dict[str, Any],
    *,
    used_override: bool,
) -> tuple[dict[str, Any], dict[str, Any], list[dict[str, Any]]]:
    pillar_id = "cap_table"
    max_pts = PILLAR_WEIGHTS[pillar_id]
    status = str(res.get("status") or "HEALTHY")
    rt = _as_dict(res.get("round_terms"))
    checks = {
        "share_conservation_verified": bool(res.get("share_conservation_verified")),
        "ownership_conservation_verified": bool(res.get("ownership_conservation_verified")),
        "exit_conservation_verified": bool(res.get("exit_conservation_verified")),
    }
    verified = all(checks.values())

    pre_val_c = _int_cents(rt, "pre_money_valuation_cents", "pre_money_valuation_usd")
    new_money_c = _int_cents(rt, "new_money_cents", "new_money_usd")
    post_val_c = _int_cents(rt, "post_money_valuation_cents", "post_money_valuation_usd")
    liq_pref_c = _int_cents(
        rt, "total_liquidation_preference_cents", "total_liquidation_preference_usd"
    )
    founder_pre_pct = float(rt.get("founder_pre_pct", 0.0) or 0.0)
    founder_post_pct = float(rt.get("founder_post_pct", 0.0) or 0.0)
    liq_mult = float(rt.get("liquidation_preference_multiple", 1.0) or 1.0)
    participating = bool(rt.get("participating_preferred"))
    round_name = str(res.get("round_name") or "Series A")

    alerts = [a for a in (res.get("alerts") or []) if isinstance(a, dict)]
    crit_alerts = sum(1 for a in alerts if str(a.get("severity") or "").upper() == "CRITICAL")
    high_alerts = sum(1 for a in alerts if str(a.get("severity") or "").upper() == "HIGH")
    alert_codes = {str(a.get("code") or "") for a in alerts}

    # Weighted 12-pt breakdown: 4 (3-way conservation) + 6 (governance/control) + 2 (pref hygiene) = 12
    cons_pts = 4 if verified else 0
    if status == "HEALTHY":
        gov_pts = 6
        gov_detail = f"Founder control preserved at {founder_post_pct:.2f}% post-{round_name}"
    elif status == "DILUTION_WATCH":
        gov_pts = 4
        gov_detail = f"DILUTION_WATCH: founder ownership {founder_pre_pct:.2f}% -> {founder_post_pct:.2f}%"
    else:
        gov_pts = 2
        gov_detail = f"CONTROL_ALERT: founder ownership falls to {founder_post_pct:.2f}% (< 50.00% voting majority)"

    if not participating and liq_mult <= 1.0:
        pref_pts = 2
        pref_detail = f"Clean {liq_mult:.2f}x non-participating preference ({_fmt_usd(liq_pref_c)} stack)"
    elif liq_mult <= 1.5 and (not participating or liq_mult <= 1.0):
        pref_pts = 1
        pref_detail = f"Elevated preference structure ({liq_mult:.2f}x, participating={participating})"
    else:
        pref_pts = 0
        pref_detail = f"Punitive preference overhang ({liq_mult:.2f}x, participating={participating})"

    breakdown = [
        _make_criterion(
            "3-Way Share, Ownership & Exit Waterfall Conservation",
            cons_pts,
            4,
            "All share, 10,000 bps ownership & exit payouts conserved" if verified else "Cap table conservation failed",
        ),
        _make_criterion("Founder Voting Control & Dilution Posture", gov_pts, 6, gov_detail),
        _make_criterion("Liquidation Preference Term Hygiene", pref_pts, 2, pref_detail),
    ]
    earned = sum(b["earned"] for b in breakdown)

    resolutions: list[dict[str, Any]] = []
    if status == "CONTROL_ALERT":
        resolutions.append(
            _make_resolution(
                resolution_id="RES-CAPTABLE-CONTROL-GUARD",
                pillar_id=pillar_id,
                severity="HIGH",
                title=(
                    f"Review {round_name} ({_fmt_usd(new_money_c)}) dilution & founder control "
                    f"drop ({founder_pre_pct:.2f}% -> {founder_post_pct:.2f}%)"
                ),
                impact_usd_cents=new_money_c,
                recommended_motion=(
                    f"Evaluate post-closing option-pool sizing, SAFE cap compression, and Board seat / "
                    f"voting protective provisions before signing {round_name} definitive documents."
                ),
                target_timeline="Prior to Term Sheet Execution",
                citation="[cap_table:FOUNDER_DILUTION_ALERT]",
            )
        )
    elif status == "DILUTION_WATCH":
        resolutions.append(
            _make_resolution(
                resolution_id="RES-CAPTABLE-DILUTION-REVIEW",
                pillar_id=pillar_id,
                severity="MEDIUM",
                title=f"Approve {round_name} option-pool & dilution schedule (founders {founder_post_pct:.2f}%)",
                impact_usd_cents=new_money_c,
                recommended_motion=(
                    f"Ratify {round_name} capitalization table and confirm hiring plan justifies "
                    "pre-money option pool expansion."
                ),
                target_timeline="Next Board Meeting",
                citation="[cap_table:round_terms]",
            )
        )
    if "LIQUIDATION_OVERHANG" in alert_codes and liq_pref_c > 0:
        resolutions.append(
            _make_resolution(
                resolution_id="RES-CAPTABLE-LIQ-OVERHANG",
                pillar_id=pillar_id,
                severity="MEDIUM",
                title=f"Govern {_fmt_usd(liq_pref_c)} preferred liquidation preference stack ({liq_mult:.2f}x)",
                impact_usd_cents=liq_pref_c,
                recommended_motion=(
                    f"Document seniority and exit-waterfall clearing thresholds across the "
                    f"{_fmt_usd(liq_pref_c)} preferred preference stack in {round_name} charter."
                ),
                target_timeline="Prior to Closing",
                citation="[cap_table:LIQUIDATION_OVERHANG]",
            )
        )

    child_root, root_source = _derive_child_merkle_root(pillar_id, res)
    kpis = {
        "round_name": round_name,
        "pre_money_valuation_cents": pre_val_c,
        "pre_money_valuation_usd": _cents_to_usd(pre_val_c),
        "new_money_cents": new_money_c,
        "new_money_usd": _cents_to_usd(new_money_c),
        "post_money_valuation_cents": post_val_c,
        "post_money_valuation_usd": _cents_to_usd(post_val_c),
        "founder_pre_pct": round(founder_pre_pct, 2),
        "founder_post_pct": round(founder_post_pct, 2),
        "total_liquidation_preference_cents": liq_pref_c,
        "total_liquidation_preference_usd": _cents_to_usd(liq_pref_c),
        "total_fully_diluted_shares": int(rt.get("total_fully_diluted_shares", 0) or 0),
    }
    pillar = {
        "pillar_id": pillar_id,
        "engine_id": pillar_id,
        "pillar_name": _PILLAR_META[pillar_id]["name"],
        "category": _PILLAR_META[pillar_id]["category"],
        "schema_version": str(res.get("schema_version") or "captable-1.0"),
        "status": status,
        "verified": verified,
        "verification_checks": checks,
        "earned_points": earned,
        "max_points": max_pts,
        "score_pct": round(earned / max_pts * 100.0, 2),
        "alert_count": len(alerts),
        "critical_alert_count": crit_alerts,
        "high_alert_count": high_alerts,
        "merkle_root": child_root,
        "merkle_root_source": root_source,
        "kpis": kpis,
        "summary": _clean_single_line(
            res.get("summary") or f"{round_name}: Post-Money {_fmt_usd(post_val_c)}, Founders {founder_post_pct:.2f}%"
        ),
        "used_custom_override": used_override,
    }
    rubric = {
        "pillar_id": pillar_id,
        "pillar_name": _PILLAR_META[pillar_id]["name"],
        "status": status,
        "max_points": max_pts,
        "earned_points": earned,
        "deducted_points": max_pts - earned,
        "score_pct": round(earned / max_pts * 100.0, 2),
        "verified": verified,
        "rationale": "; ".join(f"{b['criterion']} ({b['earned']}/{b['max']})" for b in breakdown),
        "breakdown": breakdown,
    }
    return pillar, rubric, resolutions


def _evaluate_debt_covenants(
    res: dict[str, Any],
    *,
    used_override: bool,
) -> tuple[dict[str, Any], dict[str, Any], list[dict[str, Any]]]:
    pillar_id = "debt_covenants"
    max_pts = PILLAR_WEIGHTS[pillar_id]
    status = str(res.get("status") or "COMPLIANT")
    ps = _as_dict(res.get("portfolio_summary"))
    checks = {
        "amortization_conservation_verified": bool(res.get("amortization_conservation_verified")),
        "debt_service_conservation_verified": bool(res.get("debt_service_conservation_verified")),
        "journal_balanced": bool(res.get("journal_balanced")),
    }
    verified = all(checks.values())

    total_debt_c = _int_cents(ps, "total_debt_cents", "total_debt_usd")
    annual_ds_c = _int_cents(ps, "annual_debt_service_cents", "annual_debt_service_usd")
    ebitda_c = _int_cents(ps, "ebitda_cents", "ebitda_usd")
    dscr_cushion_c = _int_cents(ps, "dscr_ebitda_cushion_cents", "dscr_ebitda_cushion_usd")
    fccr_cushion_c = _int_cents(ps, "fccr_ebitda_cushion_cents", "fccr_ebitda_cushion_usd")
    floating_share_pct = float(ps.get("floating_debt_share_pct", 0.0) or 0.0)
    wavg_rate_pct = float(ps.get("weighted_avg_rate_pct", 0.0) or 0.0)
    dscr = ps.get("dscr")
    fccr = ps.get("fccr")
    lev = ps.get("leverage_ratio")

    covenants = [c for c in (res.get("covenant_results") or []) if isinstance(c, dict)]
    breached_covs = [c for c in covenants if str(c.get("status") or "").upper() == "BREACH"]
    watch_covs = [c for c in covenants if str(c.get("status") or "").upper() == "WATCH"]
    alerts = [a for a in (res.get("alerts") or []) if isinstance(a, dict)]
    crit_alerts = sum(1 for a in alerts if str(a.get("severity") or "").upper() == "CRITICAL")
    high_alerts = sum(1 for a in alerts if str(a.get("severity") or "").upper() == "HIGH")
    alert_codes = {str(a.get("code") or "") for a in alerts}
    facilities = [f for f in (res.get("facilities") or []) if isinstance(f, dict)]

    # Weighted 15-pt breakdown: 4 (3-way math/GL) + 9 (covenants) + 1 (no high-APR RBF) + 1 (SOFR hedging) = 15
    cons_pts = 4 if verified else 0
    if status == "COMPLIANT":
        cov_pts = 9
        cov_detail = f"All {len(covenants)} bank covenants PASS (DSCR {_fmt_ratio(dscr)}, Leverage {_fmt_ratio(lev)})"
    elif status == "COVENANT_WATCH":
        cov_pts = 5
        watch_codes = ", ".join(str(c.get("code") or "") for c in watch_covs) or "WATCH"
        cov_detail = f"COVENANT_WATCH on {watch_codes} (narrow headroom)"
    else:
        cov_pts = 0
        breach_codes = ", ".join(str(c.get("code") or "") for c in breached_covs) or "COVENANT"
        cov_detail = f"COVENANT_BREACH on {breach_codes} (DSCR {_fmt_ratio(dscr)}, FCCR {_fmt_ratio(fccr)})"

    has_rbf_alert = "HIGH_EFFECTIVE_APR_RBF" in alert_codes
    rbf_pts = 0 if has_rbf_alert else 1
    rbf_detail = (
        "High-cost RBF facility detected (>25% effective APR)"
        if has_rbf_alert
        else "No predatory high-APR RBF debt in capital stack"
    )
    has_float_alert = "FLOATING_RATE_EXPOSURE" in alert_codes or floating_share_pct >= 25.0
    float_pts = 0 if has_float_alert else 1
    float_detail = f"Floating SOFR share {floating_share_pct:.2f}% (target < 25.00%)"

    breakdown = [
        _make_criterion(
            "Debt Amortization, Service & GL Journal Conservation",
            cons_pts,
            4,
            "Amortization, debt service & GL journal balanced at 0c drift"
            if verified
            else "Debt schedule / GL conservation failed",
        ),
        _make_criterion("Bank Credit Agreement Covenant Compliance", cov_pts, 9, cov_detail),
        _make_criterion("Cost-of-Debt / RBF Refinancing Hygiene", rbf_pts, 1, rbf_detail),
        _make_criterion("Floating-Rate SOFR Exposure Discipline", float_pts, 1, float_detail),
    ]
    earned = sum(b["earned"] for b in breakdown)

    resolutions: list[dict[str, Any]] = []
    if status == "COVENANT_BREACH":
        breach_names = ", ".join(str(c.get("code") or "") for c in breached_covs) or "COVENANTS"
        cure_gap_c = max(abs(min(0, dscr_cushion_c)), abs(min(0, fccr_cushion_c)))
        resolutions.append(
            _make_resolution(
                resolution_id="RES-DEBT-COVENANT-CURE",
                pillar_id=pillar_id,
                severity="CRITICAL",
                title=(
                    f"Cure {len(breached_covs)} bank covenant breach(es) ({breach_names}) across "
                    f"{_fmt_usd(total_debt_c)} credit portfolio"
                ),
                impact_usd_cents=total_debt_c,
                recommended_motion=(
                    f"Authorize lender waiver negotiation and equity/EBITDA cure plan "
                    f"(binding EBITDA cure gap {_fmt_usd(cure_gap_c)}; DSCR {_fmt_ratio(dscr)}, "
                    f"FCCR {_fmt_ratio(fccr)}) to prevent default acceleration on {_fmt_usd(total_debt_c)} debt."
                ),
                target_timeline="Immediate (0-7 Days)",
                citation=f"[debt_covenants:{breach_names}]",
            )
        )
    elif status == "COVENANT_WATCH":
        watch_names = ", ".join(str(c.get("code") or "") for c in watch_covs) or "COVENANTS"
        resolutions.append(
            _make_resolution(
                resolution_id="RES-DEBT-COVENANT-WATCH",
                pillar_id=pillar_id,
                severity="HIGH",
                title=f"Protect bank covenant headroom on {watch_names} ({_fmt_usd(total_debt_c)} debt)",
                impact_usd_cents=total_debt_c,
                recommended_motion=(
                    f"Institute monthly covenant stress reporting on {watch_names} and pre-clear "
                    "revolver draws with Audit Committee."
                ),
                target_timeline="Within 14 Days",
                citation=f"[debt_covenants:{watch_names}]",
            )
        )

    if has_rbf_alert:
        rbf_facs = [f for f in facilities if str(f.get("facility_type") or "").upper() == "RBF"]
        rbf_principal_c = sum(_int_cents(f, "opening_principal_cents", "opening_principal_usd") for f in rbf_facs)
        rbf_fee_c = sum(_int_cents(f, "total_fee_cents", "total_fee_usd") for f in rbf_facs)
        max_apr = max((float(f.get("effective_apr_pct", 0.0) or 0.0) for f in rbf_facs), default=0.0)
        resolutions.append(
            _make_resolution(
                resolution_id="RES-DEBT-RBF-REFINANCE",
                pillar_id=pillar_id,
                severity="HIGH",
                title=(
                    f"Refinance high-APR RBF advance ({_fmt_usd(rbf_principal_c)} principal, "
                    f"{max_apr:.2f}% effective APR)"
                ),
                impact_usd_cents=max(rbf_principal_c, rbf_fee_c),
                recommended_motion=(
                    f"Retire or refinance {_fmt_usd(rbf_principal_c)} RBF balance ({_fmt_usd(rbf_fee_c)} "
                    f"fee / {max_apr:.2f}% APR) into lower-cost bank facility upon covenant cure."
                ),
                target_timeline="Within 30 Days",
                citation="[debt_covenants:HIGH_EFFECTIVE_APR_RBF]",
            )
        )

    child_root, root_source = _derive_child_merkle_root(pillar_id, res)
    kpis = {
        "facility_count": int(ps.get("facility_count", len(facilities)) or len(facilities)),
        "total_debt_cents": total_debt_c,
        "total_debt_usd": _cents_to_usd(total_debt_c),
        "annual_debt_service_cents": annual_ds_c,
        "annual_debt_service_usd": _cents_to_usd(annual_ds_c),
        "weighted_avg_rate_pct": round(wavg_rate_pct, 2),
        "floating_debt_share_pct": round(floating_share_pct, 2),
        "ebitda_cents": ebitda_c,
        "ebitda_usd": _cents_to_usd(ebitda_c),
        "dscr": dscr,
        "fccr": fccr,
        "leverage_ratio": lev,
        "covenant_breach_count": len(breached_covs),
        "covenant_watch_count": len(watch_covs),
    }
    pillar = {
        "pillar_id": pillar_id,
        "engine_id": pillar_id,
        "pillar_name": _PILLAR_META[pillar_id]["name"],
        "category": _PILLAR_META[pillar_id]["category"],
        "schema_version": str(res.get("schema_version") or "debt-1.0"),
        "status": status,
        "verified": verified,
        "verification_checks": checks,
        "earned_points": earned,
        "max_points": max_pts,
        "score_pct": round(earned / max_pts * 100.0, 2),
        "alert_count": len(alerts),
        "critical_alert_count": crit_alerts,
        "high_alert_count": high_alerts,
        "merkle_root": child_root,
        "merkle_root_source": root_source,
        "kpis": kpis,
        "summary": _clean_single_line(res.get("summary") or f"{status}: Debt {_fmt_usd(total_debt_c)}"),
        "used_custom_override": used_override,
    }
    rubric = {
        "pillar_id": pillar_id,
        "pillar_name": _PILLAR_META[pillar_id]["name"],
        "status": status,
        "max_points": max_pts,
        "earned_points": earned,
        "deducted_points": max_pts - earned,
        "score_pct": round(earned / max_pts * 100.0, 2),
        "verified": verified,
        "rationale": "; ".join(f"{b['criterion']} ({b['earned']}/{b['max']})" for b in breakdown),
        "breakdown": breakdown,
    }
    return pillar, rubric, resolutions


def _evaluate_treasury_sweep(
    res: dict[str, Any],
    *,
    used_override: bool,
) -> tuple[dict[str, Any], dict[str, Any], list[dict[str, Any]]]:
    pillar_id = "treasury_sweep"
    max_pts = PILLAR_WEIGHTS[pillar_id]
    status = str(res.get("status") or "OPTIMIZED")
    pre = _as_dict(res.get("pre_sweep_summary"))
    post = _as_dict(res.get("post_sweep_summary"))
    checks = {
        "sweep_conservation_verified": bool(res.get("sweep_conservation_verified")),
        "transfer_conservation_verified": bool(res.get("transfer_conservation_verified")),
        "fdic_compliance_verified": bool(res.get("fdic_compliance_verified")),
        "liquidity_floor_verified": bool(res.get("liquidity_floor_verified")),
        "journal_balanced": bool(res.get("journal_balanced")),
    }
    verified = all(checks.values())

    total_cash_c = _int_cents(pre, "total_cash_cents", "total_cash_usd")
    pre_unins_c = _int_cents(pre, "uninsured_exposure_cents", "uninsured_exposure_usd")
    post_unins_c = _int_cents(post, "uninsured_exposure_cents", "uninsured_exposure_usd")
    inc_gross_c = _int_cents(
        post, "incremental_gross_yield_cents", "incremental_gross_yield_usd"
    )
    inc_after_tax_c = _int_cents(
        post, "incremental_after_tax_yield_cents", "incremental_after_tax_yield_usd"
    )
    state_tax_saved_c = _int_cents(post, "state_tax_saved_cents", "state_tax_saved_usd")
    transferred_c = _int_cents(post, "total_transferred_cents", "total_transferred_usd")
    transfer_count = int(post.get("transfer_count", len(res.get("transfers") or [])) or 0)
    pre_unins_pct = float(pre.get("uninsured_pct", 0.0) or 0.0)
    pre_apy = float(pre.get("blended_apy_pct", 0.0) or 0.0)
    post_apy = float(post.get("blended_apy_pct", 0.0) or 0.0)
    post_tey = float(post.get("tax_equivalent_apy_pct", 0.0) or 0.0)
    max_bank_pct = float(pre.get("max_single_bank_pct", 0.0) or 0.0)
    max_bank_name = str(pre.get("max_single_bank_charter") or "primary bank")

    alerts = [a for a in (res.get("alerts") or []) if isinstance(a, dict)]
    crit_alerts = sum(1 for a in alerts if str(a.get("severity") or "").upper() == "CRITICAL")
    high_alerts = sum(1 for a in alerts if str(a.get("severity") or "").upper() == "HIGH")
    alert_codes = {str(a.get("code") or "") for a in alerts}

    # Weighted 11-pt breakdown: 4 (5-way sweep/GL) + 6 (FDIC & yield posture) + 1 (bank concentration) = 11
    cons_pts = 4 if verified else 0
    if status == "OPTIMIZED":
        posture_pts = 6
        posture_detail = f"OPTIMIZED: $0.00 uninsured exposure, {post_apy:.2f}% APY (TEY {post_tey:.2f}%)"
    elif status == "SWEEP_ACTION_RECOMMENDED":
        posture_pts = 3
        posture_detail = (
            f"SWEEP_ACTION_RECOMMENDED: +{_fmt_usd(inc_gross_c)}/yr gross yield pickup available "
            f"({pre_apy:.2f}% -> {post_apy:.2f}% APY)"
        )
    else:
        posture_pts = 0
        posture_detail = (
            f"FDIC_RISK_CRITICAL: {_fmt_usd(pre_unins_c)} ({pre_unins_pct:.2f}%) uninsured bank deposits"
        )

    conc_risk = "CONCENTRATION_SINGLE_BANK" in alert_codes
    conc_pts = 0 if conc_risk else 1
    conc_detail = (
        f"Single-bank concentration {max_bank_pct:.2f}% at {max_bank_name}"
        if conc_risk
        else f"Bank counterparty concentration controlled ({max_bank_pct:.2f}% max charter)"
    )

    breakdown = [
        _make_criterion(
            "5-Way Treasury Sweep, FDIC, Liquidity & GL Conservation",
            cons_pts,
            4,
            "All 5 treasury conservation & GL invariants verified at 0c drift"
            if verified
            else "Treasury invariant check failed",
        ),
        _make_criterion("FDIC Protection & Yield Optimization Posture", posture_pts, 6, posture_detail),
        _make_criterion("Single-Bank Counterparty Diversification", conc_pts, 1, conc_detail),
    ]
    earned = sum(b["earned"] for b in breakdown)

    resolutions: list[dict[str, Any]] = []
    if status == "FDIC_RISK_CRITICAL" or pre_unins_c > 0:
        resolutions.append(
            _make_resolution(
                resolution_id="RES-TREASURY-FDIC-SWEEP",
                pillar_id=pillar_id,
                severity="CRITICAL",
                title=(
                    f"Eliminate {_fmt_usd(pre_unins_c)} ({pre_unins_pct:.2f}%) uninsured FDIC deposit "
                    f"exposure & capture +{_fmt_usd(inc_gross_c)}/yr yield"
                ),
                impact_usd_cents=pre_unins_c,
                recommended_motion=(
                    f"Approve Corporate Treasury Investment Policy and execute {transfer_count} sweep "
                    f"transfer(s) totaling {_fmt_usd(transferred_c)} into US T-Bill ladder & 100%-Treasury "
                    f"Gov MMF, reducing uninsured deposits to {_fmt_usd(post_unins_c)} and lifting yield "
                    f"from {pre_apy:.2f}% to {post_apy:.2f}% APY (+{_fmt_usd(inc_after_tax_c)}/yr after-tax)."
                ),
                target_timeline="Immediate (0-5 Days)",
                citation="[treasury_sweep:UNINSURED_DEPOSIT_RISK]",
            )
        )
    elif status == "SWEEP_ACTION_RECOMMENDED" and inc_gross_c > 0:
        resolutions.append(
            _make_resolution(
                resolution_id="RES-TREASURY-YIELD-SWEEP",
                pillar_id=pillar_id,
                severity="HIGH",
                title=f"Capture +{_fmt_usd(inc_gross_c)}/yr idle cash yield via T-Bill sweep",
                impact_usd_cents=inc_gross_c,
                recommended_motion=(
                    f"Execute {transfer_count} treasury transfer(s) ({_fmt_usd(transferred_c)}) to lift "
                    f"blended APY from {pre_apy:.2f}% to {post_apy:.2f}% (+{_fmt_usd(inc_after_tax_c)}/yr after-tax)."
                ),
                target_timeline="Within 14 Days",
                citation="[treasury_sweep:IDLE_CASH_YIELD_DRAG]",
            )
        )

    child_root, root_source = _derive_child_merkle_root(pillar_id, res)
    kpis = {
        "total_cash_cents": total_cash_c,
        "total_cash_usd": _cents_to_usd(total_cash_c),
        "pre_sweep_uninsured_cents": pre_unins_c,
        "pre_sweep_uninsured_usd": _cents_to_usd(pre_unins_c),
        "pre_sweep_uninsured_pct": round(pre_unins_pct, 2),
        "post_sweep_uninsured_cents": post_unins_c,
        "post_sweep_uninsured_usd": _cents_to_usd(post_unins_c),
        "pre_sweep_apy_pct": round(pre_apy, 2),
        "post_sweep_apy_pct": round(post_apy, 2),
        "post_sweep_tey_pct": round(post_tey, 2),
        "incremental_gross_yield_cents": inc_gross_c,
        "incremental_gross_yield_usd": _cents_to_usd(inc_gross_c),
        "incremental_after_tax_yield_cents": inc_after_tax_c,
        "incremental_after_tax_yield_usd": _cents_to_usd(inc_after_tax_c),
        "state_tax_saved_cents": state_tax_saved_c,
        "state_tax_saved_usd": _cents_to_usd(state_tax_saved_c),
    }
    pillar = {
        "pillar_id": pillar_id,
        "engine_id": pillar_id,
        "pillar_name": _PILLAR_META[pillar_id]["name"],
        "category": _PILLAR_META[pillar_id]["category"],
        "schema_version": str(res.get("schema_version") or "treasury-1.0"),
        "status": status,
        "verified": verified,
        "verification_checks": checks,
        "earned_points": earned,
        "max_points": max_pts,
        "score_pct": round(earned / max_pts * 100.0, 2),
        "alert_count": len(alerts),
        "critical_alert_count": crit_alerts,
        "high_alert_count": high_alerts,
        "merkle_root": child_root,
        "merkle_root_source": root_source,
        "kpis": kpis,
        "summary": _clean_single_line(
            res.get("summary") or f"{status}: Cash {_fmt_usd(total_cash_c)}, Uninsured {_fmt_usd(pre_unins_c)}"
        ),
        "used_custom_override": used_override,
    }
    rubric = {
        "pillar_id": pillar_id,
        "pillar_name": _PILLAR_META[pillar_id]["name"],
        "status": status,
        "max_points": max_pts,
        "earned_points": earned,
        "deducted_points": max_pts - earned,
        "score_pct": round(earned / max_pts * 100.0, 2),
        "verified": verified,
        "rationale": "; ".join(f"{b['criterion']} ({b['earned']}/{b['max']})" for b in breakdown),
        "breakdown": breakdown,
    }
    return pillar, rubric, resolutions


def _evaluate_rev_rec(
    res: dict[str, Any],
    *,
    used_override: bool,
) -> tuple[dict[str, Any], dict[str, Any], list[dict[str, Any]]]:
    pillar_id = "rev_rec"
    max_pts = PILLAR_WEIGHTS[pillar_id]
    status = str(res.get("status") or "AUDIT_READY")
    ps = _as_dict(res.get("period_summary"))
    checks = {
        "ssp_conservation_verified": bool(res.get("ssp_conservation_verified")),
        "recognition_conservation_verified": bool(res.get("recognition_conservation_verified")),
        "rollforward_conservation_verified": bool(res.get("rollforward_conservation_verified")),
        "liability_split_verified": bool(res.get("liability_split_verified")),
        "journal_balanced": bool(res.get("journal_balanced")),
    }
    verified = all(checks.values())

    net_tcv_c = _int_cents(ps, "total_contract_value_cents", "total_contract_value_usd")
    period_rec_c = _int_cents(ps, "period_recognized_cents", "period_recognized_usd")
    end_def_c = _int_cents(ps, "ending_deferred_cents", "ending_deferred_usd")
    st_def_c = _int_cents(ps, "short_term_deferred_cents", "short_term_deferred_usd")
    lt_def_c = _int_cents(ps, "long_term_deferred_cents", "long_term_deferred_usd")
    b2b = ps.get("book_to_bill_ratio")
    contract_count = int(ps.get("contract_count", len(res.get("contracts") or [])) or 0)

    alerts = [a for a in (res.get("alerts") or []) if isinstance(a, dict)]
    crit_alerts = sum(1 for a in alerts if str(a.get("severity") or "").upper() == "CRITICAL")
    high_alerts = sum(1 for a in alerts if str(a.get("severity") or "").upper() == "HIGH")
    med_alerts = [a for a in alerts if str(a.get("severity") or "").upper() == "MEDIUM"]

    # Weighted 11-pt breakdown: 5 (5-way ASC 606 invariants) + 5 (audit status) + 1 (disclosure cleanliness) = 11
    cons_pts = 5 if verified else 0
    if status == "AUDIT_READY":
        audit_pts = 5
        audit_detail = f"AUDIT_READY across {contract_count} contract(s) (Ending Deferred {_fmt_usd(end_def_c)})"
    else:
        audit_pts = 2
        audit_detail = "REVIEW_REQUIRED: technical accounting review required on ASC 606 schedules"

    has_actionable = bool(crit_alerts or high_alerts or med_alerts)
    disc_pts = 0 if has_actionable else 1
    disc_detail = (
        f"{len(med_alerts) + high_alerts + crit_alerts} ASC 606 disclosure / concentration watch item(s)"
        if has_actionable
        else "Zero backlog concentration or long-term deferred disclosure alerts"
    )

    breakdown = [
        _make_criterion(
            "5-Way ASC 606 SSP, Waterfall, Split & GL Conservation",
            cons_pts,
            5,
            "All 5 ASC 606 conservation & GL invariants verified at 0c drift"
            if verified
            else "ASC 606 conservation invariant failed",
        ),
        _make_criterion("ASC 606 External Audit Readiness", audit_pts, 5, audit_detail),
        _make_criterion("Backlog Diversification & Footnote Hygiene", disc_pts, 1, disc_detail),
    ]
    earned = sum(b["earned"] for b in breakdown)

    resolutions: list[dict[str, Any]] = []
    if status != "AUDIT_READY" or crit_alerts > 0 or high_alerts > 0:
        sev = "CRITICAL" if (not verified or crit_alerts > 0) else "HIGH"
        resolutions.append(
            _make_resolution(
                resolution_id="RES-REVREC-AUDIT-SIGN-OFF",
                pillar_id=pillar_id,
                severity=sev,
                title=f"Complete ASC 606 revenue recognition technical review ({_fmt_usd(end_def_c)} deferred)",
                impact_usd_cents=end_def_c,
                recommended_motion=(
                    f"Resolve ASC 606 review flags across {contract_count} contract(s) "
                    f"({_fmt_usd(net_tcv_c)} net TCV) prior to quarterly audit sign-off."
                ),
                target_timeline="Within 10 Days",
                citation="[rev_rec:status]",
            )
        )
    elif med_alerts:
        conc_alert = next(
            (a for a in med_alerts if str(a.get("code") or "") == "UNRECOGNIZED_BACKLOG_CONCENTRATION"),
            med_alerts[0],
        )
        impact_c = _int_cents(conc_alert, "amount_cents", "amount_usd") or end_def_c
        lt_note = (
            f" and present {_fmt_usd(lt_def_c)} as Non-Current Deferred Revenue under ASC 606-10-45-2"
            if lt_def_c > 0
            else ""
        )
        resolutions.append(
            _make_resolution(
                resolution_id="RES-REVREC-BACKLOG-DISCLOSURE",
                pillar_id=pillar_id,
                severity="MEDIUM",
                title=(
                    f"Approve ASC 606 backlog concentration & deferred revenue disclosures "
                    f"({_fmt_usd(impact_c)})"
                ),
                impact_usd_cents=impact_c,
                recommended_motion=(
                    f"Review {conc_alert.get('title', 'backlog concentration')} "
                    f"({_fmt_usd(impact_c)}){lt_note}."
                ),
                target_timeline="Next Audit Committee Review",
                citation=f"[rev_rec:{conc_alert.get('code', 'disclosure')}]",
            )
        )

    child_root, root_source = _derive_child_merkle_root(pillar_id, res)
    kpis = {
        "contract_count": contract_count,
        "net_tcv_cents": net_tcv_c,
        "net_tcv_usd": _cents_to_usd(net_tcv_c),
        "period_recognized_cents": period_rec_c,
        "period_recognized_usd": _cents_to_usd(period_rec_c),
        "ending_deferred_cents": end_def_c,
        "ending_deferred_usd": _cents_to_usd(end_def_c),
        "short_term_deferred_cents": st_def_c,
        "short_term_deferred_usd": _cents_to_usd(st_def_c),
        "long_term_deferred_cents": lt_def_c,
        "long_term_deferred_usd": _cents_to_usd(lt_def_c),
        "book_to_bill_ratio": b2b,
    }
    pillar = {
        "pillar_id": pillar_id,
        "engine_id": pillar_id,
        "pillar_name": _PILLAR_META[pillar_id]["name"],
        "category": _PILLAR_META[pillar_id]["category"],
        "schema_version": str(res.get("schema_version") or "revrec-1.0"),
        "status": status,
        "verified": verified,
        "verification_checks": checks,
        "earned_points": earned,
        "max_points": max_pts,
        "score_pct": round(earned / max_pts * 100.0, 2),
        "alert_count": len(alerts),
        "critical_alert_count": crit_alerts,
        "high_alert_count": high_alerts,
        "merkle_root": child_root,
        "merkle_root_source": root_source,
        "kpis": kpis,
        "summary": _clean_single_line(
            res.get("summary") or f"{status}: Deferred {_fmt_usd(end_def_c)}, Recognized {_fmt_usd(period_rec_c)}"
        ),
        "used_custom_override": used_override,
    }
    rubric = {
        "pillar_id": pillar_id,
        "pillar_name": _PILLAR_META[pillar_id]["name"],
        "status": status,
        "max_points": max_pts,
        "earned_points": earned,
        "deducted_points": max_pts - earned,
        "score_pct": round(earned / max_pts * 100.0, 2),
        "verified": verified,
        "rationale": "; ".join(f"{b['criterion']} ({b['earned']}/{b['max']})" for b in breakdown),
        "breakdown": breakdown,
    }
    return pillar, rubric, resolutions


def _evaluate_intercompany(
    res: dict[str, Any],
    *,
    used_override: bool,
) -> tuple[dict[str, Any], dict[str, Any], list[dict[str, Any]]]:
    pillar_id = "intercompany_consolidation"
    max_pts = PILLAR_WEIGHTS[pillar_id]
    status = str(res.get("status") or "CONSOLIDATED_CLEAN")
    cons_is = _as_dict(res.get("consolidated_income_statement"))
    cons_bs = _as_dict(res.get("consolidated_balance_sheet"))
    checks = {
        "all_entities_balanced": bool(res.get("all_entities_balanced")),
        "eliminations_balanced": bool(res.get("eliminations_balanced")),
        "consolidated_balanced": bool(res.get("consolidated_balanced")),
        "consolidation_conservation_verified": bool(res.get("consolidation_conservation_verified")),
        "cta_conservation_verified": bool(res.get("cta_conservation_verified")),
    }
    verified = all(checks.values())

    entity_count = int(res.get("entity_count", len(res.get("entities") or [])) or 0)
    cons_rev_c = _int_cents(cons_is, "total_revenue_cents", "total_revenue_usd")
    cons_ni_c = _int_cents(cons_is, "net_income_cents", "net_income_usd")
    cons_assets_c = _int_cents(cons_bs, "total_assets_cents", "total_assets_usd")
    cons_equity_c = _int_cents(cons_bs, "total_equity_cents", "total_equity_usd")
    total_elim_c = _int_cents(res, "total_eliminations_cents", "total_eliminations_usd")
    unrealized_c = _int_cents(
        res, "unrealized_inventory_profit_cents", "unrealized_inventory_profit_usd"
    )
    cta_c = _int_cents(res, "total_cta_cents", "total_cta_usd")
    mismatch_c = _int_cents(res, "total_mismatch_cents", "total_mismatch_usd")
    mismatches = [m for m in (res.get("mismatches") or []) if isinstance(m, dict)]

    alerts = [a for a in (res.get("alerts") or []) if isinstance(a, dict)]
    crit_alerts = sum(
        1 for a in alerts if str(a.get("severity") or "").upper() in ("CRITICAL", "ERROR")
    )
    high_alerts = sum(1 for a in alerts if str(a.get("severity") or "").upper() == "HIGH")

    # Weighted 11-pt breakdown: 5 (5-way consolidation invariants) + 5 (status) + 1 (zero suspense) = 11
    cons_pts = 5 if verified else 0
    if status == "CONSOLIDATED_CLEAN":
        stat_pts = 5
        stat_detail = f"CONSOLIDATED_CLEAN across {entity_count} legal entities ({_fmt_usd(total_elim_c)} eliminated)"
    elif status == "RECONCILIATION_ACTION_NEEDED":
        stat_pts = 3
        stat_detail = f"RECONCILIATION_ACTION_NEEDED: {len(mismatches)} reciprocal mismatch(es) ({_fmt_usd(mismatch_c)} suspense)"
    else:
        stat_pts = 0
        stat_detail = "UNBALANCED_ENTITY_ERROR: subsidiary trial balance failed Assets == Liabilities + Equity"

    susp_pts = 1 if mismatch_c == 0 else 0
    susp_detail = (
        "Zero intercompany suspense balance"
        if mismatch_c == 0
        else f"{_fmt_usd(mismatch_c)} reclassified to intercompany suspense"
    )

    breakdown = [
        _make_criterion(
            "5-Way Multi-Entity, Elimination & ASC 830 CTA Conservation",
            cons_pts,
            5,
            "All 5 consolidation & CTA conservation checks verified at 0c drift"
            if verified
            else "Intercompany consolidation tie-out failed",
        ),
        _make_criterion("Group Consolidation Cleanliness", stat_pts, 5, stat_detail),
        _make_criterion("Zero Intercompany Suspense Balance", susp_pts, 1, susp_detail),
    ]
    earned = sum(b["earned"] for b in breakdown)

    resolutions: list[dict[str, Any]] = []
    if status == "UNBALANCED_ENTITY_ERROR" or not verified:
        resolutions.append(
            _make_resolution(
                resolution_id="RES-INTERCO-ENTITY-BALANCE",
                pillar_id=pillar_id,
                severity="CRITICAL",
                title="Correct unbalanced subsidiary trial balance in group consolidation",
                impact_usd_cents=max(mismatch_c, cons_assets_c),
                recommended_motion=(
                    "Halt consolidated statutory filing until every subsidiary balance sheet and "
                    "elimination entry reconciles with 0c imbalance."
                ),
                target_timeline="Immediate (0-5 Days)",
                citation="[intercompany_consolidation:all_entities_balanced]",
            )
        )
    elif mismatch_c > 0:
        first_m = mismatches[0] if mismatches else {}
        pair_id = str(first_m.get("pair_id") or "IC-PAIR")
        seller = str(first_m.get("seller_entity_id") or "Entity A")
        buyer = str(first_m.get("buyer_entity_id") or "Entity B")
        resolutions.append(
            _make_resolution(
                resolution_id="RES-INTERCO-SUSPENSE-CLEAR",
                pillar_id=pillar_id,
                severity="MEDIUM",
                title=(
                    f"Clear {_fmt_usd(mismatch_c)} intercompany reciprocal mismatch "
                    f"({pair_id}: {seller} vs {buyer})"
                ),
                impact_usd_cents=mismatch_c,
                recommended_motion=(
                    f"Reconcile FX/cutoff timing variance on {pair_id} ({seller} vs {buyer}) to clear "
                    f"{_fmt_usd(mismatch_c)} out of intercompany suspense prior to external audit lock."
                ),
                target_timeline="Within 14 Days",
                citation=f"[intercompany_consolidation:{pair_id}]",
            )
        )

    child_root, root_source = _derive_child_merkle_root(pillar_id, res)
    kpis = {
        "entity_count": entity_count,
        "consolidated_revenue_cents": cons_rev_c,
        "consolidated_revenue_usd": _cents_to_usd(cons_rev_c),
        "consolidated_net_income_cents": cons_ni_c,
        "consolidated_net_income_usd": _cents_to_usd(cons_ni_c),
        "consolidated_total_assets_cents": cons_assets_c,
        "consolidated_total_assets_usd": _cents_to_usd(cons_assets_c),
        "consolidated_total_equity_cents": cons_equity_c,
        "consolidated_total_equity_usd": _cents_to_usd(cons_equity_c),
        "total_eliminations_cents": total_elim_c,
        "total_eliminations_usd": _cents_to_usd(total_elim_c),
        "unrealized_inventory_profit_cents": unrealized_c,
        "unrealized_inventory_profit_usd": _cents_to_usd(unrealized_c),
        "total_cta_cents": cta_c,
        "total_cta_usd": _cents_to_usd(cta_c),
        "total_mismatch_cents": mismatch_c,
        "total_mismatch_usd": _cents_to_usd(mismatch_c),
    }
    pillar = {
        "pillar_id": pillar_id,
        "engine_id": pillar_id,
        "pillar_name": _PILLAR_META[pillar_id]["name"],
        "category": _PILLAR_META[pillar_id]["category"],
        "schema_version": str(res.get("schema_version") or "interco-1.0"),
        "status": status,
        "verified": verified,
        "verification_checks": checks,
        "earned_points": earned,
        "max_points": max_pts,
        "score_pct": round(earned / max_pts * 100.0, 2),
        "alert_count": len(alerts),
        "critical_alert_count": crit_alerts,
        "high_alert_count": high_alerts,
        "merkle_root": child_root,
        "merkle_root_source": root_source,
        "kpis": kpis,
        "summary": _clean_single_line(
            res.get("summary") or f"{status}: Consolidated Rev {_fmt_usd(cons_rev_c)} ({entity_count} entities)"
        ),
        "used_custom_override": used_override,
    }
    rubric = {
        "pillar_id": pillar_id,
        "pillar_name": _PILLAR_META[pillar_id]["name"],
        "status": status,
        "max_points": max_pts,
        "earned_points": earned,
        "deducted_points": max_pts - earned,
        "score_pct": round(earned / max_pts * 100.0, 2),
        "verified": verified,
        "rationale": "; ".join(f"{b['criterion']} ({b['earned']}/{b['max']})" for b in breakdown),
        "breakdown": breakdown,
    }
    return pillar, rubric, resolutions


# ---------------------------------------------------------------------------
# Merkle-of-Merkles Builder & Independent Verifier
# ---------------------------------------------------------------------------


def _build_merkle_of_merkles(
    *,
    company_name: str,
    quarter: str,
    pillars: list[dict[str, Any]],
) -> tuple[dict[str, Any], str, bool]:
    """Build RFC-6962 binary SHA-256 Merkle tree over the 8 canonical pillar commitments."""
    raw_commitments: list[dict[str, Any]] = []
    leaf_hashes: list[str] = []

    for pillar in pillars:
        commitment_payload = {
            "company_name": company_name,
            "quarter": quarter,
            "pillar_id": str(pillar["pillar_id"]),
            "schema_version": str(pillar["schema_version"]),
            "status": str(pillar["status"]),
            "verified": bool(pillar["verified"]),
            "earned_points": int(pillar["earned_points"]),
            "max_points": int(pillar["max_points"]),
            "alert_count": int(pillar["alert_count"]),
            "child_merkle_root": str(pillar["merkle_root"]),
            "merkle_root_source": str(pillar["merkle_root_source"]),
        }
        leaf_hash = _hash_leaf(_canonical_json(commitment_payload))
        leaf_hashes.append(leaf_hash)
        pillar["merkle_leaf_hash"] = leaf_hash
        raw_commitments.append(
            {
                "pillar_id": commitment_payload["pillar_id"],
                "schema_version": commitment_payload["schema_version"],
                "status": commitment_payload["status"],
                "verified": commitment_payload["verified"],
                "earned_points": commitment_payload["earned_points"],
                "max_points": commitment_payload["max_points"],
                "alert_count": commitment_payload["alert_count"],
                "child_merkle_root": commitment_payload["child_merkle_root"],
                "merkle_root_source": commitment_payload["merkle_root_source"],
                "leaf_hash": leaf_hash,
            }
        )

    master_root = _merkle_root(leaf_hashes)
    pillar_commitments: list[dict[str, Any]] = []
    for idx, comm in enumerate(raw_commitments):
        proof_path = _merkle_proof(leaf_hashes, idx)
        pillar_commitments.append({**comm, "merkle_proof": proof_path})

    native_count = sum(
        1 for c in pillar_commitments if str(c["merkle_root_source"]).startswith("native:")
    )
    derived_count = len(pillar_commitments) - native_count

    # Independent self-verification of every child root, leaf hash, master root, and O(log N) proof
    all_roots_valid = _is_hex64(master_root) and all(
        _is_hex64(c["child_merkle_root"]) and _is_hex64(c["leaf_hash"])
        for c in pillar_commitments
    )
    all_proofs_valid = all(
        _verify_merkle_proof(str(c["leaf_hash"]), c["merkle_proof"], master_root)
        for c in pillar_commitments
    )
    recomputed_root = _merkle_root([str(c["leaf_hash"]) for c in pillar_commitments])
    verified = bool(
        len(pillar_commitments) == len(PILLAR_ENGINE_IDS)
        and all_roots_valid
        and all_proofs_valid
        and recomputed_root == master_root
    )

    tree_depth = int(math.ceil(math.log2(len(leaf_hashes)))) if len(leaf_hashes) > 1 else 0
    chain_doc: dict[str, Any] = {
        "algorithm": "SHA-256-Merkle-RFC6962",
        "domain_separation": {"leaf_prefix_hex": "00", "node_prefix_hex": "01"},
        "leaf_count": len(pillar_commitments),
        "tree_depth": tree_depth,
        "board_pack_merkle_root": master_root,
        "native_root_count": native_count,
        "derived_root_count": derived_count,
        "pillar_commitments": pillar_commitments,
        "verified": verified,
    }
    return chain_doc, master_root, verified


def verify_board_pack_merkle_chain(result: dict[str, Any]) -> dict[str, Any]:
    """Independently verify a generated Board Pack's Merkle-of-Merkles chain without mutating it."""
    if not isinstance(result, dict):
        return {"verified": False, "failed_checks": ["result_is_dict"]}

    failed: list[str] = []
    company = str(result.get("company_name") or "")
    quarter = str(result.get("quarter") or "")
    claimed_root = str(result.get("board_pack_merkle_root") or "")
    chain = _as_dict(result.get("merkle_chain"))
    commitments_raw = chain.get("pillar_commitments")
    commitments = (
        [c for c in commitments_raw if isinstance(c, dict)]
        if isinstance(commitments_raw, list)
        else []
    )
    if len(commitments) != len(PILLAR_ENGINE_IDS):
        failed.append("pillar_commitment_count")

    pillar_ids = [str(c.get("pillar_id") or "") for c in commitments]
    if tuple(pillar_ids) != PILLAR_ENGINE_IDS:
        failed.append("pillar_order")

    recomputed_leaves: list[str] = []
    for comm in commitments:
        if not _is_hex64(comm.get("child_merkle_root")):
            failed.append(f"child_root:{comm.get('pillar_id')}")
        payload = {
            "company_name": company,
            "quarter": quarter,
            "pillar_id": str(comm.get("pillar_id") or ""),
            "schema_version": str(comm.get("schema_version") or ""),
            "status": str(comm.get("status") or ""),
            "verified": bool(comm.get("verified")),
            "earned_points": int(comm.get("earned_points", 0) or 0),
            "max_points": int(comm.get("max_points", 0) or 0),
            "alert_count": int(comm.get("alert_count", 0) or 0),
            "child_merkle_root": str(comm.get("child_merkle_root") or ""),
            "merkle_root_source": str(comm.get("merkle_root_source") or ""),
        }
        expected_leaf = _hash_leaf(_canonical_json(payload))
        recomputed_leaves.append(expected_leaf)
        if expected_leaf != str(comm.get("leaf_hash") or ""):
            failed.append(f"leaf_hash:{comm.get('pillar_id')}")
        proof = comm.get("merkle_proof")
        if not isinstance(proof, list) or not _verify_merkle_proof(expected_leaf, proof, claimed_root):
            failed.append(f"merkle_proof:{comm.get('pillar_id')}")

    recomputed_root = _merkle_root(recomputed_leaves) if recomputed_leaves else ""
    if not _is_hex64(claimed_root) or recomputed_root != claimed_root:
        failed.append("board_pack_merkle_root")
    if str(chain.get("board_pack_merkle_root") or "") != claimed_root:
        failed.append("chain_root_parity")

    return {
        "verified": len(failed) == 0,
        "board_pack_merkle_root": claimed_root,
        "recomputed_root": recomputed_root,
        "leaf_count": len(commitments),
        "failed_checks": failed,
    }


# ---------------------------------------------------------------------------
# Strict-CSP Zero-CDN Printable HTML Executive Board Packet Renderer
# ---------------------------------------------------------------------------


def _verify_strict_csp_html(html_doc: str, *, expected_merkle_root: str = "") -> bool:
    """Verify strict-CSP, zero-CDN, zero-JPEG, responsive print & SVG invariants on rendered HTML."""
    if not isinstance(html_doc, str) or not html_doc.strip():
        return False
    expected_meta = f'<meta http-equiv="Content-Security-Policy" content="{BOARD_PACK_HTML_CSP}">'
    if expected_meta not in html_doc:
        return False
    if _EXTERNAL_URL_RE.search(html_doc):
        return False
    if _JPEG_REF_RE.search(html_doc):
        return False
    if _DISALLOWED_HTML_TAG_RE.search(html_doc):
        return False
    if ".tbl-wrap" not in html_doc or "overflow-x: auto" not in html_doc:
        return False
    if "@media print" not in html_doc:
        return False
    if "<svg" not in html_doc or "</svg>" not in html_doc:
        return False
    return not (expected_merkle_root and expected_merkle_root not in html_doc)


def _svg_governance_scorecard(
    score: int,
    grade: str,
    status: str,
    pillars: list[dict[str, Any]],
) -> str:
    """Render pure inline SVG radial Board Readiness Gauge + 8-pillar weighted scorecard bar chart."""
    clamped = max(0, min(100, int(score or 0)))
    if clamped >= 90:
        arc_color = "#059669"
    elif clamped >= 80:
        arc_color = "#2563eb"
    elif clamped >= 70:
        arc_color = "#0891b2"
    elif clamped >= 60:
        arc_color = "#d97706"
    else:
        arc_color = "#dc2626"

    cx, cy, r = 112.0, 128.0, 76.0
    x0, y0 = cx - r, cy
    x1, y1 = cx + r, cy

    fg_arc = ""
    if clamped > 0:
        if clamped >= 100:
            fx, fy = x1, y1
        else:
            theta = math.pi * (1.0 - clamped / 100.0)
            fx = cx + r * math.cos(theta)
            fy = cy - r * math.sin(theta)
        fg_arc = (
            f'<path d="M {x0:.1f} {y0:.1f} A {r:.1f} {r:.1f} 0 0 1 {fx:.1f} {fy:.1f}" '
            f'fill="none" stroke="{arc_color}" stroke-width="15" stroke-linecap="round"/>'
        )

    bar_rows: list[str] = []
    max_bar_w = 240.0
    for idx, pillar in enumerate(pillars):
        pid = str(pillar.get("pillar_id") or "")
        meta = _PILLAR_META.get(pid, {"short_name": pid, "color": "#2563eb"})
        earned = max(0, int(pillar.get("earned_points", 0) or 0))
        max_p = max(1, int(pillar.get("max_points", 1) or 1))
        ratio = min(1.0, earned / max_p)
        bw = round(ratio * max_bar_w, 1)
        y = 18 + idx * 24
        bar_color = "#059669" if ratio >= 0.8 else ("#d97706" if ratio >= 0.5 else "#dc2626")
        bar_rows.append(
            f'<text x="236" y="{y + 11}" font-size="11" font-weight="600" fill="currentColor">'
            f"{_esc(meta['short_name'])}</text>"
            f'<rect x="356" y="{y}" width="{max_bar_w:.0f}" height="13" rx="6" fill="currentColor" opacity="0.12"/>'
            f'<rect x="356" y="{y}" width="{bw:.1f}" height="13" rx="6" fill="{bar_color}"/>'
            f'<text x="606" y="{y + 11}" font-size="11" font-weight="700" fill="currentColor">'
            f"{earned}/{max_p}</text>"
        )

    return (
        '<svg class="chart-svg" viewBox="0 0 660 220" role="img" '
        f'aria-label="Board Readiness Governance Score {clamped} out of 100, Grade {_esc(grade)}">'
        f'<path d="M {x0:.1f} {y0:.1f} A {r:.1f} {r:.1f} 0 0 1 {x1:.1f} {y1:.1f}" '
        'fill="none" stroke="currentColor" stroke-opacity="0.14" stroke-width="15" stroke-linecap="round"/>'
        f"{fg_arc}"
        f'<text x="{cx:.0f}" y="102" text-anchor="middle" font-size="34" font-weight="800" fill="currentColor">{clamped}</text>'
        f'<text x="{cx:.0f}" y="126" text-anchor="middle" font-size="14" font-weight="700" fill="{arc_color}">'
        f"Grade {_esc(grade)}</text>"
        f'<text x="{cx:.0f}" y="148" text-anchor="middle" font-size="10.5" fill="currentColor" opacity="0.72">'
        "Board Readiness / 100</text>"
        f'<text x="{cx:.0f}" y="168" text-anchor="middle" font-size="9.5" font-weight="700" fill="{arc_color}">'
        f"{_esc(status)}</text>"
        f'{"".join(bar_rows)}'
        "</svg>"
    )


def _status_badge_class(status: str) -> str:
    st = status.upper()
    if st in (
        "BOARD_READY",
        "TIED_OUT_CLEAN",
        "HYPERGROWTH",
        "HEALTHY",
        "COMFORTABLE",
        "COMPLIANT",
        "OPTIMIZED",
        "AUDIT_READY",
        "CONSOLIDATED_CLEAN",
    ):
        return "badge-ok"
    if st in (
        "CRITICAL_GOVERNANCE_ALERT",
        "TIE_OUT_FAILURE",
        "SQUEEZE_RISK",
        "COVENANT_BREACH",
        "FDIC_RISK_CRITICAL",
        "UNBALANCED_ENTITY_ERROR",
        "CONTRACTION_RISK",
    ):
        return "badge-danger"
    return "badge-warn"


def _severity_badge_class(severity: str) -> str:
    sev = severity.upper()
    if sev == "CRITICAL":
        return "badge-danger"
    if sev == "HIGH":
        return "badge-warn"
    if sev == "MEDIUM":
        return "badge-info"
    return "badge-neutral"


def render_board_pack_html(result: dict[str, Any]) -> str:
    """Render a self-contained, Zero-CDN, Strict-CSP Printable HTML Executive Board Packet.

    Pure sidecar: NEVER mutates `result`.
    Enforces `<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; img-src data:;">`,
    zero external URLs, zero `.jpg`/`.jpeg` assets, responsive `.tbl-wrap { overflow-x: auto }`,
    `@media print`, inline SVG 8-pillar Governance Scorecard bar chart, and Merkle-of-Merkles footer.
    """
    rep = _as_dict(result)
    company = str(rep.get("company_name") or _DEFAULT_COMPANY_NAME)
    quarter = str(rep.get("quarter") or _DEFAULT_QUARTER)
    prepared_for = str(rep.get("prepared_for") or _DEFAULT_PREPARED_FOR)
    schema = str(rep.get("schema_version") or SCHEMA_VERSION)
    status = str(rep.get("status") or "ACTION_ITEMS_REQUIRED")
    score = int(rep.get("governance_score", 0) or 0)
    grade = str(rep.get("governance_grade") or _grade_for_score(score))
    summary = str(rep.get("summary") or "")
    pillars = [p for p in (rep.get("pillars") or []) if isinstance(p, dict)]
    rubric = [r for r in (rep.get("governance_rubric") or []) if isinstance(r, dict)]
    resolutions = [r for r in (rep.get("board_resolutions") or []) if isinstance(r, dict)]
    kpis = _as_dict(rep.get("executive_kpis"))
    merkle_chain = _as_dict(rep.get("merkle_chain"))
    commitments = [c for c in (merkle_chain.get("pillar_commitments") or []) if isinstance(c, dict)]
    master_root = str(rep.get("board_pack_merkle_root") or "")
    all_sub_ok = bool(rep.get("all_subengines_verified"))
    merkle_ok = bool(rep.get("merkle_chain_verified"))
    rubric_ok = bool(rep.get("governance_score_valid"))

    grade_cls = "badge-ok" if grade in ("A", "B") else ("badge-warn" if grade == "C" else "badge-danger")
    status_cls = _status_badge_class(status)

    # 8-Pillar Audit Matrix rows
    pillar_rows: list[str] = []
    for p in pillars:
        p_status = str(p.get("status") or "")
        p_ver = bool(p.get("verified"))
        p_earned = int(p.get("earned_points", 0) or 0)
        p_max = int(p.get("max_points", 0) or 0)
        p_alerts = int(p.get("alert_count", 0) or 0)
        p_root = str(p.get("merkle_root") or "")
        p_src = str(p.get("merkle_root_source") or "")
        pillar_rows.append(
            "<tr>"
            f"<td><strong>{_esc(p.get('pillar_name') or p.get('pillar_id') or '')}</strong>"
            f'<div class="muted"><code class="cite">{_esc(p.get("pillar_id") or "")}</code> · '
            f"{_esc(p.get('schema_version') or '')}</div></td>"
            f'<td><span class="badge {_status_badge_class(p_status)}">{_esc(p_status)}</span></td>'
            f'<td><span class="badge {"badge-ok" if p_ver else "badge-danger"}">'
            f'{"VERIFIED" if p_ver else "FAILED"}</span></td>'
            f'<td class="num"><strong>{p_earned}/{p_max}</strong></td>'
            f'<td class="num">{p_alerts}</td>'
            f"<td>{_esc(p.get('summary') or '')}</td>"
            f'<td class="mono">{_esc(p_root[:14])}…<div class="muted">{_esc(p_src)}</div></td>'
            "</tr>"
        )

    # 100-Point Rubric rows
    rubric_rows: list[str] = []
    for item in rubric:
        r_earned = int(item.get("earned_points", 0) or 0)
        r_max = int(item.get("max_points", 0) or 0)
        r_ded = int(item.get("deducted_points", r_max - r_earned) or 0)
        rubric_rows.append(
            "<tr>"
            f"<td><strong>{_esc(item.get('pillar_name') or item.get('pillar_id') or '')}</strong></td>"
            f'<td class="num">{r_max}</td>'
            f'<td class="num"><strong>{r_earned}</strong></td>'
            f'<td class="num">{f"-{r_ded}" if r_ded > 0 else "0"}</td>'
            f"<td>{_esc(item.get('rationale') or '')}</td>"
            "</tr>"
        )
    rubric_max_sum = sum(int(r.get("max_points", 0) or 0) for r in rubric)
    rubric_earned_sum = sum(int(r.get("earned_points", 0) or 0) for r in rubric)

    # Prioritized Board Resolutions rows
    res_rows: list[str] = []
    for idx, res_item in enumerate(resolutions, 1):
        sev = str(res_item.get("severity") or "MEDIUM")
        imp_c = _int_cents(res_item, "impact_usd_cents", "impact_usd")
        res_rows.append(
            "<tr>"
            f"<td><strong>#{int(res_item.get('rank', idx) or idx)}</strong></td>"
            f'<td><span class="badge {_severity_badge_class(sev)}">{_esc(sev)}</span></td>'
            f'<td><code class="cite">{_esc(res_item.get("resolution_id") or "")}</code>'
            f'<div class="muted">{_esc(res_item.get("pillar_id") or "")}</div></td>'
            f'<td class="num"><strong>{_esc(_fmt_usd(imp_c))}</strong></td>'
            f"<td><strong>{_esc(res_item.get('title') or '')}</strong>"
            f'<div class="muted">{_esc(res_item.get("recommended_motion") or "")}</div></td>'
            f"<td>{_esc(res_item.get('owner') or '')}"
            f'<div class="muted">{_esc(res_item.get("target_timeline") or "")}</div></td>'
            "</tr>"
        )

    if res_rows:
        res_exposure_c = sum(_int_cents(r, "impact_usd_cents", "impact_usd") for r in resolutions)
        resolutions_html = (
            '<div class="tbl-wrap"><table class="tbl"><thead><tr>'
            '<th>Rank</th><th>Severity</th><th>Resolution ID</th><th class="num">Quantified Impact</th>'
            "<th>Executive Motion &amp; Rationale</th><th>Owner &amp; Timeline</th>"
            f"</tr></thead><tbody>{''.join(res_rows)}</tbody>"
            '<tfoot><tr class="tot-row">'
            f'<td colspan="3"><strong>Total Quantified Governance Exposure ({len(resolutions)} motion(s))</strong></td>'
            f'<td class="num"><strong>{_esc(_fmt_usd(res_exposure_c))}</strong></td>'
            '<td colspan="2" class="muted">Sorted deterministically by (severity_rank, -impact_usd_cents, resolution_id)</td>'
            "</tr></tfoot></table></div>"
        )
    else:
        resolutions_html = (
            '<p class="ok-banner">Zero open Board governance resolutions — all 8 institutional pillars operating clean.</p>'
        )

    # Merkle-of-Merkles provenance footer rows
    merkle_rows: list[str] = []
    for comm in commitments:
        hops = len(comm.get("merkle_proof") or [])
        merkle_rows.append(
            "<tr>"
            f'<td><code class="cite">{_esc(comm.get("pillar_id") or "")}</code></td>'
            f"<td>{_esc(comm.get('merkle_root_source') or '')}</td>"
            f'<td class="mono">{_esc(str(comm.get("child_merkle_root") or ""))}</td>'
            f'<td class="mono">{_esc(str(comm.get("leaf_hash") or "")[:20])}… ({hops} hops)</td>'
            "</tr>"
        )

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="{BOARD_PACK_HTML_CSP}">
<title>Omni-One Executive Board Pack — {_esc(company)} ({_esc(quarter)})</title>
<style>
:root {{
  --bg: #f8fafc; --card: #ffffff; --fg: #0f172a; --muted: #475569;
  --border: #e2e8f0; --accent: #2563eb; --ok: #059669; --warn: #d97706; --danger: #dc2626;
  --code-bg: #f1f5f9;
}}
@media (prefers-color-scheme: dark) {{
  :root {{
    --bg: #0b1120; --card: #111827; --fg: #f1f5f9; --muted: #94a3b8;
    --border: #1e293b; --accent: #60a5fa; --ok: #34d399; --warn: #fbbf24; --danger: #f87171;
    --code-bg: #1e293b;
  }}
}}
* {{ box-sizing: border-box; }}
body {{
  margin: 0; padding: 24px; background: var(--bg); color: var(--fg);
  font-family: system-ui, -apple-system, Segoe UI, Roboto, Helvetica, Arial, sans-serif;
  line-height: 1.45; font-size: 14px;
}}
.wrap {{ max-width: 1180px; margin: 0 auto; }}
header {{
  display: flex; flex-wrap: wrap; justify-content: space-between; align-items: flex-start;
  gap: 14px; margin-bottom: 18px; padding-bottom: 14px; border-bottom: 2px solid var(--border);
}}
h1 {{ margin: 0 0 4px 0; font-size: 22px; letter-spacing: -0.02em; }}
h2 {{ margin: 0 0 12px 0; font-size: 13px; text-transform: uppercase; letter-spacing: 0.06em; color: var(--muted); }}
.headline {{ margin: 6px 0 0 0; font-size: 14px; font-weight: 600; }}
.badges {{ display: flex; flex-wrap: wrap; gap: 6px; }}
.kpi-grid {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(195px, 1fr)); gap: 12px; margin-bottom: 16px; }}
.kpi {{ background: var(--card); border: 1px solid var(--border); border-radius: 10px; padding: 14px; }}
.kpi .lbl {{ font-size: 11px; text-transform: uppercase; color: var(--muted); display: block; letter-spacing: 0.04em; }}
.kpi .val {{ font-size: 21px; font-weight: 800; margin-top: 4px; display: block; }}
.kpi .sub {{ font-size: 12px; color: var(--muted); }}
.card {{ background: var(--card); border: 1px solid var(--border); border-radius: 10px; padding: 16px; margin-bottom: 16px; }}
.chart-svg {{ width: 100%; height: auto; display: block; }}
.badge {{
  display: inline-block; padding: 2px 8px; border-radius: 999px; font-size: 11px; font-weight: 700; white-space: nowrap;
}}
.badge-ok {{ background: rgba(16,185,129,0.16); color: var(--ok); }}
.badge-warn {{ background: rgba(245,158,11,0.16); color: var(--warn); }}
.badge-danger {{ background: rgba(239,68,68,0.16); color: var(--danger); }}
.badge-info {{ background: rgba(59,130,246,0.16); color: var(--accent); }}
.badge-neutral {{ background: rgba(100,116,139,0.16); color: var(--muted); }}
.muted {{ color: var(--muted); font-size: 12px; }}
.cite {{ background: var(--code-bg); padding: 1px 5px; border-radius: 4px; font-size: 11px; font-family: ui-monospace, SFMono-Regular, Menlo, monospace; }}
.mono {{ font-family: ui-monospace, SFMono-Regular, Menlo, monospace; font-size: 11px; word-break: break-all; }}
.tbl-wrap {{ width: 100%; overflow-x: auto; -webkit-overflow-scrolling: touch; }}
.tbl {{ width: 100%; border-collapse: collapse; font-size: 13px; }}
.tbl th, .tbl td {{ text-align: left; padding: 8px 6px; border-bottom: 1px solid var(--border); vertical-align: top; }}
.tbl th {{ font-size: 11px; text-transform: uppercase; color: var(--muted); letter-spacing: 0.04em; }}
.tbl th.num, .tbl td.num {{ text-align: right; white-space: nowrap; }}
.tot-row td {{ border-top: 2px solid var(--border); border-bottom: none; padding-top: 10px; }}
.ok-banner {{ padding: 10px 12px; border-radius: 8px; background: rgba(16,185,129,0.12); color: var(--ok); font-weight: 600; }}
footer.merkle {{
  margin-top: 18px; padding: 16px; background: var(--card); border: 1px solid var(--border);
  border-radius: 10px; font-size: 12px;
}}
.row-head {{ display: flex; flex-wrap: wrap; align-items: center; gap: 8px; margin-bottom: 10px; }}
.hash-val {{
  font-family: ui-monospace, SFMono-Regular, Menlo, monospace; font-size: 11.5px; word-break: break-all;
  background: var(--code-bg); padding: 8px 10px; border-radius: 6px; margin: 4px 0 12px 0;
}}
@media print {{
  :root {{ --bg: #ffffff; --card: #ffffff; --fg: #0f172a; --muted: #334155; --border: #cbd5e1; --code-bg: #f1f5f9; }}
  body {{ padding: 0; font-size: 11.5px; }}
  .card, .kpi, footer.merkle {{ break-inside: avoid; }}
}}
</style>
</head>
<body>
<div class="wrap">
  <header>
    <div>
      <h1>Executive Board Pack &amp; Governance Packet · {_esc(company)}</h1>
      <div class="muted">Quarter: {_esc(quarter)} · Prepared For: {_esc(prepared_for)} · Schema: {_esc(schema)} · Zero-CDN · Offline · $0</div>
      <p class="headline">{_esc(summary)}</p>
    </div>
    <div class="badges">
      <span class="badge {grade_cls}">Grade {_esc(grade)} · {score}/100</span>
      <span class="badge {status_cls}">{_esc(status)}</span>
      <span class="badge {"badge-ok" if all_sub_ok else "badge-danger"}">8 Engines {"VERIFIED" if all_sub_ok else "CHECK FAILED"}</span>
      <span class="badge {"badge-ok" if merkle_ok else "badge-danger"}">Merkle Chain {"SEALED" if merkle_ok else "UNVERIFIED"}</span>
    </div>
  </header>

  <section class="kpi-grid">
    <div class="kpi"><span class="lbl">GAAP Net Revenue</span><span class="val">{_esc(_fmt_usd(_int_cents(kpis, "gaap_net_revenue_cents", "gaap_net_revenue_usd")))}</span><span class="sub">EBITDA {_esc(_fmt_usd(_int_cents(kpis, "gaap_ebitda_cents", "gaap_ebitda_usd")))} · GM {_esc(_fmt_pct(kpis.get("gaap_gross_margin_pct")))}</span></div>
    <div class="kpi"><span class="lbl">Consolidated Revenue</span><span class="val">{_esc(_fmt_usd(_int_cents(kpis, "consolidated_revenue_cents", "consolidated_revenue_usd")))}</span><span class="sub">Assets {_esc(_fmt_usd(_int_cents(kpis, "consolidated_total_assets_cents", "consolidated_total_assets_usd")))}</span></div>
    <div class="kpi"><span class="lbl">Recurring ARR / NRR</span><span class="val">{_esc(_fmt_usd(_int_cents(kpis, "arr_cents", "arr_usd")))}</span><span class="sub">NRR {_esc(_fmt_pct(kpis.get("nrr_pct")))} · GRR {_esc(_fmt_pct(kpis.get("grr_pct")))}</span></div>
    <div class="kpi"><span class="lbl">Corporate Treasury Cash</span><span class="val">{_esc(_fmt_usd(_int_cents(kpis, "treasury_total_cash_cents", "treasury_total_cash_usd")))}</span><span class="sub">Uninsured {_esc(_fmt_usd(_int_cents(kpis, "pre_sweep_uninsured_cents", "pre_sweep_uninsured_usd")))} · +{_esc(_fmt_usd(_int_cents(kpis, "treasury_yield_pickup_gross_cents", "treasury_yield_pickup_gross_usd")))}/yr</span></div>
    <div class="kpi"><span class="lbl">Total Credit / DSCR</span><span class="val">{_esc(_fmt_usd(_int_cents(kpis, "total_debt_cents", "total_debt_usd")))}</span><span class="sub">DSCR {_esc(_fmt_ratio(kpis.get("dscr")))} · {int(kpis.get("covenant_breach_count", 0) or 0)} breach(es)</span></div>
    <div class="kpi"><span class="lbl">ASC 606 Deferred Backlog</span><span class="val">{_esc(_fmt_usd(_int_cents(kpis, "deferred_revenue_ending_cents", "deferred_revenue_ending_usd")))}</span><span class="sub">Book-to-Bill {_esc(_fmt_ratio(kpis.get("book_to_bill_ratio")))}</span></div>
    <div class="kpi"><span class="lbl">Post-Money &amp; Control</span><span class="val">{_esc(_fmt_usd(_int_cents(kpis, "post_money_valuation_cents", "post_money_valuation_usd")))}</span><span class="sub">Founders {_esc(_fmt_pct(kpis.get("founder_post_round_ownership_pct")))} post-round</span></div>
    <div class="kpi"><span class="lbl">Board Resolutions</span><span class="val">{len(resolutions)}</span><span class="sub">{int(kpis.get("critical_resolution_count", 0) or 0)} CRITICAL · {int(kpis.get("high_resolution_count", 0) or 0)} HIGH</span></div>
  </section>

  <section class="card">
    <h2>8-Pillar Board Readiness Governance Scorecard ({score}/100 · Grade {_esc(grade)})</h2>
    {_svg_governance_scorecard(score, grade, status, pillars)}
  </section>

  <section class="card">
    <h2>Prioritized Dollar-Quantified Board Resolutions</h2>
    {resolutions_html}
  </section>

  <section class="card">
    <h2>8-Engine Institutional Audit &amp; Conservation Matrix</h2>
    <div class="tbl-wrap"><table class="tbl">
      <thead><tr><th>Pillar Engine</th><th>Status</th><th>Audit Checks</th><th class="num">Score</th><th class="num">Alerts</th><th>Executive Summary</th><th>Child Root</th></tr></thead>
      <tbody>{"".join(pillar_rows)}</tbody>
    </table></div>
  </section>

  <section class="card">
    <h2>100-Point Deterministic Governance Rubric</h2>
    <div class="tbl-wrap"><table class="tbl">
      <thead><tr><th>Pillar</th><th class="num">Max</th><th class="num">Earned</th><th class="num">Deducted</th><th>Audit Rationale</th></tr></thead>
      <tbody>{"".join(rubric_rows)}</tbody>
      <tfoot><tr class="tot-row">
        <td><strong>Total Board Readiness Score</strong> <span class="badge {"badge-ok" if rubric_ok else "badge-danger"}">{"RUBRIC VERIFIED" if rubric_ok else "RUBRIC INVALID"}</span></td>
        <td class="num"><strong>{rubric_max_sum}</strong></td>
        <td class="num"><strong>{rubric_earned_sum}</strong></td>
        <td class="num"><strong>{f"-{rubric_max_sum - rubric_earned_sum}" if rubric_max_sum > rubric_earned_sum else "0"}</strong></td>
        <td class="muted">Grade {_esc(grade)} · Scale: A (90+), B (80-89), C (70-79), D (60-69), F (&lt;60)</td>
      </tr></tfoot>
    </table></div>
  </section>

  <footer class="merkle">
    <div class="row-head">
      <strong>Merkle-of-Merkles Cryptographic Provenance Chain (RFC-6962 SHA-256)</strong>
      <span class="badge badge-ok">0x00 Leaf / 0x01 Node · Depth {int(merkle_chain.get("tree_depth", 3) or 3)}</span>
      <span class="badge badge-info">{int(merkle_chain.get("native_root_count", 0) or 0)} Native + {int(merkle_chain.get("derived_root_count", 0) or 0)} Canonical Roots</span>
    </div>
    <div class="muted">Master <code>board_pack_merkle_root</code></div>
    <div class="hash-val">{_esc(master_root or "—")}</div>
    <div class="tbl-wrap"><table class="tbl">
      <thead><tr><th>Pillar</th><th>Root Provenance</th><th>Child Cryptographic Root (64-Hex)</th><th>Master Leaf &amp; Proof</th></tr></thead>
      <tbody>{"".join(merkle_rows)}</tbody>
    </table></div>
  </footer>
</div>
</body>
</html>
"""


# ---------------------------------------------------------------------------
# Pipe-Safe GitHub-Flavored Markdown Executive Board Packet Renderer
# ---------------------------------------------------------------------------


def format_board_pack_markdown(result: dict[str, Any]) -> str:
    """Render a pipe-safe GitHub-flavored Markdown Board Pack summary without mutating `result`."""
    rep = _as_dict(result)
    company = _md_escape(rep.get("company_name") or _DEFAULT_COMPANY_NAME)
    quarter = _md_escape(rep.get("quarter") or _DEFAULT_QUARTER)
    prepared_for = _md_escape(rep.get("prepared_for") or _DEFAULT_PREPARED_FOR)
    schema = _md_escape(rep.get("schema_version") or SCHEMA_VERSION)
    status = _md_escape(rep.get("status") or "")
    score = int(rep.get("governance_score", 0) or 0)
    grade = _md_escape(rep.get("governance_grade") or _grade_for_score(score))
    pillars = [p for p in (rep.get("pillars") or []) if isinstance(p, dict)]
    resolutions = [r for r in (rep.get("board_resolutions") or []) if isinstance(r, dict)]
    kpis = _as_dict(rep.get("executive_kpis"))
    merkle_chain = _as_dict(rep.get("merkle_chain"))
    commitments = [c for c in (merkle_chain.get("pillar_commitments") or []) if isinstance(c, dict)]
    master_root = _md_escape(rep.get("board_pack_merkle_root") or "")

    lines: list[str] = [
        f"## Omni-One Executive Board Pack: {company} ({quarter}) — Grade `{grade}` (`{score}/100`)",
        "",
        f"> **{_clean_single_line(rep.get('summary') or '')}**",
        "",
        (
            f"- **Prepared For**: {prepared_for} | **Status**: `{status}` | **Schema**: `{schema}` | "
            f"**All 8 Sub-Engines Verified**: `{bool(rep.get('all_subengines_verified'))}` | "
            f"**Merkle Chain Verified**: `{bool(rep.get('merkle_chain_verified'))}`"
        ),
        "",
        "### Executive KPI Snapshot",
        "",
        "| Metric | Value |",
        "| --- | ---: |",
        f"| GAAP Net Revenue / EBITDA | {_fmt_usd(_int_cents(kpis, 'gaap_net_revenue_cents', 'gaap_net_revenue_usd'))} / {_fmt_usd(_int_cents(kpis, 'gaap_ebitda_cents', 'gaap_ebitda_usd'))} |",
        f"| Consolidated Revenue / Total Assets | {_fmt_usd(_int_cents(kpis, 'consolidated_revenue_cents', 'consolidated_revenue_usd'))} / {_fmt_usd(_int_cents(kpis, 'consolidated_total_assets_cents', 'consolidated_total_assets_usd'))} |",
        f"| Subscription ARR / NRR | {_fmt_usd(_int_cents(kpis, 'arr_cents', 'arr_usd'))} / {_fmt_pct(kpis.get('nrr_pct'))} |",
        f"| Cash Runway Trough (Day {int(kpis.get('runway_trough_day', 1) or 1)}) | {_fmt_usd(_int_cents(kpis, 'runway_trough_balance_cents', 'runway_trough_balance_usd'))} (`{_md_escape(kpis.get('runway_status'))}`) |",
        f"| Post-Money Valuation / Founder Post-Round | {_fmt_usd(_int_cents(kpis, 'post_money_valuation_cents', 'post_money_valuation_usd'))} / {_fmt_pct(kpis.get('founder_post_round_ownership_pct'))} |",
        f"| Total Credit Debt / DSCR | {_fmt_usd(_int_cents(kpis, 'total_debt_cents', 'total_debt_usd'))} / {_fmt_ratio(kpis.get('dscr'))} |",
        f"| Corporate Treasury Cash / Pre-Sweep Uninsured | {_fmt_usd(_int_cents(kpis, 'treasury_total_cash_cents', 'treasury_total_cash_usd'))} / {_fmt_usd(_int_cents(kpis, 'pre_sweep_uninsured_cents', 'pre_sweep_uninsured_usd'))} |",
        f"| ASC 606 Ending Deferred Revenue | {_fmt_usd(_int_cents(kpis, 'deferred_revenue_ending_cents', 'deferred_revenue_ending_usd'))} (B2B {_fmt_ratio(kpis.get('book_to_bill_ratio'))}) |",
        "",
        "### 8-Pillar Governance Scorecard & Audit Verification",
        "",
        "| Pillar | Status | Verified | Score | Alerts | Child Root |",
        "| --- | --- | --- | ---: | ---: | --- |",
    ]
    total_earned = 0
    total_max = 0
    total_alerts = 0
    for p in pillars:
        ep = int(p.get("earned_points", 0) or 0)
        mp = int(p.get("max_points", 0) or 0)
        ac = int(p.get("alert_count", 0) or 0)
        total_earned += ep
        total_max += mp
        total_alerts += ac
        lines.append(
            f"| **{_md_escape(p.get('pillar_name'))}** (`{_md_escape(p.get('pillar_id'))}`) "
            f"| `{_md_escape(p.get('status'))}` "
            f"| `{'PASS' if p.get('verified') else 'FAIL'}` "
            f"| {ep}/{mp} "
            f"| {ac} "
            f"| `{_md_escape(str(p.get('merkle_root') or '')[:16])}` |"
        )
    lines.append(
        f"| **TOTAL BOARD READINESS** | **`{status}`** | **`{bool(rep.get('all_subengines_verified'))}`** "
        f"| **{total_earned}/{total_max}** | **{total_alerts}** | Grade **`{grade}`** |"
    )

    lines.extend(["", "### Prioritized Dollar-Quantified Board Resolutions", ""])
    if resolutions:
        lines.extend(
            [
                "| Rank | Severity | Resolution ID | Pillar | Quantified Impact | Motion |",
                "| ---: | --- | --- | --- | ---: | --- |",
            ]
        )
        for idx, res_item in enumerate(resolutions, 1):
            imp_c = _int_cents(res_item, "impact_usd_cents", "impact_usd")
            lines.append(
                f"| {int(res_item.get('rank', idx) or idx)} "
                f"| `{_md_escape(res_item.get('severity'))}` "
                f"| `{_md_escape(res_item.get('resolution_id'))}` "
                f"| `{_md_escape(res_item.get('pillar_id'))}` "
                f"| **{_fmt_usd(imp_c)}** "
                f"| **{_md_escape(res_item.get('title'))}** — {_md_escape(res_item.get('recommended_motion'))} |"
            )
    else:
        lines.append("_No open Board governance resolutions — all 8 pillars operating within board policy._")

    lines.extend(
        [
            "",
            "### Merkle-of-Merkles Provenance Chain (RFC-6962 SHA-256)",
            "",
            f"- **`board_pack_merkle_root`**: `{master_root}`",
            f"- **Leaves**: `{len(commitments)}` | **Tree Depth**: `{int(merkle_chain.get('tree_depth', 3) or 3)}` | **Verified**: `{bool(rep.get('merkle_chain_verified'))}`",
            "",
            "| Pillar | Provenance Source | Child Root (64-Hex) | Leaf Hash |",
            "| --- | --- | --- | --- |",
        ]
    )
    for comm in commitments:
        lines.append(
            f"| `{_md_escape(comm.get('pillar_id'))}` "
            f"| `{_md_escape(comm.get('merkle_root_source'))}` "
            f"| `{_md_escape(comm.get('child_merkle_root'))}` "
            f"| `{_md_escape(str(comm.get('leaf_hash') or '')[:16])}` |"
        )

    return "\n".join(lines).rstrip() + "\n"


# ---------------------------------------------------------------------------
# Public Entrypoint: generate_board_pack
# ---------------------------------------------------------------------------


def generate_board_pack(
    board_payload: dict[str, Any] | None = None,
    *,
    demo: bool = False,
    company_name: str = _DEFAULT_COMPANY_NAME,
    quarter: str = _DEFAULT_QUARTER,
    prepared_for: str = _DEFAULT_PREPARED_FOR,
    include_html: bool = True,
) -> dict[str, Any]:
    """Orchestrate all 8 canonical institutional engines into a cryptographically sealed Board Pack.

    Pure sidecar: immediately deep-copies `board_payload` and NEVER mutates caller inputs.
    Executes all 8 deterministic Omni-One engines live, validates every pillar's exact-cent
    conservation/tie-out booleans, builds an RFC-6962 Merkle-of-Merkles provenance chain
    (`board_pack_merkle_root`), computes a 100-point weighted Board Readiness Score & Grade,
    ranks dollar-quantified Board Resolutions, and optionally renders a Zero-CDN Strict-CSP
    printable HTML executive packet.
    """
    _parse_strict_bool(demo, "demo")
    _parse_strict_bool(include_html, "include_html")
    clean_company_arg = _parse_non_empty_str(company_name, "company_name")
    clean_quarter_arg = _parse_non_empty_str(quarter, "quarter")
    clean_prepared_arg = _parse_non_empty_str(prepared_for, "prepared_for")

    if board_payload is None:
        if demo:
            working = copy.deepcopy(demo_board_pack_payload())
        else:
            raise ValueError("board_payload is required when demo=False")
    else:
        if not isinstance(board_payload, dict):
            raise ValueError(
                f"board_payload must be a dict or None, got {type(board_payload).__name__}"
            )
        working = copy.deepcopy(board_payload)

    # Resolve top-level metadata (explicit non-default kwargs override payload metadata)
    raw_company = (
        clean_company_arg
        if clean_company_arg != _DEFAULT_COMPANY_NAME
        else (working.get("company_name") if working.get("company_name") is not None else clean_company_arg)
    )
    resolved_company = _parse_non_empty_str(raw_company, "company_name")

    raw_quarter = (
        clean_quarter_arg
        if clean_quarter_arg != _DEFAULT_QUARTER
        else (working.get("quarter") if working.get("quarter") is not None else clean_quarter_arg)
    )
    resolved_quarter = _parse_non_empty_str(raw_quarter, "quarter")

    raw_prepared = (
        clean_prepared_arg
        if clean_prepared_arg != _DEFAULT_PREPARED_FOR
        else (working.get("prepared_for") if working.get("prepared_for") is not None else clean_prepared_arg)
    )
    resolved_prepared_for = _parse_non_empty_str(raw_prepared, "prepared_for")

    # Validate engine_inputs map
    raw_engine_inputs = working.get("engine_inputs")
    if raw_engine_inputs is None:
        engine_inputs: dict[str, Any] = {}
    elif isinstance(raw_engine_inputs, dict):
        unknown_engines = sorted(set(raw_engine_inputs.keys()) - set(PILLAR_ENGINE_IDS))
        if unknown_engines:
            raise ValueError(
                f"board_payload.engine_inputs contains unsupported engine(s): {', '.join(unknown_engines)}"
            )
        engine_inputs = raw_engine_inputs
    else:
        raise ValueError(
            f"board_payload.engine_inputs must be a dict, got {type(raw_engine_inputs).__name__}"
        )

    # Execute all 8 institutional engines live
    fs_res, fs_custom = _run_financial_statements(
        engine_inputs.get("financial_statements"), company_name=resolved_company
    )
    sub_res, sub_custom = _run_subscription_metrics(
        engine_inputs.get("subscription_metrics"), company_name=resolved_company
    )
    rw_res, rw_custom = _run_cash_runway(
        engine_inputs.get("cash_runway"), company_name=resolved_company
    )
    ct_res, ct_custom = _run_cap_table(
        engine_inputs.get("cap_table"), company_name=resolved_company
    )
    dc_res, dc_custom = _run_debt_covenants(
        engine_inputs.get("debt_covenants"),
        company_name=resolved_company,
        quarter=resolved_quarter,
    )
    ts_res, ts_custom = _run_treasury_sweep(
        engine_inputs.get("treasury_sweep"), company_name=resolved_company
    )
    rr_res, rr_custom = _run_rev_rec(
        engine_inputs.get("rev_rec"), company_name=resolved_company
    )
    ic_res, ic_custom = _run_intercompany(
        engine_inputs.get("intercompany_consolidation"),
        company_name=resolved_company,
        quarter=resolved_quarter,
    )

    # Evaluate each pillar, rubric breakdown & dollar-quantified board resolutions
    evaluated = [
        _evaluate_financial_statements(fs_res, used_override=fs_custom),
        _evaluate_subscription_metrics(sub_res, used_override=sub_custom),
        _evaluate_cash_runway(rw_res, used_override=rw_custom),
        _evaluate_cap_table(ct_res, used_override=ct_custom),
        _evaluate_debt_covenants(dc_res, used_override=dc_custom),
        _evaluate_treasury_sweep(ts_res, used_override=ts_custom),
        _evaluate_rev_rec(rr_res, used_override=rr_custom),
        _evaluate_intercompany(ic_res, used_override=ic_custom),
    ]

    pillars: list[dict[str, Any]] = []
    governance_rubric: list[dict[str, Any]] = []
    raw_resolutions: list[dict[str, Any]] = []
    for p_doc, r_doc, p_resolutions in evaluated:
        pillars.append(p_doc)
        governance_rubric.append(r_doc)
        raw_resolutions.extend(p_resolutions)

    # Deterministic resolution ranking by (severity_rank, -impact_usd_cents, resolution_id)
    raw_resolutions.sort(
        key=lambda item: (
            int(item["severity_rank"]),
            -int(item["impact_usd_cents"]),
            str(item["resolution_id"]),
        )
    )
    board_resolutions: list[dict[str, Any]] = [
        {"rank": idx, **item} for idx, item in enumerate(raw_resolutions, 1)
    ]

    # 100-Point Governance Score & Rubric Verification
    max_sum = sum(int(r["max_points"]) for r in governance_rubric)
    governance_score = sum(int(r["earned_points"]) for r in governance_rubric)
    governance_grade = _grade_for_score(governance_score)
    rubric_breakdowns_ok = all(
        0 <= int(r["earned_points"]) <= int(r["max_points"])
        and sum(int(b["max"]) for b in r["breakdown"]) == int(r["max_points"])
        and sum(int(b["earned"]) for b in r["breakdown"]) == int(r["earned_points"])
        for r in governance_rubric
    )
    governance_score_valid = bool(
        max_sum == 100
        and 0 <= governance_score <= 100
        and sum(int(p["earned_points"]) for p in pillars) == governance_score
        and rubric_breakdowns_ok
        and governance_grade in GOVERNANCE_GRADES
    )

    all_subengines_verified = len(pillars) == len(PILLAR_ENGINE_IDS) and all(
        bool(p["verified"]) for p in pillars
    )

    # Determine Executive Governance Status
    crit_res_count = sum(1 for r in board_resolutions if r["severity"] == "CRITICAL")
    high_res_count = sum(1 for r in board_resolutions if r["severity"] == "HIGH")
    med_res_count = sum(1 for r in board_resolutions if r["severity"] == "MEDIUM")
    if not all_subengines_verified or crit_res_count > 0 or governance_score < 60:
        status = "CRITICAL_GOVERNANCE_ALERT"
    elif high_res_count > 0 or med_res_count > 0 or governance_score < 85:
        status = "ACTION_ITEMS_REQUIRED"
    else:
        status = "BOARD_READY"

    # Seal RFC-6962 Merkle-of-Merkles Provenance Chain
    merkle_chain, board_pack_merkle_root, merkle_chain_verified = _build_merkle_of_merkles(
        company_name=resolved_company,
        quarter=resolved_quarter,
        pillars=pillars,
    )

    # Aggregate Executive KPIs across all 8 pillars
    p_by_id = {p["pillar_id"]: p["kpis"] for p in pillars}
    fs_k = p_by_id["financial_statements"]
    sub_k = p_by_id["subscription_metrics"]
    rw_k = p_by_id["cash_runway"]
    ct_k = p_by_id["cap_table"]
    dc_k = p_by_id["debt_covenants"]
    ts_k = p_by_id["treasury_sweep"]
    rr_k = p_by_id["rev_rec"]
    ic_k = p_by_id["intercompany_consolidation"]

    total_alerts_count = sum(int(p["alert_count"]) for p in pillars)
    total_res_exposure_c = sum(int(r["impact_usd_cents"]) for r in board_resolutions)

    executive_kpis: dict[str, Any] = {
        "gaap_net_revenue_cents": fs_k["net_revenue_cents"],
        "gaap_net_revenue_usd": fs_k["net_revenue_usd"],
        "gaap_gross_margin_pct": fs_k["gross_margin_pct"],
        "gaap_ebitda_cents": fs_k["ebitda_cents"],
        "gaap_ebitda_usd": fs_k["ebitda_usd"],
        "gaap_net_income_cents": fs_k["net_income_cents"],
        "gaap_net_income_usd": fs_k["net_income_usd"],
        "gaap_free_cash_flow_cents": fs_k["free_cash_flow_cents"],
        "gaap_free_cash_flow_usd": fs_k["free_cash_flow_usd"],
        "gaap_ending_cash_cents": fs_k["ending_cash_cents"],
        "gaap_ending_cash_usd": fs_k["ending_cash_usd"],
        "mrr_cents": sub_k["ending_mrr_cents"],
        "mrr_usd": sub_k["ending_mrr_usd"],
        "arr_cents": sub_k["arr_cents"],
        "arr_usd": sub_k["arr_usd"],
        "nrr_pct": sub_k["nrr_pct"],
        "grr_pct": sub_k["grr_pct"],
        "dunning_at_risk_arr_cents": sub_k["dunning_at_risk_arr_cents"],
        "dunning_at_risk_arr_usd": sub_k["dunning_at_risk_arr_usd"],
        "runway_trough_balance_cents": rw_k["trough_balance_cents"],
        "runway_trough_balance_usd": rw_k["trough_balance_usd"],
        "runway_trough_day": rw_k["trough_day"],
        "runway_status": pillars[2]["status"],
        "post_money_valuation_cents": ct_k["post_money_valuation_cents"],
        "post_money_valuation_usd": ct_k["post_money_valuation_usd"],
        "founder_post_round_ownership_pct": ct_k["founder_post_pct"],
        "liquidation_preference_stack_cents": ct_k["total_liquidation_preference_cents"],
        "liquidation_preference_stack_usd": ct_k["total_liquidation_preference_usd"],
        "total_debt_cents": dc_k["total_debt_cents"],
        "total_debt_usd": dc_k["total_debt_usd"],
        "dscr": dc_k["dscr"],
        "fccr": dc_k["fccr"],
        "leverage_ratio": dc_k["leverage_ratio"],
        "covenant_breach_count": dc_k["covenant_breach_count"],
        "treasury_total_cash_cents": ts_k["total_cash_cents"],
        "treasury_total_cash_usd": ts_k["total_cash_usd"],
        "pre_sweep_uninsured_cents": ts_k["pre_sweep_uninsured_cents"],
        "pre_sweep_uninsured_usd": ts_k["pre_sweep_uninsured_usd"],
        "post_sweep_uninsured_cents": ts_k["post_sweep_uninsured_cents"],
        "post_sweep_uninsured_usd": ts_k["post_sweep_uninsured_usd"],
        "treasury_yield_pickup_gross_cents": ts_k["incremental_gross_yield_cents"],
        "treasury_yield_pickup_gross_usd": ts_k["incremental_gross_yield_usd"],
        "treasury_yield_pickup_after_tax_cents": ts_k["incremental_after_tax_yield_cents"],
        "treasury_yield_pickup_after_tax_usd": ts_k["incremental_after_tax_yield_usd"],
        "deferred_revenue_ending_cents": rr_k["ending_deferred_cents"],
        "deferred_revenue_ending_usd": rr_k["ending_deferred_usd"],
        "period_recognized_revenue_cents": rr_k["period_recognized_cents"],
        "period_recognized_revenue_usd": rr_k["period_recognized_usd"],
        "book_to_bill_ratio": rr_k["book_to_bill_ratio"],
        "consolidated_revenue_cents": ic_k["consolidated_revenue_cents"],
        "consolidated_revenue_usd": ic_k["consolidated_revenue_usd"],
        "consolidated_net_income_cents": ic_k["consolidated_net_income_cents"],
        "consolidated_net_income_usd": ic_k["consolidated_net_income_usd"],
        "consolidated_total_assets_cents": ic_k["consolidated_total_assets_cents"],
        "consolidated_total_assets_usd": ic_k["consolidated_total_assets_usd"],
        "intercompany_eliminations_cents": ic_k["total_eliminations_cents"],
        "intercompany_eliminations_usd": ic_k["total_eliminations_usd"],
        "intercompany_mismatch_cents": ic_k["total_mismatch_cents"],
        "intercompany_mismatch_usd": ic_k["total_mismatch_usd"],
        "total_alerts_count": total_alerts_count,
        "resolution_count": len(board_resolutions),
        "critical_resolution_count": crit_res_count,
        "high_resolution_count": high_res_count,
        "total_resolution_exposure_cents": total_res_exposure_c,
        "total_resolution_exposure_usd": _cents_to_usd(total_res_exposure_c),
    }

    summary = (
        f"{resolved_company} ({resolved_quarter}) [{status}]: Board Readiness Grade {governance_grade} "
        f"({governance_score}/100) | 8/8 Pillars Sealed (root {board_pack_merkle_root[:12]}) | "
        f"{len(board_resolutions)} Resolution(s) ({crit_res_count} CRITICAL, {high_res_count} HIGH) | "
        f"GAAP Net Rev {_fmt_usd(fs_k['net_revenue_cents'])} | Treasury Cash {_fmt_usd(ts_k['total_cash_cents'])} | "
        f"Total Debt {_fmt_usd(dc_k['total_debt_cents'])}"
    )

    generated_at = datetime.now(timezone.utc).isoformat()
    result: dict[str, Any] = {
        "schema_version": SCHEMA_VERSION,
        "company_name": resolved_company,
        "quarter": resolved_quarter,
        "prepared_for": resolved_prepared_for,
        "generated_at": generated_at,
        "status": status,
        "governance_score": governance_score,
        "governance_grade": governance_grade,
        "summary": summary,
        "summary_text": summary,
        "pillar_count": len(pillars),
        "pillars": pillars,
        "governance_rubric": governance_rubric,
        "board_resolutions": board_resolutions,
        "executive_kpis": executive_kpis,
        "merkle_chain": merkle_chain,
        "board_pack_merkle_root": board_pack_merkle_root,
        "all_subengines_verified": all_subengines_verified,
        "merkle_chain_verified": merkle_chain_verified,
        "governance_score_valid": governance_score_valid,
        "strict_csp_html_verified": False,
        "rendered_markdown": "",
        "rendered_html": "",
        "deterministic": True,
        "offline": True,
        "free": True,
    }

    result["rendered_markdown"] = format_board_pack_markdown(result)
    if include_html:
        rendered_html = render_board_pack_html(result)
        result["rendered_html"] = rendered_html
        result["strict_csp_html_verified"] = _verify_strict_csp_html(
            rendered_html,
            expected_merkle_root=board_pack_merkle_root,
        )

    return result


__all__ = [
    "SCHEMA_VERSION",
    "BOARD_PACK_SCHEMA_VERSION",
    "BOARD_PACK_HTML_CSP",
    "PILLAR_ENGINE_IDS",
    "PILLAR_WEIGHTS",
    "BOARD_PACK_STATUSES",
    "GOVERNANCE_GRADES",
    "RESOLUTION_SEVERITIES",
    "demo_board_pack_payload",
    "generate_board_pack",
    "verify_board_pack_merkle_chain",
    "format_board_pack_markdown",
    "render_board_pack_html",
]
