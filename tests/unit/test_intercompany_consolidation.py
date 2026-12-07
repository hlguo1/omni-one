"""Comprehensive unit tests for Multi-Entity Intercompany Elimination & ASC 830 FX Consolidation Engine."""
from __future__ import annotations

import ast
import copy
import math
import random
import re
import sys
from datetime import datetime
from decimal import Decimal
from pathlib import Path
from typing import Any

import pytest

from omni_one.core.proof import hash_leaf as vcp_hash_leaf
from omni_one.core.proof import hash_node as vcp_hash_node
from omni_one.core.proof import merkle_root as vcp_merkle_root
from omni_one.packs import intercompany_consolidation as ic
from omni_one.packs.intercompany_consolidation import (
    ALERT_CODES,
    CONSOLIDATION_STATUSES,
    ELIMINATION_CHART_OF_ACCOUNTS,
    SCHEMA_VERSION,
    consolidate_intercompany,
    demo_intercompany_payload,
    format_intercompany_markdown,
)

_HEX64_RE = re.compile(r"^[0-9a-f]{64}$")

_IS_LINES = (
    "revenue",
    "interco_revenue",
    "total_revenue",
    "cogs",
    "interco_cogs",
    "total_cogs",
    "gross_profit",
    "opex",
    "interco_opex",
    "total_opex",
    "operating_income",
    "interest_tax",
    "net_income",
)

_BS_LINES = (
    "cash",
    "accounts_receivable",
    "interco_receivable",
    "inventory",
    "fixed_assets",
    "reconciling_interco_suspense",
    "total_assets",
    "accounts_payable",
    "interco_payable",
    "interco_debt",
    "external_debt",
    "total_liabilities",
    "contributed_capital",
    "retained_earnings",
    "cta",
    "total_equity",
    "total_liabilities_and_equity",
)


def _assert_no_nonfinite_floats(obj: Any, path: str = "result") -> None:
    """Recursively assert no float anywhere in `obj` is NaN or Inf."""
    if isinstance(obj, float):
        assert math.isfinite(obj), f"Non-finite float at {path}: {obj!r}"
    elif isinstance(obj, dict):
        for k, v in obj.items():
            _assert_no_nonfinite_floats(v, f"{path}.{k}")
    elif isinstance(obj, (list, tuple)):
        for idx, item in enumerate(obj):
            _assert_no_nonfinite_floats(item, f"{path}[{idx}]")


def _make_balanced_entity(
    entity_id: str,
    *,
    name: str | None = None,
    currency: str = "USD",
    avg_fx: float = 1.0,
    closing_fx: float = 1.0,
    historical_fx: float = 1.0,
    revenue: float = 100000.0,
    interco_revenue: float = 0.0,
    cogs: float = 40000.0,
    interco_cogs: float = 0.0,
    opex: float = 30000.0,
    interco_opex: float = 0.0,
    interest_tax: float = 10000.0,
    cash: float = 50000.0,
    accounts_receivable: float = 20000.0,
    interco_receivable: float = 0.0,
    inventory: float = 30000.0,
    fixed_assets: float = 100000.0,
    accounts_payable: float = 30000.0,
    interco_payable: float = 0.0,
    interco_debt: float = 0.0,
    external_debt: float = 50000.0,
    contributed_capital: float = 80000.0,
    retained_earnings: float | None = None,
) -> dict[str, Any]:
    """Build a strictly balanced local-currency entity dict (plugging retained_earnings if omitted)."""
    total_assets = (
        Decimal(str(cash))
        + Decimal(str(accounts_receivable))
        + Decimal(str(interco_receivable))
        + Decimal(str(inventory))
        + Decimal(str(fixed_assets))
    )
    total_liabs = (
        Decimal(str(accounts_payable))
        + Decimal(str(interco_payable))
        + Decimal(str(interco_debt))
        + Decimal(str(external_debt))
    )
    cc_dec = Decimal(str(contributed_capital))
    re_dec = (
        total_assets - total_liabs - cc_dec
        if retained_earnings is None
        else Decimal(str(retained_earnings))
    )
    return {
        "entity_id": entity_id,
        "name": name or entity_id,
        "functional_currency": currency,
        "avg_fx_rate": avg_fx,
        "closing_fx_rate": closing_fx,
        "historical_fx_rate": historical_fx,
        "income_statement": {
            "revenue": revenue,
            "interco_revenue": interco_revenue,
            "cogs": cogs,
            "interco_cogs": interco_cogs,
            "opex": opex,
            "interco_opex": interco_opex,
            "interest_tax": interest_tax,
        },
        "balance_sheet": {
            "cash": cash,
            "accounts_receivable": accounts_receivable,
            "interco_receivable": interco_receivable,
            "inventory": inventory,
            "fixed_assets": fixed_assets,
            "accounts_payable": accounts_payable,
            "interco_payable": interco_payable,
            "interco_debt": interco_debt,
            "external_debt": external_debt,
            "contributed_capital": contributed_capital,
            "retained_earnings": float(re_dec),
        },
    }


def _assert_all_5_invariants(result: dict[str, Any]) -> None:
    """Assert all 5 exact integer-cent consolidation mathematical invariants (0c drift)."""
    assert result["all_entities_balanced"] is True
    assert result["eliminations_balanced"] is True
    assert result["consolidated_balanced"] is True
    assert result["consolidation_conservation_verified"] is True
    assert result["cta_conservation_verified"] is True

    entities = result["entities"]
    elims = result["eliminations"]
    cons_is = result["consolidated_income_statement"]
    cons_bs = result["consolidated_balance_sheet"]

    # 1. Every entity balanced to 0c
    for ent in entities:
        assert ent["balanced"] is True
        assert ent["imbalance_cents"] == 0
        e_bs = ent["translated_balance_sheet"]
        assert e_bs["total_assets_cents"] == (
            e_bs["total_liabilities_cents"] + e_bs["total_equity_cents"]
        )

    # 2. Every elimination entry balanced DR == CR and aggregate DR == CR
    for entry in elims:
        assert entry["balanced"] is True
        assert entry["debits_cents"] == entry["credits_cents"]
        assert sum(ln["debit_cents"] for ln in entry["lines"]) == entry["debits_cents"]
        assert sum(ln["credit_cents"] for ln in entry["lines"]) == entry["credits_cents"]
    assert sum(e["debits_cents"] for e in elims) == result["total_elim_debits_cents"]
    assert sum(e["credits_cents"] for e in elims) == result["total_elim_credits_cents"]
    assert result["total_elim_debits_cents"] == result["total_elim_credits_cents"]

    # 3. Consolidated BS identity: Assets == Liabilities + Equity (0c drift)
    assert cons_bs["imbalance_cents"] == 0
    assert cons_bs["total_assets_cents"] == (
        cons_bs["total_liabilities_cents"] + cons_bs["total_equity_cents"]
    )

    # 4. Line-by-line conservation on EVERY IS & BS line
    for line in _IS_LINES:
        ent_sum = sum(e["translated_income_statement"][f"{line}_cents"] for e in entities)
        elim_net = cons_is["elimination_cents"][line]
        assert ent_sum == cons_is["combined_cents"][line]
        assert ent_sum + elim_net == cons_is[f"{line}_cents"]
        assert cons_is["consolidated_cents"][line] == cons_is[f"{line}_cents"]

    for line in _BS_LINES:
        ent_sum = sum(e["translated_balance_sheet"][f"{line}_cents"] for e in entities)
        elim_net = cons_bs["elimination_cents"][line]
        assert ent_sum == cons_bs["combined_cents"][line]
        assert ent_sum + elim_net == cons_bs[f"{line}_cents"]
        assert cons_bs["consolidated_cents"][line] == cons_bs[f"{line}_cents"]

    # 5. CTA conservation
    assert cons_bs["cta_cents"] == sum(e["cta_cents"] for e in entities)
    assert result["total_cta_cents"] == cons_bs["cta_cents"]


# ---------------------------------------------------------------------------
# 1. Public API, Constants, Pure Stdlib & Hygiene Contract
# ---------------------------------------------------------------------------


def test_public_api_constants_and_exports() -> None:
    assert SCHEMA_VERSION == "interco-1.0"
    assert set(CONSOLIDATION_STATUSES) == {
        "CONSOLIDATED_CLEAN",
        "RECONCILIATION_ACTION_NEEDED",
        "UNBALANCED_ENTITY_ERROR",
    }
    assert set(ALERT_CODES) == {
        "IC_RECIPROCAL_MISMATCH",
        "UNREALIZED_INVENTORY_PROFIT",
        "FX_CTA_MATERIALITY",
        "UNBALANCED_SOURCE_ENTITY",
    }
    assert {"1150", "1190", "1200", "2150", "2550", "4150", "5000", "5150", "6150"} == set(
        ELIMINATION_CHART_OF_ACCOUNTS.keys()
    )
    assert {
        "SCHEMA_VERSION",
        "demo_intercompany_payload",
        "consolidate_intercompany",
        "format_intercompany_markdown",
    }.issubset(set(ic.__all__))


def test_pure_stdlib_only_zero_type_ignore_and_py310_utc_hygiene() -> None:
    src_path = Path(ic.__file__).resolve()
    src_text = src_path.read_text(encoding="utf-8")

    assert "type: ignore" not in src_text
    assert "datetime.UTC" not in src_text
    assert "utcnow" not in src_text

    tree = ast.parse(src_text)
    stdlib_names = set(sys.stdlib_module_names)
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                top = alias.name.split(".")[0]
                assert top in stdlib_names, f"Non-stdlib import: {alias.name}"
        elif isinstance(node, ast.ImportFrom) and node.module:
            top = node.module.split(".")[0]
            assert top in stdlib_names, f"Non-stdlib from-import: {node.module}"


def test_required_top_level_and_entity_contract_keys() -> None:
    res = consolidate_intercompany(demo=True)

    required_top = {
        "schema_version",
        "group_name",
        "reporting_currency",
        "period",
        "generated_at",
        "status",
        "summary",
        "summary_text",
        "entity_count",
        "entities",
        "eliminations",
        "total_eliminations_usd",
        "unrealized_inventory_profit_usd",
        "total_cta_usd",
        "consolidated_income_statement",
        "consolidated_balance_sheet",
        "mismatches",
        "alerts",
        "all_entities_balanced",
        "eliminations_balanced",
        "consolidated_balanced",
        "consolidation_conservation_verified",
        "cta_conservation_verified",
        "consolidation_merkle_root",
        "rendered_markdown",
    }
    assert required_top.issubset(res.keys())
    assert res["schema_version"] == "interco-1.0"
    assert isinstance(res["summary"], str) and len(res["summary"]) > 20
    assert isinstance(res["summary_text"], str) and len(res["summary_text"]) > 20
    assert isinstance(res["entity_count"], int) and res["entity_count"] == 3
    assert isinstance(res["total_eliminations_usd"], float)
    assert isinstance(res["unrealized_inventory_profit_usd"], float)
    assert isinstance(res["total_cta_usd"], float)
    assert isinstance(res["rendered_markdown"], str) and len(res["rendered_markdown"]) > 100
    assert _HEX64_RE.match(res["consolidation_merkle_root"])

    required_entity = {
        "entity_id",
        "name",
        "functional_currency",
        "avg_fx_rate",
        "closing_fx_rate",
        "historical_fx_rate",
        "cta_usd",
        "cta_cents",
        "translated_income_statement",
        "translated_balance_sheet",
        "balanced",
    }
    for ent in res["entities"]:
        assert required_entity.issubset(ent.keys())


def test_all_output_floats_are_finite_and_generated_at_is_utc_iso() -> None:
    res = consolidate_intercompany(demo=True)
    _assert_no_nonfinite_floats(res)
    dt = datetime.fromisoformat(res["generated_at"])
    assert dt.tzinfo is not None
    assert dt.utcoffset() is not None and dt.utcoffset().total_seconds() == 0


# ---------------------------------------------------------------------------
# 2. Demo 3-Entity Golden Consolidation Numbers
# ---------------------------------------------------------------------------


def test_demo_payload_structure_determinism_and_local_balance() -> None:
    p1 = demo_intercompany_payload()
    p2 = demo_intercompany_payload()
    assert p1 == p2
    assert p1 is not p2
    assert p1["group_name"] == "Omni-One Holdings Inc."
    assert p1["reporting_currency"] == "USD"
    assert p1["period"] == "2026-Q4"
    assert [e["entity_id"] for e in p1["entities"]] == ["US-OPCO", "UK-SUBCO", "IP-HOLDCO"]
    assert [p["pair_id"] for p in p1["intercompany_pairs"]] == ["IC-01", "IC-02", "IC-03", "IC-04"]

    # Every entity in demo fixture must balance locally to exact 0.00
    for ent in p1["entities"]:
        bs = ent["balance_sheet"]
        assets = sum(
            Decimal(str(bs[k]))
            for k in ("cash", "accounts_receivable", "interco_receivable", "inventory", "fixed_assets")
        )
        liabs = sum(
            Decimal(str(bs[k]))
            for k in ("accounts_payable", "interco_payable", "interco_debt", "external_debt")
        )
        eq = Decimal(str(bs["contributed_capital"])) + Decimal(str(bs["retained_earnings"]))
        assert assets == liabs + eq, f"Local imbalance in {ent['entity_id']}"


def test_demo_golden_entity_translations_and_cta() -> None:
    res = consolidate_intercompany(demo=True)
    by_id = {e["entity_id"]: e for e in res["entities"]}

    us = by_id["US-OPCO"]
    assert us["functional_currency"] == "USD"
    assert us["cta_cents"] == 0
    assert us["cta_usd"] == 0.0
    assert us["translated_income_statement"]["total_revenue_usd"] == 365000.0
    assert us["translated_income_statement"]["net_income_usd"] == 82000.0
    assert us["translated_balance_sheet"]["total_assets_usd"] == 405000.0
    assert us["translated_balance_sheet"]["total_liabilities_usd"] == 123000.0
    assert us["translated_balance_sheet"]["total_equity_usd"] == 282000.0

    uk = by_id["UK-SUBCO"]
    assert uk["functional_currency"] == "GBP"
    assert (uk["avg_fx_rate"], uk["closing_fx_rate"], uk["historical_fx_rate"]) == (1.27, 1.30, 1.22)
    assert uk["translated_income_statement"]["revenue_usd"] == 177800.0
    assert uk["translated_income_statement"]["interco_cogs_usd"] == 45000.0
    assert uk["translated_income_statement"]["net_income_usd"] == 35560.0
    assert uk["translated_balance_sheet"]["total_assets_usd"] == 244000.0
    assert uk["translated_balance_sheet"]["interco_payable_usd"] == 12000.0
    assert uk["translated_balance_sheet"]["interco_debt_usd"] == 50000.0
    assert uk["translated_balance_sheet"]["total_liabilities_usd"] == 101000.0
    assert uk["translated_balance_sheet"]["contributed_capital_usd"] == 85400.0
    assert uk["translated_balance_sheet"]["retained_earnings_usd"] == 50200.0
    assert uk["cta_cents"] == 740000
    assert uk["cta_usd"] == 7400.0
    assert uk["translated_balance_sheet"]["total_equity_usd"] == 143000.0

    ip = by_id["IP-HOLDCO"]
    assert ip["cta_cents"] == 0
    assert ip["translated_income_statement"]["total_revenue_usd"] == 24000.0
    assert ip["translated_income_statement"]["net_income_usd"] == 16000.0
    assert ip["translated_balance_sheet"]["total_assets_usd"] == 180000.0
    assert ip["translated_balance_sheet"]["total_liabilities_usd"] == 4000.0
    assert ip["translated_balance_sheet"]["total_equity_usd"] == 176000.0


def test_demo_golden_consolidated_income_statement() -> None:
    res = consolidate_intercompany(demo=True)
    comb = res["combined_income_statement"]
    cons = res["consolidated_income_statement"]

    assert comb["total_revenue_usd"] == 566800.0
    assert comb["interco_revenue_usd"] == 63000.0
    assert comb["total_cogs_usd"] == 200940.0
    assert comb["gross_profit_usd"] == 365860.0
    assert comb["total_opex_usd"] == 192920.0
    assert comb["operating_income_usd"] == 172940.0
    assert comb["net_income_usd"] == 133560.0

    assert cons["revenue_usd"] == 503800.0
    assert cons["interco_revenue_usd"] == 0.0
    assert cons["total_revenue_usd"] == 503800.0
    assert cons["cogs_usd"] == 160140.0
    assert cons["interco_cogs_usd"] == 0.0
    assert cons["total_cogs_usd"] == 160140.0
    assert cons["gross_profit_usd"] == 343660.0
    assert cons["opex_usd"] == 174920.0
    assert cons["interco_opex_usd"] == 0.0
    assert cons["total_opex_usd"] == 174920.0
    assert cons["operating_income_usd"] == 168740.0
    assert cons["interest_tax_usd"] == 39380.0
    assert cons["net_income_usd"] == 129360.0
    assert cons["gross_margin_pct"] == 68.21
    assert cons["operating_margin_pct"] == 33.49
    assert cons["net_margin_pct"] == 25.68


def test_demo_golden_consolidated_balance_sheet() -> None:
    res = consolidate_intercompany(demo=True)
    comb = res["combined_balance_sheet"]
    cons = res["consolidated_balance_sheet"]

    assert comb["total_assets_usd"] == 829000.0
    assert comb["total_liabilities_usd"] == 228000.0
    assert comb["total_equity_usd"] == 601000.0

    assert cons["cash_usd"] == 267600.0
    assert cons["accounts_receivable_usd"] == 92050.0
    assert cons["interco_receivable_usd"] == 0.0
    assert cons["inventory_usd"] == 135400.0
    assert cons["fixed_assets_usd"] == 267400.0
    assert cons["reconciling_interco_suspense_usd"] == 350.0
    assert cons["total_assets_usd"] == 762800.0

    assert cons["accounts_payable_usd"] == 75400.0
    assert cons["interco_payable_usd"] == 0.0
    assert cons["interco_debt_usd"] == 0.0
    assert cons["external_debt_usd"] == 90600.0
    assert cons["total_liabilities_usd"] == 166000.0

    assert cons["contributed_capital_usd"] == 355400.0
    assert cons["retained_earnings_usd"] == 234000.0
    assert cons["cta_usd"] == 7400.0
    assert cons["total_equity_usd"] == 596800.0
    assert cons["total_liabilities_and_equity_usd"] == 762800.0
    assert cons["imbalance_cents"] == 0


def test_demo_golden_eliminations_journal() -> None:
    res = consolidate_intercompany(demo=True)
    elims = {e["entry_id"]: e for e in res["eliminations"]}

    assert list(elims.keys()) == ["IC-01", "IC-01-UIP", "IC-02", "IC-03", "IC-03-SUSP", "IC-04"]
    assert elims["IC-01"]["debits_usd"] == 45000.0
    assert elims["IC-01-UIP"]["debits_usd"] == 4200.0
    assert elims["IC-02"]["debits_usd"] == 18000.0
    assert elims["IC-03"]["debits_usd"] == 12000.0
    assert elims["IC-03-SUSP"]["debits_usd"] == 350.0
    assert elims["IC-04"]["debits_usd"] == 50000.0

    assert res["total_eliminations_usd"] == 129550.0
    assert res["unrealized_inventory_profit_usd"] == 4200.0
    assert res["total_cta_usd"] == 7400.0


def test_demo_golden_alerts_mismatches_status_and_invariants() -> None:
    res = consolidate_intercompany(demo=True)
    _assert_all_5_invariants(res)

    assert res["status"] == "RECONCILIATION_ACTION_NEEDED"
    assert len(res["mismatches"]) == 1
    mm = res["mismatches"][0]
    assert mm["pair_id"] == "IC-03"
    assert mm["seller_amount_usd"] == 12350.0
    assert mm["buyer_amount_usd"] == 12000.0
    assert mm["matched_amount_usd"] == 12000.0
    assert mm["difference_usd"] == 350.0
    assert mm["resolution"] == "reclassified_to_interco_suspense"

    alert_codes = {a["code"] for a in res["alerts"]}
    assert alert_codes == {
        "UNREALIZED_INVENTORY_PROFIT",
        "IC_RECIPROCAL_MISMATCH",
        "FX_CTA_MATERIALITY",
    }


# ---------------------------------------------------------------------------
# 3. ASC 830 FX Translation & Exact CTA Plug (GBP, EUR, JPY, CAD)
# ---------------------------------------------------------------------------


def test_asc830_gbp_translation_and_exact_cta_economic_formula() -> None:
    ent = _make_balanced_entity(
        "UK-1",
        currency="GBP",
        avg_fx=1.27,
        closing_fx=1.30,
        historical_fx=1.22,
        revenue=100000.0,
        cogs=40000.0,
        opex=20000.0,
        interest_tax=10000.0,  # NI = £30,000
        cash=80000.0,
        accounts_receivable=20000.0,
        inventory=40000.0,
        fixed_assets=60000.0,  # Assets = £200,000
        accounts_payable=20000.0,
        external_debt=20000.0,  # Liabs = £40,000 -> Net Assets = £160,000
        contributed_capital=100000.0,  # Prior RE = £30,000, Ending RE = £60,000
    )
    res = consolidate_intercompany({"entities": [ent], "intercompany_pairs": []})
    _assert_all_5_invariants(res)
    uk = res["entities"][0]
    # Opening equity £130k * (1.30 - 1.22) = $10,400; NI £30k * (1.30 - 1.27) = $900 -> $11,300
    assert uk["cta_usd"] == 11300.0
    assert uk["translated_balance_sheet"]["total_assets_usd"] == 260000.0
    assert uk["translated_balance_sheet"]["total_liabilities_usd"] == 52000.0
    assert uk["translated_balance_sheet"]["contributed_capital_usd"] == 122000.0
    assert uk["translated_balance_sheet"]["retained_earnings_usd"] == 74700.0
    assert uk["translated_balance_sheet"]["total_equity_usd"] == 208000.0


def test_asc830_eur_translation_and_exact_positive_cta() -> None:
    ent = _make_balanced_entity(
        "DE-EUR",
        currency="EUR",
        avg_fx=1.08,
        closing_fx=1.10,
        historical_fx=1.05,
        revenue=100000.0,
        cogs=40000.0,
        opex=30000.0,
        interest_tax=10000.0,  # NI = €20,000
        cash=50000.0,
        accounts_receivable=20000.0,
        inventory=30000.0,
        fixed_assets=100000.0,  # Assets = €200,000
        accounts_payable=30000.0,
        external_debt=50000.0,  # Liabs = €80,000 -> Equity = €120,000
        contributed_capital=80000.0,  # Ending RE = €40,000, Prior RE = €20,000
    )
    res = consolidate_intercompany({"entities": [ent], "intercompany_pairs": []})
    _assert_all_5_invariants(res)
    # €100k * (1.10 - 1.05) + €20k * (1.10 - 1.08) = $5,000 + $400 = +$5,400.00
    assert res["total_cta_usd"] == 5400.0
    assert res["entities"][0]["translated_income_statement"]["net_income_usd"] == 21600.0


def test_asc830_jpy_translation_and_exact_negative_cta() -> None:
    ent = _make_balanced_entity(
        "JP-SUB",
        currency="JPY",
        avg_fx=0.0067,
        closing_fx=0.0065,
        historical_fx=0.0070,
        revenue=15000000.0,
        cogs=6000000.0,
        opex=4500000.0,
        interest_tax=1500000.0,  # NI = ¥3,000,000
        cash=10000000.0,
        accounts_receivable=4000000.0,
        inventory=6000000.0,
        fixed_assets=10000000.0,  # Assets = ¥30,000,000
        accounts_payable=5000000.0,
        external_debt=5000000.0,  # Liabs = ¥10,000,000 -> Equity = ¥20,000,000
        contributed_capital=12000000.0,  # Ending RE = ¥8,000,000, Prior RE = ¥5,000,000
    )
    res = consolidate_intercompany({"entities": [ent], "intercompany_pairs": []})
    _assert_all_5_invariants(res)
    # ¥17M * (0.0065 - 0.0070) + ¥3M * (0.0065 - 0.0067) = -$8,500 - $600 = -$9,100.00
    assert res["total_cta_usd"] == -9100.0
    assert res["entities"][0]["translated_balance_sheet"]["total_assets_usd"] == 195000.0
    assert res["entities"][0]["translated_income_statement"]["net_income_usd"] == 20100.0


def test_asc830_cad_translation_and_exact_negative_cta() -> None:
    ent = _make_balanced_entity(
        "CA-SUB",
        currency="CAD",
        avg_fx=0.73,
        closing_fx=0.72,
        historical_fx=0.75,
        revenue=120000.0,
        cogs=48000.0,
        opex=42000.0,
        interest_tax=10000.0,  # NI = C$20,000
        cash=40000.0,
        accounts_receivable=20000.0,
        inventory=25000.0,
        fixed_assets=65000.0,  # Assets = C$150,000
        accounts_payable=20000.0,
        external_debt=30000.0,  # Liabs = C$50,000 -> Equity = C$100,000
        contributed_capital=60000.0,  # Ending RE = C$40,000, Prior RE = C$20,000
    )
    res = consolidate_intercompany({"entities": [ent], "intercompany_pairs": []})
    _assert_all_5_invariants(res)
    # C$80k * (0.72 - 0.75) + C$20k * (0.72 - 0.73) = -$2,400 - $200 = -$2,600.00
    assert res["total_cta_usd"] == -2600.0


def test_five_currency_mixed_cta_conservation_exact_zero_drift() -> None:
    payload = {
        "entities": [
            _make_balanced_entity("US", currency="USD", avg_fx=1.0, closing_fx=1.0, historical_fx=1.0),
            _make_balanced_entity("UK", currency="GBP", avg_fx=1.27, closing_fx=1.30, historical_fx=1.22),
            _make_balanced_entity("EU", currency="EUR", avg_fx=1.08, closing_fx=1.10, historical_fx=1.05),
            _make_balanced_entity(
                "JP",
                currency="JPY",
                avg_fx=0.0067,
                closing_fx=0.0065,
                historical_fx=0.0070,
                revenue=15000000.0,
                cogs=6000000.0,
                opex=4500000.0,
                interest_tax=1500000.0,
                cash=10000000.0,
                accounts_receivable=4000000.0,
                inventory=6000000.0,
                fixed_assets=10000000.0,
                accounts_payable=5000000.0,
                external_debt=5000000.0,
                contributed_capital=12000000.0,
            ),
            _make_balanced_entity(
                "CA",
                currency="CAD",
                avg_fx=0.73,
                closing_fx=0.72,
                historical_fx=0.75,
                cash=40000.0,
                accounts_receivable=20000.0,
                inventory=25000.0,
                fixed_assets=65000.0,
                accounts_payable=20000.0,
                external_debt=30000.0,
                contributed_capital=60000.0,
            ),
        ],
        "intercompany_pairs": [],
    }
    res = consolidate_intercompany(payload)
    _assert_all_5_invariants(res)
    assert res["entity_count"] == 5
    ctas = {e["entity_id"]: e["cta_cents"] for e in res["entities"]}
    assert ctas["US"] == 0
    assert ctas["UK"] > 0
    assert ctas["EU"] > 0
    assert ctas["JP"] < 0
    assert ctas["CA"] < 0
    assert res["total_cta_cents"] == sum(ctas.values())


def test_fractional_penny_fx_rounding_absorbed_cleanly_into_cta() -> None:
    ent = _make_balanced_entity(
        "FX-ODD",
        currency="GBP",
        avg_fx=1.2737,
        closing_fx=1.3049,
        historical_fx=1.2213,
        revenue=123456.78,
        cogs=45678.91,
        opex=33333.33,
        interest_tax=7777.77,
        cash=54321.11,
        accounts_receivable=19876.54,
        inventory=23456.78,
        fixed_assets=87654.32,
        accounts_payable=12345.67,
        external_debt=43210.98,
        contributed_capital=75000.01,
    )
    res = consolidate_intercompany({"entities": [ent], "intercompany_pairs": []})
    _assert_all_5_invariants(res)
    assert res["status"] == "CONSOLIDATED_CLEAN"


def test_accumulated_deficit_net_loss_and_negative_interest_tax_benefit() -> None:
    ent = _make_balanced_entity(
        "LOSS-CO",
        currency="EUR",
        avg_fx=1.08,
        closing_fx=1.12,
        historical_fx=1.04,
        revenue=20000.0,
        cogs=18000.0,
        opex=25000.0,
        interest_tax=-3000.0,  # tax benefit / net interest income
        cash=15000.0,
        accounts_receivable=5000.0,
        inventory=10000.0,
        fixed_assets=20000.0,  # Assets = 50,000
        accounts_payable=10000.0,
        external_debt=30000.0,  # Liabs = 40,000 -> Equity = 10,000
        contributed_capital=35000.0,
        retained_earnings=-25000.0,  # Accumulated deficit!
    )
    res = consolidate_intercompany({"entities": [ent], "intercompany_pairs": []})
    _assert_all_5_invariants(res)
    # Local NI = 20k - 18k - 25k - (-3k) = -20k -> Translated @ 1.08 = -$21,600.00
    assert res["consolidated_income_statement"]["net_income_usd"] == -21600.0
    assert res["consolidated_balance_sheet"]["retained_earnings_usd"] < 0


def test_fx_cta_materiality_alert_thresholds() -> None:
    # Immaterial FX spread ($100 CTA on $500,000 equity = 0.02% < 1% and < $5,000) -> no alert
    immaterial_ent = _make_balanced_entity(
        "SMALL-FX",
        currency="EUR",
        avg_fx=1.0001,
        closing_fx=1.0002,
        historical_fx=1.0000,
        cash=500000.0,
        accounts_receivable=0.0,
        inventory=0.0,
        fixed_assets=0.0,
        accounts_payable=0.0,
        external_debt=0.0,
        contributed_capital=500000.0,
        revenue=10000.0,
        cogs=5000.0,
        opex=3000.0,
        interest_tax=2000.0,  # NI = 0
    )
    r_small = consolidate_intercompany({"entities": [immaterial_ent], "intercompany_pairs": []})
    _assert_all_5_invariants(r_small)
    assert r_small["total_cta_usd"] == 100.0
    assert all(a["code"] != "FX_CTA_MATERIALITY" for a in r_small["alerts"])

    # Material negative CTA (-$9,100) -> triggers FX_CTA_MATERIALITY
    jpy_ent = _make_balanced_entity(
        "JP-MAT",
        currency="JPY",
        avg_fx=0.0067,
        closing_fx=0.0065,
        historical_fx=0.0070,
        revenue=15000000.0,
        cogs=6000000.0,
        opex=4500000.0,
        interest_tax=1500000.0,
        cash=10000000.0,
        accounts_receivable=4000000.0,
        inventory=6000000.0,
        fixed_assets=10000000.0,
        accounts_payable=5000000.0,
        external_debt=5000000.0,
        contributed_capital=12000000.0,
    )
    r_mat = consolidate_intercompany({"entities": [jpy_ent], "intercompany_pairs": []})
    fx_alerts = [a for a in r_mat["alerts"] if a["code"] == "FX_CTA_MATERIALITY"]
    assert len(fx_alerts) == 1
    assert fx_alerts[0]["amount_usd"] == -9100.0


# ---------------------------------------------------------------------------
# 4. Zero-FX Single-Currency Holding Company & Clean Status
# ---------------------------------------------------------------------------


def test_zero_fx_single_currency_holding_company() -> None:
    parent = _make_balanced_entity(
        "PARENT",
        revenue=200000.0,
        interco_revenue=25000.0,
        cogs=80000.0,
        opex=50000.0,
        interest_tax=15000.0,
        interco_receivable=10000.0,
    )
    sub = _make_balanced_entity(
        "SUB",
        revenue=100000.0,
        cogs=20000.0,
        interco_cogs=25000.0,
        opex=25000.0,
        interest_tax=5000.0,
        interco_payable=10000.0,
    )
    payload = {
        "group_name": "Zero-FX Holdings",
        "entities": [parent, sub],
        "intercompany_pairs": [
            {
                "pair_id": "IC-INV",
                "pair_type": "inventory_sale",
                "seller_entity_id": "PARENT",
                "buyer_entity_id": "SUB",
                "amount_usd": 25000.0,
            },
            {
                "pair_id": "IC-ARAP",
                "pair_type": "ar_ap",
                "seller_entity_id": "PARENT",
                "buyer_entity_id": "SUB",
                "amount_usd": 10000.0,
            },
        ],
    }
    res = consolidate_intercompany(payload)
    _assert_all_5_invariants(res)
    assert res["status"] == "CONSOLIDATED_CLEAN"
    assert res["total_cta_cents"] == 0
    assert res["total_cta_usd"] == 0.0
    assert res["mismatches"] == []
    assert res["alerts"] == []
    assert res["consolidated_income_statement"]["total_revenue_usd"] == 300000.0
    assert res["consolidated_balance_sheet"]["interco_receivable_usd"] == 0.0
    assert res["consolidated_balance_sheet"]["interco_payable_usd"] == 0.0


def test_clean_zero_mismatch_demo_variant_gives_consolidated_clean() -> None:
    payload = demo_intercompany_payload()
    # Fix the $350 AR/AP mismatch on US OpCo: reduce interco_receivable by $350 and raise AR by $350
    us = payload["entities"][0]
    us["balance_sheet"]["interco_receivable"] = 12000.00
    us["balance_sheet"]["accounts_receivable"] = 53000.00
    payload["intercompany_pairs"][2]["seller_amount_local"] = 12000.00

    res = consolidate_intercompany(payload)
    _assert_all_5_invariants(res)
    assert res["status"] == "CONSOLIDATED_CLEAN"
    assert res["mismatches"] == []
    assert res["total_mismatch_usd"] == 0.0
    assert res["consolidated_balance_sheet"]["reconciling_interco_suspense_cents"] == 0
    assert all(a["code"] != "IC_RECIPROCAL_MISMATCH" for a in res["alerts"])
    # Informational CPA disclosures (UIP & CTA materiality) remain surfaced even on clean status
    assert {"UNREALIZED_INVENTORY_PROFIT", "FX_CTA_MATERIALITY"} == {
        a["code"] for a in res["alerts"]
    }


def test_single_entity_usd_passthrough() -> None:
    solo = _make_balanced_entity("SOLO-US", name="Solo US Brand LLC")
    res = consolidate_intercompany({"entities": [solo]})
    _assert_all_5_invariants(res)
    assert res["status"] == "CONSOLIDATED_CLEAN"
    assert res["entity_count"] == 1
    assert res["eliminations"] == []
    assert res["total_eliminations_usd"] == 0.0
    assert res["total_cta_usd"] == 0.0
    for line in _IS_LINES:
        assert (
            res["consolidated_income_statement"][f"{line}_cents"]
            == res["combined_income_statement"][f"{line}_cents"]
        )
    for line in _BS_LINES:
        assert (
            res["consolidated_balance_sheet"][f"{line}_cents"]
            == res["combined_balance_sheet"][f"{line}_cents"]
        )


def test_single_entity_foreign_currency_passthrough() -> None:
    solo_eur = _make_balanced_entity(
        "SOLO-EU", currency="EUR", avg_fx=1.09, closing_fx=1.11, historical_fx=1.05
    )
    res = consolidate_intercompany({"entities": [solo_eur], "intercompany_pairs": []})
    _assert_all_5_invariants(res)
    assert res["status"] == "CONSOLIDATED_CLEAN"
    assert res["total_cta_cents"] == res["entities"][0]["cta_cents"]
    assert res["total_cta_cents"] > 0


# ---------------------------------------------------------------------------
# 5. Exact Intercompany Elimination Mechanics
# ---------------------------------------------------------------------------


def test_inventory_sale_without_unrealized_profit_preserves_net_income() -> None:
    s = _make_balanced_entity("S", revenue=100000.0, interco_revenue=30000.0, cogs=50000.0)
    b = _make_balanced_entity("B", revenue=80000.0, cogs=10000.0, interco_cogs=30000.0)
    res = consolidate_intercompany(
        {
            "entities": [s, b],
            "intercompany_pairs": [
                {
                    "pair_id": "IC-1",
                    "pair_type": "inventory_sale",
                    "seller_entity_id": "S",
                    "buyer_entity_id": "B",
                    "amount_usd": 30000.0,
                }
            ],
        }
    )
    _assert_all_5_invariants(res)
    assert res["unrealized_inventory_profit_usd"] == 0.0
    assert res["consolidated_income_statement"]["net_income_cents"] == (
        res["combined_income_statement"]["net_income_cents"]
    )
    assert res["consolidated_income_statement"]["interco_revenue_cents"] == 0
    assert res["consolidated_income_statement"]["interco_cogs_cents"] == 0


def test_unrealized_inventory_profit_reduces_ni_inventory_and_retained_earnings_equally() -> None:
    s = _make_balanced_entity("S", revenue=100000.0, interco_revenue=40000.0, cogs=60000.0)
    b = _make_balanced_entity("B", revenue=90000.0, cogs=10000.0, interco_cogs=40000.0, inventory=25000.0)
    res = consolidate_intercompany(
        {
            "entities": [s, b],
            "intercompany_pairs": [
                {
                    "pair_id": "IC-UIP",
                    "pair_type": "inventory_sale",
                    "seller_entity_id": "S",
                    "buyer_entity_id": "B",
                    "amount_usd": 40000.0,
                    "unrealized_profit_usd": 3750.50,
                }
            ],
        }
    )
    _assert_all_5_invariants(res)
    uip_c = 375050
    assert res["unrealized_inventory_profit_cents"] == uip_c
    assert res["consolidated_income_statement"]["cogs_cents"] == (
        res["combined_income_statement"]["cogs_cents"] + uip_c
    )
    assert res["consolidated_income_statement"]["net_income_cents"] == (
        res["combined_income_statement"]["net_income_cents"] - uip_c
    )
    assert res["consolidated_balance_sheet"]["inventory_cents"] == (
        res["combined_balance_sheet"]["inventory_cents"] - uip_c
    )
    assert res["consolidated_balance_sheet"]["retained_earnings_cents"] == (
        res["combined_balance_sheet"]["retained_earnings_cents"] - uip_c
    )
    assert res["consolidated_balance_sheet"]["total_assets_cents"] == (
        res["combined_balance_sheet"]["total_assets_cents"] - uip_c
    )
    assert res["consolidated_balance_sheet"]["total_equity_cents"] == (
        res["combined_balance_sheet"]["total_equity_cents"] - uip_c
    )


def test_unrealized_profit_computed_from_ending_inventory_and_gross_margin_pct() -> None:
    s = _make_balanced_entity("S", interco_revenue=50000.0)
    b = _make_balanced_entity("B", interco_cogs=50000.0, inventory=20000.0)
    res = consolidate_intercompany(
        {
            "entities": [s, b],
            "intercompany_pairs": [
                {
                    "pair_id": "IC-GM",
                    "pair_type": "inventory_sale",
                    "seller_entity_id": "S",
                    "buyer_entity_id": "B",
                    "amount_usd": 50000.0,
                    "ending_interco_inventory_usd": 14000.0,
                    "gross_margin_pct": 32.5,
                }
            ],
        }
    )
    _assert_all_5_invariants(res)
    # 14,000 * 32.5% = $4,550.00
    assert res["unrealized_inventory_profit_usd"] == 4550.0


def test_unrealized_profit_local_currency_translated_at_seller_avg_fx() -> None:
    uk_seller = _make_balanced_entity(
        "UK-S", currency="GBP", avg_fx=1.25, closing_fx=1.28, historical_fx=1.20, interco_revenue=20000.0
    )
    us_buyer = _make_balanced_entity("US-B", interco_cogs=25000.0, inventory=30000.0)
    res = consolidate_intercompany(
        {
            "entities": [uk_seller, us_buyer],
            "intercompany_pairs": [
                {
                    "pair_id": "IC-FX-UIP",
                    "pair_type": "inventory_sale",
                    "seller_entity_id": "UK-S",
                    "buyer_entity_id": "US-B",
                    "seller_amount_local": 20000.0,
                    "buyer_amount_local": 25000.0,
                    "unrealized_profit_local": 2000.0,  # £2,000 * 1.25 = $2,500.00
                }
            ],
        }
    )
    _assert_all_5_invariants(res)
    assert res["unrealized_inventory_profit_usd"] == 2500.0
    assert res["status"] == "CONSOLIDATED_CLEAN"


def test_royalty_and_service_fee_elimination_conserves_operating_and_net_income() -> None:
    ip = _make_balanced_entity("IP", interco_revenue=22000.0)
    op = _make_balanced_entity("OP", interco_opex=22000.0)
    res = consolidate_intercompany(
        {
            "entities": [ip, op],
            "intercompany_pairs": [
                {
                    "pair_id": "IC-ROY",
                    "pair_type": "service_fee",
                    "seller_entity_id": "IP",
                    "buyer_entity_id": "OP",
                    "amount_usd": 22000.0,
                }
            ],
        }
    )
    _assert_all_5_invariants(res)
    assert res["consolidated_income_statement"]["interco_revenue_cents"] == 0
    assert res["consolidated_income_statement"]["interco_opex_cents"] == 0
    assert res["consolidated_income_statement"]["gross_profit_cents"] == (
        res["combined_income_statement"]["gross_profit_cents"] - 2200000
    )
    assert res["consolidated_income_statement"]["operating_income_cents"] == (
        res["combined_income_statement"]["operating_income_cents"]
    )
    assert res["consolidated_income_statement"]["net_income_cents"] == (
        res["combined_income_statement"]["net_income_cents"]
    )


def test_interco_loan_elimination_reduces_assets_and_liabilities_symmetrically() -> None:
    lender = _make_balanced_entity("LENDER", interco_receivable=75000.0)
    borrower = _make_balanced_entity("BORROWER", interco_debt=75000.0)
    res = consolidate_intercompany(
        {
            "entities": [lender, borrower],
            "intercompany_pairs": [
                {
                    "pair_id": "IC-LOAN",
                    "pair_type": "interco_loan",
                    "lender_entity_id": "LENDER",
                    "borrower_entity_id": "BORROWER",
                    "amount_usd": 75000.0,
                }
            ],
        }
    )
    _assert_all_5_invariants(res)
    assert res["status"] == "CONSOLIDATED_CLEAN"
    assert res["consolidated_balance_sheet"]["interco_receivable_cents"] == 0
    assert res["consolidated_balance_sheet"]["interco_debt_cents"] == 0
    assert res["consolidated_balance_sheet"]["total_assets_cents"] == (
        res["combined_balance_sheet"]["total_assets_cents"] - 7500000
    )
    assert res["consolidated_balance_sheet"]["total_liabilities_cents"] == (
        res["combined_balance_sheet"]["total_liabilities_cents"] - 7500000
    )


def test_ar_ap_matched_elimination_zero_suspense() -> None:
    a = _make_balanced_entity("A", interco_receivable=15000.0)
    b = _make_balanced_entity("B", interco_payable=15000.0)
    res = consolidate_intercompany(
        {
            "entities": [a, b],
            "intercompany_pairs": [
                {
                    "pair_id": "IC-ARAP",
                    "pair_type": "ar_ap",
                    "seller_entity_id": "A",
                    "buyer_entity_id": "B",
                    "amount_usd": 15000.0,
                }
            ],
        }
    )
    _assert_all_5_invariants(res)
    assert res["status"] == "CONSOLIDATED_CLEAN"
    assert res["consolidated_balance_sheet"]["reconciling_interco_suspense_cents"] == 0
    assert len(res["eliminations"]) == 1


def test_ar_ap_mismatch_ar_greater_than_ap_high_severity_alert() -> None:
    a = _make_balanced_entity("A", interco_receivable=15000.0)
    b = _make_balanced_entity("B", interco_payable=13500.0)
    res = consolidate_intercompany(
        {
            "entities": [a, b],
            "intercompany_pairs": [
                {
                    "pair_id": "IC-AR-HI",
                    "pair_type": "ar_ap",
                    "seller_entity_id": "A",
                    "buyer_entity_id": "B",
                    "seller_amount_usd": 15000.0,
                    "buyer_amount_usd": 13500.0,
                }
            ],
        }
    )
    _assert_all_5_invariants(res)
    assert res["status"] == "RECONCILIATION_ACTION_NEEDED"
    assert res["consolidated_balance_sheet"]["interco_receivable_cents"] == 0
    assert res["consolidated_balance_sheet"]["interco_payable_cents"] == 0
    assert res["consolidated_balance_sheet"]["reconciling_interco_suspense_usd"] == 1500.0
    mm_alert = next(al for al in res["alerts"] if al["code"] == "IC_RECIPROCAL_MISMATCH")
    assert mm_alert["severity"] == "high"
    assert mm_alert["amount_usd"] == 1500.0


def test_ar_ap_mismatch_ap_greater_than_ar_credit_suspense_balances_bs() -> None:
    a = _make_balanced_entity("A", interco_receivable=12000.0)
    b = _make_balanced_entity("B", interco_payable=12450.0)
    res = consolidate_intercompany(
        {
            "entities": [a, b],
            "intercompany_pairs": [
                {
                    "pair_id": "IC-AP-GT",
                    "pair_type": "ar_ap",
                    "seller_entity_id": "A",
                    "buyer_entity_id": "B",
                    "seller_amount_usd": 12000.0,
                    "buyer_amount_usd": 12450.0,
                }
            ],
        }
    )
    _assert_all_5_invariants(res)
    assert res["status"] == "RECONCILIATION_ACTION_NEEDED"
    assert res["consolidated_balance_sheet"]["interco_receivable_cents"] == 0
    assert res["consolidated_balance_sheet"]["interco_payable_cents"] == 0
    assert res["consolidated_balance_sheet"]["reconciling_interco_suspense_usd"] == -450.0
    assert res["mismatches"][0]["difference_usd"] == -450.0
    assert res["mismatches"][0]["abs_difference_usd"] == 450.0


def test_loan_reciprocal_mismatch_both_directions_balance_bs() -> None:
    for lender_amt, borrower_amt, expected_susp in [(50500.0, 50000.0, 500.0), (50000.0, 50750.0, -750.0)]:
        lender = _make_balanced_entity("L", interco_receivable=lender_amt)
        borrower = _make_balanced_entity("B", interco_debt=borrower_amt)
        res = consolidate_intercompany(
            {
                "entities": [lender, borrower],
                "intercompany_pairs": [
                    {
                        "pair_id": "IC-LOAN-MM",
                        "pair_type": "loan",
                        "seller_entity_id": "L",
                        "buyer_entity_id": "B",
                        "seller_amount_usd": lender_amt,
                        "buyer_amount_usd": borrower_amt,
                    }
                ],
            }
        )
        _assert_all_5_invariants(res)
        assert res["status"] == "RECONCILIATION_ACTION_NEEDED"
        assert res["consolidated_balance_sheet"]["reconciling_interco_suspense_usd"] == expected_susp
        assert res["consolidated_balance_sheet"]["interco_receivable_cents"] == 0
        assert res["consolidated_balance_sheet"]["interco_debt_cents"] == 0


def test_pnl_reciprocal_mismatch_eliminates_matched_and_preserves_bs_balance() -> None:
    s = _make_balanced_entity("S", interco_revenue=20000.0)
    b = _make_balanced_entity("B", interco_opex=19500.0)
    res = consolidate_intercompany(
        {
            "entities": [s, b],
            "intercompany_pairs": [
                {
                    "pair_id": "IC-PNL-MM",
                    "pair_type": "royalty",
                    "seller_entity_id": "S",
                    "buyer_entity_id": "B",
                    "seller_amount_usd": 20000.0,
                    "buyer_amount_usd": 19500.0,
                }
            ],
        }
    )
    _assert_all_5_invariants(res)
    assert res["status"] == "RECONCILIATION_ACTION_NEEDED"
    assert res["consolidated_income_statement"]["interco_revenue_usd"] == 500.0
    assert res["consolidated_income_statement"]["interco_opex_usd"] == 0.0
    assert res["mismatches"][0]["resolution"] == "retained_uneliminated_pnl_variance"
    assert res["mismatches"][0]["difference_usd"] == 500.0


# ---------------------------------------------------------------------------
# 6. Conservation, Independent Journal Replay & Randomized Stress Proofs
# ---------------------------------------------------------------------------


def test_independent_journal_replay_reproduces_consolidation_deltas_to_zero_cents() -> None:
    res = consolidate_intercompany(demo=True)
    replayed_is: dict[str, int] = {k: 0 for k in _IS_LINES}
    replayed_bs: dict[str, int] = {k: 0 for k in _BS_LINES}

    for entry in res["eliminations"]:
        for leg in entry["lines"]:
            sign = 1 if leg["normal_balance"] == "debit" else -1
            delta = sign * (leg["debit_cents"] - leg["credit_cents"])
            if leg["statement"] == "income_statement":
                replayed_is[leg["line_item"]] += delta
            else:
                replayed_bs[leg["line_item"]] += delta

    replayed_is["total_revenue"] = replayed_is["revenue"] + replayed_is["interco_revenue"]
    replayed_is["total_cogs"] = replayed_is["cogs"] + replayed_is["interco_cogs"]
    replayed_is["gross_profit"] = replayed_is["total_revenue"] - replayed_is["total_cogs"]
    replayed_is["total_opex"] = replayed_is["opex"] + replayed_is["interco_opex"]
    replayed_is["operating_income"] = replayed_is["gross_profit"] - replayed_is["total_opex"]
    replayed_is["net_income"] = replayed_is["operating_income"] - replayed_is["interest_tax"]

    replayed_bs["retained_earnings"] += replayed_is["net_income"]
    replayed_bs["total_assets"] = sum(
        replayed_bs[k]
        for k in (
            "cash",
            "accounts_receivable",
            "interco_receivable",
            "inventory",
            "fixed_assets",
            "reconciling_interco_suspense",
        )
    )
    replayed_bs["total_liabilities"] = sum(
        replayed_bs[k] for k in ("accounts_payable", "interco_payable", "interco_debt", "external_debt")
    )
    replayed_bs["total_equity"] = (
        replayed_bs["contributed_capital"] + replayed_bs["retained_earnings"] + replayed_bs["cta"]
    )
    replayed_bs["total_liabilities_and_equity"] = (
        replayed_bs["total_liabilities"] + replayed_bs["total_equity"]
    )

    assert replayed_is == res["consolidated_income_statement"]["elimination_cents"]
    assert replayed_bs == res["consolidated_balance_sheet"]["elimination_cents"]


def test_zero_amount_pair_produces_no_empty_journal_entries() -> None:
    a = _make_balanced_entity("A")
    b = _make_balanced_entity("B")
    res = consolidate_intercompany(
        {
            "entities": [a, b],
            "intercompany_pairs": [
                {
                    "pair_id": "IC-ZERO",
                    "pair_type": "royalty",
                    "seller_entity_id": "A",
                    "buyer_entity_id": "B",
                    "amount_usd": 0.0,
                }
            ],
        }
    )
    _assert_all_5_invariants(res)
    assert res["eliminations"] == []
    assert res["total_eliminations_cents"] == 0
    assert res["status"] == "CONSOLIDATED_CLEAN"


def test_randomized_25_seed_multi_entity_multi_currency_stress_proof() -> None:
    currencies = [
        ("USD", 1.0, 1.0, 1.0),
        ("GBP", 1.27, 1.30, 1.22),
        ("EUR", 1.08, 1.11, 1.04),
        ("CAD", 0.73, 0.71, 0.76),
        ("JPY", 0.0067, 0.0065, 0.0071),
    ]
    for seed in range(1, 26):
        rng = random.Random(seed)
        n_ent = rng.randint(2, 5)
        entities = []
        for idx in range(n_ent):
            ccy, avg_r, cls_r, hist_r = currencies[idx % len(currencies)]
            scale = 100.0 if ccy == "JPY" else 1.0
            entities.append(
                _make_balanced_entity(
                    f"E-{idx}",
                    currency=ccy,
                    avg_fx=avg_r,
                    closing_fx=cls_r,
                    historical_fx=hist_r,
                    revenue=round(rng.uniform(50000, 300000) * scale, 2),
                    interco_revenue=round(rng.uniform(0, 30000) * scale, 2),
                    cogs=round(rng.uniform(20000, 100000) * scale, 2),
                    interco_cogs=round(rng.uniform(0, 20000) * scale, 2),
                    opex=round(rng.uniform(15000, 80000) * scale, 2),
                    interco_opex=round(rng.uniform(0, 15000) * scale, 2),
                    interest_tax=round(rng.uniform(-2000, 20000) * scale, 2),
                    cash=round(rng.uniform(30000, 150000) * scale, 2),
                    accounts_receivable=round(rng.uniform(10000, 50000) * scale, 2),
                    interco_receivable=round(rng.uniform(0, 40000) * scale, 2),
                    inventory=round(rng.uniform(20000, 80000) * scale, 2),
                    fixed_assets=round(rng.uniform(40000, 160000) * scale, 2),
                    accounts_payable=round(rng.uniform(10000, 40000) * scale, 2),
                    interco_payable=round(rng.uniform(0, 25000) * scale, 2),
                    interco_debt=round(rng.uniform(0, 40000) * scale, 2),
                    external_debt=round(rng.uniform(10000, 60000) * scale, 2),
                    contributed_capital=round(rng.uniform(50000, 150000) * scale, 2),
                )
            )
        pairs: list[dict[str, Any]] = []
        pair_types = ["inventory_sale", "royalty", "ar_ap", "loan"]
        for p_idx, ptype in enumerate(pair_types):
            s_idx = p_idx % n_ent
            b_idx = (p_idx + 1) % n_ent
            s_amt = round(rng.uniform(5000, 25000), 2)
            b_amt = s_amt if rng.random() > 0.4 else round(s_amt + rng.uniform(-500, 500), 2)
            b_amt = max(100.0, b_amt)
            pair: dict[str, Any] = {
                "pair_id": f"P-{seed}-{p_idx}",
                "pair_type": ptype,
                "seller_entity_id": f"E-{s_idx}",
                "buyer_entity_id": f"E-{b_idx}",
                "seller_amount_usd": s_amt,
                "buyer_amount_usd": b_amt,
            }
            if ptype == "inventory_sale":
                pair["unrealized_profit_usd"] = round(min(s_amt, b_amt) * rng.uniform(0.0, 0.25), 2)
            pairs.append(pair)

        res = consolidate_intercompany({"entities": entities, "intercompany_pairs": pairs})
        _assert_all_5_invariants(res)
        _assert_no_nonfinite_floats(res)


def test_zero_revenue_entity_produces_none_margins_not_nan() -> None:
    holdco = _make_balanced_entity(
        "SHELL",
        revenue=0.0,
        cogs=0.0,
        opex=1000.0,
        interest_tax=0.0,
    )
    res = consolidate_intercompany({"entities": [holdco]})
    _assert_all_5_invariants(res)
    cis = res["consolidated_income_statement"]
    assert cis["gross_margin_pct"] is None
    assert cis["operating_margin_pct"] is None
    assert cis["net_margin_pct"] is None
    _assert_no_nonfinite_floats(res)


def test_decimal_and_dollar_string_numeric_inputs_supported() -> None:
    ent = _make_balanced_entity("STR-CO")
    ent["income_statement"]["revenue"] = "$100,000.00"
    ent["balance_sheet"]["cash"] = Decimal("50000.00")
    res = consolidate_intercompany({"entities": [ent]})
    _assert_all_5_invariants(res)
    assert res["consolidated_income_statement"]["revenue_usd"] == 100000.0
    assert res["consolidated_balance_sheet"]["cash_usd"] == 50000.0


# ---------------------------------------------------------------------------
# 7. Input Immutability, Determinism & RFC-6962 Merkle Root Verification
# ---------------------------------------------------------------------------


def test_input_payload_never_mutated() -> None:
    payload = demo_intercompany_payload()
    snapshot = copy.deepcopy(payload)
    _ = consolidate_intercompany(payload)
    assert payload == snapshot


def test_determinism_and_merkle_root_stability_across_calls() -> None:
    r1 = consolidate_intercompany(demo=True)
    r2 = consolidate_intercompany(demo=True)
    assert r1["consolidation_merkle_root"] == r2["consolidation_merkle_root"]
    assert _HEX64_RE.match(r1["consolidation_merkle_root"])
    assert r1["consolidated_income_statement"] == r2["consolidated_income_statement"]
    assert r1["consolidated_balance_sheet"] == r2["consolidated_balance_sheet"]
    assert r1["eliminations"] == r2["eliminations"]
    assert r1["rendered_markdown"] == r2["rendered_markdown"]


def test_rfc6962_merkle_helpers_bit_for_bit_parity_with_core_vcp_proof() -> None:
    samples = ['{"a":1}', '{"b":2}', '{"c":3}', '{"d":4}', '{"e":5}']
    local_leaves = [ic._merkle_hash_leaf(s) for s in samples]
    vcp_leaves = [vcp_hash_leaf(s) for s in samples]
    assert local_leaves == vcp_leaves
    assert ic._merkle_hash_node(local_leaves[0], local_leaves[1]) == vcp_hash_node(
        vcp_leaves[0], vcp_leaves[1]
    )
    assert ic._compute_merkle_root(local_leaves) == vcp_merkle_root(vcp_leaves)
    # Verify domain separation: leaf hash != internal node hash on same 64 bytes
    assert ic._merkle_hash_leaf(b"\x01" * 64) != ic._merkle_hash_node("01" * 32, "01" * 32)


def test_merkle_root_avalanche_on_one_cent_mutation() -> None:
    base = demo_intercompany_payload()
    r_base = consolidate_intercompany(base)

    mutated = copy.deepcopy(base)
    # Shift 1 cent from cash to AR on US-OPCO (keeps BS balanced, changes 1c line composition)
    mutated["entities"][0]["balance_sheet"]["cash"] = 144999.99
    mutated["entities"][0]["balance_sheet"]["accounts_receivable"] = 52650.01
    r_mut = consolidate_intercompany(mutated)

    assert r_mut["consolidation_merkle_root"] != r_base["consolidation_merkle_root"]
    assert _HEX64_RE.match(r_mut["consolidation_merkle_root"])


def test_merkle_root_invariant_to_entity_and_pair_list_order() -> None:
    p1 = demo_intercompany_payload()
    p2 = copy.deepcopy(p1)
    p2["entities"] = list(reversed(p2["entities"]))
    p2["intercompany_pairs"] = list(reversed(p2["intercompany_pairs"]))

    r1 = consolidate_intercompany(p1)
    r2 = consolidate_intercompany(p2)
    assert r1["consolidation_merkle_root"] == r2["consolidation_merkle_root"]
    assert r1["consolidated_income_statement"] == r2["consolidated_income_statement"]
    assert r1["consolidated_balance_sheet"] == r2["consolidated_balance_sheet"]


def test_metadata_override_precedence() -> None:
    # Explicit non-default kwargs override demo payload metadata
    r1 = consolidate_intercompany(
        demo=True, group_name="Northstar Group Ltd.", reporting_currency="eur", period="2027-Q1"
    )
    assert r1["group_name"] == "Northstar Group Ltd."
    assert r1["reporting_currency"] == "EUR"
    assert r1["period"] == "2027-Q1"

    # Payload metadata respected when kwargs left at default
    payload = {
        "group_name": "Alpha Ventures Inc.",
        "reporting_currency": "USD",
        "period": "2025-Q4",
        "entities": [_make_balanced_entity("A")],
    }
    r2 = consolidate_intercompany(payload)
    assert r2["group_name"] == "Alpha Ventures Inc."
    assert r2["period"] == "2025-Q4"


# ---------------------------------------------------------------------------
# 8. Unbalanced Source Entities & Malformed Input Error Handling
# ---------------------------------------------------------------------------


def test_unbalanced_usd_source_entity_flagged_never_hidden_in_cta() -> None:
    bad = _make_balanced_entity("BAD-US", cash=50500.0, retained_earnings=40000.0)
    good = _make_balanced_entity("GOOD-US")
    res = consolidate_intercompany({"entities": [bad, good], "intercompany_pairs": []})

    assert res["status"] == "UNBALANCED_ENTITY_ERROR"
    assert res["all_entities_balanced"] is False
    assert res["consolidated_balanced"] is False
    assert res["eliminations_balanced"] is True
    assert res["consolidation_conservation_verified"] is True
    assert res["cta_conservation_verified"] is True

    bad_out = next(e for e in res["entities"] if e["entity_id"] == "BAD-US")
    assert bad_out["local_balanced"] is False
    assert bad_out["balanced"] is False
    assert bad_out["cta_cents"] == 0  # Imbalance MUST NOT be hidden inside CTA!
    assert bad_out["imbalance_usd"] == 500.0
    assert res["consolidated_balance_sheet"]["imbalance_usd"] == 500.0

    unbal_alerts = [a for a in res["alerts"] if a["code"] == "UNBALANCED_SOURCE_ENTITY"]
    assert len(unbal_alerts) == 1
    assert unbal_alerts[0]["severity"] == "critical"
    assert unbal_alerts[0]["entity_id"] == "BAD-US"


def test_unbalanced_foreign_source_entity_exposes_translated_imbalance() -> None:
    bad_uk = _make_balanced_entity(
        "BAD-UK",
        currency="GBP",
        avg_fx=1.27,
        closing_fx=1.30,
        historical_fx=1.22,
        cash=51000.0,  # £1,000 excess asset -> $1,300 translated imbalance
        retained_earnings=40000.0,
    )
    res = consolidate_intercompany({"entities": [bad_uk], "intercompany_pairs": []})
    assert res["status"] == "UNBALANCED_ENTITY_ERROR"
    assert res["all_entities_balanced"] is False
    assert res["consolidated_balanced"] is False
    assert res["entities"][0]["balanced"] is False
    assert res["entities"][0]["imbalance_usd"] == 1300.0
    assert any(a["code"] == "UNBALANCED_SOURCE_ENTITY" for a in res["alerts"])


def test_offsetting_unbalanced_entities_still_error() -> None:
    e1 = _make_balanced_entity("E1", cash=50100.0, retained_earnings=40000.0)  # +$100
    e2 = _make_balanced_entity("E2", cash=49900.0, retained_earnings=40000.0)  # -$100
    res = consolidate_intercompany({"entities": [e1, e2], "intercompany_pairs": []})
    assert res["all_entities_balanced"] is False
    assert res["consolidated_balanced"] is False
    assert res["status"] == "UNBALANCED_ENTITY_ERROR"
    assert sum(1 for a in res["alerts"] if a["code"] == "UNBALANCED_SOURCE_ENTITY") == 2


def test_error_none_payload_without_demo_flag() -> None:
    with pytest.raises(ValueError, match="consolidation_payload is required"):
        consolidate_intercompany(None, demo=False)


def test_error_non_dict_payload() -> None:
    with pytest.raises(ValueError, match="must be a dict"):
        consolidate_intercompany(["not", "a", "dict"])  # type: ignore[arg-type]


def test_error_missing_or_empty_entities() -> None:
    with pytest.raises(ValueError, match="non-empty list"):
        consolidate_intercompany({})
    with pytest.raises(ValueError, match="non-empty list"):
        consolidate_intercompany({"entities": []})
    with pytest.raises(ValueError, match="non-empty list"):
        consolidate_intercompany({"entities": "bad"})


def test_error_missing_or_duplicate_entity_id() -> None:
    with pytest.raises(ValueError, match="entity_id is required"):
        consolidate_intercompany({"entities": [{"name": "No ID"}]})
    e = _make_balanced_entity("DUP")
    with pytest.raises(ValueError, match="Duplicate entity_id"):
        consolidate_intercompany({"entities": [e, copy.deepcopy(e)]})


@pytest.mark.parametrize("bad_fx", [0, -1.25, True, False, float("nan"), float("inf"), "abc"])
def test_error_invalid_fx_rate(bad_fx: Any) -> None:
    ent = _make_balanced_entity("BAD-FX")
    ent["closing_fx_rate"] = bad_fx
    with pytest.raises(ValueError):
        consolidate_intercompany({"entities": [ent]})


@pytest.mark.parametrize(
    "bad_val", [True, False, float("nan"), float("inf"), float("-inf"), "not-a-num", -10.0]
)
def test_error_invalid_monetary_values(bad_val: Any) -> None:
    ent = _make_balanced_entity("BAD-NUM")
    ent["balance_sheet"]["cash"] = bad_val
    with pytest.raises(ValueError):
        consolidate_intercompany({"entities": [ent]})


def test_error_invalid_intercompany_pairs_container_and_duplicates() -> None:
    e1 = _make_balanced_entity("E1")
    e2 = _make_balanced_entity("E2")
    with pytest.raises(ValueError, match="must be a list"):
        consolidate_intercompany({"entities": [e1, e2], "intercompany_pairs": "bad"})
    with pytest.raises(ValueError, match="must be a dict"):
        consolidate_intercompany({"entities": [e1, e2], "intercompany_pairs": ["bad"]})
    pair = {
        "pair_id": "IC-1",
        "pair_type": "royalty",
        "seller_entity_id": "E1",
        "buyer_entity_id": "E2",
        "amount_usd": 1000.0,
    }
    with pytest.raises(ValueError, match="Duplicate pair_id"):
        consolidate_intercompany({"entities": [e1, e2], "intercompany_pairs": [pair, copy.deepcopy(pair)]})
    bad_type = dict(pair, pair_id="IC-2", pair_type="magic_transfer")
    with pytest.raises(ValueError, match="pair_type"):
        consolidate_intercompany({"entities": [e1, e2], "intercompany_pairs": [bad_type]})


def test_error_pair_unknown_entity_or_self_elimination() -> None:
    e1 = _make_balanced_entity("E1")
    with pytest.raises(ValueError, match="not found in entities"):
        consolidate_intercompany(
            {
                "entities": [e1],
                "intercompany_pairs": [
                    {
                        "pair_id": "IC-UNK",
                        "pair_type": "royalty",
                        "seller_entity_id": "E1",
                        "buyer_entity_id": "GHOST",
                        "amount_usd": 500.0,
                    }
                ],
            }
        )
    with pytest.raises(ValueError, match="against itself"):
        consolidate_intercompany(
            {
                "entities": [e1],
                "intercompany_pairs": [
                    {
                        "pair_id": "IC-SELF",
                        "pair_type": "royalty",
                        "seller_entity_id": "E1",
                        "buyer_entity_id": "E1",
                        "amount_usd": 500.0,
                    }
                ],
            }
        )


def test_error_invalid_unrealized_profit_values() -> None:
    e1 = _make_balanced_entity("E1", interco_revenue=10000.0)
    e2 = _make_balanced_entity("E2", interco_cogs=10000.0)
    # UIP exceeding matched sale
    with pytest.raises(ValueError, match="exceeds matched"):
        consolidate_intercompany(
            {
                "entities": [e1, e2],
                "intercompany_pairs": [
                    {
                        "pair_id": "IC-BIG-UIP",
                        "pair_type": "inventory_sale",
                        "seller_entity_id": "E1",
                        "buyer_entity_id": "E2",
                        "amount_usd": 10000.0,
                        "unrealized_profit_usd": 12000.0,
                    }
                ],
            }
        )
    # Negative UIP
    with pytest.raises(ValueError, match=">= 0"):
        consolidate_intercompany(
            {
                "entities": [e1, e2],
                "intercompany_pairs": [
                    {
                        "pair_id": "IC-NEG-UIP",
                        "pair_type": "inventory_sale",
                        "seller_entity_id": "E1",
                        "buyer_entity_id": "E2",
                        "amount_usd": 10000.0,
                        "unrealized_profit_usd": -100.0,
                    }
                ],
            }
        )
    # Gross margin > 100%
    with pytest.raises(ValueError, match="between 0 and 100"):
        consolidate_intercompany(
            {
                "entities": [e1, e2],
                "intercompany_pairs": [
                    {
                        "pair_id": "IC-BAD-GM",
                        "pair_type": "inventory_sale",
                        "seller_entity_id": "E1",
                        "buyer_entity_id": "E2",
                        "amount_usd": 10000.0,
                        "ending_interco_inventory_usd": 5000.0,
                        "gross_margin_pct": 125.0,
                    }
                ],
            }
        )


def test_error_non_dict_statement_containers() -> None:
    ent = _make_balanced_entity("BAD-STMT")
    ent["income_statement"] = "invalid"
    with pytest.raises(ValueError, match="income_statement must be a dict"):
        consolidate_intercompany({"entities": [ent]})

    ent2 = _make_balanced_entity("BAD-BS")
    ent2["balance_sheet"] = ["invalid"]
    with pytest.raises(ValueError, match="balance_sheet must be a dict"):
        consolidate_intercompany({"entities": [ent2]})


# ---------------------------------------------------------------------------
# 9. Markdown Renderer Checks
# ---------------------------------------------------------------------------


def test_markdown_renderer_demo_complete_sections_and_exact_values() -> None:
    res = consolidate_intercompany(demo=True)
    md = format_intercompany_markdown(res)
    assert md == res["rendered_markdown"]
    assert "## Omni-One Multi-Entity Intercompany Consolidation: Omni-One Holdings Inc." in md
    assert "### 1. Entity ASC 830 FX Translation & CTA Schedule" in md
    assert "### 2. Consolidated Income Statement Worksheet" in md
    assert "### 3. Consolidated Balance Sheet Worksheet" in md
    assert "### 4. Intercompany Elimination Journal" in md
    assert "### 5. Reciprocal Mismatches & CPA Audit Alerts" in md
    assert "$503,800.00" in md
    assert "$129,360.00" in md
    assert "$762,800.00" in md
    assert "$129,550.00" in md
    assert "+$7,400.00" in md
    assert "+$350.00" in md
    assert res["consolidation_merkle_root"] in md
    assert "IC_RECIPROCAL_MISMATCH" in md
    assert "UNREALIZED_INVENTORY_PROFIT" in md
    assert "FX_CTA_MATERIALITY" in md


def test_markdown_renderer_clean_status_and_zero_mismatches() -> None:
    a = _make_balanced_entity("A", interco_revenue=10000.0)
    b = _make_balanced_entity("B", interco_cogs=10000.0)
    res = consolidate_intercompany(
        {
            "entities": [a, b],
            "intercompany_pairs": [
                {
                    "pair_id": "IC-CLEAN",
                    "pair_type": "inventory_sale",
                    "seller_entity_id": "A",
                    "buyer_entity_id": "B",
                    "amount_usd": 10000.0,
                }
            ],
        }
    )
    md = res["rendered_markdown"]
    assert "`CONSOLIDATED_CLEAN`" in md
    assert "None (`$0.00`" in md
    assert "Entities PASS (`0c`)" in md
    assert "Consolidated BS PASS (`0c`)" in md


def test_markdown_renderer_zero_eliminations_message() -> None:
    res = consolidate_intercompany({"entities": [_make_balanced_entity("SOLO")]})
    assert "_No intercompany elimination entries posted._" in res["rendered_markdown"]


def test_markdown_renderer_escapes_pipes_and_newlines_in_tables() -> None:
    ent = _make_balanced_entity("ENT|1", name="Acme | Global\nSubCo")
    res = consolidate_intercompany(
        {"group_name": "HoldCo | Alpha\nGroup", "entities": [ent]}
    )
    md = res["rendered_markdown"]
    assert "HoldCo \\| Alpha Group" in md
    assert "Acme \\| Global SubCo" in md
    assert "ENT\\|1" in md


def test_markdown_renderer_resilient_on_empty_and_malformed_dicts() -> None:
    md_empty = format_intercompany_markdown({})
    assert "## Omni-One Multi-Entity Intercompany Consolidation:" in md_empty
    assert "_No intercompany elimination entries posted._" in md_empty

    md_partial = format_intercompany_markdown(
        {
            "entities": [{"entity_id": "X", "avg_fx_rate": "bad", "closing_fx_rate": None}],
            "consolidated_income_statement": {"gross_margin_pct": True, "net_income_usd": "bad"},
        }
    )
    assert "`X`" in md_partial
    assert "N/A" in md_partial
