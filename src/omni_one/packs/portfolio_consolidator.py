"""
Multi-Shop Multi-Currency Portfolio Consolidation & RFC-6962 Merkle Roll-Up Sidecar.
====================================================================================
Consolidates an arbitrary portfolio of Omni-One Daily Closes across multiple brands
and local currencies into a single reporting base currency with exact `decimal.Decimal`
minor-unit arithmetic, symmetric intercompany eliminations, an RFC-6962 portfolio
Merkle roll-up with per-shop cryptographic inclusion proofs, capital allocation
rankings, and an optional consolidated balanced double-entry general ledger.

Design guarantees:
- 100% deterministic, stdlib-only, offline, $0, zero LLM arithmetic.
- Pure sidecar: NEVER mutates input shop closes, proofs, tax reserves, rates, or
  intercompany eliminations.
- Exact `decimal.Decimal` integer minor-unit math (`ROUND_HALF_UP`, including
  zero-decimal currencies like `JPY`):
    `true_profit_minor == gmv_minor - fees_minor - shipping_minor - cogs_minor`
  holds mathematically with zero penny/yen drift on every input.
- Intercompany eliminations deduct symmetrically from consolidated GMV and COGS
  (exact zero net profit impact), preventing double-counted inter-brand revenue
  while keeping consolidated profit equal to the sum of child shop profits.
- RFC-6962 Portfolio Merkle Root commits deterministically to every child shop leaf
  sorted by shop name, storing O(log N) Merkle inclusion proofs so any individual
  shop can be cryptographically proven to belong to the portfolio root.
"""
from __future__ import annotations

import math
import random
import re
from datetime import date
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation
from typing import Any, TypeGuard

from omni_one.core.proof import (
    GENESIS_CHAIN,
    build_close_proof,
    canonical_json,
    compute_close_digest,
    hash_leaf,
    merkle_proof,
    merkle_root,
    proof_summary,
    verify_merkle_proof,
)
from omni_one.packs.accounting_ledger import (
    build_double_entry_journal,
    journal_to_beancount,
    journal_to_qbo_csv,
    journal_to_xero_csv,
)
from omni_one.packs.fx_normalize import (
    DEFAULT_RATES_SNAPSHOT_DATE,
    SUPPORTED_CURRENCIES,
    convert_money,
    normalize_close_currency,
    parse_fx_rates,
)
from omni_one.packs.tax_cash_reserve import compute_tax_cash_reserve

PORTFOLIO_SCHEMA_VERSION = "portfolio-1.0"

_HUNDRED = Decimal(100)
_TEN_THOUSAND = Decimal(10000)
_ISO_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
_DEMO_DATE = "2026-10-10"
_LEAF_FIELDS: tuple[str, ...] = (
    "shop",
    "currency",
    "close_digest",
    "evidence_root",
    "inputs_root",
    "chain_hash",
    "true_profit_base_minor",
)


def _as_dict(value: Any) -> dict[str, Any]:
    return value if isinstance(value, dict) else {}


def _clean_single_line(text: Any) -> str:
    return " ".join(str(text or "").replace("\r", " ").replace("\n", " ").split())


def _is_strict_int(value: Any) -> TypeGuard[int]:
    return isinstance(value, int) and not isinstance(value, bool)


def _normalize_currency_code(code: Any) -> str:
    if not isinstance(code, str) or not code.strip():
        raise ValueError(f"Invalid currency code: {code!r}")
    norm = code.strip().upper()
    if norm not in SUPPORTED_CURRENCIES:
        supported = ", ".join(sorted(SUPPORTED_CURRENCIES))
        raise ValueError(f"Unsupported currency code {code!r}. Supported: {supported}")
    return norm


def _currency_decimals(currency: str) -> int:
    info = SUPPORTED_CURRENCIES.get(currency)
    return int(info["decimals"]) if info is not None else 2


def _currency_symbol(currency: str) -> str:
    info = SUPPORTED_CURRENCIES.get(currency)
    return str(info["symbol"]) if info is not None else f"{currency} "


def _parse_strict_decimal(value: Any, *, field_name: str = "amount") -> Decimal:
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


def _safe_decimal(value: Any) -> Decimal:
    if value is None or isinstance(value, bool):
        return Decimal(0)
    try:
        return _parse_strict_decimal(value, field_name="value")
    except ValueError:
        return Decimal(0)


def _decimal_to_minor(value: Decimal, decimals: int) -> int:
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
    symbol = _currency_symbol(currency)
    decimals = _currency_decimals(currency)
    if minor_units == 0:
        return f"{symbol}{Decimal(0):,.{decimals}f}"
    sign = "-" if minor_units < 0 else ""
    abs_val = _minor_to_decimal(abs(minor_units), decimals)
    return f"{sign}{symbol}{abs_val:,.{decimals}f}"


def _margin_metrics(gmv_minor: int, profit_minor: int) -> tuple[float, int]:
    """Compute exact `(margin_pct, margin_bps)` from minor units."""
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


def _share_pct(part_minor: int, total_minor: int) -> float:
    if total_minor <= 0:
        return 0.0
    pct_dec = ((Decimal(part_minor) * _HUNDRED) / Decimal(total_minor)).quantize(
        Decimal("0.01"), rounding=ROUND_HALF_UP
    )
    return 0.0 if pct_dec == 0 else float(pct_dec)


def _parse_iso_date(raw: Any) -> date | None:
    text = str(raw or "").strip()
    if len(text) >= 10 and _ISO_DATE_RE.match(text[:10]):
        try:
            return date.fromisoformat(text[:10])
        except ValueError:
            return None
    return None


def _fmt_signed_bps(bps: int) -> str:
    if bps > 0:
        return f"+{bps} bps"
    if bps < 0:
        return f"{bps} bps"
    return "0 bps"


def _resolve_shop_proof_fields(
    close: dict[str, Any],
    proof: dict[str, Any] | None,
) -> dict[str, str]:
    """Resolve child shop VCP proof fields without mutating caller inputs."""
    src: dict[str, Any] | None = None
    if isinstance(proof, dict) and proof:
        src = proof
    elif isinstance(close.get("proof"), dict) and close["proof"]:
        src = close["proof"]
    if src is None:
        src = build_close_proof(close)

    close_digest = str(src.get("close_digest") or "").strip() or compute_close_digest(close)
    evidence_root = str(src.get("evidence_root") or "").strip()
    inputs_root = str(src.get("inputs_root") or "").strip()
    chain_hash = str(src.get("chain_hash") or "").strip()
    return {
        "close_digest": close_digest,
        "evidence_root": evidence_root,
        "inputs_root": inputs_root,
        "chain_hash": chain_hash,
    }


def _classify_capital_allocation(
    *,
    true_profit_minor: int,
    margin_pct: float,
    margin_spread_bps: int,
    money_at_risk_minor: int,
) -> tuple[str, str]:
    """Deterministically assign a capital allocation tag and concise rationale."""
    if true_profit_minor <= 0:
        return (
            "CAPITAL_PROTECT",
            f"Non-positive profit (margin {margin_pct:.2f}%); freeze expansion spend and audit unit costs.",
        )
    if margin_pct < 10.0:
        return (
            "CAPITAL_PROTECT",
            f"Compressed {margin_pct:.2f}% margin (<10%); protect working capital before scaling.",
        )
    if money_at_risk_minor > 0 and money_at_risk_minor * 2 >= true_profit_minor:
        return (
            "CAPITAL_PROTECT",
            "Dispute/risk exposure >= 50% of true profit; resolve open exposure before allocating capital.",
        )
    if (
        margin_pct >= 25.0
        and margin_spread_bps >= 0
        and money_at_risk_minor * 4 < true_profit_minor
    ):
        return (
            "SCALE_WINNER",
            f"High-margin leader ({margin_pct:.2f}%, {_fmt_signed_bps(margin_spread_bps)} vs portfolio) with low risk.",
        )
    if (
        margin_pct < 20.0
        or margin_spread_bps <= -500
        or (money_at_risk_minor > 0 and money_at_risk_minor * 4 >= true_profit_minor)
    ):
        return (
            "MARGIN_WATCH",
            f"Positive profit but lagging margin ({margin_pct:.2f}%, {_fmt_signed_bps(margin_spread_bps)}) or elevated risk.",
        )
    return (
        "CORE_PERFORMER",
        f"Steady profitable contributor ({margin_pct:.2f}% margin, {_fmt_signed_bps(margin_spread_bps)} vs portfolio).",
    )


def _canonical_leaf_dict(entry: dict[str, Any]) -> dict[str, Any]:
    return {
        "shop": str(entry["shop"]),
        "currency": str(entry["currency"]),
        "close_digest": str(entry["close_digest"]),
        "evidence_root": str(entry["evidence_root"]),
        "inputs_root": str(entry["inputs_root"]),
        "chain_hash": str(entry["chain_hash"]),
        "true_profit_base_minor": int(entry["true_profit_base_minor"]),
    }


def consolidate_portfolio(
    shops: list[dict[str, Any]],
    *,
    base_currency: str = "USD",
    rates: dict[str, Any] | None = None,
    intercompany_eliminations: list[dict[str, Any]] | None = None,
    include_ledger: bool = True,
    portfolio_name: str = "Consolidated Portfolio",
) -> dict[str, Any]:
    """Consolidate multi-shop, multi-currency daily closes into an auditable portfolio rollup.

    Pure sidecar: NEVER mutates `shops`, child closes, proofs, tax reserves, `rates`,
    or `intercompany_eliminations`.
    """
    if not isinstance(shops, list):
        raise ValueError("shops must be a list of shop entry dicts.")
    if intercompany_eliminations is not None and not isinstance(intercompany_eliminations, list):
        raise ValueError("intercompany_eliminations must be a list of dicts when provided.")

    base_ccy = _normalize_currency_code(base_currency)
    # Validate rates upfront (never mutating caller's dict).
    parse_fx_rates(rates, strict=True)

    base_decimals = _currency_decimals(base_ccy)
    base_symbol = _currency_symbol(base_ccy)
    clean_portfolio_name = _clean_single_line(portfolio_name) or "Consolidated Portfolio"

    rates_used: dict[str, dict[str, Any]] = {}
    citations: list[str] = []

    def _record_rate_entry(pair_key: str, entry: dict[str, Any]) -> None:
        if pair_key not in rates_used:
            rates_used[pair_key] = {
                "from_currency": str(entry["from_currency"]),
                "to_currency": str(entry["to_currency"]),
                "rate": float(entry["rate"]),
                "rate_str": str(entry["rate_str"]),
                "citation": str(entry["citation"]),
            }
        cite = str(entry["citation"])
        if cite and cite not in citations:
            citations.append(cite)

    def _record_conversion(conv: dict[str, Any]) -> None:
        fc = str(conv["from_currency"])
        tc = str(conv["to_currency"])
        _record_rate_entry(f"{fc}->{tc}", conv)

    normalized_shop_records: list[dict[str, Any]] = []
    parsed_dates: list[date] = []

    for idx, raw_entry in enumerate(shops):
        if not isinstance(raw_entry, dict):
            raise ValueError(f"shops[{idx}] must be a dict.")
        raw_close = raw_entry.get("close")
        if raw_close is None:
            close_dict: dict[str, Any] = {}
        elif isinstance(raw_close, dict):
            close_dict = raw_close
        else:
            raise ValueError(f"shops[{idx}]['close'] must be a dict.")

        shop_name = (
            _clean_single_line(raw_entry.get("shop") or close_dict.get("shop") or f"Shop {idx + 1}")
            or f"Shop {idx + 1}"
        )
        raw_ccy = raw_entry.get("currency")
        shop_ccy = _normalize_currency_code(raw_ccy if raw_ccy is not None else "USD")

        raw_comp_ccy = raw_entry.get("component_currencies")
        comp_ccy_arg = raw_comp_ccy if isinstance(raw_comp_ccy, dict) else None

        fx_report = normalize_close_currency(
            close_dict,
            base_currency=base_ccy,
            source_currency=shop_ccy,
            component_currencies=comp_ccy_arg,
            rates=rates,
        )
        for pair_key, rate_info in _as_dict(fx_report.get("rates_used")).items():
            _record_rate_entry(pair_key, rate_info)

        norm_kpis = _as_dict(fx_report.get("normalized_kpis"))
        mu = _as_dict(norm_kpis.get("minor_units"))
        gmv_m = int(mu.get("gmv", 0))
        fees_m = int(mu.get("fees", 0))
        shipping_m = int(mu.get("shipping", 0))
        net_m = int(mu.get("net", gmv_m - fees_m - shipping_m))
        cogs_m = int(mu.get("cogs", 0))
        profit_m = gmv_m - fees_m - shipping_m - cogs_m
        risk_m = int(mu.get("money_at_risk", 0))
        orders_n = int(norm_kpis.get("orders", 0))
        shop_margin_pct, shop_margin_bps = _margin_metrics(gmv_m, profit_m)

        # Deterministic close date discovery for tax reserve + portfolio date
        close_date_obj = _parse_iso_date(close_dict.get("date"))
        if close_date_obj is not None:
            parsed_dates.append(close_date_obj)

        # Resolve tax reserve (auto-compute via compute_tax_cash_reserve if omitted)
        raw_tax = raw_entry.get("tax_reserve")
        tax_auto_computed = False
        if isinstance(raw_tax, dict) and raw_tax:
            tax_src = raw_tax
        else:
            ref_today = close_date_obj or _parse_iso_date(DEFAULT_RATES_SNAPSHOT_DATE)
            raw_kpis = _as_dict(close_dict.get("kpis"))
            if "true_profit" in raw_kpis and raw_kpis.get("true_profit") is not None:
                tax_close_input = close_dict
            else:
                derived_local_profit = (
                    _safe_decimal(raw_kpis.get("gmv", 0))
                    - _safe_decimal(raw_kpis.get("fees", 0))
                    - _safe_decimal(raw_kpis.get("shipping", 0))
                    - _safe_decimal(raw_kpis.get("cogs", 0))
                )
                tax_close_input = {
                    **close_dict,
                    "kpis": {**raw_kpis, "true_profit": float(derived_local_profit)},
                }
            tax_src = compute_tax_cash_reserve(tax_close_input, today=ref_today)
            tax_auto_computed = True

        raw_sales_tax = _safe_decimal(
            tax_src.get("sales_tax_escrow_usd", tax_src.get("sales_tax_escrow", 0))
        )
        raw_income_tax = _safe_decimal(
            tax_src.get("income_tax_reserve_usd", tax_src.get("income_tax_reserve", 0))
        )
        raw_total_tax = _safe_decimal(
            tax_src.get("total_tax_reserve_usd", tax_src.get("total_tax_reserve", 0))
        )
        if raw_sales_tax == 0 and raw_income_tax == 0 and raw_total_tax > 0:
            raw_income_tax = raw_total_tax

        raw_urgent_reorder = _safe_decimal(
            tax_src.get("urgent_reorder_reserve_usd", tax_src.get("urgent_reorder_reserve", 0))
        )

        sales_tax_conv = convert_money(raw_sales_tax, shop_ccy, base_ccy, rates=rates)
        income_tax_conv = convert_money(raw_income_tax, shop_ccy, base_ccy, rates=rates)
        urgent_reorder_conv = convert_money(raw_urgent_reorder, shop_ccy, base_ccy, rates=rates)
        _record_conversion(sales_tax_conv)

        sales_tax_m = int(sales_tax_conv["minor_units"])
        income_tax_m = int(income_tax_conv["minor_units"])
        tax_total_m = sales_tax_m + income_tax_m
        urgent_reorder_m = int(urgent_reorder_conv["minor_units"])

        # Preserve exact base minor-unit identity for safe_to_spend unless caller supplied an
        # explicit custom override that diverges from `true_profit - tax - urgent_reorder`.
        raw_safe_key = (
            "safe_to_spend_from_period_usd"
            if "safe_to_spend_from_period_usd" in tax_src
            else ("safe_to_spend" if "safe_to_spend" in tax_src else "")
        )
        if tax_auto_computed or not raw_safe_key:
            safe_to_spend_m = profit_m - tax_total_m - urgent_reorder_m
        else:
            local_kpis = _as_dict(close_dict.get("kpis"))
            local_profit = _safe_decimal(
                tax_src.get("true_profit_usd", local_kpis.get("true_profit", 0))
            )
            local_safe = _safe_decimal(tax_src.get(raw_safe_key, 0))
            expected_local_safe = local_profit - (raw_sales_tax + raw_income_tax) - raw_urgent_reorder
            if abs(local_safe - expected_local_safe) <= Decimal("0.02"):
                safe_to_spend_m = profit_m - tax_total_m - urgent_reorder_m
            else:
                safe_conv = convert_money(local_safe, shop_ccy, base_ccy, rates=rates)
                safe_to_spend_m = int(safe_conv["minor_units"])

        # Resolve VCP proof fields (never mutating input proof or close)
        raw_proof = raw_entry.get("proof")
        proof_arg = raw_proof if isinstance(raw_proof, dict) else None
        proof_fields = _resolve_shop_proof_fields(close_dict, proof_arg)

        # Primary FX rate info for the shop's local currency -> base currency
        gmv_comp = _as_dict(_as_dict(fx_report.get("components")).get("gmv"))
        shop_fx_rate = float(gmv_comp.get("rate", 1.0))
        shop_fx_rate_str = str(gmv_comp.get("rate_str") or "1.00000000")
        shop_fx_citation = str(gmv_comp.get("citation") or f"[fx:{shop_ccy}->{base_ccy}@1.00000000]")

        normalized_shop_records.append(
            {
                "shop": shop_name,
                "local_currency": shop_ccy,
                "date": _clean_single_line(close_dict.get("date") or ""),
                "orders": orders_n,
                "fx_rate_to_base": shop_fx_rate,
                "fx_rate_to_base_str": shop_fx_rate_str,
                "fx_citation": shop_fx_citation,
                "gmv_base": _minor_to_float(gmv_m, base_decimals),
                "fees_base": _minor_to_float(fees_m, base_decimals),
                "shipping_base": _minor_to_float(shipping_m, base_decimals),
                "net_base": _minor_to_float(net_m, base_decimals),
                "cogs_base": _minor_to_float(cogs_m, base_decimals),
                "true_profit_base": _minor_to_float(profit_m, base_decimals),
                "margin_pct": shop_margin_pct,
                "margin_bps": shop_margin_bps,
                "money_at_risk_base": _minor_to_float(risk_m, base_decimals),
                "sales_tax_escrow_base": _minor_to_float(sales_tax_m, base_decimals),
                "income_tax_reserve_base": _minor_to_float(income_tax_m, base_decimals),
                "tax_reserve_base": _minor_to_float(tax_total_m, base_decimals),
                "urgent_reorder_reserve_base": _minor_to_float(urgent_reorder_m, base_decimals),
                "safe_to_spend_base": _minor_to_float(safe_to_spend_m, base_decimals),
                "tax_reserve_auto_computed": tax_auto_computed,
                "minor_units": {
                    "gmv": gmv_m,
                    "fees": fees_m,
                    "shipping": shipping_m,
                    "net": net_m,
                    "cogs": cogs_m,
                    "true_profit": profit_m,
                    "money_at_risk": risk_m,
                    "sales_tax_escrow": sales_tax_m,
                    "income_tax_reserve": income_tax_m,
                    "tax_reserve": tax_total_m,
                    "urgent_reorder_reserve": urgent_reorder_m,
                    "safe_to_spend": safe_to_spend_m,
                },
                "formatted": {
                    "gmv": _format_minor(gmv_m, base_ccy),
                    "fees": _format_minor(fees_m, base_ccy),
                    "shipping": _format_minor(shipping_m, base_ccy),
                    "net": _format_minor(net_m, base_ccy),
                    "cogs": _format_minor(cogs_m, base_ccy),
                    "true_profit": _format_minor(profit_m, base_ccy),
                    "money_at_risk": _format_minor(risk_m, base_ccy),
                    "tax_reserve": _format_minor(tax_total_m, base_ccy),
                    "safe_to_spend": _format_minor(safe_to_spend_m, base_ccy),
                },
                "vcp": proof_fields,
                "identity_verified": bool(fx_report.get("identity_verified", True))
                and profit_m == (gmv_m - fees_m - shipping_m - cogs_m),
            }
        )

    # Sort shop records deterministically by shop name (with currency & close_digest tie-breaks).
    normalized_shop_records.sort(
        key=lambda rec: (
            str(rec["shop"]),
            str(rec["local_currency"]),
            str(rec["vcp"]["close_digest"]),
        )
    )

    # ---- Intercompany eliminations (symmetric GMV & COGS deduction, 0 profit impact) ----
    processed_eliminations: list[dict[str, Any]] = []
    total_elim_minor = 0
    for e_idx, raw_elim in enumerate(intercompany_eliminations or []):
        if not isinstance(raw_elim, dict):
            raise ValueError(f"intercompany_eliminations[{e_idx}] must be a dict.")
        from_shop = _clean_single_line(raw_elim.get("from_shop") or "")
        to_shop = _clean_single_line(raw_elim.get("to_shop") or "")
        memo = _clean_single_line(raw_elim.get("memo") or "Intercompany transfer elimination")
        raw_elim_ccy = raw_elim.get("currency")
        elim_ccy = (
            _normalize_currency_code(raw_elim_ccy)
            if isinstance(raw_elim_ccy, str) and raw_elim_ccy.strip()
            else base_ccy
        )
        amt_dec = _parse_strict_decimal(
            raw_elim.get("amount"), field_name=f"intercompany_eliminations[{e_idx}]['amount']"
        )
        if amt_dec < 0:
            raise ValueError(
                f"intercompany_eliminations[{e_idx}]['amount'] must be non-negative, got {raw_elim.get('amount')!r}"
            )
        conv = convert_money(amt_dec, elim_ccy, base_ccy, rates=rates)
        _record_conversion(conv)
        amt_base_minor = int(conv["minor_units"])
        total_elim_minor += amt_base_minor
        processed_eliminations.append(
            {
                "from_shop": from_shop,
                "to_shop": to_shop,
                "memo": memo,
                "original_amount": float(conv["original_amount"]),
                "currency": elim_ccy,
                "base_currency": base_ccy,
                "rate": float(conv["rate"]),
                "rate_str": str(conv["rate_str"]),
                "amount_base": float(conv["converted_amount"]),
                "amount_base_minor": amt_base_minor,
                "amount_base_formatted": str(conv["formatted"]),
                "net_profit_impact_minor": 0,
                "citation": str(conv["citation"]),
            }
        )

    # ---- Exact minor-unit consolidation sums ----
    gross_gmv_minor = sum(int(r["minor_units"]["gmv"]) for r in normalized_shop_records)
    gross_fees_minor = sum(int(r["minor_units"]["fees"]) for r in normalized_shop_records)
    gross_shipping_minor = sum(int(r["minor_units"]["shipping"]) for r in normalized_shop_records)
    gross_cogs_minor = sum(int(r["minor_units"]["cogs"]) for r in normalized_shop_records)
    gross_net_minor = gross_gmv_minor - gross_fees_minor - gross_shipping_minor
    gross_profit_minor = gross_gmv_minor - gross_fees_minor - gross_shipping_minor - gross_cogs_minor
    gross_margin_pct, gross_margin_bps = _margin_metrics(gross_gmv_minor, gross_profit_minor)

    consolidated_gmv_minor = gross_gmv_minor - total_elim_minor
    consolidated_fees_minor = gross_fees_minor
    consolidated_shipping_minor = gross_shipping_minor
    consolidated_cogs_minor = gross_cogs_minor - total_elim_minor
    consolidated_net_minor = (
        consolidated_gmv_minor - consolidated_fees_minor - consolidated_shipping_minor
    )
    consolidated_profit_minor = (
        consolidated_gmv_minor
        - consolidated_fees_minor
        - consolidated_shipping_minor
        - consolidated_cogs_minor
    )
    identity_residual_minor = consolidated_profit_minor - (
        consolidated_gmv_minor
        - consolidated_fees_minor
        - consolidated_shipping_minor
        - consolidated_cogs_minor
    )
    all_shops_identity_ok = all(bool(r["identity_verified"]) for r in normalized_shop_records)
    identity_verified = bool(
        identity_residual_minor == 0
        and consolidated_profit_minor == gross_profit_minor
        and all_shops_identity_ok
    )

    consolidated_margin_pct, consolidated_margin_bps = _margin_metrics(
        consolidated_gmv_minor, consolidated_profit_minor
    )
    total_orders = sum(int(r["orders"]) for r in normalized_shop_records)
    if total_orders > 0:
        aov_dec = _minor_to_decimal(consolidated_gmv_minor, base_decimals) / Decimal(total_orders)
        consolidated_aov_minor = _decimal_to_minor(aov_dec, base_decimals)
    else:
        consolidated_aov_minor = 0

    total_risk_minor = sum(int(r["minor_units"]["money_at_risk"]) for r in normalized_shop_records)
    total_sales_tax_minor = sum(
        int(r["minor_units"]["sales_tax_escrow"]) for r in normalized_shop_records
    )
    total_income_tax_minor = sum(
        int(r["minor_units"]["income_tax_reserve"]) for r in normalized_shop_records
    )
    total_tax_reserve_minor = total_sales_tax_minor + total_income_tax_minor
    total_urgent_reorder_minor = sum(
        int(r["minor_units"]["urgent_reorder_reserve"]) for r in normalized_shop_records
    )
    total_safe_to_spend_minor = sum(
        int(r["minor_units"]["safe_to_spend"]) for r in normalized_shop_records
    )

    gross_kpis: dict[str, Any] = {
        "currency": base_ccy,
        "decimals": base_decimals,
        "symbol": base_symbol,
        "gmv": _minor_to_float(gross_gmv_minor, base_decimals),
        "fees": _minor_to_float(gross_fees_minor, base_decimals),
        "shipping": _minor_to_float(gross_shipping_minor, base_decimals),
        "net": _minor_to_float(gross_net_minor, base_decimals),
        "cogs": _minor_to_float(gross_cogs_minor, base_decimals),
        "true_profit": _minor_to_float(gross_profit_minor, base_decimals),
        "margin_pct": gross_margin_pct,
        "margin_bps": gross_margin_bps,
        "orders": total_orders,
        "minor_units": {
            "gmv": gross_gmv_minor,
            "fees": gross_fees_minor,
            "shipping": gross_shipping_minor,
            "net": gross_net_minor,
            "cogs": gross_cogs_minor,
            "true_profit": gross_profit_minor,
        },
        "formatted": {
            "gmv": _format_minor(gross_gmv_minor, base_ccy),
            "fees": _format_minor(gross_fees_minor, base_ccy),
            "shipping": _format_minor(gross_shipping_minor, base_ccy),
            "net": _format_minor(gross_net_minor, base_ccy),
            "cogs": _format_minor(gross_cogs_minor, base_ccy),
            "true_profit": _format_minor(gross_profit_minor, base_ccy),
        },
    }

    consolidated_kpis: dict[str, Any] = {
        "currency": base_ccy,
        "decimals": base_decimals,
        "symbol": base_symbol,
        "gmv": _minor_to_float(consolidated_gmv_minor, base_decimals),
        "fees": _minor_to_float(consolidated_fees_minor, base_decimals),
        "shipping": _minor_to_float(consolidated_shipping_minor, base_decimals),
        "net": _minor_to_float(consolidated_net_minor, base_decimals),
        "cogs": _minor_to_float(consolidated_cogs_minor, base_decimals),
        "true_profit": _minor_to_float(consolidated_profit_minor, base_decimals),
        "margin_pct": consolidated_margin_pct,
        "margin_bps": consolidated_margin_bps,
        "orders": total_orders,
        "aov": _minor_to_float(consolidated_aov_minor, base_decimals),
        "money_at_risk": _minor_to_float(total_risk_minor, base_decimals),
        "sales_tax_escrow_total": _minor_to_float(total_sales_tax_minor, base_decimals),
        "income_tax_reserve_total": _minor_to_float(total_income_tax_minor, base_decimals),
        "tax_reserve_total": _minor_to_float(total_tax_reserve_minor, base_decimals),
        "urgent_reorder_reserve_total": _minor_to_float(total_urgent_reorder_minor, base_decimals),
        "safe_to_spend_total": _minor_to_float(total_safe_to_spend_minor, base_decimals),
        "eliminations_total": _minor_to_float(total_elim_minor, base_decimals),
        "minor_units": {
            "gmv": consolidated_gmv_minor,
            "fees": consolidated_fees_minor,
            "shipping": consolidated_shipping_minor,
            "net": consolidated_net_minor,
            "cogs": consolidated_cogs_minor,
            "true_profit": consolidated_profit_minor,
            "aov": consolidated_aov_minor,
            "money_at_risk": total_risk_minor,
            "sales_tax_escrow_total": total_sales_tax_minor,
            "income_tax_reserve_total": total_income_tax_minor,
            "tax_reserve_total": total_tax_reserve_minor,
            "urgent_reorder_reserve_total": total_urgent_reorder_minor,
            "safe_to_spend_total": total_safe_to_spend_minor,
            "eliminations_total": total_elim_minor,
        },
        "formatted": {
            "gmv": _format_minor(consolidated_gmv_minor, base_ccy),
            "fees": _format_minor(consolidated_fees_minor, base_ccy),
            "shipping": _format_minor(consolidated_shipping_minor, base_ccy),
            "net": _format_minor(consolidated_net_minor, base_ccy),
            "cogs": _format_minor(consolidated_cogs_minor, base_ccy),
            "true_profit": _format_minor(consolidated_profit_minor, base_ccy),
            "aov": _format_minor(consolidated_aov_minor, base_ccy),
            "money_at_risk": _format_minor(total_risk_minor, base_ccy),
            "tax_reserve_total": _format_minor(total_tax_reserve_minor, base_ccy),
            "safe_to_spend_total": _format_minor(total_safe_to_spend_minor, base_ccy),
            "eliminations_total": _format_minor(total_elim_minor, base_ccy),
        },
    }

    # ---- RFC-6962 Portfolio Merkle Roll-Up (sorted deterministically by shop name) ----
    leaf_dicts: list[dict[str, Any]] = []
    for rec in normalized_shop_records:
        vcp = _as_dict(rec.get("vcp"))
        leaf_dicts.append(
            {
                "shop": str(rec["shop"]),
                "currency": str(rec["local_currency"]),
                "close_digest": str(vcp.get("close_digest") or ""),
                "evidence_root": str(vcp.get("evidence_root") or ""),
                "inputs_root": str(vcp.get("inputs_root") or ""),
                "chain_hash": str(vcp.get("chain_hash") or ""),
                "true_profit_base_minor": int(rec["minor_units"]["true_profit"]),
            }
        )

    leaf_hashes = [hash_leaf(canonical_json(ld)) for ld in leaf_dicts]
    portfolio_root = merkle_root(leaf_hashes)

    portfolio_leaves: list[dict[str, Any]] = []
    for leaf_idx, (ld, lh) in enumerate(zip(leaf_dicts, leaf_hashes, strict=True)):
        portfolio_leaves.append(
            {
                "leaf_index": leaf_idx,
                "shop": ld["shop"],
                "currency": ld["currency"],
                "close_digest": ld["close_digest"],
                "evidence_root": ld["evidence_root"],
                "inputs_root": ld["inputs_root"],
                "chain_hash": ld["chain_hash"],
                "true_profit_base_minor": ld["true_profit_base_minor"],
                "leaf_hash": lh,
                "merkle_proof": merkle_proof(leaf_hashes, leaf_idx),
            }
        )

    # ---- Shop Rankings & Capital Allocation Tags (true_profit_base desc) ----
    ranked_records = sorted(
        normalized_shop_records,
        key=lambda rec: (
            -int(rec["minor_units"]["true_profit"]),
            -int(rec["minor_units"]["gmv"]),
            str(rec["shop"]),
        ),
    )

    shop_rankings: list[dict[str, Any]] = []
    for rank_idx, rec in enumerate(ranked_records, start=1):
        mu_r = _as_dict(rec["minor_units"])
        s_gmv_m = int(mu_r["gmv"])
        s_profit_m = int(mu_r["true_profit"])
        s_risk_m = int(mu_r["money_at_risk"])
        s_margin_pct = float(rec["margin_pct"])
        s_margin_bps = int(rec["margin_bps"])
        spread_bps = s_margin_bps - consolidated_margin_bps
        p_share = _share_pct(s_profit_m, consolidated_profit_minor)
        g_share = _share_pct(s_gmv_m, gross_gmv_minor)
        tag, reason = _classify_capital_allocation(
            true_profit_minor=s_profit_m,
            margin_pct=s_margin_pct,
            margin_spread_bps=spread_bps,
            money_at_risk_minor=s_risk_m,
        )
        shop_rankings.append(
            {
                "rank": rank_idx,
                "shop": str(rec["shop"]),
                "local_currency": str(rec["local_currency"]),
                "gmv_base": float(rec["gmv_base"]),
                "gmv_base_minor": s_gmv_m,
                "gmv_base_formatted": str(rec["formatted"]["gmv"]),
                "true_profit_base": float(rec["true_profit_base"]),
                "true_profit_base_minor": s_profit_m,
                "true_profit_base_formatted": str(rec["formatted"]["true_profit"]),
                "margin_pct": s_margin_pct,
                "margin_bps": s_margin_bps,
                "margin_spread_bps": spread_bps,
                "profit_share_pct": p_share,
                "gmv_share_pct": g_share,
                "money_at_risk_base": float(rec["money_at_risk_base"]),
                "money_at_risk_base_minor": s_risk_m,
                "money_at_risk_base_formatted": str(rec["formatted"]["money_at_risk"]),
                "tax_reserve_base": float(rec["tax_reserve_base"]),
                "safe_to_spend_base": float(rec["safe_to_spend_base"]),
                "orders": int(rec["orders"]),
                "capital_allocation_tag": tag,
                "capital_allocation_reason": reason,
                "fx_citation": str(rec["fx_citation"]),
            }
        )

    # ---- Cross-border currency exposure rollup ----
    ccy_buckets: dict[str, dict[str, Any]] = {}
    for rec in normalized_shop_records:
        ccy = str(rec["local_currency"])
        mu_r = _as_dict(rec["minor_units"])
        bucket = ccy_buckets.setdefault(
            ccy,
            {
                "currency": ccy,
                "is_base_currency": ccy == base_ccy,
                "shop_count": 0,
                "shops": [],
                "gmv_base_minor": 0,
                "true_profit_base_minor": 0,
                "rate_to_base": float(rec["fx_rate_to_base"]),
                "rate_to_base_str": str(rec["fx_rate_to_base_str"]),
                "citation": str(rec["fx_citation"]),
            },
        )
        bucket["shop_count"] = int(bucket["shop_count"]) + 1
        bucket["shops"].append(str(rec["shop"]))
        bucket["gmv_base_minor"] = int(bucket["gmv_base_minor"]) + int(mu_r["gmv"])
        bucket["true_profit_base_minor"] = int(bucket["true_profit_base_minor"]) + int(
            mu_r["true_profit"]
        )

    by_currency: list[dict[str, Any]] = []
    for ccy, b in ccy_buckets.items():
        g_m = int(b["gmv_base_minor"])
        p_m = int(b["true_profit_base_minor"])
        by_currency.append(
            {
                "currency": ccy,
                "is_base_currency": bool(b["is_base_currency"]),
                "shop_count": int(b["shop_count"]),
                "shops": list(b["shops"]),
                "rate_to_base": float(b["rate_to_base"]),
                "rate_to_base_str": str(b["rate_to_base_str"]),
                "citation": str(b["citation"]),
                "gmv_base": _minor_to_float(g_m, base_decimals),
                "gmv_base_minor": g_m,
                "gmv_base_formatted": _format_minor(g_m, base_ccy),
                "true_profit_base": _minor_to_float(p_m, base_decimals),
                "true_profit_base_minor": p_m,
                "true_profit_base_formatted": _format_minor(p_m, base_ccy),
                "gmv_share_pct": _share_pct(g_m, gross_gmv_minor),
                "profit_share_pct": _share_pct(p_m, consolidated_profit_minor),
            }
        )
    by_currency.sort(key=lambda item: (-abs(int(item["true_profit_base_minor"])), str(item["currency"])))

    currencies_present = sorted(ccy_buckets.keys())
    non_base_currencies = [c for c in currencies_present if c != base_ccy]
    currency_exposure: dict[str, Any] = {
        "base_currency": base_ccy,
        "has_fx_exposure": bool(non_base_currencies),
        "non_base_currencies": non_base_currencies,
        "by_currency": by_currency,
    }

    # Deterministic report date derived from child closes (no wall-clock drift)
    report_date = max(parsed_dates).isoformat() if parsed_dates else DEFAULT_RATES_SNAPSHOT_DATE

    # ---- Optional Consolidated Balanced Double-Entry Ledger ----
    consolidated_ledger: dict[str, Any] | None = None
    if include_ledger:
        synthetic_close: dict[str, Any] = {
            "shop": clean_portfolio_name,
            "date": report_date,
            "kpis": {
                "gmv": _minor_to_decimal(consolidated_gmv_minor, base_decimals),
                "fees": _minor_to_decimal(consolidated_fees_minor, base_decimals),
                "shipping": _minor_to_decimal(consolidated_shipping_minor, base_decimals),
                "cogs": _minor_to_decimal(consolidated_cogs_minor, base_decimals),
                "true_profit": _minor_to_decimal(consolidated_profit_minor, base_decimals),
            },
            "proof": {
                "evidence_root": portfolio_root,
                "close_digest": portfolio_root,
            },
        }
        synthetic_tax: dict[str, Any] | None = (
            {
                "sales_tax_escrow_usd": _minor_to_decimal(total_sales_tax_minor, base_decimals),
                "income_tax_reserve_usd": _minor_to_decimal(total_income_tax_minor, base_decimals),
            }
            if (total_sales_tax_minor > 0 or total_income_tax_minor > 0)
            else None
        )
        journal = build_double_entry_journal(
            synthetic_close,
            tax_reserve=synthetic_tax,
            shop=clean_portfolio_name,
            date_str=report_date,
            include_tax_entries=True,
            currency=base_ccy,
        )
        vcp_anchor = dict(_as_dict(journal.get("vcp_anchor")))
        vcp_anchor["evidence_root"] = portfolio_root
        vcp_anchor["close_digest"] = portfolio_root
        vcp_anchor["portfolio_merkle_root"] = portfolio_root
        journal["vcp_anchor"] = vcp_anchor

        consolidated_ledger = {
            **journal,
            "portfolio_merkle_root": portfolio_root,
            "qbo_csv": journal_to_qbo_csv(journal),
            "xero_csv": journal_to_xero_csv(journal),
            "beancount": journal_to_beancount(journal),
        }

    elim_summary = (
        f" | Eliminations: {_format_minor(total_elim_minor, base_ccy)} ({len(processed_eliminations)})"
        if processed_eliminations
        else ""
    )
    headline = (
        f"{clean_portfolio_name} ({base_ccy}): {len(normalized_shop_records)} shop(s) | "
        f"True Profit {consolidated_kpis['formatted']['true_profit']} "
        f"({consolidated_margin_pct:.2f}%) on GMV {consolidated_kpis['formatted']['gmv']}"
        f"{elim_summary} | Merkle {portfolio_root[:12]}"
    )

    return {
        "schema_version": PORTFOLIO_SCHEMA_VERSION,
        "portfolio_name": clean_portfolio_name,
        "date": report_date,
        "headline": headline,
        "base_currency": base_ccy,
        "base_symbol": base_symbol,
        "base_decimals": base_decimals,
        "shop_count": len(normalized_shop_records),
        "currencies_present": currencies_present,
        "rates_used": rates_used,
        "gross_kpis": gross_kpis,
        "consolidated_kpis": consolidated_kpis,
        "intercompany_eliminations": {
            "count": len(processed_eliminations),
            "total_amount_base": _minor_to_float(total_elim_minor, base_decimals),
            "total_amount_base_minor": total_elim_minor,
            "total_amount_base_formatted": _format_minor(total_elim_minor, base_ccy),
            "net_profit_impact_minor": 0,
            "items": processed_eliminations,
        },
        "shops": normalized_shop_records,
        "shop_rankings": shop_rankings,
        "currency_exposure": currency_exposure,
        "portfolio_merkle_root": portfolio_root,
        "portfolio_leaves": portfolio_leaves,
        "consolidated_ledger": consolidated_ledger,
        "citations": citations,
        "identity_verified": identity_verified,
        "identity_residual_minor": identity_residual_minor,
        "deterministic": True,
        "llm_arithmetic": False,
        "free": True,
        "offline": True,
    }


def verify_portfolio_rollup(report: dict[str, Any]) -> dict[str, Any]:
    """Independently verify a consolidated portfolio report's Merkle tree, P&L identity, and ledger.

    Checks:
      1. `portfolio_leaves` deterministic shop-name ordering and schema.
      2. Recomputed RFC-6962 leaf hashes match every stored `leaf_hash`.
      3. Recomputed RFC-6962 `portfolio_merkle_root` matches stored `portfolio_merkle_root`.
      4. Every child shop's `merkle_proof` inclusion path verifies against `portfolio_merkle_root`.
      5. Consolidated minor-unit P&L identity (`gmv - fees - shipping - cogs == true_profit`)
         and parity with the sum of Merkle-committed shop leaf profits + elimination invariance.
      6. If `consolidated_ledger` is present: independent debit/credit balance check and
         anchor match against `portfolio_merkle_root`.
    """
    checks: list[dict[str, Any]] = []
    failed: list[str] = []

    def _add(name: str, ok: bool, detail: str) -> None:
        checks.append({"name": name, "ok": bool(ok), "detail": detail})
        if not ok:
            failed.append(name)

    if not isinstance(report, dict):
        _add("report_type", False, f"expected dict, got {type(report).__name__}")
        return {
            "verified": False,
            "schema_version": PORTFOLIO_SCHEMA_VERSION,
            "checks": checks,
            "failed_checks": failed,
            "portfolio_merkle_root": "",
            "recomputed_merkle_root": "",
            "leaf_count": 0,
            "summary": "TAMPERED / FAILED (report must be a dict)",
        }

    claimed_root = str(report.get("portfolio_merkle_root") or "").strip()
    raw_leaves = report.get("portfolio_leaves")

    if not isinstance(raw_leaves, list):
        _add("portfolio_leaves_structure", False, "portfolio_leaves must be a list")
        recomputed_root = ""
        leaf_count = 0
        leaf_profit_sum = 0
    else:
        leaf_count = len(raw_leaves)
        # 1. Deterministic ordering check
        shop_names: list[str] = []
        structure_errors: list[str] = []
        recomputed_leaf_hashes: list[str] = []
        leaf_hash_mismatches: list[str] = []
        proof_failures: list[str] = []
        leaf_profit_sum = 0

        for idx, item in enumerate(raw_leaves):
            if not isinstance(item, dict):
                structure_errors.append(f"leaf[{idx}]:not_dict")
                continue
            missing = [k for k in _LEAF_FIELDS if k not in item]
            if missing:
                structure_errors.append(f"leaf[{idx}]:missing({','.join(missing)})")
                continue
            if not _is_strict_int(item.get("true_profit_base_minor")):
                structure_errors.append(f"leaf[{idx}]:non_int_profit")
                continue
            if "leaf_index" in item and (
                not _is_strict_int(item.get("leaf_index")) or int(item["leaf_index"]) != idx
            ):
                structure_errors.append(f"leaf[{idx}]:bad_leaf_index")

            shop_name = str(item["shop"])
            shop_names.append(shop_name)
            leaf_profit_sum += int(item["true_profit_base_minor"])

            leaf_dict = _canonical_leaf_dict(item)
            computed_lh = hash_leaf(canonical_json(leaf_dict))
            recomputed_leaf_hashes.append(computed_lh)

            stored_lh = str(item.get("leaf_hash") or "").strip()
            if computed_lh != stored_lh:
                leaf_hash_mismatches.append(f"{shop_name}(idx={idx})")

            path = item.get("merkle_proof")
            if not isinstance(path, list) or not all(isinstance(step, dict) for step in path):
                proof_failures.append(f"{shop_name}:invalid_proof_type")
            elif not verify_merkle_proof(computed_lh, path, claimed_root):
                proof_failures.append(f"{shop_name}:inclusion_failed")

        _add(
            "portfolio_leaves_structure",
            not structure_errors,
            f"validated {leaf_count} leaf record(s)"
            if not structure_errors
            else f"errors: {', '.join(structure_errors[:5])}",
        )

        ordered_ok = shop_names == sorted(shop_names)
        _add(
            "portfolio_leaves_order",
            ordered_ok,
            f"{len(shop_names)} leaf(s) sorted deterministically by shop"
            if ordered_ok
            else "portfolio_leaves are not sorted deterministically by shop name",
        )

        _add(
            "leaf_hashes_integrity",
            not structure_errors and not leaf_hash_mismatches,
            f"all {len(recomputed_leaf_hashes)} RFC-6962 leaf hashes match"
            if (not structure_errors and not leaf_hash_mismatches)
            else f"mismatched leaves: {', '.join(leaf_hash_mismatches[:5]) or 'structure error'}",
        )

        recomputed_root = merkle_root(recomputed_leaf_hashes) if not structure_errors else ""
        root_ok = bool(claimed_root) and bool(recomputed_root) and recomputed_root == claimed_root
        _add(
            "portfolio_merkle_root",
            root_ok,
            f"computed={recomputed_root[:16]} expected={claimed_root[:16]}",
        )

        _add(
            "leaf_merkle_inclusion_proofs",
            not structure_errors and not proof_failures and root_ok,
            f"verified {len(recomputed_leaf_hashes)}/{leaf_count} Merkle inclusion proof(s)"
            if (not structure_errors and not proof_failures and root_ok)
            else f"failed proofs: {', '.join(proof_failures[:5]) or 'root mismatch'}",
        )

    # 2. Consolidated minor-unit P&L identity check
    kpis = report.get("consolidated_kpis")
    mu = _as_dict(_as_dict(kpis).get("minor_units"))
    required_mu = ("gmv", "fees", "shipping", "cogs", "true_profit")
    mu_types_ok = isinstance(kpis, dict) and all(_is_strict_int(mu.get(k)) for k in required_mu)
    if mu_types_ok:
        gmv_m = int(mu["gmv"])
        fees_m = int(mu["fees"])
        ship_m = int(mu["shipping"])
        cogs_m = int(mu["cogs"])
        profit_m = int(mu["true_profit"])
        expected_profit = gmv_m - fees_m - ship_m - cogs_m
        net_ok = ("net" not in mu) or (
            _is_strict_int(mu["net"]) and int(mu["net"]) == (gmv_m - fees_m - ship_m)
        )
        pnl_ok = (
            profit_m == expected_profit
            and net_ok
            and bool(report.get("identity_verified")) is True
        )
        _add(
            "consolidated_pnl_identity",
            pnl_ok,
            f"gmv({gmv_m}) - fees({fees_m}) - ship({ship_m}) - cogs({cogs_m}) = {expected_profit} (stored={profit_m})",
        )

        # Sum of Merkle-committed leaf profits must equal consolidated true profit
        if isinstance(raw_leaves, list):
            parity_ok = leaf_profit_sum == profit_m
            _add(
                "leaf_profit_sum_parity",
                parity_ok,
                f"sum_leaves={leaf_profit_sum} consolidated_true_profit={profit_m}",
            )

        # Elimination invariance check when gross_kpis + eliminations present
        gross_kpis = report.get("gross_kpis")
        elim_block = report.get("intercompany_eliminations")
        if isinstance(gross_kpis, dict) and isinstance(elim_block, dict):
            g_mu = _as_dict(gross_kpis.get("minor_units"))
            elim_items = elim_block.get("items")
            if (
                all(_is_strict_int(g_mu.get(k)) for k in required_mu)
                and isinstance(elim_items, list)
                and all(isinstance(it, dict) and _is_strict_int(it.get("amount_base_minor")) for it in elim_items)
                and _is_strict_int(elim_block.get("total_amount_base_minor"))
            ):
                recomputed_elim = sum(int(it["amount_base_minor"]) for it in elim_items)
                stored_elim = int(elim_block["total_amount_base_minor"])
                elim_ok = (
                    recomputed_elim == stored_elim
                    and int(g_mu["gmv"]) - recomputed_elim == gmv_m
                    and int(g_mu["cogs"]) - recomputed_elim == cogs_m
                    and int(g_mu["true_profit"]) == profit_m
                )
                _add(
                    "intercompany_elimination_invariance",
                    elim_ok,
                    f"eliminations={recomputed_elim} net_profit_impact=0"
                    if elim_ok
                    else f"elimination mismatch recomputed={recomputed_elim} stored={stored_elim}",
                )
    else:
        _add(
            "consolidated_pnl_identity",
            False,
            "missing or non-integer consolidated_kpis.minor_units fields",
        )

    # 3. Consolidated double-entry ledger balance check (if present)
    ledger = report.get("consolidated_ledger")
    if ledger is not None:
        if not isinstance(ledger, dict):
            _add("consolidated_ledger_balance", False, "consolidated_ledger must be a dict")
        else:
            entries = ledger.get("entries")
            if not isinstance(entries, list):
                _add("consolidated_ledger_balance", False, "consolidated_ledger.entries must be a list")
            else:
                bad_entries = [
                    i
                    for i, e in enumerate(entries)
                    if not isinstance(e, dict)
                    or not _is_strict_int(e.get("debit_cents"))
                    or not _is_strict_int(e.get("credit_cents"))
                    or int(e["debit_cents"]) < 0
                    or int(e["credit_cents"]) < 0
                ]
                if bad_entries:
                    _add(
                        "consolidated_ledger_balance",
                        False,
                        f"invalid debit/credit cents at entry indices {bad_entries[:5]}",
                    )
                else:
                    recomputed_debits = sum(int(e["debit_cents"]) for e in entries)
                    recomputed_credits = sum(int(e["credit_cents"]) for e in entries)
                    stored_debits = ledger.get("total_debits_cents")
                    stored_credits = ledger.get("total_credits_cents")
                    balanced_flag = ledger.get("balanced") is True
                    ledger_ok = (
                        balanced_flag
                        and _is_strict_int(stored_debits)
                        and _is_strict_int(stored_credits)
                        and recomputed_debits == recomputed_credits
                        and recomputed_debits == int(stored_debits)
                        and recomputed_credits == int(stored_credits)
                    )
                    _add(
                        "consolidated_ledger_balance",
                        ledger_ok,
                        f"debits={recomputed_debits} credits={recomputed_credits} entries={len(entries)}",
                    )

            anchor = _as_dict(ledger.get("vcp_anchor"))
            anchor_root = str(anchor.get("evidence_root") or "").strip()
            anchor_pmr = str(anchor.get("portfolio_merkle_root") or anchor_root).strip()
            anchor_ok = bool(claimed_root) and anchor_root == claimed_root and anchor_pmr == claimed_root
            _add(
                "consolidated_ledger_merkle_anchor",
                anchor_ok,
                f"anchor={anchor_root[:16]} portfolio_root={claimed_root[:16]}",
            )

    verified = all(bool(c["ok"]) for c in checks)
    passed_n = sum(1 for c in checks if c["ok"])
    summary = (
        f"VERIFIED ({passed_n}/{len(checks)} checks passed · leaves={leaf_count} · root {claimed_root[:12]})"
        if verified
        else f"TAMPERED / FAILED ({len(failed)} failed: {', '.join(failed)})"
    )
    return {
        "verified": verified,
        "schema_version": str(report.get("schema_version") or PORTFOLIO_SCHEMA_VERSION),
        "checks": checks,
        "failed_checks": failed,
        "portfolio_merkle_root": claimed_root,
        "recomputed_merkle_root": recomputed_root,
        "leaf_count": leaf_count,
        "summary": summary,
    }


def _build_demo_shop_entry(
    *,
    rng: random.Random,
    shop_name: str,
    currency: str,
    locale: str,
    date_str: str,
    gmv_cents: int,
    fee_bps: int,
    ship_bps: int,
    cogs_bps: int,
    orders: int,
    risk_cents: int,
    reorder_cents: int,
    sales_tax_rate_pct: float,
    income_tax_rate_pct: float,
    products: list[tuple[str, str, int]],
) -> dict[str, Any]:
    """Construct a deterministic, VCP-sealed synthetic daily close + tax reserve for demo use."""
    fees_cents = int((Decimal(gmv_cents) * Decimal(fee_bps) / _TEN_THOUSAND).quantize(Decimal(1), rounding=ROUND_HALF_UP))
    shipping_cents = int((Decimal(gmv_cents) * Decimal(ship_bps) / _TEN_THOUSAND).quantize(Decimal(1), rounding=ROUND_HALF_UP))
    cogs_cents = int((Decimal(gmv_cents) * Decimal(cogs_bps) / _TEN_THOUSAND).quantize(Decimal(1), rounding=ROUND_HALF_UP))
    net_cents = gmv_cents - fees_cents - shipping_cents
    profit_cents = net_cents - cogs_cents
    margin_pct, _ = _margin_metrics(gmv_cents, profit_cents)
    aov_cents = _decimal_to_minor(_minor_to_decimal(gmv_cents, 2) / Decimal(max(1, orders)), 2)

    # Split totals deterministically across 3 SKUs so SKU rows sum to exact shop KPIs.
    weight_total = sum(w for _, _, w in products)
    sku_pnl: list[dict[str, Any]] = []
    rem_gmv, rem_fees, rem_ship, rem_cogs, rem_orders = (
        gmv_cents,
        fees_cents,
        shipping_cents,
        cogs_cents,
        orders,
    )
    for idx, (prod_name, sku_norm, weight) in enumerate(products):
        if idx == len(products) - 1:
            sg, sf, ss, sc, su = rem_gmv, rem_fees, rem_ship, rem_cogs, max(1, rem_orders)
        else:
            frac = Decimal(weight) / Decimal(weight_total)
            sg = int((Decimal(gmv_cents) * frac).quantize(Decimal(1), rounding=ROUND_HALF_UP))
            sf = int((Decimal(fees_cents) * frac).quantize(Decimal(1), rounding=ROUND_HALF_UP))
            ss = int((Decimal(shipping_cents) * frac).quantize(Decimal(1), rounding=ROUND_HALF_UP))
            sc = int((Decimal(cogs_cents) * frac).quantize(Decimal(1), rounding=ROUND_HALF_UP))
            su = max(1, int((Decimal(orders) * frac).quantize(Decimal(1), rounding=ROUND_HALF_UP)))
            rem_gmv -= sg
            rem_fees -= sf
            rem_ship -= ss
            rem_cogs -= sc
            rem_orders -= su

        sp = sg - sf - ss - sc
        sm_pct, _ = _margin_metrics(sg, sp)
        quadrant = "STAR" if sm_pct >= 28.0 else ("WORKHORSE" if sm_pct >= 18.0 else "WATCH")
        sku_pnl.append(
            {
                "product": prod_name,
                "sku_norm": sku_norm,
                "units_sold": su,
                "gmv": _minor_to_float(sg, 2),
                "fees": _minor_to_float(sf, 2),
                "shipping": _minor_to_float(ss, 2),
                "cogs": _minor_to_float(sc, 2),
                "true_profit": _minor_to_float(sp, 2),
                "margin_pct": sm_pct,
                "quadrant": quadrant,
                "citation": f"[orders_{sku_norm}.csv:{idx + 2}]",
            }
        )

    # Touch rng once per shop for deterministic order/ticket metadata without altering core profile
    ticket_id = rng.randint(1000, 9999)
    sym = _currency_symbol(currency)
    profit_str = _format_minor(profit_cents, currency)
    gmv_str = _format_minor(gmv_cents, currency)

    close: dict[str, Any] = {
        "shop": shop_name,
        "date": date_str,
        "locale": locale,
        "headline": f"{shop_name} ({currency}): True Profit {profit_str} ({margin_pct:.2f}%) on GMV {gmv_str}",
        "kpis": {
            "gmv": _minor_to_float(gmv_cents, 2),
            "fees": _minor_to_float(fees_cents, 2),
            "shipping": _minor_to_float(shipping_cents, 2),
            "net": _minor_to_float(net_cents, 2),
            "cogs": _minor_to_float(cogs_cents, 2),
            "true_profit": _minor_to_float(profit_cents, 2),
            "margin_pct": margin_pct,
            "orders": orders,
            "aov": _minor_to_float(aov_cents, 2),
            "money_at_risk_usd": _minor_to_float(risk_cents, 2),
        },
        "sku_pnl": sku_pnl,
        "do_today": [
            f"Review top SKU velocity for {shop_name} ({sku_pnl[0]['product']}) [orders.csv:2]",
            f"Audit fee schedule & carrier surcharges for {shop_name} [fees.csv:3]",
        ],
        "reorder_sheet": [
            {
                "product": sku_pnl[0]["product"],
                "on_hand": 18,
                "sold_7d": max(10, sku_pnl[0]["units_sold"] // 2),
                "days_left": 5,
                "reorder_qty": 40,
                "urgency": "THIS WEEK",
                "citation": "[inventory.csv:2]",
            }
        ],
        "reorder_plan": {
            "lines": [
                {
                    "product": sku_pnl[0]["product"],
                    "urgency": "THIS WEEK",
                    "allocated_cost_usd": _minor_to_float(reorder_cents, 2),
                    "citation": "[inventory.csv:2]",
                }
            ]
        },
        "reply_queue": [
            {
                "channel": "email",
                "priority": "MEDIUM",
                "customer": f"Order #{ticket_id}",
                "citation": "[inbox.csv:2]",
            }
        ],
        "money_leaks": [
            {
                "leak": "Carrier dimensional surcharge",
                "amount_usd": _minor_to_float(risk_cents, 2),
                "note": f"Review {sym}{_minor_to_decimal(risk_cents, 2):,.2f} open disputes/surcharges",
                "evidence": "[payouts.csv:4]",
            }
        ],
        "listing_fixes": [],
        "po_draft": f"PO-DRAFT: Order 40x {sku_pnl[0]['product']} for {shop_name}",
    }

    proof = build_close_proof(close, chain_prev=GENESIS_CHAIN)
    # Attach compact summary without breaking close_digest (close_accounting_payload excludes 'proof').
    close["proof"] = proof_summary(proof)

    ref_date = _parse_iso_date(date_str) or date(2026, 10, 10)
    tax_reserve = compute_tax_cash_reserve(
        close,
        sales_tax_rate_pct=sales_tax_rate_pct,
        income_tax_rate_pct=income_tax_rate_pct,
        today=ref_date,
    )

    return {
        "shop": shop_name,
        "currency": currency,
        "close": close,
        "proof": proof,
        "tax_reserve": tax_reserve,
    }


def make_demo_portfolio(seed: int = 42) -> list[dict[str, Any]]:
    """Build 3 realistic cross-border demo shops (`USD`, `EUR`, `GBP`) with VCP proofs and tax reserves.

    Deterministic for any given `seed`, offline, $0, zero filesystem I/O.
    """
    rng = random.Random(seed)

    # Seeded realistic ranges preserving clear multi-brand profile diversity:
    # 1. Northstar Goods US (USD) — flagship high-margin winner (~38-41% margin, low risk)
    us_gmv = rng.randint(1850000, 2350000)  # $18,500 - $23,500
    us_fee_bps = rng.randint(820, 960)
    us_ship_bps = rng.randint(680, 820)
    us_cogs_bps = rng.randint(4300, 4650)
    us_orders = rng.randint(240, 340)
    us_risk = rng.randint(18000, 32000)
    us_reorder = rng.randint(45000, 75000)

    # 2. Atelier Berlin EU (EUR) — steady core performer (~25-29% margin, moderate risk)
    eu_gmv = rng.randint(1280000, 1620000)  # €12,800 - €16,200
    eu_fee_bps = rng.randint(1050, 1220)
    eu_ship_bps = rng.randint(920, 1080)
    eu_cogs_bps = rng.randint(5000, 5350)
    eu_orders = rng.randint(160, 240)
    eu_risk = rng.randint(21000, 36000)
    eu_reorder = rng.randint(35000, 60000)

    # 3. Thames Studio UK (GBP) — margin watch (~15-18% margin, higher shipping/fees)
    uk_gmv = rng.randint(840000, 1120000)  # £8,400 - £11,200
    uk_fee_bps = rng.randint(1320, 1480)
    uk_ship_bps = rng.randint(1250, 1420)
    uk_cogs_bps = rng.randint(5550, 5850)
    uk_orders = rng.randint(115, 175)
    uk_risk = rng.randint(28000, 42000)
    uk_reorder = rng.randint(24000, 42000)

    return [
        _build_demo_shop_entry(
            rng=rng,
            shop_name="Northstar Goods US",
            currency="USD",
            locale="en",
            date_str=_DEMO_DATE,
            gmv_cents=us_gmv,
            fee_bps=us_fee_bps,
            ship_bps=us_ship_bps,
            cogs_bps=us_cogs_bps,
            orders=us_orders,
            risk_cents=us_risk,
            reorder_cents=us_reorder,
            sales_tax_rate_pct=8.25,
            income_tax_rate_pct=25.0,
            products=[
                ("Insulated Trail Tumbler 32oz", "trail_tumbler_32", 48),
                ("Merino Everyday Crew Socks", "merino_crew_socks", 32),
                ("Waxed Canvas Daypack", "waxed_canvas_pack", 20),
            ],
        ),
        _build_demo_shop_entry(
            rng=rng,
            shop_name="Atelier Berlin EU",
            currency="EUR",
            locale="de",
            date_str=_DEMO_DATE,
            gmv_cents=eu_gmv,
            fee_bps=eu_fee_bps,
            ship_bps=eu_ship_bps,
            cogs_bps=eu_cogs_bps,
            orders=eu_orders,
            risk_cents=eu_risk,
            reorder_cents=eu_reorder,
            sales_tax_rate_pct=7.5,
            income_tax_rate_pct=24.0,
            products=[
                ("Stoneware Pour-Over Carafe", "stoneware_carafe", 45),
                ("Linen Table Runner Set", "linen_runner_set", 35),
                ("Brushed Brass Desk Lamp", "brass_desk_lamp", 20),
            ],
        ),
        _build_demo_shop_entry(
            rng=rng,
            shop_name="Thames Studio UK",
            currency="GBP",
            locale="en",
            date_str=_DEMO_DATE,
            gmv_cents=uk_gmv,
            fee_bps=uk_fee_bps,
            ship_bps=uk_ship_bps,
            cogs_bps=uk_cogs_bps,
            orders=uk_orders,
            risk_cents=uk_risk,
            reorder_cents=uk_reorder,
            sales_tax_rate_pct=6.5,
            income_tax_rate_pct=22.0,
            products=[
                ("Heritage Wool Throw Blanket", "wool_throw_blanket", 50),
                ("Botanical Soy Candle Trio", "soy_candle_trio", 30),
                ("Hand-Glazed Tea Caddy", "glazed_tea_caddy", 20),
            ],
        ),
    ]


def render_portfolio_terminal(report: dict[str, Any]) -> str:
    """Render a crisp, ANSI-free terminal summary of a consolidated portfolio report."""
    name = str(report.get("portfolio_name") or "Consolidated Portfolio")
    date_str = str(report.get("date") or "n/a")
    base_ccy = str(report.get("base_currency") or "USD")
    shop_count = int(report.get("shop_count", 0) or 0)
    ccys = ", ".join(str(c) for c in (report.get("currencies_present") or [])) or "none"
    headline = str(report.get("headline") or "")

    kpis = _as_dict(report.get("consolidated_kpis"))
    formatted = _as_dict(kpis.get("formatted"))
    gross_fmt = _as_dict(_as_dict(report.get("gross_kpis")).get("formatted"))
    elim_block = _as_dict(report.get("intercompany_eliminations"))
    elim_items = list(elim_block.get("items") or [])
    rankings = list(report.get("shop_rankings") or [])
    exposure = _as_dict(report.get("currency_exposure"))
    by_ccy = list(exposure.get("by_currency") or [])
    leaves = list(report.get("portfolio_leaves") or [])
    ledger = report.get("consolidated_ledger")
    root = str(report.get("portfolio_merkle_root") or "")
    identity_tag = "VERIFIED" if bool(report.get("identity_verified")) else "MISMATCH"

    bar = "=" * 86
    sep = "-" * 86
    lines: list[str] = [
        bar,
        f"OMNI-ONE MULTI-SHOP PORTFOLIO CONSOLIDATION | {name} ({date_str})",
        headline,
        f"Base Currency: {base_ccy} | Shops: {shop_count} | Currencies: {ccys} | Identity: {identity_tag}",
        bar,
        "",
        f"CONSOLIDATED P&L & CASH RESERVE ({base_ccy})",
        sep,
    ]

    if elim_items:
        lines.append(
            f"  {'Metric':<24} {'Gross':>16} {'Eliminations':>16} {'Consolidated':>16}"
        )
        lines.append(sep)
        elim_fmt = str(elim_block.get("total_amount_base_formatted") or "")
        lines.extend(
            [
                f"  {'GMV':<24} {str(gross_fmt.get('gmv') or ''):>16} {'-' + elim_fmt:>16} {str(formatted.get('gmv') or ''):>16}",
                f"  {'Platform Fees':<24} {str(gross_fmt.get('fees') or ''):>16} {'—':>16} {str(formatted.get('fees') or ''):>16}",
                f"  {'Outbound Shipping':<24} {str(gross_fmt.get('shipping') or ''):>16} {'—':>16} {str(formatted.get('shipping') or ''):>16}",
                f"  {'COGS':<24} {str(gross_fmt.get('cogs') or ''):>16} {'-' + elim_fmt:>16} {str(formatted.get('cogs') or ''):>16}",
                sep,
                f"  {'True Profit':<24} {str(gross_fmt.get('true_profit') or ''):>16} {'0 (invariant)':>16} {str(formatted.get('true_profit') or ''):>16}",
                sep,
                f"  {'Money at Risk':<24} {'':>16} {'':>16} {str(formatted.get('money_at_risk') or ''):>16}",
                f"  {'Tax Reserve Total':<24} {'':>16} {'':>16} {str(formatted.get('tax_reserve_total') or ''):>16}",
                f"  {'Safe-to-Spend Total':<24} {'':>16} {'':>16} {str(formatted.get('safe_to_spend_total') or ''):>16}",
            ]
        )
    else:
        lines.extend(
            [
                f"  {'GMV':<28} {str(formatted.get('gmv') or ''):>18}",
                f"  {'Platform & Payment Fees':<28} {str(formatted.get('fees') or ''):>18}",
                f"  {'Outbound Shipping':<28} {str(formatted.get('shipping') or ''):>18}",
                f"  {'Net Marketplace Clearing':<28} {str(formatted.get('net') or ''):>18}",
                f"  {'Cost of Goods Sold (COGS)':<28} {str(formatted.get('cogs') or ''):>18}",
                sep,
                (
                    f"  {'True Profit':<28} {str(formatted.get('true_profit') or ''):>18}  "
                    f"Margin: {float(kpis.get('margin_pct', 0.0) or 0.0):.2f}% | Orders: {int(kpis.get('orders', 0) or 0)}"
                ),
                f"  {'Money at Risk':<28} {str(formatted.get('money_at_risk') or ''):>18}",
                f"  {'Tax Reserve Total':<28} {str(formatted.get('tax_reserve_total') or ''):>18}",
                f"  {'Safe-to-Spend Total':<28} {str(formatted.get('safe_to_spend_total') or ''):>18}",
            ]
        )

    if elim_items:
        lines.extend(["", "INTERCOMPANY ELIMINATIONS (NET PROFIT IMPACT = 0)", sep])
        for item in elim_items:
            lines.append(
                f"  - {item.get('from_shop', '?')} -> {item.get('to_shop', '?')}: "
                f"{item.get('amount_base_formatted', '')} ({item.get('currency', '')} {item.get('original_amount', 0)}) "
                f"{item.get('citation', '')} | {item.get('memo', '')}"
            )

    lines.extend(["", f"SHOP RANKINGS & CAPITAL ALLOCATION ({base_ccy})", sep])
    if rankings:
        lines.append(
            f"  {'#':<3} {'Shop':<22} {'CCY':<4} {'GMV':>12} {'Profit':>12} {'Margin':>8} {'Spread':>10} {'Share':>7}  Tag"
        )
        lines.append(sep)
        for row in rankings:
            lines.append(
                f"  {int(row.get('rank', 0)):<3} "
                f"{str(row.get('shop') or '')[:22]:<22} "
                f"{str(row.get('local_currency') or ''):<4} "
                f"{str(row.get('gmv_base_formatted') or ''):>12} "
                f"{str(row.get('true_profit_base_formatted') or ''):>12} "
                f"{float(row.get('margin_pct', 0.0) or 0.0):>7.2f}% "
                f"{_fmt_signed_bps(int(row.get('margin_spread_bps', 0) or 0)):>10} "
                f"{float(row.get('profit_share_pct', 0.0) or 0.0):>6.1f}%  "
                f"{str(row.get('capital_allocation_tag') or '')}"
            )
    else:
        lines.append("  No shops in portfolio.")

    if by_ccy:
        lines.extend(["", "CURRENCY EXPOSURE", sep])
        for item in by_ccy:
            lines.append(
                f"  - {str(item.get('currency') or ''):<4} "
                f"({int(item.get('shop_count', 0))} shop(s)) | "
                f"GMV: {str(item.get('gmv_base_formatted') or ''):>13} | "
                f"Profit: {str(item.get('true_profit_base_formatted') or ''):>13} "
                f"({float(item.get('profit_share_pct', 0.0) or 0.0):>5.1f}%)  {item.get('citation', '')}"
            )

    if isinstance(ledger, dict):
        bal_str = "BALANCED" if bool(ledger.get("balanced")) else "UNBALANCED"
        lines.extend(
            [
                "",
                "CONSOLIDATED DOUBLE-ENTRY LEDGER",
                sep,
                (
                    f"  Journal ID: {ledger.get('journal_id', '')} | Status: {bal_str} | "
                    f"Entries: {int(ledger.get('entry_count', 0) or 0)} | "
                    f"Debits={int(ledger.get('total_debits_cents', 0) or 0)}c == "
                    f"Credits={int(ledger.get('total_credits_cents', 0) or 0)}c"
                ),
                "  Exports: QBO CSV, Xero CSV, Beancount (anchored to portfolio_merkle_root)",
            ]
        )

    lines.extend(
        [
            "",
            "RFC-6962 PORTFOLIO MERKLE ROLL-UP",
            sep,
            f"  Portfolio Merkle Root: {root}",
            f"  Committed Leaves: {len(leaves)} (sorted deterministically by shop name)",
        ]
    )
    for leaf in leaves:
        proof_len = len(leaf.get("merkle_proof") or [])
        lines.append(
            f"  - [{int(leaf.get('leaf_index', 0))}] {str(leaf.get('shop') or ''):<24} "
            f"leaf={str(leaf.get('leaf_hash') or '')[:16]} "
            f"profit_minor={int(leaf.get('true_profit_base_minor', 0))} "
            f"proof_steps={proof_len}"
        )

    lines.extend(
        [
            "",
            sep,
            f"  Schema: {report.get('schema_version', PORTFOLIO_SCHEMA_VERSION)} | "
            f"Identity Verified: {bool(report.get('identity_verified'))} | Deterministic: True",
            bar,
        ]
    )
    return "\n".join(lines) + "\n"


def render_portfolio_markdown(report: dict[str, Any]) -> str:
    """Render a clean GitHub-Flavored Markdown portfolio consolidation report."""
    name = str(report.get("portfolio_name") or "Consolidated Portfolio")
    date_str = str(report.get("date") or "n/a")
    base_ccy = str(report.get("base_currency") or "USD")
    shop_count = int(report.get("shop_count", 0) or 0)
    ccys = ", ".join(f"`{c}`" for c in (report.get("currencies_present") or [])) or "`none`"
    headline = str(report.get("headline") or "")
    root = str(report.get("portfolio_merkle_root") or "")

    kpis = _as_dict(report.get("consolidated_kpis"))
    formatted = _as_dict(kpis.get("formatted"))
    gross_fmt = _as_dict(_as_dict(report.get("gross_kpis")).get("formatted"))
    elim_block = _as_dict(report.get("intercompany_eliminations"))
    elim_items = list(elim_block.get("items") or [])
    rankings = list(report.get("shop_rankings") or [])
    exposure = _as_dict(report.get("currency_exposure"))
    by_ccy = list(exposure.get("by_currency") or [])
    leaves = list(report.get("portfolio_leaves") or [])
    ledger = report.get("consolidated_ledger")
    cites = list(report.get("citations") or [])

    identity_badge = (
        "Verified (0 minor-unit drift)" if bool(report.get("identity_verified")) else "Mismatch"
    )

    lines: list[str] = [
        f"## Omni-One Multi-Shop Portfolio Consolidation: `{name}` ({date_str})",
        "",
        f"> **{headline}**",
        "",
        f"- **Base Currency**: `{base_ccy}` | **Shops**: `{shop_count}` | **Currencies**: {ccys}",
        f"- **Accounting Identity**: `{identity_badge}` (`true_profit == gmv - fees - shipping - cogs`)",
        f"- **RFC-6962 Portfolio Merkle Root**: `{root}`",
        "",
        f"### Consolidated P&L & Cash Reserve (`{base_ccy}`)",
        "",
    ]

    if elim_items:
        elim_fmt = str(elim_block.get("total_amount_base_formatted") or "")
        lines.extend(
            [
                f"| Line Item | Gross ({base_ccy}) | Eliminations | Consolidated ({base_ccy}) |",
                "| --- | ---: | ---: | ---: |",
                f"| GMV | {gross_fmt.get('gmv', '')} | -{elim_fmt} | {formatted.get('gmv', '')} |",
                f"| Platform & Payment Fees | {gross_fmt.get('fees', '')} | — | {formatted.get('fees', '')} |",
                f"| Outbound Shipping | {gross_fmt.get('shipping', '')} | — | {formatted.get('shipping', '')} |",
                f"| Cost of Goods Sold (COGS) | {gross_fmt.get('cogs', '')} | -{elim_fmt} | {formatted.get('cogs', '')} |",
                f"| **True Profit** | **{gross_fmt.get('true_profit', '')}** | **0 (invariant)** | **{formatted.get('true_profit', '')}** |",
                f"| Margin | — | — | `{float(kpis.get('margin_pct', 0.0) or 0.0):.2f}%` |",
                f"| Money at Risk | — | — | {formatted.get('money_at_risk', '')} |",
                f"| Tax Reserve Total | — | — | {formatted.get('tax_reserve_total', '')} |",
                f"| **Safe-to-Spend Total** | — | — | **{formatted.get('safe_to_spend_total', '')}** |",
            ]
        )
    else:
        lines.extend(
            [
                f"| Line Item | Consolidated ({base_ccy}) |",
                "| --- | ---: |",
                f"| GMV | {formatted.get('gmv', '')} |",
                f"| Platform & Payment Fees | {formatted.get('fees', '')} |",
                f"| Outbound Shipping | {formatted.get('shipping', '')} |",
                f"| Net Marketplace Clearing | {formatted.get('net', '')} |",
                f"| Cost of Goods Sold (COGS) | {formatted.get('cogs', '')} |",
                f"| **True Profit** | **{formatted.get('true_profit', '')}** (`{float(kpis.get('margin_pct', 0.0) or 0.0):.2f}%`) |",
                f"| Money at Risk | {formatted.get('money_at_risk', '')} |",
                f"| Tax Reserve Total | {formatted.get('tax_reserve_total', '')} |",
                f"| **Safe-to-Spend Total** | **{formatted.get('safe_to_spend_total', '')}** |",
            ]
        )

    if elim_items:
        lines.extend(
            [
                "",
                "### Intercompany Eliminations",
                "",
                f"| From Shop | To Shop | Original | Converted ({base_ccy}) | Citation | Memo |",
                "| --- | --- | ---: | ---: | --- | --- |",
            ]
        )
        for item in elim_items:
            ccy = str(item.get("currency") or base_ccy)
            dec = _currency_decimals(ccy)
            lines.append(
                f"| {item.get('from_shop', '')} | {item.get('to_shop', '')} | "
                f"`{ccy}` {float(item.get('original_amount', 0.0) or 0.0):,.{dec}f} | "
                f"{item.get('amount_base_formatted', '')} | `{item.get('citation', '')}` | "
                f"{item.get('memo', '')} |"
            )

    lines.extend(["", f"### Shop Rankings & Capital Allocation (`{base_ccy}`)", ""])
    if rankings:
        lines.extend(
            [
                f"| Rank | Shop | CCY | GMV ({base_ccy}) | True Profit ({base_ccy}) | Margin | Spread | Profit Share | At Risk | Allocation |",
                "| :---: | --- | :---: | ---: | ---: | ---: | ---: | ---: | ---: | :---: |",
            ]
        )
        for row in rankings:
            lines.append(
                f"| #{int(row.get('rank', 0))} | {row.get('shop', '')} | `{row.get('local_currency', '')}` | "
                f"{row.get('gmv_base_formatted', '')} | **{row.get('true_profit_base_formatted', '')}** | "
                f"{float(row.get('margin_pct', 0.0) or 0.0):.2f}% | "
                f"{_fmt_signed_bps(int(row.get('margin_spread_bps', 0) or 0))} | "
                f"{float(row.get('profit_share_pct', 0.0) or 0.0):.2f}% | "
                f"{row.get('money_at_risk_base_formatted', '')} | "
                f"`{row.get('capital_allocation_tag', '')}` |"
            )
    else:
        lines.append("_No shops included in this portfolio._")

    if by_ccy:
        lines.extend(
            [
                "",
                "### Cross-Border Currency Exposure",
                "",
                f"| Currency | Shops | Rate to {base_ccy} | GMV ({base_ccy}) | True Profit ({base_ccy}) | Profit Share | Citation |",
                "| :---: | ---: | ---: | ---: | ---: | ---: | --- |",
            ]
        )
        for item in by_ccy:
            lines.append(
                f"| `{item.get('currency', '')}` | {int(item.get('shop_count', 0))} | "
                f"`{item.get('rate_to_base_str', '')}` | {item.get('gmv_base_formatted', '')} | "
                f"{item.get('true_profit_base_formatted', '')} | "
                f"{float(item.get('profit_share_pct', 0.0) or 0.0):.2f}% | `{item.get('citation', '')}` |"
            )

    if isinstance(ledger, dict):
        lines.extend(
            [
                "",
                "### Consolidated Double-Entry Ledger",
                "",
                (
                    f"- **Journal ID**: `{ledger.get('journal_id', '')}` | "
                    f"**Balanced**: `{bool(ledger.get('balanced'))}` | "
                    f"**Debits**: `{int(ledger.get('total_debits_cents', 0) or 0)}c` == "
                    f"**Credits**: `{int(ledger.get('total_credits_cents', 0) or 0)}c` | "
                    f"**Entries**: `{int(ledger.get('entry_count', 0) or 0)}`"
                ),
                f"- **Merkle Anchor**: `{_as_dict(ledger.get('vcp_anchor')).get('portfolio_merkle_root', root)}`",
                "- **CPA Exports Ready**: QuickBooks Online CSV (`qbo_csv`), Xero CSV (`xero_csv`), Beancount (`beancount`)",
            ]
        )

    lines.extend(
        [
            "",
            "### RFC-6962 Portfolio Merkle Roll-Up",
            "",
            f"- **Root**: `{root}`",
        ]
    )
    if leaves:
        lines.extend(
            [
                "",
                "| Index | Shop | CCY | True Profit (minor) | Leaf Hash | Proof Steps | Close Digest |",
                "| :---: | --- | :---: | ---: | --- | :---: | --- |",
            ]
        )
        for leaf in leaves:
            lines.append(
                f"| {int(leaf.get('leaf_index', 0))} | {leaf.get('shop', '')} | `{leaf.get('currency', '')}` | "
                f"`{int(leaf.get('true_profit_base_minor', 0))}` | "
                f"`{str(leaf.get('leaf_hash') or '')[:16]}...` | "
                f"{len(leaf.get('merkle_proof') or [])} | "
                f"`{str(leaf.get('close_digest') or '')[:16]}...` |"
            )

    lines.extend(["", "### Citations & Provenance", ""])
    if cites:
        lines.append(f"- **FX Citations**: {', '.join(f'`{c}`' for c in cites)}")
    lines.append(
        f"- **Schema**: `{report.get('schema_version', PORTFOLIO_SCHEMA_VERSION)}` | "
        f"`deterministic={bool(report.get('deterministic', True))}` | "
        f"`offline={bool(report.get('offline', True))}`"
    )
    return "\n".join(lines) + "\n"


__all__ = [
    "PORTFOLIO_SCHEMA_VERSION",
    "consolidate_portfolio",
    "make_demo_portfolio",
    "render_portfolio_markdown",
    "render_portfolio_terminal",
    "verify_portfolio_rollup",
]
