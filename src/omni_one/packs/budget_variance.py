"""
FP&A Operating Budget-vs-Actuals, Price/Volume Variance & Full-Year Reforecast Engine (`budget-1.0`).
=====================================================================================================
Pure deterministic, stdlib-only, offline, $0 exact-`Decimal` integer-cent FP&A variance
analysis and reforecasting engine built for DTC / omnichannel operators and CFOs.

Computes exact `decimal.Decimal` integer-cent (`ROUND_HALF_UP`) operating variance analysis:
  1. Line-Item Operating Budget-vs-Actuals (BvA) & Favorable/Unfavorable Classification:
       - `raw_variance_cents = ytd_actual_cents - ytd_budget_cents`
       - `kind == "REVENUE"`: `net_income_impact_cents = ytd_actual_cents - ytd_budget_cents`
       - `kind == "EXPENSE"`: `net_income_impact_cents = ytd_budget_cents - ytd_actual_cents`
       - `direction`: `"FAVORABLE"` (> 0), `"UNFAVORABLE"` (< 0), `"ON_BUDGET"` (== 0)
       - `full_year_budget_cents = ytd_budget_cents + remaining_budget_cents`
       - `full_year_reforecast_cents = ytd_actual_cents + remaining_budget_cents`
       - Materiality flag: `abs(variance_pct) >= material_threshold_pct` (when budget > 0,
         or `ytd_actual_cents > 0` when budget == 0).
  2. P&L Totals & Full-Year Reforecast Bridge:
       - Exact YTD Budget vs. Actual Revenue, Expenses, and Net Income
       - Full-Year Budget Net Income vs. Full-Year Reforecast Net Income (`YTD Actual + Remaining Budget`)
  3. Exact SKU Price/Volume Variance Decomposition (`sku_pv`):
       - `budget_rev_cents = budget_units * budget_price_cents`
       - `actual_rev_cents = actual_units * actual_price_cents`
       - `total_variance_cents = actual_rev_cents - budget_rev_cents`
       - `volume_variance_cents = (actual_units - budget_units) * budget_price_cents`
       - `price_variance_cents = (actual_price_cents - budget_price_cents) * actual_units`
       - Exact algebraic identity: `volume_variance_cents + price_variance_cents == total_variance_cents`
  4. Exact 3-Way Mathematical Conservation Asserted Before Return (`0c` drift):
       - `sum(line["net_income_impact_cents"]) == net_income_variance_cents`
         (`variance_conservation_verified: True`)
       - `total_volume_variance_cents + total_price_variance_cents == total_sku_pv_variance_cents`
         (`pv_conservation_verified: True`)
       - `ytd_actual_net_income_cents + remaining_budget_net_income_cents == full_year_reforecast_net_income_cents`
         AND `full_year_reforecast_net_income_cents - full_year_budget_net_income_cents == net_income_variance_cents`
         (`reforecast_conservation_verified: True`)
  5. Ranked Material Variance Drivers with CFO Action Recommendations & `[bva:row]` Citations,
     plus crisp monospace Terminal and pipe-safe GitHub-flavored Markdown renderers.

Design guarantees:
- 100% exact `decimal.Decimal` integer-cent math (`ROUND_HALF_UP`): zero float drift.
- Pure sidecar: NEVER mutates caller `plan_data`, `lines`, `sku_pv`, or `report`.
- Strict input validation: rejects non-dict payloads, `NaN`/`Inf`/`bool`, negative
  units/prices/budgets/actuals, invalid line `kind`, and `material_threshold_pct < 0`.
- Zero third-party dependencies (Python stdlib only), zero LLM arithmetic, offline, $0,
  Python 3.10-3.12 compatible.
"""
from __future__ import annotations

import math
import random
from datetime import datetime, timezone
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation
from typing import Any

BUDGET_SCHEMA_VERSION = "budget-1.0"

LINE_KINDS: tuple[str, ...] = ("REVENUE", "EXPENSE")

LINE_CATEGORIES: tuple[str, ...] = (
    "REVENUE",
    "COGS",
    "OPEX",
    "BELOW_LINE",
)

VARIANCE_DIRECTIONS: tuple[str, ...] = (
    "FAVORABLE",
    "UNFAVORABLE",
    "ON_BUDGET",
)

BUDGET_STATUSES: tuple[str, ...] = (
    "NO_DATA",
    "BEATING_PLAN",
    "ON_PLAN",
    "BUDGET_OVERRUN_ALERT",
)

_ZERO = Decimal(0)
_ONE = Decimal(1)
_CENT = Decimal("0.01")
_HUNDRED = Decimal(100)
_DEFAULT_SHOP = "our shop"
_VALID_KINDS: frozenset[str] = frozenset(LINE_KINDS)


# ---------------------------------------------------------------------------
# Exact Decimal, Validation & Text Sanitization Helpers
# ---------------------------------------------------------------------------


def _as_dict(value: Any) -> dict[str, Any]:
    return value if isinstance(value, dict) else {}


def _clean_single_line(text: Any) -> str:
    return " ".join(str(text or "").replace("\r", " ").replace("\n", " ").split())


def _md_escape(text: Any) -> str:
    return _clean_single_line(text).replace("|", "\\|")


def _parse_strict_decimal(value: Any, name: str) -> Decimal:
    """Strictly parse a numeric scalar into a finite `Decimal`, rejecting bool/NaN/Inf."""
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
    else:
        raw = str(value).strip().replace(",", "")
        if raw.startswith("$"):
            raw = raw[1:].strip()
        elif raw.startswith("-$"):
            raw = "-" + raw[2:].strip()
        elif raw.startswith("+$"):
            raw = raw[2:].strip()
        if not raw:
            raise ValueError(f"{name} must be a finite number, got {value!r}")
        try:
            dec = Decimal(raw)
        except (InvalidOperation, ValueError) as exc:
            raise ValueError(f"{name} must be a finite number, got {value!r}") from exc
    if not dec.is_finite():
        raise ValueError(f"{name} must be finite, got {value!r}")
    return dec


def _parse_nonneg_int(
    value: Any,
    name: str,
    *,
    min_value: int = 0,
    max_value: int | None = None,
) -> int:
    """Strictly parse a finite whole integer within bounds, rejecting bool/NaN/Inf/fractional."""
    dec = _parse_strict_decimal(value, name)
    if dec != dec.to_integral_value():
        raise ValueError(f"{name} must be an integer, got {value!r}")
    val = int(dec)
    if val < min_value:
        raise ValueError(f"{name} must be >= {min_value}, got {value!r}")
    if max_value is not None and val > max_value:
        raise ValueError(f"{name} must be <= {max_value}, got {value!r}")
    return val


def _quantize_cent(value: Decimal) -> Decimal:
    q = value.quantize(_CENT, rounding=ROUND_HALF_UP)
    return _ZERO if q == _ZERO else q


def _to_cents(value: Decimal) -> int:
    return int(_quantize_cent(value) * _HUNDRED)


def _cents_to_usd(cents: int) -> float:
    if cents == 0:
        return 0.0
    return float(Decimal(cents) / _HUNDRED)


def _dec_to_float_2dp(value: Decimal) -> float:
    q = value.quantize(_CENT, rounding=ROUND_HALF_UP)
    return 0.0 if q == _ZERO else float(q)


def _fmt_usd(cents: int, *, signed: bool = False) -> str:
    abs_val = abs(Decimal(cents)) / _HUNDRED
    if signed:
        prefix = "+" if cents >= 0 else "-"
        return f"{prefix}${abs_val:,.2f}"
    prefix = "-" if cents < 0 else ""
    return f"{prefix}${abs_val:,.2f}"


def _fmt_pct(value: float | None, *, signed: bool = False) -> str:
    if value is None or not math.isfinite(value):
        return "N/A"
    if signed:
        return f"{value:+.2f}%"
    return f"{value:.2f}%"


def _cents_field(mapping: dict[str, Any], cents_key: str, usd_key: str) -> int:
    """Lenient cent extractor used exclusively by display renderers."""
    raw_cents = mapping.get(cents_key)
    if isinstance(raw_cents, int) and not isinstance(raw_cents, bool):
        return raw_cents
    raw_usd = mapping.get(usd_key, 0.0)
    try:
        return _to_cents(_parse_strict_decimal(raw_usd, usd_key))
    except ValueError:
        return 0


def _float_field(mapping: dict[str, Any], key: str) -> float | None:
    """Lenient finite float extractor used exclusively by display renderers."""
    raw = mapping.get(key)
    if raw is None or isinstance(raw, bool):
        return None
    if isinstance(raw, (int, float, Decimal)):
        num = float(raw)
        return num if math.isfinite(num) else None
    return None


def _parse_nonneg_money_cents(
    row: dict[str, Any],
    *,
    usd_key: str,
    cents_key: str,
    context: str,
    required: bool = False,
    default_cents: int = 0,
) -> int:
    """Strictly parse a non-negative monetary amount into exact integer cents."""
    if usd_key in row and row[usd_key] is not None:
        dec = _parse_strict_decimal(row[usd_key], f"{context}.{usd_key}")
        if dec < _ZERO:
            raise ValueError(f"{context}.{usd_key} must be >= 0, got {row[usd_key]!r}")
        return _to_cents(dec)
    if cents_key in row and row[cents_key] is not None:
        return _parse_nonneg_int(row[cents_key], f"{context}.{cents_key}", min_value=0)
    if required:
        raise ValueError(f"{context} requires '{usd_key}' or '{cents_key}'")
    return default_cents


def _classify_direction(impact_cents: int) -> str:
    if impact_cents > 0:
        return "FAVORABLE"
    if impact_cents < 0:
        return "UNFAVORABLE"
    return "ON_BUDGET"


def _build_cfo_action(
    *,
    name: str,
    kind: str,
    category: str,
    direction: str,
    net_income_impact_cents: int,
    variance_pct: float | None,
) -> str:
    """Produce a concise, actionable single-line CFO recommendation for a material driver."""
    impact_str = _fmt_usd(net_income_impact_cents, signed=True)
    pct_str = _fmt_pct(variance_pct, signed=True) if variance_pct is not None else "unbudgeted"
    lower_name = name.lower()

    if kind == "REVENUE":
        if direction == "UNFAVORABLE":
            return _clean_single_line(
                f"Revenue shortfall ({impact_str} NI impact, {pct_str} vs plan): audit SKU "
                "price/volume waterfall, tighten promo discount guardrails, and deploy Q4 retention offers."
            )
        return _clean_single_line(
            f"Revenue outperformance ({impact_str} NI impact, {pct_str} vs plan): verify net "
            "margin realization vs. discounting and protect safety stock on top-velocity SKUs."
        )

    if category == "COGS" or "cogs" in lower_name:
        if direction == "UNFAVORABLE":
            return _clean_single_line(
                f"COGS overrun ({impact_str} NI impact, {pct_str} vs plan): audit landed unit costs, "
                "freight/tariff surcharges, and SKU mix shift; renegotiate Q4 replenishment PO terms."
            )
        return _clean_single_line(
            f"COGS efficiency gain ({impact_str} NI impact, {pct_str} vs plan): lock supplier "
            "unit-cost savings into Q4 blanket POs and confirm standard-cost inventory valuation."
        )

    if category == "BELOW_LINE" or any(tok in lower_name for tok in ("tax", "interest", "deprec")):
        if direction == "UNFAVORABLE":
            return _clean_single_line(
                f"Below-line overrun on {name} ({impact_str} NI impact, {pct_str} vs plan): "
                "review debt service / interest exposure and quarterly tax provision schedule with CPA."
            )
        return _clean_single_line(
            f"Below-line variance on {name} ({impact_str} NI impact, {pct_str} vs plan): "
            "true up quarterly estimated tax installments and debt schedule to preserve Q4 cash."
        )

    # OPEX recommendations tailored by cost driver
    if direction == "UNFAVORABLE":
        if any(tok in lower_name for tok in ("market", "ad", "cac", "paid")):
            return _clean_single_line(
                f"Marketing overrun ({impact_str} NI impact, {pct_str} vs plan): enforce hard CAC/MER "
                "guardrails, pause negative-ROAS ad sets, and shift Q4 spend to high-LTV retention."
            )
        if any(tok in lower_name for tok in ("fulfill", "ship", "freight", "3pl", "logistics")):
            return _clean_single_line(
                f"Fulfillment overrun ({impact_str} NI impact, {pct_str} vs plan): audit carrier "
                "surcharges, dimensional weight cartons, and split shipments; renegotiate 3PL tiers."
            )
        if any(tok in lower_name for tok in ("payroll", "salary", "headcount", "ops", "labor")):
            return _clean_single_line(
                f"Payroll & ops overrun ({impact_str} NI impact, {pct_str} vs plan): review overtime "
                "and contractor spend vs. revenue per FTE; gate non-critical Q4 hiring."
            )
        return _clean_single_line(
            f"OpEx overrun on {name} ({impact_str} NI impact, {pct_str} vs plan): conduct vendor "
            "line-item audit and enforce Q4 zero-based budget caps."
        )

    return _clean_single_line(
        f"OpEx savings on {name} ({impact_str} NI impact, {pct_str} vs plan): bank recurring "
        "run-rate efficiencies into Q4 reforecast without under-resourcing peak fulfillment."
    )


# ---------------------------------------------------------------------------
# Deterministic Realistic Demo FP&A Operating Budget Plan Generator
# ---------------------------------------------------------------------------


def make_demo_budget_plan(
    seed: int = 42,
    shop: str = "our shop",
) -> dict[str, Any]:
    """Return a deterministic FY 2026 YTD Q3 (9-month) DTC operating budget plan.

    Seed `42` returns the canonical 8-line P&L and 4-SKU price/volume dataset where:
      - Net Revenue beats YTD budget (`$1,264,850.00` actual vs. `$1,200,000.00` budget,
        `+$64,850.00` / `+5.40%`), decomposing cleanly across 4 flagship SKUs into
        `+$123,000.00` favorable volume expansion and `-$58,150.00` unfavorable price discounting.
      - Elevated Paid Marketing (`+19.50%`), Fulfillment & Shipping (`+11.50%`), and COGS
        (`+8.33%`) outweigh top-line gains and Software & Rent savings (`-7.00%`), compressing
        YTD Net Income to `$100,859.60` vs. `$116,280.00` budget (`-$15,420.40` / `-13.26%`,
        status `BUDGET_OVERRUN_ALERT`).
      - Full-Year Reforecast bridges `$170,392.00` FY budget Net Income to `$154,971.60`
        (`$100,859.60` YTD actual + `$54,112.00` Q4 remaining budget).

    Alternate integer seeds apply bounded deterministic jitter while preserving valid
    positive inputs, exact revenue/SKU tie-out, favorable volume expansion, and
    unfavorable price discounting.
    """
    if isinstance(seed, bool) or not isinstance(seed, int):
        raise ValueError(f"seed must be an integer, got {seed!r}")

    resolved_shop = _clean_single_line(shop) or _DEFAULT_SHOP

    if seed == 42:
        sku_specs: list[tuple[str, str, int, int, int, int, str]] = [
            ("SKU-TOTE-BLK", "Canvas Everyday Tote (Black)", 6_000, 7_400, 5_000, 4_700, "[pv:2]"),
            ("SKU-MUG-CER", "Stoneware Ceramic Mug (12oz)", 10_000, 11_500, 2_400, 2_250, "[pv:3]"),
            ("SKU-COFFEE-12OZ", "Single-Origin Whole Bean (12oz)", 14_000, 15_800, 2_000, 2_050, "[pv:4]"),
            ("SKU-HOODIE-M", "Heavyweight Fleece Hoodie (M)", 4_000, 3_800, 9_500, 8_800, "[pv:5]"),
        ]
        rev_rem_c = 48_000_000

        cogs_b_c, cogs_a_c, cogs_rem_c = 43_200_000, 46_800_000, 17_280_000
        fulfill_b_c, fulfill_a_c, fulfill_rem_c = 10_800_000, 12_042_000, 4_500_000
        mkt_b_c, mkt_a_c, mkt_rem_c = 22_800_000, 27_246_000, 9_600_000
        pay_b_c, pay_a_c, pay_rem_c = 19_800_000, 19_404_000, 6_800_000
        soft_b_c, soft_a_c, soft_rem_c = 5_400_000, 5_022_000, 1_800_000
        dep_b_c, dep_a_c, dep_rem_c = 2_700_000, 2_700_000, 900_000
        tax_b_c, tax_a_c, tax_rem_c = 3_672_000, 3_185_040, 1_708_800
    else:
        rng = random.Random(seed)
        sku_specs = [
            (
                "SKU-TOTE-BLK",
                "Canvas Everyday Tote (Black)",
                6_000 + rng.randint(-500, 700),
                7_400 + rng.randint(-300, 800),
                5_000 + rng.randint(-200, 300),
                4_700 + rng.randint(-250, -50),
                "[pv:2]",
            ),
            (
                "SKU-MUG-CER",
                "Stoneware Ceramic Mug (12oz)",
                10_000 + rng.randint(-800, 900),
                11_500 + rng.randint(-400, 1_000),
                2_400 + rng.randint(-100, 200),
                2_250 + rng.randint(-150, -25),
                "[pv:3]",
            ),
            (
                "SKU-COFFEE-12OZ",
                "Single-Origin Whole Bean (12oz)",
                14_000 + rng.randint(-1_000, 1_200),
                15_800 + rng.randint(-500, 1_400),
                2_000 + rng.randint(-100, 150),
                2_050 + rng.randint(25, 125),
                "[pv:4]",
            ),
            (
                "SKU-HOODIE-M",
                "Heavyweight Fleece Hoodie (M)",
                4_000 + rng.randint(-300, 400),
                3_800 + rng.randint(-350, 150),
                9_500 + rng.randint(-300, 400),
                8_800 + rng.randint(-500, -100),
                "[pv:5]",
            ),
        ]
        # Ensure favorable net volume expansion and unfavorable net price discounting for all seeds
        sku_vol_check = sum((au - bu) * bp for _, _, bu, au, bp, _, _ in sku_specs)
        if sku_vol_check <= 0:
            sku0 = sku_specs[0]
            boost = (abs(sku_vol_check) // sku0[4]) + 300
            sku_specs[0] = (sku0[0], sku0[1], sku0[2], sku0[3] + boost, sku0[4], sku0[5], sku0[6])
        sku_price_check = sum((ap - bp) * au for _, _, _, au, bp, ap, _ in sku_specs)
        if sku_price_check >= 0:
            sku3 = sku_specs[3]
            cut = (sku_price_check // max(1, sku3[3])) + 200
            new_ap = max(1_000, sku3[5] - cut)
            sku_specs[3] = (sku3[0], sku3[1], sku3[2], sku3[3], sku3[4], new_ap, sku3[6])

        rev_b_tmp = sum(bu * bp for _, _, bu, _, bp, _, _ in sku_specs)
        rev_a_tmp = sum(au * ap for _, _, _, au, _, ap, _ in sku_specs)
        rev_rem_c = int(
            (Decimal(rev_b_tmp) * Decimal("0.40")).quantize(_ONE, rounding=ROUND_HALF_UP)
        )

        cogs_b_c = int((Decimal(rev_b_tmp) * Decimal("0.36")).quantize(_ONE, rounding=ROUND_HALF_UP))
        cogs_a_c = int(
            (Decimal(rev_a_tmp) * Decimal(rng.randint(365, 385)) / Decimal(1000)).quantize(
                _ONE, rounding=ROUND_HALF_UP
            )
        )
        cogs_rem_c = int((Decimal(rev_rem_c) * Decimal("0.36")).quantize(_ONE, rounding=ROUND_HALF_UP))

        fulfill_b_c = int(
            (Decimal(rev_b_tmp) * Decimal("0.09")).quantize(_ONE, rounding=ROUND_HALF_UP)
        )
        fulfill_a_c = int(
            (Decimal(fulfill_b_c) * Decimal(rng.randint(108, 116)) / Decimal(100)).quantize(
                _ONE, rounding=ROUND_HALF_UP
            )
        )
        fulfill_rem_c = int(
            (Decimal(rev_rem_c) * Decimal("0.095")).quantize(_ONE, rounding=ROUND_HALF_UP)
        )

        mkt_b_c = int((Decimal(rev_b_tmp) * Decimal("0.19")).quantize(_ONE, rounding=ROUND_HALF_UP))
        mkt_a_c = int(
            (Decimal(mkt_b_c) * Decimal(rng.randint(112, 124)) / Decimal(100)).quantize(
                _ONE, rounding=ROUND_HALF_UP
            )
        )
        mkt_rem_c = int((Decimal(rev_rem_c) * Decimal("0.20")).quantize(_ONE, rounding=ROUND_HALF_UP))

        pay_b_c = 19_800_000 + rng.randint(-800_000, 1_200_000)
        pay_a_c = pay_b_c + rng.randint(-600_000, 300_000)
        pay_rem_c = 6_800_000 + rng.randint(-300_000, 400_000)

        soft_b_c = 5_400_000 + rng.randint(-300_000, 400_000)
        soft_a_c = max(1_000_000, soft_b_c - rng.randint(250_000, 500_000))
        soft_rem_c = 1_800_000 + rng.randint(-100_000, 150_000)

        dep_b_c = 2_700_000 + rng.randint(-200_000, 250_000)
        dep_a_c = dep_b_c
        dep_rem_c = 900_000 + rng.randint(-50_000, 100_000)

        ebt_b_c = max(0, rev_b_tmp - (cogs_b_c + fulfill_b_c + mkt_b_c + pay_b_c + soft_b_c + dep_b_c))
        ebt_a_c = max(0, rev_a_tmp - (cogs_a_c + fulfill_a_c + mkt_a_c + pay_a_c + soft_a_c + dep_a_c))
        ebt_rem_c = max(
            0, rev_rem_c - (cogs_rem_c + fulfill_rem_c + mkt_rem_c + pay_rem_c + soft_rem_c + dep_rem_c)
        )
        tax_b_c = int((Decimal(ebt_b_c) * Decimal("0.24")).quantize(_ONE, rounding=ROUND_HALF_UP))
        tax_a_c = int((Decimal(ebt_a_c) * Decimal("0.24")).quantize(_ONE, rounding=ROUND_HALF_UP))
        tax_rem_c = int(
            (Decimal(ebt_rem_c) * Decimal("0.24")).quantize(_ONE, rounding=ROUND_HALF_UP)
        )

    rev_b_c = sum(bu * bp for _, _, bu, _, bp, _, _ in sku_specs)
    rev_a_c = sum(au * ap for _, _, _, au, _, ap, _ in sku_specs)

    lines: list[dict[str, Any]] = [
        {
            "line_id": "REV-NET",
            "name": "Net Revenue",
            "kind": "REVENUE",
            "category": "REVENUE",
            "ytd_budget_usd": _cents_to_usd(rev_b_c),
            "ytd_actual_usd": _cents_to_usd(rev_a_c),
            "remaining_budget_usd": _cents_to_usd(rev_rem_c),
            "citation": "[bva:2]",
        },
        {
            "line_id": "EXP-COGS",
            "name": "COGS",
            "kind": "EXPENSE",
            "category": "COGS",
            "ytd_budget_usd": _cents_to_usd(cogs_b_c),
            "ytd_actual_usd": _cents_to_usd(cogs_a_c),
            "remaining_budget_usd": _cents_to_usd(cogs_rem_c),
            "citation": "[bva:3]",
        },
        {
            "line_id": "EXP-FULFILL",
            "name": "Fulfillment & Shipping",
            "kind": "EXPENSE",
            "category": "OPEX",
            "ytd_budget_usd": _cents_to_usd(fulfill_b_c),
            "ytd_actual_usd": _cents_to_usd(fulfill_a_c),
            "remaining_budget_usd": _cents_to_usd(fulfill_rem_c),
            "citation": "[bva:4]",
        },
        {
            "line_id": "EXP-MKT",
            "name": "Paid Marketing",
            "kind": "EXPENSE",
            "category": "OPEX",
            "ytd_budget_usd": _cents_to_usd(mkt_b_c),
            "ytd_actual_usd": _cents_to_usd(mkt_a_c),
            "remaining_budget_usd": _cents_to_usd(mkt_rem_c),
            "citation": "[bva:5]",
        },
        {
            "line_id": "EXP-PAYROLL",
            "name": "Payroll & Ops",
            "kind": "EXPENSE",
            "category": "OPEX",
            "ytd_budget_usd": _cents_to_usd(pay_b_c),
            "ytd_actual_usd": _cents_to_usd(pay_a_c),
            "remaining_budget_usd": _cents_to_usd(pay_rem_c),
            "citation": "[bva:6]",
        },
        {
            "line_id": "EXP-SOFT-RENT",
            "name": "Software & Rent",
            "kind": "EXPENSE",
            "category": "OPEX",
            "ytd_budget_usd": _cents_to_usd(soft_b_c),
            "ytd_actual_usd": _cents_to_usd(soft_a_c),
            "remaining_budget_usd": _cents_to_usd(soft_rem_c),
            "citation": "[bva:7]",
        },
        {
            "line_id": "EXP-DEP-INT",
            "name": "Depreciation & Interest",
            "kind": "EXPENSE",
            "category": "BELOW_LINE",
            "ytd_budget_usd": _cents_to_usd(dep_b_c),
            "ytd_actual_usd": _cents_to_usd(dep_a_c),
            "remaining_budget_usd": _cents_to_usd(dep_rem_c),
            "citation": "[bva:8]",
        },
        {
            "line_id": "EXP-TAX",
            "name": "Income Tax",
            "kind": "EXPENSE",
            "category": "BELOW_LINE",
            "ytd_budget_usd": _cents_to_usd(tax_b_c),
            "ytd_actual_usd": _cents_to_usd(tax_a_c),
            "remaining_budget_usd": _cents_to_usd(tax_rem_c),
            "citation": "[bva:9]",
        },
    ]

    sku_pv: list[dict[str, Any]] = [
        {
            "sku": sku,
            "name": name,
            "budget_units": b_units,
            "actual_units": a_units,
            "budget_price_usd": _cents_to_usd(b_price_c),
            "actual_price_usd": _cents_to_usd(a_price_c),
            "citation": citation,
        }
        for sku, name, b_units, a_units, b_price_c, a_price_c, citation in sku_specs
    ]

    return {
        "shop": resolved_shop,
        "fiscal_year": 2026,
        "period_label": "2026-YTD-Q3",
        "completed_months": 9,
        "lines": lines,
        "sku_pv": sku_pv,
    }


# ---------------------------------------------------------------------------
# Core FP&A Budget-vs-Actuals, Price/Volume & Reforecast Engine
# ---------------------------------------------------------------------------


def analyze_budget_variance(
    plan_data: dict[str, Any],
    *,
    material_threshold_pct: float = 5.0,
    shop: str | None = None,
) -> dict[str, Any]:
    """Analyze operating Budget-vs-Actuals, SKU Price/Volume variance, and FY reforecast.

    Pure sidecar: NEVER mutates `plan_data`, its `lines`, or `sku_pv`. Performs exact
    `Decimal` integer-cent accounting (`ROUND_HALF_UP`), asserts all 3 conservation
    identities to `0c` drift before returning, ranks material variance drivers with
    CFO action recommendations, and never emits `NaN` or `Inf`.
    """
    if not isinstance(plan_data, dict):
        raise ValueError(f"plan_data must be a dict, got {type(plan_data).__name__}")

    threshold_dec = _parse_strict_decimal(material_threshold_pct, "material_threshold_pct")
    if threshold_dec < _ZERO:
        raise ValueError(
            f"material_threshold_pct must be >= 0, got {material_threshold_pct!r}"
        )
    threshold_pct = _dec_to_float_2dp(threshold_dec)

    resolved_shop = _clean_single_line(
        shop if shop is not None else plan_data.get("shop")
    ) or _DEFAULT_SHOP

    raw_fy = plan_data.get("fiscal_year")
    if raw_fy is None:
        fiscal_year = datetime.now(timezone.utc).year
    else:
        fiscal_year = _parse_nonneg_int(raw_fy, "plan_data.fiscal_year", min_value=1)

    period_label = (
        _clean_single_line(plan_data.get("period_label")) or f"{fiscal_year}-YTD"
    )

    raw_months = plan_data.get("completed_months")
    if raw_months is None:
        completed_months: int | None = None
    else:
        completed_months = _parse_nonneg_int(
            raw_months, "plan_data.completed_months", min_value=0, max_value=12
        )

    raw_lines = plan_data.get("lines")
    if raw_lines is None:
        line_rows: list[Any] = []
    elif isinstance(raw_lines, (list, tuple)):
        line_rows = list(raw_lines)
    else:
        raise ValueError(
            f"plan_data.lines must be a list of line dicts, got {type(raw_lines).__name__}"
        )

    raw_sku_pv = plan_data.get("sku_pv")
    if raw_sku_pv is None:
        sku_rows: list[Any] = []
    elif isinstance(raw_sku_pv, (list, tuple)):
        sku_rows = list(raw_sku_pv)
    else:
        raise ValueError(
            f"plan_data.sku_pv must be a list of SKU dicts, got {type(raw_sku_pv).__name__}"
        )

    # 1. Line-Item BvA, Direction, Materiality & Full-Year Reforecast
    line_results: list[dict[str, Any]] = []
    cat_agg: dict[str, dict[str, int]] = {}
    cat_order: list[str] = list(LINE_CATEGORIES)

    ytd_budget_rev_c = 0
    ytd_actual_rev_c = 0
    rem_budget_rev_c = 0
    ytd_budget_exp_c = 0
    ytd_actual_exp_c = 0
    rem_budget_exp_c = 0

    for idx, item in enumerate(line_rows):
        ctx = f"lines[{idx}]"
        if not isinstance(item, dict):
            raise ValueError(f"{ctx} must be a dict, got {type(item).__name__}")

        raw_kind = item.get("kind")
        if not isinstance(raw_kind, str):
            raise ValueError(f"{ctx}.kind must be 'REVENUE' or 'EXPENSE', got {raw_kind!r}")
        kind = _clean_single_line(raw_kind).upper()
        if kind not in _VALID_KINDS:
            raise ValueError(f"{ctx}.kind must be 'REVENUE' or 'EXPENSE', got {raw_kind!r}")

        line_id = _clean_single_line(item.get("line_id") or "") or f"LINE-{idx + 1:03d}"
        name = _clean_single_line(item.get("name") or "") or line_id

        raw_category = item.get("category")
        if raw_category is None or (isinstance(raw_category, str) and not raw_category.strip()):
            category = "REVENUE" if kind == "REVENUE" else "OPEX"
        elif isinstance(raw_category, str):
            category = _clean_single_line(raw_category).upper()
        else:
            raise ValueError(f"{ctx}.category must be a string, got {raw_category!r}")

        ytd_b_c = _parse_nonneg_money_cents(
            item,
            usd_key="ytd_budget_usd",
            cents_key="ytd_budget_cents",
            context=ctx,
            required=False,
            default_cents=0,
        )
        ytd_a_c = _parse_nonneg_money_cents(
            item,
            usd_key="ytd_actual_usd",
            cents_key="ytd_actual_cents",
            context=ctx,
            required=False,
            default_cents=0,
        )
        rem_b_c = _parse_nonneg_money_cents(
            item,
            usd_key="remaining_budget_usd",
            cents_key="remaining_budget_cents",
            context=ctx,
            required=False,
            default_cents=0,
        )

        raw_var_c = ytd_a_c - ytd_b_c
        if kind == "REVENUE":
            ni_impact_c = ytd_a_c - ytd_b_c
            ytd_budget_rev_c += ytd_b_c
            ytd_actual_rev_c += ytd_a_c
            rem_budget_rev_c += rem_b_c
        else:
            ni_impact_c = ytd_b_c - ytd_a_c
            ytd_budget_exp_c += ytd_b_c
            ytd_actual_exp_c += ytd_a_c
            rem_budget_exp_c += rem_b_c

        direction = _classify_direction(ni_impact_c)
        fy_budget_c = ytd_b_c + rem_b_c
        fy_reforecast_c = ytd_a_c + rem_b_c

        variance_pct: float | None
        if ytd_b_c > 0:
            var_pct_dec = (Decimal(raw_var_c) * _HUNDRED) / Decimal(ytd_b_c)
            variance_pct = _dec_to_float_2dp(var_pct_dec)
            is_material = abs(var_pct_dec) >= threshold_dec
        else:
            variance_pct = None
            is_material = ytd_a_c > 0

        citation = _clean_single_line(item.get("citation") or "") or f"[bva:{idx + 2}]"

        if category not in cat_agg:
            cat_agg[category] = {
                "line_count": 0,
                "ytd_budget_cents": 0,
                "ytd_actual_cents": 0,
                "remaining_budget_cents": 0,
                "raw_variance_cents": 0,
                "net_income_impact_cents": 0,
                "full_year_budget_cents": 0,
                "full_year_reforecast_cents": 0,
            }
            if category not in cat_order:
                cat_order.append(category)
        bucket = cat_agg[category]
        bucket["line_count"] += 1
        bucket["ytd_budget_cents"] += ytd_b_c
        bucket["ytd_actual_cents"] += ytd_a_c
        bucket["remaining_budget_cents"] += rem_b_c
        bucket["raw_variance_cents"] += raw_var_c
        bucket["net_income_impact_cents"] += ni_impact_c
        bucket["full_year_budget_cents"] += fy_budget_c
        bucket["full_year_reforecast_cents"] += fy_reforecast_c

        line_results.append(
            {
                "line_id": line_id,
                "name": name,
                "kind": kind,
                "category": category,
                "ytd_budget_cents": ytd_b_c,
                "ytd_budget_usd": _cents_to_usd(ytd_b_c),
                "ytd_actual_cents": ytd_a_c,
                "ytd_actual_usd": _cents_to_usd(ytd_a_c),
                "remaining_budget_cents": rem_b_c,
                "remaining_budget_usd": _cents_to_usd(rem_b_c),
                "raw_variance_cents": raw_var_c,
                "raw_variance_usd": _cents_to_usd(raw_var_c),
                "variance_pct": variance_pct,
                "net_income_impact_cents": ni_impact_c,
                "net_income_impact_usd": _cents_to_usd(ni_impact_c),
                "direction": direction,
                "full_year_budget_cents": fy_budget_c,
                "full_year_budget_usd": _cents_to_usd(fy_budget_c),
                "full_year_reforecast_cents": fy_reforecast_c,
                "full_year_reforecast_usd": _cents_to_usd(fy_reforecast_c),
                "is_material": is_material,
                "citation": citation,
            }
        )

    # 2. P&L Totals & Full-Year Reforecast
    ytd_rev_var_c = ytd_actual_rev_c - ytd_budget_rev_c
    ytd_rev_var_pct: float | None = (
        _dec_to_float_2dp((Decimal(ytd_rev_var_c) * _HUNDRED) / Decimal(ytd_budget_rev_c))
        if ytd_budget_rev_c > 0
        else None
    )

    ytd_exp_var_c = ytd_actual_exp_c - ytd_budget_exp_c
    ytd_exp_var_pct: float | None = (
        _dec_to_float_2dp((Decimal(ytd_exp_var_c) * _HUNDRED) / Decimal(ytd_budget_exp_c))
        if ytd_budget_exp_c > 0
        else None
    )

    ytd_budget_ni_c = ytd_budget_rev_c - ytd_budget_exp_c
    ytd_actual_ni_c = ytd_actual_rev_c - ytd_actual_exp_c
    net_income_var_c = ytd_actual_ni_c - ytd_budget_ni_c

    ni_var_pct_dec: Decimal | None
    net_income_var_pct: float | None
    if ytd_budget_ni_c != 0:
        ni_var_pct_dec = (Decimal(net_income_var_c) * _HUNDRED) / Decimal(abs(ytd_budget_ni_c))
        net_income_var_pct = _dec_to_float_2dp(ni_var_pct_dec)
    else:
        ni_var_pct_dec = None
        net_income_var_pct = None

    ytd_budget_net_margin_pct: float | None = (
        _dec_to_float_2dp((Decimal(ytd_budget_ni_c) * _HUNDRED) / Decimal(ytd_budget_rev_c))
        if ytd_budget_rev_c > 0
        else None
    )
    ytd_actual_net_margin_pct: float | None = (
        _dec_to_float_2dp((Decimal(ytd_actual_ni_c) * _HUNDRED) / Decimal(ytd_actual_rev_c))
        if ytd_actual_rev_c > 0
        else None
    )
    if ytd_budget_net_margin_pct is not None and ytd_actual_net_margin_pct is not None:
        ytd_net_margin_var_pp: float | None = _dec_to_float_2dp(
            Decimal(str(ytd_actual_net_margin_pct)) - Decimal(str(ytd_budget_net_margin_pct))
        )
    else:
        ytd_net_margin_var_pp = None

    rem_budget_ni_c = rem_budget_rev_c - rem_budget_exp_c
    fy_budget_rev_c = ytd_budget_rev_c + rem_budget_rev_c
    fy_reforecast_rev_c = ytd_actual_rev_c + rem_budget_rev_c
    fy_budget_exp_c = ytd_budget_exp_c + rem_budget_exp_c
    fy_reforecast_exp_c = ytd_actual_exp_c + rem_budget_exp_c
    fy_budget_ni_c = fy_budget_rev_c - fy_budget_exp_c
    fy_reforecast_ni_c = fy_reforecast_rev_c - fy_reforecast_exp_c

    category_summary: list[dict[str, Any]] = []
    for cat_key in cat_order:
        if cat_key not in cat_agg:
            continue
        c_row = cat_agg[cat_key]
        c_b = c_row["ytd_budget_cents"]
        c_a = c_row["ytd_actual_cents"]
        c_raw = c_row["raw_variance_cents"]
        c_imp = c_row["net_income_impact_cents"]
        c_var_pct = (
            _dec_to_float_2dp((Decimal(c_raw) * _HUNDRED) / Decimal(c_b))
            if c_b > 0
            else None
        )
        category_summary.append(
            {
                "category": cat_key,
                "line_count": c_row["line_count"],
                "ytd_budget_cents": c_b,
                "ytd_budget_usd": _cents_to_usd(c_b),
                "ytd_actual_cents": c_a,
                "ytd_actual_usd": _cents_to_usd(c_a),
                "remaining_budget_cents": c_row["remaining_budget_cents"],
                "remaining_budget_usd": _cents_to_usd(c_row["remaining_budget_cents"]),
                "raw_variance_cents": c_raw,
                "raw_variance_usd": _cents_to_usd(c_raw),
                "variance_pct": c_var_pct,
                "net_income_impact_cents": c_imp,
                "net_income_impact_usd": _cents_to_usd(c_imp),
                "direction": _classify_direction(c_imp),
                "full_year_budget_cents": c_row["full_year_budget_cents"],
                "full_year_budget_usd": _cents_to_usd(c_row["full_year_budget_cents"]),
                "full_year_reforecast_cents": c_row["full_year_reforecast_cents"],
                "full_year_reforecast_usd": _cents_to_usd(c_row["full_year_reforecast_cents"]),
            }
        )

    # 3. Exact SKU Price/Volume Variance Decomposition
    sku_pv_results: list[dict[str, Any]] = []
    for idx, item in enumerate(sku_rows):
        ctx = f"sku_pv[{idx}]"
        if not isinstance(item, dict):
            raise ValueError(f"{ctx} must be a dict, got {type(item).__name__}")

        sku = _clean_single_line(item.get("sku") or "") or f"SKU-{idx + 1:03d}"
        sku_name = _clean_single_line(item.get("name") or "") or sku
        budget_units = _parse_nonneg_int(
            item.get("budget_units", 0), f"{ctx}.budget_units", min_value=0
        )
        actual_units = _parse_nonneg_int(
            item.get("actual_units", 0), f"{ctx}.actual_units", min_value=0
        )
        budget_price_c = _parse_nonneg_money_cents(
            item,
            usd_key="budget_price_usd",
            cents_key="budget_price_cents",
            context=ctx,
            required=False,
            default_cents=0,
        )
        actual_price_c = _parse_nonneg_money_cents(
            item,
            usd_key="actual_price_usd",
            cents_key="actual_price_cents",
            context=ctx,
            required=False,
            default_cents=0,
        )
        citation = _clean_single_line(item.get("citation") or "") or f"[pv:{idx + 2}]"

        budget_rev_c = budget_units * budget_price_c
        actual_rev_c = actual_units * actual_price_c
        total_var_c = actual_rev_c - budget_rev_c
        vol_var_c = (actual_units - budget_units) * budget_price_c
        price_var_c = (actual_price_c - budget_price_c) * actual_units

        if vol_var_c + price_var_c != total_var_c:
            raise AssertionError(
                f"SKU {sku} PV identity violated: {vol_var_c} + {price_var_c} != {total_var_c}"
            )

        sku_var_pct = (
            _dec_to_float_2dp((Decimal(total_var_c) * _HUNDRED) / Decimal(budget_rev_c))
            if budget_rev_c > 0
            else None
        )

        sku_pv_results.append(
            {
                "sku": sku,
                "name": sku_name,
                "budget_units": budget_units,
                "actual_units": actual_units,
                "unit_variance": actual_units - budget_units,
                "budget_price_cents": budget_price_c,
                "budget_price_usd": _cents_to_usd(budget_price_c),
                "actual_price_cents": actual_price_c,
                "actual_price_usd": _cents_to_usd(actual_price_c),
                "price_delta_cents": actual_price_c - budget_price_c,
                "price_delta_usd": _cents_to_usd(actual_price_c - budget_price_c),
                "budget_rev_cents": budget_rev_c,
                "budget_rev_usd": _cents_to_usd(budget_rev_c),
                "actual_rev_cents": actual_rev_c,
                "actual_rev_usd": _cents_to_usd(actual_rev_c),
                "volume_variance_cents": vol_var_c,
                "volume_variance_usd": _cents_to_usd(vol_var_c),
                "volume_direction": _classify_direction(vol_var_c),
                "price_variance_cents": price_var_c,
                "price_variance_usd": _cents_to_usd(price_var_c),
                "price_direction": _classify_direction(price_var_c),
                "total_variance_cents": total_var_c,
                "total_variance_usd": _cents_to_usd(total_var_c),
                "total_variance_pct": sku_var_pct,
                "direction": _classify_direction(total_var_c),
                "citation": citation,
            }
        )

    total_sku_budget_rev_c = sum(int(s["budget_rev_cents"]) for s in sku_pv_results)
    total_sku_actual_rev_c = sum(int(s["actual_rev_cents"]) for s in sku_pv_results)
    total_vol_var_c = sum(int(s["volume_variance_cents"]) for s in sku_pv_results)
    total_price_var_c = sum(int(s["price_variance_cents"]) for s in sku_pv_results)
    total_sku_pv_var_c = sum(int(s["total_variance_cents"]) for s in sku_pv_results)

    # 4. EXACT 3-WAY MATHEMATICAL CONSERVATION ASSERTED BEFORE RETURN (0c drift)
    sum_line_ni_impact_c = sum(int(line["net_income_impact_cents"]) for line in line_results)
    if sum_line_ni_impact_c != net_income_var_c:
        raise AssertionError(
            "Variance conservation violated: "
            f"sum(net_income_impact_cents)={sum_line_ni_impact_c} != {net_income_var_c}"
        )
    variance_conservation_verified = True

    if (
        total_vol_var_c + total_price_var_c != total_sku_pv_var_c
        or total_sku_actual_rev_c - total_sku_budget_rev_c != total_sku_pv_var_c
    ):
        raise AssertionError(
            "Price/Volume conservation violated: "
            f"vol({total_vol_var_c}) + price({total_price_var_c}) != {total_sku_pv_var_c}"
        )
    pv_conservation_verified = True

    if (
        ytd_actual_ni_c + rem_budget_ni_c != fy_reforecast_ni_c
        or fy_reforecast_ni_c - fy_budget_ni_c != net_income_var_c
    ):
        raise AssertionError(
            "Reforecast conservation violated: "
            f"ytd_actual({ytd_actual_ni_c}) + rem({rem_budget_ni_c}) != fy_reforecast({fy_reforecast_ni_c}) "
            f"or fy_bridge({fy_reforecast_ni_c - fy_budget_ni_c}) != ni_var({net_income_var_c})"
        )
    reforecast_conservation_verified = True

    # 5. Material Variance Drivers (sorted by descending abs(net_income_impact_cents))
    material_lines = [line for line in line_results if bool(line["is_material"])]
    material_lines.sort(
        key=lambda line: (
            -abs(int(line["net_income_impact_cents"])),
            0 if line["direction"] == "UNFAVORABLE" else 1,
            str(line["line_id"]),
            str(line["name"]),
        )
    )

    material_drivers: list[dict[str, Any]] = []
    for rank, line in enumerate(material_lines, start=1):
        ni_imp_c = int(line["net_income_impact_cents"])
        var_pct_val = line["variance_pct"]
        action = _build_cfo_action(
            name=str(line["name"]),
            kind=str(line["kind"]),
            category=str(line["category"]),
            direction=str(line["direction"]),
            net_income_impact_cents=ni_imp_c,
            variance_pct=var_pct_val if isinstance(var_pct_val, float) else None,
        )
        material_drivers.append(
            {
                "rank": rank,
                "line_id": line["line_id"],
                "name": line["name"],
                "kind": line["kind"],
                "category": line["category"],
                "direction": line["direction"],
                "ytd_budget_cents": line["ytd_budget_cents"],
                "ytd_budget_usd": line["ytd_budget_usd"],
                "ytd_actual_cents": line["ytd_actual_cents"],
                "ytd_actual_usd": line["ytd_actual_usd"],
                "raw_variance_cents": line["raw_variance_cents"],
                "raw_variance_usd": line["raw_variance_usd"],
                "variance_pct": line["variance_pct"],
                "net_income_impact_cents": ni_imp_c,
                "net_income_impact_usd": line["net_income_impact_usd"],
                "recommended_action": action,
                "citation": line["citation"],
            }
        )

    # 6. Overall Plan Status & Executive Summary
    favorable_line_count = sum(1 for line in line_results if line["direction"] == "FAVORABLE")
    unfavorable_line_count = sum(1 for line in line_results if line["direction"] == "UNFAVORABLE")
    on_budget_line_count = sum(1 for line in line_results if line["direction"] == "ON_BUDGET")

    if not line_results:
        status = "NO_DATA"
    elif net_income_var_c < 0 and (
        ytd_budget_ni_c == 0
        or (ni_var_pct_dec is not None and abs(ni_var_pct_dec) >= threshold_dec)
        or any(d["direction"] == "UNFAVORABLE" for d in material_drivers)
    ):
        status = "BUDGET_OVERRUN_ALERT"
    elif net_income_var_c > 0 and (
        ytd_budget_ni_c == 0
        or (ni_var_pct_dec is not None and ni_var_pct_dec >= threshold_dec)
    ):
        status = "BEATING_PLAN"
    else:
        status = "ON_PLAN"

    reforecast_bridge: dict[str, Any] = {
        "full_year_budget_net_income_cents": fy_budget_ni_c,
        "full_year_budget_net_income_usd": _cents_to_usd(fy_budget_ni_c),
        "ytd_net_income_variance_cents": net_income_var_c,
        "ytd_net_income_variance_usd": _cents_to_usd(net_income_var_c),
        "ytd_actual_net_income_cents": ytd_actual_ni_c,
        "ytd_actual_net_income_usd": _cents_to_usd(ytd_actual_ni_c),
        "remaining_budget_net_income_cents": rem_budget_ni_c,
        "remaining_budget_net_income_usd": _cents_to_usd(rem_budget_ni_c),
        "full_year_reforecast_net_income_cents": fy_reforecast_ni_c,
        "full_year_reforecast_net_income_usd": _cents_to_usd(fy_reforecast_ni_c),
    }

    if status == "NO_DATA":
        summary = _clean_single_line(
            f"No budget lines provided for {resolved_shop} (FY{fiscal_year} {period_label}): "
            "YTD Net Income $0.00 | FY Reforecast $0.00 | 3-Way Conservation VERIFIED (0c)"
        )
    else:
        pv_clause = (
            f" | SKU PV: Vol {_fmt_usd(total_vol_var_c, signed=True)}, "
            f"Price {_fmt_usd(total_price_var_c, signed=True)}"
            if sku_pv_results
            else ""
        )
        summary = _clean_single_line(
            f"{resolved_shop} ({status}, {period_label}): "
            f"YTD Rev {_fmt_usd(ytd_actual_rev_c)} vs {_fmt_usd(ytd_budget_rev_c)} "
            f"({_fmt_usd(ytd_rev_var_c, signed=True)}) | "
            f"YTD NI {_fmt_usd(ytd_actual_ni_c)} vs {_fmt_usd(ytd_budget_ni_c)} "
            f"({_fmt_usd(net_income_var_c, signed=True)}, {_fmt_pct(net_income_var_pct, signed=True)}) | "
            f"FY Reforecast NI {_fmt_usd(fy_reforecast_ni_c)} vs {_fmt_usd(fy_budget_ni_c)}"
            f"{pv_clause} | Material Drivers: {len(material_drivers)}"
        )

    return {
        "schema_version": BUDGET_SCHEMA_VERSION,
        "shop": resolved_shop,
        "fiscal_year": fiscal_year,
        "period_label": period_label,
        "completed_months": completed_months,
        "material_threshold_pct": threshold_pct,
        "status": status,
        "line_count": len(line_results),
        "sku_count": len(sku_pv_results),
        "material_driver_count": len(material_drivers),
        "favorable_line_count": favorable_line_count,
        "unfavorable_line_count": unfavorable_line_count,
        "on_budget_line_count": on_budget_line_count,
        "ytd_budget_revenue_cents": ytd_budget_rev_c,
        "ytd_budget_revenue_usd": _cents_to_usd(ytd_budget_rev_c),
        "ytd_actual_revenue_cents": ytd_actual_rev_c,
        "ytd_actual_revenue_usd": _cents_to_usd(ytd_actual_rev_c),
        "ytd_revenue_variance_cents": ytd_rev_var_c,
        "ytd_revenue_variance_usd": _cents_to_usd(ytd_rev_var_c),
        "ytd_revenue_variance_pct": ytd_rev_var_pct,
        "ytd_budget_expense_cents": ytd_budget_exp_c,
        "ytd_budget_expense_usd": _cents_to_usd(ytd_budget_exp_c),
        "ytd_actual_expense_cents": ytd_actual_exp_c,
        "ytd_actual_expense_usd": _cents_to_usd(ytd_actual_exp_c),
        "ytd_expense_variance_cents": ytd_exp_var_c,
        "ytd_expense_variance_usd": _cents_to_usd(ytd_exp_var_c),
        "ytd_expense_variance_pct": ytd_exp_var_pct,
        "ytd_budget_net_income_cents": ytd_budget_ni_c,
        "ytd_budget_net_income_usd": _cents_to_usd(ytd_budget_ni_c),
        "ytd_actual_net_income_cents": ytd_actual_ni_c,
        "ytd_actual_net_income_usd": _cents_to_usd(ytd_actual_ni_c),
        "net_income_variance_cents": net_income_var_c,
        "net_income_variance_usd": _cents_to_usd(net_income_var_c),
        "net_income_variance_pct": net_income_var_pct,
        "ytd_budget_net_margin_pct": ytd_budget_net_margin_pct,
        "ytd_actual_net_margin_pct": ytd_actual_net_margin_pct,
        "ytd_net_margin_variance_pp": ytd_net_margin_var_pp,
        "remaining_budget_revenue_cents": rem_budget_rev_c,
        "remaining_budget_revenue_usd": _cents_to_usd(rem_budget_rev_c),
        "remaining_budget_expense_cents": rem_budget_exp_c,
        "remaining_budget_expense_usd": _cents_to_usd(rem_budget_exp_c),
        "remaining_budget_net_income_cents": rem_budget_ni_c,
        "remaining_budget_net_income_usd": _cents_to_usd(rem_budget_ni_c),
        "full_year_budget_revenue_cents": fy_budget_rev_c,
        "full_year_budget_revenue_usd": _cents_to_usd(fy_budget_rev_c),
        "full_year_reforecast_revenue_cents": fy_reforecast_rev_c,
        "full_year_reforecast_revenue_usd": _cents_to_usd(fy_reforecast_rev_c),
        "full_year_budget_expense_cents": fy_budget_exp_c,
        "full_year_budget_expense_usd": _cents_to_usd(fy_budget_exp_c),
        "full_year_reforecast_expense_cents": fy_reforecast_exp_c,
        "full_year_reforecast_expense_usd": _cents_to_usd(fy_reforecast_exp_c),
        "full_year_budget_net_income_cents": fy_budget_ni_c,
        "full_year_budget_net_income_usd": _cents_to_usd(fy_budget_ni_c),
        "full_year_reforecast_net_income_cents": fy_reforecast_ni_c,
        "full_year_reforecast_net_income_usd": _cents_to_usd(fy_reforecast_ni_c),
        "total_sku_budget_rev_cents": total_sku_budget_rev_c,
        "total_sku_budget_rev_usd": _cents_to_usd(total_sku_budget_rev_c),
        "total_sku_actual_rev_cents": total_sku_actual_rev_c,
        "total_sku_actual_rev_usd": _cents_to_usd(total_sku_actual_rev_c),
        "total_volume_variance_cents": total_vol_var_c,
        "total_volume_variance_usd": _cents_to_usd(total_vol_var_c),
        "total_price_variance_cents": total_price_var_c,
        "total_price_variance_usd": _cents_to_usd(total_price_var_c),
        "total_sku_pv_variance_cents": total_sku_pv_var_c,
        "total_sku_pv_variance_usd": _cents_to_usd(total_sku_pv_var_c),
        "variance_conservation_verified": variance_conservation_verified,
        "pv_conservation_verified": pv_conservation_verified,
        "reforecast_conservation_verified": reforecast_conservation_verified,
        "lines": line_results,
        "category_summary": category_summary,
        "reforecast_bridge": reforecast_bridge,
        "sku_pv": sku_pv_results,
        "material_drivers": material_drivers,
        "summary": summary,
        "deterministic": True,
        "offline": True,
        "free": True,
    }


# ---------------------------------------------------------------------------
# Terminal & Markdown Renderers
# ---------------------------------------------------------------------------


def render_budget_terminal(report: dict[str, Any]) -> str:
    """Render a crisp monospace terminal dashboard for FP&A BvA, Price/Volume & Reforecast."""
    rep = _as_dict(report)
    shop = _clean_single_line(rep.get("shop") or _DEFAULT_SHOP)
    fy = rep.get("fiscal_year")
    fy_str = f"FY{fy}" if isinstance(fy, int) and not isinstance(fy, bool) else "FY"
    period_label = _clean_single_line(rep.get("period_label") or "")
    schema = _clean_single_line(rep.get("schema_version") or BUDGET_SCHEMA_VERSION)
    status = _clean_single_line(rep.get("status") or "NO_DATA")
    summary = _clean_single_line(rep.get("summary") or "")
    thresh = _float_field(rep, "material_threshold_pct")
    thresh_str = f"{thresh:.2f}%" if thresh is not None else "5.00%"

    line_rows = [row for row in (rep.get("lines") or []) if isinstance(row, dict)]
    sku_rows = [row for row in (rep.get("sku_pv") or []) if isinstance(row, dict)]
    drivers = [row for row in (rep.get("material_drivers") or []) if isinstance(row, dict)]

    ytd_b_rev = _cents_field(rep, "ytd_budget_revenue_cents", "ytd_budget_revenue_usd")
    ytd_a_rev = _cents_field(rep, "ytd_actual_revenue_cents", "ytd_actual_revenue_usd")
    ytd_rev_var = _cents_field(rep, "ytd_revenue_variance_cents", "ytd_revenue_variance_usd")
    ytd_b_exp = _cents_field(rep, "ytd_budget_expense_cents", "ytd_budget_expense_usd")
    ytd_a_exp = _cents_field(rep, "ytd_actual_expense_cents", "ytd_actual_expense_usd")
    ytd_b_ni = _cents_field(rep, "ytd_budget_net_income_cents", "ytd_budget_net_income_usd")
    ytd_a_ni = _cents_field(rep, "ytd_actual_net_income_cents", "ytd_actual_net_income_usd")
    ni_var = _cents_field(rep, "net_income_variance_cents", "net_income_variance_usd")
    rem_ni = _cents_field(rep, "remaining_budget_net_income_cents", "remaining_budget_net_income_usd")
    fy_b_ni = _cents_field(rep, "full_year_budget_net_income_cents", "full_year_budget_net_income_usd")
    fy_rf_ni = _cents_field(
        rep, "full_year_reforecast_net_income_cents", "full_year_reforecast_net_income_usd"
    )
    ni_var_pct = _float_field(rep, "net_income_variance_pct")

    sku_b_rev = _cents_field(rep, "total_sku_budget_rev_cents", "total_sku_budget_rev_usd")
    sku_a_rev = _cents_field(rep, "total_sku_actual_rev_cents", "total_sku_actual_rev_usd")
    vol_var = _cents_field(rep, "total_volume_variance_cents", "total_volume_variance_usd")
    price_var = _cents_field(rep, "total_price_variance_cents", "total_price_variance_usd")
    pv_tot_var = _cents_field(rep, "total_sku_pv_variance_cents", "total_sku_pv_variance_usd")

    v_badge = "VERIFIED (0c)" if bool(rep.get("variance_conservation_verified")) else "UNVERIFIED"
    p_badge = "VERIFIED (0c)" if bool(rep.get("pv_conservation_verified")) else "UNVERIFIED"
    r_badge = "VERIFIED (0c)" if bool(rep.get("reforecast_conservation_verified")) else "UNVERIFIED"

    bar = "=" * 124
    sep = "-" * 124
    out: list[str] = [
        bar,
        f"OMNI-ONE FP&A BUDGET-VS-ACTUALS & PRICE/VOLUME ENGINE | {shop} | {fy_str} {period_label} | {status} | {schema}",
        summary or f"FP&A Budget-vs-Actuals report ({status})",
        bar,
        (
            f"  YTD Revenue: {_fmt_usd(ytd_a_rev)} Actual vs {_fmt_usd(ytd_b_rev)} Budget "
            f"({_fmt_usd(ytd_rev_var, signed=True)}) | "
            f"YTD Expenses: {_fmt_usd(ytd_a_exp)} Actual vs {_fmt_usd(ytd_b_exp)} Budget"
        ),
        (
            f"  YTD Net Income: {_fmt_usd(ytd_a_ni)} Actual vs {_fmt_usd(ytd_b_ni)} Budget "
            f"({_fmt_usd(ni_var, signed=True)}, {_fmt_pct(ni_var_pct, signed=True)}) | "
            f"Materiality Threshold: >={thresh_str}"
        ),
        (
            f"  Full-Year Reforecast NI: {_fmt_usd(fy_rf_ni)} (YTD {_fmt_usd(ytd_a_ni)} + "
            f"Rem {_fmt_usd(rem_ni)}) vs FY Budget {_fmt_usd(fy_b_ni)}"
        ),
        (
            f"  3-Way Conservation Proof: Variance {v_badge} | Price/Volume {p_badge} | "
            f"Reforecast {r_badge}"
        ),
    ]

    if status == "NO_DATA" and not line_rows and not sku_rows:
        out.extend(["", "  No operating budget lines or SKU price/volume rows provided.", bar])
        return "\n".join(out) + "\n"

    # 1. Operating P&L Budget-vs-Actuals & Full-Year Reforecast
    out.extend(["", "1. OPERATING P&L BUDGET-VS-ACTUALS & FULL-YEAR REFORECAST", sep])
    if not line_rows:
        out.append("  No P&L budget lines recorded.")
    else:
        out.append(
            f"  {'Line Item':<24} {'Kind':<8} {'YTD Budget':>13} {'YTD Actual':>13} "
            f"{'NI Impact':>13} {'Var %':>9} {'Direction':<12} {'FY Reforecast':>14} {'Cite':<8}"
        )
        out.append(sep)
        for row in line_rows:
            lname = _clean_single_line(row.get("name") or "")[:24]
            lkind = _clean_single_line(row.get("kind") or "")[:8]
            lb = _cents_field(row, "ytd_budget_cents", "ytd_budget_usd")
            la = _cents_field(row, "ytd_actual_cents", "ytd_actual_usd")
            limp = _cents_field(row, "net_income_impact_cents", "net_income_impact_usd")
            lvp = _float_field(row, "variance_pct")
            ldir = _clean_single_line(row.get("direction") or "")[:12]
            lfy = _cents_field(row, "full_year_reforecast_cents", "full_year_reforecast_usd")
            lcite = _clean_single_line(row.get("citation") or "")[:8]
            mark = "*" if bool(row.get("is_material")) else " "
            out.append(
                f" {mark}{lname:<24} {lkind:<8} {_fmt_usd(lb):>13} {_fmt_usd(la):>13} "
                f"{_fmt_usd(limp, signed=True):>13} {_fmt_pct(lvp, signed=True):>9} "
                f"{ldir:<12} {_fmt_usd(lfy):>14} {lcite:<8}"
            )
        out.append(sep)
        out.append(
            f"  {'NET INCOME TOTAL':<24} {'NET':<8} {_fmt_usd(ytd_b_ni):>13} {_fmt_usd(ytd_a_ni):>13} "
            f"{_fmt_usd(ni_var, signed=True):>13} {_fmt_pct(ni_var_pct, signed=True):>9} "
            f"{_classify_direction(ni_var):<12} {_fmt_usd(fy_rf_ni):>14} {'0c tie':<8}"
        )

    # 2. Full-Year Net Income Reforecast Bridge
    out.extend(["", "2. FULL-YEAR NET INCOME REFORECAST BRIDGE", sep])
    out.append(
        f"  FY Budget Net Income:     {_fmt_usd(fy_b_ni):>14}   "
        f"(YTD Budget {_fmt_usd(ytd_b_ni)} + Remaining Budget {_fmt_usd(rem_ni)})"
    )
    out.append(
        f"  +/- YTD NI Variance:      {_fmt_usd(ni_var, signed=True):>14}   "
        f"(Exact sum of {len(line_rows)} line impacts, 0c drift)"
    )
    out.append(
        f"  = FY Reforecast Net Inc.: {_fmt_usd(fy_rf_ni):>14}   "
        f"(YTD Actual {_fmt_usd(ytd_a_ni)} + Remaining Budget {_fmt_usd(rem_ni)})"
    )

    # 3. SKU Price/Volume Variance Decomposition
    out.extend(["", f"3. SKU PRICE/VOLUME VARIANCE DECOMPOSITION ({len(sku_rows)} SKU(S))", sep])
    if not sku_rows:
        out.append("  No SKU price/volume lines provided.")
    else:
        out.append(
            f"  {'SKU':<16} {'B.Units':>8} {'A.Units':>8} {'B.Price':>9} {'A.Price':>9} "
            f"{'Budget Rev':>13} {'Actual Rev':>13} {'Volume Var':>13} {'Price Var':>13} {'Total Var':>13}"
        )
        out.append(sep)
        for s in sku_rows:
            sku_code = _clean_single_line(s.get("sku") or "")[:16]
            bu = int(s.get("budget_units", 0) or 0)
            au = int(s.get("actual_units", 0) or 0)
            bp = _cents_field(s, "budget_price_cents", "budget_price_usd")
            ap = _cents_field(s, "actual_price_cents", "actual_price_usd")
            br = _cents_field(s, "budget_rev_cents", "budget_rev_usd")
            ar = _cents_field(s, "actual_rev_cents", "actual_rev_usd")
            vv = _cents_field(s, "volume_variance_cents", "volume_variance_usd")
            pv = _cents_field(s, "price_variance_cents", "price_variance_usd")
            tv = _cents_field(s, "total_variance_cents", "total_variance_usd")
            out.append(
                f"  {sku_code:<16} {bu:>8,d} {au:>8,d} {_fmt_usd(bp):>9} {_fmt_usd(ap):>9} "
                f"{_fmt_usd(br):>13} {_fmt_usd(ar):>13} {_fmt_usd(vv, signed=True):>13} "
                f"{_fmt_usd(pv, signed=True):>13} {_fmt_usd(tv, signed=True):>13}"
            )
        out.append(sep)
        out.append(
            f"  {'TOTAL SKU PV':<16} {'':>8} {'':>8} {'':>9} {'':>9} "
            f"{_fmt_usd(sku_b_rev):>13} {_fmt_usd(sku_a_rev):>13} "
            f"{_fmt_usd(vol_var, signed=True):>13} {_fmt_usd(price_var, signed=True):>13} "
            f"{_fmt_usd(pv_tot_var, signed=True):>13}"
        )

    # 4. Material Variance Drivers & CFO Actions
    out.extend(
        ["", f"4. MATERIAL VARIANCE DRIVERS & CFO ACTIONS ({len(drivers)} DRIVER(S), >={thresh_str})", sep]
    )
    if not drivers:
        out.append(f"  No material variance drivers at or above the {thresh_str} threshold.")
    else:
        for drv in drivers:
            rank = int(drv.get("rank", 0) or 0)
            dname = _clean_single_line(drv.get("name") or "")
            ddir = _clean_single_line(drv.get("direction") or "")
            dimp = _cents_field(drv, "net_income_impact_cents", "net_income_impact_usd")
            dvp = _float_field(drv, "variance_pct")
            dcite = _clean_single_line(drv.get("citation") or "")
            dact = _clean_single_line(drv.get("recommended_action") or "")
            out.append(
                f"  #{rank} [{ddir}] {dname} | NI Impact {_fmt_usd(dimp, signed=True)} "
                f"({_fmt_pct(dvp, signed=True)}) | {dcite}"
            )
            if dact:
                out.append(f"      CFO Action: {dact}")

    out.append(bar)
    return "\n".join(out) + "\n"


def render_budget_markdown(report: dict[str, Any]) -> str:
    """Render a CFO/Board/PR-ready GitHub-flavored Markdown FP&A Budget Variance report."""
    rep = _as_dict(report)
    shop = _md_escape(rep.get("shop") or _DEFAULT_SHOP)
    fy = rep.get("fiscal_year")
    fy_str = f"FY{fy}" if isinstance(fy, int) and not isinstance(fy, bool) else "FY"
    period_label = _md_escape(rep.get("period_label") or "")
    schema = _md_escape(rep.get("schema_version") or BUDGET_SCHEMA_VERSION)
    status = _md_escape(rep.get("status") or "NO_DATA")
    summary = _clean_single_line(rep.get("summary") or "")
    thresh = _float_field(rep, "material_threshold_pct")
    thresh_str = f"{thresh:.2f}%" if thresh is not None else "5.00%"

    line_rows = [row for row in (rep.get("lines") or []) if isinstance(row, dict)]
    sku_rows = [row for row in (rep.get("sku_pv") or []) if isinstance(row, dict)]
    drivers = [row for row in (rep.get("material_drivers") or []) if isinstance(row, dict)]

    ytd_b_rev = _cents_field(rep, "ytd_budget_revenue_cents", "ytd_budget_revenue_usd")
    ytd_a_rev = _cents_field(rep, "ytd_actual_revenue_cents", "ytd_actual_revenue_usd")
    ytd_rev_var = _cents_field(rep, "ytd_revenue_variance_cents", "ytd_revenue_variance_usd")
    ytd_b_exp = _cents_field(rep, "ytd_budget_expense_cents", "ytd_budget_expense_usd")
    ytd_a_exp = _cents_field(rep, "ytd_actual_expense_cents", "ytd_actual_expense_usd")
    ytd_b_ni = _cents_field(rep, "ytd_budget_net_income_cents", "ytd_budget_net_income_usd")
    ytd_a_ni = _cents_field(rep, "ytd_actual_net_income_cents", "ytd_actual_net_income_usd")
    ni_var = _cents_field(rep, "net_income_variance_cents", "net_income_variance_usd")
    rem_ni = _cents_field(rep, "remaining_budget_net_income_cents", "remaining_budget_net_income_usd")
    fy_b_ni = _cents_field(rep, "full_year_budget_net_income_cents", "full_year_budget_net_income_usd")
    fy_rf_ni = _cents_field(
        rep, "full_year_reforecast_net_income_cents", "full_year_reforecast_net_income_usd"
    )
    ni_var_pct = _float_field(rep, "net_income_variance_pct")

    sku_b_rev = _cents_field(rep, "total_sku_budget_rev_cents", "total_sku_budget_rev_usd")
    sku_a_rev = _cents_field(rep, "total_sku_actual_rev_cents", "total_sku_actual_rev_usd")
    vol_var = _cents_field(rep, "total_volume_variance_cents", "total_volume_variance_usd")
    price_var = _cents_field(rep, "total_price_variance_cents", "total_price_variance_usd")
    pv_tot_var = _cents_field(rep, "total_sku_pv_variance_cents", "total_sku_pv_variance_usd")

    v_badge = "VERIFIED (`0` cents drift)" if bool(rep.get("variance_conservation_verified")) else "UNVERIFIED"
    p_badge = "VERIFIED (`0` cents drift)" if bool(rep.get("pv_conservation_verified")) else "UNVERIFIED"
    r_badge = "VERIFIED (`0` cents drift)" if bool(rep.get("reforecast_conservation_verified")) else "UNVERIFIED"

    out: list[str] = [
        f"## Omni-One FP&A Operating Budget-vs-Actuals & Price/Volume Variance: {shop}",
        "",
        f"> **{summary or f'FP&A Budget-vs-Actuals report ({status})'}**",
        "",
        (
            f"- **Status**: `{status}` | **Period**: `{fy_str} {period_label}` | "
            f"**Schema**: `{schema}` | **Materiality Threshold**: `>={thresh_str}`"
        ),
        (
            f"- **YTD Operating Results**: Revenue **`{_fmt_usd(ytd_a_rev)}`** vs `{_fmt_usd(ytd_b_rev)}` "
            f"(`{_fmt_usd(ytd_rev_var, signed=True)}`) | Expenses `{_fmt_usd(ytd_a_exp)}` vs `{_fmt_usd(ytd_b_exp)}` | "
            f"Net Income **`{_fmt_usd(ytd_a_ni)}`** vs `{_fmt_usd(ytd_b_ni)}` "
            f"(**`{_fmt_usd(ni_var, signed=True)}`**, `{_fmt_pct(ni_var_pct, signed=True)}`)"
        ),
        (
            f"- **Full-Year Reforecast & Conservation**: FY Reforecast NI **`{_fmt_usd(fy_rf_ni)}`** "
            f"vs FY Budget `{_fmt_usd(fy_b_ni)}` (Remaining `{_fmt_usd(rem_ni)}`) | "
            f"Variance {v_badge} | Price/Volume {p_badge} | Reforecast {r_badge}"
        ),
    ]

    if status == "NO_DATA" and not line_rows and not sku_rows:
        out.extend(["", "_No operating budget lines or SKU price/volume rows provided._"])
        return "\n".join(out).rstrip() + "\n"

    # 1. Operating P&L Budget-vs-Actuals table
    out.extend(["", "### 1. Operating P&L Budget-vs-Actuals & Full-Year Reforecast", ""])
    if not line_rows:
        out.append("_No P&L budget lines recorded._")
    else:
        out.extend(
            [
                "| Line Item | Kind | Category | YTD Budget | YTD Actual | NI Impact | Var % | Direction | FY Budget | FY Reforecast | Citation |",
                "| --- | --- | --- | ---: | ---: | ---: | ---: | --- | ---: | ---: | --- |",
            ]
        )
        for row in line_rows:
            lname = _md_escape(row.get("name") or "")
            lkind = _md_escape(row.get("kind") or "")
            lcat = _md_escape(row.get("category") or "")
            lb = _cents_field(row, "ytd_budget_cents", "ytd_budget_usd")
            la = _cents_field(row, "ytd_actual_cents", "ytd_actual_usd")
            limp = _cents_field(row, "net_income_impact_cents", "net_income_impact_usd")
            lvp = _float_field(row, "variance_pct")
            ldir = _md_escape(row.get("direction") or "")
            lfyb = _cents_field(row, "full_year_budget_cents", "full_year_budget_usd")
            lfyr = _cents_field(row, "full_year_reforecast_cents", "full_year_reforecast_usd")
            lcite = _md_escape(row.get("citation") or "")
            out.append(
                f"| {lname} | `{lkind}` | `{lcat}` | {_fmt_usd(lb)} | {_fmt_usd(la)} | "
                f"{_fmt_usd(limp, signed=True)} | {_fmt_pct(lvp, signed=True)} | `{ldir}` | "
                f"{_fmt_usd(lfyb)} | {_fmt_usd(lfyr)} | `{lcite}` |"
            )
        out.append(
            f"| **NET INCOME TOTAL** | **`NET`** | **0c Tie** | **{_fmt_usd(ytd_b_ni)}** | "
            f"**{_fmt_usd(ytd_a_ni)}** | **{_fmt_usd(ni_var, signed=True)}** | "
            f"**{_fmt_pct(ni_var_pct, signed=True)}** | **`{_classify_direction(ni_var)}`** | "
            f"**{_fmt_usd(fy_b_ni)}** | **{_fmt_usd(fy_rf_ni)}** | — |"
        )

    # 2. Full-Year Net Income Reforecast Bridge table
    out.extend(["", "### 2. Full-Year Net Income Reforecast Bridge", ""])
    out.extend(
        [
            "| Bridge Component | Amount | Basis |",
            "| --- | ---: | --- |",
            f"| Full-Year Budget Net Income | {_fmt_usd(fy_b_ni)} | YTD Budget ({_fmt_usd(ytd_b_ni)}) + Remaining Budget ({_fmt_usd(rem_ni)}) |",
            f"| YTD Net Income Variance | {_fmt_usd(ni_var, signed=True)} | Exact sum of {len(line_rows)} line impacts (`0c` drift) |",
            f"| **Full-Year Reforecast Net Income** | **{_fmt_usd(fy_rf_ni)}** | **YTD Actual ({_fmt_usd(ytd_a_ni)}) + Remaining Budget ({_fmt_usd(rem_ni)})** |",
        ]
    )

    # 3. SKU Price/Volume Variance Decomposition table
    out.extend(["", f"### 3. SKU Price/Volume Variance Decomposition (`{len(sku_rows)}` SKU(s))", ""])
    if not sku_rows:
        out.append("_No SKU price/volume lines provided._")
    else:
        out.extend(
            [
                "| SKU | Product | Budget Units | Actual Units | Budget Price | Actual Price | Budget Rev | Actual Rev | Volume Variance | Price Variance | Total Variance | Citation |",
                "| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |",
            ]
        )
        for s in sku_rows:
            sku_code = _md_escape(s.get("sku") or "")
            sname = _md_escape(s.get("name") or "")
            bu = int(s.get("budget_units", 0) or 0)
            au = int(s.get("actual_units", 0) or 0)
            bp = _cents_field(s, "budget_price_cents", "budget_price_usd")
            ap = _cents_field(s, "actual_price_cents", "actual_price_usd")
            br = _cents_field(s, "budget_rev_cents", "budget_rev_usd")
            ar = _cents_field(s, "actual_rev_cents", "actual_rev_usd")
            vv = _cents_field(s, "volume_variance_cents", "volume_variance_usd")
            pv = _cents_field(s, "price_variance_cents", "price_variance_usd")
            tv = _cents_field(s, "total_variance_cents", "total_variance_usd")
            scite = _md_escape(s.get("citation") or "")
            out.append(
                f"| `{sku_code}` | {sname} | {bu:,d} | {au:,d} | {_fmt_usd(bp)} | {_fmt_usd(ap)} | "
                f"{_fmt_usd(br)} | {_fmt_usd(ar)} | {_fmt_usd(vv, signed=True)} | "
                f"{_fmt_usd(pv, signed=True)} | **{_fmt_usd(tv, signed=True)}** | `{scite}` |"
            )
        out.append(
            f"| **TOTAL** | **Exact 0c PV Identity** | — | — | — | — | "
            f"**{_fmt_usd(sku_b_rev)}** | **{_fmt_usd(sku_a_rev)}** | "
            f"**{_fmt_usd(vol_var, signed=True)}** | **{_fmt_usd(price_var, signed=True)}** | "
            f"**{_fmt_usd(pv_tot_var, signed=True)}** | — |"
        )

    # 4. Material Variance Drivers & CFO Actions table
    out.extend(
        [
            "",
            f"### 4. Material Variance Drivers & CFO Actions (`{len(drivers)}` driver(s), `>={thresh_str}`)",
            "",
        ]
    )
    if not drivers:
        out.append(f"_No material variance drivers at or above the `{thresh_str}` threshold._")
    else:
        out.extend(
            [
                "| Rank | Line Item | Direction | NI Impact | Var % | CFO Action Recommendation | Citation |",
                "| ---: | --- | --- | ---: | ---: | --- | --- |",
            ]
        )
        for drv in drivers:
            rank = int(drv.get("rank", 0) or 0)
            dname = _md_escape(drv.get("name") or "")
            ddir = _md_escape(drv.get("direction") or "")
            dimp = _cents_field(drv, "net_income_impact_cents", "net_income_impact_usd")
            dvp = _float_field(drv, "variance_pct")
            dact = _md_escape(drv.get("recommended_action") or "")
            dcite = _md_escape(drv.get("citation") or "")
            out.append(
                f"| {rank} | {dname} | `{ddir}` | **{_fmt_usd(dimp, signed=True)}** | "
                f"{_fmt_pct(dvp, signed=True)} | {dact} | `{dcite}` |"
            )

    return "\n".join(out).rstrip() + "\n"


__all__ = [
    "BUDGET_SCHEMA_VERSION",
    "LINE_KINDS",
    "LINE_CATEGORIES",
    "VARIANCE_DIRECTIONS",
    "BUDGET_STATUSES",
    "make_demo_budget_plan",
    "analyze_budget_variance",
    "render_budget_terminal",
    "render_budget_markdown",
]
