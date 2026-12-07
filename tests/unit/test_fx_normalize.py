"""Unit tests for Multi-Currency FX Normalization & Cross-Border Exposure Sidecar (fx_normalize.py)."""
from __future__ import annotations

import copy
import json
import random
from decimal import Decimal
from pathlib import Path

import pytest

from omni_one.packs.fx_normalize import (
    DEFAULT_FX_RATES_TO_USD,
    DEFAULT_RATES_SNAPSHOT_DATE,
    FX_SCHEMA_VERSION,
    SUPPORTED_CURRENCIES,
    convert_money,
    cross_rate,
    load_fx_rates_file,
    normalize_close_currency,
    parse_fx_rates,
    render_fx_markdown,
    render_fx_terminal,
)
from omni_one.packs.seller_close import build_daily_close
from omni_one.packs.seller_os import (
    build_seller_briefing,
    ingest_seller_folder,
    make_seller_demo_folder,
)
from omni_one.packs.seller_scenarios import run_all_scenarios


def _demo_close(tmp_path: Path) -> dict:
    d = make_seller_demo_folder(tmp_path / "shop", seed=42)
    evs, _ = ingest_seller_folder(d)
    return build_daily_close(
        evs,
        build_seller_briefing(evs),
        run_all_scenarios(evs),
        date_str="2026-10-10",
        shop="Maya Craft Studio",
        source_folder=d,
    )


def test_constants_and_all_12_supported_currencies():
    assert FX_SCHEMA_VERSION == "fx-1.0"
    assert DEFAULT_RATES_SNAPSHOT_DATE == "2026-01-01"

    expected_meta = {
        "USD": (2, "$"),
        "EUR": (2, "€"),
        "GBP": (2, "£"),
        "CAD": (2, "CA$"),
        "AUD": (2, "A$"),
        "JPY": (0, "¥"),
        "CNY": (2, "CN¥"),
        "CHF": (2, "CHF "),
        "MXN": (2, "MX$"),
        "SEK": (2, "kr "),
        "NZD": (2, "NZ$"),
        "SGD": (2, "S$"),
    }
    assert len(SUPPORTED_CURRENCIES) == 12
    assert set(SUPPORTED_CURRENCIES.keys()) == set(expected_meta.keys())
    assert set(DEFAULT_FX_RATES_TO_USD.keys()) == set(expected_meta.keys())

    for code, (dec, sym) in expected_meta.items():
        assert SUPPORTED_CURRENCIES[code]["decimals"] == dec
        assert SUPPORTED_CURRENCIES[code]["symbol"] == sym
        assert Decimal(DEFAULT_FX_RATES_TO_USD[code]) > 0


@pytest.mark.parametrize(
    ("ccy", "expected_dec", "expected_prefix"),
    [
        ("USD", 2, "$"),
        ("EUR", 2, "€"),
        ("GBP", 2, "£"),
        ("CAD", 2, "CA$"),
        ("AUD", 2, "A$"),
        ("JPY", 0, "¥"),
        ("CNY", 2, "CN¥"),
        ("CHF", 2, "CHF "),
        ("MXN", 2, "MX$"),
        ("SEK", 2, "kr "),
        ("NZD", 2, "NZ$"),
        ("SGD", 2, "S$"),
    ],
)
def test_convert_money_all_12_currencies(ccy: str, expected_dec: int, expected_prefix: str):
    res = convert_money(100, "USD", ccy)
    assert res["original_amount"] == 100.0
    assert res["from_currency"] == "USD"
    assert res["to_currency"] == ccy
    assert res["decimals"] == expected_dec
    assert isinstance(res["minor_units"], int)
    assert res["minor_units"] > 0
    assert res["formatted"].startswith(expected_prefix)
    assert res["citation"] == f"[fx:USD->{ccy}@{res['rate_str']}]"
    assert len(res["rate_str"].split(".")[1]) == 8

    # Negative and zero handling
    neg = convert_money(-50, "USD", ccy)
    assert neg["minor_units"] < 0
    assert neg["formatted"].startswith(f"-{expected_prefix}")

    zero = convert_money(0, "USD", ccy)
    assert zero["minor_units"] == 0
    assert zero["converted_amount"] == 0.0
    assert zero["formatted"] == (f"{expected_prefix}0" if expected_dec == 0 else f"{expected_prefix}0.00")


def test_jpy_zero_decimal_formatting_and_minor_units():
    # 100 USD -> JPY at 1 JPY = 0.0065 USD => 15384.61538... -> 15385 yen (ROUND_HALF_UP)
    res = convert_money("100.00", "USD", "JPY")
    assert res["decimals"] == 0
    assert res["minor_units"] == 15385
    assert res["converted_amount"] == 15385.0
    assert res["formatted"] == "¥15,385"
    assert "." not in res["formatted"]
    assert res["citation"] == "[fx:USD->JPY@153.84615385]"

    # Half-up check on zero-decimal target: 0.5 JPY -> 1 JPY
    half_up = convert_money(Decimal("0.5"), "JPY", "JPY")
    assert half_up["minor_units"] == 1
    assert half_up["formatted"] == "¥1"

    # Negative JPY
    neg = convert_money(-100, "USD", "JPY")
    assert neg["minor_units"] == -15385
    assert neg["formatted"] == "-¥15,385"


def test_exact_decimal_cross_rate_and_custom_overrides():
    # Identity is exact Decimal(1)
    assert cross_rate("USD", "USD") == Decimal(1)
    assert cross_rate("eur", "EUR") == Decimal(1)

    # Exact ratio EUR -> GBP = 1.085 / 1.270
    eur_gbp = cross_rate("EUR", "GBP")
    assert isinstance(eur_gbp, Decimal)
    assert eur_gbp == Decimal("1.085000") / Decimal("1.270000")

    # Reciprocal identity holds to high Decimal precision
    product = cross_rate("EUR", "JPY") * cross_rate("JPY", "EUR")
    assert abs(product - Decimal(1)) < Decimal("1e-25")

    # Custom rate override merges over defaults without mutating input or globals
    custom = {"eur": "1.200000", "gbp": 1.5}
    custom_snap = copy.deepcopy(custom)
    merged = parse_fx_rates(custom)
    assert merged["EUR"] == Decimal("1.200000")
    assert merged["GBP"] == Decimal("1.5")
    assert merged["CAD"] == Decimal(DEFAULT_FX_RATES_TO_USD["CAD"])
    assert custom == custom_snap
    assert DEFAULT_FX_RATES_TO_USD["EUR"] == "1.085000"

    assert cross_rate("EUR", "GBP", rates=custom) == Decimal("1.200000") / Decimal("1.5")
    assert cross_rate("EUR", "GBP", rates=custom) == Decimal("0.8")

    # Non-strict mode permits valid ISO-4217 custom currency
    non_strict = parse_fx_rates({"brl": "0.20"}, strict=False)
    assert non_strict["BRL"] == Decimal("0.20")


def test_load_fx_rates_file_json_and_csv(tmp_path: Path):
    # Flat JSON file
    json_path = tmp_path / "rates.json"
    json_path.write_text(json.dumps({"eur": 1.09, "GBP": "1.2850", "JPY": 0.0067}), encoding="utf-8")
    loaded_json = load_fx_rates_file(json_path)
    assert loaded_json == {"EUR": "1.09", "GBP": "1.2850", "JPY": "0.0067"}
    assert cross_rate("EUR", "USD", rates=loaded_json) == Decimal("1.09")

    # Wrapped JSON file with metadata
    wrapped_path = tmp_path / "wrapped_rates.json"
    wrapped_path.write_text(
        json.dumps({"snapshot_date": "2026-06-01", "rates": {"CNY": 0.141, "CAD": "0.74"}}),
        encoding="utf-8",
    )
    loaded_wrapped = load_fx_rates_file(wrapped_path)
    assert loaded_wrapped == {"CNY": "0.141", "CAD": "0.74"}

    # CSV file (including UTF-8 BOM and blank line)
    csv_path = tmp_path / "rates.csv"
    csv_path.write_text(
        "\ufeffcurrency,usd_per_unit\nEUR,1.1050\n\ngbp,1.2900\nJPY,0.0068\n",
        encoding="utf-8",
    )
    loaded_csv = load_fx_rates_file(csv_path)
    assert loaded_csv == {"EUR": "1.1050", "GBP": "1.2900", "JPY": "0.0068"}
    conv = convert_money(100, "EUR", "USD", rates=loaded_csv)
    assert conv["converted_amount"] == 110.50
    assert conv["citation"] == "[fx:EUR->USD@1.10500000]"

    # Invalid files raise ValueError
    empty_file = tmp_path / "empty.json"
    empty_file.write_text("   ", encoding="utf-8")
    with pytest.raises(ValueError):
        load_fx_rates_file(empty_file)

    bad_csv = tmp_path / "bad.csv"
    bad_csv.write_text("foo,bar\nEUR,1.09\n", encoding="utf-8")
    with pytest.raises(ValueError):
        load_fx_rates_file(bad_csv)

    bad_rate_csv = tmp_path / "bad_rate.csv"
    bad_rate_csv.write_text("currency,usd_per_unit\nEUR,-1.05\n", encoding="utf-8")
    with pytest.raises(ValueError):
        load_fx_rates_file(bad_rate_csv)

    unknown_ccy_json = tmp_path / "unknown.json"
    unknown_ccy_json.write_text(json.dumps({"ZZZ": 1.0}), encoding="utf-8")
    with pytest.raises(ValueError):
        load_fx_rates_file(unknown_ccy_json)


@pytest.mark.parametrize("target_ccy", ["EUR", "GBP", "JPY"])
def test_uniform_golden_demo_close_conversion_exact_identity(tmp_path: Path, target_ccy: str):
    close = _demo_close(tmp_path)
    report = normalize_close_currency(
        close,
        base_currency=target_ccy,
        source_currency="USD",
    )

    assert report["schema_version"] == FX_SCHEMA_VERSION
    assert report["base_currency"] == target_ccy
    assert report["source_currency"] == "USD"
    assert report["mode"] == "uniform"
    assert report["rates_source"] == "default_static_table"
    assert report["snapshot_date"] == DEFAULT_RATES_SNAPSHOT_DATE
    assert report["identity_verified"] is True
    assert report["identity_residual_minor"] == 0
    assert report["deterministic"] is True
    assert report["free"] is True
    assert report["offline"] is True

    # Exact minor-unit identity: true_profit == gmv - fees - shipping - cogs
    nk = report["normalized_kpis"]
    mu = nk["minor_units"]
    assert mu["true_profit"] == mu["gmv"] - mu["fees"] - mu["shipping"] - mu["cogs"]
    assert mu["net"] == mu["gmv"] - mu["fees"] - mu["shipping"]

    # Exact decimal equality on serialized floats (ZERO penny/yen drift)
    assert Decimal(str(nk["true_profit"])) == (
        Decimal(str(nk["gmv"]))
        - Decimal(str(nk["fees"]))
        - Decimal(str(nk["shipping"]))
        - Decimal(str(nk["cogs"]))
    )

    # Zero-decimal check for JPY
    if target_ccy == "JPY":
        assert nk["decimals"] == 0
        assert "." not in nk["formatted"]["true_profit"]
        assert nk["formatted"]["true_profit"].startswith("¥")

    # SKU P&L rows converted and verified
    assert len(report["sku_pnl"]) > 0
    for sku in report["sku_pnl"]:
        assert sku["currency"] == target_ccy
        assert sku["identity_verified"] is True
        smu = sku["minor_units"]
        assert smu["true_profit"] == smu["gmv"] - smu["fees"] - smu["shipping"] - smu["cogs"]
        assert any(c.startswith(f"[fx:USD->{target_ccy}@") for c in sku["citations"])

    # VCP anchor propagated cleanly
    assert report["vcp_anchor"]["evidence_root"] == close["proof"]["evidence_root"]
    assert report["vcp_anchor"]["close_digest"] == close["proof"]["close_digest"]


def test_nested_unit_economics_sku_pnl_extraction():
    close = {
        "shop": "Cross-Border Test",
        "date": "2026-10-12",
        "kpis": {"gmv": 500.0, "fees": 50.0, "shipping": 40.0, "cogs": 150.0, "orders": 10},
        "unit_economics": {
            "sku_pnl": [
                {
                    "product": "Ceramic Mug",
                    "units_sold": 6,
                    "gmv": 300.0,
                    "fees": 30.0,
                    "shipping": 25.0,
                    "cogs": 90.0,
                    "true_profit": 155.0,
                },
                {
                    "product": "Canvas Tote",
                    "units_sold": 4,
                    "gmv": 200.0,
                    "fees": 20.0,
                    "shipping": 15.0,
                    "cogs": 60.0,
                    "true_profit": 105.0,
                },
            ]
        },
    }
    report = normalize_close_currency(close, base_currency="EUR", source_currency="USD")
    assert report["identity_verified"] is True
    assert len(report["sku_pnl"]) == 2
    assert {s["product"] for s in report["sku_pnl"]} == {"Ceramic Mug", "Canvas Tote"}
    for sku in report["sku_pnl"]:
        smu = sku["minor_units"]
        assert smu["true_profit"] == smu["gmv"] - smu["fees"] - smu["shipping"] - smu["cogs"]
        assert sku["formatted"]["true_profit"].startswith("€")


def test_cross_border_mixed_component_close_exact_identity_and_citations():
    # Realistic cross-border Etsy/Shopify seller:
    # selling in EUR, fees in EUR, UK warehouse shipping in GBP, Shenzhen factory COGS in CNY -> report in USD
    close = {
        "shop": "EuroCraft Cross-Border",
        "date": "2026-10-15",
        "kpis": {
            "gmv": 1000.00,      # EUR -> 1085.00 USD
            "fees": 80.00,       # EUR -> 86.80 USD
            "shipping": 50.00,   # GBP -> 63.50 USD
            "cogs": 2000.00,     # CNY -> 276.00 USD
            "orders": 20,
            "aov": 50.00,
            "money_at_risk_usd": 100.00,
        },
        "unit_economics": {
            "sku_pnl": [
                {
                    "product": "Linen Throw",
                    "units_sold": 20,
                    "gmv": 1000.00,
                    "fees": 80.00,
                    "shipping": 50.00,
                    "cogs": 2000.00,
                    "true_profit": 0.0,  # mixed raw currencies; sidecar recomputes exact USD profit
                }
            ]
        },
    }
    comp_ccy = {"gmv": "EUR", "fees": "EUR", "shipping": "GBP", "cogs": "CNY"}
    report = normalize_close_currency(
        close,
        base_currency="USD",
        component_currencies=comp_ccy,
        rates_source="ecb_daily_offline.csv",
    )

    assert report["mode"] == "mixed_cross_border"
    assert report["rates_source"] == "ecb_daily_offline.csv"
    assert report["component_currencies"] == comp_ccy
    assert report["identity_verified"] is True
    assert report["identity_residual_minor"] == 0

    nk = report["normalized_kpis"]
    mu = nk["minor_units"]
    assert mu["gmv"] == 108500
    assert mu["fees"] == 8680
    assert mu["shipping"] == 6350
    assert mu["cogs"] == 27600
    assert mu["true_profit"] == 108500 - 8680 - 6350 - 27600 == 65870
    assert nk["true_profit"] == 658.70
    assert nk["formatted"]["true_profit"] == "$658.70"

    # Explicit [fx:FROM->TO@RATE] citations on every component and report citations
    assert report["components"]["gmv"]["citation"] == "[fx:EUR->USD@1.08500000]"
    assert report["components"]["fees"]["citation"] == "[fx:EUR->USD@1.08500000]"
    assert report["components"]["shipping"]["citation"] == "[fx:GBP->USD@1.27000000]"
    assert report["components"]["cogs"]["citation"] == "[fx:CNY->USD@0.13800000]"
    assert set(report["citations"]) == {
        "[fx:EUR->USD@1.08500000]",
        "[fx:GBP->USD@1.27000000]",
        "[fx:CNY->USD@0.13800000]",
    }

    # Exposure invariant: sum of per-currency net_base_minor == true_profit_minor
    exp = report["exposure"]
    assert exp["has_fx_exposure"] is True
    assert exp["non_base_currencies"] == ["CNY", "EUR", "GBP"]
    assert exp["foreign_revenue_share_pct"] == 100.0
    assert exp["foreign_cost_share_pct"] == 100.0
    assert sum(b["net_base_minor"] for b in exp["by_currency"]) == mu["true_profit"]

    # SKU row also recomputed in USD with exact identity
    sku = report["sku_pnl"][0]
    assert sku["true_profit"] == 658.70
    assert sku["identity_verified"] is True
    assert len(sku["citations"]) == 3


def test_fx_sensitivity_matrix_monotonicity_and_zero_shock_invariants():
    # Case 1: Revenue in foreign EUR, base USD -> +5% EUR strengthens USD profit vs -5% EUR
    eur_close = {
        "shop": "EU Storefront",
        "date": "2026-10-15",
        "kpis": {"gmv": 1000.0, "fees": 100.0, "shipping": 50.0, "cogs": 250.0},
    }
    report_eur = normalize_close_currency(
        eur_close,
        base_currency="USD",
        source_currency="EUR",
    )
    matrix = report_eur["sensitivity_matrix"]
    assert [row["shock_pct"] for row in matrix] == [-5.0, -2.0, 0.0, 2.0, 5.0]

    profits = [row["true_profit_minor"] for row in matrix]
    assert profits == sorted(profits)
    assert profits[-1] > profits[0]  # +5% EUR strictly > -5% EUR

    base_row = next(r for r in matrix if r["shock_pct"] == 0.0)
    assert base_row["profit_delta"] == 0.0
    assert base_row["profit_delta_minor"] == 0
    assert base_row["margin_delta_bps"] == 0
    assert base_row["true_profit_minor"] == report_eur["normalized_kpis"]["minor_units"]["true_profit"]

    # Case 2: EUR revenue, USD costs -> margin_bps also strictly increases when EUR appreciates
    mixed_rev_foreign = normalize_close_currency(
        eur_close,
        base_currency="USD",
        source_currency="USD",
        component_currencies={"gmv": "EUR"},
    )
    m2 = mixed_rev_foreign["sensitivity_matrix"]
    assert [r["true_profit_minor"] for r in m2] == sorted(r["true_profit_minor"] for r in m2)
    assert m2[-1]["true_profit_minor"] > m2[0]["true_profit_minor"]
    assert m2[-1]["margin_delta_bps"] > 0
    assert m2[0]["margin_delta_bps"] < 0

    # Case 3: USD revenue (base), CNY COGS (foreign) -> +5% CNY weakens USD profit vs -5% CNY
    mixed_cost_foreign = normalize_close_currency(
        {"kpis": {"gmv": 1000.0, "fees": 50.0, "shipping": 40.0, "cogs": 2000.0}},
        base_currency="USD",
        source_currency="USD",
        component_currencies={"cogs": "CNY"},
    )
    m3 = mixed_cost_foreign["sensitivity_matrix"]
    assert m3[-1]["true_profit_minor"] < m3[0]["true_profit_minor"]
    assert m3[-1]["profit_delta"] < 0.0
    assert m3[0]["profit_delta"] > 0.0
    assert m3[-1]["margin_delta_bps"] < 0

    # Case 4: All components already in base_currency (USD -> USD) -> ZERO shock delta across all rows
    report_same = normalize_close_currency(eur_close, base_currency="USD", source_currency="USD")
    assert report_same["mode"] == "identity"
    assert report_same["exposure"]["has_fx_exposure"] is False
    for row in report_same["sensitivity_matrix"]:
        assert row["profit_delta"] == 0.0
        assert row["profit_delta_minor"] == 0
        assert row["margin_delta_bps"] == 0
        assert row["true_profit_minor"] == report_same["normalized_kpis"]["minor_units"]["true_profit"]


def test_invalid_currencies_and_rates_raise_value_error():
    # Unknown currencies
    with pytest.raises(ValueError):
        cross_rate("XYZ", "USD")
    with pytest.raises(ValueError):
        cross_rate("USD", "BTC")
    with pytest.raises(ValueError):
        convert_money(100, "USD", "INVALID")
    with pytest.raises(ValueError):
        convert_money(100, "", "USD")
    with pytest.raises(ValueError):
        parse_fx_rates({"XYZ": 1.0})
    with pytest.raises(ValueError):
        normalize_close_currency({"kpis": {}}, base_currency="NOPE")
    with pytest.raises(ValueError):
        normalize_close_currency({"kpis": {}}, source_currency="NOPE")
    with pytest.raises(ValueError):
        normalize_close_currency({"kpis": {}}, component_currencies={"gmv": "NOPE"})
    with pytest.raises(ValueError):
        normalize_close_currency({"kpis": {}}, component_currencies={"unknown_field": "EUR"})

    # Non-positive / non-finite / malformed rates
    for bad_rate in (0, 0.0, -1.0, "-0.05", float("nan"), float("inf"), float("-inf"), True, None, "abc", ""):
        with pytest.raises(ValueError):
            parse_fx_rates({"EUR": bad_rate})

    # Invalid amount in convert_money
    for bad_amt in (None, True, False, float("nan"), float("inf"), "not-a-number", ""):
        with pytest.raises(ValueError):
            convert_money(bad_amt, "EUR", "USD")


def test_pure_sidecar_never_mutates_inputs(tmp_path: Path):
    close = _demo_close(tmp_path)
    rates = {"eur": 1.11, "gbp": "1.29", "cny": Decimal("0.14")}
    comp_ccy = {"gmv": "EUR", "fees": "EUR", "shipping": "GBP", "cogs": "CNY"}

    close_before = copy.deepcopy(close)
    rates_before = copy.deepcopy(rates)
    comp_before = copy.deepcopy(comp_ccy)
    defaults_before = copy.deepcopy(DEFAULT_FX_RATES_TO_USD)
    currencies_before = copy.deepcopy(SUPPORTED_CURRENCIES)

    report = normalize_close_currency(
        close,
        base_currency="USD",
        source_currency="EUR",
        component_currencies=comp_ccy,
        rates=rates,
        rates_source="unit_test_rates",
    )
    _ = convert_money(250, "EUR", "JPY", rates=rates)
    _ = render_fx_terminal(report)
    _ = render_fx_markdown(report)

    assert close == close_before
    assert rates == rates_before
    assert comp_ccy == comp_before
    assert defaults_before == DEFAULT_FX_RATES_TO_USD
    assert currencies_before == SUPPORTED_CURRENCIES


def test_property_sweep_exact_identity_across_150_random_multicurrency_closes():
    rng = random.Random(202604)
    ccys = list(SUPPORTED_CURRENCIES.keys())

    for _ in range(150):
        base = rng.choice(ccys)
        comp_ccy = {comp: rng.choice(ccys) for comp in ("gmv", "fees", "shipping", "cogs")}
        close_case = {
            "shop": "Sweep Shop",
            "date": "2026-10-20",
            "kpis": {
                "gmv": round(rng.uniform(0.0, 25000.0), 4),
                "fees": round(rng.uniform(0.0, 3500.0), 4),
                "shipping": round(rng.uniform(0.0, 2500.0), 4),
                "cogs": round(rng.uniform(0.0, 15000.0), 4),
            },
        }
        report = normalize_close_currency(
            close_case,
            base_currency=base,
            component_currencies=comp_ccy,
        )
        assert report["identity_verified"] is True
        assert report["identity_residual_minor"] == 0
        mu = report["normalized_kpis"]["minor_units"]
        assert mu["true_profit"] == mu["gmv"] - mu["fees"] - mu["shipping"] - mu["cogs"]
        assert sum(b["net_base_minor"] for b in report["exposure"]["by_currency"]) == mu["true_profit"]

        base_shock = next(r for r in report["sensitivity_matrix"] if r["shock_pct"] == 0.0)
        assert base_shock["profit_delta_minor"] == 0
        assert base_shock["true_profit_minor"] == mu["true_profit"]


def test_render_fx_terminal_and_markdown(tmp_path: Path):
    close = _demo_close(tmp_path)
    report = normalize_close_currency(
        close,
        base_currency="USD",
        component_currencies={"gmv": "EUR", "fees": "EUR", "shipping": "GBP", "cogs": "CNY"},
        rates_source="offline_snapshot_2026",
    )

    term = render_fx_terminal(report)
    assert "OMNI-ONE MULTI-CURRENCY FX NORMALIZATION" in term
    assert "Maya Craft Studio" in term
    assert "NORMALIZED P&L (USD)" in term
    assert "CROSS-BORDER FX EXPOSURE" in term
    assert "FX SENSITIVITY MATRIX" in term
    assert "SKU P&L (USD)" in term
    assert "Identity: VERIFIED" in term
    assert "[fx:EUR->USD@1.08500000]" in term
    assert "[fx:GBP->USD@1.27000000]" in term
    assert "[fx:CNY->USD@0.13800000]" in term
    assert "\x1b[" not in term  # ANSI-free

    md = render_fx_markdown(report)
    assert "## Omni-One Multi-Currency FX Normalization: `Maya Craft Studio`" in md
    assert "### Normalized P&L (`USD`)" in md
    assert "### Cross-Border FX Exposure" in md
    assert "### FX Sensitivity Matrix" in md
    assert "### Per-SKU P&L (`USD`)" in md
    assert "### Citations & Provenance" in md
    assert "Verified (0 minor-unit drift)" in md
    assert "`[fx:EUR->USD@1.08500000]`" in md
    assert "`[fx:GBP->USD@1.27000000]`" in md
    assert "`[fx:CNY->USD@0.13800000]`" in md
    assert "offline_snapshot_2026" in md

    # Also verify zero-decimal JPY rendering works cleanly in both formats
    jpy_report = normalize_close_currency(close, base_currency="JPY", source_currency="USD")
    jpy_term = render_fx_terminal(jpy_report)
    jpy_md = render_fx_markdown(jpy_report)
    assert "NORMALIZED P&L (JPY)" in jpy_term
    assert "¥" in jpy_term
    assert "### Normalized P&L (`JPY`)" in jpy_md
    assert "¥" in jpy_md
