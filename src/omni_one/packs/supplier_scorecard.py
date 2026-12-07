"""
Supplier Performance Scorecard (OTIF, Fill Rate, Defects) & Unit Cost-Creep Auditor (`supplier-1.0`).
=====================================================================================================
Pure deterministic, stdlib-only, offline, $0, exact-`Decimal` integer-cent supplier
scorecard and procurement cost-creep auditor for DTC, wholesale, and multi-channel
retail brands.

Computes exact `decimal.Decimal` integer-cent (`ROUND_HALF_UP`) procurement accounting
and a deterministic 100-point weighted supplier scorecard:
  1. Per-PO exact integer-cent & SLA accounting:
       contract_total_cents = received_qty * contract_unit_cost_cents
       actual_total_cents   = received_qty * actual_unit_cost_cents
       cost_creep_cents     = actual_total_cents - contract_total_cents
       overcharge_cents     = max(0, cost_creep_cents)
       savings_cents        = max(0, -cost_creep_cents)
       defect_loss_cents    = defect_qty * actual_unit_cost_cents
       on_time              = actual_lead_days <= promised_lead_days
       in_full              = received_qty >= ordered_qty
       otif                 = on_time and in_full
  2. Per-supplier 100-point weighted scorecard (`SCORE_WEIGHTS` sum == 100):
       - otif_pts            (0..35): round((otif_pct / 100) * 35)
       - fill_rate_pts       (0..20): round((min(100, fill_rate_pct) / 100) * 20)
       - quality_pts         (0..25): max(0, round(25 * (1 - defect_rate_pct / 10)))
       - cost_discipline_pts (0..20): max(0, round(20 * (1 - max(0, cost_creep_bps) / 1000)))
     Grades: A (>=90), B (>=80), C (>=70), D (>=60), F (<60).
     Verdicts: DUAL_SOURCE_URGENT | NEGOTIATE_REBATE | AUDIT_QUALITY | PREFERRED_PARTNER | MONITOR.
  3. Exact mathematical conservation asserted before return:
       - sum(s["total_contract_spend_cents"]) == total_contract_spend_cents
       - sum(s["total_actual_spend_cents"])   == total_actual_spend_cents
       - sum(s["net_cost_creep_cents"])       == total_net_cost_creep_cents
                                              == total_actual_spend_cents - total_contract_spend_cents
       - sum(s["total_overcharge_cents"])     == total_overcharge_cents
       - sum(s["total_defect_loss_cents"])    == total_defect_loss_cents
       - total_recoverable_cents              == total_overcharge_cents + total_defect_loss_cents
       - sum(component_pts.values())          == score (0..100) for every supplier
       (`creep_conservation_verified: True` at 0c drift & `score_conservation_verified: True`)
  4. Prioritized `action_queue` sorted by descending `recoverable_cents` (`overcharge + defect_loss`)
     then ascending `score`, carrying verbatim `[po:...]` citations.
  5. Crisp monospace terminal and GitHub-flavored Markdown renderers.

Design guarantees:
- 100% exact `decimal.Decimal` integer-cent math (`ROUND_HALF_UP`): zero float drift.
- Pure sidecar: NEVER mutates caller `pos` lists, wrapper dicts, PO row dicts, or
  rendered `report` dicts.
- Strict input validation: rejects `NaN`, `Inf`, `bool`, negative quantities/costs/lead times,
  `ordered_qty <= 0`, `defect_qty > received_qty`, out-of-range thresholds, and malformed types.
- Zero third-party dependencies (Python stdlib only), zero LLM arithmetic, offline, $0,
  Python 3.10-3.12 compatible.
"""
from __future__ import annotations

import math
import random
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation
from typing import Any

SUPPLIER_SCHEMA_VERSION = "supplier-1.0"

SCORE_WEIGHTS: dict[str, int] = {
    "otif": 35,
    "fill_rate": 20,
    "quality": 25,
    "cost_discipline": 20,
}

SUPPLIER_GRADES: tuple[str, ...] = ("A", "B", "C", "D", "F")

SUPPLIER_VERDICTS: tuple[str, ...] = (
    "DUAL_SOURCE_URGENT",
    "NEGOTIATE_REBATE",
    "AUDIT_QUALITY",
    "MONITOR",
    "PREFERRED_PARTNER",
)

SUPPLIER_AUDIT_STATUSES: tuple[str, ...] = (
    "NO_DATA",
    "SUPPLY_RISK_ALERT",
    "COST_CREEP_ALERT",
    "HEALTHY",
)

_ZERO = Decimal(0)
_ONE = Decimal(1)
_TEN = Decimal(10)
_CENT = Decimal("0.01")
_TENTH = Decimal("0.1")
_HUNDRED = Decimal(100)
_THOUSAND = Decimal(1000)
_TEN_THOUSAND = Decimal(10000)


# ---------------------------------------------------------------------------
# Exact Decimal, Validation & Formatting Helpers
# ---------------------------------------------------------------------------


def _as_dict(value: Any) -> dict[str, Any]:
    return value if isinstance(value, dict) else {}


def _int_field(mapping: dict[str, Any], key: str, default: int = 0) -> int:
    raw = mapping.get(key)
    if raw is None or isinstance(raw, bool):
        return default
    try:
        return int(raw)
    except (TypeError, ValueError):
        return default


def _clean_single_line(text: Any) -> str:
    return " ".join(str(text or "").replace("\r", " ").replace("\n", " ").split())


def _md_escape(text: Any) -> str:
    return _clean_single_line(text).replace("|", "\\|")


def _parse_strict_decimal(value: Any, name: str) -> Decimal:
    """Strictly parse a required numeric scalar into a finite `Decimal`, rejecting bool/NaN/Inf."""
    if value is None or isinstance(value, bool):
        raise ValueError(f"{name} must be a finite number, got {value!r}")
    if isinstance(value, Decimal):
        dec = value
    elif isinstance(value, int):
        dec = Decimal(value)
    elif isinstance(value, float):
        if not math.isfinite(value):
            raise ValueError(f"{name} must be finite, got {value!r}")
        dec = Decimal(str(value))
    elif isinstance(value, str):
        raw = value.strip().replace(",", "")
        if not raw:
            raise ValueError(f"{name} must be a finite number, got {value!r}")
        try:
            dec = Decimal(raw)
        except (InvalidOperation, ValueError) as exc:
            raise ValueError(f"{name} must be a finite number, got {value!r}") from exc
    else:
        raise ValueError(f"{name} must be a finite number, got {value!r}")

    if not dec.is_finite():
        raise ValueError(f"{name} must be finite, got {value!r}")
    return dec


def _to_decimal_safe(value: Any, default: Decimal = _ZERO) -> Decimal:
    """Lenient finite `Decimal` parser used exclusively by renderers."""
    try:
        return _parse_strict_decimal(value, "value")
    except ValueError:
        return default


def _parse_nonneg_decimal(value: Any, name: str) -> Decimal:
    dec = _parse_strict_decimal(value, name)
    if dec < _ZERO:
        raise ValueError(f"{name} must be >= 0, got {value!r}")
    return dec


def _parse_nonneg_int(value: Any, name: str) -> int:
    dec = _parse_nonneg_decimal(value, name)
    if dec != dec.to_integral_value():
        raise ValueError(f"{name} must be a non-negative integer, got {value!r}")
    return int(dec)


def _parse_strict_nonneg_int(value: Any, name: str) -> int:
    """Strictly parse a Python `int >= 0`, rejecting bools, floats, and strings."""
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise ValueError(f"{name} must be an integer >= 0, got {value!r}")
    return value


def _quantize_cent(value: Decimal) -> Decimal:
    q = value.quantize(_CENT, rounding=ROUND_HALF_UP)
    return _ZERO if q == _ZERO else q


def _to_cents(value: Decimal) -> int:
    return int(_quantize_cent(value) * _HUNDRED)


def _round_int(value: Decimal) -> int:
    return int(value.quantize(_ONE, rounding=ROUND_HALF_UP))


def _cents_to_usd(cents: int) -> float:
    if cents == 0:
        return 0.0
    return float(Decimal(cents) / _HUNDRED)


def _dec_to_float(value: Decimal, quant: Decimal = _CENT) -> float:
    q = value.quantize(quant, rounding=ROUND_HALF_UP)
    return 0.0 if q == _ZERO else float(q)


def _fmt_usd(value: Decimal | float | int, *, signed: bool = False) -> str:
    cents = _to_cents(_to_decimal_safe(value))
    abs_val = abs(Decimal(cents)) / _HUNDRED
    if signed:
        prefix = "+" if cents >= 0 else "-"
        return f"{prefix}${abs_val:,.2f}"
    prefix = "-" if cents < 0 else ""
    return f"{prefix}${abs_val:,.2f}"


def _fmt_pct(value: Decimal | float | int, *, signed: bool = False, decimals: int = 1) -> str:
    quant = _CENT if decimals == 2 else (_ONE if decimals == 0 else _TENTH)
    dec = _to_decimal_safe(value).quantize(quant, rounding=ROUND_HALF_UP)
    if dec == _ZERO:
        dec = (
            Decimal("0.00")
            if decimals == 2
            else (Decimal("0") if decimals == 0 else Decimal("0.0"))
        )
    fmt = f"{{:.{decimals}f}}%"
    if signed:
        prefix = "+" if dec >= _ZERO else "-"
        return f"{prefix}{fmt.format(abs(dec))}"
    return fmt.format(dec)


def _fmt_bps(bps: int) -> str:
    if bps > 0:
        return f"+{bps}bps"
    if bps < 0:
        return f"{bps}bps"
    return "0bps"


def _dedupe_preserve_order(items: list[str]) -> list[str]:
    out: list[str] = []
    seen: set[str] = set()
    for item in items:
        if item and item not in seen:
            seen.add(item)
            out.append(item)
    return out


def _compute_creep_bps(net_creep_cents: int, contract_spend_cents: int) -> int:
    """Compute exact integer basis points of cost creep using `ROUND_HALF_UP`."""
    if contract_spend_cents > 0:
        return _round_int((Decimal(net_creep_cents) * _TEN_THOUSAND) / Decimal(contract_spend_cents))
    if net_creep_cents > 0:
        return 10000
    return 0


def _compute_creep_pct_exact(net_creep_cents: int, contract_spend_cents: int) -> Decimal:
    if contract_spend_cents > 0:
        return (Decimal(net_creep_cents) * _HUNDRED) / Decimal(contract_spend_cents)
    if net_creep_cents > 0:
        return _HUNDRED
    return _ZERO


def _grade_from_score(score: int) -> str:
    if score >= 90:
        return "A"
    if score >= 80:
        return "B"
    if score >= 70:
        return "C"
    if score >= 60:
        return "D"
    return "F"


def _extract_pos_container(
    pos: list[dict[str, Any]] | tuple[dict[str, Any], ...] | dict[str, Any],
) -> tuple[str, list[Any]]:
    """Extract `(inferred_shop, raw_pos_list)` without mutating caller inputs."""
    if isinstance(pos, dict):
        inferred_shop = _clean_single_line(pos.get("shop") or "")
        raw_obj: Any = None
        source_key = "pos"
        if "pos" in pos and pos.get("pos") is not None:
            raw_obj = pos.get("pos")
            source_key = "pos"
        elif "purchase_orders" in pos and pos.get("purchase_orders") is not None:
            raw_obj = pos.get("purchase_orders")
            source_key = "purchase_orders"

        if raw_obj is None:
            return inferred_shop, []
        if isinstance(raw_obj, (list, tuple)):
            return inferred_shop, list(raw_obj)
        raise ValueError(
            f"pos['{source_key}'] must be a list of dicts, got {type(raw_obj).__name__}"
        )

    if isinstance(pos, (list, tuple)):
        rows = list(pos)
        inferred_shop = (
            _clean_single_line(rows[0].get("shop") or "")
            if rows and isinstance(rows[0], dict)
            else ""
        )
        return inferred_shop, rows

    raise ValueError(
        "pos must be a list of PO dicts or a wrapper dict with 'pos'/'purchase_orders', "
        f"got {type(pos).__name__}"
    )


def _score_supplier_components(
    *,
    otif_pct_exact: Decimal,
    fill_rate_pct_exact: Decimal,
    defect_rate_pct_exact: Decimal,
    cost_creep_bps: int,
) -> tuple[dict[str, int], int]:
    """Compute exact 100-point weighted component scores and total score."""
    w_otif = SCORE_WEIGHTS["otif"]
    w_fill = SCORE_WEIGHTS["fill_rate"]
    w_qual = SCORE_WEIGHTS["quality"]
    w_cost = SCORE_WEIGHTS["cost_discipline"]

    otif_pts = max(
        0,
        min(w_otif, _round_int((otif_pct_exact / _HUNDRED) * Decimal(w_otif))),
    )
    capped_fill = min(_HUNDRED, max(_ZERO, fill_rate_pct_exact))
    fill_rate_pts = max(
        0,
        min(w_fill, _round_int((capped_fill / _HUNDRED) * Decimal(w_fill))),
    )
    quality_raw = Decimal(w_qual) * (_ONE - (defect_rate_pct_exact / _TEN))
    quality_pts = max(0, min(w_qual, _round_int(quality_raw)))

    positive_creep_bps = max(0, cost_creep_bps)
    cost_raw = Decimal(w_cost) * (_ONE - (Decimal(positive_creep_bps) / _THOUSAND))
    cost_discipline_pts = max(0, min(w_cost, _round_int(cost_raw)))

    component_pts: dict[str, int] = {
        "otif": otif_pts,
        "fill_rate": fill_rate_pts,
        "quality": quality_pts,
        "cost_discipline": cost_discipline_pts,
    }
    score = otif_pts + fill_rate_pts + quality_pts + cost_discipline_pts
    return component_pts, score


# ---------------------------------------------------------------------------
# Deterministic Golden Demo Purchase-Order Dataset
# ---------------------------------------------------------------------------


def make_demo_supplier_pos(
    seed: int = 42,
    shop: str = "our shop",
) -> list[dict[str, Any]]:
    """Build a deterministic 14-PO dataset across 4 suppliers covering all 4 operational regimes.

    Suppliers:
      - `SUP-PACIFIC-TEXTILES` (`Pacific Textiles Co.`):
          100% OTIF, 100% fill, <0.5% defects, 0% cost creep -> Grade A, `PREFERRED_PARTNER`
      - `SUP-APEX-CERAMICS` (`Apex Ceramics Ltd.`):
          100% OTIF, <0.5% defects, silent +7% to +10% unit cost creep -> `NEGOTIATE_REBATE`
      - `SUP-VALLEY-PACK` (`Valley Packaging Inc.`):
          +6d to +11d late deliveries and short shipments -> `DUAL_SOURCE_URGENT`
      - `SUP-NOVA-ROAST` (`Nova Specialty Roasters`):
          100% OTIF, contract price held, 5.5% to 7.8% defect rate -> `AUDIT_QUALITY`
    """
    resolved_shop = _clean_single_line(shop) or "our shop"
    rng = random.Random(seed)

    # (po_id, supplier_id, supplier_name, sku, ordered, received, defect,
    #  promised_lead, actual_lead, contract_cost, actual_cost, citation)
    specs: list[
        tuple[str, str, str, str, int, int, int, int, int, Decimal, Decimal, str]
    ] = [
        # --- SUP-PACIFIC-TEXTILES: 4 POs, 100% OTIF, 100% fill, 0.17% defects, 0% creep ---
        (
            "PO-2026-1001",
            "SUP-PACIFIC-TEXTILES",
            "Pacific Textiles Co.",
            "SKU-TOTE-BLK",
            400,
            400,
            1,
            14,
            13,
            Decimal("8.50"),
            Decimal("8.50"),
            "[po:1]",
        ),
        (
            "PO-2026-1002",
            "SUP-PACIFIC-TEXTILES",
            "Pacific Textiles Co.",
            "SKU-HOODIE-M",
            250,
            250,
            0,
            16,
            15,
            Decimal("19.20"),
            Decimal("19.20"),
            "[po:2]",
        ),
        (
            "PO-2026-1003",
            "SUP-PACIFIC-TEXTILES",
            "Pacific Textiles Co.",
            "SKU-TOTE-NAT",
            350,
            350,
            1,
            14,
            14,
            Decimal("8.20"),
            Decimal("8.20"),
            "[po:3]",
        ),
        (
            "PO-2026-1004",
            "SUP-PACIFIC-TEXTILES",
            "Pacific Textiles Co.",
            "SKU-HOODIE-L",
            200,
            200,
            0,
            16,
            16,
            Decimal("19.60"),
            Decimal("19.60"),
            "[po:4]",
        ),
        # --- SUP-APEX-CERAMICS: 4 POs, 100% OTIF, 0.47% defects, +7%..+10% silent cost creep ---
        (
            "PO-2026-1005",
            "SUP-APEX-CERAMICS",
            "Apex Ceramics Ltd.",
            "SKU-MUG-CER",
            500,
            500,
            2,
            18,
            17,
            Decimal("6.00"),
            Decimal("6.42"),
            "[po:5]",
        ),
        (
            "PO-2026-1006",
            "SUP-APEX-CERAMICS",
            "Apex Ceramics Ltd.",
            "SKU-MUG-MATTE",
            450,
            450,
            2,
            18,
            18,
            Decimal("6.50"),
            Decimal("7.02"),
            "[po:6]",
        ),
        (
            "PO-2026-1007",
            "SUP-APEX-CERAMICS",
            "Apex Ceramics Ltd.",
            "SKU-TUMBLER-16",
            400,
            400,
            2,
            20,
            19,
            Decimal("9.00"),
            Decimal("9.81"),
            "[po:7]",
        ),
        (
            "PO-2026-1008",
            "SUP-APEX-CERAMICS",
            "Apex Ceramics Ltd.",
            "SKU-MUG-CER",
            550,
            550,
            3,
            18,
            18,
            Decimal("6.00"),
            Decimal("6.60"),
            "[po:8]",
        ),
        # --- SUP-VALLEY-PACK: 3 POs, +6d..+11d late deliveries & short shipments ---
        (
            "PO-2026-1009",
            "SUP-VALLEY-PACK",
            "Valley Packaging Inc.",
            "SKU-BOX-MAILER",
            2000,
            1640,
            16,
            10,
            16,
            Decimal("1.85"),
            Decimal("1.85"),
            "[po:9]",
        ),
        (
            "PO-2026-1010",
            "SUP-VALLEY-PACK",
            "Valley Packaging Inc.",
            "SKU-BOX-GIFT",
            1500,
            1170,
            14,
            12,
            20,
            Decimal("2.40"),
            Decimal("2.45"),
            "[po:10]",
        ),
        (
            "PO-2026-1011",
            "SUP-VALLEY-PACK",
            "Valley Packaging Inc.",
            "SKU-INSERT-KRAFT",
            2500,
            2050,
            18,
            9,
            20,
            Decimal("0.90"),
            Decimal("0.90"),
            "[po:11]",
        ),
        # --- SUP-NOVA-ROAST: 3 POs, 100% OTIF, 0% creep, 5.5%..7.8% elevated defect rate ---
        (
            "PO-2026-1012",
            "SUP-NOVA-ROAST",
            "Nova Specialty Roasters",
            "SKU-COFFEE-12OZ",
            600,
            600,
            33,
            7,
            7,
            Decimal("7.40"),
            Decimal("7.40"),
            "[po:12]",
        ),
        (
            "PO-2026-1013",
            "SUP-NOVA-ROAST",
            "Nova Specialty Roasters",
            "SKU-ESPRESSO-1LB",
            450,
            450,
            31,
            7,
            6,
            Decimal("9.20"),
            Decimal("9.20"),
            "[po:13]",
        ),
        (
            "PO-2026-1014",
            "SUP-NOVA-ROAST",
            "Nova Specialty Roasters",
            "SKU-DECAF-12OZ",
            500,
            500,
            39,
            8,
            8,
            Decimal("7.60"),
            Decimal("7.60"),
            "[po:14]",
        ),
    ]

    rows: list[dict[str, Any]] = []
    for (
        po_id,
        sup_id,
        sup_name,
        sku,
        ordered,
        received,
        defect,
        promised_d,
        actual_d,
        contract_cost,
        actual_cost,
        citation,
    ) in specs:
        if seed == 42:
            adj_ordered = ordered
            adj_received = received
            adj_defect = defect
            adj_contract = contract_cost
            adj_actual = actual_cost
        else:
            qty_factor = Decimal(rng.randint(85, 115)) / _HUNDRED
            adj_ordered = max(50, _round_int(Decimal(ordered) * qty_factor))
            if received == ordered:
                adj_received = adj_ordered
            else:
                fill_ratio = Decimal(received) / Decimal(ordered)
                adj_received = max(1, min(adj_ordered - 1, _round_int(Decimal(adj_ordered) * fill_ratio)))
            if defect == 0:
                adj_defect = 0
            else:
                def_ratio = Decimal(defect) / Decimal(received)
                adj_defect = max(1, min(adj_received, _round_int(Decimal(adj_received) * def_ratio)))
            cost_factor = Decimal(rng.randint(95, 105)) / _HUNDRED
            adj_contract = _quantize_cent(contract_cost * cost_factor)
            if actual_cost == contract_cost:
                adj_actual = adj_contract
            else:
                creep_ratio = actual_cost / contract_cost
                adj_actual = _quantize_cent(adj_contract * creep_ratio)

        rows.append(
            {
                "po_id": po_id,
                "supplier_id": sup_id,
                "supplier_name": sup_name,
                "sku": sku,
                "ordered_qty": adj_ordered,
                "received_qty": adj_received,
                "defect_qty": adj_defect,
                "promised_lead_days": promised_d,
                "actual_lead_days": actual_d,
                "contract_unit_cost_usd": float(adj_contract),
                "actual_unit_cost_usd": float(adj_actual),
                "shop": resolved_shop,
                "citation": citation,
            }
        )
    return rows


# ---------------------------------------------------------------------------
# Public API: audit_supplier_scorecards
# ---------------------------------------------------------------------------


def audit_supplier_scorecards(
    pos: list[dict[str, Any]] | dict[str, Any],
    *,
    creep_alert_bps: int = 300,
    otif_floor_pct: float = 90.0,
    defect_ceiling_pct: float = 2.0,
    shop: str = "our shop",
) -> dict[str, Any]:
    """Audit supplier OTIF, fill rate, defect rates, and unit cost creep with 0c drift.

    Accepts a `list[dict]` of POs or a wrapper `dict` with `"pos"` / `"purchase_orders"`.
    Pure deterministic sidecar: NEVER mutates caller inputs. Asserts exact integer-cent
    cost-creep/defect-loss conservation and exact 100-point scorecard conservation before
    returning.
    """
    # 1. Strict threshold validation
    resolved_creep_bps = _parse_strict_nonneg_int(creep_alert_bps, "creep_alert_bps")

    otif_floor_dec = _parse_strict_decimal(otif_floor_pct, "otif_floor_pct")
    if not (_ZERO <= otif_floor_dec <= _HUNDRED):
        raise ValueError(
            f"otif_floor_pct must satisfy 0 <= otif_floor_pct <= 100, got {otif_floor_pct!r}"
        )

    defect_ceiling_dec = _parse_strict_decimal(defect_ceiling_pct, "defect_ceiling_pct")
    if not (_ZERO <= defect_ceiling_dec <= _HUNDRED):
        raise ValueError(
            "defect_ceiling_pct must satisfy 0 <= defect_ceiling_pct <= 100, "
            f"got {defect_ceiling_pct!r}"
        )

    inferred_shop, raw_pos = _extract_pos_container(pos)

    clean_shop_arg = _clean_single_line(shop)
    if clean_shop_arg and clean_shop_arg != "our shop":
        resolved_shop = clean_shop_arg
    elif inferred_shop:
        resolved_shop = inferred_shop
    else:
        resolved_shop = clean_shop_arg or "our shop"

    weights_copy = dict(SCORE_WEIGHTS)
    parameters: dict[str, Any] = {
        "creep_alert_bps": resolved_creep_bps,
        "otif_floor_pct": _dec_to_float(otif_floor_dec, _CENT),
        "defect_ceiling_pct": _dec_to_float(defect_ceiling_dec, _CENT),
        "score_weights": dict(weights_copy),
    }

    # 2. Graceful NO_DATA handling when no POs exist
    if len(raw_pos) == 0:
        empty_by_verdict: dict[str, dict[str, Any]] = {
            v: {
                "supplier_count": 0,
                "po_count": 0,
                "total_contract_spend_cents": 0,
                "total_contract_spend_usd": 0.0,
                "total_actual_spend_cents": 0,
                "total_actual_spend_usd": 0.0,
                "net_cost_creep_cents": 0,
                "net_cost_creep_usd": 0.0,
                "total_overcharge_cents": 0,
                "total_overcharge_usd": 0.0,
                "total_defect_loss_cents": 0,
                "total_defect_loss_usd": 0.0,
                "recoverable_cents": 0,
                "recoverable_usd": 0.0,
            }
            for v in SUPPLIER_VERDICTS
        }
        empty_by_grade: dict[str, int] = {g: 0 for g in SUPPLIER_GRADES}
        empty_summary = (
            f"No supplier purchase orders provided for {resolved_shop} — "
            f"SLA guardrails: OTIF >= {parameters['otif_floor_pct']:.1f}%, "
            f"defects <= {parameters['defect_ceiling_pct']:.1f}%, "
            f"cost creep < +{resolved_creep_bps}bps."
        )
        return {
            "schema_version": SUPPLIER_SCHEMA_VERSION,
            "shop": resolved_shop,
            "status": "NO_DATA",
            "creep_alert_bps": resolved_creep_bps,
            "otif_floor_pct": parameters["otif_floor_pct"],
            "defect_ceiling_pct": parameters["defect_ceiling_pct"],
            "score_weights": weights_copy,
            "parameters": parameters,
            "po_count": 0,
            "supplier_count": 0,
            "on_time_po_count": 0,
            "in_full_po_count": 0,
            "otif_po_count": 0,
            "portfolio_on_time_pct": 0.0,
            "portfolio_in_full_pct": 0.0,
            "portfolio_otif_pct": 0.0,
            "total_ordered_qty": 0,
            "total_received_qty": 0,
            "total_short_qty": 0,
            "total_defect_qty": 0,
            "portfolio_fill_rate_pct": 0.0,
            "portfolio_defect_rate_pct": 0.0,
            "avg_supplier_score": 0.0,
            "total_contract_spend_cents": 0,
            "total_contract_spend_usd": 0.0,
            "total_actual_spend_cents": 0,
            "total_actual_spend_usd": 0.0,
            "total_net_cost_creep_cents": 0,
            "total_net_cost_creep_usd": 0.0,
            "portfolio_cost_creep_bps": 0,
            "portfolio_cost_creep_pct": 0.0,
            "total_overcharge_cents": 0,
            "total_overcharge_usd": 0.0,
            "total_savings_cents": 0,
            "total_savings_usd": 0.0,
            "total_defect_loss_cents": 0,
            "total_defect_loss_usd": 0.0,
            "total_recoverable_cents": 0,
            "total_recoverable_usd": 0.0,
            "creep_conservation_verified": True,
            "creep_conservation_residual_cents": 0,
            "score_conservation_verified": sum(SCORE_WEIGHTS.values()) == 100,
            "suppliers": [],
            "by_verdict": empty_by_verdict,
            "by_grade": empty_by_grade,
            "audited_pos": [],
            "action_queue": [],
            "summary": empty_summary,
            "deterministic": True,
            "offline": True,
            "free": True,
        }

    # 3. Parse, validate, and compute exact integer-cent metrics per PO
    audited_pos: list[dict[str, Any]] = []
    supplier_accum: dict[str, dict[str, Any]] = {}

    total_on_time_pos = 0
    total_in_full_pos = 0
    total_otif_pos = 0
    total_ordered_qty = 0
    total_received_qty = 0
    total_short_qty = 0
    total_defect_qty = 0

    total_contract_spend_cents = 0
    total_actual_spend_cents = 0
    total_net_cost_creep_cents = 0
    total_overcharge_cents = 0
    total_savings_cents = 0
    total_defect_loss_cents = 0
    total_recoverable_cents = 0

    for idx, raw_po in enumerate(raw_pos):
        if not isinstance(raw_po, dict):
            raise ValueError(f"pos[{idx}] must be a dict, got {type(raw_po).__name__}")

        raw_po_id = _clean_single_line(raw_po.get("po_id") or "")
        po_id = raw_po_id or f"PO-{idx + 1:04d}"

        supplier_id = _clean_single_line(raw_po.get("supplier_id") or "")
        if not supplier_id:
            raise ValueError(f"pos[{idx}].supplier_id must be a non-empty string")

        raw_sup_name = _clean_single_line(raw_po.get("supplier_name") or "")
        supplier_name = raw_sup_name or supplier_id

        sku = _clean_single_line(raw_po.get("sku") or "") or "UNSPECIFIED"

        ordered_qty = _parse_nonneg_int(raw_po.get("ordered_qty"), f"pos[{idx}].ordered_qty")
        if ordered_qty <= 0:
            raise ValueError(
                f"pos[{idx}].ordered_qty must be > 0, got {raw_po.get('ordered_qty')!r}"
            )

        received_qty = _parse_nonneg_int(raw_po.get("received_qty"), f"pos[{idx}].received_qty")

        defect_raw = raw_po.get("defect_qty", 0)
        defect_qty = _parse_nonneg_int(defect_raw, f"pos[{idx}].defect_qty")
        if defect_qty > received_qty:
            raise ValueError(
                f"pos[{idx}].defect_qty ({defect_qty}) cannot exceed received_qty ({received_qty})"
            )

        promised_lead_dec = _parse_nonneg_decimal(
            raw_po.get("promised_lead_days"), f"pos[{idx}].promised_lead_days"
        )
        actual_lead_dec = _parse_nonneg_decimal(
            raw_po.get("actual_lead_days"), f"pos[{idx}].actual_lead_days"
        )

        if "contract_unit_cost_usd" in raw_po:
            contract_unit_cost_cents = _to_cents(
                _parse_nonneg_decimal(
                    raw_po.get("contract_unit_cost_usd"), f"pos[{idx}].contract_unit_cost_usd"
                )
            )
        elif "contract_unit_cost_cents" in raw_po:
            contract_unit_cost_cents = _parse_nonneg_int(
                raw_po.get("contract_unit_cost_cents"), f"pos[{idx}].contract_unit_cost_cents"
            )
        else:
            raise ValueError(
                f"pos[{idx}] must specify 'contract_unit_cost_usd' or 'contract_unit_cost_cents'"
            )

        if "actual_unit_cost_usd" in raw_po:
            actual_unit_cost_cents = _to_cents(
                _parse_nonneg_decimal(
                    raw_po.get("actual_unit_cost_usd"), f"pos[{idx}].actual_unit_cost_usd"
                )
            )
        elif "actual_unit_cost_cents" in raw_po:
            actual_unit_cost_cents = _parse_nonneg_int(
                raw_po.get("actual_unit_cost_cents"), f"pos[{idx}].actual_unit_cost_cents"
            )
        else:
            raise ValueError(
                f"pos[{idx}] must specify 'actual_unit_cost_usd' or 'actual_unit_cost_cents'"
            )

        raw_cite = _clean_single_line(raw_po.get("citation") or "")
        citation = raw_cite if raw_cite else f"[po:{idx + 1}]"

        # Exact integer-cent accounting per PO
        contract_total_cents = received_qty * contract_unit_cost_cents
        actual_total_cents = received_qty * actual_unit_cost_cents
        unit_cost_creep_cents = actual_unit_cost_cents - contract_unit_cost_cents
        cost_creep_cents = actual_total_cents - contract_total_cents
        overcharge_cents = max(0, cost_creep_cents)
        savings_cents = max(0, -cost_creep_cents)
        defect_loss_cents = defect_qty * actual_unit_cost_cents
        po_recoverable_cents = overcharge_cents + defect_loss_cents

        short_qty = max(0, ordered_qty - received_qty)
        lead_variance_dec = actual_lead_dec - promised_lead_dec
        on_time = actual_lead_dec <= promised_lead_dec
        in_full = received_qty >= ordered_qty
        otif = on_time and in_full

        po_fill_exact = (Decimal(received_qty) * _HUNDRED) / Decimal(ordered_qty)
        po_defect_exact = (
            (Decimal(defect_qty) * _HUNDRED) / Decimal(received_qty)
            if received_qty > 0
            else _ZERO
        )
        po_creep_bps = _compute_creep_bps(cost_creep_cents, contract_total_cents)
        po_creep_pct_exact = _compute_creep_pct_exact(cost_creep_cents, contract_total_cents)

        # Accumulate portfolio totals
        if on_time:
            total_on_time_pos += 1
        if in_full:
            total_in_full_pos += 1
        if otif:
            total_otif_pos += 1
        total_ordered_qty += ordered_qty
        total_received_qty += received_qty
        total_short_qty += short_qty
        total_defect_qty += defect_qty

        total_contract_spend_cents += contract_total_cents
        total_actual_spend_cents += actual_total_cents
        total_net_cost_creep_cents += cost_creep_cents
        total_overcharge_cents += overcharge_cents
        total_savings_cents += savings_cents
        total_defect_loss_cents += defect_loss_cents
        total_recoverable_cents += po_recoverable_cents

        # Accumulate per-supplier rollups
        acc = supplier_accum.get(supplier_id)
        if acc is None:
            acc = {
                "supplier_id": supplier_id,
                "supplier_name": supplier_name,
                "po_count": 0,
                "skus": set(),
                "on_time_po_count": 0,
                "in_full_po_count": 0,
                "otif_po_count": 0,
                "total_ordered_qty": 0,
                "total_received_qty": 0,
                "total_short_qty": 0,
                "total_defect_qty": 0,
                "sum_promised_lead_days": _ZERO,
                "sum_actual_lead_days": _ZERO,
                "total_contract_spend_cents": 0,
                "total_actual_spend_cents": 0,
                "net_cost_creep_cents": 0,
                "total_overcharge_cents": 0,
                "total_savings_cents": 0,
                "total_defect_loss_cents": 0,
                "recoverable_cents": 0,
                "po_ids": [],
                "citations": [],
                "issue_po_ids": [],
                "issue_citations": [],
            }
            supplier_accum[supplier_id] = acc
        elif acc["supplier_name"] == supplier_id and raw_sup_name:
            acc["supplier_name"] = raw_sup_name

        acc["po_count"] += 1
        acc["skus"].add(sku)
        if on_time:
            acc["on_time_po_count"] += 1
        if in_full:
            acc["in_full_po_count"] += 1
        if otif:
            acc["otif_po_count"] += 1
        acc["total_ordered_qty"] += ordered_qty
        acc["total_received_qty"] += received_qty
        acc["total_short_qty"] += short_qty
        acc["total_defect_qty"] += defect_qty
        acc["sum_promised_lead_days"] += promised_lead_dec
        acc["sum_actual_lead_days"] += actual_lead_dec
        acc["total_contract_spend_cents"] += contract_total_cents
        acc["total_actual_spend_cents"] += actual_total_cents
        acc["net_cost_creep_cents"] += cost_creep_cents
        acc["total_overcharge_cents"] += overcharge_cents
        acc["total_savings_cents"] += savings_cents
        acc["total_defect_loss_cents"] += defect_loss_cents
        acc["recoverable_cents"] += po_recoverable_cents
        acc["po_ids"].append(po_id)
        acc["citations"].append(citation)

        if (not otif) or overcharge_cents > 0 or defect_qty > 0:
            acc["issue_po_ids"].append(po_id)
            acc["issue_citations"].append(citation)

        audited_pos.append(
            {
                "po_id": po_id,
                "supplier_id": supplier_id,
                "supplier_name": str(acc["supplier_name"]),
                "sku": sku,
                "ordered_qty": ordered_qty,
                "received_qty": received_qty,
                "short_qty": short_qty,
                "defect_qty": defect_qty,
                "fill_rate_pct": _dec_to_float(po_fill_exact, _CENT),
                "defect_rate_pct": _dec_to_float(po_defect_exact, _CENT),
                "promised_lead_days": _dec_to_float(promised_lead_dec, _CENT),
                "actual_lead_days": _dec_to_float(actual_lead_dec, _CENT),
                "lead_variance_days": _dec_to_float(lead_variance_dec, _CENT),
                "on_time": on_time,
                "in_full": in_full,
                "otif": otif,
                "contract_unit_cost_cents": contract_unit_cost_cents,
                "contract_unit_cost_usd": _cents_to_usd(contract_unit_cost_cents),
                "actual_unit_cost_cents": actual_unit_cost_cents,
                "actual_unit_cost_usd": _cents_to_usd(actual_unit_cost_cents),
                "unit_cost_creep_cents": unit_cost_creep_cents,
                "unit_cost_creep_usd": _cents_to_usd(unit_cost_creep_cents),
                "contract_total_cents": contract_total_cents,
                "contract_total_usd": _cents_to_usd(contract_total_cents),
                "actual_total_cents": actual_total_cents,
                "actual_total_usd": _cents_to_usd(actual_total_cents),
                "cost_creep_cents": cost_creep_cents,
                "cost_creep_usd": _cents_to_usd(cost_creep_cents),
                "cost_creep_bps": po_creep_bps,
                "cost_creep_pct": _dec_to_float(po_creep_pct_exact, _CENT),
                "overcharge_cents": overcharge_cents,
                "overcharge_usd": _cents_to_usd(overcharge_cents),
                "savings_cents": savings_cents,
                "savings_usd": _cents_to_usd(savings_cents),
                "defect_loss_cents": defect_loss_cents,
                "defect_loss_usd": _cents_to_usd(defect_loss_cents),
                "recoverable_cents": po_recoverable_cents,
                "recoverable_usd": _cents_to_usd(po_recoverable_cents),
                "citation": citation,
            }
        )

    # 4. Compute per-supplier 100-point scorecards, grades, flags, and verdicts
    suppliers: list[dict[str, Any]] = []
    for supplier_id, acc in supplier_accum.items():
        s_po_count = int(acc["po_count"])
        s_on_time_cnt = int(acc["on_time_po_count"])
        s_in_full_cnt = int(acc["in_full_po_count"])
        s_otif_cnt = int(acc["otif_po_count"])
        s_ordered = int(acc["total_ordered_qty"])
        s_received = int(acc["total_received_qty"])
        s_short = int(acc["total_short_qty"])
        s_defect = int(acc["total_defect_qty"])

        s_contract_c = int(acc["total_contract_spend_cents"])
        s_actual_c = int(acc["total_actual_spend_cents"])
        s_net_creep_c = int(acc["net_cost_creep_cents"])
        s_overcharge_c = int(acc["total_overcharge_cents"])
        s_savings_c = int(acc["total_savings_cents"])
        s_defect_loss_c = int(acc["total_defect_loss_cents"])
        s_recoverable_c = int(acc["recoverable_cents"])

        on_time_pct_exact = (Decimal(s_on_time_cnt) * _HUNDRED) / Decimal(s_po_count)
        in_full_pct_exact = (Decimal(s_in_full_cnt) * _HUNDRED) / Decimal(s_po_count)
        otif_pct_exact = (Decimal(s_otif_cnt) * _HUNDRED) / Decimal(s_po_count)
        fill_rate_pct_exact = (Decimal(s_received) * _HUNDRED) / Decimal(s_ordered)
        defect_rate_pct_exact = (
            (Decimal(s_defect) * _HUNDRED) / Decimal(s_received) if s_received > 0 else _ZERO
        )

        avg_promised_exact = acc["sum_promised_lead_days"] / Decimal(s_po_count)
        avg_actual_exact = acc["sum_actual_lead_days"] / Decimal(s_po_count)
        avg_lead_var_exact = avg_actual_exact - avg_promised_exact

        s_creep_bps = _compute_creep_bps(s_net_creep_c, s_contract_c)
        s_creep_pct_exact = _compute_creep_pct_exact(s_net_creep_c, s_contract_c)

        component_pts, score = _score_supplier_components(
            otif_pct_exact=otif_pct_exact,
            fill_rate_pct_exact=fill_rate_pct_exact,
            defect_rate_pct_exact=defect_rate_pct_exact,
            cost_creep_bps=s_creep_bps,
        )
        grade = _grade_from_score(score)

        flags: list[str] = []
        if otif_pct_exact < otif_floor_dec or score < 70:
            flags.append("DUAL_SOURCE_URGENT")
        if s_creep_bps > 0 and s_creep_bps >= resolved_creep_bps:
            flags.append("NEGOTIATE_REBATE")
        if defect_rate_pct_exact > defect_ceiling_dec:
            flags.append("AUDIT_QUALITY")

        if flags:
            verdict = flags[0]
        elif score >= 90:
            verdict = "PREFERRED_PARTNER"
        else:
            verdict = "MONITOR"

        citations = _dedupe_preserve_order(list(acc["citations"]))
        suppliers.append(
            {
                "supplier_id": supplier_id,
                "supplier_name": str(acc["supplier_name"]),
                "po_count": s_po_count,
                "skus": sorted(acc["skus"]),
                "on_time_po_count": s_on_time_cnt,
                "in_full_po_count": s_in_full_cnt,
                "otif_po_count": s_otif_cnt,
                "on_time_pct": _dec_to_float(on_time_pct_exact, _CENT),
                "in_full_pct": _dec_to_float(in_full_pct_exact, _CENT),
                "otif_pct": _dec_to_float(otif_pct_exact, _CENT),
                "total_ordered_qty": s_ordered,
                "total_received_qty": s_received,
                "total_short_qty": s_short,
                "total_defect_qty": s_defect,
                "fill_rate_pct": _dec_to_float(fill_rate_pct_exact, _CENT),
                "defect_rate_pct": _dec_to_float(defect_rate_pct_exact, _CENT),
                "avg_promised_lead_days": _dec_to_float(avg_promised_exact, _CENT),
                "avg_actual_lead_days": _dec_to_float(avg_actual_exact, _CENT),
                "avg_lead_variance_days": _dec_to_float(avg_lead_var_exact, _CENT),
                "total_contract_spend_cents": s_contract_c,
                "total_contract_spend_usd": _cents_to_usd(s_contract_c),
                "total_actual_spend_cents": s_actual_c,
                "total_actual_spend_usd": _cents_to_usd(s_actual_c),
                "net_cost_creep_cents": s_net_creep_c,
                "net_cost_creep_usd": _cents_to_usd(s_net_creep_c),
                "cost_creep_bps": s_creep_bps,
                "cost_creep_pct": _dec_to_float(s_creep_pct_exact, _CENT),
                "total_overcharge_cents": s_overcharge_c,
                "total_overcharge_usd": _cents_to_usd(s_overcharge_c),
                "total_savings_cents": s_savings_c,
                "total_savings_usd": _cents_to_usd(s_savings_c),
                "total_defect_loss_cents": s_defect_loss_c,
                "total_defect_loss_usd": _cents_to_usd(s_defect_loss_c),
                "recoverable_cents": s_recoverable_c,
                "recoverable_usd": _cents_to_usd(s_recoverable_c),
                "otif_pts": component_pts["otif"],
                "fill_rate_pts": component_pts["fill_rate"],
                "quality_pts": component_pts["quality"],
                "cost_discipline_pts": component_pts["cost_discipline"],
                "component_pts": component_pts,
                "score": score,
                "grade": grade,
                "verdict": verdict,
                "flags": flags,
                "po_ids": list(acc["po_ids"]),
                "citations": citations,
                "citation": citations[0] if citations else "",
            }
        )

    # Sort suppliers deterministically: lowest score first (highest operational urgency),
    # then descending recoverable exposure, then supplier_id.
    suppliers.sort(
        key=lambda s: (
            int(s["score"]),
            -int(s["recoverable_cents"]),
            str(s["supplier_id"]),
        )
    )

    # 5. Exact Mathematical Conservation Assertions (0c drift & exact 100-pt component sum)
    sum_s_contract = sum(int(s["total_contract_spend_cents"]) for s in suppliers)
    sum_s_actual = sum(int(s["total_actual_spend_cents"]) for s in suppliers)
    sum_s_net_creep = sum(int(s["net_cost_creep_cents"]) for s in suppliers)
    sum_s_overcharge = sum(int(s["total_overcharge_cents"]) for s in suppliers)
    sum_s_savings = sum(int(s["total_savings_cents"]) for s in suppliers)
    sum_s_defect_loss = sum(int(s["total_defect_loss_cents"]) for s in suppliers)
    sum_s_recoverable = sum(int(s["recoverable_cents"]) for s in suppliers)

    sum_p_contract = sum(int(p["contract_total_cents"]) for p in audited_pos)
    sum_p_actual = sum(int(p["actual_total_cents"]) for p in audited_pos)
    sum_p_creep = sum(int(p["cost_creep_cents"]) for p in audited_pos)
    sum_p_overcharge = sum(int(p["overcharge_cents"]) for p in audited_pos)
    sum_p_savings = sum(int(p["savings_cents"]) for p in audited_pos)
    sum_p_defect_loss = sum(int(p["defect_loss_cents"]) for p in audited_pos)

    creep_residual_cents = (total_actual_spend_cents - total_contract_spend_cents) - sum_s_net_creep
    creep_conservation_verified = (
        sum_s_contract == sum_p_contract == total_contract_spend_cents
        and sum_s_actual == sum_p_actual == total_actual_spend_cents
        and sum_s_net_creep
        == sum_p_creep
        == total_net_cost_creep_cents
        == (total_actual_spend_cents - total_contract_spend_cents)
        and sum_s_overcharge == sum_p_overcharge == total_overcharge_cents
        and sum_s_savings == sum_p_savings == total_savings_cents
        and (total_overcharge_cents - total_savings_cents) == total_net_cost_creep_cents
        and sum_s_defect_loss == sum_p_defect_loss == total_defect_loss_cents
        and sum_s_recoverable
        == total_recoverable_cents
        == (total_overcharge_cents + total_defect_loss_cents)
        and creep_residual_cents == 0
    )
    if not creep_conservation_verified:
        raise AssertionError(
            "Supplier cost-creep conservation invariant violated: "
            f"contract=({sum_s_contract},{total_contract_spend_cents}), "
            f"actual=({sum_s_actual},{total_actual_spend_cents}), "
            f"creep=({sum_s_net_creep},{total_net_cost_creep_cents}), "
            f"overcharge=({sum_s_overcharge},{total_overcharge_cents}), "
            f"defect_loss=({sum_s_defect_loss},{total_defect_loss_cents}), "
            f"recoverable=({sum_s_recoverable},{total_recoverable_cents})"
        )

    weights_sum = sum(SCORE_WEIGHTS.values())
    score_conservation_verified = weights_sum == 100 and all(
        sum(int(s["component_pts"][k]) for k in SCORE_WEIGHTS) == int(s["score"])
        and 0 <= int(s["score"]) <= 100
        and all(0 <= int(s["component_pts"][k]) <= SCORE_WEIGHTS[k] for k in SCORE_WEIGHTS)
        for s in suppliers
    )
    if not score_conservation_verified:
        raise AssertionError(
            f"Supplier scorecard conservation invariant violated (weights_sum={weights_sum})"
        )

    # 6. Prioritized Action Queue sorted by descending recoverable_cents then ascending score
    action_queue: list[dict[str, Any]] = []
    for s in suppliers:
        s_flags = list(s["flags"])
        if not s_flags:
            continue

        sup_id = str(s["supplier_id"])
        sup_name = str(s["supplier_name"])
        verdict = str(s["verdict"])
        acc = supplier_accum[sup_id]
        issue_po_ids = list(acc["issue_po_ids"]) or list(s["po_ids"])
        issue_cites = _dedupe_preserve_order(list(acc["issue_citations"])) or list(s["citations"])

        if verdict == "DUAL_SOURCE_URGENT":
            trigger_clause = (
                f"OTIF {s['otif_pct']:.1f}% < {parameters['otif_floor_pct']:.1f}% floor"
                if Decimal(str(s["otif_pct"])) < otif_floor_dec
                else f"composite score {s['score']}/100 < 70 critical threshold"
            )
            rec_text = (
                f"Qualify backup supplier immediately for {sup_name} "
                f"({trigger_clause}, "
                f"fill {s['fill_rate_pct']:.1f}%, avg lead {s['avg_lead_variance_days']:+.1f}d, "
                f"score {s['score']}/100 Grade {s['grade']}; recover "
                f"{_fmt_usd(s['recoverable_usd'])})"
            )
        elif verdict == "NEGOTIATE_REBATE":
            rec_text = (
                f"Issue price-variance credit memo & lock contract rate with {sup_name} "
                f"(cost creep {_fmt_bps(int(s['cost_creep_bps']))} >= +{resolved_creep_bps}bps alert, "
                f"{_fmt_usd(s['total_overcharge_usd'])} overcharge + "
                f"{_fmt_usd(s['total_defect_loss_usd'])} defect claim = "
                f"{_fmt_usd(s['recoverable_usd'])} recoverable)"
            )
        else:
            rec_text = (
                f"Trigger supplier quality audit (CAPA) & RMA credit claim with {sup_name} "
                f"(defect rate {s['defect_rate_pct']:.2f}% > {parameters['defect_ceiling_pct']:.1f}% ceiling, "
                f"{s['total_defect_qty']:,} defective units, "
                f"{_fmt_usd(s['total_defect_loss_usd'])} defect loss)"
            )

        action_queue.append(
            {
                "priority": 0,
                "action_type": verdict,
                "verdict": verdict,
                "flags": s_flags,
                "supplier_id": sup_id,
                "supplier_name": sup_name,
                "score": int(s["score"]),
                "grade": str(s["grade"]),
                "overcharge_cents": int(s["total_overcharge_cents"]),
                "overcharge_usd": float(s["total_overcharge_usd"]),
                "defect_loss_cents": int(s["total_defect_loss_cents"]),
                "defect_loss_usd": float(s["total_defect_loss_usd"]),
                "recoverable_cents": int(s["recoverable_cents"]),
                "recoverable_usd": float(s["recoverable_usd"]),
                "affected_po_count": len(issue_po_ids),
                "affected_po_ids": issue_po_ids,
                "recommended_action": rec_text,
                "citations": issue_cites,
                "citation": issue_cites[0] if issue_cites else "",
            }
        )

    action_queue.sort(
        key=lambda a: (
            -int(a["recoverable_cents"]),
            int(a["score"]),
            str(a["supplier_id"]),
        )
    )
    for rank, item in enumerate(action_queue, start=1):
        item["priority"] = rank

    # 7. Portfolio KPIs, Verdict & Grade Rollups, Status, and Executive Summary
    po_count = len(audited_pos)
    supplier_count = len(suppliers)

    portfolio_on_time_pct = _dec_to_float(
        (Decimal(total_on_time_pos) * _HUNDRED) / Decimal(po_count), _CENT
    )
    portfolio_in_full_pct = _dec_to_float(
        (Decimal(total_in_full_pos) * _HUNDRED) / Decimal(po_count), _CENT
    )
    portfolio_otif_pct = _dec_to_float(
        (Decimal(total_otif_pos) * _HUNDRED) / Decimal(po_count), _CENT
    )
    portfolio_fill_rate_pct = _dec_to_float(
        (Decimal(total_received_qty) * _HUNDRED) / Decimal(total_ordered_qty), _CENT
    )
    portfolio_defect_rate_pct = (
        _dec_to_float((Decimal(total_defect_qty) * _HUNDRED) / Decimal(total_received_qty), _CENT)
        if total_received_qty > 0
        else 0.0
    )
    avg_supplier_score = _dec_to_float(
        Decimal(sum(int(s["score"]) for s in suppliers)) / Decimal(supplier_count), _CENT
    )
    portfolio_cost_creep_bps = _compute_creep_bps(
        total_net_cost_creep_cents, total_contract_spend_cents
    )
    portfolio_cost_creep_pct = _dec_to_float(
        _compute_creep_pct_exact(total_net_cost_creep_cents, total_contract_spend_cents), _CENT
    )

    by_verdict: dict[str, dict[str, Any]] = {}
    for v in SUPPLIER_VERDICTS:
        v_rows = [s for s in suppliers if s["verdict"] == v]
        v_contract = sum(int(s["total_contract_spend_cents"]) for s in v_rows)
        v_actual = sum(int(s["total_actual_spend_cents"]) for s in v_rows)
        v_creep = sum(int(s["net_cost_creep_cents"]) for s in v_rows)
        v_over = sum(int(s["total_overcharge_cents"]) for s in v_rows)
        v_def = sum(int(s["total_defect_loss_cents"]) for s in v_rows)
        v_rec = sum(int(s["recoverable_cents"]) for s in v_rows)
        by_verdict[v] = {
            "supplier_count": len(v_rows),
            "po_count": sum(int(s["po_count"]) for s in v_rows),
            "total_contract_spend_cents": v_contract,
            "total_contract_spend_usd": _cents_to_usd(v_contract),
            "total_actual_spend_cents": v_actual,
            "total_actual_spend_usd": _cents_to_usd(v_actual),
            "net_cost_creep_cents": v_creep,
            "net_cost_creep_usd": _cents_to_usd(v_creep),
            "total_overcharge_cents": v_over,
            "total_overcharge_usd": _cents_to_usd(v_over),
            "total_defect_loss_cents": v_def,
            "total_defect_loss_usd": _cents_to_usd(v_def),
            "recoverable_cents": v_rec,
            "recoverable_usd": _cents_to_usd(v_rec),
        }

    by_grade: dict[str, int] = {
        g: sum(1 for s in suppliers if s["grade"] == g) for g in SUPPLIER_GRADES
    }

    has_supply_risk = any(
        "DUAL_SOURCE_URGENT" in s["flags"] or "AUDIT_QUALITY" in s["flags"] for s in suppliers
    )
    has_cost_creep_alert = any("NEGOTIATE_REBATE" in s["flags"] for s in suppliers)
    if has_supply_risk:
        status = "SUPPLY_RISK_ALERT"
    elif has_cost_creep_alert:
        status = "COST_CREEP_ALERT"
    else:
        status = "HEALTHY"

    flagged_suppliers = [str(s["supplier_id"]) for s in suppliers if s["flags"]]
    flagged_clause = (
        f"flagged [{', '.join(flagged_suppliers)}]" if flagged_suppliers else "0 flagged suppliers"
    )
    summary = (
        f"{resolved_shop} ({po_count} POs, {supplier_count} suppliers): "
        f"OTIF {portfolio_otif_pct:.1f}% | fill {portfolio_fill_rate_pct:.1f}% | "
        f"defects {portfolio_defect_rate_pct:.2f}% | "
        f"spend {_fmt_usd(_cents_to_usd(total_actual_spend_cents))} "
        f"(contract {_fmt_usd(_cents_to_usd(total_contract_spend_cents))}, "
        f"net creep {_fmt_usd(_cents_to_usd(total_net_cost_creep_cents), signed=True)} / "
        f"{_fmt_bps(portfolio_cost_creep_bps)}) | "
        f"recoverable {_fmt_usd(_cents_to_usd(total_recoverable_cents))} "
        f"({_fmt_usd(_cents_to_usd(total_overcharge_cents))} overcharge + "
        f"{_fmt_usd(_cents_to_usd(total_defect_loss_cents))} defect loss) | "
        f"{flagged_clause} [{status}]"
    )

    return {
        "schema_version": SUPPLIER_SCHEMA_VERSION,
        "shop": resolved_shop,
        "status": status,
        "creep_alert_bps": resolved_creep_bps,
        "otif_floor_pct": parameters["otif_floor_pct"],
        "defect_ceiling_pct": parameters["defect_ceiling_pct"],
        "score_weights": weights_copy,
        "parameters": parameters,
        "po_count": po_count,
        "supplier_count": supplier_count,
        "on_time_po_count": total_on_time_pos,
        "in_full_po_count": total_in_full_pos,
        "otif_po_count": total_otif_pos,
        "portfolio_on_time_pct": portfolio_on_time_pct,
        "portfolio_in_full_pct": portfolio_in_full_pct,
        "portfolio_otif_pct": portfolio_otif_pct,
        "total_ordered_qty": total_ordered_qty,
        "total_received_qty": total_received_qty,
        "total_short_qty": total_short_qty,
        "total_defect_qty": total_defect_qty,
        "portfolio_fill_rate_pct": portfolio_fill_rate_pct,
        "portfolio_defect_rate_pct": portfolio_defect_rate_pct,
        "avg_supplier_score": avg_supplier_score,
        "total_contract_spend_cents": total_contract_spend_cents,
        "total_contract_spend_usd": _cents_to_usd(total_contract_spend_cents),
        "total_actual_spend_cents": total_actual_spend_cents,
        "total_actual_spend_usd": _cents_to_usd(total_actual_spend_cents),
        "total_net_cost_creep_cents": total_net_cost_creep_cents,
        "total_net_cost_creep_usd": _cents_to_usd(total_net_cost_creep_cents),
        "portfolio_cost_creep_bps": portfolio_cost_creep_bps,
        "portfolio_cost_creep_pct": portfolio_cost_creep_pct,
        "total_overcharge_cents": total_overcharge_cents,
        "total_overcharge_usd": _cents_to_usd(total_overcharge_cents),
        "total_savings_cents": total_savings_cents,
        "total_savings_usd": _cents_to_usd(total_savings_cents),
        "total_defect_loss_cents": total_defect_loss_cents,
        "total_defect_loss_usd": _cents_to_usd(total_defect_loss_cents),
        "total_recoverable_cents": total_recoverable_cents,
        "total_recoverable_usd": _cents_to_usd(total_recoverable_cents),
        "creep_conservation_verified": creep_conservation_verified,
        "creep_conservation_residual_cents": creep_residual_cents,
        "score_conservation_verified": score_conservation_verified,
        "suppliers": suppliers,
        "by_verdict": by_verdict,
        "by_grade": by_grade,
        "audited_pos": audited_pos,
        "action_queue": action_queue,
        "summary": summary,
        "deterministic": True,
        "offline": True,
        "free": True,
    }


# ---------------------------------------------------------------------------
# Terminal & Markdown Renderers
# ---------------------------------------------------------------------------


def render_supplier_terminal(report: dict[str, Any]) -> str:
    """Render a crisp monospace terminal report for the Supplier OTIF & Cost-Creep Auditor."""
    rep = _as_dict(report)
    shop = _clean_single_line(rep.get("shop") or "our shop")
    schema = _clean_single_line(rep.get("schema_version") or SUPPLIER_SCHEMA_VERSION)
    status = _clean_single_line(rep.get("status") or "NO_DATA")
    summary = _clean_single_line(rep.get("summary") or "")

    po_count = _int_field(rep, "po_count", 0)
    sup_count = _int_field(rep, "supplier_count", 0)
    creep_bps_thresh = _int_field(rep, "creep_alert_bps", 300)
    port_creep_bps = _int_field(rep, "portfolio_cost_creep_bps", 0)

    creep_ok = bool(rep.get("creep_conservation_verified", False))
    score_ok = bool(rep.get("score_conservation_verified", False))
    creep_badge = "VERIFIED (0c drift)" if creep_ok else "UNVERIFIED"
    score_badge = "VERIFIED (100-pt exact)" if score_ok else "UNVERIFIED"

    suppliers = [s for s in (rep.get("suppliers") or []) if isinstance(s, dict)]
    actions = [a for a in (rep.get("action_queue") or []) if isinstance(a, dict)]

    bar = "=" * 116
    sep = "-" * 116
    lines: list[str] = [
        bar,
        f"OMNI-ONE SUPPLIER OTIF SCORECARD & UNIT COST-CREEP AUDITOR | {shop} | {schema} | {status}",
        summary or f"{po_count} PO(s) across {sup_count} supplier(s)",
        bar,
        (
            f"  Portfolio: {po_count} POs | {sup_count} Suppliers | "
            f"OTIF: {_fmt_pct(rep.get('portfolio_otif_pct', 0.0))} "
            f"({int(rep.get('otif_po_count', 0) or 0)}/{po_count}) | "
            f"Fill Rate: {_fmt_pct(rep.get('portfolio_fill_rate_pct', 0.0))} | "
            f"Defects: {_fmt_pct(rep.get('portfolio_defect_rate_pct', 0.0), decimals=2)} | "
            f"Avg Score: {float(_to_decimal_safe(rep.get('avg_supplier_score', 0.0))):.1f}/100"
        ),
        (
            f"  Policy: OTIF Floor >= {_fmt_pct(rep.get('otif_floor_pct', 90.0))} | "
            f"Defect Ceiling <= {_fmt_pct(rep.get('defect_ceiling_pct', 2.0))} | "
            f"Creep Alert >= +{creep_bps_thresh}bps | "
            f"Weights: OTIF {SCORE_WEIGHTS['otif']} / Fill {SCORE_WEIGHTS['fill_rate']} / "
            f"Qual {SCORE_WEIGHTS['quality']} / Cost {SCORE_WEIGHTS['cost_discipline']}"
        ),
        (
            f"  Spend: Contract {_fmt_usd(rep.get('total_contract_spend_usd', 0.0))} | "
            f"Actual {_fmt_usd(rep.get('total_actual_spend_usd', 0.0))} | "
            f"Net Creep {_fmt_usd(rep.get('total_net_cost_creep_usd', 0.0), signed=True)} "
            f"({_fmt_bps(port_creep_bps)}) | "
            f"Savings {_fmt_usd(rep.get('total_savings_usd', 0.0))}"
        ),
        (
            f"  Exposure: Overcharge {_fmt_usd(rep.get('total_overcharge_usd', 0.0))} + "
            f"Defect Loss {_fmt_usd(rep.get('total_defect_loss_usd', 0.0))} = "
            f"Total Recoverable {_fmt_usd(rep.get('total_recoverable_usd', 0.0))}"
        ),
        f"  Conservation Proof: Cost-Creep {creep_badge} | Scorecard {score_badge}",
    ]

    lines.extend(["", "SUPPLIER PERFORMANCE & COST-CREEP SCORECARD", sep])
    if not suppliers:
        lines.append("  No supplier purchase orders observed.")
    else:
        lines.append(
            f"  {'Supplier':<22} {'POs':>3} {'OTIF%':>6} {'Fill%':>6} {'Def%':>6} "
            f"{'Creep':>8} {'Actual':>11} {'Recov':>10} {'Scr':>4} {'Gr':>2} {'Verdict':<18}"
        )
        lines.append(sep)
        for s in suppliers:
            sup_id = _clean_single_line(s.get("supplier_id") or "")[:22]
            sup_name = _clean_single_line(s.get("supplier_name") or sup_id)
            s_pos = int(s.get("po_count", 0) or 0)
            otif_s = _fmt_pct(s.get("otif_pct", 0.0))
            fill_s = _fmt_pct(s.get("fill_rate_pct", 0.0))
            def_s = _fmt_pct(s.get("defect_rate_pct", 0.0), decimals=2)
            creep_s = _fmt_bps(int(s.get("cost_creep_bps", 0) or 0))
            act_s = _fmt_usd(s.get("total_actual_spend_usd", 0.0))
            rec_s = _fmt_usd(s.get("recoverable_usd", 0.0))
            scr = int(s.get("score", 0) or 0)
            grd = _clean_single_line(s.get("grade") or "-")[:2]
            verdict = _clean_single_line(s.get("verdict") or "")[:18]
            lines.append(
                f"  {sup_id:<22} {s_pos:>3} {otif_s:>6} {fill_s:>6} {def_s:>6} "
                f"{creep_s:>8} {act_s:>11} {rec_s:>10} {scr:>4} {grd:>2} {verdict:<18}"
            )
            cpts = _as_dict(s.get("component_pts"))
            o_pt = int(cpts.get("otif", s.get("otif_pts", 0)) or 0)
            f_pt = int(cpts.get("fill_rate", s.get("fill_rate_pts", 0)) or 0)
            q_pt = int(cpts.get("quality", s.get("quality_pts", 0)) or 0)
            c_pt = int(cpts.get("cost_discipline", s.get("cost_discipline_pts", 0)) or 0)
            cites = [str(x) for x in (s.get("citations") or [])]
            cite_preview = ", ".join(cites[:5]) + (" ..." if len(cites) > 5 else "")
            lines.append(
                f"    {sup_name} | Breakdown: OTIF {o_pt}/35, Fill {f_pt}/20, "
                f"Qual {q_pt}/25, Cost {c_pt}/20 | "
                f"Overcharge {_fmt_usd(s.get('total_overcharge_usd', 0.0))}, "
                f"Defect Loss {_fmt_usd(s.get('total_defect_loss_usd', 0.0))} | "
                f"Evidence: {cite_preview or 'n/a'}"
            )

    lines.extend(["", "PRIORITIZED SUPPLIER ACTION QUEUE", sep])
    if not actions:
        lines.append("  No supplier remediations required — all active suppliers meet SLA & contract guardrails.")
    else:
        for a in actions:
            prio = int(a.get("priority", 0) or 0)
            atype = _clean_single_line(a.get("action_type") or "")
            sup_id = _clean_single_line(a.get("supplier_id") or "")
            scr = int(a.get("score", 0) or 0)
            grd = _clean_single_line(a.get("grade") or "-")
            rec_usd = _fmt_usd(a.get("recoverable_usd", 0.0))
            rec_text = _clean_single_line(a.get("recommended_action") or "")
            cites = [str(x) for x in (a.get("citations") or [])]
            cite_str = ", ".join(cites[:5]) + (" ..." if len(cites) > 5 else "")
            lines.append(
                f"  #{prio} [{atype}] {sup_id} (Score {scr}/100 Grade {grd}) — Recoverable {rec_usd}"
            )
            lines.append(f"      {rec_text} | Evidence: {cite_str or 'n/a'}")

    lines.append(bar)
    return "\n".join(lines) + "\n"


def render_supplier_markdown(report: dict[str, Any]) -> str:
    """Render a PR/Slack/digest-ready Markdown report for the Supplier OTIF & Cost-Creep Auditor."""
    rep = _as_dict(report)
    shop = _md_escape(rep.get("shop") or "our shop")
    schema = _md_escape(rep.get("schema_version") or SUPPLIER_SCHEMA_VERSION)
    status = _md_escape(rep.get("status") or "NO_DATA")
    summary = _clean_single_line(rep.get("summary") or "")

    po_count = _int_field(rep, "po_count", 0)
    sup_count = _int_field(rep, "supplier_count", 0)
    creep_bps_thresh = _int_field(rep, "creep_alert_bps", 300)
    port_creep_bps = _int_field(rep, "portfolio_cost_creep_bps", 0)

    creep_ok = bool(rep.get("creep_conservation_verified", False))
    score_ok = bool(rep.get("score_conservation_verified", False))
    creep_badge = "VERIFIED (`0` cents drift)" if creep_ok else "UNVERIFIED"
    score_badge = "VERIFIED (`100`-pt exact)" if score_ok else "UNVERIFIED"

    suppliers = [s for s in (rep.get("suppliers") or []) if isinstance(s, dict)]
    actions = [a for a in (rep.get("action_queue") or []) if isinstance(a, dict)]

    fallback_summary = f"{po_count} purchase order(s) audited across {sup_count} supplier(s)"

    lines: list[str] = [
        f"## Omni-One Supplier OTIF Scorecard & Cost-Creep Auditor: {shop}",
        "",
        f"> **{summary or fallback_summary}**",
        "",
        (
            f"- **Schema**: `{schema}` | **Status**: `{status}` | "
            f"**Scope**: `{po_count}` POs across `{sup_count}` supplier(s) | "
            f"**Guardrails**: OTIF `>= {_fmt_pct(rep.get('otif_floor_pct', 90.0))}`, "
            f"Defects `<= {_fmt_pct(rep.get('defect_ceiling_pct', 2.0))}`, "
            f"Cost Creep `< +{creep_bps_thresh}bps`"
        ),
        (
            f"- **Portfolio SLA**: OTIF **`{_fmt_pct(rep.get('portfolio_otif_pct', 0.0))}`** "
            f"(`{int(rep.get('otif_po_count', 0) or 0)}/{po_count}`) | "
            f"Fill Rate `{_fmt_pct(rep.get('portfolio_fill_rate_pct', 0.0))}` | "
            f"Defect Rate `{_fmt_pct(rep.get('portfolio_defect_rate_pct', 0.0), decimals=2)}` | "
            f"Avg Score `{float(_to_decimal_safe(rep.get('avg_supplier_score', 0.0))):.1f}/100`"
        ),
        (
            f"- **Spend & Cost Creep**: Contract `{_fmt_usd(rep.get('total_contract_spend_usd', 0.0))}` | "
            f"Actual `{_fmt_usd(rep.get('total_actual_spend_usd', 0.0))}` | "
            f"Net Creep **`{_fmt_usd(rep.get('total_net_cost_creep_usd', 0.0), signed=True)}`** "
            f"(`{_fmt_bps(port_creep_bps)}`) | "
            f"Savings `{_fmt_usd(rep.get('total_savings_usd', 0.0))}`"
        ),
        (
            f"- **Recoverable Exposure**: Overcharge `{_fmt_usd(rep.get('total_overcharge_usd', 0.0))}` + "
            f"Defect Loss `{_fmt_usd(rep.get('total_defect_loss_usd', 0.0))}` = "
            f"**`{_fmt_usd(rep.get('total_recoverable_usd', 0.0))}`**"
        ),
        f"- **Conservation Proofs**: Cost-Creep {creep_badge} | Scorecard {score_badge}",
    ]

    lines.extend(["", "### Supplier Performance & Cost-Creep Scorecard", ""])
    if not suppliers:
        lines.append("_No supplier purchase orders observed._")
    else:
        lines.extend(
            [
                (
                    "| Supplier | Name | POs | OTIF % | Fill % | Defect % | Creep | "
                    "Contract | Actual | Overcharge | Defect Loss | Recoverable | "
                    "Score (O/F/Q/C) | Grade | Verdict | Citations |"
                ),
                (
                    "| --- | --- | ---: | ---: | ---: | ---: | ---: | "
                    "---: | ---: | ---: | ---: | ---: | --- | :---: | --- | --- |"
                ),
            ]
        )
        for s in suppliers:
            sup_id = _md_escape(s.get("supplier_id") or "")
            sup_name = _md_escape(s.get("supplier_name") or sup_id)
            s_pos = int(s.get("po_count", 0) or 0)
            otif_s = _fmt_pct(s.get("otif_pct", 0.0))
            fill_s = _fmt_pct(s.get("fill_rate_pct", 0.0))
            def_s = _fmt_pct(s.get("defect_rate_pct", 0.0), decimals=2)
            creep_s = _fmt_bps(int(s.get("cost_creep_bps", 0) or 0))
            con_s = _fmt_usd(s.get("total_contract_spend_usd", 0.0))
            act_s = _fmt_usd(s.get("total_actual_spend_usd", 0.0))
            ovr_s = _fmt_usd(s.get("total_overcharge_usd", 0.0))
            dls_s = _fmt_usd(s.get("total_defect_loss_usd", 0.0))
            rec_s = _fmt_usd(s.get("recoverable_usd", 0.0))
            cpts = _as_dict(s.get("component_pts"))
            o_pt = int(cpts.get("otif", s.get("otif_pts", 0)) or 0)
            f_pt = int(cpts.get("fill_rate", s.get("fill_rate_pts", 0)) or 0)
            q_pt = int(cpts.get("quality", s.get("quality_pts", 0)) or 0)
            c_pt = int(cpts.get("cost_discipline", s.get("cost_discipline_pts", 0)) or 0)
            scr = int(s.get("score", 0) or 0)
            grd = _md_escape(s.get("grade") or "-")
            verdict = _md_escape(s.get("verdict") or "")
            cites = [str(x) for x in (s.get("citations") or [])]
            cite_s = ", ".join(f"`{_md_escape(x)}`" for x in cites[:4])
            if len(cites) > 4:
                cite_s += f" (+{len(cites) - 4})"
            lines.append(
                f"| `{sup_id}` | {sup_name} | {s_pos} | {otif_s} | {fill_s} | {def_s} | `{creep_s}` | "
                f"{con_s} | {act_s} | {ovr_s} | {dls_s} | **{rec_s}** | "
                f"**{scr}** (`{o_pt}/{f_pt}/{q_pt}/{c_pt}`) | `{grd}` | `{verdict}` | "
                f"{cite_s or '_n/a_'} |"
            )

    lines.extend(["", "### Prioritized Supplier Action Queue", ""])
    if not actions:
        lines.append(
            "_No supplier remediations required — all active suppliers meet SLA & contract guardrails._"
        )
    else:
        lines.extend(
            [
                (
                    "| Priority | Action | Supplier | Score | Overcharge | Defect Loss | "
                    "Recoverable | Recommendation | Citations |"
                ),
                "| ---: | --- | --- | :---: | ---: | ---: | ---: | --- | --- |",
            ]
        )
        for a in actions:
            prio = int(a.get("priority", 0) or 0)
            atype = _md_escape(a.get("action_type") or "")
            sup_id = _md_escape(a.get("supplier_id") or "")
            scr = int(a.get("score", 0) or 0)
            grd = _md_escape(a.get("grade") or "-")
            ovr_s = _fmt_usd(a.get("overcharge_usd", 0.0))
            dls_s = _fmt_usd(a.get("defect_loss_usd", 0.0))
            rec_s = _fmt_usd(a.get("recoverable_usd", 0.0))
            rec_text = _md_escape(a.get("recommended_action") or "")
            cites = [str(x) for x in (a.get("citations") or [])]
            cite_s = ", ".join(f"`{_md_escape(x)}`" for x in cites[:4])
            if len(cites) > 4:
                cite_s += f" (+{len(cites) - 4})"
            lines.append(
                f"| {prio} | `{atype}` | `{sup_id}` | `{scr} ({grd})` | {ovr_s} | {dls_s} | "
                f"**{rec_s}** | {rec_text} | {cite_s or '_n/a_'} |"
            )

    return "\n".join(lines).rstrip() + "\n"


__all__ = [
    "SUPPLIER_SCHEMA_VERSION",
    "SCORE_WEIGHTS",
    "SUPPLIER_GRADES",
    "SUPPLIER_VERDICTS",
    "SUPPLIER_AUDIT_STATUSES",
    "make_demo_supplier_pos",
    "audit_supplier_scorecards",
    "render_supplier_terminal",
    "render_supplier_markdown",
]
