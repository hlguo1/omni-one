"""
Inventory Dead-Stock, Carrying-Cost & Markdown Liquidation Planner (Pure Deterministic Sidecar).
================================================================================================
Translates an inventory SKU snapshot (or a sealed Omni-One Daily Close) into an exact,
penny-audited dead-stock aging breakdown, carrying-cost bleed ledger, GMROI scoreboard,
cash-positive clearance floor, and multi-tier markdown liquidation ladder.

Answers the core working-capital questions every e-commerce operator faces:
  1. How much working capital is trapped in slow-moving, overstocked, and dead inventory
     right now (`total_trapped_capital_usd`, `dead_and_slow_capital_usd`, `overstock_capital_usd`)?
  2. How much cash is quietly bleeding every month and year in storage, insurance, capital
     cost, and obsolescence (`monthly_carrying_bleed_usd`, `annual_carrying_bleed_usd`)?
  3. What is the exact minimum clearance price (`min_cash_positive_clearance_price_usd`)
     that still covers marketplace fees and outbound shipping so liquidation generates
     positive cash rather than burning additional cash on fulfillment?
  4. Across conservative markdown tiers (e.g., 0%, 15%, 25%, 40%, 60%), which exact
     discount maximizes net economic recovery (`cash recovered + carrying cost avoided`)
     without over-discounting or crossing below the cash-positive floor?

Design guarantees:
- 100% exact `decimal.Decimal` integer-cent math (`ROUND_HALF_UP`, `ROUND_CEILING` for
  cash-positive clearance floor): zero IEEE-754 float drift across trapped capital,
  carrying bleed, markdown ladders, and portfolio sums.
- Exact capital conservation invariant:
  `sum(sku["trapped_capital_cents"]) == report["total_trapped_capital_cents"]`
  (`capital_conservation_verified: True` on every input).
- Pure sidecar: NEVER mutates input SKU lists, close dicts, or markdown tier lists.
- Verbatim `[file:line]` citation preservation (e.g., `[inventory.csv:6]`).
- Zero third-party dependencies, zero LLM arithmetic, offline, $0, Python 3.10+.
"""
from __future__ import annotations

import math
import random
import re
from decimal import ROUND_CEILING, ROUND_HALF_UP, Decimal, InvalidOperation
from typing import Any

DEAD_STOCK_SCHEMA_VERSION = "dead-stock-1.0"

STOCK_CLASSIFICATIONS: tuple[str, ...] = (
    "FAST_MOVER",
    "HEALTHY",
    "OVERSTOCK",
    "SLOW_MOVER",
    "DEAD_STOCK",
)

_ZERO = Decimal(0)
_ONE = Decimal(1)
_CENT = Decimal("0.01")
_TENTH = Decimal("0.1")
_MILLI = Decimal("0.001")
_HUNDRED = Decimal(100)
_DAYS_PER_MONTH = Decimal(30)
_DAYS_PER_YEAR = Decimal(365)
_VELOCITY_UPLIFT_COEFF = Decimal("2.5")
_DEAD_STOCK_CLEARANCE_COEFF = Decimal("2.0")

_DOS_FAST_THRESHOLD = Decimal("30")
_DOS_HEALTHY_MAX = Decimal("90")
_DOS_OVERSTOCK_MAX = Decimal("180")
_DOS_SLOW_MAX = Decimal("365")

_CLASS_SEVERITY: dict[str, int] = {
    "DEAD_STOCK": 0,
    "SLOW_MOVER": 1,
    "OVERSTOCK": 2,
    "HEALTHY": 3,
    "FAST_MOVER": 4,
}

_ACTIONABLE_CLASSES: frozenset[str] = frozenset({"DEAD_STOCK", "SLOW_MOVER", "OVERSTOCK"})

_ISO_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
_SLUG_RE = re.compile(r"[^a-z0-9]+")


# ---------------------------------------------------------------------------
# Exact Decimal & formatting helpers
# ---------------------------------------------------------------------------


def _as_dict(value: Any) -> dict[str, Any]:
    return value if isinstance(value, dict) else {}


def _clean_single_line(text: Any) -> str:
    return " ".join(str(text or "").replace("\r", " ").replace("\n", " ").split())


def _md_escape(text: Any) -> str:
    return _clean_single_line(text).replace("|", "\\|")


def _slugify(text: str) -> str:
    slug = _SLUG_RE.sub("_", str(text or "").strip().lower()).strip("_")
    return slug or "sku"


def _norm_lookup_key(text: Any) -> str:
    return _SLUG_RE.sub(" ", str(text or "").strip().lower()).strip()


def _normalize_date(raw_date: Any) -> str:
    candidate = str(raw_date or "").strip()
    if _ISO_DATE_RE.match(candidate):
        return candidate
    if len(candidate) >= 10 and _ISO_DATE_RE.match(candidate[:10]):
        return candidate[:10]
    return ""


def _to_decimal(value: Any, default: Decimal = _ZERO) -> Decimal:
    """Safely convert any scalar to a finite `Decimal`, rejecting bool/NaN/Inf."""
    if value is None or isinstance(value, bool):
        return default
    if isinstance(value, Decimal):
        dec = value
    elif isinstance(value, int):
        dec = Decimal(value)
    elif isinstance(value, float):
        if math.isnan(value) or math.isinf(value):
            return default
        dec = Decimal(str(value))
    else:
        raw = str(value).strip().replace(",", "")
        if not raw:
            return default
        try:
            dec = Decimal(raw)
        except (InvalidOperation, ValueError):
            return default
    if dec.is_nan() or dec.is_infinite():
        return default
    return dec


def _parse_strict_decimal(value: Any, name: str) -> Decimal:
    """Strictly parse a required numeric parameter into a finite `Decimal`."""
    if value is None or isinstance(value, bool):
        raise ValueError(f"{name} must be a finite number, got {value!r}")
    if isinstance(value, Decimal):
        dec = value
    elif isinstance(value, int):
        dec = Decimal(value)
    elif isinstance(value, float):
        if math.isnan(value) or math.isinf(value):
            raise ValueError(f"{name} must be finite, got {value!r}")
        dec = Decimal(str(value))
    else:
        try:
            dec = Decimal(str(value).strip())
        except (InvalidOperation, ValueError) as exc:
            raise ValueError(f"{name} must be a finite number, got {value!r}") from exc
    if dec.is_nan() or dec.is_infinite():
        raise ValueError(f"{name} must be finite, got {value!r}")
    return dec


def _to_cents(value: Any) -> int:
    """Convert any numeric value to exact integer cents using `ROUND_HALF_UP`."""
    dec = _to_decimal(value, _ZERO)
    quantized = dec.quantize(_CENT, rounding=ROUND_HALF_UP)
    return int(quantized * _HUNDRED)


def _round_int(value: Decimal) -> int:
    return int(value.quantize(_ONE, rounding=ROUND_HALF_UP))


def _to_nonneg_int(value: Any) -> int:
    dec = _to_decimal(value, _ZERO)
    if dec <= _ZERO:
        return 0
    return max(0, _round_int(dec))


def _cents_to_usd(cents: int) -> float:
    if cents == 0:
        return 0.0
    return float(Decimal(cents) / _HUNDRED)


def _dec_to_float(value: Decimal, quant: Decimal = _CENT) -> float:
    q = value.quantize(quant, rounding=ROUND_HALF_UP)
    return 0.0 if q == _ZERO else float(q)


def _fmt_usd(value: Decimal | float | int, *, signed: bool = False) -> str:
    cents = _to_cents(value)
    abs_val = abs(Decimal(cents)) / _HUNDRED
    if signed:
        prefix = "+" if cents >= 0 else "-"
        return f"{prefix}${abs_val:,.2f}"
    prefix = "-" if cents < 0 else ""
    return f"{prefix}${abs_val:,.2f}"


def _fmt_pct(value: Decimal | float | int) -> str:
    dec = _to_decimal(value).quantize(_TENTH, rounding=ROUND_HALF_UP)
    if dec == _ZERO:
        dec = Decimal("0.0")
    return f"{dec:.1f}%"


# ---------------------------------------------------------------------------
# Dual-input normalization (inventory list OR sealed Daily Close dict)
# ---------------------------------------------------------------------------


def _first_present(row: dict[str, Any], keys: tuple[str, ...]) -> Any:
    for k in keys:
        if k in row and row[k] is not None:
            return row[k]
    return None


def _normalize_inventory_row(
    row: dict[str, Any],
    *,
    row_index: int,
    fallback_prefix: str = "inventory",
) -> dict[str, Any]:
    """Normalize a single inventory / SKU dict into canonical exact-cent fields."""
    raw_sku = _clean_single_line(_first_present(row, ("sku", "sku_code")) or "")
    raw_product = _clean_single_line(
        _first_present(row, ("product", "name", "title", "sku", "sku_norm")) or ""
    )
    if not raw_product:
        raw_product = raw_sku or f"SKU-{row_index:03d}"
    sku = raw_sku or _clean_single_line(row.get("sku_norm") or "") or _slugify(raw_product).upper()
    sku_slug = _slugify(sku or raw_product)

    on_hand_raw = _first_present(row, ("on_hand", "qty_on_hand", "inventory_qty", "stock"))
    on_hand = _to_nonneg_int(on_hand_raw)

    vel_raw = _first_present(row, ("daily_velocity", "velocity", "daily_units"))
    if vel_raw is not None:
        daily_velocity = max(_ZERO, _to_decimal(vel_raw, _ZERO))
    else:
        sold_7d = _first_present(row, ("sold_7d", "units_sold_7d", "units_sold"))
        if sold_7d is not None:
            daily_velocity = max(_ZERO, _to_decimal(sold_7d, _ZERO) / Decimal(7))
        else:
            daily_velocity = _ZERO

    units_sold = _to_decimal(_first_present(row, ("units_sold", "sold_7d")), _ZERO)

    unit_cogs_raw = _first_present(row, ("unit_cogs_usd", "unit_cogs", "cogs_per_unit", "unit_cost"))
    if unit_cogs_raw is not None:
        unit_cogs_cents = max(0, _to_cents(unit_cogs_raw))
    elif row.get("unit_cogs_cents") is not None and not isinstance(row.get("unit_cogs_cents"), bool):
        unit_cogs_cents = max(0, _to_nonneg_int(row.get("unit_cogs_cents")))
    elif row.get("cogs") is not None and units_sold > _ZERO:
        unit_cogs_cents = max(0, _to_cents(_to_decimal(row.get("cogs")) / units_sold))
    elif row.get("working_capital_tied_usd") is not None and on_hand > 0:
        unit_cogs_cents = max(
            0, _to_cents(_to_decimal(row.get("working_capital_tied_usd")) / Decimal(on_hand))
        )
    else:
        unit_cogs_cents = 0

    retail_raw = _first_present(
        row,
        ("retail_price_usd", "retail_price", "avg_price", "price_usd", "unit_price_usd", "price"),
    )
    if retail_raw is not None:
        retail_price_cents = max(0, _to_cents(retail_raw))
    elif row.get("retail_price_cents") is not None and not isinstance(
        row.get("retail_price_cents"), bool
    ):
        retail_price_cents = max(0, _to_nonneg_int(row.get("retail_price_cents")))
    elif row.get("gmv") is not None and units_sold > _ZERO:
        retail_price_cents = max(0, _to_cents(_to_decimal(row.get("gmv")) / units_sold))
    else:
        retail_price_cents = 0

    raw_citation = _clean_single_line(row.get("citation") or "")
    citation = raw_citation if raw_citation else f"[{fallback_prefix}:{sku_slug}]"
    supplier = _clean_single_line(row.get("supplier") or "")

    return {
        "sku": sku,
        "product": raw_product,
        "supplier": supplier,
        "on_hand": on_hand,
        "daily_velocity": daily_velocity,
        "unit_cogs_cents": unit_cogs_cents,
        "retail_price_cents": retail_price_cents,
        "citation": citation,
    }


def _extract_from_close(close: dict[str, Any]) -> tuple[str, list[dict[str, Any]]]:
    """Extract & merge SKU inventory/velocity/COGS/price rows from a sealed close dict."""
    pnl_source = ""
    pnl_rows: list[dict[str, Any]] = []

    ue = close.get("unit_economics")
    if isinstance(ue, dict):
        if isinstance(ue.get("sku_pnl"), list):
            pnl_rows = [r for r in ue["sku_pnl"] if isinstance(r, dict)]
            if pnl_rows:
                pnl_source = "unit_economics.sku_pnl"
        if not pnl_rows and isinstance(ue.get("skus"), list):
            pnl_rows = [r for r in ue["skus"] if isinstance(r, dict)]
            if pnl_rows:
                pnl_source = "unit_economics.skus"
    elif isinstance(ue, list):
        pnl_rows = [r for r in ue if isinstance(r, dict)]
        if pnl_rows:
            pnl_source = "unit_economics"

    if not pnl_rows and isinstance(close.get("sku_pnl"), list):
        pnl_rows = [r for r in close["sku_pnl"] if isinstance(r, dict)]
        if pnl_rows:
            pnl_source = "sku_pnl"

    reorder_rows: list[dict[str, Any]] = []
    if isinstance(close.get("reorder_sheet"), list):
        reorder_rows = [r for r in close["reorder_sheet"] if isinstance(r, dict)]

    # Fallback: standalone dict wrapper containing `items` or `inventory`
    if not pnl_rows and not reorder_rows:
        for alt_key in ("items", "inventory", "skus"):
            raw_alt = close.get(alt_key)
            if isinstance(raw_alt, list):
                alt_rows = [r for r in raw_alt if isinstance(r, dict)]
                if alt_rows:
                    normalized = [
                        _normalize_inventory_row(r, row_index=i, fallback_prefix="inventory")
                        for i, r in enumerate(alt_rows, 1)
                    ]
                    return f"dict.{alt_key}", normalized
        return "empty", []

    # Index reorder_sheet rows by normalized product/sku key for lossless merge
    reorder_by_key: dict[str, tuple[int, dict[str, Any]]] = {}
    for idx, rrow in enumerate(reorder_rows):
        for cand in (rrow.get("sku"), rrow.get("sku_norm"), rrow.get("product")):
            nk = _norm_lookup_key(cand)
            if nk and nk not in reorder_by_key:
                reorder_by_key[nk] = (idx, rrow)

    matched_reorder_indices: set[int] = set()
    merged: list[dict[str, Any]] = []

    for idx, prow in enumerate(pnl_rows, 1):
        matched_r: dict[str, Any] | None = None
        for cand in (prow.get("sku"), prow.get("sku_norm"), prow.get("product")):
            nk = _norm_lookup_key(cand)
            if nk and nk in reorder_by_key:
                r_idx, matched_r = reorder_by_key[nk]
                matched_reorder_indices.add(r_idx)
                break

        combined: dict[str, Any] = dict(prow)
        if matched_r is not None:
            if combined.get("on_hand") is None and matched_r.get("on_hand") is not None:
                combined["on_hand"] = matched_r["on_hand"]
            if combined.get("daily_velocity") is None and matched_r.get("daily_velocity") is not None:
                combined["daily_velocity"] = matched_r["daily_velocity"]
            if combined.get("sold_7d") is None and matched_r.get("sold_7d") is not None:
                combined["sold_7d"] = matched_r["sold_7d"]
            if not combined.get("supplier") and matched_r.get("supplier"):
                combined["supplier"] = matched_r["supplier"]
            if not combined.get("citation") and matched_r.get("citation"):
                combined["citation"] = matched_r["citation"]
            if (
                _first_present(combined, ("unit_cogs_usd", "unit_cogs")) is None
                and _first_present(matched_r, ("unit_cogs_usd", "unit_cogs")) is not None
            ):
                combined["unit_cogs_usd"] = _first_present(
                    matched_r, ("unit_cogs_usd", "unit_cogs")
                )
            if (
                _first_present(combined, ("retail_price_usd", "retail_price", "avg_price")) is None
                and _first_present(matched_r, ("retail_price_usd", "retail_price", "avg_price"))
                is not None
            ):
                combined["retail_price_usd"] = _first_present(
                    matched_r, ("retail_price_usd", "retail_price", "avg_price")
                )

        merged.append(_normalize_inventory_row(combined, row_index=idx, fallback_prefix="close"))

    for r_idx, rrow in enumerate(reorder_rows):
        if r_idx in matched_reorder_indices:
            continue
        merged.append(
            _normalize_inventory_row(rrow, row_index=len(merged) + 1, fallback_prefix="close")
        )

    if pnl_source and reorder_rows:
        source_mode = f"close:{pnl_source}+reorder_sheet"
    elif pnl_source:
        source_mode = f"close:{pnl_source}"
    else:
        source_mode = "close:reorder_sheet"
    return source_mode, merged


# ---------------------------------------------------------------------------
# Core Classification & Liquidation Markdown Ladder Engine
# ---------------------------------------------------------------------------


def _classify_sku(on_hand: int, daily_velocity: Decimal, dos_dec: Decimal | None) -> str:
    """Classify SKU aging bucket deterministically per Omni-One specification."""
    if on_hand == 0:
        return "FAST_MOVER"
    if daily_velocity <= _ZERO or dos_dec is None or dos_dec > _DOS_SLOW_MAX:
        return "DEAD_STOCK"
    if dos_dec > _DOS_OVERSTOCK_MAX:
        return "SLOW_MOVER"
    if dos_dec > _DOS_HEALTHY_MAX:
        return "OVERSTOCK"
    if dos_dec >= _DOS_FAST_THRESHOLD:
        return "HEALTHY"
    return "FAST_MOVER"


def _build_markdown_ladder(
    *,
    on_hand: int,
    daily_velocity: Decimal,
    retail_price_cents: int,
    monthly_carrying_cost_cents: int,
    classification: str,
    fee_rate: Decimal,
    shipping_dec: Decimal,
    holding_horizon_months: int,
    tiers_dec: tuple[Decimal, ...],
) -> list[dict[str, Any]]:
    """Build exact-Decimal multi-tier clearance & liquidation ladder for one SKU."""
    horizon_days = Decimal(holding_horizon_months) * _DAYS_PER_MONTH
    horizon_carrying_total_cents = monthly_carrying_cost_cents * holding_horizon_months
    one_minus_fee = _ONE - fee_rate

    ladder: list[dict[str, Any]] = []
    for disc_pct in tiers_dec:
        disc_frac = disc_pct / _HUNDRED
        clearance_price_cents = _round_int(Decimal(retail_price_cents) * (_ONE - disc_frac))
        clearance_price_dec = Decimal(clearance_price_cents) / _HUNDRED

        raw_net_cash_per_unit = clearance_price_dec * one_minus_fee - shipping_dec
        net_cash_per_unit_cents = _to_cents(raw_net_cash_per_unit)
        cash_positive = raw_net_cash_per_unit > _ZERO

        uplift = _ONE + _VELOCITY_UPLIFT_COEFF * disc_frac
        proj_vel = daily_velocity * uplift

        if on_hand == 0:
            units_cleared = 0
            proj_days_to_clear: float | None = 0.0
        elif classification == "DEAD_STOCK":
            # Conservative dead-stock clearance assumption: 0% sell-through at 0% markdown
            # for zero-velocity stock, scaling linearly to 100% at >=50% markdown.
            vel_units = _round_int(proj_vel * horizon_days) if proj_vel > _ZERO else 0
            dead_frac = min(_ONE, _DEAD_STOCK_CLEARANCE_COEFF * disc_frac)
            dead_units = _round_int(Decimal(on_hand) * dead_frac) if disc_pct > _ZERO else 0
            units_cleared = min(on_hand, max(vel_units, dead_units))
            if units_cleared > 0:
                effective_vel = max(proj_vel, Decimal(units_cleared) / horizon_days)
                proj_days_to_clear = _dec_to_float(Decimal(on_hand) / effective_vel, _TENTH)
            else:
                proj_days_to_clear = None
        else:
            # Slow/Overstock/Healthy/Fast: conservative velocity uplift 1 + 2.5 * (d/100)
            units_cleared = min(on_hand, _round_int(proj_vel * horizon_days))
            proj_days_to_clear = (
                _dec_to_float(Decimal(on_hand) / proj_vel, _TENTH) if proj_vel > _ZERO else None
            )

        clear_frac = Decimal(units_cleared) / Decimal(on_hand) if on_hand > 0 else _ZERO
        total_cash_recovered_cents = _to_cents(Decimal(units_cleared) * raw_net_cash_per_unit)
        carrying_cost_avoided_cents = _round_int(
            Decimal(horizon_carrying_total_cents) * clear_frac
        )
        net_economic_recovery_cents = total_cash_recovered_cents + carrying_cost_avoided_cents

        ladder.append(
            {
                "discount_pct": _dec_to_float(disc_pct, _TENTH),
                "clearance_price_cents": clearance_price_cents,
                "clearance_price_usd": _cents_to_usd(clearance_price_cents),
                "net_cash_per_unit_cents": net_cash_per_unit_cents,
                "net_cash_per_unit_usd": _cents_to_usd(net_cash_per_unit_cents),
                "velocity_uplift": _dec_to_float(uplift, _MILLI),
                "projected_daily_velocity": _dec_to_float(proj_vel, _MILLI),
                "projected_days_to_clear": proj_days_to_clear,
                "units_cleared": units_cleared,
                "clearance_rate_pct": _dec_to_float(clear_frac * _HUNDRED, _TENTH),
                "total_cash_recovered_cents": total_cash_recovered_cents,
                "total_cash_recovered_usd": _cents_to_usd(total_cash_recovered_cents),
                "carrying_cost_avoided_cents": carrying_cost_avoided_cents,
                "carrying_cost_avoided_usd": _cents_to_usd(carrying_cost_avoided_cents),
                "net_economic_recovery_cents": net_economic_recovery_cents,
                "net_economic_recovery_usd": _cents_to_usd(net_economic_recovery_cents),
                "cash_positive": cash_positive,
            }
        )

    return ladder


def _select_recommendation(
    *,
    classification: str,
    markdown_ladder: list[dict[str, Any]],
) -> tuple[str, float, int, int]:
    """Select `(recommended_action, recommended_markdown_pct, cash_freed_cents, carrying_avoided_cents)`."""
    if classification == "FAST_MOVER":
        return "REORDER_WATCH", 0.0, 0, 0
    if classification == "HEALTHY":
        return "HOLD_RESTOCK_WAIT", 0.0, 0, 0

    action = "BUNDLE_OR_PROMO" if classification == "OVERSTOCK" else "LIQUIDATE_MARKDOWN"

    # Prefer cash-positive positive-discount tiers maximizing net economic recovery
    eligible = [
        tier
        for tier in markdown_ladder
        if tier["cash_positive"] and tier["discount_pct"] > 0.0 and tier["units_cleared"] > 0
    ]
    if eligible:
        best = max(
            eligible,
            key=lambda t: (
                int(t["net_economic_recovery_cents"]),
                int(t["total_cash_recovered_cents"]),
                int(t["units_cleared"]),
                -float(t["discount_pct"]),
            ),
        )
        return (
            action,
            float(best["discount_pct"]),
            max(0, int(best["total_cash_recovered_cents"])),
            max(0, int(best["carrying_cost_avoided_cents"])),
        )

    # Fallback if caller provided only 0% tier (or no positive discount is cash-positive)
    return action, 0.0, 0, 0


# ---------------------------------------------------------------------------
# Public API: analyze_dead_stock
# ---------------------------------------------------------------------------


def analyze_dead_stock(
    data: list[dict[str, Any]] | dict[str, Any],
    *,
    monthly_carrying_cost_pct: float = 2.0,
    fee_rate_pct: float = 8.5,
    shipping_per_unit_usd: float = 4.50,
    holding_horizon_months: int = 6,
    markdown_tiers_pct: tuple[float, ...] | list[float] = (0.0, 15.0, 25.0, 40.0, 60.0),
    shop: str = "our shop",
) -> dict[str, Any]:
    """Analyze inventory aging, carrying-cost bleed, GMROI & markdown liquidation tiers.

    Pure deterministic sidecar: accepts either a list of inventory SKU dicts or a sealed
    Omni-One Daily Close dict, and NEVER mutates any caller inputs.
    """
    # 1. Strict parameter validation
    monthly_carry_dec = _parse_strict_decimal(monthly_carrying_cost_pct, "monthly_carrying_cost_pct")
    if not (_ZERO <= monthly_carry_dec <= Decimal(25)):
        raise ValueError(
            f"monthly_carrying_cost_pct must satisfy 0 <= rate <= 25, got {monthly_carrying_cost_pct!r}"
        )

    fee_rate_pct_dec = _parse_strict_decimal(fee_rate_pct, "fee_rate_pct")
    if not (_ZERO <= fee_rate_pct_dec < Decimal(50)):
        raise ValueError(f"fee_rate_pct must satisfy 0 <= rate < 50, got {fee_rate_pct!r}")
    fee_rate_dec = fee_rate_pct_dec / _HUNDRED

    shipping_raw_dec = _parse_strict_decimal(shipping_per_unit_usd, "shipping_per_unit_usd")
    if shipping_raw_dec < _ZERO:
        raise ValueError(f"shipping_per_unit_usd must be >= 0, got {shipping_per_unit_usd!r}")
    shipping_cents = _to_cents(shipping_raw_dec)
    shipping_dec = Decimal(shipping_cents) / _HUNDRED

    if isinstance(holding_horizon_months, bool) or not isinstance(holding_horizon_months, int):
        raise ValueError(
            f"holding_horizon_months must be an integer in [1, 36], got {holding_horizon_months!r}"
        )
    if not (1 <= holding_horizon_months <= 36):
        raise ValueError(
            f"holding_horizon_months must satisfy 1 <= months <= 36, got {holding_horizon_months!r}"
        )

    if not isinstance(markdown_tiers_pct, (list, tuple)) or len(markdown_tiers_pct) == 0:
        raise ValueError("markdown_tiers_pct must be a non-empty tuple or list of percentages")
    parsed_tiers_set: dict[Decimal, Decimal] = {}
    for idx, raw_tier in enumerate(markdown_tiers_pct):
        t_dec = _parse_strict_decimal(raw_tier, f"markdown_tiers_pct[{idx}]")
        if not (_ZERO <= t_dec <= _HUNDRED):
            raise ValueError(
                f"markdown_tiers_pct[{idx}] must satisfy 0 <= discount <= 100, got {raw_tier!r}"
            )
        parsed_tiers_set[t_dec] = t_dec
    tiers_dec: tuple[Decimal, ...] = tuple(sorted(parsed_tiers_set.values()))

    # 2. Extract SKU inventory rows (dual-input support)
    as_of_date = ""
    inferred_shop = ""
    if isinstance(data, dict):
        as_of_date = _normalize_date(data.get("date"))
        inferred_shop = _clean_single_line(data.get("shop") or "")
        source_mode, normalized_rows = _extract_from_close(data)
    elif isinstance(data, (list, tuple)):
        dict_rows = [r for r in data if isinstance(r, dict)]
        if dict_rows:
            inferred_shop = _clean_single_line(dict_rows[0].get("shop") or "")
            source_mode = "inventory_list"
            normalized_rows = [
                _normalize_inventory_row(r, row_index=i, fallback_prefix="inventory")
                for i, r in enumerate(dict_rows, 1)
            ]
        else:
            source_mode = "empty"
            normalized_rows = []
    else:
        raise ValueError("data must be a list of inventory SKU dicts or a close dict")

    clean_shop_arg = _clean_single_line(shop)
    if clean_shop_arg and clean_shop_arg != "our shop":
        resolved_shop = clean_shop_arg
    elif inferred_shop:
        resolved_shop = inferred_shop
    else:
        resolved_shop = clean_shop_arg or "our shop"

    # Exact minimum cash-positive clearance price: ceil_cent(shipping / (1 - fee_rate))
    min_clearance_dec = (shipping_dec / (_ONE - fee_rate_dec)).quantize(
        _CENT, rounding=ROUND_CEILING
    )
    min_clearance_cents = int(min_clearance_dec * _HUNDRED)
    min_clearance_usd = _cents_to_usd(min_clearance_cents)

    # 3. Analyze every SKU with exact Decimal integer-cent arithmetic
    skus: list[dict[str, Any]] = []
    for row in normalized_rows:
        on_hand = int(row["on_hand"])
        daily_velocity: Decimal = row["daily_velocity"]
        unit_cogs_cents = int(row["unit_cogs_cents"])
        retail_price_cents = int(row["retail_price_cents"])

        trapped_capital_cents = on_hand * unit_cogs_cents
        retail_value_cents = on_hand * retail_price_cents
        monthly_carrying_cost_cents = _round_int(
            Decimal(trapped_capital_cents) * monthly_carry_dec / _HUNDRED
        )
        annual_carrying_cost_cents = monthly_carrying_cost_cents * 12

        dos_dec: Decimal | None
        days_of_supply: float | None
        if daily_velocity > _ZERO:
            dos_val = (Decimal(on_hand) / daily_velocity).quantize(
                _TENTH, rounding=ROUND_HALF_UP
            )
            dos_dec = dos_val
            days_of_supply = 0.0 if dos_val == _ZERO else float(dos_val)
        else:
            dos_dec = None
            days_of_supply = None

        classification = _classify_sku(on_hand, daily_velocity, dos_dec)

        # GMROI: annualized gross profit / trapped capital
        retail_dec = Decimal(retail_price_cents) / _HUNDRED
        unit_cogs_dec = Decimal(unit_cogs_cents) / _HUNDRED
        unit_gross_profit = retail_dec * (_ONE - fee_rate_dec) - shipping_dec - unit_cogs_dec
        if unit_gross_profit < _ZERO:
            unit_gross_profit = _ZERO

        if daily_velocity > _ZERO and trapped_capital_cents > 0:
            annualized_gp = daily_velocity * _DAYS_PER_YEAR * unit_gross_profit
            trapped_dec = Decimal(trapped_capital_cents) / _HUNDRED
            gmroi = _dec_to_float(annualized_gp / trapped_dec, _CENT)
        else:
            gmroi = 0.0

        markdown_ladder = _build_markdown_ladder(
            on_hand=on_hand,
            daily_velocity=daily_velocity,
            retail_price_cents=retail_price_cents,
            monthly_carrying_cost_cents=monthly_carrying_cost_cents,
            classification=classification,
            fee_rate=fee_rate_dec,
            shipping_dec=shipping_dec,
            holding_horizon_months=holding_horizon_months,
            tiers_dec=tiers_dec,
        )

        rec_action, rec_md_pct, sku_cash_freed_cents, sku_carry_avoided_cents = (
            _select_recommendation(
                classification=classification,
                markdown_ladder=markdown_ladder,
            )
        )

        skus.append(
            {
                "sku": row["sku"],
                "product": row["product"],
                "supplier": row["supplier"],
                "on_hand": on_hand,
                "daily_velocity": _dec_to_float(daily_velocity, _MILLI),
                "days_of_supply": days_of_supply,
                "unit_cogs_cents": unit_cogs_cents,
                "unit_cogs_usd": _cents_to_usd(unit_cogs_cents),
                "retail_price_cents": retail_price_cents,
                "retail_price_usd": _cents_to_usd(retail_price_cents),
                "trapped_capital_cents": trapped_capital_cents,
                "trapped_capital_usd": _cents_to_usd(trapped_capital_cents),
                "retail_value_cents": retail_value_cents,
                "retail_value_usd": _cents_to_usd(retail_value_cents),
                "monthly_carrying_cost_cents": monthly_carrying_cost_cents,
                "monthly_carrying_cost_usd": _cents_to_usd(monthly_carrying_cost_cents),
                "annual_carrying_cost_cents": annual_carrying_cost_cents,
                "annual_carrying_cost_usd": _cents_to_usd(annual_carrying_cost_cents),
                "gmroi": gmroi,
                "classification": classification,
                "min_cash_positive_clearance_price_cents": min_clearance_cents,
                "min_cash_positive_clearance_price_usd": min_clearance_usd,
                "recommended_action": rec_action,
                "recommended_markdown_pct": rec_md_pct,
                "projected_cash_freed_cents": sku_cash_freed_cents,
                "projected_cash_freed_usd": _cents_to_usd(sku_cash_freed_cents),
                "carrying_cost_avoided_cents": sku_carry_avoided_cents,
                "carrying_cost_avoided_usd": _cents_to_usd(sku_carry_avoided_cents),
                "markdown_ladder": markdown_ladder,
                "citation": row["citation"],
            }
        )

    # Sort deterministically: most severe aging first, then largest trapped capital, then name/sku
    skus.sort(
        key=lambda s: (
            _CLASS_SEVERITY.get(str(s["classification"]), 9),
            -int(s["trapped_capital_cents"]),
            str(s["product"]).lower(),
            str(s["sku"]).lower(),
        )
    )

    # 4. Exact integer-cent portfolio rollups & capital conservation verification
    total_units_on_hand = sum(int(s["on_hand"]) for s in skus)
    total_trapped_capital_cents = sum(int(s["trapped_capital_cents"]) for s in skus)
    total_retail_value_cents = sum(int(s["retail_value_cents"]) for s in skus)
    monthly_carrying_bleed_cents = sum(int(s["monthly_carrying_cost_cents"]) for s in skus)
    annual_carrying_bleed_cents = sum(int(s["annual_carrying_cost_cents"]) for s in skus)
    projected_cash_freed_cents = sum(int(s["projected_cash_freed_cents"]) for s in skus)
    carrying_cost_avoided_cents = sum(int(s["carrying_cost_avoided_cents"]) for s in skus)
    projected_net_recovery_cents = projected_cash_freed_cents + carrying_cost_avoided_cents

    by_classification: dict[str, dict[str, Any]] = {}
    for cls in STOCK_CLASSIFICATIONS:
        cls_skus = [s for s in skus if s["classification"] == cls]
        cls_units = sum(int(s["on_hand"]) for s in cls_skus)
        cls_cap_cents = sum(int(s["trapped_capital_cents"]) for s in cls_skus)
        cls_ret_cents = sum(int(s["retail_value_cents"]) for s in cls_skus)
        cls_carry_cents = sum(int(s["monthly_carrying_cost_cents"]) for s in cls_skus)
        share_pct = (
            _dec_to_float(
                Decimal(cls_cap_cents) * _HUNDRED / Decimal(total_trapped_capital_cents), _TENTH
            )
            if total_trapped_capital_cents > 0
            else 0.0
        )
        by_classification[cls] = {
            "sku_count": len(cls_skus),
            "units_on_hand": cls_units,
            "trapped_capital_cents": cls_cap_cents,
            "trapped_capital_usd": _cents_to_usd(cls_cap_cents),
            "retail_value_cents": cls_ret_cents,
            "retail_value_usd": _cents_to_usd(cls_ret_cents),
            "monthly_carrying_cost_cents": cls_carry_cents,
            "monthly_carrying_cost_usd": _cents_to_usd(cls_carry_cents),
            "capital_share_pct": share_pct,
        }

    dead_and_slow_capital_cents = int(
        by_classification["DEAD_STOCK"]["trapped_capital_cents"]
    ) + int(by_classification["SLOW_MOVER"]["trapped_capital_cents"])
    overstock_capital_cents = int(by_classification["OVERSTOCK"]["trapped_capital_cents"])

    class_capital_sum = sum(
        int(by_classification[cls]["trapped_capital_cents"]) for cls in STOCK_CLASSIFICATIONS
    )
    sku_capital_sum = sum(int(s["trapped_capital_cents"]) for s in skus)
    capital_conservation_verified = (
        sku_capital_sum == total_trapped_capital_cents
        and class_capital_sum == total_trapped_capital_cents
    )

    liquidation_candidates = [
        {
            "sku": s["sku"],
            "product": s["product"],
            "classification": s["classification"],
            "on_hand": s["on_hand"],
            "days_of_supply": s["days_of_supply"],
            "trapped_capital_usd": s["trapped_capital_usd"],
            "monthly_carrying_cost_usd": s["monthly_carrying_cost_usd"],
            "recommended_action": s["recommended_action"],
            "recommended_markdown_pct": s["recommended_markdown_pct"],
            "projected_cash_freed_usd": s["projected_cash_freed_usd"],
            "carrying_cost_avoided_usd": s["carrying_cost_avoided_usd"],
            "citation": s["citation"],
        }
        for s in skus
        if s["classification"] in _ACTIONABLE_CLASSES
    ]

    if not skus:
        summary = (
            f"No inventory SKUs found for {resolved_shop} — "
            "nothing to classify or liquidate."
        )
    else:
        dead_cnt = by_classification["DEAD_STOCK"]["sku_count"]
        slow_cnt = by_classification["SLOW_MOVER"]["sku_count"]
        over_cnt = by_classification["OVERSTOCK"]["sku_count"]
        summary = (
            f"Analyzed {len(skus)} SKU(s) ({total_units_on_hand:,} units) for {resolved_shop}: "
            f"{_fmt_usd(_cents_to_usd(total_trapped_capital_cents))} trapped capital "
            f"({_fmt_usd(_cents_to_usd(dead_and_slow_capital_cents))} dead/slow across "
            f"{dead_cnt} dead + {slow_cnt} slow, {over_cnt} overstock) · "
            f"bleeding {_fmt_usd(_cents_to_usd(monthly_carrying_bleed_cents))}/mo · "
            f"markdown plan frees {_fmt_usd(_cents_to_usd(projected_cash_freed_cents))} cash + "
            f"{_fmt_usd(_cents_to_usd(carrying_cost_avoided_cents))} carrying avoided"
        )

    return {
        "schema_version": DEAD_STOCK_SCHEMA_VERSION,
        "shop": resolved_shop,
        "as_of_date": as_of_date,
        "source_mode": source_mode,
        "parameters": {
            "monthly_carrying_cost_pct": _dec_to_float(monthly_carry_dec, _TENTH),
            "fee_rate_pct": _dec_to_float(fee_rate_pct_dec, _TENTH),
            "shipping_per_unit_usd": _cents_to_usd(shipping_cents),
            "holding_horizon_months": holding_horizon_months,
            "markdown_tiers_pct": [_dec_to_float(t, _TENTH) for t in tiers_dec],
            "min_cash_positive_clearance_price_usd": min_clearance_usd,
        },
        "sku_count": len(skus),
        "total_units_on_hand": total_units_on_hand,
        "total_trapped_capital_cents": total_trapped_capital_cents,
        "total_trapped_capital_usd": _cents_to_usd(total_trapped_capital_cents),
        "total_retail_value_cents": total_retail_value_cents,
        "total_retail_value_usd": _cents_to_usd(total_retail_value_cents),
        "dead_and_slow_capital_cents": dead_and_slow_capital_cents,
        "dead_and_slow_capital_usd": _cents_to_usd(dead_and_slow_capital_cents),
        "overstock_capital_cents": overstock_capital_cents,
        "overstock_capital_usd": _cents_to_usd(overstock_capital_cents),
        "monthly_carrying_bleed_cents": monthly_carrying_bleed_cents,
        "monthly_carrying_bleed_usd": _cents_to_usd(monthly_carrying_bleed_cents),
        "annual_carrying_bleed_cents": annual_carrying_bleed_cents,
        "annual_carrying_bleed_usd": _cents_to_usd(annual_carrying_bleed_cents),
        "projected_cash_freed_cents": projected_cash_freed_cents,
        "projected_cash_freed_usd": _cents_to_usd(projected_cash_freed_cents),
        "carrying_cost_avoided_cents": carrying_cost_avoided_cents,
        "carrying_cost_avoided_usd": _cents_to_usd(carrying_cost_avoided_cents),
        "projected_net_economic_recovery_cents": projected_net_recovery_cents,
        "projected_net_economic_recovery_usd": _cents_to_usd(projected_net_recovery_cents),
        "by_classification": by_classification,
        "capital_conservation_verified": capital_conservation_verified,
        "skus": skus,
        "liquidation_candidates": liquidation_candidates,
        "summary": summary,
        "deterministic": True,
        "free": True,
        "offline": True,
    }


# ---------------------------------------------------------------------------
# Deterministic Demo Fixture Generator
# ---------------------------------------------------------------------------


def make_demo_dead_stock_items(
    seed: int = 42,
    *,
    shop: str = "our shop",
) -> list[dict[str, Any]]:
    """Build 6 realistic demo SKUs spanning all 5 classifications with `[inventory.csv:N]` citations."""
    resolved_shop = _clean_single_line(shop) or "our shop"
    rng = random.Random(seed)
    jitter = 0 if seed == 42 else rng.randint(-2, 2)

    return [
        {
            "sku": "SKU-TOTE-01",
            "product": "Handwoven Canvas Tote Bag",
            "supplier": "Acme Textiles",
            "on_hand": max(10, 18 + jitter),
            "daily_velocity": 1.5,
            "unit_cogs_usd": 6.50,
            "retail_price_usd": 32.00,
            "shop": resolved_shop,
            "citation": "[inventory.csv:2]",
        },
        {
            "sku": "SKU-MUG-02",
            "product": "Speckled Stoneware Mug",
            "supplier": "Clay & Kiln Co",
            "on_hand": max(45, 65 + jitter * 3),
            "daily_velocity": 1.1,
            "unit_cogs_usd": 5.80,
            "retail_price_usd": 24.00,
            "shop": resolved_shop,
            "citation": "[inventory.csv:3]",
        },
        {
            "sku": "SKU-PRINT-03",
            "product": "Botanical Linen Art Print",
            "supplier": "Paper Mill Studio",
            "on_hand": max(110, 140 + jitter * 5),
            "daily_velocity": 1.0,
            "unit_cogs_usd": 7.50,
            "retail_price_usd": 28.00,
            "shop": resolved_shop,
            "citation": "[inventory.csv:4]",
        },
        {
            "sku": "SKU-SCARF-04",
            "product": "Merino Knit Winter Scarf",
            "supplier": "Highland Wool Co",
            "on_hand": max(130, 160 + jitter * 5),
            "daily_velocity": 0.5,
            "unit_cogs_usd": 14.00,
            "retail_price_usd": 44.00,
            "shop": resolved_shop,
            "citation": "[inventory.csv:5]",
        },
        {
            "sku": "SKU-CANDLE-05",
            "product": "Holiday Spiced Pine Candle (2025 Ed.)",
            "supplier": "Northern Wax Works",
            "on_hand": max(140, 180 + jitter * 6),
            "daily_velocity": 0.0,
            "unit_cogs_usd": 9.50,
            "retail_price_usd": 29.00,
            "shop": resolved_shop,
            "citation": "[inventory.csv:6]",
        },
        {
            "sku": "SKU-VASE-06",
            "product": "Terracotta Fluted Floor Vase",
            "supplier": "Solstice Ceramics",
            "on_hand": max(75, 95 + jitter * 4),
            "daily_velocity": 0.15,
            "unit_cogs_usd": 18.00,
            "retail_price_usd": 54.00,
            "shop": resolved_shop,
            "citation": "[inventory.csv:7]",
        },
    ]


# ---------------------------------------------------------------------------
# Terminal & Markdown Renderers
# ---------------------------------------------------------------------------


def render_dead_stock_terminal(report: dict[str, Any]) -> str:
    """Render a crisp, monospace terminal report for dead-stock & markdown liquidation."""
    rep = _as_dict(report)
    shop = _clean_single_line(rep.get("shop") or "our shop")
    schema = _clean_single_line(rep.get("schema_version") or DEAD_STOCK_SCHEMA_VERSION)
    as_of = _clean_single_line(rep.get("as_of_date") or "n/a")
    summary = _clean_single_line(rep.get("summary") or "")
    params = _as_dict(rep.get("parameters"))
    by_cls = _as_dict(rep.get("by_classification"))
    skus = [s for s in (rep.get("skus") or []) if isinstance(s, dict)]

    sku_count = int(rep.get("sku_count", len(skus)) or 0)
    total_units = int(rep.get("total_units_on_hand", 0) or 0)
    total_cap = rep.get("total_trapped_capital_usd", 0.0)
    dead_slow_cap = rep.get("dead_and_slow_capital_usd", 0.0)
    over_cap = rep.get("overstock_capital_usd", 0.0)
    mo_bleed = rep.get("monthly_carrying_bleed_usd", 0.0)
    yr_bleed = rep.get("annual_carrying_bleed_usd", 0.0)
    cash_freed = rep.get("projected_cash_freed_usd", 0.0)
    carry_avoided = rep.get("carrying_cost_avoided_usd", 0.0)
    conserved = bool(rep.get("capital_conservation_verified", False))

    bar = "=" * 102
    sep = "-" * 102
    lines: list[str] = [
        bar,
        f"OMNI-ONE DEAD-STOCK, CARRYING-COST & LIQUIDATION PLANNER | {shop} | {schema}",
        summary or f"Analyzed {sku_count} SKU(s) for {shop}",
        bar,
        (
            f"  As Of: {as_of} | SKUs: {sku_count} | Units On Hand: {total_units:,} | "
            f"Capital Conservation: {'VERIFIED' if conserved else 'UNVERIFIED'}"
        ),
        (
            f"  Trapped Capital: {_fmt_usd(total_cap)} "
            f"(Dead+Slow: {_fmt_usd(dead_slow_cap)} | Overstock: {_fmt_usd(over_cap)})"
        ),
        (
            f"  Carrying Bleed: {_fmt_usd(mo_bleed)}/mo ({_fmt_usd(yr_bleed)}/yr) | "
            f"Liquidation Recovery: {_fmt_usd(cash_freed)} cash + {_fmt_usd(carry_avoided)} carrying avoided"
        ),
    ]

    if params:
        lines.append(
            f"  Assumptions: Carrying {_fmt_pct(params.get('monthly_carrying_cost_pct', 2.0))}/mo | "
            f"Fee {_fmt_pct(params.get('fee_rate_pct', 8.5))} | "
            f"Shipping {_fmt_usd(params.get('shipping_per_unit_usd', 4.50))}/u | "
            f"Horizon {int(params.get('holding_horizon_months', 6))}mo | "
            f"Cash+ Floor {_fmt_usd(params.get('min_cash_positive_clearance_price_usd', 0.0))}"
        )

    lines.extend(["", "CLASSIFICATION BREAKDOWN", sep])
    lines.append(
        f"  {'Classification':<16} {'SKUs':>5} {'Units':>8} {'Trapped $':>12} "
        f"{'Share':>8} {'Carry/mo':>11} {'Retail $':>12}"
    )
    lines.append(sep)
    for cls in STOCK_CLASSIFICATIONS:
        bucket = _as_dict(by_cls.get(cls))
        lines.append(
            f"  {cls:<16} "
            f"{int(bucket.get('sku_count', 0)):>5} "
            f"{int(bucket.get('units_on_hand', 0)):>8,} "
            f"{_fmt_usd(bucket.get('trapped_capital_usd', 0.0)):>12} "
            f"{_fmt_pct(bucket.get('capital_share_pct', 0.0)):>8} "
            f"{_fmt_usd(bucket.get('monthly_carrying_cost_usd', 0.0)):>11} "
            f"{_fmt_usd(bucket.get('retail_value_usd', 0.0)):>12}"
        )

    lines.extend(["", "SKU AGING, CARRYING COST & RECOMMENDED ACTION", sep])
    if not skus:
        lines.append("  No inventory SKUs to analyze.")
    else:
        lines.append(
            f"  {'Product':<24} {'Class':<11} {'Qty':>5} {'DOS':>7} "
            f"{'Trapped':>10} {'Carry/mo':>9} {'GMROI':>6} {'Action':<18} {'Md%':>5}"
        )
        lines.append(sep)
        for s in skus:
            prod = _clean_single_line(s.get("product") or s.get("sku") or "")[:24]
            cls_name = str(s.get("classification") or "")[:11]
            qty = int(s.get("on_hand", 0) or 0)
            dos_raw = s.get("days_of_supply")
            dos_str = f"{float(dos_raw):.1f}d" if dos_raw is not None else "inf"
            trapped = _fmt_usd(s.get("trapped_capital_usd", 0.0))
            carry = _fmt_usd(s.get("monthly_carrying_cost_usd", 0.0))
            gmroi_str = f"{float(s.get('gmroi', 0.0)):.2f}x"
            action = str(s.get("recommended_action") or "")[:18]
            md_str = _fmt_pct(s.get("recommended_markdown_pct", 0.0))
            cite = _clean_single_line(s.get("citation") or "")
            lines.append(
                f"  {prod:<24} {cls_name:<11} {qty:>5} {dos_str:>7} "
                f"{trapped:>10} {carry:>9} {gmroi_str:>6} {action:<18} {md_str:>5}"
            )
            if cite:
                lines.append(f"    Evidence: {cite}")

        actionable = [s for s in skus if s.get("classification") in _ACTIONABLE_CLASSES]
        if actionable:
            lines.extend(["", "LIQUIDATION MARKDOWN LADDERS (ACTIONABLE SKUS)", sep])
            for s in actionable:
                prod = _clean_single_line(s.get("product") or s.get("sku") or "")
                rec_md = _fmt_pct(s.get("recommended_markdown_pct", 0.0))
                floor_u = _fmt_usd(s.get("min_cash_positive_clearance_price_usd", 0.0))
                lines.append(
                    f"  {prod} [{s.get('classification')}] — Rec: {s.get('recommended_action')} "
                    f"@ {rec_md} (Cash+ Floor: {floor_u}) {s.get('citation', '')}"
                )
                lines.append(
                    f"    {'Disc':>6} {'Price':>9} {'Net/u':>9} {'Cleared':>8} "
                    f"{'Cash Rec':>11} {'Carry Avd':>11} {'Net Econ':>11} {'Cash+'}"
                )
                for tier in s.get("markdown_ladder") or []:
                    if not isinstance(tier, dict):
                        continue
                    mark = "*" if float(tier.get("discount_pct", 0.0)) == float(
                        s.get("recommended_markdown_pct", -1.0)
                    ) and float(s.get("recommended_markdown_pct", 0.0)) > 0.0 else " "
                    pos = "YES" if tier.get("cash_positive") else "NO"
                    lines.append(
                        f"  {mark} {_fmt_pct(tier.get('discount_pct', 0.0)):>6} "
                        f"{_fmt_usd(tier.get('clearance_price_usd', 0.0)):>9} "
                        f"{_fmt_usd(tier.get('net_cash_per_unit_usd', 0.0)):>9} "
                        f"{int(tier.get('units_cleared', 0)):>8} "
                        f"{_fmt_usd(tier.get('total_cash_recovered_usd', 0.0)):>11} "
                        f"{_fmt_usd(tier.get('carrying_cost_avoided_usd', 0.0)):>11} "
                        f"{_fmt_usd(tier.get('net_economic_recovery_usd', 0.0)):>11} "
                        f"{pos}"
                    )

    lines.append(bar)
    return "\n".join(lines) + "\n"


def render_dead_stock_markdown(report: dict[str, Any]) -> str:
    """Render a PR/Slack/digest-ready Markdown report for dead-stock & liquidation planning."""
    rep = _as_dict(report)
    shop = _md_escape(rep.get("shop") or "our shop")
    schema = _md_escape(rep.get("schema_version") or DEAD_STOCK_SCHEMA_VERSION)
    as_of = _md_escape(rep.get("as_of_date") or "n/a")
    summary = _clean_single_line(rep.get("summary") or "")
    params = _as_dict(rep.get("parameters"))
    by_cls = _as_dict(rep.get("by_classification"))
    skus = [s for s in (rep.get("skus") or []) if isinstance(s, dict)]

    sku_count = int(rep.get("sku_count", len(skus)) or 0)
    total_units = int(rep.get("total_units_on_hand", 0) or 0)
    total_cap = rep.get("total_trapped_capital_usd", 0.0)
    dead_slow_cap = rep.get("dead_and_slow_capital_usd", 0.0)
    over_cap = rep.get("overstock_capital_usd", 0.0)
    mo_bleed = rep.get("monthly_carrying_bleed_usd", 0.0)
    yr_bleed = rep.get("annual_carrying_bleed_usd", 0.0)
    cash_freed = rep.get("projected_cash_freed_usd", 0.0)
    carry_avoided = rep.get("carrying_cost_avoided_usd", 0.0)
    conserved = bool(rep.get("capital_conservation_verified", False))

    lines: list[str] = [
        f"## Omni-One Dead-Stock, Carrying-Cost & Liquidation Planner: {shop}",
        "",
        f"> **{summary or f'Analyzed {sku_count} SKU(s) for {shop}'}**",
        "",
        (
            f"- **Schema**: `{schema}` | **As Of**: `{as_of}` | **SKUs**: `{sku_count}` "
            f"(`{total_units:,}` units on hand) | **Capital Conservation**: "
            f"`{'VERIFIED' if conserved else 'UNVERIFIED'}`"
        ),
        (
            f"- **Trapped Capital**: `{_fmt_usd(total_cap)}` "
            f"(**Dead + Slow**: `{_fmt_usd(dead_slow_cap)}` | **Overstock**: `{_fmt_usd(over_cap)}`)"
        ),
        (
            f"- **Carrying Cost Bleed**: `{_fmt_usd(mo_bleed)}/mo` (`{_fmt_usd(yr_bleed)}/yr`) | "
            f"**Projected Liquidation Recovery**: `{_fmt_usd(cash_freed)}` cash + "
            f"`{_fmt_usd(carry_avoided)}` carrying avoided"
        ),
    ]

    if params:
        lines.append(
            f"- **Model Assumptions**: Carrying `{_fmt_pct(params.get('monthly_carrying_cost_pct', 2.0))}/mo` | "
            f"Fee `{_fmt_pct(params.get('fee_rate_pct', 8.5))}` | "
            f"Shipping `{_fmt_usd(params.get('shipping_per_unit_usd', 4.50))}/unit` | "
            f"Horizon `{int(params.get('holding_horizon_months', 6))} mo` | "
            f"Min Cash-Positive Price `{_fmt_usd(params.get('min_cash_positive_clearance_price_usd', 0.0))}`"
        )

    lines.extend(
        [
            "",
            "### Inventory Classification Breakdown",
            "",
            "| Classification | SKUs | Units | Trapped Capital | Share | Carrying / mo | Retail Value |",
            "| --- | ---: | ---: | ---: | ---: | ---: | ---: |",
        ]
    )
    for cls in STOCK_CLASSIFICATIONS:
        bucket = _as_dict(by_cls.get(cls))
        lines.append(
            f"| `{cls}` "
            f"| {int(bucket.get('sku_count', 0))} "
            f"| {int(bucket.get('units_on_hand', 0)):,} "
            f"| {_fmt_usd(bucket.get('trapped_capital_usd', 0.0))} "
            f"| {_fmt_pct(bucket.get('capital_share_pct', 0.0))} "
            f"| {_fmt_usd(bucket.get('monthly_carrying_cost_usd', 0.0))} "
            f"| {_fmt_usd(bucket.get('retail_value_usd', 0.0))} |"
        )

    lines.extend(["", "### SKU Aging & Liquidation Actions", ""])
    if not skus:
        lines.append("_No inventory SKUs to analyze._")
    else:
        lines.extend(
            [
                (
                    "| SKU | Product | Class | On Hand | Velocity/d | DOS | "
                    "Trapped Capital | Carry/mo | GMROI | Action | Rec. Markdown | Citation |"
                ),
                "| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | --- | ---: | --- |",
            ]
        )
        for s in skus:
            sku_code = _md_escape(s.get("sku") or "")
            prod = _md_escape(s.get("product") or "")
            cls_name = _md_escape(s.get("classification") or "")
            qty = int(s.get("on_hand", 0) or 0)
            vel = f"{float(s.get('daily_velocity', 0.0)):.2f}"
            dos_raw = s.get("days_of_supply")
            dos_str = f"{float(dos_raw):.1f}d" if dos_raw is not None else "∞"
            trapped = _fmt_usd(s.get("trapped_capital_usd", 0.0))
            carry = _fmt_usd(s.get("monthly_carrying_cost_usd", 0.0))
            gmroi_str = f"{float(s.get('gmroi', 0.0)):.2f}x"
            action = _md_escape(s.get("recommended_action") or "")
            rec_md = _fmt_pct(s.get("recommended_markdown_pct", 0.0))
            cite = _md_escape(s.get("citation") or "")
            lines.append(
                f"| `{sku_code}` | {prod} | `{cls_name}` | {qty:,} | {vel} | {dos_str} | "
                f"{trapped} | {carry} | {gmroi_str} | `{action}` | **{rec_md}** | `{cite}` |"
            )

        actionable = [s for s in skus if s.get("classification") in _ACTIONABLE_CLASSES]
        if actionable:
            lines.extend(["", "### Liquidation Markdown Ladders", ""])
            for s in actionable:
                prod = _md_escape(s.get("product") or s.get("sku") or "")
                sku_code = _md_escape(s.get("sku") or "")
                cls_name = _md_escape(s.get("classification") or "")
                rec_md = _fmt_pct(s.get("recommended_markdown_pct", 0.0))
                floor_u = _fmt_usd(s.get("min_cash_positive_clearance_price_usd", 0.0))
                cite = _md_escape(s.get("citation") or "")
                lines.extend(
                    [
                        (
                            f"#### `{sku_code}` — {prod} (`{cls_name}`, Rec: `{s.get('recommended_action')}` "
                            f"@ **{rec_md}**, Cash-Positive Floor `{floor_u}`, `{cite}`)"
                        ),
                        "",
                        (
                            "| Discount | Clearance Price | Net Cash / Unit | Units Cleared | "
                            "Cash Recovered | Carrying Avoided | Net Economic Recovery | Cash Positive |"
                        ),
                        "| ---: | ---: | ---: | ---: | ---: | ---: | ---: | :---: |",
                    ]
                )
                for tier in s.get("markdown_ladder") or []:
                    if not isinstance(tier, dict):
                        continue
                    pos_label = "Yes" if tier.get("cash_positive") else "No"
                    lines.append(
                        f"| {_fmt_pct(tier.get('discount_pct', 0.0))} "
                        f"| {_fmt_usd(tier.get('clearance_price_usd', 0.0))} "
                        f"| {_fmt_usd(tier.get('net_cash_per_unit_usd', 0.0))} "
                        f"| {int(tier.get('units_cleared', 0)):,} "
                        f"| {_fmt_usd(tier.get('total_cash_recovered_usd', 0.0))} "
                        f"| {_fmt_usd(tier.get('carrying_cost_avoided_usd', 0.0))} "
                        f"| {_fmt_usd(tier.get('net_economic_recovery_usd', 0.0))} "
                        f"| {pos_label} |"
                    )
                lines.append("")

    return "\n".join(lines).rstrip() + "\n"


__all__ = [
    "DEAD_STOCK_SCHEMA_VERSION",
    "STOCK_CLASSIFICATIONS",
    "analyze_dead_stock",
    "make_demo_dead_stock_items",
    "render_dead_stock_terminal",
    "render_dead_stock_markdown",
]
