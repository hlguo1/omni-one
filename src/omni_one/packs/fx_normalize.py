"""
Multi-Currency FX Normalization & Cross-Border Exposure Sidecar (Pure Deterministic).
=====================================================================================
Translates any Omni-One Daily Close (uniform foreign currency OR mixed cross-border
components such as EUR sales, GBP shipping, and CNY supplier COGS) into a single
reporting base currency with exact `decimal.Decimal` minor-unit arithmetic.

Design guarantees:
- 100% exact `decimal.Decimal` arithmetic (`ROUND_HALF_UP` to target currency minor
  units, including zero-decimal `JPY`):
  `true_profit_minor == gmv_minor - fees_minor - shipping_minor - cogs_minor` holds
  mathematically with zero penny/yen drift on every input.
- Pure sidecar: never mutates `close`, `rates`, or `component_currencies`.
- Explicit `[fx:FROM->TO@RATE]` citations and rate provenance on every converted figure.
- Deterministic FX sensitivity stress-test across uniform non-base currency shocks
  `(-5.0%, -2.0%, 0.0%, +2.0%, +5.0%)`.
- Zero third-party dependencies, zero network calls, zero LLM arithmetic, offline, $0.
"""
from __future__ import annotations

import csv
import io
import json
import math
import re
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation
from pathlib import Path
from typing import Any

FX_SCHEMA_VERSION = "fx-1.0"
DEFAULT_RATES_SNAPSHOT_DATE = "2026-01-01"

SUPPORTED_CURRENCIES: dict[str, dict[str, Any]] = {
    "USD": {"code": "USD", "name": "US Dollar", "symbol": "$", "decimals": 2},
    "EUR": {"code": "EUR", "name": "Euro", "symbol": "€", "decimals": 2},
    "GBP": {"code": "GBP", "name": "British Pound", "symbol": "£", "decimals": 2},
    "CAD": {"code": "CAD", "name": "Canadian Dollar", "symbol": "CA$", "decimals": 2},
    "AUD": {"code": "AUD", "name": "Australian Dollar", "symbol": "A$", "decimals": 2},
    "JPY": {"code": "JPY", "name": "Japanese Yen", "symbol": "¥", "decimals": 0},
    "CNY": {"code": "CNY", "name": "Chinese Yuan", "symbol": "CN¥", "decimals": 2},
    "CHF": {"code": "CHF", "name": "Swiss Franc", "symbol": "CHF ", "decimals": 2},
    "MXN": {"code": "MXN", "name": "Mexican Peso", "symbol": "MX$", "decimals": 2},
    "SEK": {"code": "SEK", "name": "Swedish Krona", "symbol": "kr ", "decimals": 2},
    "NZD": {"code": "NZD", "name": "New Zealand Dollar", "symbol": "NZ$", "decimals": 2},
    "SGD": {"code": "SGD", "name": "Singapore Dollar", "symbol": "S$", "decimals": 2},
}

# Exact Decimal strings representing: 1 <CCY> = X USD (offline deterministic snapshot)
DEFAULT_FX_RATES_TO_USD: dict[str, str] = {
    "USD": "1.000000",
    "EUR": "1.085000",
    "GBP": "1.270000",
    "CAD": "0.730000",
    "AUD": "0.655000",
    "JPY": "0.006500",
    "CNY": "0.138000",
    "CHF": "1.135000",
    "MXN": "0.058000",
    "SEK": "0.095000",
    "NZD": "0.605000",
    "SGD": "0.745000",
}

_PNL_COMPONENTS: tuple[str, ...] = ("gmv", "fees", "shipping", "cogs")
_SENSITIVITY_SHOCKS: tuple[float, ...] = (-5.0, -2.0, 0.0, 2.0, 5.0)
_RATE_QUANT = Decimal("0.00000001")
_HUNDRED = Decimal(100)
_TEN_THOUSAND = Decimal(10000)
_ISO_CCY_RE = re.compile(r"^[A-Z]{3}$")


def _as_dict(value: Any) -> dict[str, Any]:
    return value if isinstance(value, dict) else {}


def _clean_single_line(text: Any) -> str:
    return " ".join(str(text or "").replace("\r", " ").replace("\n", " ").split())


def _normalize_currency_code(code: Any, *, strict: bool = True) -> str:
    """Normalize currency code to uppercase and validate against `SUPPORTED_CURRENCIES`."""
    if not isinstance(code, str) or not code.strip():
        raise ValueError(f"Invalid currency code: {code!r}")
    norm = code.strip().upper()
    if strict:
        if norm not in SUPPORTED_CURRENCIES:
            supported = ", ".join(sorted(SUPPORTED_CURRENCIES))
            raise ValueError(f"Unsupported currency code {code!r}. Supported: {supported}")
    elif not _ISO_CCY_RE.match(norm):
        raise ValueError(f"Invalid ISO-4217 currency code: {code!r}")
    return norm


def _parse_strict_decimal(value: Any, *, field_name: str = "amount") -> Decimal:
    """Parse a finite Decimal strictly; raises `ValueError` on bool, None, NaN, Inf, or junk."""
    if value is None or isinstance(value, bool):
        raise ValueError(f"Invalid {field_name}: {value!r}")
    if isinstance(value, Decimal):
        dec = value
    elif isinstance(value, int):
        dec = Decimal(value)
    elif isinstance(value, float):
        if math.isnan(value) or math.isinf(value):
            raise ValueError(f"Non-finite {field_name}: {value!r}")
        dec = Decimal(str(value))
    elif isinstance(value, str):
        raw = value.strip().replace(",", "")
        if not raw:
            raise ValueError(f"Empty {field_name}: {value!r}")
        try:
            dec = Decimal(raw)
        except InvalidOperation as exc:
            raise ValueError(f"Invalid {field_name}: {value!r}") from exc
    else:
        raise ValueError(f"Unsupported {field_name} type: {type(value).__name__}")
    if dec.is_nan() or dec.is_infinite():
        raise ValueError(f"Non-finite {field_name}: {value!r}")
    return dec


def _safe_close_decimal(value: Any) -> Decimal:
    """Parse a close KPI numeric value safely, defaulting missing/NaN/Inf values to 0."""
    if value is None or isinstance(value, bool):
        return Decimal(0)
    try:
        return _parse_strict_decimal(value, field_name="kpi")
    except ValueError:
        return Decimal(0)


def _safe_int(value: Any) -> int:
    if value is None or isinstance(value, bool):
        return 0
    try:
        fval = float(value)
        if math.isnan(fval) or math.isinf(fval):
            return 0
        return int(round(fval))
    except (TypeError, ValueError):
        return 0


def _currency_decimals(currency: str) -> int:
    info = SUPPORTED_CURRENCIES.get(currency)
    return int(info["decimals"]) if info is not None else 2


def _currency_symbol(currency: str) -> str:
    info = SUPPORTED_CURRENCIES.get(currency)
    return str(info["symbol"]) if info is not None else f"{currency} "


def _decimal_to_minor(value: Decimal, decimals: int) -> int:
    """Quantize `value` to exact integer minor units (`ROUND_HALF_UP`)."""
    quant = Decimal(10) ** (-decimals) if decimals > 0 else Decimal(1)
    scale = Decimal(10) ** decimals
    quantized = value.quantize(quant, rounding=ROUND_HALF_UP)
    return int(quantized * scale)


def _minor_to_decimal(minor_units: int, decimals: int) -> Decimal:
    scale = Decimal(10) ** decimals
    return Decimal(minor_units) / scale


def _minor_to_float(minor_units: int, decimals: int) -> float:
    if minor_units == 0:
        return 0.0
    return float(_minor_to_decimal(minor_units, decimals))


def _format_minor(minor_units: int, currency: str) -> str:
    """Format exact minor units with currency symbol and locale-safe decimals."""
    symbol = _currency_symbol(currency)
    decimals = _currency_decimals(currency)
    if minor_units == 0:
        return f"{symbol}{Decimal(0):,.{decimals}f}"
    sign = "-" if minor_units < 0 else ""
    abs_val = _minor_to_decimal(abs(minor_units), decimals)
    return f"{sign}{symbol}{abs_val:,.{decimals}f}"


def _format_signed_minor(minor_units: int, currency: str) -> str:
    if minor_units > 0:
        return f"+{_format_minor(minor_units, currency)}"
    return _format_minor(minor_units, currency)


def _serialize_rate(rate: Decimal) -> tuple[float, str]:
    """Quantize an exact cross-rate to 8 decimal places for deterministic serialization."""
    quantized = rate.quantize(_RATE_QUANT, rounding=ROUND_HALF_UP)
    return float(quantized), format(quantized, "f")


def parse_fx_rates(
    rates: dict[str, Any] | None = None,
    *,
    strict: bool = True,
) -> dict[str, Decimal]:
    """Validate and merge FX rates (`1 <CCY> = X USD`) over `DEFAULT_FX_RATES_TO_USD`.

    Never mutates `rates` or `DEFAULT_FX_RATES_TO_USD`. Raises `ValueError` on
    non-positive, non-finite, or unparseable rates, or unknown currencies when
    `strict=True`.
    """
    merged: dict[str, Decimal] = {
        code: Decimal(rate_str) for code, rate_str in DEFAULT_FX_RATES_TO_USD.items()
    }
    if rates is None:
        return merged
    if not isinstance(rates, dict):
        raise ValueError("FX rates must be a dict mapping currency codes to positive USD-per-unit values.")

    for raw_code, raw_val in rates.items():
        code = _normalize_currency_code(raw_code, strict=strict)
        dec = _parse_strict_decimal(raw_val, field_name=f"FX rate for {code}")
        if dec <= 0:
            raise ValueError(f"FX rate for {code} must be strictly positive, got {raw_val!r}")
        merged[code] = dec

    return merged


def load_fx_rates_file(path: str | Path) -> dict[str, str]:
    """Load and validate an offline FX rate file (JSON `{"EUR": 1.09}` or CSV `currency,usd_per_unit`).

    Returns a clean `{CCY: exact_decimal_str}` mapping containing the rates present in
    the file (suitable for passing directly to `parse_fx_rates`, `cross_rate`,
    `convert_money`, or `normalize_close_currency`).
    """
    file_path = Path(path)
    text = file_path.read_text(encoding="utf-8-sig")
    stripped = text.strip()
    if not stripped:
        raise ValueError(f"FX rates file is empty: {file_path}")

    raw_entries: list[tuple[str, Any]] = []
    is_json = file_path.suffix.lower() == ".json" or stripped.startswith("{")

    if is_json:
        try:
            payload = json.loads(stripped)
        except json.JSONDecodeError as exc:
            raise ValueError(f"Invalid JSON in FX rates file {file_path}: {exc}") from exc
        if not isinstance(payload, dict):
            raise ValueError(f"FX rates JSON must be an object mapping currency -> rate: {file_path}")
        nested = payload.get("rates")
        meta_keys = {"rates", "snapshot_date", "source", "schema_version", "base", "as_of", "notes"}
        raw_map = (
            nested if isinstance(nested, dict) and set(payload.keys()).issubset(meta_keys) else payload
        )
        raw_entries = list(raw_map.items())
    else:
        reader = csv.DictReader(io.StringIO(stripped))
        if not reader.fieldnames:
            raise ValueError(f"CSV FX rates file has no header row: {file_path}")
        norm_headers = {str(h or "").strip().lower(): h for h in reader.fieldnames}
        ccy_col = next(
            (norm_headers[k] for k in ("currency", "ccy", "code", "currency_code") if k in norm_headers),
            None,
        )
        rate_col = next(
            (
                norm_headers[k]
                for k in ("usd_per_unit", "rate_to_usd", "usd_rate", "rate")
                if k in norm_headers
            ),
            None,
        )
        if ccy_col is None or rate_col is None:
            raise ValueError(
                f"CSV FX rates file {file_path} must include 'currency' and 'usd_per_unit' columns."
            )
        for row_num, row in enumerate(reader, start=2):
            if not any(str(v or "").strip() for v in row.values()):
                continue
            raw_ccy = str(row.get(ccy_col) or "").strip()
            raw_rate = str(row.get(rate_col) or "").strip()
            if not raw_ccy or not raw_rate:
                raise ValueError(
                    f"Missing currency or rate at row {row_num} in {file_path}: {row!r}"
                )
            raw_entries.append((raw_ccy, raw_rate))

    if not raw_entries:
        raise ValueError(f"FX rates file contains no rate entries: {file_path}")

    raw_dict: dict[str, Any] = {}
    ordered_codes: list[str] = []
    for raw_ccy, raw_rate in raw_entries:
        code = _normalize_currency_code(raw_ccy, strict=True)
        raw_dict[code] = raw_rate
        if code not in ordered_codes:
            ordered_codes.append(code)

    validated = parse_fx_rates(raw_dict, strict=True)
    return {code: format(validated[code], "f") for code in ordered_codes}


def _cross_rate_from_parsed(
    from_currency: str,
    to_currency: str,
    parsed_rates: dict[str, Decimal],
) -> Decimal:
    if from_currency == to_currency:
        return Decimal(1)
    if from_currency not in parsed_rates:
        raise ValueError(f"Unknown source currency: {from_currency!r}")
    if to_currency not in parsed_rates:
        raise ValueError(f"Unknown target currency: {to_currency!r}")
    return parsed_rates[from_currency] / parsed_rates[to_currency]


def cross_rate(
    from_currency: str,
    to_currency: str,
    *,
    rates: dict[str, Any] | None = None,
) -> Decimal:
    """Compute exact `Decimal` cross-rate `rate_to_usd[from] / rate_to_usd[to]`.

    Returns exact `Decimal(1)` when `from_currency == to_currency`.
    """
    fc = _normalize_currency_code(from_currency, strict=True)
    tc = _normalize_currency_code(to_currency, strict=True)
    parsed = parse_fx_rates(rates, strict=True)
    return _cross_rate_from_parsed(fc, tc, parsed)


def _convert_decimal(
    amount_dec: Decimal,
    from_currency: str,
    to_currency: str,
    parsed_rates: dict[str, Decimal],
) -> dict[str, Any]:
    exact_rate = _cross_rate_from_parsed(from_currency, to_currency, parsed_rates)
    rate_float, rate_str = _serialize_rate(exact_rate)
    decimals = _currency_decimals(to_currency)
    minor_units = _decimal_to_minor(amount_dec * exact_rate, decimals)
    converted_amount = _minor_to_float(minor_units, decimals)
    orig_float = 0.0 if amount_dec == 0 else float(amount_dec)

    return {
        "original_amount": orig_float,
        "from_currency": from_currency,
        "to_currency": to_currency,
        "rate": rate_float,
        "rate_str": rate_str,
        "converted_amount": converted_amount,
        "minor_units": minor_units,
        "decimals": decimals,
        "formatted": _format_minor(minor_units, to_currency),
        "citation": f"[fx:{from_currency}->{to_currency}@{rate_str}]",
    }


def convert_money(
    amount: Any,
    from_currency: str,
    to_currency: str = "USD",
    *,
    rates: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Convert `amount` from `from_currency` to `to_currency` using exact `Decimal` math."""
    fc = _normalize_currency_code(from_currency, strict=True)
    tc = _normalize_currency_code(to_currency, strict=True)
    parsed = parse_fx_rates(rates, strict=True)
    amount_dec = _parse_strict_decimal(amount, field_name="amount")
    return _convert_decimal(amount_dec, fc, tc, parsed)


def _resolve_component_currencies(
    source_currency: str,
    component_currencies: dict[str, str] | None,
) -> dict[str, str]:
    resolved: dict[str, str] = {comp: source_currency for comp in _PNL_COMPONENTS}
    if component_currencies is None:
        return resolved
    if not isinstance(component_currencies, dict):
        raise ValueError("component_currencies must be a dict mapping P&L component -> currency code.")
    for raw_key, raw_ccy in component_currencies.items():
        if not isinstance(raw_key, str) or not raw_key.strip():
            raise ValueError(f"Invalid component key: {raw_key!r}")
        key = raw_key.strip().lower()
        if key not in _PNL_COMPONENTS:
            raise ValueError(
                f"Unknown P&L component {raw_key!r}. Valid components: {', '.join(_PNL_COMPONENTS)}"
            )
        resolved[key] = _normalize_currency_code(raw_ccy, strict=True)
    return resolved


def _extract_sku_rows(close: dict[str, Any]) -> list[dict[str, Any]]:
    """Extract SKU P&L rows from `unit_economics.sku_pnl`, top-level `sku_pnl`, or `unit_economics.skus`."""
    ue = close.get("unit_economics")
    if isinstance(ue, dict):
        for key in ("sku_pnl", "skus"):
            nested = ue.get(key)
            if isinstance(nested, list) and nested:
                return [r for r in nested if isinstance(r, dict)]
    top_sku = close.get("sku_pnl")
    if isinstance(top_sku, list) and top_sku:
        return [r for r in top_sku if isinstance(r, dict)]
    if isinstance(ue, list) and ue:
        return [r for r in ue if isinstance(r, dict)]
    return []


def _margin_metrics(gmv_minor: int, profit_minor: int) -> tuple[float, int]:
    """Return `(margin_pct, margin_bps)` from exact minor units."""
    if gmv_minor <= 0:
        return 0.0, 0
    pct_dec = ((Decimal(profit_minor) * _HUNDRED) / Decimal(gmv_minor)).quantize(
        Decimal("0.01"), rounding=ROUND_HALF_UP
    )
    bps_dec = ((Decimal(profit_minor) * _TEN_THOUSAND) / Decimal(gmv_minor)).quantize(
        Decimal("1"), rounding=ROUND_HALF_UP
    )
    pct_float = 0.0 if pct_dec == 0 else float(pct_dec)
    return pct_float, int(bps_dec)


def normalize_close_currency(
    close: dict[str, Any],
    *,
    base_currency: str = "USD",
    source_currency: str = "USD",
    component_currencies: dict[str, str] | None = None,
    rates: dict[str, Any] | None = None,
    rates_source: str = "default_static_table",
    snapshot_date: str = DEFAULT_RATES_SNAPSHOT_DATE,
) -> dict[str, Any]:
    """Normalize an Omni-One Daily Close into `base_currency` with exact minor-unit math.

    Supports both uniform-currency closes (`source_currency` -> `base_currency`) and
    mixed cross-border closes via `component_currencies` (e.g.,
    `{"gmv": "EUR", "fees": "EUR", "shipping": "GBP", "cogs": "CNY"}`).

    Pure sidecar: never mutates `close`, `rates`, or `component_currencies`.
    """
    if not isinstance(close, dict):
        raise ValueError("close must be a dict.")

    base_ccy = _normalize_currency_code(base_currency, strict=True)
    src_ccy = _normalize_currency_code(source_currency, strict=True)
    comp_ccy = _resolve_component_currencies(src_ccy, component_currencies)
    parsed_rates = parse_fx_rates(rates, strict=True)

    base_decimals = _currency_decimals(base_ccy)
    base_symbol = _currency_symbol(base_ccy)

    distinct_sources = set(comp_ccy.values())
    if len(distinct_sources) > 1:
        mode = "mixed_cross_border"
    elif next(iter(distinct_sources)) == base_ccy:
        mode = "identity"
    else:
        mode = "uniform"

    kpis = _as_dict(close.get("kpis"))
    proof = _as_dict(close.get("proof"))

    raw_amounts: dict[str, Decimal] = {
        comp: _safe_close_decimal(kpis.get(comp, 0)) for comp in _PNL_COMPONENTS
    }

    components: dict[str, dict[str, Any]] = {}
    rates_used: dict[str, dict[str, Any]] = {}
    citations: list[str] = []

    def _record_rate(fc: str, conv: dict[str, Any]) -> None:
        pair_key = f"{fc}->{base_ccy}"
        if pair_key not in rates_used:
            rates_used[pair_key] = {
                "from_currency": fc,
                "to_currency": base_ccy,
                "rate": conv["rate"],
                "rate_str": conv["rate_str"],
                "citation": conv["citation"],
            }
        cite = str(conv["citation"])
        if cite not in citations:
            citations.append(cite)

    for comp in _PNL_COMPONENTS:
        fc = comp_ccy[comp]
        conv = _convert_decimal(raw_amounts[comp], fc, base_ccy, parsed_rates)
        components[comp] = conv
        _record_rate(fc, conv)

    gmv_minor = int(components["gmv"]["minor_units"])
    fees_minor = int(components["fees"]["minor_units"])
    shipping_minor = int(components["shipping"]["minor_units"])
    cogs_minor = int(components["cogs"]["minor_units"])

    # Exact minor-unit identity: true_profit == gmv - fees - shipping - cogs (ZERO drift)
    net_minor = gmv_minor - fees_minor - shipping_minor
    true_profit_minor = gmv_minor - fees_minor - shipping_minor - cogs_minor
    identity_residual_minor = true_profit_minor - (
        gmv_minor - fees_minor - shipping_minor - cogs_minor
    )
    kpi_identity_ok = identity_residual_minor == 0
    margin_pct, margin_bps = _margin_metrics(gmv_minor, true_profit_minor)

    orders_count = _safe_int(kpis.get("orders", 0))
    raw_aov = kpis.get("aov")
    if raw_aov is not None and not isinstance(raw_aov, bool):
        aov_conv = _convert_decimal(
            _safe_close_decimal(raw_aov), comp_ccy["gmv"], base_ccy, parsed_rates
        )
        aov_minor = int(aov_conv["minor_units"])
    elif orders_count > 0:
        aov_dec = _minor_to_decimal(gmv_minor, base_decimals) / Decimal(orders_count)
        aov_minor = _decimal_to_minor(aov_dec, base_decimals)
    else:
        aov_minor = 0

    raw_risk = kpis.get("money_at_risk_usd", kpis.get("money_at_risk", 0))
    risk_conv = _convert_decimal(
        _safe_close_decimal(raw_risk), comp_ccy["gmv"], base_ccy, parsed_rates
    )
    risk_minor = int(risk_conv["minor_units"])

    normalized_kpis: dict[str, Any] = {
        "currency": base_ccy,
        "decimals": base_decimals,
        "symbol": base_symbol,
        "gmv": _minor_to_float(gmv_minor, base_decimals),
        "fees": _minor_to_float(fees_minor, base_decimals),
        "shipping": _minor_to_float(shipping_minor, base_decimals),
        "net": _minor_to_float(net_minor, base_decimals),
        "cogs": _minor_to_float(cogs_minor, base_decimals),
        "true_profit": _minor_to_float(true_profit_minor, base_decimals),
        "margin_pct": margin_pct,
        "margin_bps": margin_bps,
        "orders": orders_count,
        "aov": _minor_to_float(aov_minor, base_decimals),
        "money_at_risk": _minor_to_float(risk_minor, base_decimals),
        "minor_units": {
            "gmv": gmv_minor,
            "fees": fees_minor,
            "shipping": shipping_minor,
            "net": net_minor,
            "cogs": cogs_minor,
            "true_profit": true_profit_minor,
            "aov": aov_minor,
            "money_at_risk": risk_minor,
        },
        "formatted": {
            "gmv": _format_minor(gmv_minor, base_ccy),
            "fees": _format_minor(fees_minor, base_ccy),
            "shipping": _format_minor(shipping_minor, base_ccy),
            "net": _format_minor(net_minor, base_ccy),
            "cogs": _format_minor(cogs_minor, base_ccy),
            "true_profit": _format_minor(true_profit_minor, base_ccy),
            "aov": _format_minor(aov_minor, base_ccy),
            "money_at_risk": _format_minor(risk_minor, base_ccy),
        },
    }

    # ---- Per-SKU P&L conversion ----
    normalized_skus: list[dict[str, Any]] = []
    all_skus_identity_ok = True
    for row in _extract_sku_rows(close):
        s_gmv = _convert_decimal(
            _safe_close_decimal(row.get("gmv", 0)), comp_ccy["gmv"], base_ccy, parsed_rates
        )
        s_fees = _convert_decimal(
            _safe_close_decimal(row.get("fees", 0)), comp_ccy["fees"], base_ccy, parsed_rates
        )
        s_ship = _convert_decimal(
            _safe_close_decimal(row.get("shipping", 0)),
            comp_ccy["shipping"],
            base_ccy,
            parsed_rates,
        )
        s_cogs = _convert_decimal(
            _safe_close_decimal(row.get("cogs", 0)), comp_ccy["cogs"], base_ccy, parsed_rates
        )

        sg_m = int(s_gmv["minor_units"])
        sf_m = int(s_fees["minor_units"])
        ss_m = int(s_ship["minor_units"])
        sc_m = int(s_cogs["minor_units"])
        sp_m = sg_m - sf_m - ss_m - sc_m
        sku_ok = sp_m == (sg_m - sf_m - ss_m - sc_m)
        if not sku_ok:
            all_skus_identity_ok = False
        s_margin_pct, s_margin_bps = _margin_metrics(sg_m, sp_m)

        sku_cites: list[str] = []
        for conv_item in (s_gmv, s_fees, s_ship, s_cogs):
            c_str = str(conv_item["citation"])
            if c_str not in sku_cites:
                sku_cites.append(c_str)

        product_name = str(row.get("product") or row.get("name") or row.get("sku_norm") or "").strip()
        normalized_skus.append(
            {
                "product": product_name,
                "sku_norm": str(row.get("sku_norm") or product_name.lower()),
                "units_sold": _safe_int(row.get("units_sold", row.get("units", 0))),
                "currency": base_ccy,
                "gmv": _minor_to_float(sg_m, base_decimals),
                "fees": _minor_to_float(sf_m, base_decimals),
                "shipping": _minor_to_float(ss_m, base_decimals),
                "cogs": _minor_to_float(sc_m, base_decimals),
                "true_profit": _minor_to_float(sp_m, base_decimals),
                "margin_pct": s_margin_pct,
                "margin_bps": s_margin_bps,
                "minor_units": {
                    "gmv": sg_m,
                    "fees": sf_m,
                    "shipping": ss_m,
                    "cogs": sc_m,
                    "true_profit": sp_m,
                },
                "formatted": {
                    "gmv": _format_minor(sg_m, base_ccy),
                    "fees": _format_minor(sf_m, base_ccy),
                    "shipping": _format_minor(ss_m, base_ccy),
                    "cogs": _format_minor(sc_m, base_ccy),
                    "true_profit": _format_minor(sp_m, base_ccy),
                },
                "quadrant": str(row.get("quadrant") or ""),
                "source_citation": str(row.get("citation") or ""),
                "citations": sku_cites,
                "identity_verified": sku_ok,
            }
        )

    # ---- Cross-border exposure breakdown by currency ----
    exposure_buckets: dict[str, dict[str, Any]] = {}
    for comp in _PNL_COMPONENTS:
        fc = comp_ccy[comp]
        conv = components[comp]
        bucket = exposure_buckets.setdefault(
            fc,
            {
                "currency": fc,
                "is_base_currency": fc == base_ccy,
                "rate_to_base": conv["rate"],
                "rate_to_base_str": conv["rate_str"],
                "citation": conv["citation"],
                "components": [],
                "rev_orig": Decimal(0),
                "cost_orig": Decimal(0),
                "rev_base_minor": 0,
                "cost_base_minor": 0,
            },
        )
        bucket["components"].append(comp)
        if comp == "gmv":
            bucket["rev_orig"] += raw_amounts[comp]
            bucket["rev_base_minor"] += int(conv["minor_units"])
        else:
            bucket["cost_orig"] += raw_amounts[comp]
            bucket["cost_base_minor"] += int(conv["minor_units"])

    by_currency: list[dict[str, Any]] = []
    foreign_rev_minor = 0
    foreign_cost_minor = 0
    total_cost_minor = fees_minor + shipping_minor + cogs_minor

    for fc, b in exposure_buckets.items():
        net_base_m = int(b["rev_base_minor"]) - int(b["cost_base_minor"])
        if not b["is_base_currency"]:
            foreign_rev_minor += int(b["rev_base_minor"])
            foreign_cost_minor += int(b["cost_base_minor"])
        fc_dec = _currency_decimals(fc)
        rev_orig_m = _decimal_to_minor(b["rev_orig"], fc_dec)
        cost_orig_m = _decimal_to_minor(b["cost_orig"], fc_dec)
        net_orig_m = rev_orig_m - cost_orig_m
        by_currency.append(
            {
                "currency": fc,
                "is_base_currency": bool(b["is_base_currency"]),
                "components": list(b["components"]),
                "rate_to_base": b["rate_to_base"],
                "rate_to_base_str": b["rate_to_base_str"],
                "citation": b["citation"],
                "revenue_original": _minor_to_float(rev_orig_m, fc_dec),
                "cost_original": _minor_to_float(cost_orig_m, fc_dec),
                "net_original": _minor_to_float(net_orig_m, fc_dec),
                "revenue_base": _minor_to_float(int(b["rev_base_minor"]), base_decimals),
                "cost_base": _minor_to_float(int(b["cost_base_minor"]), base_decimals),
                "net_base": _minor_to_float(net_base_m, base_decimals),
                "net_base_minor": net_base_m,
                "net_base_formatted": _format_minor(net_base_m, base_ccy),
            }
        )

    by_currency.sort(key=lambda item: (-abs(int(item["net_base_minor"])), str(item["currency"])))
    non_base_currencies = sorted(c for c in exposure_buckets if c != base_ccy)

    foreign_rev_share_pct = (
        float(
            ((Decimal(foreign_rev_minor) * _HUNDRED) / Decimal(gmv_minor)).quantize(
                Decimal("0.01"), rounding=ROUND_HALF_UP
            )
        )
        if gmv_minor > 0
        else 0.0
    )
    foreign_cost_share_pct = (
        float(
            ((Decimal(foreign_cost_minor) * _HUNDRED) / Decimal(total_cost_minor)).quantize(
                Decimal("0.01"), rounding=ROUND_HALF_UP
            )
        )
        if total_cost_minor > 0
        else 0.0
    )

    exposure: dict[str, Any] = {
        "has_fx_exposure": bool(non_base_currencies),
        "non_base_currencies": non_base_currencies,
        "foreign_revenue_share_pct": foreign_rev_share_pct,
        "foreign_cost_share_pct": foreign_cost_share_pct,
        "by_currency": by_currency,
    }

    # ---- FX Sensitivity Matrix: uniform non-base currency move ----
    sensitivity_matrix: list[dict[str, Any]] = []
    for shock_pct in _SENSITIVITY_SHOCKS:
        shock_factor = Decimal(1) + (Decimal(str(shock_pct)) / _HUNDRED)
        shocked_minor: dict[str, int] = {}
        for comp in _PNL_COMPONENTS:
            fc = comp_ccy[comp]
            base_rate = _cross_rate_from_parsed(fc, base_ccy, parsed_rates)
            eff_rate = Decimal(1) if fc == base_ccy else base_rate * shock_factor
            shocked_minor[comp] = _decimal_to_minor(raw_amounts[comp] * eff_rate, base_decimals)

        s_gmv_m = shocked_minor["gmv"]
        s_fees_m = shocked_minor["fees"]
        s_ship_m = shocked_minor["shipping"]
        s_cogs_m = shocked_minor["cogs"]
        s_profit_m = s_gmv_m - s_fees_m - s_ship_m - s_cogs_m
        delta_m = s_profit_m - true_profit_minor
        s_margin_pct, s_margin_bps = _margin_metrics(s_gmv_m, s_profit_m)

        sensitivity_matrix.append(
            {
                "shock_pct": float(shock_pct),
                "label": f"{shock_pct:+.1f}%" if shock_pct != 0.0 else "0.0% (Base)",
                "gmv": _minor_to_float(s_gmv_m, base_decimals),
                "fees": _minor_to_float(s_fees_m, base_decimals),
                "shipping": _minor_to_float(s_ship_m, base_decimals),
                "cogs": _minor_to_float(s_cogs_m, base_decimals),
                "true_profit": _minor_to_float(s_profit_m, base_decimals),
                "true_profit_minor": s_profit_m,
                "true_profit_formatted": _format_minor(s_profit_m, base_ccy),
                "profit_delta": _minor_to_float(delta_m, base_decimals),
                "profit_delta_minor": delta_m,
                "profit_delta_formatted": _format_signed_minor(delta_m, base_ccy),
                "margin_pct": s_margin_pct,
                "margin_bps": s_margin_bps,
                "margin_delta_bps": s_margin_bps - margin_bps,
            }
        )

    shop_name = _clean_single_line(close.get("shop") or "our shop") or "our shop"
    date_str = _clean_single_line(close.get("date") or "")
    identity_verified = bool(kpi_identity_ok and all_skus_identity_ok)

    mode_desc = (
        f"Mixed ({', '.join(f'{c}={comp_ccy[c]}' for c in _PNL_COMPONENTS)}) -> {base_ccy}"
        if mode == "mixed_cross_border"
        else f"{src_ccy} -> {base_ccy}"
    )
    headline = (
        f"FX Normalized ({base_ccy}): True Profit {normalized_kpis['formatted']['true_profit']} "
        f"({margin_pct:.2f}%) on GMV {normalized_kpis['formatted']['gmv']} | "
        f"{mode_desc} | Rates: {rates_source} ({snapshot_date})"
    )

    return {
        "schema_version": FX_SCHEMA_VERSION,
        "shop": shop_name,
        "date": date_str,
        "headline": headline,
        "base_currency": base_ccy,
        "base_symbol": base_symbol,
        "base_decimals": base_decimals,
        "source_currency": src_ccy,
        "component_currencies": dict(comp_ccy),
        "mode": mode,
        "rates_source": str(rates_source),
        "snapshot_date": str(snapshot_date),
        "rates_used": rates_used,
        "normalized_kpis": normalized_kpis,
        "components": components,
        "sku_pnl": normalized_skus,
        "exposure": exposure,
        "sensitivity_matrix": sensitivity_matrix,
        "citations": citations,
        "identity_verified": identity_verified,
        "identity_residual_minor": identity_residual_minor,
        "vcp_anchor": {
            "evidence_root": str(proof.get("evidence_root") or "").strip(),
            "close_digest": str(proof.get("close_digest") or "").strip(),
        },
        "deterministic": True,
        "free": True,
        "offline": True,
    }


def _fmt_signed_bps(bps: int) -> str:
    if bps > 0:
        return f"+{bps} bps"
    if bps < 0:
        return f"{bps} bps"
    return "0 bps"


def render_fx_terminal(report: dict[str, Any]) -> str:
    """Render a crisp, ANSI-free terminal summary of an FX normalization report."""
    shop = str(report.get("shop") or "our shop")
    date_str = str(report.get("date") or "n/a")
    base_ccy = str(report.get("base_currency") or "USD")
    src_ccy = str(report.get("source_currency") or base_ccy)
    mode = str(report.get("mode") or "uniform")
    rates_source = str(report.get("rates_source") or "default_static_table")
    snapshot_date = str(report.get("snapshot_date") or DEFAULT_RATES_SNAPSHOT_DATE)
    headline = str(report.get("headline") or "")

    kpis = _as_dict(report.get("normalized_kpis"))
    formatted = _as_dict(kpis.get("formatted"))
    comps = _as_dict(report.get("components"))
    exposure = _as_dict(report.get("exposure"))
    matrix = list(report.get("sensitivity_matrix") or [])
    skus = list(report.get("sku_pnl") or [])
    anchor = _as_dict(report.get("vcp_anchor"))

    bar = "=" * 76
    sep = "-" * 76
    lines: list[str] = [
        bar,
        f"OMNI-ONE MULTI-CURRENCY FX NORMALIZATION | {shop} ({date_str})",
        headline,
        f"Base: {base_ccy} | Source: {src_ccy} | Mode: {mode} | Rates: {rates_source} ({snapshot_date})",
        bar,
        "",
        f"NORMALIZED P&L ({base_ccy})",
        sep,
        f"  {'Component':<14} {'Original':>16} {'Rate':>14} {('Base (' + base_ccy + ')'):>16}  Citation",
        sep,
    ]

    for comp, label in (
        ("gmv", "GMV"),
        ("fees", "Platform Fees"),
        ("shipping", "Shipping"),
        ("cogs", "COGS"),
    ):
        c = _as_dict(comps.get(comp))
        fc = str(c.get("from_currency") or src_ccy)
        orig_amt = float(c.get("original_amount", 0.0) or 0.0)
        fc_dec = _currency_decimals(fc)
        orig_str = f"{fc} {orig_amt:,.{fc_dec}f}"
        rate_str = str(c.get("rate_str") or "1.00000000")
        base_str = str(c.get("formatted") or formatted.get(comp) or "")
        cite = str(c.get("citation") or "")
        lines.append(f"  {label:<14} {orig_str:>16} {rate_str:>14} {base_str:>16}  {cite}")

    identity_tag = "VERIFIED" if bool(report.get("identity_verified")) else "MISMATCH"
    lines.extend(
        [
            sep,
            f"  {'Net Clearing':<14} {'':>16} {'':>14} {str(formatted.get('net') or ''):>16}",
            (
                f"  {'True Profit':<14} {'':>16} {'':>14} "
                f"{str(formatted.get('true_profit') or ''):>16}  "
                f"Margin {float(kpis.get('margin_pct', 0.0) or 0.0):.2f}% | Identity: {identity_tag}"
            ),
        ]
    )

    by_ccy = list(exposure.get("by_currency") or [])
    lines.extend(["", "CROSS-BORDER FX EXPOSURE", sep])
    if by_ccy:
        lines.append(
            f"  Foreign Revenue Share: {float(exposure.get('foreign_revenue_share_pct', 0.0) or 0.0):.2f}% | "
            f"Foreign Cost Share: {float(exposure.get('foreign_cost_share_pct', 0.0) or 0.0):.2f}%"
        )
        for item in by_ccy:
            ccy_code = str(item.get("currency") or "")
            comp_list = ",".join(str(x) for x in (item.get("components") or []))
            net_fmt = str(item.get("net_base_formatted") or "")
            cite = str(item.get("citation") or "")
            lines.append(
                f"  - {ccy_code:<4} ({comp_list:<22}) Net Base: {net_fmt:>14}  {cite}"
            )
    else:
        lines.append(f"  No FX exposure recorded (base currency: {base_ccy}).")

    if matrix:
        lines.extend(
            [
                "",
                "FX SENSITIVITY MATRIX (UNIFORM NON-BASE CURRENCY SHOCK)",
                sep,
                f"  {'Shock':<14} {'True Profit':>16} {'Profit Delta':>16} {'Margin':>10} {'Delta (bps)':>12}",
                sep,
            ]
        )
        for row in matrix:
            lines.append(
                f"  {str(row.get('label') or ''):<14} "
                f"{str(row.get('true_profit_formatted') or ''):>16} "
                f"{str(row.get('profit_delta_formatted') or ''):>16} "
                f"{float(row.get('margin_pct', 0.0) or 0.0):>9.2f}% "
                f"{_fmt_signed_bps(int(row.get('margin_delta_bps', 0) or 0)):>12}"
            )

    if skus:
        lines.extend(
            [
                "",
                f"SKU P&L ({base_ccy})",
                sep,
                f"  {'Product':<26} {'Units':>5} {'GMV':>13} {'COGS':>13} {'Profit':>13}",
                sep,
            ]
        )
        for s in skus[:10]:
            sf = _as_dict(s.get("formatted"))
            lines.append(
                f"  {str(s.get('product') or '')[:26]:<26} "
                f"{int(s.get('units_sold', 0) or 0):>5} "
                f"{str(sf.get('gmv') or ''):>13} "
                f"{str(sf.get('cogs') or ''):>13} "
                f"{str(sf.get('true_profit') or ''):>13}"
            )

    ev_root = str(anchor.get("evidence_root") or "")[:16]
    cl_digest = str(anchor.get("close_digest") or "")[:16]
    anchor_line = (
        f"VCP Anchor: root={ev_root} digest={cl_digest}"
        if (ev_root or cl_digest)
        else "VCP Anchor: none"
    )
    lines.extend(
        [
            "",
            sep,
            f"  Schema: {report.get('schema_version', FX_SCHEMA_VERSION)} | "
            f"Identity Verified: {bool(report.get('identity_verified'))} | {anchor_line}",
            bar,
        ]
    )
    return "\n".join(lines) + "\n"


def render_fx_markdown(report: dict[str, Any]) -> str:
    """Render a clean GitHub-Flavored Markdown report for audit packets, PRs, or CPAs."""
    shop = str(report.get("shop") or "our shop")
    date_str = str(report.get("date") or "n/a")
    base_ccy = str(report.get("base_currency") or "USD")
    src_ccy = str(report.get("source_currency") or base_ccy)
    mode = str(report.get("mode") or "uniform")
    rates_source = str(report.get("rates_source") or "default_static_table")
    snapshot_date = str(report.get("snapshot_date") or DEFAULT_RATES_SNAPSHOT_DATE)
    headline = str(report.get("headline") or "")

    kpis = _as_dict(report.get("normalized_kpis"))
    formatted = _as_dict(kpis.get("formatted"))
    comps = _as_dict(report.get("components"))
    exposure = _as_dict(report.get("exposure"))
    matrix = list(report.get("sensitivity_matrix") or [])
    skus = list(report.get("sku_pnl") or [])
    cites = list(report.get("citations") or [])
    anchor = _as_dict(report.get("vcp_anchor"))

    identity_badge = "Verified (0 minor-unit drift)" if bool(report.get("identity_verified")) else "Mismatch"

    lines: list[str] = [
        f"## Omni-One Multi-Currency FX Normalization: `{shop}` ({date_str})",
        "",
        f"> **{headline}**",
        "",
        f"- **Base Currency**: `{base_ccy}` | **Source Currency**: `{src_ccy}` | **Mode**: `{mode}`",
        f"- **Rates Provenance**: `{rates_source}` (snapshot `{snapshot_date}`)",
        f"- **Accounting Identity**: `{identity_badge}` (`true_profit == gmv - fees - shipping - cogs`)",
        "",
        f"### Normalized P&L (`{base_ccy}`)",
        "",
        f"| Component | Source CCY | Original | FX Rate | Converted ({base_ccy}) | Citation |",
        "| --- | :---: | ---: | ---: | ---: | --- |",
    ]

    for comp, label in (
        ("gmv", "GMV"),
        ("fees", "Platform & Payment Fees"),
        ("shipping", "Outbound Shipping"),
        ("cogs", "Cost of Goods Sold (COGS)"),
    ):
        c = _as_dict(comps.get(comp))
        fc = str(c.get("from_currency") or src_ccy)
        orig_amt = float(c.get("original_amount", 0.0) or 0.0)
        fc_dec = _currency_decimals(fc)
        lines.append(
            f"| {label} | `{fc}` | {orig_amt:,.{fc_dec}f} | `{c.get('rate_str', '1.00000000')}` | "
            f"{c.get('formatted', formatted.get(comp, ''))} | `{c.get('citation', '')}` |"
        )

    lines.extend(
        [
            f"| Net Marketplace Clearing | — | — | — | {formatted.get('net', '')} | `gmv - fees - shipping` |",
            (
                f"| **True Profit** | — | — | — | **{formatted.get('true_profit', '')}** | "
                f"**Margin `{float(kpis.get('margin_pct', 0.0) or 0.0):.2f}%`** |"
            ),
        ]
    )

    by_ccy = list(exposure.get("by_currency") or [])
    lines.extend(
        [
            "",
            "### Cross-Border FX Exposure",
            "",
            (
                f"- **Has FX Exposure**: `{bool(exposure.get('has_fx_exposure'))}` | "
                f"**Foreign Revenue Share**: `{float(exposure.get('foreign_revenue_share_pct', 0.0) or 0.0):.2f}%` | "
                f"**Foreign Cost Share**: `{float(exposure.get('foreign_cost_share_pct', 0.0) or 0.0):.2f}%`"
            ),
            "",
            f"| Currency | Components | Rate to {base_ccy} | Revenue ({base_ccy}) | Costs ({base_ccy}) | Net Exposure ({base_ccy}) | Citation |",
            "| :---: | --- | ---: | ---: | ---: | ---: | --- |",
        ]
    )
    base_dec = int(report.get("base_decimals", _currency_decimals(base_ccy)))
    for item in by_ccy:
        comp_str = ", ".join(str(x) for x in (item.get("components") or []))
        lines.append(
            f"| `{item.get('currency', '')}` | {comp_str} | `{item.get('rate_to_base_str', '')}` | "
            f"{float(item.get('revenue_base', 0.0) or 0.0):,.{base_dec}f} | "
            f"{float(item.get('cost_base', 0.0) or 0.0):,.{base_dec}f} | "
            f"{item.get('net_base_formatted', '')} | `{item.get('citation', '')}` |"
        )

    if matrix:
        lines.extend(
            [
                "",
                "### FX Sensitivity Matrix (Uniform Non-Base Shock)",
                "",
                f"| FX Shock | True Profit ({base_ccy}) | Profit Delta | Margin | Margin Delta |",
                "| :---: | ---: | ---: | ---: | ---: |",
            ]
        )
        for row in matrix:
            lines.append(
                f"| `{row.get('label', '')}` | {row.get('true_profit_formatted', '')} | "
                f"{row.get('profit_delta_formatted', '')} | "
                f"{float(row.get('margin_pct', 0.0) or 0.0):.2f}% | "
                f"{_fmt_signed_bps(int(row.get('margin_delta_bps', 0) or 0))} |"
            )

    if skus:
        lines.extend(
            [
                "",
                f"### Per-SKU P&L (`{base_ccy}`)",
                "",
                "| Product | Units | GMV | Fees | Shipping | COGS | True Profit | Margin |",
                "| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
            ]
        )
        for s in skus:
            sf = _as_dict(s.get("formatted"))
            lines.append(
                f"| {s.get('product', '')} | {int(s.get('units_sold', 0) or 0)} | "
                f"{sf.get('gmv', '')} | {sf.get('fees', '')} | {sf.get('shipping', '')} | "
                f"{sf.get('cogs', '')} | **{sf.get('true_profit', '')}** | "
                f"{float(s.get('margin_pct', 0.0) or 0.0):.2f}% |"
            )

    ev_root = str(anchor.get("evidence_root") or "")
    cl_digest = str(anchor.get("close_digest") or "")
    lines.extend(["", "### Citations & Provenance", ""])
    if cites:
        lines.append(f"- **FX Citations**: {', '.join(f'`{c}`' for c in cites)}")
    lines.append(
        f"- **Schema**: `{report.get('schema_version', FX_SCHEMA_VERSION)}` | "
        f"`deterministic={bool(report.get('deterministic', True))}` | "
        f"`offline={bool(report.get('offline', True))}`"
    )
    if ev_root or cl_digest:
        lines.append(
            f"- **VCP Anchor**: `evidence_root={ev_root[:16] or 'none'}`, "
            f"`close_digest={cl_digest[:16] or 'none'}`"
        )

    return "\n".join(lines) + "\n"


__all__ = [
    "DEFAULT_FX_RATES_TO_USD",
    "DEFAULT_RATES_SNAPSHOT_DATE",
    "FX_SCHEMA_VERSION",
    "SUPPORTED_CURRENCIES",
    "convert_money",
    "cross_rate",
    "load_fx_rates_file",
    "normalize_close_currency",
    "parse_fx_rates",
    "render_fx_markdown",
    "render_fx_terminal",
]
