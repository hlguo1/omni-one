"""Unit tests for Multi-Shop Multi-Currency Portfolio Consolidation & RFC-6962 Merkle Roll-Up Sidecar."""
from __future__ import annotations

import copy
import csv
import io
import random
from decimal import Decimal

import pytest

from omni_one.core.proof import (
    canonical_json,
    hash_leaf,
    merkle_root,
    verify_close_proof,
    verify_merkle_proof,
)
from omni_one.packs.fx_normalize import convert_money
from omni_one.packs.portfolio_consolidator import (
    PORTFOLIO_SCHEMA_VERSION,
    consolidate_portfolio,
    make_demo_portfolio,
    render_portfolio_markdown,
    render_portfolio_terminal,
    verify_portfolio_rollup,
)


def _minimal_shop(
    shop: str,
    currency: str,
    *,
    gmv: float,
    fees: float,
    shipping: float,
    cogs: float,
    orders: int = 50,
    money_at_risk: float = 0.0,
    date_str: str = "2026-10-10",
    tax_reserve: dict | None = None,
    proof: dict | None = None,
) -> dict:
    true_profit = round(gmv - fees - shipping - cogs, 2)
    return {
        "shop": shop,
        "currency": currency,
        "close": {
            "shop": shop,
            "date": date_str,
            "kpis": {
                "gmv": gmv,
                "fees": fees,
                "shipping": shipping,
                "net": round(gmv - fees - shipping, 2),
                "cogs": cogs,
                "true_profit": true_profit,
                "orders": orders,
                "money_at_risk_usd": money_at_risk,
            },
        },
        "proof": proof,
        "tax_reserve": tax_reserve,
    }


def test_schema_constant_and_demo_portfolio_structure():
    assert PORTFOLIO_SCHEMA_VERSION == "portfolio-1.0"

    demo = make_demo_portfolio(seed=42)
    assert len(demo) == 3
    names_and_ccys = [(s["shop"], s["currency"]) for s in demo]
    assert names_and_ccys == [
        ("Northstar Goods US", "USD"),
        ("Atelier Berlin EU", "EUR"),
        ("Thames Studio UK", "GBP"),
    ]

    for entry in demo:
        assert isinstance(entry["close"], dict)
        assert isinstance(entry["proof"], dict)
        assert isinstance(entry["tax_reserve"], dict)
        # Every demo shop carries a valid self-verifying VCP v1 proof
        v = verify_close_proof(entry["close"], entry["proof"])
        assert v["verified"] is True, v["summary"]

    # Determinism across identical seeds and differentiation across distinct seeds
    assert make_demo_portfolio(seed=42) == demo
    other = make_demo_portfolio(seed=99)
    assert other[0]["close"]["kpis"]["gmv"] != demo[0]["close"]["kpis"]["gmv"]


@pytest.mark.parametrize(
    ("base_ccy", "expected_decimals", "expected_symbol"),
    [
        ("USD", 2, "$"),
        ("EUR", 2, "€"),
        ("JPY", 0, "¥"),
    ],
)
def test_demo_portfolio_cross_border_usd_eur_jpy(
    base_ccy: str,
    expected_decimals: int,
    expected_symbol: str,
):
    shops = make_demo_portfolio(seed=42)
    report = consolidate_portfolio(shops, base_currency=base_ccy, portfolio_name="Global Holding Co")

    assert report["schema_version"] == PORTFOLIO_SCHEMA_VERSION
    assert report["portfolio_name"] == "Global Holding Co"
    assert report["base_currency"] == base_ccy
    assert report["base_decimals"] == expected_decimals
    assert report["base_symbol"] == expected_symbol
    assert report["shop_count"] == 3
    assert report["currencies_present"] == ["EUR", "GBP", "USD"]
    assert report["deterministic"] is True
    assert report["llm_arithmetic"] is False
    assert report["free"] is True
    assert report["offline"] is True

    # Exact minor-unit P&L identity
    assert report["identity_verified"] is True
    assert report["identity_residual_minor"] == 0
    mu = report["consolidated_kpis"]["minor_units"]
    assert mu["gmv"] - mu["fees"] - mu["shipping"] - mu["cogs"] == mu["true_profit"]
    assert mu["gmv"] - mu["fees"] - mu["shipping"] == mu["net"]
    assert mu["true_profit"] > 0
    assert mu["money_at_risk"] > 0
    assert mu["tax_reserve_total"] > 0
    assert mu["safe_to_spend_total"] > 0

    # Formatting honors currency decimals (including JPY zero-decimal)
    fmt = report["consolidated_kpis"]["formatted"]
    assert fmt["true_profit"].startswith(expected_symbol)
    if expected_decimals == 0:
        assert "." not in fmt["gmv"]
        assert "." not in fmt["true_profit"]
    else:
        assert "." in fmt["gmv"]
        assert len(fmt["true_profit"].split(".")[1]) == 2

    # RFC-6962 portfolio Merkle root & per-shop leaves
    root = report["portfolio_merkle_root"]
    assert isinstance(root, str) and len(root) == 64
    leaves = report["portfolio_leaves"]
    assert [lf["shop"] for lf in leaves] == [
        "Atelier Berlin EU",
        "Northstar Goods US",
        "Thames Studio UK",
    ]
    for lf in leaves:
        leaf_dict = {
            "shop": lf["shop"],
            "currency": lf["currency"],
            "close_digest": lf["close_digest"],
            "evidence_root": lf["evidence_root"],
            "inputs_root": lf["inputs_root"],
            "chain_hash": lf["chain_hash"],
            "true_profit_base_minor": lf["true_profit_base_minor"],
        }
        assert hash_leaf(canonical_json(leaf_dict)) == lf["leaf_hash"]
        assert verify_merkle_proof(lf["leaf_hash"], lf["merkle_proof"], root) is True

    # Shop rankings sorted descending by true_profit_base with all 3 tiers represented
    rankings = report["shop_rankings"]
    assert [r["rank"] for r in rankings] == [1, 2, 3]
    profits = [r["true_profit_base_minor"] for r in rankings]
    assert profits == sorted(profits, reverse=True)
    assert rankings[0]["shop"] == "Northstar Goods US"
    assert rankings[0]["capital_allocation_tag"] == "SCALE_WINNER"
    assert rankings[1]["capital_allocation_tag"] == "CORE_PERFORMER"
    assert rankings[2]["capital_allocation_tag"] == "MARGIN_WATCH"
    assert abs(sum(r["profit_share_pct"] for r in rankings) - 100.0) <= 0.05

    # Full cryptographic + accounting + ledger verification passes
    ver = verify_portfolio_rollup(report)
    assert ver["verified"] is True, ver["summary"]
    assert ver["portfolio_merkle_root"] == root
    assert ver["leaf_count"] == 3
    assert all(c["ok"] for c in ver["checks"])


def test_verify_portfolio_rollup_detects_1_cent_and_root_tampering():
    shops = make_demo_portfolio(seed=42)
    base_report = consolidate_portfolio(shops, base_currency="USD")
    assert verify_portfolio_rollup(base_report)["verified"] is True

    # 1. Tamper 1 cent in a leaf's true_profit_base_minor
    tampered_leaf = copy.deepcopy(base_report)
    tampered_leaf["portfolio_leaves"][0]["true_profit_base_minor"] += 1
    res_leaf = verify_portfolio_rollup(tampered_leaf)
    assert res_leaf["verified"] is False
    assert "leaf_hashes_integrity" in res_leaf["failed_checks"]
    assert "portfolio_merkle_root" in res_leaf["failed_checks"]
    assert "leaf_merkle_inclusion_proofs" in res_leaf["failed_checks"]
    assert "leaf_profit_sum_parity" in res_leaf["failed_checks"]

    # 2. Tamper portfolio_merkle_root by 1 hex character
    tampered_root = copy.deepcopy(base_report)
    orig_root = tampered_root["portfolio_merkle_root"]
    flipped_char = "0" if orig_root[0] != "0" else "1"
    tampered_root["portfolio_merkle_root"] = flipped_char + orig_root[1:]
    res_root = verify_portfolio_rollup(tampered_root)
    assert res_root["verified"] is False
    assert "portfolio_merkle_root" in res_root["failed_checks"]
    assert "leaf_merkle_inclusion_proofs" in res_root["failed_checks"]
    assert "consolidated_ledger_merkle_anchor" in res_root["failed_checks"]

    # 3. Tamper 1 sibling hash in a shop's Merkle inclusion proof
    tampered_proof = copy.deepcopy(base_report)
    sib = tampered_proof["portfolio_leaves"][1]["merkle_proof"][0]["hash"]
    tampered_proof["portfolio_leaves"][1]["merkle_proof"][0]["hash"] = (
        ("a" if sib[0] != "a" else "b") + sib[1:]
    )
    res_proof = verify_portfolio_rollup(tampered_proof)
    assert res_proof["verified"] is False
    assert "leaf_merkle_inclusion_proofs" in res_proof["failed_checks"]

    # 4. Tamper 1 cent in consolidated_kpis.minor_units.true_profit
    tampered_pnl = copy.deepcopy(base_report)
    tampered_pnl["consolidated_kpis"]["minor_units"]["true_profit"] += 1
    res_pnl = verify_portfolio_rollup(tampered_pnl)
    assert res_pnl["verified"] is False
    assert "consolidated_pnl_identity" in res_pnl["failed_checks"]

    # 5. Tamper GMV and true_profit together by +1 cent (P&L holds, but Merkle leaf sum parity catches it!)
    tampered_both = copy.deepcopy(base_report)
    tampered_both["consolidated_kpis"]["minor_units"]["gmv"] += 1
    tampered_both["consolidated_kpis"]["minor_units"]["net"] += 1
    tampered_both["consolidated_kpis"]["minor_units"]["true_profit"] += 1
    res_both = verify_portfolio_rollup(tampered_both)
    assert res_both["verified"] is False
    assert "leaf_profit_sum_parity" in res_both["failed_checks"]

    # 6. Tamper 1 cent in consolidated double-entry ledger
    tampered_ledger = copy.deepcopy(base_report)
    tampered_ledger["consolidated_ledger"]["entries"][0]["debit_cents"] += 1
    res_ledger = verify_portfolio_rollup(tampered_ledger)
    assert res_ledger["verified"] is False
    assert "consolidated_ledger_balance" in res_ledger["failed_checks"]

    # 7. Reorder portfolio_leaves (violates deterministic shop-name ordering + Merkle root)
    reordered = copy.deepcopy(base_report)
    reordered["portfolio_leaves"].reverse()
    res_order = verify_portfolio_rollup(reordered)
    assert res_order["verified"] is False
    assert "portfolio_leaves_order" in res_order["failed_checks"]

    # 8. Non-dict input fails gracefully
    res_bad = verify_portfolio_rollup("not-a-dict")  # type: ignore[arg-type]
    assert res_bad["verified"] is False


def test_intercompany_eliminations_gmv_cogs_drop_profit_invariant():
    shops = make_demo_portfolio(seed=42)
    base_rep = consolidate_portfolio(shops, base_currency="USD")

    elims = [
        {
            "from_shop": "Atelier Berlin EU",
            "to_shop": "Northstar Goods US",
            "amount": "500.00",
            "currency": "EUR",
            "memo": "Inter-brand wholesale stoneware transfer",
        },
        {
            "from_shop": "Thames Studio UK",
            "to_shop": "Northstar Goods US",
            "amount": 200.0,
            "currency": "GBP",
            "memo": "Shared UK wool blanket restock",
        },
        {
            "from_shop": "Northstar Goods US",
            "to_shop": "Atelier Berlin EU",
            "amount": 150.25,
            # Omit currency -> defaults to base_currency ("USD")
            "memo": "Packaging supply allocation",
        },
    ]

    elim_rep = consolidate_portfolio(
        shops,
        base_currency="USD",
        intercompany_eliminations=elims,
    )

    exp_e1 = convert_money("500.00", "EUR", "USD")["minor_units"]  # 54250
    exp_e2 = convert_money(200.0, "GBP", "USD")["minor_units"]  # 25400
    exp_e3 = convert_money(150.25, "USD", "USD")["minor_units"]  # 15025
    exp_total_elim = exp_e1 + exp_e2 + exp_e3
    assert exp_total_elim == 94675

    base_mu = base_rep["consolidated_kpis"]["minor_units"]
    elim_mu = elim_rep["consolidated_kpis"]["minor_units"]
    gross_mu = elim_rep["gross_kpis"]["minor_units"]

    # Gross matches pre-elimination baseline
    assert gross_mu["gmv"] == base_mu["gmv"]
    assert gross_mu["cogs"] == base_mu["cogs"]
    assert gross_mu["true_profit"] == base_mu["true_profit"]

    # Consolidated GMV and COGS both drop by exact converted elimination minor units
    assert elim_mu["gmv"] == base_mu["gmv"] - exp_total_elim
    assert elim_mu["cogs"] == base_mu["cogs"] - exp_total_elim
    assert elim_mu["fees"] == base_mu["fees"]
    assert elim_mu["shipping"] == base_mu["shipping"]
    # True profit is strictly invariant (0 net profit impact!)
    assert elim_mu["true_profit"] == base_mu["true_profit"]
    assert elim_rep["identity_verified"] is True

    # Elimination metadata & [fx:...] citations
    eb = elim_rep["intercompany_eliminations"]
    assert eb["count"] == 3
    assert eb["total_amount_base_minor"] == exp_total_elim
    assert eb["net_profit_impact_minor"] == 0
    assert len(eb["items"]) == 3
    assert eb["items"][0]["amount_base_minor"] == exp_e1
    assert eb["items"][0]["citation"].startswith("[fx:EUR->USD@")
    assert eb["items"][1]["amount_base_minor"] == exp_e2
    assert eb["items"][1]["citation"].startswith("[fx:GBP->USD@")
    assert eb["items"][2]["currency"] == "USD"
    assert eb["items"][2]["amount_base_minor"] == exp_e3
    assert eb["items"][2]["citation"] == "[fx:USD->USD@1.00000000]"

    # Portfolio Merkle root & ledger still verify cleanly
    ver = verify_portfolio_rollup(elim_rep)
    assert ver["verified"] is True, ver["summary"]


def test_consolidated_double_entry_ledger_balance_and_cpa_exports():
    shops = make_demo_portfolio(seed=42)
    report = consolidate_portfolio(shops, base_currency="USD", include_ledger=True)
    ledger = report["consolidated_ledger"]
    assert isinstance(ledger, dict)
    assert ledger["balanced"] is True
    assert ledger["total_debits_cents"] > 0
    assert ledger["total_debits_cents"] == ledger["total_credits_cents"]
    assert ledger["tax_entries_included"] is True
    assert ledger["portfolio_merkle_root"] == report["portfolio_merkle_root"]
    assert ledger["vcp_anchor"]["evidence_root"] == report["portfolio_merkle_root"]
    assert ledger["vcp_anchor"]["portfolio_merkle_root"] == report["portfolio_merkle_root"]

    # QuickBooks Online CSV non-empty and independently balanced
    qbo_csv = ledger["qbo_csv"]
    assert isinstance(qbo_csv, str) and len(qbo_csv) > 50
    qbo_rows = list(csv.DictReader(io.StringIO(qbo_csv)))
    assert len(qbo_rows) == len(ledger["entries"])
    qbo_debits = sum(Decimal(r["Debits"]) for r in qbo_rows if r["Debits"])
    qbo_credits = sum(Decimal(r["Credits"]) for r in qbo_rows if r["Credits"])
    assert qbo_debits == qbo_credits
    assert int(qbo_debits * 100) == ledger["total_debits_cents"]

    # Xero Manual Journal CSV non-empty and signed amounts sum to exact 0.00
    xero_csv = ledger["xero_csv"]
    assert isinstance(xero_csv, str) and len(xero_csv) > 50
    xero_rows = list(csv.DictReader(io.StringIO(xero_csv)))
    assert len(xero_rows) == len(ledger["entries"])
    xero_sum = sum(Decimal(r["*Amount"]) for r in xero_rows)
    assert xero_sum == Decimal("0.00")

    # Beancount plain-text ledger non-empty and anchored to portfolio_merkle_root
    bc = ledger["beancount"]
    assert isinstance(bc, str) and len(bc) > 100
    assert report["portfolio_merkle_root"] in bc
    assert "Assets:MarketplaceClearing" in bc
    assert "Income:GrossMerchandiseSales" in bc
    assert "USD" in bc

    # include_ledger=False omits ledger and verification still passes
    report_no_ledger = consolidate_portfolio(shops, base_currency="USD", include_ledger=False)
    assert report_no_ledger["consolidated_ledger"] is None
    assert verify_portfolio_rollup(report_no_ledger)["verified"] is True


def test_empty_and_single_shop_portfolios():
    # 1. Empty portfolio — graceful zeroed output, no crash, full verification passes
    empty = consolidate_portfolio([], base_currency="USD", portfolio_name="Empty HoldCo")
    assert empty["shop_count"] == 0
    assert empty["currencies_present"] == []
    assert empty["identity_verified"] is True
    assert empty["identity_residual_minor"] == 0
    assert empty["consolidated_kpis"]["gmv"] == 0.0
    assert empty["consolidated_kpis"]["true_profit"] == 0.0
    assert empty["consolidated_kpis"]["safe_to_spend_total"] == 0.0
    assert empty["portfolio_leaves"] == []
    assert empty["shop_rankings"] == []
    assert empty["portfolio_merkle_root"] == merkle_root([])
    assert empty["consolidated_ledger"]["balanced"] is True
    assert empty["consolidated_ledger"]["total_debits_cents"] == 0
    assert empty["consolidated_ledger"]["total_credits_cents"] == 0
    assert verify_portfolio_rollup(empty)["verified"] is True

    # Empty portfolio renders cleanly in terminal and markdown
    term_empty = render_portfolio_terminal(empty)
    md_empty = render_portfolio_markdown(empty)
    assert "Empty HoldCo" in term_empty
    assert "No shops in portfolio." in term_empty
    assert "Empty HoldCo" in md_empty
    assert "_No shops included in this portfolio._" in md_empty

    # 2. Single-shop portfolio — auto-computes proof & tax_reserve when omitted
    solo_shop = _minimal_shop(
        "Solo Kyoto Craft",
        "JPY",
        gmv=500000,
        fees=50000,
        shipping=40000,
        cogs=200000,
        orders=100,
        money_at_risk=10000,
    )
    solo = consolidate_portfolio([solo_shop], base_currency="USD")
    assert solo["shop_count"] == 1
    assert solo["identity_verified"] is True
    assert solo["shops"][0]["tax_reserve_auto_computed"] is True
    assert solo["consolidated_kpis"]["tax_reserve_total"] > 0
    assert len(solo["portfolio_leaves"]) == 1
    leaf = solo["portfolio_leaves"][0]
    assert leaf["merkle_proof"] == []
    assert leaf["leaf_hash"] == solo["portfolio_merkle_root"]
    assert solo["shop_rankings"][0]["margin_spread_bps"] == 0
    assert solo["shop_rankings"][0]["profit_share_pct"] == 100.0
    assert verify_portfolio_rollup(solo)["verified"] is True


def test_pure_sidecar_non_mutation_and_deterministic_reproducibility():
    shops = make_demo_portfolio(seed=42)
    rates = {"EUR": "1.100000", "GBP": "1.290000"}
    elims = [
        {
            "from_shop": "Atelier Berlin EU",
            "to_shop": "Northstar Goods US",
            "amount": "250.00",
            "currency": "EUR",
            "memo": "Sample transfer",
        }
    ]

    shops_snap = copy.deepcopy(shops)
    rates_snap = copy.deepcopy(rates)
    elims_snap = copy.deepcopy(elims)

    rep1 = consolidate_portfolio(
        shops,
        base_currency="USD",
        rates=rates,
        intercompany_eliminations=elims,
    )
    rep2 = consolidate_portfolio(
        shops,
        base_currency="USD",
        rates=rates,
        intercompany_eliminations=elims,
    )

    # Zero mutation of any caller input
    assert shops == shops_snap
    assert rates == rates_snap
    assert elims == elims_snap

    # Bit-for-bit reproducibility
    assert rep1 == rep2
    assert rep1["portfolio_merkle_root"] == rep2["portfolio_merkle_root"]

    # Input shop ordering invariance -> identical portfolio_merkle_root & consolidated KPIs
    shops_reversed = list(reversed(shops))
    rep_rev = consolidate_portfolio(
        shops_reversed,
        base_currency="USD",
        rates=rates,
        intercompany_eliminations=elims,
    )
    assert rep_rev["portfolio_merkle_root"] == rep1["portfolio_merkle_root"]
    assert rep_rev["portfolio_leaves"] == rep1["portfolio_leaves"]
    assert rep_rev["consolidated_kpis"] == rep1["consolidated_kpis"]
    assert rep_rev["shop_rankings"] == rep1["shop_rankings"]


def test_all_four_capital_allocation_tags_and_auto_tax_without_true_profit_key():
    # Deliberately omit kpis.true_profit on one shop to ensure auto tax reserve still derives it
    shops = [
        _minimal_shop("Alpha Scale", "USD", gmv=10000, fees=800, shipping=600, cogs=4200, money_at_risk=100),
        _minimal_shop("Beta Core", "EUR", gmv=8000, fees=800, shipping=700, cogs=4750, money_at_risk=100),
        _minimal_shop("Gamma Watch", "GBP", gmv=6000, fees=900, shipping=800, cogs=3300, money_at_risk=100),
        {
            "shop": "Delta Protect",
            "currency": "USD",
            "close": {
                "shop": "Delta Protect",
                "date": "2026-10-10",
                "kpis": {"gmv": 4000, "fees": 700, "shipping": 600, "cogs": 2900, "money_at_risk_usd": 300},
            },
        },
    ]
    rep = consolidate_portfolio(shops, base_currency="USD")
    assert rep["identity_verified"] is True
    assert verify_portfolio_rollup(rep)["verified"] is True

    tags_by_shop = {r["shop"]: r["capital_allocation_tag"] for r in rep["shop_rankings"]}
    assert tags_by_shop == {
        "Alpha Scale": "SCALE_WINNER",
        "Beta Core": "CORE_PERFORMER",
        "Gamma Watch": "MARGIN_WATCH",
        "Delta Protect": "CAPITAL_PROTECT",
    }

    # Verify auto-computed tax reserve for shop omitting kpis.true_profit (loss shop -> 0 tax, negative safe_to_spend)
    delta_row = next(s for s in rep["shops"] if s["shop"] == "Delta Protect")
    assert delta_row["tax_reserve_auto_computed"] is True
    assert delta_row["true_profit_base"] == -200.0
    assert delta_row["tax_reserve_base"] == 0.0


def test_terminal_and_markdown_renderers():
    shops = make_demo_portfolio(seed=42)
    elims = [
        {
            "from_shop": "Atelier Berlin EU",
            "to_shop": "Northstar Goods US",
            "amount": 400.0,
            "currency": "EUR",
            "memo": "EU-to-US inventory transfer",
        }
    ]
    rep = consolidate_portfolio(
        shops,
        base_currency="USD",
        intercompany_eliminations=elims,
        portfolio_name="Omni Brands Group",
    )

    term = render_portfolio_terminal(rep)
    assert "\x1b[" not in term  # ANSI-free
    assert "OMNI-ONE MULTI-SHOP PORTFOLIO CONSOLIDATION | Omni Brands Group" in term
    assert "INTERCOMPANY ELIMINATIONS" in term
    assert "EU-to-US inventory transfer" in term
    assert "SHOP RANKINGS & CAPITAL ALLOCATION" in term
    assert "Northstar Goods US" in term
    assert "Atelier Berlin EU" in term
    assert "Thames Studio UK" in term
    assert "SCALE_WINNER" in term
    assert "CONSOLIDATED DOUBLE-ENTRY LEDGER" in term
    assert "RFC-6962 PORTFOLIO MERKLE ROLL-UP" in term
    assert rep["portfolio_merkle_root"] in term

    md = render_portfolio_markdown(rep)
    assert "## Omni-One Multi-Shop Portfolio Consolidation: `Omni Brands Group`" in md
    assert "### Consolidated P&L & Cash Reserve (`USD`)" in md
    assert "### Intercompany Eliminations" in md
    assert "### Shop Rankings & Capital Allocation (`USD`)" in md
    assert "### Cross-Border Currency Exposure" in md
    assert "### Consolidated Double-Entry Ledger" in md
    assert "### RFC-6962 Portfolio Merkle Roll-Up" in md
    assert rep["portfolio_merkle_root"] in md
    assert "[fx:EUR->USD@" in md
    assert "[fx:GBP->USD@" in md

    # Also verify rendering without eliminations & in zero-decimal JPY
    rep_jpy = consolidate_portfolio(shops, base_currency="JPY", include_ledger=False)
    term_jpy = render_portfolio_terminal(rep_jpy)
    md_jpy = render_portfolio_markdown(rep_jpy)
    assert "Base Currency: JPY" in term_jpy
    assert "¥" in term_jpy
    assert "### Consolidated P&L & Cash Reserve (`JPY`)" in md_jpy
    assert "¥" in md_jpy


def test_input_validation_errors():
    shops = make_demo_portfolio(seed=42)

    with pytest.raises(ValueError, match="Unsupported currency"):
        consolidate_portfolio(shops, base_currency="XYZ")

    with pytest.raises(ValueError, match="Unsupported currency"):
        consolidate_portfolio([_minimal_shop("Bad CCY", "ZZZ", gmv=100, fees=10, shipping=5, cogs=30)])

    with pytest.raises(ValueError, match="non-negative"):
        consolidate_portfolio(
            shops,
            intercompany_eliminations=[{"from_shop": "A", "to_shop": "B", "amount": -50}],
        )

    with pytest.raises(ValueError, match="must be a list"):
        consolidate_portfolio("invalid")  # type: ignore[arg-type]


def test_randomized_property_invariants_across_multi_currency_portfolios():
    rng = random.Random(2026)
    currencies = ["USD", "EUR", "GBP", "CAD", "AUD", "JPY", "CNY", "CHF", "MXN", "SEK", "NZD", "SGD"]

    for trial in range(25):
        n_shops = rng.randint(1, 6)
        base_ccy = rng.choice(currencies)
        shops = []
        for i in range(n_shops):
            ccy = rng.choice(currencies)
            gmv = round(rng.uniform(500.0, 50000.0), 2)
            fees = round(gmv * rng.uniform(0.05, 0.20), 2)
            ship = round(gmv * rng.uniform(0.04, 0.18), 2)
            cogs = round(gmv * rng.uniform(0.25, 0.70), 2)
            risk = round(rng.uniform(0.0, 500.0), 2)
            shops.append(
                _minimal_shop(
                    f"Brand-{trial}-{i}",
                    ccy,
                    gmv=gmv,
                    fees=fees,
                    shipping=ship,
                    cogs=cogs,
                    orders=rng.randint(10, 400),
                    money_at_risk=risk,
                )
            )

        elims = (
            [
                {
                    "from_shop": shops[0]["shop"],
                    "to_shop": shops[-1]["shop"],
                    "amount": round(rng.uniform(10.0, 300.0), 2),
                    "currency": rng.choice(currencies),
                    "memo": f"Transfer #{trial}",
                }
            ]
            if n_shops >= 2
            else []
        )

        rep = consolidate_portfolio(
            shops,
            base_currency=base_ccy,
            intercompany_eliminations=elims,
            include_ledger=True,
        )
        assert rep["identity_verified"] is True
        assert rep["identity_residual_minor"] == 0
        assert rep["consolidated_ledger"]["balanced"] is True
        assert (
            rep["consolidated_ledger"]["total_debits_cents"]
            == rep["consolidated_ledger"]["total_credits_cents"]
        )
        ver = verify_portfolio_rollup(rep)
        assert ver["verified"] is True, f"trial={trial} base={base_ccy}: {ver['summary']}"
