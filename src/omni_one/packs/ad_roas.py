"""
Multi-Channel Ad-Spend POAS, Break-Even ROAS & Stop-Loss Budget Reallocator (Pure Deterministic Sidecar).
=========================================================================================================
Translates multi-channel ad campaign performance (Meta, Google, TikTok Ads, Etsy Ads, Pinterest,
Amazon PPC, Email/Klaviyo) plus merchant contribution margin (explicit or derived directly from
a sealed Omni-One Daily Close) into:
  1. Exact Break-Even ROAS, Target ROAS, and Scale POAS thresholds.
  2. Penny-exact per-campaign Gross Contribution, Net Profit After Ads, ROAS, POAS (Profit on Ad
     Spend), CPA, AOV, Max Allowable CPA, and deterministic stop-loss verdicts
     (`SCALE`, `OPTIMIZE`, `CAP_BUDGET`, `PAUSE_IMMEDIATELY`).
  3. Zero-Sum Budget Reallocation Plan powered by exact rational Hamilton Largest-Remainder
     integer-cent apportionment (`sum(shifts_in_cents) == sum(shifts_out_cents)` when profitable
     recipients exist, or 100% cash preservation preventing net loss when no campaign is profitable).
  4. Exact period and 30-day projected profit lift (`projected_period_profit_lift_usd`,
     `projected_30d_profit_lift_usd`) plus verbatim `[file:line]` evidence citations.

Design guarantees:
- 100% exact `decimal.Decimal` integer-cent math (`ROUND_HALF_UP`) + exact `fractions.Fraction`
  Hamilton Largest-Remainder apportionment (`budget_conservation_verified: True` on every input).
- Pure sidecar: NEVER mutates caller `campaigns`, `close`, or rendered `report`.
- Zero third-party dependencies (Python stdlib only), zero LLM arithmetic, offline, $0,
  Python 3.10+ compatible.
"""
from __future__ import annotations

import math
import random
import re
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation
from fractions import Fraction
from typing import Any

AD_ROAS_SCHEMA_VERSION = "ad-roas-1.0"

SUPPORTED_AD_CHANNELS: tuple[str, ...] = (
    "meta",
    "google",
    "tiktok_ads",
    "etsy_ads",
    "pinterest",
    "amazon_ppc",
    "email_klaviyo",
)

AD_VERDICTS: tuple[str, ...] = (
    "SCALE",
    "OPTIMIZE",
    "CAP_BUDGET",
    "PAUSE_IMMEDIATELY",
)

_ZERO = Decimal(0)
_ONE = Decimal(1)
_CENT = Decimal("0.01")
_MILLI = Decimal("0.001")
_TEN_THOUSANDTH = Decimal("0.0001")
_TENTH = Decimal("0.1")
_HUNDRED = Decimal(100)
_DAYS_30 = Decimal(30)
_DEFAULT_CONTRIBUTION_MARGIN_PCT = Decimal("55.0")
_PAUSE_POAS_THRESHOLD = Decimal("0.85")
_CAP_TRIM_FRACTION = Decimal("0.25")
_CHANNEL_SLUG_RE = re.compile(r"[^a-z0-9_]+")

_CHANNEL_LABELS: dict[str, str] = {
    "meta": "Meta Ads",
    "google": "Google Ads",
    "tiktok_ads": "TikTok Ads",
    "etsy_ads": "Etsy Ads",
    "pinterest": "Pinterest Ads",
    "amazon_ppc": "Amazon PPC",
    "email_klaviyo": "Email (Klaviyo)",
}


# ---------------------------------------------------------------------------
# Exact Decimal & Formatting Helpers
# ---------------------------------------------------------------------------


def _as_dict(value: Any) -> dict[str, Any]:
    return value if isinstance(value, dict) else {}


def _clean_single_line(text: Any) -> str:
    return " ".join(str(text or "").replace("\r", " ").replace("\n", " ").split())


def _md_escape(text: Any) -> str:
    return _clean_single_line(text).replace("|", "\\|")


def _normalize_channel(raw: Any) -> str:
    cleaned = _clean_single_line(raw).lower().replace("-", "_").replace(" ", "_")
    cleaned = _CHANNEL_SLUG_RE.sub("_", cleaned).strip("_")
    return cleaned or "unknown"


def _parse_strict_decimal(value: Any, name: str) -> Decimal:
    """Strictly parse a numeric scalar into a finite `Decimal`, rejecting bool/NaN/Inf."""
    if value is None or isinstance(value, bool):
        raise ValueError(f"{name} must be a finite number, got {value!r}")
    if isinstance(value, Decimal):
        dec = value
    elif isinstance(value, int):
        dec = Decimal(value)
    elif isinstance(value, float):
        if math.isnan(value) or math.isinf(value):
            raise ValueError(f"{name} must be finite, got {value!r}")
        # Converting via str(float) avoids IEEE-754 binary noise (e.g. 2.675 -> 2.674999...).
        dec = Decimal(str(value))
    else:
        raw = str(value).strip().replace(",", "")
        if not raw:
            raise ValueError(f"{name} must be a finite number, got {value!r}")
        try:
            dec = Decimal(raw)
        except (InvalidOperation, ValueError) as exc:
            raise ValueError(f"{name} must be a finite number, got {value!r}") from exc
    if dec.is_nan() or dec.is_infinite():
        raise ValueError(f"{name} must be finite, got {value!r}")
    return dec


def _parse_non_negative_int(value: Any, name: str, *, default: int = 0) -> int:
    """Strictly parse a non-negative integer count (accepts integral floats like `12.0`)."""
    if value is None:
        return default
    dec = _parse_strict_decimal(value, name)
    if dec < _ZERO or dec != int(dec):
        raise ValueError(f"{name} must be a non-negative integer, got {value!r}")
    return int(dec)


def _to_decimal_safe(value: Any, default: Decimal = _ZERO) -> Decimal:
    """Lenient finite `Decimal` parser used by close derivation & renderers."""
    try:
        return _parse_strict_decimal(value, "value")
    except ValueError:
        return default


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
        dec = Decimal("0.00") if decimals == 2 else (Decimal("0") if decimals == 0 else Decimal("0.0"))
    fmt = f"{{:.{decimals}f}}%"
    if signed:
        prefix = "+" if dec >= _ZERO else "-"
        return f"{prefix}{fmt.format(abs(dec))}"
    return fmt.format(dec)


def _fmt_mult(value: Decimal | float | int, *, decimals: int = 2) -> str:
    quant = _MILLI if decimals == 3 else _CENT
    dec = _to_decimal_safe(value).quantize(quant, rounding=ROUND_HALF_UP)
    if dec == _ZERO:
        dec = Decimal("0.000") if decimals == 3 else Decimal("0.00")
    return f"{dec:.{decimals}f}x"


# ---------------------------------------------------------------------------
# Exact Hamilton Largest-Remainder Integer-Cent Apportionment
# ---------------------------------------------------------------------------


def _apportion_cents(total_cents: int, weights: list[Decimal]) -> list[int]:
    """Apportion `total_cents` across `weights` via exact Hamilton largest-remainder method.

    Uses exact `fractions.Fraction` quotas `q_i = total_cents * weight_i / sum(weights)` so
    `sum(allocated) == total_cents` holds identically with zero precision drift. Ties on equal
    remainders break deterministically by lowest index.
    """
    if isinstance(total_cents, bool) or not isinstance(total_cents, int) or total_cents < 0:
        raise ValueError(f"total_cents must be a non-negative int, got {total_cents!r}")
    n = len(weights)
    if n == 0:
        if total_cents == 0:
            return []
        raise ValueError("Cannot apportion positive total_cents across empty weights")

    frac_weights: list[Fraction] = []
    for idx, w in enumerate(weights):
        if w < _ZERO or w.is_nan() or w.is_infinite():
            raise ValueError(f"weights[{idx}] must be a finite non-negative Decimal, got {w!r}")
        frac_weights.append(Fraction(w))

    if total_cents == 0:
        return [0] * n

    total_weight = sum(frac_weights, Fraction(0))
    if total_weight == 0:
        frac_weights = [Fraction(1)] * n
        total_weight = Fraction(n)

    floors: list[int] = []
    remainders: list[tuple[Fraction, int]] = []
    total_frac = Fraction(total_cents)

    for idx, fw in enumerate(frac_weights):
        quota = (total_frac * fw) / total_weight
        floor_i = quota.numerator // quota.denominator
        rem_i = quota - floor_i
        floors.append(floor_i)
        remainders.append((rem_i, idx))

    leftover = total_cents - sum(floors)
    remainders.sort(key=lambda pair: (-pair[0], pair[1]))

    allocated = list(floors)
    for k in range(leftover):
        _, target_idx = remainders[k]
        allocated[target_idx] += 1

    if sum(allocated) != total_cents:
        raise AssertionError(
            f"Hamilton apportionment invariant violated: {sum(allocated)} != {total_cents}"
        )
    return allocated


# ---------------------------------------------------------------------------
# Contribution Margin Derivation & Verdict Classification
# ---------------------------------------------------------------------------


def _derive_contribution_margin_pct(
    *,
    contribution_margin_pct: float | None,
    close: dict[str, Any] | None,
) -> tuple[Decimal, str]:
    """Resolve `(contribution_margin_pct_decimal, source)` cleanly without mutating inputs."""
    if contribution_margin_pct is not None:
        return (
            _parse_strict_decimal(contribution_margin_pct, "contribution_margin_pct"),
            "explicit",
        )

    if close is not None:
        if not isinstance(close, dict):
            raise ValueError(f"close must be a dict or None, got {type(close).__name__}")
        kpis = _as_dict(close.get("kpis"))
        gmv = _to_decimal_safe(kpis.get("gmv"), _ZERO)
        if gmv > _ZERO:
            fees = _to_decimal_safe(kpis.get("fees"), _ZERO)
            shipping = _to_decimal_safe(kpis.get("shipping"), _ZERO)
            cogs = _to_decimal_safe(kpis.get("cogs"), _ZERO)
            raw_cm_pct = ((gmv - fees - shipping - cogs) / gmv) * _HUNDRED
            if raw_cm_pct <= _ZERO or raw_cm_pct > _HUNDRED:
                raise ValueError(
                    "Derived contribution_margin_pct from close must satisfy "
                    f"0 < contribution_margin_pct <= 100, got {raw_cm_pct:.4f}%"
                )
            quantized = raw_cm_pct.quantize(_CENT, rounding=ROUND_HALF_UP)
            if quantized <= _ZERO:
                quantized = raw_cm_pct.quantize(_TEN_THOUSANDTH, rounding=ROUND_HALF_UP)
            return quantized, "daily_close"

    return _DEFAULT_CONTRIBUTION_MARGIN_PCT, "default"


def _classify_campaign(
    *,
    spend_cents: int,
    poas_exact: Decimal,
    scale_poas_threshold: Decimal,
) -> str:
    """Assign deterministic stop-loss / scaling verdict."""
    if spend_cents <= 0:
        return "OPTIMIZE"
    if poas_exact < _PAUSE_POAS_THRESHOLD:
        return "PAUSE_IMMEDIATELY"
    if poas_exact < _ONE:
        return "CAP_BUDGET"
    if poas_exact >= scale_poas_threshold:
        return "SCALE"
    return "OPTIMIZE"


def _recommended_action_for_verdict(
    *,
    verdict: str,
    spend_cents: int,
    poas_exact: Decimal,
    break_even_roas: Decimal,
    target_roas: Decimal,
) -> str:
    if spend_cents == 0:
        return "Zero spend recorded — verify tracking or activate a controlled test budget"
    if verdict == "PAUSE_IMMEDIATELY":
        return (
            f"Pause 100% immediately (POAS {poas_exact:.3f}x < 0.85x stop-loss; "
            f"needs >= {break_even_roas:.2f}x ROAS to break even)"
        )
    if verdict == "CAP_BUDGET":
        return (
            f"Trim spend by 25% & cap bids (POAS {poas_exact:.3f}x < 1.00x break-even; "
            f"lift ROAS above {break_even_roas:.2f}x)"
        )
    if verdict == "SCALE":
        return (
            f"Scale aggressively (POAS {poas_exact:.3f}x clears target {target_roas:.2f}x ROAS "
            "with excess contribution profit)"
        )
    return (
        f"Profitable but below target — optimize creatives/bids to lift ROAS toward "
        f"{target_roas:.2f}x"
    )


# ---------------------------------------------------------------------------
# Public API: analyze_ad_roas
# ---------------------------------------------------------------------------


def analyze_ad_roas(
    campaigns: list[dict[str, Any]],
    *,
    contribution_margin_pct: float | None = None,
    close: dict[str, Any] | None = None,
    target_profit_margin_pct: float = 15.0,
    period_days: int = 7,
    shop: str = "our shop",
) -> dict[str, Any]:
    """Analyze multi-channel ad-spend POAS, break-even ROAS & zero-sum stop-loss reallocation.

    Pure deterministic sidecar: NEVER mutates `campaigns` or `close`.
    """
    # 1. Strict input validation & contribution margin derivation
    if not isinstance(campaigns, (list, tuple)):
        raise ValueError(f"campaigns must be a list of dicts, got {type(campaigns).__name__}")

    if isinstance(period_days, bool) or not isinstance(period_days, int) or period_days < 1:
        raise ValueError(f"period_days must be an integer >= 1, got {period_days!r}")

    cm_pct_dec, cm_source = _derive_contribution_margin_pct(
        contribution_margin_pct=contribution_margin_pct,
        close=close,
    )
    if not (_ZERO < cm_pct_dec <= _HUNDRED):
        raise ValueError(
            "contribution_margin_pct must satisfy 0 < contribution_margin_pct <= 100, "
            f"got {cm_pct_dec}"
        )

    target_profit_dec = _parse_strict_decimal(target_profit_margin_pct, "target_profit_margin_pct")
    if not (_ZERO <= target_profit_dec < cm_pct_dec):
        raise ValueError(
            "target_profit_margin_pct must satisfy "
            f"0 <= target_profit_margin_pct < contribution_margin_pct ({cm_pct_dec}), "
            f"got {target_profit_margin_pct!r}"
        )

    # Resolve shop name without mutating caller inputs
    inferred_shop = ""
    if isinstance(close, dict) and close.get("shop"):
        inferred_shop = _clean_single_line(close.get("shop"))
    elif campaigns and isinstance(campaigns[0], dict) and campaigns[0].get("shop"):
        inferred_shop = _clean_single_line(campaigns[0].get("shop"))

    clean_shop_arg = _clean_single_line(shop)
    if clean_shop_arg and clean_shop_arg != "our shop":
        resolved_shop = clean_shop_arg
    elif inferred_shop:
        resolved_shop = inferred_shop
    else:
        resolved_shop = clean_shop_arg or "our shop"

    # 2. Exact unit-economics thresholds
    break_even_roas_dec = (_HUNDRED / cm_pct_dec).quantize(_CENT, rounding=ROUND_HALF_UP)
    target_roas_dec = (_HUNDRED / (cm_pct_dec - target_profit_dec)).quantize(
        _CENT, rounding=ROUND_HALF_UP
    )
    raw_scale_poas = (Decimal(str(target_roas_dec)) * Decimal(str(cm_pct_dec))) / _HUNDRED
    exact_scale_poas = cm_pct_dec / (cm_pct_dec - target_profit_dec)
    if (target_profit_dec > _ZERO and raw_scale_poas > _ONE) or (
        target_profit_dec == _ZERO and raw_scale_poas >= _ONE
    ):
        scale_poas_threshold = raw_scale_poas
    else:
        scale_poas_threshold = max(_ONE, exact_scale_poas)

    # 3. Parse & analyze every campaign using exact Decimal integer-cent math
    analyzed_campaigns: list[dict[str, Any]] = []
    exact_poas_by_idx: list[Decimal] = []

    for idx, raw_camp in enumerate(campaigns):
        if not isinstance(raw_camp, dict):
            raise ValueError(
                f"campaigns[{idx}] must be a dict, got {type(raw_camp).__name__}"
            )

        raw_cid = _clean_single_line(raw_camp.get("campaign_id") or "")
        campaign_id = raw_cid or f"CMP-{idx + 1:03d}"
        channel = _normalize_channel(raw_camp.get("channel") or "unknown")
        name = _clean_single_line(raw_camp.get("name") or "") or campaign_id

        spend_dec = _parse_strict_decimal(
            raw_camp.get("spend_usd", 0.0), f"campaigns[{idx}].spend_usd"
        )
        if spend_dec < _ZERO:
            raise ValueError(
                f"campaigns[{idx}].spend_usd must be >= 0, got {raw_camp.get('spend_usd')!r}"
            )

        revenue_raw = raw_camp.get("attributed_revenue_usd")
        revenue_dec = (
            _ZERO
            if revenue_raw is None
            else _parse_strict_decimal(revenue_raw, f"campaigns[{idx}].attributed_revenue_usd")
        )
        if revenue_dec < _ZERO:
            raise ValueError(
                f"campaigns[{idx}].attributed_revenue_usd must be >= 0, got {revenue_raw!r}"
            )

        orders = _parse_non_negative_int(
            raw_camp.get("orders"), f"campaigns[{idx}].orders", default=0
        )
        clicks = _parse_non_negative_int(
            raw_camp.get("clicks"), f"campaigns[{idx}].clicks", default=0
        )

        raw_cite = _clean_single_line(raw_camp.get("citation") or "")
        citation = raw_cite if raw_cite else f"[ads:{channel}:{campaign_id}]"

        spend_cents = _to_cents(spend_dec)
        revenue_cents = _to_cents(revenue_dec)
        gross_contribution_cents = _round_int(
            (Decimal(revenue_cents) * cm_pct_dec) / _HUNDRED
        )
        net_profit_after_ads_cents = gross_contribution_cents - spend_cents

        if spend_cents > 0:
            roas_exact = Decimal(revenue_cents) / Decimal(spend_cents)
            poas_exact = Decimal(gross_contribution_cents) / Decimal(spend_cents)
            roas = _dec_to_float(roas_exact, _CENT)
            poas = _dec_to_float(poas_exact, _MILLI)
        else:
            poas_exact = _ZERO
            roas = 0.0
            poas = 0.0

        if orders > 0:
            orders_dec = Decimal(orders)
            cpa_dec = (Decimal(spend_cents) / _HUNDRED) / orders_dec
            aov_dec = (Decimal(revenue_cents) / _HUNDRED) / orders_dec
            max_cpa_dec = (aov_dec * cm_pct_dec) / _HUNDRED
            cpa_usd = _dec_to_float(cpa_dec, _CENT)
            aov_usd = _dec_to_float(aov_dec, _CENT)
            max_allowable_cpa_usd = _dec_to_float(max_cpa_dec, _CENT)
        else:
            cpa_usd = 0.0
            aov_usd = 0.0
            max_allowable_cpa_usd = 0.0

        if clicks > 0:
            clicks_dec = Decimal(clicks)
            cpc_usd = _dec_to_float((Decimal(spend_cents) / _HUNDRED) / clicks_dec, _CENT)
            cvr_pct = _dec_to_float((Decimal(orders) / clicks_dec) * _HUNDRED, _CENT)
        else:
            cpc_usd = 0.0
            cvr_pct = 0.0

        verdict = _classify_campaign(
            spend_cents=spend_cents,
            poas_exact=poas_exact,
            scale_poas_threshold=scale_poas_threshold,
        )
        action = _recommended_action_for_verdict(
            verdict=verdict,
            spend_cents=spend_cents,
            poas_exact=poas_exact,
            break_even_roas=break_even_roas_dec,
            target_roas=target_roas_dec,
        )

        exact_poas_by_idx.append(poas_exact)
        analyzed_campaigns.append(
            {
                "campaign_id": campaign_id,
                "channel": channel,
                "channel_label": _CHANNEL_LABELS.get(channel, channel.replace("_", " ").title()),
                "name": name,
                "spend_cents": spend_cents,
                "spend_usd": _cents_to_usd(spend_cents),
                "revenue_cents": revenue_cents,
                "attributed_revenue_usd": _cents_to_usd(revenue_cents),
                "gross_contribution_cents": gross_contribution_cents,
                "gross_contribution_usd": _cents_to_usd(gross_contribution_cents),
                "net_profit_after_ads_cents": net_profit_after_ads_cents,
                "net_profit_after_ads_usd": _cents_to_usd(net_profit_after_ads_cents),
                "orders": orders,
                "clicks": clicks,
                "roas": roas,
                "poas": poas,
                "cpa_usd": cpa_usd,
                "aov_usd": aov_usd,
                "max_allowable_cpa_usd": max_allowable_cpa_usd,
                "cpc_usd": cpc_usd,
                "cvr_pct": cvr_pct,
                "verdict": verdict,
                "recommended_action": action,
                "citation": citation,
            }
        )

    # 4. Zero-Sum Budget Reallocation Plan (with exact Hamilton largest-remainder apportionment)
    shifts_out: list[dict[str, Any]] = []
    for idx, camp in enumerate(analyzed_campaigns):
        verdict = str(camp["verdict"])
        spend_cents = int(camp["spend_cents"])
        if spend_cents <= 0:
            continue
        if verdict == "PAUSE_IMMEDIATELY":
            cut_cents = spend_cents
            cut_pct = 100.0
            # 100% pause prevents the exact net loss (spend - gross_contribution).
            prevented_loss_cents = spend_cents - int(camp["gross_contribution_cents"])
        elif verdict == "CAP_BUDGET":
            cut_cents = _round_int(Decimal(spend_cents) * _CAP_TRIM_FRACTION)
            cut_pct = 25.0
            prevented_loss_cents = _round_int(Decimal(cut_cents) * (_ONE - exact_poas_by_idx[idx]))
        else:
            continue

        if cut_cents <= 0:
            continue
        shifts_out.append(
            {
                "campaign_id": camp["campaign_id"],
                "channel": camp["channel"],
                "name": camp["name"],
                "verdict": verdict,
                "poas": camp["poas"],
                "current_spend_cents": spend_cents,
                "current_spend_usd": _cents_to_usd(spend_cents),
                "shift_cents": cut_cents,
                "shift_usd": _cents_to_usd(cut_cents),
                "cut_pct": cut_pct,
                "new_spend_cents": spend_cents - cut_cents,
                "new_spend_usd": _cents_to_usd(spend_cents - cut_cents),
                "prevented_net_loss_cents": prevented_loss_cents,
                "prevented_net_loss_usd": _cents_to_usd(prevented_loss_cents),
                "citation": camp["citation"],
            }
        )

    # Sort shifts_out deterministically: largest budget cut first, then campaign_id.
    shifts_out.sort(key=lambda s: (-int(s["shift_cents"]), str(s["campaign_id"])))
    sum_shifts_out_cents = sum(int(s["shift_cents"]) for s in shifts_out)
    freed_budget_cents = sum_shifts_out_cents
    prevented_net_loss_cents = sum(int(s["prevented_net_loss_cents"]) for s in shifts_out)

    # Select recipients: SCALE preferred, else OPTIMIZE with poas > 1.0
    scale_recipient_indices = [
        idx
        for idx, camp in enumerate(analyzed_campaigns)
        if camp["verdict"] == "SCALE" and exact_poas_by_idx[idx] > _ONE
    ]
    if scale_recipient_indices:
        recipient_indices = scale_recipient_indices
        recipient_tier = "SCALE"
    else:
        opt_recipient_indices = [
            idx
            for idx, camp in enumerate(analyzed_campaigns)
            if camp["verdict"] == "OPTIMIZE" and exact_poas_by_idx[idx] > _ONE
        ]
        recipient_indices = opt_recipient_indices
        recipient_tier = "OPTIMIZE" if recipient_indices else "NONE"

    # Order recipients deterministically before Hamilton apportionment so tie-breaks are
    # permutation-invariant across input orderings.
    recipient_indices.sort(
        key=lambda idx: (
            -exact_poas_by_idx[idx],
            -int(analyzed_campaigns[idx]["spend_cents"]),
            str(analyzed_campaigns[idx]["campaign_id"]),
        )
    )

    shifts_in: list[dict[str, Any]] = []
    if freed_budget_cents == 0:
        realloc_mode = "hold_steady"
        reallocated_budget_cents = 0
        cash_retained_cents = 0
        sum_shifts_in_cents = 0
        incremental_recipient_profit_cents = 0
    elif recipient_indices:
        realloc_mode = "zero_sum_reallocation"
        reallocated_budget_cents = freed_budget_cents
        cash_retained_cents = 0
        excess_weights = [exact_poas_by_idx[idx] - _ONE for idx in recipient_indices]
        total_excess_weight = sum(excess_weights, _ZERO)
        allocations = _apportion_cents(reallocated_budget_cents, excess_weights)

        for idx, weight, add_cents in zip(
            recipient_indices, excess_weights, allocations, strict=True
        ):
            camp = analyzed_campaigns[idx]
            curr_spend_cents = int(camp["spend_cents"])
            share_pct = (
                (weight / total_excess_weight) * _HUNDRED
                if total_excess_weight > _ZERO
                else _HUNDRED / Decimal(len(recipient_indices))
            )
            inc_profit_cents = _round_int(Decimal(add_cents) * weight)
            shifts_in.append(
                {
                    "campaign_id": camp["campaign_id"],
                    "channel": camp["channel"],
                    "name": camp["name"],
                    "verdict": camp["verdict"],
                    "poas": camp["poas"],
                    "poas_excess": _dec_to_float(weight, _MILLI),
                    "allocation_share_pct": _dec_to_float(share_pct, _CENT),
                    "current_spend_cents": curr_spend_cents,
                    "current_spend_usd": _cents_to_usd(curr_spend_cents),
                    "shift_cents": add_cents,
                    "shift_usd": _cents_to_usd(add_cents),
                    "new_spend_cents": curr_spend_cents + add_cents,
                    "new_spend_usd": _cents_to_usd(curr_spend_cents + add_cents),
                    "projected_incremental_profit_cents": inc_profit_cents,
                    "projected_incremental_profit_usd": _cents_to_usd(inc_profit_cents),
                    "citation": camp["citation"],
                }
            )
        shifts_in.sort(key=lambda s: (-int(s["shift_cents"]), str(s["campaign_id"])))
        sum_shifts_in_cents = sum(int(s["shift_cents"]) for s in shifts_in)
        incremental_recipient_profit_cents = sum(
            int(s["projected_incremental_profit_cents"]) for s in shifts_in
        )
    else:
        # All unprofitable: retain 100% of cut spend as cash, preventing net losses.
        realloc_mode = "cash_preservation"
        reallocated_budget_cents = 0
        cash_retained_cents = freed_budget_cents
        sum_shifts_in_cents = 0
        incremental_recipient_profit_cents = 0

    budget_conservation_verified = (
        sum_shifts_in_cents + cash_retained_cents == sum_shifts_out_cents
        and sum_shifts_in_cents == reallocated_budget_cents
    )
    if not budget_conservation_verified:
        raise AssertionError(
            "Budget conservation invariant violated: "
            f"shifts_in={sum_shifts_in_cents}, cash_retained={cash_retained_cents}, "
            f"shifts_out={sum_shifts_out_cents}, reallocated={reallocated_budget_cents}"
        )

    projected_period_profit_lift_cents = (
        prevented_net_loss_cents + incremental_recipient_profit_cents
    )
    projected_30d_profit_lift_cents = _round_int(
        (Decimal(projected_period_profit_lift_cents) * _DAYS_30) / Decimal(period_days)
    )

    reallocation_plan: dict[str, Any] = {
        "mode": realloc_mode,
        "recipient_tier": recipient_tier,
        "freed_budget_cents": freed_budget_cents,
        "freed_budget_usd": _cents_to_usd(freed_budget_cents),
        "reallocated_budget_cents": reallocated_budget_cents,
        "reallocated_budget_usd": _cents_to_usd(reallocated_budget_cents),
        "cash_retained_cents": cash_retained_cents,
        "cash_retained_usd": _cents_to_usd(cash_retained_cents),
        "sum_shifts_out_cents": sum_shifts_out_cents,
        "sum_shifts_out_usd": _cents_to_usd(sum_shifts_out_cents),
        "sum_shifts_in_cents": sum_shifts_in_cents,
        "sum_shifts_in_usd": _cents_to_usd(sum_shifts_in_cents),
        "budget_conservation_verified": budget_conservation_verified,
        "prevented_net_loss_cents": prevented_net_loss_cents,
        "prevented_net_loss_usd": _cents_to_usd(prevented_net_loss_cents),
        "incremental_recipient_profit_cents": incremental_recipient_profit_cents,
        "incremental_recipient_profit_usd": _cents_to_usd(incremental_recipient_profit_cents),
        "projected_period_profit_lift_cents": projected_period_profit_lift_cents,
        "projected_period_profit_lift_usd": _cents_to_usd(projected_period_profit_lift_cents),
        "projected_30d_profit_lift_cents": projected_30d_profit_lift_cents,
        "projected_30d_profit_lift_usd": _cents_to_usd(projected_30d_profit_lift_cents),
        "shifts_out": shifts_out,
        "shifts_in": shifts_in,
    }

    # 5. Portfolio totals & breakdowns
    total_spend_cents = sum(int(c["spend_cents"]) for c in analyzed_campaigns)
    total_revenue_cents = sum(int(c["revenue_cents"]) for c in analyzed_campaigns)
    total_gross_contribution_cents = sum(
        int(c["gross_contribution_cents"]) for c in analyzed_campaigns
    )
    total_net_profit_after_ads_cents = (
        total_gross_contribution_cents - total_spend_cents
    )
    total_orders = sum(int(c["orders"]) for c in analyzed_campaigns)
    total_clicks = sum(int(c["clicks"]) for c in analyzed_campaigns)

    if total_spend_cents > 0:
        blended_roas_exact = Decimal(total_revenue_cents) / Decimal(total_spend_cents)
        blended_poas_exact = Decimal(total_gross_contribution_cents) / Decimal(total_spend_cents)
        blended_mer = _dec_to_float(blended_roas_exact, _CENT)
        blended_roas = _dec_to_float(blended_roas_exact, _CENT)
        blended_poas = _dec_to_float(blended_poas_exact, _MILLI)
    else:
        blended_mer = 0.0
        blended_roas = 0.0
        blended_poas = 0.0

    if total_orders > 0:
        blended_cpa_usd = _dec_to_float(
            (Decimal(total_spend_cents) / _HUNDRED) / Decimal(total_orders), _CENT
        )
        blended_aov_usd = _dec_to_float(
            (Decimal(total_revenue_cents) / _HUNDRED) / Decimal(total_orders), _CENT
        )
    else:
        blended_cpa_usd = 0.0
        blended_aov_usd = 0.0

    by_verdict: dict[str, dict[str, Any]] = {}
    for verdict in AD_VERDICTS:
        v_camps = [c for c in analyzed_campaigns if c["verdict"] == verdict]
        v_spend_c = sum(int(c["spend_cents"]) for c in v_camps)
        v_rev_c = sum(int(c["revenue_cents"]) for c in v_camps)
        v_contrib_c = sum(int(c["gross_contribution_cents"]) for c in v_camps)
        v_net_c = v_contrib_c - v_spend_c
        v_orders = sum(int(c["orders"]) for c in v_camps)
        v_share_pct = (
            _dec_to_float((Decimal(v_spend_c) * _HUNDRED) / Decimal(total_spend_cents), _CENT)
            if total_spend_cents > 0
            else 0.0
        )
        by_verdict[verdict] = {
            "count": len(v_camps),
            "spend_cents": v_spend_c,
            "spend_usd": _cents_to_usd(v_spend_c),
            "spend_share_pct": v_share_pct,
            "attributed_revenue_cents": v_rev_c,
            "attributed_revenue_usd": _cents_to_usd(v_rev_c),
            "gross_contribution_cents": v_contrib_c,
            "gross_contribution_usd": _cents_to_usd(v_contrib_c),
            "net_profit_after_ads_cents": v_net_c,
            "net_profit_after_ads_usd": _cents_to_usd(v_net_c),
            "orders": v_orders,
        }

    wasted_spend_cents = (
        int(by_verdict["PAUSE_IMMEDIATELY"]["spend_cents"])
        + int(by_verdict["CAP_BUDGET"]["spend_cents"])
    )
    wasted_spend_pct = (
        _dec_to_float(
            (Decimal(wasted_spend_cents) * _HUNDRED) / Decimal(total_spend_cents), _CENT
        )
        if total_spend_cents > 0
        else 0.0
    )

    by_channel: dict[str, dict[str, Any]] = {}
    seen_channels: list[str] = []
    for c in analyzed_campaigns:
        ch = str(c["channel"])
        if ch not in seen_channels:
            seen_channels.append(ch)
    for ch in seen_channels:
        ch_camps = [c for c in analyzed_campaigns if c["channel"] == ch]
        ch_spend_c = sum(int(c["spend_cents"]) for c in ch_camps)
        ch_rev_c = sum(int(c["revenue_cents"]) for c in ch_camps)
        ch_contrib_c = sum(int(c["gross_contribution_cents"]) for c in ch_camps)
        ch_net_c = ch_contrib_c - ch_spend_c
        ch_orders = sum(int(c["orders"]) for c in ch_camps)
        ch_roas = (
            _dec_to_float(Decimal(ch_rev_c) / Decimal(ch_spend_c), _CENT)
            if ch_spend_c > 0
            else 0.0
        )
        ch_poas = (
            _dec_to_float(Decimal(ch_contrib_c) / Decimal(ch_spend_c), _MILLI)
            if ch_spend_c > 0
            else 0.0
        )
        by_channel[ch] = {
            "channel": ch,
            "channel_label": _CHANNEL_LABELS.get(ch, ch.replace("_", " ").title()),
            "campaign_count": len(ch_camps),
            "spend_cents": ch_spend_c,
            "spend_usd": _cents_to_usd(ch_spend_c),
            "attributed_revenue_cents": ch_rev_c,
            "attributed_revenue_usd": _cents_to_usd(ch_rev_c),
            "gross_contribution_cents": ch_contrib_c,
            "gross_contribution_usd": _cents_to_usd(ch_contrib_c),
            "net_profit_after_ads_cents": ch_net_c,
            "net_profit_after_ads_usd": _cents_to_usd(ch_net_c),
            "orders": ch_orders,
            "roas": ch_roas,
            "poas": ch_poas,
        }

    # 6. Concise CFO executive summary
    if not analyzed_campaigns:
        summary = (
            f"No ad campaigns provided for {resolved_shop} ({period_days}d) — "
            f"break-even ROAS {break_even_roas_dec:.2f}x, target ROAS {target_roas_dec:.2f}x "
            f"at {float(cm_pct_dec):.2f}% contribution margin."
        )
    else:
        pause_cnt = int(by_verdict["PAUSE_IMMEDIATELY"]["count"])
        cap_cnt = int(by_verdict["CAP_BUDGET"]["count"])
        scale_cnt = int(by_verdict["SCALE"]["count"])
        if realloc_mode == "zero_sum_reallocation":
            plan_clause = (
                f"reallocate {_fmt_usd(_cents_to_usd(reallocated_budget_cents))} "
                f"({pause_cnt} pause + {cap_cnt} cap -> {len(shifts_in)} {recipient_tier.lower()}) "
                f"for {_fmt_usd(_cents_to_usd(projected_period_profit_lift_cents), signed=True)}/{period_days}d "
                f"({_fmt_usd(_cents_to_usd(projected_30d_profit_lift_cents), signed=True)}/30d) profit lift"
            )
        elif realloc_mode == "cash_preservation":
            plan_clause = (
                f"stop-loss cash preservation retains {_fmt_usd(_cents_to_usd(cash_retained_cents))} "
                f"({pause_cnt} pause + {cap_cnt} cap, no profitable recipient), preventing "
                f"{_fmt_usd(_cents_to_usd(prevented_net_loss_cents))}/{period_days}d "
                f"({_fmt_usd(_cents_to_usd(projected_30d_profit_lift_cents))}/30d) net loss"
            )
        else:
            plan_clause = (
                f"0c wasted spend ({scale_cnt} scale, {int(by_verdict['OPTIMIZE']['count'])} optimize) — "
                "hold budgets steady"
            )
        summary = (
            f"{resolved_shop} ({period_days}d, {len(analyzed_campaigns)} campaigns): "
            f"spend {_fmt_usd(_cents_to_usd(total_spend_cents))} -> "
            f"rev {_fmt_usd(_cents_to_usd(total_revenue_cents))} "
            f"({blended_roas:.2f}x ROAS, {blended_poas:.3f}x POAS, "
            f"net {_fmt_usd(_cents_to_usd(total_net_profit_after_ads_cents), signed=True)}); "
            f"break-even {break_even_roas_dec:.2f}x / target {target_roas_dec:.2f}x; "
            f"{plan_clause}"
        )

    cm_pct_out = float(cm_pct_dec) if cm_source == "explicit" else _dec_to_float(cm_pct_dec, _CENT)
    scale_poas_out = _dec_to_float(scale_poas_threshold, _TEN_THOUSANDTH)

    return {
        "schema_version": AD_ROAS_SCHEMA_VERSION,
        "shop": resolved_shop,
        "period_days": period_days,
        "contribution_margin_pct": cm_pct_out,
        "contribution_margin_source": cm_source,
        "target_profit_margin_pct": float(target_profit_dec),
        "break_even_roas": float(break_even_roas_dec),
        "target_roas": float(target_roas_dec),
        "scale_poas_threshold": scale_poas_out,
        "campaign_count": len(analyzed_campaigns),
        "total_orders": total_orders,
        "total_clicks": total_clicks,
        "total_spend_cents": total_spend_cents,
        "total_spend_usd": _cents_to_usd(total_spend_cents),
        "total_attributed_revenue_cents": total_revenue_cents,
        "total_attributed_revenue_usd": _cents_to_usd(total_revenue_cents),
        "total_gross_contribution_cents": total_gross_contribution_cents,
        "total_gross_contribution_usd": _cents_to_usd(total_gross_contribution_cents),
        "total_net_profit_after_ads_cents": total_net_profit_after_ads_cents,
        "total_net_profit_after_ads_usd": _cents_to_usd(total_net_profit_after_ads_cents),
        "blended_mer": blended_mer,
        "blended_roas": blended_roas,
        "blended_poas": blended_poas,
        "blended_cpa_usd": blended_cpa_usd,
        "blended_aov_usd": blended_aov_usd,
        "wasted_spend_cents": wasted_spend_cents,
        "wasted_spend_usd": _cents_to_usd(wasted_spend_cents),
        "wasted_spend_pct": wasted_spend_pct,
        "reallocated_budget_cents": reallocated_budget_cents,
        "reallocated_budget_usd": _cents_to_usd(reallocated_budget_cents),
        "projected_period_profit_lift_usd": _cents_to_usd(projected_period_profit_lift_cents),
        "projected_30d_profit_lift_usd": _cents_to_usd(projected_30d_profit_lift_cents),
        "by_verdict": by_verdict,
        "by_channel": by_channel,
        "campaigns": analyzed_campaigns,
        "reallocation_plan": reallocation_plan,
        "budget_conservation_verified": budget_conservation_verified,
        "summary": summary,
        "deterministic": True,
        "free": True,
        "offline": True,
    }


# ---------------------------------------------------------------------------
# Deterministic Golden Demo Campaign Generator
# ---------------------------------------------------------------------------


def make_demo_ad_campaigns(
    seed: int = 42,
    *,
    shop: str = "our shop",
) -> list[dict[str, Any]]:
    """Build 6 realistic 7-day multi-channel ad campaigns spanning all 4 POAS verdicts.

    Covers `email_klaviyo`, `google`, `etsy_ads`, `meta`, `pinterest`, and `tiktok_ads`
    with verbatim `[ads_export.csv:2..7]` citations, clear stop-loss savings, and
    positive zero-sum reallocation profit lift.
    """
    resolved_shop = _clean_single_line(shop) or "our shop"
    rng = random.Random(seed)

    def _scale_row(
        spend: Decimal,
        roas_mult: Decimal,
        orders: int,
        clicks: int,
    ) -> tuple[float, float, int, int]:
        if seed == 42:
            rev = (spend * roas_mult).quantize(_CENT, rounding=ROUND_HALF_UP)
            return float(spend), float(rev), orders, clicks
        factor = Decimal(str(rng.randint(88, 114))) / _HUNDRED
        adj_spend = (spend * factor).quantize(_CENT, rounding=ROUND_HALF_UP)
        adj_rev = (adj_spend * roas_mult).quantize(_CENT, rounding=ROUND_HALF_UP)
        adj_orders = max(1, _round_int(Decimal(orders) * factor))
        adj_clicks = max(adj_orders, _round_int(Decimal(clicks) * factor))
        return float(adj_spend), float(adj_rev), adj_orders, adj_clicks

    specs: list[tuple[str, str, str, Decimal, Decimal, int, int, str]] = [
        (
            "CMP-KLAV-01",
            "email_klaviyo",
            "Klaviyo Abandoned Cart & VIP Flows",
            Decimal("120.00"),
            Decimal("8.00"),
            24,
            410,
            "[ads_export.csv:2]",
        ),
        (
            "CMP-GOOG-02",
            "google",
            "Google Search — Brand & High-Intent Tote",
            Decimal("480.00"),
            Decimal("3.50"),
            42,
            760,
            "[ads_export.csv:3]",
        ),
        (
            "CMP-ETSY-03",
            "etsy_ads",
            "Etsy Promoted Listings — Ceramics & Prints",
            Decimal("350.00"),
            Decimal("2.10"),
            21,
            620,
            "[ads_export.csv:4]",
        ),
        (
            "CMP-META-04",
            "meta",
            "Meta Advantage+ Shopping — Prospecting",
            Decimal("640.00"),
            Decimal("1.60"),
            28,
            1150,
            "[ads_export.csv:5]",
        ),
        (
            "CMP-PINT-05",
            "pinterest",
            "Pinterest Seasonal Gift Guide Pins",
            Decimal("260.00"),
            Decimal("1.20"),
            9,
            490,
            "[ads_export.csv:6]",
        ),
        (
            "CMP-TIKT-06",
            "tiktok_ads",
            "TikTok Spark Ads — Broad Cold Audience",
            Decimal("550.00"),
            Decimal("0.90"),
            15,
            1480,
            "[ads_export.csv:7]",
        ),
    ]

    rows: list[dict[str, Any]] = []
    for cid, channel, name, base_spend, roas_mult, base_orders, base_clicks, cite in specs:
        spend_usd, rev_usd, orders, clicks = _scale_row(
            base_spend, roas_mult, base_orders, base_clicks
        )
        rows.append(
            {
                "campaign_id": cid,
                "channel": channel,
                "name": name,
                "spend_usd": spend_usd,
                "attributed_revenue_usd": rev_usd,
                "orders": orders,
                "clicks": clicks,
                "shop": resolved_shop,
                "citation": cite,
            }
        )
    return rows


# ---------------------------------------------------------------------------
# Terminal & Markdown Renderers
# ---------------------------------------------------------------------------


def render_ad_roas_terminal(report: dict[str, Any]) -> str:
    """Render a crisp monospace terminal report for Ad-Spend POAS & Stop-Loss Reallocation."""
    rep = _as_dict(report)
    shop = _clean_single_line(rep.get("shop") or "our shop")
    schema = _clean_single_line(rep.get("schema_version") or AD_ROAS_SCHEMA_VERSION)
    period_days = int(rep.get("period_days", 7) or 7)
    summary = _clean_single_line(rep.get("summary") or "")
    campaigns = [c for c in (rep.get("campaigns") or []) if isinstance(c, dict)]
    by_verdict = _as_dict(rep.get("by_verdict"))
    plan = _as_dict(rep.get("reallocation_plan"))
    shifts_out = [s for s in (plan.get("shifts_out") or []) if isinstance(s, dict)]
    shifts_in = [s for s in (plan.get("shifts_in") or []) if isinstance(s, dict)]

    verified = bool(rep.get("budget_conservation_verified", False))
    proof_badge = "VERIFIED (0c drift)" if verified else "UNVERIFIED"
    cm_src = _clean_single_line(rep.get("contribution_margin_source") or "default")

    bar = "=" * 108
    sep = "-" * 108
    lines: list[str] = [
        bar,
        f"OMNI-ONE AD-SPEND POAS & STOP-LOSS REALLOCATOR | {shop} | {period_days}d | {schema}",
        summary or f"{len(campaigns)} campaign(s) analyzed over {period_days}d",
        bar,
        (
            f"  Margin: {_fmt_pct(rep.get('contribution_margin_pct', 55.0), decimals=2)} ({cm_src}) | "
            f"Target Profit: {_fmt_pct(rep.get('target_profit_margin_pct', 15.0), decimals=1)} | "
            f"Break-Even ROAS: {_fmt_mult(rep.get('break_even_roas', 0.0))} | "
            f"Target ROAS: {_fmt_mult(rep.get('target_roas', 0.0))} | "
            f"Scale POAS: >= {_fmt_mult(rep.get('scale_poas_threshold', 0.0), decimals=3)}"
        ),
        (
            f"  Spend: {_fmt_usd(rep.get('total_spend_usd', 0.0))} | "
            f"Revenue: {_fmt_usd(rep.get('total_attributed_revenue_usd', 0.0))} | "
            f"Gross Contrib: {_fmt_usd(rep.get('total_gross_contribution_usd', 0.0))} | "
            f"Net Profit: {_fmt_usd(rep.get('total_net_profit_after_ads_usd', 0.0), signed=True)}"
        ),
        (
            f"  Blended ROAS/MER: {_fmt_mult(rep.get('blended_roas', 0.0))} | "
            f"Blended POAS: {_fmt_mult(rep.get('blended_poas', 0.0), decimals=3)} | "
            f"Wasted Spend: {_fmt_usd(rep.get('wasted_spend_usd', 0.0))} "
            f"({_fmt_pct(rep.get('wasted_spend_pct', 0.0), decimals=1)}) | "
            f"Budget Proof: {proof_badge}"
        ),
    ]

    lines.extend(["", "CAMPAIGN POAS & VERDICT SCOREBOARD", sep])
    if not campaigns:
        lines.append("  No ad campaigns provided.")
    else:
        lines.append(
            f"  {'ID':<12} {'Channel':<14} {'Spend':>9} {'Revenue':>10} {'ROAS':>7} "
            f"{'POAS':>7} {'Net P/L':>10} {'CPA':>8} {'MaxCPA':>8} {'Verdict':<17}"
        )
        lines.append(sep)
        for c in campaigns:
            cid = _clean_single_line(c.get("campaign_id") or "")[:12]
            ch = _clean_single_line(c.get("channel") or "")[:14]
            spend_s = _fmt_usd(c.get("spend_usd", 0.0))
            rev_s = _fmt_usd(c.get("attributed_revenue_usd", 0.0))
            roas_s = _fmt_mult(c.get("roas", 0.0))
            poas_s = _fmt_mult(c.get("poas", 0.0), decimals=3)
            net_s = _fmt_usd(c.get("net_profit_after_ads_usd", 0.0), signed=True)
            cpa_s = _fmt_usd(c.get("cpa_usd", 0.0))
            max_cpa_s = _fmt_usd(c.get("max_allowable_cpa_usd", 0.0))
            verdict = _clean_single_line(c.get("verdict") or "")[:17]
            lines.append(
                f"  {cid:<12} {ch:<14} {spend_s:>9} {rev_s:>10} {roas_s:>7} "
                f"{poas_s:>7} {net_s:>10} {cpa_s:>8} {max_cpa_s:>8} {verdict:<17}"
            )
            cname = _clean_single_line(c.get("name") or "")
            cite = _clean_single_line(c.get("citation") or "")
            orders = int(c.get("orders", 0) or 0)
            aov_s = _fmt_usd(c.get("aov_usd", 0.0))
            lines.append(
                f"    {cname} | Orders: {orders} | AOV: {aov_s} | Evidence: {cite}"
            )

    if by_verdict:
        lines.extend(
            [
                "",
                "VERDICT SUMMARY",
                sep,
                f"  {'Verdict':<18} {'Count':>6} {'Spend':>11} {'Share':>8} {'Revenue':>11} {'Gross Contrib':>14} {'Net Profit':>12}",
                sep,
            ]
        )
        for verdict in AD_VERDICTS:
            bucket = _as_dict(by_verdict.get(verdict))
            lines.append(
                f"  {verdict:<18} {int(bucket.get('count', 0) or 0):>6} "
                f"{_fmt_usd(bucket.get('spend_usd', 0.0)):>11} "
                f"{_fmt_pct(bucket.get('spend_share_pct', 0.0), decimals=1):>8} "
                f"{_fmt_usd(bucket.get('attributed_revenue_usd', 0.0)):>11} "
                f"{_fmt_usd(bucket.get('gross_contribution_usd', 0.0)):>14} "
                f"{_fmt_usd(bucket.get('net_profit_after_ads_usd', 0.0), signed=True):>12}"
            )

    mode = _clean_single_line(plan.get("mode") or "hold_steady")
    lines.extend(["", f"ZERO-SUM BUDGET REALLOCATION PLAN (MODE: {mode.upper()})", sep])
    if not shifts_out and not shifts_in:
        lines.append("  No stop-loss cuts required — all active spend is profitable.")
    else:
        lines.append(
            f"  Freed Budget: {_fmt_usd(plan.get('freed_budget_usd', 0.0))} | "
            f"Reallocated: {_fmt_usd(plan.get('reallocated_budget_usd', 0.0))} | "
            f"Cash Retained: {_fmt_usd(plan.get('cash_retained_usd', 0.0))} | "
            f"Conservation: {proof_badge}"
        )
        lines.append(
            f"  Prevented Net Loss: {_fmt_usd(plan.get('prevented_net_loss_usd', 0.0), signed=True)} | "
            f"Recipient Gain: {_fmt_usd(plan.get('incremental_recipient_profit_usd', 0.0), signed=True)} | "
            f"Projected Lift: {_fmt_usd(plan.get('projected_period_profit_lift_usd', 0.0), signed=True)}/{period_days}d "
            f"({_fmt_usd(plan.get('projected_30d_profit_lift_usd', 0.0), signed=True)}/30d)"
        )
        if shifts_out:
            lines.append("  Shifts Out (Stop-Loss Cuts):")
            for s in shifts_out:
                lines.append(
                    f"    - {s.get('campaign_id')} ({s.get('channel')}, {s.get('verdict')}): "
                    f"cut {_fmt_usd(s.get('shift_usd', 0.0))} ({_fmt_pct(s.get('cut_pct', 0.0), decimals=0)}) "
                    f"[{_fmt_usd(s.get('current_spend_usd', 0.0))} -> {_fmt_usd(s.get('new_spend_usd', 0.0))}] | "
                    f"prevented loss {_fmt_usd(s.get('prevented_net_loss_usd', 0.0))} {s.get('citation', '')}"
                )
        if shifts_in:
            lines.append("  Shifts In (Hamilton POAS-Weighted Reallocation):")
            for s in shifts_in:
                lines.append(
                    f"    + {s.get('campaign_id')} ({s.get('channel')}, POAS {_fmt_mult(s.get('poas', 0.0), decimals=3)}): "
                    f"add {_fmt_usd(s.get('shift_usd', 0.0))} ({_fmt_pct(s.get('allocation_share_pct', 0.0), decimals=1)}) "
                    f"[{_fmt_usd(s.get('current_spend_usd', 0.0))} -> {_fmt_usd(s.get('new_spend_usd', 0.0))}] | "
                    f"est. gain {_fmt_usd(s.get('projected_incremental_profit_usd', 0.0), signed=True)} {s.get('citation', '')}"
                )
        elif int(plan.get("cash_retained_cents", 0) or 0) > 0:
            lines.append(
                f"  Cash Retained in Treasury: {_fmt_usd(plan.get('cash_retained_usd', 0.0))} "
                "(no campaign with POAS > 1.000x available to absorb reallocated spend)"
            )

    lines.append(bar)
    return "\n".join(lines) + "\n"


def render_ad_roas_markdown(report: dict[str, Any]) -> str:
    """Render a PR/Slack/digest-ready Markdown report for Ad-Spend POAS & Stop-Loss Reallocation."""
    rep = _as_dict(report)
    shop = _md_escape(rep.get("shop") or "our shop")
    schema = _md_escape(rep.get("schema_version") or AD_ROAS_SCHEMA_VERSION)
    period_days = int(rep.get("period_days", 7) or 7)
    summary = _clean_single_line(rep.get("summary") or "")
    campaigns = [c for c in (rep.get("campaigns") or []) if isinstance(c, dict)]
    by_verdict = _as_dict(rep.get("by_verdict"))
    plan = _as_dict(rep.get("reallocation_plan"))
    shifts_out = [s for s in (plan.get("shifts_out") or []) if isinstance(s, dict)]
    shifts_in = [s for s in (plan.get("shifts_in") or []) if isinstance(s, dict)]

    verified = bool(rep.get("budget_conservation_verified", False))
    proof_badge = "VERIFIED (`0` cents drift)" if verified else "UNVERIFIED"
    cm_src = _md_escape(rep.get("contribution_margin_source") or "default")

    lines: list[str] = [
        f"## Omni-One Ad-Spend POAS & Stop-Loss Reallocator: {shop} ({period_days}d)",
        "",
        f"> **{summary or f'{len(campaigns)} campaign(s) analyzed over {period_days}d'}**",
        "",
        (
            f"- **Schema**: `{schema}` | **Period**: `{period_days}d` | "
            f"**Budget Conservation**: {proof_badge}"
        ),
        (
            f"- **Unit Economics Thresholds**: Contribution Margin "
            f"`{_fmt_pct(rep.get('contribution_margin_pct', 55.0), decimals=2)}` (`{cm_src}`) | "
            f"Target Profit `{_fmt_pct(rep.get('target_profit_margin_pct', 15.0), decimals=1)}` | "
            f"Break-Even ROAS **`{_fmt_mult(rep.get('break_even_roas', 0.0))}`** | "
            f"Target ROAS **`{_fmt_mult(rep.get('target_roas', 0.0))}`** | "
            f"Scale POAS `>= {_fmt_mult(rep.get('scale_poas_threshold', 0.0), decimals=3)}`"
        ),
        (
            f"- **Portfolio Totals**: Spend `{_fmt_usd(rep.get('total_spend_usd', 0.0))}` -> "
            f"Revenue `{_fmt_usd(rep.get('total_attributed_revenue_usd', 0.0))}` | "
            f"Gross Contribution `{_fmt_usd(rep.get('total_gross_contribution_usd', 0.0))}` | "
            f"Net Profit After Ads **`{_fmt_usd(rep.get('total_net_profit_after_ads_usd', 0.0), signed=True)}`**"
        ),
        (
            f"- **Efficiency & Waste**: Blended ROAS/MER `{_fmt_mult(rep.get('blended_roas', 0.0))}` | "
            f"Blended POAS **`{_fmt_mult(rep.get('blended_poas', 0.0), decimals=3)}`** | "
            f"Wasted Spend `{_fmt_usd(rep.get('wasted_spend_usd', 0.0))}` "
            f"(`{_fmt_pct(rep.get('wasted_spend_pct', 0.0), decimals=1)}`)"
        ),
    ]

    lines.extend(["", "### Campaign POAS & Stop-Loss Scoreboard", ""])
    if not campaigns:
        lines.append("_No ad campaigns provided._")
    else:
        lines.extend(
            [
                (
                    "| Campaign ID | Channel | Campaign | Spend | Revenue | Gross Contrib | "
                    "Net Profit | ROAS | POAS | CPA | Max CPA | Verdict | Citation |"
                ),
                "| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- | --- |",
            ]
        )
        for c in campaigns:
            cid = _md_escape(c.get("campaign_id") or "")
            ch = _md_escape(c.get("channel") or "")
            cname = _md_escape(c.get("name") or "")
            spend_s = _fmt_usd(c.get("spend_usd", 0.0))
            rev_s = _fmt_usd(c.get("attributed_revenue_usd", 0.0))
            contrib_s = _fmt_usd(c.get("gross_contribution_usd", 0.0))
            net_s = _fmt_usd(c.get("net_profit_after_ads_usd", 0.0), signed=True)
            roas_s = _fmt_mult(c.get("roas", 0.0))
            poas_s = _fmt_mult(c.get("poas", 0.0), decimals=3)
            cpa_s = _fmt_usd(c.get("cpa_usd", 0.0))
            max_cpa_s = _fmt_usd(c.get("max_allowable_cpa_usd", 0.0))
            verdict = _md_escape(c.get("verdict") or "")
            cite = _md_escape(c.get("citation") or "")
            lines.append(
                f"| `{cid}` | `{ch}` | {cname} | {spend_s} | {rev_s} | {contrib_s} | "
                f"**{net_s}** | {roas_s} | **{poas_s}** | {cpa_s} | {max_cpa_s} | "
                f"`{verdict}` | `{cite}` |"
            )

    if by_verdict:
        lines.extend(
            [
                "",
                "### Verdict Breakdown",
                "",
                "| Verdict | Campaigns | Spend | Spend Share | Attributed Revenue | Gross Contribution | Net Profit After Ads |",
                "| --- | ---: | ---: | ---: | ---: | ---: | ---: |",
            ]
        )
        for verdict in AD_VERDICTS:
            bucket = _as_dict(by_verdict.get(verdict))
            lines.append(
                f"| `{verdict}` | {int(bucket.get('count', 0) or 0)} | "
                f"{_fmt_usd(bucket.get('spend_usd', 0.0))} | "
                f"{_fmt_pct(bucket.get('spend_share_pct', 0.0), decimals=1)} | "
                f"{_fmt_usd(bucket.get('attributed_revenue_usd', 0.0))} | "
                f"{_fmt_usd(bucket.get('gross_contribution_usd', 0.0))} | "
                f"**{_fmt_usd(bucket.get('net_profit_after_ads_usd', 0.0), signed=True)}** |"
            )

    mode = _md_escape(plan.get("mode") or "hold_steady")
    lines.extend(["", f"### Zero-Sum Budget Reallocation Plan (`{mode}`)", ""])
    if not shifts_out and not shifts_in:
        lines.append("_No stop-loss reallocations required — all active campaigns are profitable._")
    else:
        lines.extend(
            [
                (
                    f"- **Budget Flow**: Freed `{_fmt_usd(plan.get('freed_budget_usd', 0.0))}` -> "
                    f"Reallocated `{_fmt_usd(plan.get('reallocated_budget_usd', 0.0))}` + "
                    f"Cash Retained `{_fmt_usd(plan.get('cash_retained_usd', 0.0))}` "
                    f"({proof_badge})"
                ),
                (
                    f"- **Projected Profit Lift**: "
                    f"Prevented Net Loss `{_fmt_usd(plan.get('prevented_net_loss_usd', 0.0), signed=True)}` + "
                    f"Recipient Gain `{_fmt_usd(plan.get('incremental_recipient_profit_usd', 0.0), signed=True)}` = "
                    f"**`{_fmt_usd(plan.get('projected_period_profit_lift_usd', 0.0), signed=True)}`** / {period_days}d "
                    f"(**`{_fmt_usd(plan.get('projected_30d_profit_lift_usd', 0.0), signed=True)}`** / 30d)"
                ),
            ]
        )

        if shifts_out:
            lines.extend(
                [
                    "",
                    "#### Shifts Out (Stop-Loss Cuts)",
                    "",
                    "| Campaign ID | Channel | Verdict | Current Spend | Cut | Cut % | New Spend | Prevented Net Loss | Citation |",
                    "| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | --- |",
                ]
            )
            for s in shifts_out:
                lines.append(
                    f"| `{_md_escape(s.get('campaign_id'))}` | `{_md_escape(s.get('channel'))}` | "
                    f"`{_md_escape(s.get('verdict'))}` | {_fmt_usd(s.get('current_spend_usd', 0.0))} | "
                    f"**{_fmt_usd(s.get('shift_usd', 0.0))}** | {_fmt_pct(s.get('cut_pct', 0.0), decimals=0)} | "
                    f"{_fmt_usd(s.get('new_spend_usd', 0.0))} | "
                    f"{_fmt_usd(s.get('prevented_net_loss_usd', 0.0), signed=True)} | "
                    f"`{_md_escape(s.get('citation'))}` |"
                )

        if shifts_in:
            lines.extend(
                [
                    "",
                    "#### Shifts In (Hamilton POAS-Weighted Reallocation)",
                    "",
                    "| Campaign ID | Channel | POAS | Excess Weight | Share | Current Spend | Added Budget | New Spend | Est. Profit Gain | Citation |",
                    "| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |",
                ]
            )
            for s in shifts_in:
                lines.append(
                    f"| `{_md_escape(s.get('campaign_id'))}` | `{_md_escape(s.get('channel'))}` | "
                    f"{_fmt_mult(s.get('poas', 0.0), decimals=3)} | "
                    f"+{_fmt_mult(s.get('poas_excess', 0.0), decimals=3)} | "
                    f"{_fmt_pct(s.get('allocation_share_pct', 0.0), decimals=2)} | "
                    f"{_fmt_usd(s.get('current_spend_usd', 0.0))} | "
                    f"**+{_fmt_usd(s.get('shift_usd', 0.0))}** | "
                    f"{_fmt_usd(s.get('new_spend_usd', 0.0))} | "
                    f"**{_fmt_usd(s.get('projected_incremental_profit_usd', 0.0), signed=True)}** | "
                    f"`{_md_escape(s.get('citation'))}` |"
                )

    return "\n".join(lines).rstrip() + "\n"


__all__ = [
    "AD_ROAS_SCHEMA_VERSION",
    "SUPPORTED_AD_CHANNELS",
    "AD_VERDICTS",
    "analyze_ad_roas",
    "make_demo_ad_campaigns",
    "render_ad_roas_terminal",
    "render_ad_roas_markdown",
]
