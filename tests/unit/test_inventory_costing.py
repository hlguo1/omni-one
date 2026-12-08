"""Comprehensive unit tests for Deterministic ASC 330 Inventory Valuation & COGS Cost-Flow Auditor (`invcost-1.0`)."""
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
from omni_one.packs import inventory_costing as ic
from omni_one.packs.inventory_costing import (
    ALERT_CODES,
    ALERT_SEVERITIES,
    COSTING_METHODS,
    INVENTORY_CHART_OF_ACCOUNTS,
    INVENTORY_COSTING_STATUSES,
    SCHEMA_VERSION,
    TRANSACTION_TYPES,
    audit_inventory_costing,
    demo_inventory_costing_payload,
    format_inventory_costing_markdown,
)

_HEX64_RE = re.compile(r"^[0-9a-f]{64}$")

_REQUIRED_TOP_LEVEL_KEYS = {
    "schema_version",
    "shop_name",
    "period",
    "reporting_method",
    "generated_at",
    "status",
    "summary",
    "summary_text",
    "method_comparison",
    "lifo_reserve_usd",
    "lifo_reserve_cents",
    "lifo_tax_shield_usd",
    "reporting_summary",
    "skus",
    "journal_entries",
    "total_debits_usd",
    "total_credits_usd",
    "alerts",
    "gafs_conservation_verified",
    "unit_conservation_verified",
    "lifo_reserve_verified",
    "lcnrv_conservation_verified",
    "journal_balanced",
    "invcost_merkle_root",
    "rendered_markdown",
}

_REQUIRED_METHOD_COMPARISON_KEYS = {
    "opening_inventory_usd",
    "opening_inventory_cents",
    "purchases_usd",
    "purchases_cents",
    "gafs_usd",
    "gafs_cents",
    "cogs_usd",
    "cogs_cents",
    "gross_ending_inventory_usd",
    "gross_ending_inventory_cents",
    "lcnrv_writedown_usd",
    "lcnrv_writedown_cents",
    "net_ending_inventory_usd",
    "net_ending_inventory_cents",
}


def _assert_no_nonfinite_floats(obj: Any, path: str = "result") -> None:
    """Recursively assert that no float anywhere in `obj` is NaN or Inf."""
    if isinstance(obj, float):
        assert math.isfinite(obj), f"Non-finite float at {path}: {obj!r}"
    elif isinstance(obj, dict):
        for k, v in obj.items():
            _assert_no_nonfinite_floats(v, f"{path}.{k}")
    elif isinstance(obj, (list, tuple)):
        for idx, item in enumerate(obj):
            _assert_no_nonfinite_floats(item, f"{path}[{idx}]")


def _assert_all_invariants(res: dict[str, Any]) -> None:
    """Assert ALL 5 exact integer-cent ASC 330 mathematical conservation invariants (0c drift)."""
    assert res["gafs_conservation_verified"] is True
    assert res["unit_conservation_verified"] is True
    assert res["lifo_reserve_verified"] is True
    assert res["lcnrv_conservation_verified"] is True
    assert res["journal_balanced"] is True

    skus = res["skus"]
    comp = res["method_comparison"]

    # 1. Per-SKU exact conservation across ALL 3 methods
    for s in skus:
        assert s["gafs_conservation_verified"] is True
        assert s["unit_conservation_verified"] is True
        assert s["lifo_reserve_verified"] is True
        assert s["lcnrv_conservation_verified"] is True

        assert s["opening_units"] + s["purchased_units"] == s["gafs_units"]
        assert s["gafs_units"] == s["sold_units"] + s["ending_units"]
        assert s["ending_units"] >= 0
        assert s["opening_inventory_cents"] + s["purchases_cents"] == s["gafs_cents"]

        for method in COSTING_METHODS:
            m = s["methods"][method]
            assert m["cogs_cents"] + m["gross_ending_inventory_cents"] == s["gafs_cents"]
            assert m["lcnrv_writedown_cents"] >= 0
            assert m["net_ending_inventory_cents"] == (
                m["gross_ending_inventory_cents"] - m["lcnrv_writedown_cents"]
            )
            assert sum(ln["remaining_units"] for ln in m["ending_layers"]) == s["ending_units"]
            assert (
                sum(ln["remaining_value_cents"] for ln in m["ending_layers"])
                == m["gross_ending_inventory_cents"]
            )

        fifo_m = s["methods"]["FIFO"]
        lifo_m = s["methods"]["LIFO"]
        assert s["lifo_reserve_cents"] == (
            fifo_m["gross_ending_inventory_cents"] - lifo_m["gross_ending_inventory_cents"]
        )
        assert s["lifo_reserve_cents"] == (lifo_m["cogs_cents"] - fifo_m["cogs_cents"])

    # 2. Portfolio-level GAFS & LCNRV conservation across ALL 3 methods
    for method in COSTING_METHODS:
        mc = comp[method]
        assert mc["opening_inventory_cents"] == sum(s["opening_inventory_cents"] for s in skus)
        assert mc["purchases_cents"] == sum(s["purchases_cents"] for s in skus)
        assert mc["gafs_cents"] == mc["opening_inventory_cents"] + mc["purchases_cents"]
        assert mc["cogs_cents"] + mc["gross_ending_inventory_cents"] == mc["gafs_cents"]
        assert mc["net_ending_inventory_cents"] == (
            mc["gross_ending_inventory_cents"] - mc["lcnrv_writedown_cents"]
        )

    # 3. Portfolio-level LIFO Reserve duality
    fifo_tot = comp["FIFO"]
    lifo_tot = comp["LIFO"]
    assert res["lifo_reserve_cents"] == (
        fifo_tot["gross_ending_inventory_cents"] - lifo_tot["gross_ending_inventory_cents"]
    )
    assert res["lifo_reserve_cents"] == (lifo_tot["cogs_cents"] - fifo_tot["cogs_cents"])
    assert res["lifo_reserve_cents"] == sum(s["lifo_reserve_cents"] for s in skus)

    # 4. Balanced CPA journal (0c drift)
    entries = res["journal_entries"]
    sum_dr = sum(e["debit_cents"] for e in entries)
    sum_cr = sum(e["credit_cents"] for e in entries)
    assert sum_dr == sum_cr == res["total_debits_cents"] == res["total_credits_cents"]
    assert res["total_debits_usd"] == res["total_credits_usd"]


def _make_clean_payload() -> dict[str, Any]:
    """Return a healthy, low-inflation, zero-writedown inventory payload."""
    return {
        "shop_name": "Clean Roast Co",
        "period": "2026-Q4",
        "marginal_tax_rate_pct": 21.0,
        "skus": [
            {
                "sku": "SKU-FILTER-PACK",
                "name": "Unbleached Paper Filters (100ct)",
                "category": "Consumables",
                "est_selling_price_usd": 18.00,
                "selling_disposal_cost_usd": 2.00,
                "transactions": [
                    {"date": "2026-10-01", "type": "OPENING", "units": 100, "unit_cost_usd": 6.00},
                    {"date": "2026-11-01", "type": "PURCHASE", "units": 100, "unit_cost_usd": 6.00},
                    {"date": "2026-12-01", "type": "SALE", "units": 120},
                ],
            }
        ],
    }


# ---------------------------------------------------------------------------
# 1. Public API, Constants, Pure Stdlib & Python 3.10-3.12 Hygiene
# ---------------------------------------------------------------------------


def test_public_api_constants_and_exports() -> None:
    assert SCHEMA_VERSION == "invcost-1.0"
    assert COSTING_METHODS == ("FIFO", "LIFO", "WEIGHTED_AVERAGE")
    assert set(TRANSACTION_TYPES) == {"OPENING", "PURCHASE", "SALE"}
    assert set(INVENTORY_COSTING_STATUSES) == {"AUDIT_READY", "WRITEDOWN_ACTION_REQUIRED"}
    assert set(ALERT_CODES) == {
        "LCNRV_WRITEDOWN_REQUIRED",
        "LIFO_RESERVE_MATERIAL",
        "UNIT_COST_INFLATION_SPIKE",
        "ZERO_ENDING_STOCK",
    }
    assert set(ALERT_SEVERITIES) == {"CRITICAL", "HIGH", "MEDIUM", "INFO"}
    assert set(INVENTORY_CHART_OF_ACCOUNTS) == {"1200", "1210", "5000", "5150"}
    assert callable(demo_inventory_costing_payload)
    assert callable(audit_inventory_costing)
    assert callable(format_inventory_costing_markdown)


def test_stdlib_only_imports_ast() -> None:
    source_path = Path(ic.__file__)
    tree = ast.parse(source_path.read_text(encoding="utf-8"))
    stdlib_names = sys.stdlib_module_names
    allowed_internal = {"omni_one.core.exact_math"}
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                root_mod = alias.name.split(".")[0]
                assert root_mod in stdlib_names, f"Non-stdlib import: {alias.name}"
        elif isinstance(node, ast.ImportFrom) and node.module:
            root_mod = node.module.split(".")[0]
            assert (
                root_mod in stdlib_names or node.module in allowed_internal
            ), f"Non-stdlib from-import: {node.module}"


def test_no_deprecated_datetime_apis_and_no_type_ignore() -> None:
    source_text = Path(ic.__file__).read_text(encoding="utf-8")
    assert "datetime.UTC" not in source_text
    assert "utcnow(" not in source_text
    assert "type: ignore" not in source_text
    assert "timezone.utc" in source_text


def test_demo_payload_structure_and_fresh_copies() -> None:
    p1 = demo_inventory_costing_payload()
    p2 = demo_inventory_costing_payload()
    assert p1 == p2
    assert p1 is not p2
    assert p1["marginal_tax_rate_pct"] == 25.0
    assert [s["sku"] for s in p1["skus"]] == [
        "SKU-ESPRESSO-PRO",
        "SKU-CERAMIC-MUG",
        "SKU-GRINDER-MINI",
    ]
    p1["skus"][0]["sku"] = "MUTATED"
    assert demo_inventory_costing_payload()["skus"][0]["sku"] == "SKU-ESPRESSO-PRO"


def test_required_top_level_and_method_comparison_keys() -> None:
    res = audit_inventory_costing(demo=True)
    missing = _REQUIRED_TOP_LEVEL_KEYS - set(res.keys())
    assert not missing, f"Missing top-level keys: {missing}"
    assert res["schema_version"] == "invcost-1.0"
    assert res["deterministic"] is True
    assert res["offline"] is True
    assert res["free"] is True
    assert set(res["method_comparison"].keys()) == {"FIFO", "LIFO", "WEIGHTED_AVERAGE"}
    for method in COSTING_METHODS:
        m_missing = _REQUIRED_METHOD_COMPARISON_KEYS - set(res["method_comparison"][method].keys())
        assert not m_missing, f"Missing method_comparison[{method}] keys: {m_missing}"


def test_no_nonfinite_floats_in_demo_result() -> None:
    res = audit_inventory_costing(demo=True)
    _assert_no_nonfinite_floats(res)


# ---------------------------------------------------------------------------
# 2. Demo 3-SKU Golden Metrics & Per-SKU Valuation Verification
# ---------------------------------------------------------------------------


def test_demo_portfolio_gafs_and_unit_totals() -> None:
    res = audit_inventory_costing(demo=True)
    _assert_all_invariants(res)
    rs = res["reporting_summary"]
    assert rs["sku_count"] == 3
    assert rs["opening_units"] == 320
    assert rs["purchased_units"] == 620
    assert rs["gafs_units"] == 940
    assert rs["sold_units"] == 540
    assert rs["ending_units"] == 400
    assert rs["opening_inventory_cents"] == 1_104_000
    assert rs["opening_inventory_usd"] == 11_040.0
    assert rs["purchases_cents"] == 2_902_000
    assert rs["purchases_usd"] == 29_020.0
    assert rs["gafs_cents"] == 4_006_000
    assert rs["gafs_usd"] == 40_060.0


def test_demo_fifo_golden_metrics() -> None:
    res = audit_inventory_costing(demo=True)
    fifo = res["method_comparison"]["FIFO"]
    assert fifo["cogs_cents"] == 2_370_000
    assert fifo["cogs_usd"] == 23_700.0
    assert fifo["gross_ending_inventory_cents"] == 1_636_000
    assert fifo["gross_ending_inventory_usd"] == 16_360.0
    assert fifo["lcnrv_writedown_cents"] == 120_000
    assert fifo["lcnrv_writedown_usd"] == 1_200.0
    assert fifo["net_ending_inventory_cents"] == 1_516_000
    assert fifo["net_ending_inventory_usd"] == 15_160.0


def test_demo_lifo_golden_metrics() -> None:
    res = audit_inventory_costing(demo=True)
    lifo = res["method_comparison"]["LIFO"]
    assert lifo["cogs_cents"] == 2_559_500
    assert lifo["cogs_usd"] == 25_595.0
    assert lifo["gross_ending_inventory_cents"] == 1_446_500
    assert lifo["gross_ending_inventory_usd"] == 14_465.0
    assert lifo["lcnrv_writedown_cents"] == 80_000
    assert lifo["lcnrv_writedown_usd"] == 800.0
    assert lifo["net_ending_inventory_cents"] == 1_366_500
    assert lifo["net_ending_inventory_usd"] == 13_665.0


def test_demo_wac_golden_metrics() -> None:
    res = audit_inventory_costing(demo=True)
    wac = res["method_comparison"]["WEIGHTED_AVERAGE"]
    assert wac["cogs_cents"] == 2_460_737
    assert wac["cogs_usd"] == 24_607.37
    assert wac["gross_ending_inventory_cents"] == 1_545_263
    assert wac["gross_ending_inventory_usd"] == 15_452.63
    assert wac["lcnrv_writedown_cents"] == 100_800
    assert wac["lcnrv_writedown_usd"] == 1_008.0
    assert wac["net_ending_inventory_cents"] == 1_444_463
    assert wac["net_ending_inventory_usd"] == 14_444.63


def test_demo_sku_espresso_pro_3_methods_and_layers() -> None:
    res = audit_inventory_costing(demo=True)
    sku = next(s for s in res["skus"] if s["sku"] == "SKU-ESPRESSO-PRO")
    assert sku["opening_units"] == 40
    assert sku["purchased_units"] == 110
    assert sku["sold_units"] == 100
    assert sku["ending_units"] == 50
    assert sku["gafs_usd"] == 18_900.0
    assert sku["nrv_per_unit_usd"] == 200.0
    assert sku["total_nrv_usd"] == 10_000.0
    assert sku["unit_cost_inflation_pct"] == 27.27

    assert sku["methods"]["FIFO"]["cogs_usd"] == 11_900.0
    assert sku["methods"]["FIFO"]["gross_ending_inventory_usd"] == 7_000.0
    assert sku["methods"]["FIFO"]["lcnrv_writedown_usd"] == 0.0
    assert len(sku["methods"]["FIFO"]["ending_layers"]) == 1
    assert sku["methods"]["FIFO"]["ending_layers"][0]["lot_id"] == "LOT-ESP-P2"
    assert sku["methods"]["FIFO"]["ending_layers"][0]["remaining_units"] == 50

    assert sku["methods"]["LIFO"]["cogs_usd"] == 13_175.0
    assert sku["methods"]["LIFO"]["gross_ending_inventory_usd"] == 5_725.0
    assert len(sku["methods"]["LIFO"]["ending_layers"]) == 3
    assert [ln["remaining_units"] for ln in sku["methods"]["LIFO"]["ending_layers"]] == [40, 5, 5]

    assert sku["methods"]["WEIGHTED_AVERAGE"]["cogs_cents"] == 1_239_737
    assert sku["methods"]["WEIGHTED_AVERAGE"]["gross_ending_inventory_cents"] == 650_263
    assert sku["lifo_reserve_usd"] == 1_275.0


def test_demo_sku_ceramic_mug_lcnrv_writedown_all_3_methods() -> None:
    res = audit_inventory_costing(demo=True)
    sku = next(s for s in res["skus"] if s["sku"] == "SKU-CERAMIC-MUG")
    assert sku["opening_units"] == 200
    assert sku["purchased_units"] == 300
    assert sku["sold_units"] == 260
    assert sku["ending_units"] == 240
    assert sku["nrv_per_unit_usd"] == 11.0
    assert sku["total_nrv_usd"] == 2_640.0

    # FIFO: 240 @ $16 = $3,840 -> write-down $1,200 -> net $2,640
    assert sku["methods"]["FIFO"]["cogs_usd"] == 3_760.0
    assert sku["methods"]["FIFO"]["gross_ending_inventory_usd"] == 3_840.0
    assert sku["methods"]["FIFO"]["lcnrv_writedown_usd"] == 1_200.0
    assert sku["methods"]["FIFO"]["net_ending_inventory_usd"] == 2_640.0

    # LIFO: 200 @ $14 + 40 @ $16 = $3,440 -> write-down $800 -> net $2,640
    assert sku["methods"]["LIFO"]["cogs_usd"] == 4_160.0
    assert sku["methods"]["LIFO"]["gross_ending_inventory_usd"] == 3_440.0
    assert sku["methods"]["LIFO"]["lcnrv_writedown_usd"] == 800.0
    assert sku["methods"]["LIFO"]["net_ending_inventory_usd"] == 2_640.0

    # WAC: 240 @ $15.20 = $3,648 -> write-down $1,008 -> net $2,640
    assert sku["methods"]["WEIGHTED_AVERAGE"]["cogs_usd"] == 3_952.0
    assert sku["methods"]["WEIGHTED_AVERAGE"]["gross_ending_inventory_usd"] == 3_648.0
    assert sku["methods"]["WEIGHTED_AVERAGE"]["lcnrv_writedown_usd"] == 1_008.0
    assert sku["methods"]["WEIGHTED_AVERAGE"]["net_ending_inventory_usd"] == 2_640.0


def test_demo_sku_grinder_mini_volatile_cost_3_methods() -> None:
    res = audit_inventory_costing(demo=True)
    sku = next(s for s in res["skus"] if s["sku"] == "SKU-GRINDER-MINI")
    assert sku["opening_units"] == 80
    assert sku["purchased_units"] == 210
    assert sku["sold_units"] == 180
    assert sku["ending_units"] == 110
    assert sku["gafs_usd"] == 13_560.0
    assert sku["nrv_per_unit_usd"] == 75.0
    assert sku["total_nrv_usd"] == 8_250.0

    assert sku["methods"]["FIFO"]["cogs_usd"] == 8_040.0
    assert sku["methods"]["FIFO"]["gross_ending_inventory_usd"] == 5_520.0
    assert sku["methods"]["FIFO"]["lcnrv_writedown_usd"] == 0.0
    assert [ln["remaining_units"] for ln in sku["methods"]["FIFO"]["ending_layers"]] == [20, 90]

    assert sku["methods"]["LIFO"]["cogs_usd"] == 8_260.0
    assert sku["methods"]["LIFO"]["gross_ending_inventory_usd"] == 5_300.0
    assert [ln["remaining_units"] for ln in sku["methods"]["LIFO"]["ending_layers"]] == [80, 10, 20]

    assert sku["methods"]["WEIGHTED_AVERAGE"]["cogs_usd"] == 8_258.0
    assert sku["methods"]["WEIGHTED_AVERAGE"]["gross_ending_inventory_usd"] == 5_302.0
    assert sku["lifo_reserve_usd"] == 220.0


def test_demo_lifo_reserve_duality_and_tax_shield() -> None:
    res = audit_inventory_costing(demo=True)
    assert res["lifo_reserve_cents"] == 189_500
    assert res["lifo_reserve_usd"] == 1_895.0
    assert res["lifo_tax_shield_cents"] == 47_375
    assert res["lifo_tax_shield_usd"] == 473.75
    assert res["lifo_reserve_verified"] is True
    assert (
        res["method_comparison"]["FIFO"]["gross_ending_inventory_cents"]
        - res["method_comparison"]["LIFO"]["gross_ending_inventory_cents"]
        == res["method_comparison"]["LIFO"]["cogs_cents"]
        - res["method_comparison"]["FIFO"]["cogs_cents"]
        == 189_500
    )


def test_demo_cpa_journal_fifo_balanced() -> None:
    res = audit_inventory_costing(demo=True)
    entries = res["journal_entries"]
    assert len(entries) == 4
    by_acct = {e["account_code"]: e for e in entries}
    assert by_acct["5000"]["debit_cents"] == 2_370_000
    assert by_acct["5000"]["credit_cents"] == 0
    assert by_acct["1200"]["credit_cents"] == 2_370_000
    assert by_acct["1200"]["debit_cents"] == 0
    assert by_acct["5150"]["debit_cents"] == 120_000
    assert by_acct["5150"]["credit_cents"] == 0
    assert by_acct["1210"]["credit_cents"] == 120_000
    assert by_acct["1210"]["debit_cents"] == 0
    assert res["total_debits_cents"] == 2_490_000
    assert res["total_credits_cents"] == 2_490_000
    assert res["total_debits_usd"] == 24_900.0
    assert res["total_credits_usd"] == 24_900.0
    assert res["journal_balanced"] is True


def test_demo_status_and_alerts() -> None:
    res = audit_inventory_costing(demo=True)
    assert res["status"] == "WRITEDOWN_ACTION_REQUIRED"
    codes = {a["code"] for a in res["alerts"]}
    assert codes == {
        "LCNRV_WRITEDOWN_REQUIRED",
        "LIFO_RESERVE_MATERIAL",
        "UNIT_COST_INFLATION_SPIKE",
    }
    assert "ZERO_ENDING_STOCK" not in codes
    wd_alert = next(a for a in res["alerts"] if a["code"] == "LCNRV_WRITEDOWN_REQUIRED")
    assert wd_alert["sku"] == "SKU-CERAMIC-MUG"
    assert wd_alert["amount_usd"] == 1_200.0
    assert wd_alert["severity"] == "CRITICAL"


# ---------------------------------------------------------------------------
# 3. Reporting Method Switching & Parameter Overrides
# ---------------------------------------------------------------------------


def test_reporting_method_switch_lifo_updates_journal_and_summary() -> None:
    res = audit_inventory_costing(demo=True, reporting_method="LIFO")
    _assert_all_invariants(res)
    assert res["reporting_method"] == "LIFO"
    assert res["reporting_summary"]["cogs_usd"] == 25_595.0
    assert res["reporting_summary"]["gross_ending_inventory_usd"] == 14_465.0
    assert res["reporting_summary"]["lcnrv_writedown_usd"] == 800.0
    assert res["reporting_summary"]["net_ending_inventory_usd"] == 13_665.0
    assert res["total_debits_usd"] == 26_395.0
    assert res["total_credits_usd"] == 26_395.0
    by_acct = {e["account_code"]: e for e in res["journal_entries"]}
    assert by_acct["5000"]["debit_usd"] == 25_595.0
    assert by_acct["5150"]["debit_usd"] == 800.0


def test_reporting_method_switch_weighted_average_updates_journal_and_summary() -> None:
    res = audit_inventory_costing(demo=True, reporting_method="WEIGHTED_AVERAGE")
    _assert_all_invariants(res)
    assert res["reporting_method"] == "WEIGHTED_AVERAGE"
    assert res["reporting_summary"]["cogs_usd"] == 24_607.37
    assert res["reporting_summary"]["gross_ending_inventory_usd"] == 15_452.63
    assert res["reporting_summary"]["lcnrv_writedown_usd"] == 1_008.0
    assert res["reporting_summary"]["net_ending_inventory_usd"] == 14_444.63
    assert res["total_debits_usd"] == 25_615.37
    assert res["total_credits_usd"] == 25_615.37
    for s in res["skus"]:
        assert len(s["ending_layers"]) == 1
        assert s["ending_layers"][0]["source_type"] == "WEIGHTED_AVERAGE_POOL"


def test_reporting_method_aliases_and_case_insensitivity() -> None:
    r_fifo = audit_inventory_costing(demo=True, reporting_method="fifo")
    r_lifo = audit_inventory_costing(demo=True, reporting_method="  Lifo ")
    r_wac = audit_inventory_costing(demo=True, reporting_method="wac")
    r_wac_full = audit_inventory_costing(demo=True, reporting_method="weighted_average")
    assert r_fifo["reporting_method"] == "FIFO"
    assert r_lifo["reporting_method"] == "LIFO"
    assert r_wac["reporting_method"] == "WEIGHTED_AVERAGE"
    assert r_wac["invcost_merkle_root"] == r_wac_full["invcost_merkle_root"]


def test_method_comparison_invariant_across_reporting_method_switches() -> None:
    r_fifo = audit_inventory_costing(demo=True, reporting_method="FIFO")
    r_lifo = audit_inventory_costing(demo=True, reporting_method="LIFO")
    r_wac = audit_inventory_costing(demo=True, reporting_method="WEIGHTED_AVERAGE")
    assert r_fifo["method_comparison"] == r_lifo["method_comparison"] == r_wac["method_comparison"]
    assert r_fifo["lifo_reserve_cents"] == r_lifo["lifo_reserve_cents"] == r_wac["lifo_reserve_cents"]
    assert (
        r_fifo["lifo_tax_shield_cents"]
        == r_lifo["lifo_tax_shield_cents"]
        == r_wac["lifo_tax_shield_cents"]
    )


def test_payload_reporting_method_honored_and_overridden_by_kwarg() -> None:
    payload = _make_clean_payload()
    payload["reporting_method"] = "LIFO"
    r1 = audit_inventory_costing(payload)
    assert r1["reporting_method"] == "LIFO"
    r2 = audit_inventory_costing(payload, reporting_method="WEIGHTED_AVERAGE")
    assert r2["reporting_method"] == "WEIGHTED_AVERAGE"


def test_marginal_tax_rate_override_float_and_decimal() -> None:
    r0 = audit_inventory_costing(demo=True, marginal_tax_rate_pct=0.0)
    assert r0["lifo_tax_shield_cents"] == 0
    assert r0["lifo_tax_shield_usd"] == 0.0

    # 189,500 cents * 27.5% = 52,112.5 cents -> ROUND_HALF_UP = 52,113 cents ($521.13)
    r_half = audit_inventory_costing(demo=True, marginal_tax_rate_pct=Decimal("27.5"))
    assert r_half["lifo_tax_shield_cents"] == 52_113
    assert r_half["lifo_tax_shield_usd"] == 521.13


def test_shop_name_and_period_override_kwargs() -> None:
    res = audit_inventory_costing(demo=True, shop_name="Atlas Roasters LLC", period="2027-Q1")
    assert res["shop_name"] == "Atlas Roasters LLC"
    assert res["period"] == "2027-Q1"
    assert "Atlas Roasters LLC" in res["summary"]
    assert "2027-Q1" in res["summary"]


def test_status_switches_by_reporting_method_when_only_fifo_impairs() -> None:
    # Opening 10 @ $10, Purchase 10 @ $20, Sale 10 ->
    # FIFO ending: 10 @ $20 = $200; LIFO ending: 10 @ $10 = $100.
    # NRV = $15/unit -> Total NRV = $150.
    # FIFO has $50 write-down (WRITEDOWN_ACTION_REQUIRED), LIFO has $0 write-down (AUDIT_READY)!
    payload = {
        "skus": [
            {
                "sku": "SKU-SPLIT-NRV",
                "est_selling_price_usd": 17.00,
                "selling_disposal_cost_usd": 2.00,
                "transactions": [
                    {"date": "2026-10-01", "type": "OPENING", "units": 10, "unit_cost_usd": 10.00},
                    {"date": "2026-10-15", "type": "PURCHASE", "units": 10, "unit_cost_usd": 20.00},
                    {"date": "2026-11-01", "type": "SALE", "units": 10},
                ],
            }
        ]
    }
    r_fifo = audit_inventory_costing(payload, reporting_method="FIFO")
    r_lifo = audit_inventory_costing(payload, reporting_method="LIFO")
    _assert_all_invariants(r_fifo)
    _assert_all_invariants(r_lifo)
    assert r_fifo["status"] == "WRITEDOWN_ACTION_REQUIRED"
    assert r_fifo["reporting_summary"]["lcnrv_writedown_usd"] == 50.0
    assert r_lifo["status"] == "AUDIT_READY"
    assert r_lifo["reporting_summary"]["lcnrv_writedown_usd"] == 0.0
    assert len(r_lifo["journal_entries"]) == 2  # Only COGS DR/CR, no LCNRV lines


# ---------------------------------------------------------------------------
# 4. Perpetual Cost-Flow Edge Cases & Exact-Cent Math Guarantees
# ---------------------------------------------------------------------------


def test_single_lot_constant_price_equivalence_fifo_eq_lifo_eq_wac() -> None:
    payload = {
        "skus": [
            {
                "sku": "SKU-SINGLE",
                "est_selling_price_usd": 50.00,
                "selling_disposal_cost_usd": 5.00,
                "transactions": [
                    {"date": "2026-10-01", "type": "OPENING", "units": 100, "unit_cost_usd": 23.45},
                    {"date": "2026-10-20", "type": "SALE", "units": 37},
                    {"date": "2026-11-15", "type": "SALE", "units": 28},
                ],
            }
        ]
    }
    res = audit_inventory_costing(payload)
    _assert_all_invariants(res)
    fifo_m = res["method_comparison"]["FIFO"]
    lifo_m = res["method_comparison"]["LIFO"]
    wac_m = res["method_comparison"]["WEIGHTED_AVERAGE"]
    assert fifo_m["cogs_cents"] == lifo_m["cogs_cents"] == wac_m["cogs_cents"] == 65 * 2_345
    assert (
        fifo_m["gross_ending_inventory_cents"]
        == lifo_m["gross_ending_inventory_cents"]
        == wac_m["gross_ending_inventory_cents"]
        == 35 * 2_345
    )
    assert res["lifo_reserve_cents"] == 0


def test_multi_lot_constant_price_equivalence() -> None:
    res = audit_inventory_costing(_make_clean_payload())
    _assert_all_invariants(res)
    comp = res["method_comparison"]
    assert comp["FIFO"]["cogs_cents"] == comp["LIFO"]["cogs_cents"] == comp["WEIGHTED_AVERAGE"]["cogs_cents"] == 72_000
    assert (
        comp["FIFO"]["gross_ending_inventory_cents"]
        == comp["LIFO"]["gross_ending_inventory_cents"]
        == comp["WEIGHTED_AVERAGE"]["gross_ending_inventory_cents"]
        == 48_000
    )
    assert res["lifo_reserve_cents"] == 0


def test_full_stockout_to_zero_units_leaves_zero_value_under_wac_no_penny_dust() -> None:
    # Prime denominators (3, 7, 13) with repeating unit averages -> sell down to exact 0 units!
    payload = {
        "skus": [
            {
                "sku": "SKU-PRIME-STOCKOUT",
                "est_selling_price_usd": 30.00,
                "selling_disposal_cost_usd": 2.00,
                "transactions": [
                    {"date": "2026-10-01", "type": "OPENING", "units": 3, "unit_cost_usd": 10.00},
                    {"date": "2026-10-05", "type": "PURCHASE", "units": 4, "unit_cost_usd": 13.33},
                    {"date": "2026-10-10", "type": "SALE", "units": 2},
                    {"date": "2026-10-15", "type": "PURCHASE", "units": 6, "unit_cost_usd": 17.17},
                    {"date": "2026-10-20", "type": "SALE", "units": 3},
                    {"date": "2026-10-25", "type": "SALE", "units": 5},
                    {"date": "2026-10-30", "type": "SALE", "units": 3},
                ],
            }
        ]
    }
    res = audit_inventory_costing(payload, reporting_method="WEIGHTED_AVERAGE")
    _assert_all_invariants(res)
    expected_gafs_c = 3 * 1_000 + 4 * 1_333 + 6 * 1_717  # 3000 + 5332 + 10302 = 18634c ($186.34)
    for m in COSTING_METHODS:
        mc = res["method_comparison"][m]
        assert mc["ending_units"] == 0
        assert mc["gross_ending_inventory_cents"] == 0
        assert mc["gross_ending_inventory_usd"] == 0.0
        assert mc["net_ending_inventory_cents"] == 0
        assert mc["lcnrv_writedown_cents"] == 0
        assert mc["cogs_cents"] == expected_gafs_c
    assert res["lifo_reserve_cents"] == 0
    assert res["skus"][0]["ending_layers"] == []
    assert res["skus"][0]["ending_unit_cost_usd"] is None


def test_mid_period_stockout_then_repurchase_resets_wac_cleanly() -> None:
    payload = {
        "skus": [
            {
                "sku": "SKU-RESTOCK",
                "est_selling_price_usd": 50.00,
                "transactions": [
                    {"date": "2026-10-01", "type": "OPENING", "units": 3, "unit_cost_usd": 10.00},
                    {"date": "2026-10-02", "type": "PURCHASE", "units": 4, "unit_cost_usd": 13.33},
                    {"date": "2026-10-03", "type": "SALE", "units": 3},
                    {"date": "2026-10-04", "type": "SALE", "units": 4},  # exact 0 stockout!
                    {"date": "2026-11-01", "type": "PURCHASE", "units": 10, "unit_cost_usd": 25.00},
                    {"date": "2026-11-15", "type": "SALE", "units": 4},
                ],
            }
        ]
    }
    res = audit_inventory_costing(payload, reporting_method="WEIGHTED_AVERAGE")
    _assert_all_invariants(res)
    # After restock of 10 @ $25.00 and sale of 4, remaining 6 units MUST be exact 6 * $25.00 = $150.00
    for m in COSTING_METHODS:
        assert res["method_comparison"][m]["gross_ending_inventory_cents"] == 15_000
        assert res["method_comparison"][m]["cogs_cents"] == 3_000 + 5_332 + 10_000


def test_zero_sales_sku_zero_cogs_and_full_gafs_in_ending_inventory() -> None:
    payload = {
        "skus": [
            {
                "sku": "SKU-NO-SALES",
                "est_selling_price_usd": 100.00,
                "selling_disposal_cost_usd": 5.00,
                "transactions": [
                    {"date": "2026-10-01", "type": "OPENING", "units": 20, "unit_cost_usd": 30.00},
                    {"date": "2026-11-01", "type": "PURCHASE", "units": 30, "unit_cost_usd": 35.00},
                ],
            }
        ]
    }
    res = audit_inventory_costing(payload)
    _assert_all_invariants(res)
    assert res["status"] == "AUDIT_READY"
    assert res["journal_entries"] == []
    assert res["total_debits_cents"] == 0
    assert res["total_credits_cents"] == 0
    assert res["lifo_reserve_cents"] == 0
    for m in COSTING_METHODS:
        assert res["method_comparison"][m]["cogs_cents"] == 0
        assert res["method_comparison"][m]["gross_ending_inventory_cents"] == 165_000


def test_zero_sales_sku_still_triggers_lcnrv_writedown_and_balanced_journal() -> None:
    payload = {
        "skus": [
            {
                "sku": "SKU-OBSOLETE",
                "est_selling_price_usd": 12.00,
                "selling_disposal_cost_usd": 2.00,
                "transactions": [
                    {"date": "2026-10-01", "type": "OPENING", "units": 50, "unit_cost_usd": 20.00},
                ],
            }
        ]
    }
    res = audit_inventory_costing(payload)
    _assert_all_invariants(res)
    assert res["status"] == "WRITEDOWN_ACTION_REQUIRED"
    assert res["reporting_summary"]["cogs_cents"] == 0
    assert res["reporting_summary"]["lcnrv_writedown_cents"] == 50_000
    assert res["reporting_summary"]["net_ending_inventory_cents"] == 50_000
    assert len(res["journal_entries"]) == 2
    assert {e["account_code"] for e in res["journal_entries"]} == {"5150", "1210"}
    assert res["total_debits_cents"] == 50_000


def test_deflationary_environment_negative_lifo_reserve_and_duality() -> None:
    payload = {
        "marginal_tax_rate_pct": 25.0,
        "skus": [
            {
                "sku": "SKU-DEFLATION",
                "est_selling_price_usd": 150.00,
                "selling_disposal_cost_usd": 10.00,
                "transactions": [
                    {"date": "2026-10-01", "type": "OPENING", "units": 50, "unit_cost_usd": 100.00},
                    {"date": "2026-10-20", "type": "PURCHASE", "units": 50, "unit_cost_usd": 70.00},
                    {"date": "2026-11-15", "type": "SALE", "units": 60},
                ],
            }
        ],
    }
    res = audit_inventory_costing(payload)
    _assert_all_invariants(res)
    # FIFO COGS = 50*100 + 10*70 = 5700; FIFO End = 40*70 = 2800
    # LIFO COGS = 50*70 + 10*100 = 4500; LIFO End = 40*100 = 4000
    # LIFO Reserve = 2800 - 4000 = -1200 == 4500 - 5700!
    assert res["lifo_reserve_cents"] == -120_000
    assert res["lifo_reserve_usd"] == -1_200.0
    assert res["lifo_tax_shield_cents"] == -30_000
    assert res["lifo_tax_shield_usd"] == -300.0
    assert res["lifo_reserve_verified"] is True


def test_multiple_opening_inventory_layers_ordered_chronologically() -> None:
    payload = {
        "skus": [
            {
                "sku": "SKU-MULTI-OPEN",
                "est_selling_price_usd": 100.00,
                "transactions": [
                    {"date": "2026-09-20", "type": "OPENING", "lot_id": "OPEN-NEW", "units": 10, "unit_cost_usd": 30.00},
                    {"date": "2026-08-10", "type": "OPENING", "lot_id": "OPEN-OLD", "units": 10, "unit_cost_usd": 20.00},
                    {"date": "2026-10-05", "type": "SALE", "units": 10},
                ],
            }
        ]
    }
    res = audit_inventory_costing(payload)
    _assert_all_invariants(res)
    # FIFO consumes OPEN-OLD ($20) -> COGS $200, remaining OPEN-NEW ($300)
    assert res["method_comparison"]["FIFO"]["cogs_usd"] == 200.0
    assert res["method_comparison"]["FIFO"]["gross_ending_inventory_usd"] == 300.0
    # LIFO consumes OPEN-NEW ($30) -> COGS $300, remaining OPEN-OLD ($200)
    assert res["method_comparison"]["LIFO"]["cogs_usd"] == 300.0
    assert res["method_comparison"]["LIFO"]["gross_ending_inventory_usd"] == 200.0


def test_same_day_opening_purchase_sale_priority_ordering() -> None:
    # Even if listed out of order on the same date, OPENING -> PURCHASE -> SALE runs cleanly!
    payload = {
        "skus": [
            {
                "sku": "SKU-SAME-DAY",
                "transactions": [
                    {"date": "2026-10-01", "type": "SALE", "units": 15},
                    {"date": "2026-10-01", "type": "PURCHASE", "units": 10, "unit_cost_usd": 12.00},
                    {"date": "2026-10-01", "type": "OPENING", "units": 10, "unit_cost_usd": 10.00},
                ],
            }
        ]
    }
    res = audit_inventory_costing(payload)
    _assert_all_invariants(res)
    assert res["method_comparison"]["FIFO"]["cogs_usd"] == 160.0  # 10*$10 + 5*$12
    assert res["method_comparison"]["LIFO"]["cogs_usd"] == 170.0  # 10*$12 + 5*$10


def test_out_of_order_dated_transactions_sorted_chronologically() -> None:
    p_sorted = demo_inventory_costing_payload()
    p_shuffled = copy.deepcopy(p_sorted)
    p_shuffled["skus"][0]["transactions"] = list(reversed(p_shuffled["skus"][0]["transactions"]))
    r1 = audit_inventory_costing(p_sorted)
    r2 = audit_inventory_costing(p_shuffled)
    assert r1["method_comparison"] == r2["method_comparison"]
    assert r1["invcost_merkle_root"] == r2["invcost_merkle_root"]


def test_undated_transactions_preserve_sequence_order() -> None:
    payload = {
        "skus": [
            {
                "sku": "SKU-UNDATED",
                "transactions": [
                    {"type": "OPENING", "units": 10, "unit_cost_usd": 10.00},
                    {"type": "SALE", "units": 6},
                    {"type": "PURCHASE", "units": 10, "unit_cost_usd": 20.00},
                    {"type": "SALE", "units": 4},
                ],
            }
        ]
    }
    res = audit_inventory_costing(payload)
    _assert_all_invariants(res)
    # Sale 1 (6) must happen BEFORE Purchase (20), so LIFO consumes 6 @ $10 then 4 @ $20 = $140
    assert res["method_comparison"]["LIFO"]["cogs_usd"] == 140.0
    assert res["method_comparison"]["FIFO"]["cogs_usd"] == 100.0


def test_zero_cost_promotional_lot_handled_cleanly() -> None:
    payload = {
        "skus": [
            {
                "sku": "SKU-FREE-SAMPLE",
                "est_selling_price_usd": 5.00,
                "transactions": [
                    {"date": "2026-10-01", "type": "OPENING", "units": 50, "unit_cost_usd": 0.0},
                    {"date": "2026-10-15", "type": "SALE", "units": 20},
                ],
            }
        ]
    }
    res = audit_inventory_costing(payload)
    _assert_all_invariants(res)
    assert res["status"] == "AUDIT_READY"
    for m in COSTING_METHODS:
        assert res["method_comparison"][m]["cogs_cents"] == 0
        assert res["method_comparison"][m]["gross_ending_inventory_cents"] == 0


def test_total_cost_indivisible_by_units_conserves_exact_cents_across_layers() -> None:
    # 3 units bought for exact total $1.00 (100c -> 33.333...c/unit), sold 1 + 1 + 1 -> exact 100c total!
    payload = {
        "skus": [
            {
                "sku": "SKU-INDIVISIBLE",
                "transactions": [
                    {"date": "2026-10-01", "type": "PURCHASE", "units": 3, "total_cost_cents": 100},
                    {"date": "2026-10-02", "type": "SALE", "units": 1},
                    {"date": "2026-10-03", "type": "SALE", "units": 1},
                    {"date": "2026-10-04", "type": "SALE", "units": 1},
                ],
            }
        ]
    }
    res = audit_inventory_costing(payload)
    _assert_all_invariants(res)
    for m in COSTING_METHODS:
        assert res["method_comparison"][m]["cogs_cents"] == 100
        assert res["method_comparison"][m]["gross_ending_inventory_cents"] == 0


def test_empty_skus_and_empty_transactions_degenerate_cases() -> None:
    r_empty = audit_inventory_costing({"skus": []})
    _assert_all_invariants(r_empty)
    assert r_empty["status"] == "AUDIT_READY"
    assert r_empty["alerts"] == []
    assert r_empty["journal_entries"] == []
    assert _HEX64_RE.match(r_empty["invcost_merkle_root"])

    r_no_tx = audit_inventory_costing({"skus": [{"sku": "SKU-IDLE", "transactions": []}]})
    _assert_all_invariants(r_no_tx)
    assert r_no_tx["status"] == "AUDIT_READY"
    assert r_no_tx["alerts"] == []


# ---------------------------------------------------------------------------
# 5. ASC 330-10-35 LCNRV Valuation & Alert Engine Edge Cases
# ---------------------------------------------------------------------------


def test_lcnrv_nrv_clamped_to_zero_when_disposal_exceeds_selling_price() -> None:
    payload = {
        "skus": [
            {
                "sku": "SKU-NEGATIVE-NRV",
                "est_selling_price_usd": 5.00,
                "selling_disposal_cost_usd": 9.00,
                "transactions": [
                    {"date": "2026-10-01", "type": "OPENING", "units": 10, "unit_cost_usd": 12.00},
                ],
            }
        ]
    }
    res = audit_inventory_costing(payload)
    _assert_all_invariants(res)
    s = res["skus"][0]
    assert s["nrv_per_unit_cents"] == 0
    assert s["total_nrv_cents"] == 0
    assert s["lcnrv_writedown_cents"] == 12_000
    assert s["net_ending_inventory_cents"] == 0


def test_lcnrv_explicit_zero_selling_price_full_writedown() -> None:
    payload = {
        "skus": [
            {
                "sku": "SKU-SCRAP",
                "est_selling_price_usd": 0.0,
                "selling_disposal_cost_usd": 0.0,
                "transactions": [
                    {"date": "2026-10-01", "type": "OPENING", "units": 15, "unit_cost_usd": 8.00},
                ],
            }
        ]
    }
    res = audit_inventory_costing(payload)
    _assert_all_invariants(res)
    assert res["reporting_summary"]["lcnrv_writedown_cents"] == 12_000
    assert res["reporting_summary"]["net_ending_inventory_cents"] == 0
    assert res["status"] == "WRITEDOWN_ACTION_REQUIRED"


def test_lcnrv_direct_nrv_per_unit_and_nested_market_nrv_supported() -> None:
    p_direct = {
        "skus": [
            {
                "sku": "SKU-A",
                "nrv_per_unit_usd": 10.00,
                "transactions": [
                    {"date": "2026-10-01", "type": "OPENING", "units": 20, "unit_cost_usd": 15.00},
                ],
            }
        ]
    }
    p_nested = {
        "skus": [
            {
                "sku": "SKU-A",
                "market_nrv": {"est_selling_price_usd": 12.00, "selling_disposal_cost_usd": 2.00},
                "transactions": [
                    {"date": "2026-10-01", "type": "OPENING", "units": 20, "unit_cost_usd": 15.00},
                ],
            }
        ]
    }
    r1 = audit_inventory_costing(p_direct)
    r2 = audit_inventory_costing(p_nested)
    assert r1["reporting_summary"]["lcnrv_writedown_cents"] == 10_000
    assert r2["reporting_summary"]["lcnrv_writedown_cents"] == 10_000
    assert r1["skus"][0]["nrv_per_unit_cents"] == 1_000
    assert r2["skus"][0]["nrv_per_unit_cents"] == 1_000


def test_lcnrv_omitted_nrv_assumes_no_impairment() -> None:
    payload = {
        "skus": [
            {
                "sku": "SKU-NO-NRV",
                "transactions": [
                    {"date": "2026-10-01", "type": "OPENING", "units": 10, "unit_cost_usd": 25.00},
                ],
            }
        ]
    }
    res = audit_inventory_costing(payload)
    _assert_all_invariants(res)
    assert res["skus"][0]["nrv_provided"] is False
    assert res["skus"][0]["nrv_per_unit_cents"] is None
    assert res["reporting_summary"]["lcnrv_writedown_cents"] == 0
    assert res["status"] == "AUDIT_READY"


def test_lcnrv_exact_equality_no_writedown_audit_ready() -> None:
    payload = {
        "skus": [
            {
                "sku": "SKU-BREAKEVEN",
                "est_selling_price_usd": 25.00,
                "selling_disposal_cost_usd": 5.00,
                "transactions": [
                    {"date": "2026-10-01", "type": "OPENING", "units": 10, "unit_cost_usd": 20.00},
                ],
            }
        ]
    }
    res = audit_inventory_costing(payload)
    _assert_all_invariants(res)
    assert res["reporting_summary"]["lcnrv_writedown_cents"] == 0
    assert res["status"] == "AUDIT_READY"


def test_lcnrv_high_vs_critical_severity_threshold() -> None:
    # 10% impairment -> HIGH; 30% impairment -> CRITICAL
    p_high = {
        "skus": [
            {
                "sku": "SKU-MOD-WD",
                "nrv_per_unit_usd": 9.00,
                "transactions": [
                    {"date": "2026-10-01", "type": "OPENING", "units": 10, "unit_cost_usd": 10.00},
                ],
            }
        ]
    }
    p_crit = {
        "skus": [
            {
                "sku": "SKU-SEV-WD",
                "nrv_per_unit_usd": 7.00,
                "transactions": [
                    {"date": "2026-10-01", "type": "OPENING", "units": 10, "unit_cost_usd": 10.00},
                ],
            }
        ]
    }
    a_high = next(a for a in audit_inventory_costing(p_high)["alerts"] if a["code"] == "LCNRV_WRITEDOWN_REQUIRED")
    a_crit = next(a for a in audit_inventory_costing(p_crit)["alerts"] if a["code"] == "LCNRV_WRITEDOWN_REQUIRED")
    assert a_high["severity"] == "HIGH"
    assert a_crit["severity"] == "CRITICAL"


def test_alert_zero_ending_stock_fires_on_stockout_not_on_zero_activity() -> None:
    payload = {
        "skus": [
            {
                "sku": "SKU-SOLD-OUT",
                "transactions": [
                    {"date": "2026-10-01", "type": "OPENING", "units": 25, "unit_cost_usd": 10.00},
                    {"date": "2026-10-10", "type": "SALE", "units": 25},
                ],
            },
            {
                "sku": "SKU-NEVER-STOCKED",
                "transactions": [],
            },
        ]
    }
    res = audit_inventory_costing(payload)
    _assert_all_invariants(res)
    stockout_alerts = [a for a in res["alerts"] if a["code"] == "ZERO_ENDING_STOCK"]
    assert len(stockout_alerts) == 1
    assert stockout_alerts[0]["sku"] == "SKU-SOLD-OUT"
    assert res["reporting_summary"]["stockout_sku_count"] == 1


def test_alert_unit_cost_inflation_spike_medium_vs_high_vs_below_threshold() -> None:
    payload = {
        "skus": [
            {
                "sku": "SKU-INFL-10",
                "transactions": [
                    {"date": "2026-10-01", "type": "OPENING", "units": 10, "unit_cost_usd": 100.00},
                    {"date": "2026-11-01", "type": "PURCHASE", "units": 10, "unit_cost_usd": 110.00},
                ],
            },
            {
                "sku": "SKU-INFL-20",
                "transactions": [
                    {"date": "2026-10-01", "type": "OPENING", "units": 10, "unit_cost_usd": 100.00},
                    {"date": "2026-11-01", "type": "PURCHASE", "units": 10, "unit_cost_usd": 120.00},
                ],
            },
            {
                "sku": "SKU-INFL-30",
                "transactions": [
                    {"date": "2026-10-01", "type": "OPENING", "units": 10, "unit_cost_usd": 100.00},
                    {"date": "2026-11-01", "type": "PURCHASE", "units": 10, "unit_cost_usd": 130.00},
                ],
            },
        ]
    }
    res = audit_inventory_costing(payload)
    infl_alerts = {
        a["sku"]: a for a in res["alerts"] if a["code"] == "UNIT_COST_INFLATION_SPIKE"
    }
    assert "SKU-INFL-10" not in infl_alerts
    assert infl_alerts["SKU-INFL-20"]["severity"] == "MEDIUM"
    assert infl_alerts["SKU-INFL-30"]["severity"] == "HIGH"


def test_alert_lifo_reserve_material_deflationary_and_high_severity() -> None:
    payload = {
        "skus": [
            {
                "sku": "SKU-BIG-DROP",
                "transactions": [
                    {"date": "2026-10-01", "type": "OPENING", "units": 50, "unit_cost_usd": 100.00},
                    {"date": "2026-10-20", "type": "PURCHASE", "units": 50, "unit_cost_usd": 60.00},
                    {"date": "2026-11-15", "type": "SALE", "units": 50},
                ],
            }
        ]
    }
    res = audit_inventory_costing(payload)
    lifo_alert = next(a for a in res["alerts"] if a["code"] == "LIFO_RESERVE_MATERIAL")
    assert lifo_alert["severity"] == "HIGH"
    assert lifo_alert["amount_cents"] == -200_000
    assert "deflationary" in lifo_alert["message"]


def test_clean_healthy_portfolio_audit_ready_zero_alerts() -> None:
    res = audit_inventory_costing(_make_clean_payload())
    _assert_all_invariants(res)
    assert res["status"] == "AUDIT_READY"
    assert res["alerts"] == []


# ---------------------------------------------------------------------------
# 6. Strict Validation & Error Handling
# ---------------------------------------------------------------------------


def test_error_none_payload_with_demo_false() -> None:
    with pytest.raises(ValueError, match="costing_payload is required"):
        audit_inventory_costing(None, demo=False)


def test_error_non_bool_demo_flag() -> None:
    with pytest.raises(ValueError, match="demo must be a boolean"):
        audit_inventory_costing(demo=1)  # type: ignore[arg-type]


def test_error_non_dict_payload() -> None:
    with pytest.raises(ValueError, match="costing_payload must be a dict"):
        audit_inventory_costing(["not-a-dict"])  # type: ignore[arg-type]


@pytest.mark.parametrize("bad_method", ["", "HIFO", "SPECIFIC_ID", "UNKNOWN", 123])
def test_error_invalid_reporting_method(bad_method: Any) -> None:
    with pytest.raises(ValueError, match="reporting_method"):
        audit_inventory_costing(demo=True, reporting_method=bad_method)


@pytest.mark.parametrize("bad_tax", [-0.01, 100.01, True, float("nan"), float("inf"), "abc"])
def test_error_invalid_marginal_tax_rate_pct(bad_tax: Any) -> None:
    with pytest.raises(ValueError, match="marginal_tax_rate_pct"):
        audit_inventory_costing(demo=True, marginal_tax_rate_pct=bad_tax)


def test_error_oversale_exceeding_total_gafs() -> None:
    payload = {
        "skus": [
            {
                "sku": "SKU-OVER",
                "transactions": [
                    {"date": "2026-10-01", "type": "OPENING", "units": 10, "unit_cost_usd": 10.00},
                    {"date": "2026-10-05", "type": "SALE", "units": 11},
                ],
            }
        ]
    }
    with pytest.raises(ValueError, match="Oversale detected"):
        audit_inventory_costing(payload)


def test_error_mid_period_chronological_oversale_even_if_later_purchase_covers() -> None:
    # Total GAFS = 110 >= 60 sold, but on Oct 15 only 50 units are on hand!
    payload = {
        "skus": [
            {
                "sku": "SKU-MID-OVER",
                "transactions": [
                    {"date": "2026-10-01", "type": "OPENING", "units": 50, "unit_cost_usd": 10.00},
                    {"date": "2026-10-15", "type": "SALE", "units": 60},
                    {"date": "2026-11-01", "type": "PURCHASE", "units": 60, "unit_cost_usd": 12.00},
                ],
            }
        ]
    }
    with pytest.raises(ValueError, match="Oversale detected"):
        audit_inventory_costing(payload)


def test_error_negative_unit_cost_and_negative_total_cost() -> None:
    p1 = {
        "skus": [
            {
                "sku": "SKU-NEG-UC",
                "transactions": [
                    {"date": "2026-10-01", "type": "OPENING", "units": 10, "unit_cost_usd": -5.00},
                ],
            }
        ]
    }
    with pytest.raises(ValueError, match="must be >= 0"):
        audit_inventory_costing(p1)

    p2 = {
        "skus": [
            {
                "sku": "SKU-NEG-TC",
                "transactions": [
                    {"date": "2026-10-01", "type": "PURCHASE", "units": 10, "total_cost_cents": -100},
                ],
            }
        ]
    }
    with pytest.raises(ValueError, match="must be >= 0"):
        audit_inventory_costing(p2)


@pytest.mark.parametrize("bad_units", [-1, 1.5, True, float("nan"), "abc"])
def test_error_negative_or_fractional_or_bool_units(bad_units: Any) -> None:
    payload = {
        "skus": [
            {
                "sku": "SKU-BAD-UNITS",
                "transactions": [
                    {"date": "2026-10-01", "type": "OPENING", "units": bad_units, "unit_cost_usd": 10.0},
                ],
            }
        ]
    }
    with pytest.raises(ValueError, match="units"):
        audit_inventory_costing(payload)


def test_error_missing_cost_on_positive_purchase_or_opening() -> None:
    payload = {
        "skus": [
            {
                "sku": "SKU-NO-COST",
                "transactions": [
                    {"date": "2026-10-01", "type": "PURCHASE", "units": 10},
                ],
            }
        ]
    }
    with pytest.raises(ValueError, match="requires unit_cost_usd or total_cost_usd"):
        audit_inventory_costing(payload)


def test_error_inconsistent_unit_cost_and_total_cost() -> None:
    payload = {
        "skus": [
            {
                "sku": "SKU-MISMATCH",
                "transactions": [
                    {
                        "date": "2026-10-01",
                        "type": "PURCHASE",
                        "units": 10,
                        "unit_cost_usd": 5.00,
                        "total_cost_usd": 60.00,
                    },
                ],
            }
        ]
    }
    with pytest.raises(ValueError, match="total_cost_cents"):
        audit_inventory_costing(payload)


def test_error_duplicate_sku_and_blank_sku() -> None:
    p_dup = {
        "skus": [
            {"sku": "SKU-1", "transactions": []},
            {"sku": "SKU-1", "transactions": []},
        ]
    }
    with pytest.raises(ValueError, match="Duplicate sku"):
        audit_inventory_costing(p_dup)

    p_blank = {"skus": [{"sku": "   ", "transactions": []}]}
    with pytest.raises(ValueError, match="non-empty string"):
        audit_inventory_costing(p_blank)


def test_error_invalid_transaction_type_and_malformed_dates() -> None:
    p_type = {
        "skus": [
            {
                "sku": "SKU-BAD-TYPE",
                "transactions": [{"date": "2026-10-01", "type": "ADJUSTMENT", "units": 5}],
            }
        ]
    }
    with pytest.raises(ValueError, match="must be one of"):
        audit_inventory_costing(p_type)

    p_date = {
        "skus": [
            {
                "sku": "SKU-BAD-DATE",
                "transactions": [
                    {"date": "2026-02-30", "type": "OPENING", "units": 5, "unit_cost_usd": 10.0}
                ],
            }
        ]
    }
    with pytest.raises(ValueError, match="valid calendar date"):
        audit_inventory_costing(p_date)


def test_error_mixed_dated_and_undated_transactions() -> None:
    payload = {
        "skus": [
            {
                "sku": "SKU-MIXED-DATE",
                "transactions": [
                    {"date": "2026-10-01", "type": "OPENING", "units": 10, "unit_cost_usd": 10.0},
                    {"type": "SALE", "units": 5},
                ],
            }
        ]
    }
    with pytest.raises(ValueError, match="cannot mix dated and undated"):
        audit_inventory_costing(payload)


def test_error_negative_nrv_or_disposal_without_selling_price() -> None:
    p_neg_price = {
        "skus": [
            {
                "sku": "SKU-NEG-NRV",
                "est_selling_price_usd": -1.00,
                "transactions": [],
            }
        ]
    }
    with pytest.raises(ValueError, match="must be >= 0"):
        audit_inventory_costing(p_neg_price)

    p_disp_only = {
        "skus": [
            {
                "sku": "SKU-DISP-ONLY",
                "selling_disposal_cost_usd": 2.00,
                "transactions": [],
            }
        ]
    }
    with pytest.raises(ValueError, match="without est_selling_price_usd"):
        audit_inventory_costing(p_disp_only)


# ---------------------------------------------------------------------------
# 7. Immutability, Determinism, RFC-6962 Merkle Integrity & Property Fuzzing
# ---------------------------------------------------------------------------


def test_input_payload_zero_mutation() -> None:
    payload = demo_inventory_costing_payload()
    snapshot = copy.deepcopy(payload)
    _ = audit_inventory_costing(payload, reporting_method="LIFO", marginal_tax_rate_pct=30.0)
    assert payload == snapshot


def test_determinism_identical_merkle_root_across_repeated_runs() -> None:
    r1 = audit_inventory_costing(demo=True)
    r2 = audit_inventory_costing(demo=True)
    assert _HEX64_RE.match(r1["invcost_merkle_root"])
    assert r1["invcost_merkle_root"] == r2["invcost_merkle_root"]
    assert r1["method_comparison"] == r2["method_comparison"]
    assert r1["journal_entries"] == r2["journal_entries"]


def test_merkle_root_invariant_to_sku_input_ordering() -> None:
    p1 = demo_inventory_costing_payload()
    p2 = demo_inventory_costing_payload()
    p2["skus"] = [p2["skus"][2], p2["skus"][0], p2["skus"][1]]
    r1 = audit_inventory_costing(p1)
    r2 = audit_inventory_costing(p2)
    assert r1["invcost_merkle_root"] == r2["invcost_merkle_root"]
    assert r1["method_comparison"] == r2["method_comparison"]
    assert r1["lifo_reserve_cents"] == r2["lifo_reserve_cents"]


def test_merkle_root_changes_on_single_cent_or_method_or_tax_change() -> None:
    base = audit_inventory_costing(demo=True)

    # 1-cent unit cost change
    p_cent = demo_inventory_costing_payload()
    p_cent["skus"][0]["transactions"][0]["unit_cost_usd"] = 110.01
    r_cent = audit_inventory_costing(p_cent)
    assert r_cent["invcost_merkle_root"] != base["invcost_merkle_root"]

    # Reporting method change
    r_lifo = audit_inventory_costing(demo=True, reporting_method="LIFO")
    assert r_lifo["invcost_merkle_root"] != base["invcost_merkle_root"]

    # Tax rate change
    r_tax = audit_inventory_costing(demo=True, marginal_tax_rate_pct=21.0)
    assert r_tax["invcost_merkle_root"] != base["invcost_merkle_root"]


def test_rfc6962_merkle_helpers_match_vcp_core_proof_byte_for_byte() -> None:
    samples = ['{"a":1,"b":"x"}', '{"c":2}', '{"d":[1,2,3]}']
    ic_leaves = [ic._hash_leaf(s) for s in samples]
    vcp_leaves = [vcp_hash_leaf(s) for s in samples]
    assert ic_leaves == vcp_leaves
    assert ic._hash_node(ic_leaves[0], ic_leaves[1]) == vcp_hash_node(vcp_leaves[0], vcp_leaves[1])
    assert ic._merkle_root(ic_leaves) == vcp_merkle_root(vcp_leaves)


def test_generated_at_is_valid_utc_iso_timestamp() -> None:
    res = audit_inventory_costing(demo=True)
    dt = datetime.fromisoformat(res["generated_at"])
    assert dt.tzinfo is not None
    assert dt.utcoffset() is not None
    assert dt.utcoffset().total_seconds() == 0


def test_cents_input_keys_supported_end_to_end() -> None:
    payload = {
        "skus": [
            {
                "sku": "SKU-CENTS",
                "est_selling_price_cents": 2_500,
                "selling_disposal_cost_cents": 300,
                "transactions": [
                    {"date": "2026-10-01", "type": "OPENING", "units": 10, "unit_cost_cents": 2_000},
                    {"date": "2026-10-15", "type": "PURCHASE", "units": 10, "unit_cost_cents": 2_400},
                    {"date": "2026-11-01", "type": "SALE", "units": 12},
                ],
            }
        ]
    }
    res = audit_inventory_costing(payload)
    _assert_all_invariants(res)
    # FIFO ending: 8 @ $24 = $192; NRV = $22 * 8 = $176 -> write-down $16 (1600c)
    assert res["reporting_summary"]["lcnrv_writedown_cents"] == 1_600
    assert res["reporting_summary"]["net_ending_inventory_cents"] == 17_600


def test_randomized_50_portfolio_conservation_property_fuzz() -> None:
    rng = random.Random(20261207)
    for trial in range(50):
        sku_count = rng.randint(1, 5)
        skus: list[dict[str, Any]] = []
        for s_idx in range(sku_count):
            available = 0
            txs: list[dict[str, Any]] = []
            day = 1
            open_u = rng.randint(0, 80)
            open_c = rng.randint(50, 25_000)
            txs.append(
                {
                    "date": f"2026-10-{day:02d}",
                    "type": "OPENING",
                    "units": open_u,
                    "unit_cost_cents": open_c,
                }
            )
            available += open_u

            events = rng.randint(2, 10)
            for _ in range(events):
                day += 1
                month = 10 + (day - 1) // 28
                dom = ((day - 1) % 28) + 1
                date_str = f"2026-{month:02d}-{dom:02d}"
                if available == 0 or rng.random() < 0.45:
                    u = rng.randint(1, 60)
                    c = rng.randint(50, 30_000)
                    txs.append(
                        {"date": date_str, "type": "PURCHASE", "units": u, "unit_cost_cents": c}
                    )
                    available += u
                else:
                    # Occasionally force exact full stockout to stress WAC 0c dust guarantee
                    u = available if rng.random() < 0.2 else rng.randint(1, available)
                    txs.append({"date": date_str, "type": "SALE", "units": u})
                    available -= u

            skus.append(
                {
                    "sku": f"SKU-T{trial:02d}-{s_idx:02d}",
                    "est_selling_price_cents": rng.randint(100, 35_000),
                    "selling_disposal_cost_cents": rng.randint(0, 5_000),
                    "transactions": txs,
                }
            )

        method = COSTING_METHODS[trial % 3]
        tax_pct = rng.choice([0.0, 21.0, 25.0, 28.5, 35.0])
        res = audit_inventory_costing(
            {"skus": skus},
            reporting_method=method,
            marginal_tax_rate_pct=tax_pct,
        )
        _assert_all_invariants(res)
        _assert_no_nonfinite_floats(res)


# ---------------------------------------------------------------------------
# 8. Pipe-Safe GitHub-Flavored Markdown Rendering
# ---------------------------------------------------------------------------


def test_demo_markdown_contains_all_sections_and_golden_numbers() -> None:
    res = audit_inventory_costing(demo=True)
    md = res["rendered_markdown"]
    assert md == format_inventory_costing_markdown(res)
    for expected in (
        "## Omni-One ASC 330 Inventory Valuation & COGS Cost-Flow Audit: our shop",
        "### 1. Side-by-Side 3-Method Cost-Flow Comparison",
        "### 2. Per-SKU Inventory Valuation & ASC 330-10-35 LCNRV Schedule",
        "### 3. Ending Inventory Lot Layers (`FIFO`)",
        "### 4. Balanced Period CPA Journal Entry (`2026-Q4`, `FIFO`)",
        "### 5. ASC 330 Audit Alerts & Disclosures (`3`)",
        "### 6. Cryptographic Integrity Anchor (RFC-6962 SHA-256)",
        "$40,060.00",
        "$23,700.00",
        "$25,595.00",
        "$24,607.37",
        "$1,200.00",
        "$15,160.00",
        "+$1,895.00",
        "+$473.75",
        "$24,900.00",
        res["invcost_merkle_root"],
    ):
        assert expected in md, f"Missing {expected!r} in rendered Markdown"


def test_markdown_escapes_pipes_and_newlines_in_shop_sku_and_names() -> None:
    payload = {
        "shop_name": "Bean | Brew\nRoasters",
        "period": "2026-Q4 | Rev 2",
        "skus": [
            {
                "sku": "SKU|PIPE-1",
                "name": "Dark | Roast\nSpecial",
                "est_selling_price_usd": 20.00,
                "transactions": [
                    {
                        "date": "2026-10-01",
                        "type": "OPENING",
                        "lot_id": "LOT|1",
                        "units": 10,
                        "unit_cost_usd": 10.00,
                    },
                    {"date": "2026-10-15", "type": "SALE", "units": 4},
                ],
            }
        ],
    }
    res = audit_inventory_costing(payload)
    md = res["rendered_markdown"]
    assert "Bean \\| Brew Roasters" in md
    assert "SKU\\|PIPE-1" in md
    assert "Dark \\| Roast Special" in md
    assert "LOT\\|1" in md


def test_markdown_renders_empty_and_partial_dicts_without_error() -> None:
    md_empty = format_inventory_costing_markdown({})
    assert "## Omni-One ASC 330 Inventory Valuation" in md_empty
    assert "_No SKUs in this inventory costing period._" in md_empty
    assert "_No COGS or LCNRV write-down journal entries posted" in md_empty


def test_markdown_reflects_switched_reporting_method_and_zero_journal_state() -> None:
    r_lifo = audit_inventory_costing(demo=True, reporting_method="LIFO")
    assert "**`LIFO`** *(active)*" in r_lifo["rendered_markdown"]
    assert "$26,395.00" in r_lifo["rendered_markdown"]

    r_empty = audit_inventory_costing({"skus": []})
    assert "_No COGS or LCNRV write-down journal entries posted" in r_empty["rendered_markdown"]
    assert "_No inventory valuation, inflation, or stockout alerts raised._" in r_empty["rendered_markdown"]


def test_markdown_table_column_counts_consistent() -> None:
    res = audit_inventory_costing(demo=True)
    md = res["rendered_markdown"]
    table_blocks: list[list[str]] = []
    cur: list[str] = []
    for line in md.splitlines():
        if line.startswith("|") and line.endswith("|"):
            cur.append(line)
        else:
            if cur:
                table_blocks.append(cur)
                cur = []
    if cur:
        table_blocks.append(cur)

    assert len(table_blocks) == 5  # Comparison, SKU Schedule, Layers, Journal, Alerts
    for block in table_blocks:
        # Count unescaped pipes in each row
        col_counts = [len(re.findall(r"(?<!\\)\|", row)) - 1 for row in block]
        assert len(set(col_counts)) == 1, f"Inconsistent table columns: {col_counts} in {block}"
