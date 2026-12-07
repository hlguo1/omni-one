"""Comprehensive unit tests for Supplier OTIF Scorecard & Cost-Creep Auditor (`supplier_scorecard.py`)."""
from __future__ import annotations

import ast
import copy
import math
import random
import sys
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path
from typing import Any

import pytest

from omni_one.packs import supplier_scorecard
from omni_one.packs.supplier_scorecard import (
    SCORE_WEIGHTS,
    SUPPLIER_AUDIT_STATUSES,
    SUPPLIER_GRADES,
    SUPPLIER_SCHEMA_VERSION,
    SUPPLIER_VERDICTS,
    audit_supplier_scorecards,
    make_demo_supplier_pos,
    render_supplier_markdown,
    render_supplier_terminal,
)


def _make_po(
    *,
    po_id: str = "PO-1",
    supplier_id: str = "SUP-TEST",
    supplier_name: str = "Test Supplier Co.",
    sku: str = "SKU-A",
    ordered_qty: int = 100,
    received_qty: int = 100,
    defect_qty: int = 0,
    promised_lead_days: float = 10,
    actual_lead_days: float = 10,
    contract_unit_cost_usd: float = 10.00,
    actual_unit_cost_usd: float = 10.00,
    citation: str = "[po:1]",
) -> dict[str, Any]:
    return {
        "po_id": po_id,
        "supplier_id": supplier_id,
        "supplier_name": supplier_name,
        "sku": sku,
        "ordered_qty": ordered_qty,
        "received_qty": received_qty,
        "defect_qty": defect_qty,
        "promised_lead_days": promised_lead_days,
        "actual_lead_days": actual_lead_days,
        "contract_unit_cost_usd": contract_unit_cost_usd,
        "actual_unit_cost_usd": actual_unit_cost_usd,
        "citation": citation,
    }


# ---------------------------------------------------------------------------
# 1. Public API, Constants, Stdlib-Only & Zero Type-Ignore Contract
# ---------------------------------------------------------------------------


def test_public_api_constants_and_stdlib_only_contract() -> None:
    assert SUPPLIER_SCHEMA_VERSION == "supplier-1.0"
    assert SCORE_WEIGHTS == {
        "otif": 35,
        "fill_rate": 20,
        "quality": 25,
        "cost_discipline": 20,
    }
    assert sum(SCORE_WEIGHTS.values()) == 100
    assert SUPPLIER_GRADES == ("A", "B", "C", "D", "F")
    assert SUPPLIER_VERDICTS == (
        "DUAL_SOURCE_URGENT",
        "NEGOTIATE_REBATE",
        "AUDIT_QUALITY",
        "MONITOR",
        "PREFERRED_PARTNER",
    )
    assert SUPPLIER_AUDIT_STATUSES == (
        "NO_DATA",
        "SUPPLY_RISK_ALERT",
        "COST_CREEP_ALERT",
        "HEALTHY",
    )
    assert set(supplier_scorecard.__all__) == {
        "SUPPLIER_SCHEMA_VERSION",
        "SCORE_WEIGHTS",
        "SUPPLIER_GRADES",
        "SUPPLIER_VERDICTS",
        "SUPPLIER_AUDIT_STATUSES",
        "make_demo_supplier_pos",
        "audit_supplier_scorecards",
        "render_supplier_terminal",
        "render_supplier_markdown",
    }

    src_path = Path(supplier_scorecard.__file__).resolve()
    source_text = src_path.read_text(encoding="utf-8")
    assert "type: ignore" not in source_text

    tree = ast.parse(source_text)
    stdlib_names = set(sys.stdlib_module_names)
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                top = alias.name.split(".")[0]
                assert top in stdlib_names, f"Non-stdlib import detected: {alias.name}"
        elif isinstance(node, ast.ImportFrom) and node.module:
            top = node.module.split(".")[0]
            assert top in stdlib_names, f"Non-stdlib from-import detected: {node.module}"


# ---------------------------------------------------------------------------
# 2. Golden Demo POs: Determinism, Exact Metrics, All 4 Regimes & Conservation
# ---------------------------------------------------------------------------


def test_demo_pos_determinism_schema_and_alternate_seeds() -> None:
    demo_a = make_demo_supplier_pos(42, "Studio Crafted")
    demo_b = make_demo_supplier_pos(seed=42, shop="Studio Crafted")
    assert demo_a == demo_b
    assert len(demo_a) == 14
    assert [p["citation"] for p in demo_a] == [f"[po:{i}]" for i in range(1, 15)]
    assert all(p["shop"] == "Studio Crafted" for p in demo_a)

    required_keys = {
        "po_id",
        "supplier_id",
        "supplier_name",
        "sku",
        "ordered_qty",
        "received_qty",
        "defect_qty",
        "promised_lead_days",
        "actual_lead_days",
        "contract_unit_cost_usd",
        "actual_unit_cost_usd",
        "citation",
    }
    for po in demo_a:
        assert required_keys.issubset(po.keys())

    for alt_seed in (7, 99, 2026):
        alt_a = make_demo_supplier_pos(seed=alt_seed, shop="Alt Brand")
        alt_b = make_demo_supplier_pos(seed=alt_seed, shop="Alt Brand")
        assert alt_a == alt_b
        assert len(alt_a) == 14
        assert [p["ordered_qty"] for p in alt_a] != [p["ordered_qty"] for p in demo_a]

        alt_rep = audit_supplier_scorecards(alt_a)
        assert alt_rep["status"] == "SUPPLY_RISK_ALERT"
        assert alt_rep["creep_conservation_verified"] is True
        assert alt_rep["score_conservation_verified"] is True
        by_sup = {s["supplier_id"]: s for s in alt_rep["suppliers"]}
        assert by_sup["SUP-PACIFIC-TEXTILES"]["grade"] == "A"
        assert by_sup["SUP-PACIFIC-TEXTILES"]["verdict"] == "PREFERRED_PARTNER"
        assert by_sup["SUP-APEX-CERAMICS"]["verdict"] == "NEGOTIATE_REBATE"
        assert by_sup["SUP-VALLEY-PACK"]["verdict"] == "DUAL_SOURCE_URGENT"
        assert by_sup["SUP-NOVA-ROAST"]["verdict"] == "AUDIT_QUALITY"


def test_demo_audit_exact_metrics_conservation_and_all_four_regimes() -> None:
    pos = make_demo_supplier_pos(seed=42, shop="Studio Crafted")
    report = audit_supplier_scorecards(pos)

    # Pure deterministic idempotency
    assert report == audit_supplier_scorecards(pos)

    assert report["schema_version"] == SUPPLIER_SCHEMA_VERSION
    assert report["shop"] == "Studio Crafted"
    assert report["status"] == "SUPPLY_RISK_ALERT"
    assert report["creep_alert_bps"] == 300
    assert report["otif_floor_pct"] == 90.0
    assert report["defect_ceiling_pct"] == 2.0
    assert report["score_weights"] == SCORE_WEIGHTS
    assert report["deterministic"] is True
    assert report["offline"] is True
    assert report["free"] is True

    # Exact portfolio counts & SLA rates
    assert report["po_count"] == 14
    assert report["supplier_count"] == 4
    assert report["on_time_po_count"] == 11
    assert report["in_full_po_count"] == 11
    assert report["otif_po_count"] == 11
    assert report["portfolio_otif_pct"] == 78.57
    assert report["total_ordered_qty"] == 10650
    assert report["total_received_qty"] == 9510
    assert report["total_short_qty"] == 1140
    assert report["total_defect_qty"] == 162
    assert report["portfolio_fill_rate_pct"] == 89.3
    assert report["portfolio_defect_rate_pct"] == 1.7

    # Exact integer-cent & USD spend and creep accounting
    assert report["total_contract_spend_cents"] == 4788200
    assert report["total_contract_spend_usd"] == 47882.0
    assert report["total_actual_spend_cents"] == 4903850
    assert report["total_actual_spend_usd"] == 49038.5
    assert report["total_net_cost_creep_cents"] == 115650
    assert report["total_net_cost_creep_usd"] == 1156.5
    assert report["portfolio_cost_creep_bps"] == 242
    assert report["total_overcharge_cents"] == 115650
    assert report["total_overcharge_usd"] == 1156.5
    assert report["total_savings_cents"] == 0
    assert report["total_savings_usd"] == 0.0
    assert report["total_defect_loss_cents"] == 98890
    assert report["total_defect_loss_usd"] == 988.9
    assert report["total_recoverable_cents"] == 214540
    assert report["total_recoverable_usd"] == 2145.4

    # Exact 0c mathematical conservation proofs
    assert report["creep_conservation_verified"] is True
    assert report["creep_conservation_residual_cents"] == 0
    assert report["score_conservation_verified"] is True

    suppliers = report["suppliers"]
    assert sum(s["total_contract_spend_cents"] for s in suppliers) == report["total_contract_spend_cents"]
    assert sum(s["total_actual_spend_cents"] for s in suppliers) == report["total_actual_spend_cents"]
    assert (
        sum(s["net_cost_creep_cents"] for s in suppliers)
        == report["total_net_cost_creep_cents"]
        == report["total_actual_spend_cents"] - report["total_contract_spend_cents"]
    )
    assert sum(s["total_overcharge_cents"] for s in suppliers) == report["total_overcharge_cents"]
    assert sum(s["total_defect_loss_cents"] for s in suppliers) == report["total_defect_loss_cents"]
    assert (
        report["total_recoverable_cents"]
        == report["total_overcharge_cents"] + report["total_defect_loss_cents"]
    )

    by_sup = {s["supplier_id"]: s for s in suppliers}
    assert set(by_sup.keys()) == {
        "SUP-PACIFIC-TEXTILES",
        "SUP-APEX-CERAMICS",
        "SUP-VALLEY-PACK",
        "SUP-NOVA-ROAST",
    }

    # Regime 1: SUP-PACIFIC-TEXTILES -> Grade A, PREFERRED_PARTNER
    pac = by_sup["SUP-PACIFIC-TEXTILES"]
    assert pac["supplier_name"] == "Pacific Textiles Co."
    assert pac["otif_pct"] == 100.0
    assert pac["fill_rate_pct"] == 100.0
    assert pac["defect_rate_pct"] < 0.5
    assert pac["cost_creep_bps"] == 0
    assert pac["component_pts"] == {"otif": 35, "fill_rate": 20, "quality": 25, "cost_discipline": 20}
    assert pac["score"] == 100
    assert pac["grade"] == "A"
    assert pac["verdict"] == "PREFERRED_PARTNER"
    assert pac["flags"] == []

    # Regime 2: SUP-APEX-CERAMICS -> silent +7%..+10% cost creep -> NEGOTIATE_REBATE
    apx = by_sup["SUP-APEX-CERAMICS"]
    assert apx["supplier_name"] == "Apex Ceramics Ltd."
    assert apx["otif_pct"] == 100.0
    assert apx["fill_rate_pct"] == 100.0
    assert apx["defect_rate_pct"] == 0.47
    assert apx["cost_creep_bps"] == 856
    assert apx["total_overcharge_cents"] == 109800
    assert apx["total_defect_loss_cents"] == 6630
    assert apx["recoverable_cents"] == 116430
    assert apx["component_pts"] == {"otif": 35, "fill_rate": 20, "quality": 24, "cost_discipline": 3}
    assert apx["score"] == 82
    assert apx["grade"] == "B"
    assert apx["verdict"] == "NEGOTIATE_REBATE"

    # Regime 3: SUP-VALLEY-PACK -> +6..+11d late & short shipments -> DUAL_SOURCE_URGENT
    val = by_sup["SUP-VALLEY-PACK"]
    assert val["supplier_name"] == "Valley Packaging Inc."
    assert val["otif_pct"] == 0.0
    assert val["fill_rate_pct"] == 81.0
    assert val["avg_lead_variance_days"] == 8.33
    assert val["total_short_qty"] == 1140
    assert val["component_pts"] == {"otif": 0, "fill_rate": 16, "quality": 23, "cost_discipline": 18}
    assert val["score"] == 57
    assert val["grade"] == "F"
    assert val["verdict"] == "DUAL_SOURCE_URGENT"

    # Regime 4: SUP-NOVA-ROAST -> on-time, contract price held, 5%..8% defects -> AUDIT_QUALITY
    nov = by_sup["SUP-NOVA-ROAST"]
    assert nov["supplier_name"] == "Nova Specialty Roasters"
    assert nov["otif_pct"] == 100.0
    assert nov["fill_rate_pct"] == 100.0
    assert nov["cost_creep_bps"] == 0
    assert 5.0 <= nov["defect_rate_pct"] <= 8.0
    assert nov["defect_rate_pct"] == 6.65
    assert nov["total_defect_loss_cents"] == 82580
    assert nov["component_pts"] == {"otif": 35, "fill_rate": 20, "quality": 8, "cost_discipline": 20}
    assert nov["score"] == 83
    assert nov["grade"] == "B"
    assert nov["verdict"] == "AUDIT_QUALITY"

    # Exact 100-pt component conservation on every supplier
    for s in suppliers:
        assert sum(s["component_pts"].values()) == s["score"]
        assert (
            s["otif_pts"] + s["fill_rate_pts"] + s["quality_pts"] + s["cost_discipline_pts"]
            == s["score"]
        )

    # Prioritized action queue sorted by descending recoverable_cents then ascending score
    actions = report["action_queue"]
    assert len(actions) == 3
    assert [a["priority"] for a in actions] == [1, 2, 3]
    assert [a["supplier_id"] for a in actions] == [
        "SUP-APEX-CERAMICS",
        "SUP-NOVA-ROAST",
        "SUP-VALLEY-PACK",
    ]
    assert [a["verdict"] for a in actions] == [
        "NEGOTIATE_REBATE",
        "AUDIT_QUALITY",
        "DUAL_SOURCE_URGENT",
    ]
    assert [a["recoverable_cents"] for a in actions] == [116430, 82580, 13860]
    for a in actions:
        assert a["citations"]
        assert all(c.startswith("[po:") and c.endswith("]") for c in a["citations"])


def test_supplier_metrics_invariant_under_po_row_permutation() -> None:
    pos = make_demo_supplier_pos(seed=42, shop="Permute Co")
    rep_orig = audit_supplier_scorecards(pos)

    rng = random.Random(1337)
    shuffled = list(pos)
    rng.shuffle(shuffled)
    rep_shuf = audit_supplier_scorecards(shuffled)

    for key in (
        "status",
        "po_count",
        "supplier_count",
        "portfolio_otif_pct",
        "portfolio_fill_rate_pct",
        "portfolio_defect_rate_pct",
        "total_contract_spend_cents",
        "total_actual_spend_cents",
        "total_net_cost_creep_cents",
        "total_overcharge_cents",
        "total_savings_cents",
        "total_defect_loss_cents",
        "total_recoverable_cents",
        "creep_conservation_verified",
        "score_conservation_verified",
    ):
        assert rep_orig[key] == rep_shuf[key]

    assert [s["supplier_id"] for s in rep_orig["suppliers"]] == [
        s["supplier_id"] for s in rep_shuf["suppliers"]
    ]
    assert [(a["supplier_id"], a["recoverable_cents"], a["score"]) for a in rep_orig["action_queue"]] == [
        (a["supplier_id"], a["recoverable_cents"], a["score"]) for a in rep_shuf["action_queue"]
    ]


# ---------------------------------------------------------------------------
# 3. Individual Operational Regimes, Verdicts, Statuses & Grade Boundaries
# ---------------------------------------------------------------------------


def test_regime_preferred_partner_healthy_portfolio() -> None:
    pos = [
        _make_po(po_id="PO-1", supplier_id="SUP-GOLD", citation="[po:1]"),
        _make_po(po_id="PO-2", supplier_id="SUP-GOLD", actual_lead_days=8, citation="[po:2]"),
    ]
    rep = audit_supplier_scorecards(pos)
    assert rep["status"] == "HEALTHY"
    assert rep["action_queue"] == []
    assert rep["suppliers"][0]["score"] == 100
    assert rep["suppliers"][0]["grade"] == "A"
    assert rep["suppliers"][0]["verdict"] == "PREFERRED_PARTNER"
    assert rep["suppliers"][0]["flags"] == []


def test_regime_negotiate_rebate_yields_cost_creep_alert_status() -> None:
    pos = [
        _make_po(
            po_id="PO-A",
            supplier_id="SUP-CREEP",
            supplier_name="Creep Metals",
            ordered_qty=200,
            received_qty=200,
            contract_unit_cost_usd=10.00,
            actual_unit_cost_usd=10.50,  # +500 bps (+5.0%)
            citation="[po:10]",
        ),
        _make_po(
            po_id="PO-B",
            supplier_id="SUP-CLEAN",
            supplier_name="Clean Parts",
            ordered_qty=100,
            received_qty=100,
            contract_unit_cost_usd=10.00,
            actual_unit_cost_usd=10.00,
            citation="[po:11]",
        ),
    ]
    rep = audit_supplier_scorecards(pos, creep_alert_bps=300)
    assert rep["status"] == "COST_CREEP_ALERT"
    assert rep["total_overcharge_cents"] == 10000
    assert rep["total_recoverable_cents"] == 10000

    by_sup = {s["supplier_id"]: s for s in rep["suppliers"]}
    assert by_sup["SUP-CREEP"]["cost_creep_bps"] == 500
    assert by_sup["SUP-CREEP"]["cost_discipline_pts"] == 10
    assert by_sup["SUP-CREEP"]["score"] == 90
    assert by_sup["SUP-CREEP"]["grade"] == "A"
    assert by_sup["SUP-CREEP"]["verdict"] == "NEGOTIATE_REBATE"
    assert by_sup["SUP-CLEAN"]["verdict"] == "PREFERRED_PARTNER"

    assert len(rep["action_queue"]) == 1
    assert rep["action_queue"][0]["action_type"] == "NEGOTIATE_REBATE"
    assert rep["action_queue"][0]["citations"] == ["[po:10]"]


def test_regime_dual_source_urgent_via_low_otif_and_via_low_composite_score() -> None:
    # Subcase A: OTIF < 90% floor (50% OTIF -> 18 + 20 + 25 + 20 = 83 >= 70, still DUAL_SOURCE_URGENT)
    pos_low_otif = [
        _make_po(po_id="PO-1", supplier_id="SUP-LATE", promised_lead_days=10, actual_lead_days=10, citation="[po:1]"),
        _make_po(po_id="PO-2", supplier_id="SUP-LATE", promised_lead_days=10, actual_lead_days=15, citation="[po:2]"),
    ]
    rep_a = audit_supplier_scorecards(pos_low_otif, otif_floor_pct=90.0)
    assert rep_a["status"] == "SUPPLY_RISK_ALERT"
    sup_a = rep_a["suppliers"][0]
    assert sup_a["otif_pct"] == 50.0
    assert sup_a["score"] == 83
    assert sup_a["verdict"] == "DUAL_SOURCE_URGENT"
    assert "OTIF 50.0% < 90.0% floor" in rep_a["action_queue"][0]["recommended_action"]

    # Subcase B: OTIF == 100% (>= floor) but 10% defect (0 quality pts) + 1000bps creep (0 cost pts)
    # -> score = 35 + 20 + 0 + 0 = 55 < 70 -> DUAL_SOURCE_URGENT with all 3 flags!
    pos_low_score = [
        _make_po(
            po_id="PO-3",
            supplier_id="SUP-COMPOUND",
            ordered_qty=100,
            received_qty=100,
            defect_qty=10,  # 10% -> quality_pts=0
            contract_unit_cost_usd=10.00,
            actual_unit_cost_usd=11.00,  # +1000 bps -> cost_pts=0
            citation="[po:3]",
        )
    ]
    rep_b = audit_supplier_scorecards(pos_low_score)
    assert rep_b["status"] == "SUPPLY_RISK_ALERT"
    sup_b = rep_b["suppliers"][0]
    assert sup_b["otif_pct"] == 100.0
    assert sup_b["score"] == 55
    assert sup_b["grade"] == "F"
    assert sup_b["verdict"] == "DUAL_SOURCE_URGENT"
    assert sup_b["flags"] == ["DUAL_SOURCE_URGENT", "NEGOTIATE_REBATE", "AUDIT_QUALITY"]
    assert "composite score 55/100 < 70" in rep_b["action_queue"][0]["recommended_action"]


def test_regime_audit_quality_elevated_defects() -> None:
    pos = [
        _make_po(
            po_id="PO-Q1",
            supplier_id="SUP-DEFECT",
            ordered_qty=200,
            received_qty=200,
            defect_qty=12,  # 6.0% defects
            contract_unit_cost_usd=12.50,
            actual_unit_cost_usd=12.50,
            citation="[po:7]",
        )
    ]
    rep = audit_supplier_scorecards(pos, defect_ceiling_pct=2.0)
    assert rep["status"] == "SUPPLY_RISK_ALERT"
    sup = rep["suppliers"][0]
    assert sup["defect_rate_pct"] == 6.0
    assert sup["quality_pts"] == 10  # round(25 * (1 - 6/10)) = 10
    assert sup["score"] == 85
    assert sup["grade"] == "B"
    assert sup["verdict"] == "AUDIT_QUALITY"
    assert sup["total_defect_loss_cents"] == 15000  # 12 * 1250c
    assert sup["recoverable_cents"] == 15000
    assert rep["action_queue"][0]["action_type"] == "AUDIT_QUALITY"
    assert rep["action_queue"][0]["citations"] == ["[po:7]"]


def test_regime_monitor_verdict_when_sub_90_without_breached_thresholds() -> None:
    # 100% OTIF (35), 100% fill (20), 2.0% defect (20, exact ceiling -> ok),
    # +280 bps creep (14, below 300 alert -> ok) => score = 89 -> Grade B, MONITOR, HEALTHY!
    pos = [
        _make_po(
            po_id="PO-M1",
            supplier_id="SUP-WATCH",
            ordered_qty=100,
            received_qty=100,
            defect_qty=2,  # exactly 2.0% <= 2.0% ceiling
            contract_unit_cost_usd=10.00,
            actual_unit_cost_usd=10.28,  # +280 bps < 300 bps
            citation="[po:1]",
        )
    ]
    rep = audit_supplier_scorecards(pos, creep_alert_bps=300, otif_floor_pct=90.0, defect_ceiling_pct=2.0)
    sup = rep["suppliers"][0]
    assert sup["score"] == 89
    assert sup["grade"] == "B"
    assert sup["verdict"] == "MONITOR"
    assert sup["flags"] == []
    assert rep["status"] == "HEALTHY"
    assert rep["action_queue"] == []


def test_exact_threshold_boundaries_otif_creep_and_defect() -> None:
    # 1. Exact 90.0% OTIF passes 90.0% floor; 9 of 10 POs on time & in full
    pos_otif_90 = [
        _make_po(
            po_id=f"PO-{i}",
            supplier_id="SUP-OTIF90",
            actual_lead_days=10 if i < 9 else 11,
            citation=f"[po:{i + 1}]",
        )
        for i in range(10)
    ]
    rep_90 = audit_supplier_scorecards(pos_otif_90, otif_floor_pct=90.0)
    assert rep_90["suppliers"][0]["otif_pct"] == 90.0
    assert rep_90["suppliers"][0]["verdict"] == "PREFERRED_PARTNER"
    assert rep_90["status"] == "HEALTHY"

    # Raising floor to 90.1% triggers DUAL_SOURCE_URGENT
    rep_90_fail = audit_supplier_scorecards(pos_otif_90, otif_floor_pct=90.1)
    assert rep_90_fail["suppliers"][0]["verdict"] == "DUAL_SOURCE_URGENT"

    # 2. Creep 299 bps passes 300 bps alert; 300 bps triggers NEGOTIATE_REBATE
    pos_299 = [_make_po(supplier_id="SUP-C", contract_unit_cost_usd=100.00, actual_unit_cost_usd=102.99)]
    pos_300 = [_make_po(supplier_id="SUP-C", contract_unit_cost_usd=100.00, actual_unit_cost_usd=103.00)]
    assert audit_supplier_scorecards(pos_299, creep_alert_bps=300)["suppliers"][0]["verdict"] == "PREFERRED_PARTNER"
    assert audit_supplier_scorecards(pos_300, creep_alert_bps=300)["suppliers"][0]["verdict"] == "NEGOTIATE_REBATE"

    # 3. creep_alert_bps == 0 alerts on +1 bps, does NOT alert on 0 bps
    pos_0 = [_make_po(supplier_id="SUP-Z", contract_unit_cost_usd=100.00, actual_unit_cost_usd=100.00)]
    pos_1 = [_make_po(supplier_id="SUP-Z", contract_unit_cost_usd=100.00, actual_unit_cost_usd=100.01)]
    assert audit_supplier_scorecards(pos_0, creep_alert_bps=0)["suppliers"][0]["verdict"] == "PREFERRED_PARTNER"
    assert audit_supplier_scorecards(pos_1, creep_alert_bps=0)["suppliers"][0]["verdict"] == "NEGOTIATE_REBATE"

    # 4. Defect 2.00% passes 2.0% ceiling; 2.01% triggers AUDIT_QUALITY
    pos_def_exact = [_make_po(supplier_id="SUP-D", ordered_qty=10000, received_qty=10000, defect_qty=200)]
    pos_def_over = [_make_po(supplier_id="SUP-D", ordered_qty=10000, received_qty=10000, defect_qty=201)]
    assert audit_supplier_scorecards(pos_def_exact, defect_ceiling_pct=2.0)["suppliers"][0]["verdict"] == "PREFERRED_PARTNER"
    assert audit_supplier_scorecards(pos_def_over, defect_ceiling_pct=2.0)["suppliers"][0]["verdict"] == "AUDIT_QUALITY"


def test_grade_boundaries_exact_a_b_c_d_f() -> None:
    # Construct exact scores: 90 (A), 89 (B), 80 (B), 79 (C), 70 (C), 69 (D), 60 (D), 59 (F)
    cases = [
        # (otif_on, ordered, received, defect, contract, actual, expected_score, expected_grade)
        (True, 100, 100, 4, 10.00, 10.00, 90, "A"),   # 35 + 20 + 15 + 20 = 90
        (True, 100, 100, 2, 10.00, 10.28, 89, "B"),   # 35 + 20 + 20 + 14 = 89
        (True, 100, 100, 8, 10.00, 10.00, 80, "B"),   # 35 + 20 + 5 + 20 = 80
        (True, 100, 100, 8, 10.00, 10.05, 79, "C"),   # 35 + 20 + 5 + 19 = 79
        (True, 100, 100, 8, 10.00, 10.50, 70, "C"),   # 35 + 20 + 5 + 10 = 70
        (True, 100, 100, 8, 10.00, 10.55, 69, "D"),   # 35 + 20 + 5 + 9 = 69
        (True, 100, 100, 8, 10.00, 11.00, 60, "D"),   # 35 + 20 + 5 + 0 = 60
        (False, 100, 95, 2, 10.00, 10.00, 59, "F"),   # 0 + 19 + 20 + 20 = 59
    ]
    for idx, (on_time, ordered, received, defect, contract, actual, exp_score, exp_grade) in enumerate(cases):
        po = _make_po(
            po_id=f"PO-G{idx}",
            supplier_id=f"SUP-G{idx}",
            ordered_qty=ordered,
            received_qty=received,
            defect_qty=defect,
            promised_lead_days=10,
            actual_lead_days=10 if on_time else 15,
            contract_unit_cost_usd=contract,
            actual_unit_cost_usd=actual,
        )
        rep = audit_supplier_scorecards([po])
        sup = rep["suppliers"][0]
        assert sup["score"] == exp_score, f"case {idx}: got {sup['score']}"
        assert sup["grade"] == exp_grade, f"case {idx}: got {sup['grade']}"
        assert rep["by_grade"][exp_grade] == 1


# ---------------------------------------------------------------------------
# 4. Negative Cost Creep (Price Discounts / Savings), Saturation & Edge Cases
# ---------------------------------------------------------------------------


def test_negative_cost_creep_supplier_discounts_and_savings_conservation() -> None:
    # Pure discounted supplier (-8% discount)
    pos_discount_only = [
        _make_po(
            po_id="PO-DISC-1",
            supplier_id="SUP-DISCOUNT",
            ordered_qty=500,
            received_qty=500,
            defect_qty=0,
            contract_unit_cost_usd=10.00,
            actual_unit_cost_usd=9.20,  # -800 bps savings!
            citation="[po:1]",
        )
    ]
    rep_d = audit_supplier_scorecards(pos_discount_only)
    assert rep_d["status"] == "HEALTHY"
    assert rep_d["action_queue"] == []
    assert rep_d["total_contract_spend_cents"] == 500000
    assert rep_d["total_actual_spend_cents"] == 460000
    assert rep_d["total_net_cost_creep_cents"] == -40000
    assert rep_d["total_net_cost_creep_usd"] == -400.0
    assert rep_d["total_overcharge_cents"] == 0
    assert rep_d["total_savings_cents"] == 40000
    assert rep_d["total_savings_usd"] == 400.0
    assert rep_d["total_recoverable_cents"] == 0
    assert rep_d["creep_conservation_verified"] is True

    sup_d = rep_d["suppliers"][0]
    assert sup_d["cost_creep_bps"] == -800
    assert sup_d["cost_creep_pct"] == -8.0
    assert sup_d["cost_discipline_pts"] == 20  # full credit for negative creep!
    assert sup_d["score"] == 100
    assert sup_d["grade"] == "A"
    assert sup_d["verdict"] == "PREFERRED_PARTNER"

    # Mixed portfolio: Supplier A gives -$200 discount, Supplier B overcharges +$350 with $50 defect loss
    pos_mixed = [
        _make_po(
            po_id="PO-M1",
            supplier_id="SUP-A-SAVINGS",
            ordered_qty=200,
            received_qty=200,
            contract_unit_cost_usd=10.00,
            actual_unit_cost_usd=9.00,  # -$200 savings
            citation="[po:1]",
        ),
        _make_po(
            po_id="PO-M2",
            supplier_id="SUP-B-OVER",
            ordered_qty=100,
            received_qty=100,
            defect_qty=5,
            contract_unit_cost_usd=10.00,
            actual_unit_cost_usd=13.50,  # +$350 overcharge, 5 * $13.50 = $67.50 defect loss
            citation="[po:2]",
        ),
    ]
    rep_m = audit_supplier_scorecards(pos_mixed)
    assert rep_m["creep_conservation_verified"] is True
    assert rep_m["total_overcharge_cents"] == 35000
    assert rep_m["total_savings_cents"] == 20000
    assert rep_m["total_net_cost_creep_cents"] == 15000
    assert rep_m["total_overcharge_cents"] - rep_m["total_savings_cents"] == rep_m["total_net_cost_creep_cents"]
    assert rep_m["total_defect_loss_cents"] == 6750
    # Savings from SUP-A must NOT mask recoverable overcharge + defect loss from SUP-B
    assert rep_m["total_recoverable_cents"] == 35000 + 6750 == 41750


def test_component_score_saturation_and_overshipment_capping() -> None:
    # Extreme defect rate (50%) -> quality_pts floored at 0
    # Extreme cost creep (+2500 bps) -> cost_discipline_pts floored at 0
    # Over-shipment (140 received vs 100 ordered -> 140% fill) -> fill_rate_pts capped at 20
    pos = [
        _make_po(
            po_id="PO-EXT",
            supplier_id="SUP-EXTREME",
            ordered_qty=100,
            received_qty=140,
            defect_qty=70,  # 50% defect rate
            contract_unit_cost_usd=10.00,
            actual_unit_cost_usd=35.00,  # +250% (+25000 bps)
            citation="[po:1]",
        )
    ]
    rep = audit_supplier_scorecards(pos)
    assert rep["score_conservation_verified"] is True
    assert rep["creep_conservation_verified"] is True

    sup = rep["suppliers"][0]
    assert sup["in_full_pct"] == 100.0
    assert sup["total_short_qty"] == 0
    assert sup["fill_rate_pct"] == 140.0
    assert sup["otif_pts"] == 35
    assert sup["fill_rate_pts"] == 20
    assert sup["quality_pts"] == 0
    assert sup["cost_discipline_pts"] == 0
    assert sup["score"] == 55
    assert sum(sup["component_pts"].values()) == 55
    assert sup["grade"] == "F"


def test_zero_received_qty_and_zero_contract_cost_edge_cases() -> None:
    # 1. Completely unfulfilled shipment (received_qty == 0)
    pos_zero_rec = [
        _make_po(
            po_id="PO-ZERO",
            supplier_id="SUP-NO-SHOW",
            ordered_qty=250,
            received_qty=0,
            defect_qty=0,
            promised_lead_days=10,
            actual_lead_days=25,
            contract_unit_cost_usd=12.00,
            actual_unit_cost_usd=12.00,
        )
    ]
    rep_z = audit_supplier_scorecards(pos_zero_rec)
    assert rep_z["creep_conservation_verified"] is True
    assert rep_z["score_conservation_verified"] is True
    sup_z = rep_z["suppliers"][0]
    assert sup_z["fill_rate_pct"] == 0.0
    assert sup_z["defect_rate_pct"] == 0.0
    assert sup_z["otif_pct"] == 0.0
    assert sup_z["total_short_qty"] == 250
    assert sup_z["total_actual_spend_cents"] == 0
    assert sup_z["score"] == 45  # 0 + 0 + 25 + 20
    assert sup_z["grade"] == "F"
    assert sup_z["verdict"] == "DUAL_SOURCE_URGENT"

    # 2. Free contract sample ($0 contract cost) billed at $0 vs billed at $5.00
    pos_free_honored = [_make_po(supplier_id="SUP-FREE", contract_unit_cost_usd=0.0, actual_unit_cost_usd=0.0)]
    rep_fh = audit_supplier_scorecards(pos_free_honored)
    assert rep_fh["suppliers"][0]["cost_creep_bps"] == 0
    assert rep_fh["suppliers"][0]["cost_discipline_pts"] == 20

    pos_free_billed = [_make_po(supplier_id="SUP-FREE-BILL", contract_unit_cost_usd=0.0, actual_unit_cost_usd=5.0)]
    rep_fb = audit_supplier_scorecards(pos_free_billed)
    assert rep_fb["suppliers"][0]["cost_creep_bps"] == 10000
    assert rep_fb["suppliers"][0]["cost_discipline_pts"] == 0
    assert rep_fb["suppliers"][0]["total_overcharge_cents"] == 50000
    assert rep_fb["suppliers"][0]["verdict"] == "NEGOTIATE_REBATE"


def test_exact_decimal_round_half_up_zero_float_drift() -> None:
    # Classic IEEE-754 traps: 2.675 -> $2.68 (268c), 1.005 -> $1.01 (101c), 0.1 + 0.2 = 0.30
    pos = [
        _make_po(
            po_id="PO-DEC-1",
            supplier_id="SUP-DEC",
            ordered_qty=333,
            received_qty=333,
            defect_qty=7,
            contract_unit_cost_usd=2.675,  # 268c ROUND_HALF_UP
            actual_unit_cost_usd=2.995,  # 300c ROUND_HALF_UP
            citation="[po:1]",
        ),
        _make_po(
            po_id="PO-DEC-2",
            supplier_id="SUP-DEC",
            ordered_qty=777,
            received_qty=777,
            defect_qty=3,
            contract_unit_cost_usd=1.005,  # 101c ROUND_HALF_UP
            actual_unit_cost_usd=1.105,  # 111c ROUND_HALF_UP
            citation="[po:2]",
        ),
    ]
    rep = audit_supplier_scorecards(pos)
    exp_contract = 333 * 268 + 777 * 101
    exp_actual = 333 * 300 + 777 * 111
    exp_creep = exp_actual - exp_contract
    exp_defect = 7 * 300 + 3 * 111
    assert rep["total_contract_spend_cents"] == exp_contract
    assert rep["total_actual_spend_cents"] == exp_actual
    assert rep["total_net_cost_creep_cents"] == exp_creep
    assert rep["total_defect_loss_cents"] == exp_defect
    assert rep["total_recoverable_cents"] == exp_creep + exp_defect
    assert rep["creep_conservation_verified"] is True


# ---------------------------------------------------------------------------
# 5. Container Formats, Empty NO_DATA, Action Queue Ties & Non-Mutation
# ---------------------------------------------------------------------------


def test_wrapper_dict_inputs_and_shop_resolution() -> None:
    raw_list = make_demo_supplier_pos(seed=42, shop="List Shop")
    rep_list = audit_supplier_scorecards(raw_list)
    assert rep_list["shop"] == "List Shop"

    rep_pos_wrap = audit_supplier_scorecards({"shop": "Wrapper Shop", "pos": raw_list})
    assert rep_pos_wrap["shop"] == "Wrapper Shop"
    assert rep_pos_wrap["total_actual_spend_cents"] == rep_list["total_actual_spend_cents"]

    rep_po_wrap = audit_supplier_scorecards({"shop": "PO Wrapper", "purchase_orders": raw_list})
    assert rep_po_wrap["shop"] == "PO Wrapper"
    assert rep_po_wrap["total_actual_spend_cents"] == rep_list["total_actual_spend_cents"]

    # Explicit shop argument overrides wrapper shop
    rep_override = audit_supplier_scorecards(
        {"shop": "Ignored Shop", "purchase_orders": raw_list},
        shop="Explicit Shop",
    )
    assert rep_override["shop"] == "Explicit Shop"

    # Tuple input accepted cleanly
    tuple_input: Any = tuple(raw_list)
    rep_tuple = audit_supplier_scorecards(tuple_input)
    assert rep_tuple["po_count"] == 14


def test_empty_pos_returns_no_data_and_renders_cleanly() -> None:
    for empty_in in ([], {"pos": []}, {"purchase_orders": []}, {"shop": "Empty Shop"}):
        rep = audit_supplier_scorecards(empty_in)
        assert rep["schema_version"] == SUPPLIER_SCHEMA_VERSION
        assert rep["status"] == "NO_DATA"
        assert rep["po_count"] == 0
        assert rep["supplier_count"] == 0
        assert rep["total_contract_spend_cents"] == 0
        assert rep["total_actual_spend_cents"] == 0
        assert rep["total_net_cost_creep_cents"] == 0
        assert rep["total_overcharge_cents"] == 0
        assert rep["total_savings_cents"] == 0
        assert rep["total_defect_loss_cents"] == 0
        assert rep["total_recoverable_cents"] == 0
        assert rep["creep_conservation_verified"] is True
        assert rep["creep_conservation_residual_cents"] == 0
        assert rep["score_conservation_verified"] is True
        assert rep["suppliers"] == []
        assert rep["audited_pos"] == []
        assert rep["action_queue"] == []
        assert rep["deterministic"] is True
        assert rep["offline"] is True
        assert rep["free"] is True

        term = render_supplier_terminal(rep)
        md = render_supplier_markdown(rep)
        assert "NO_DATA" in term
        assert "No supplier purchase orders observed." in term
        assert "`NO_DATA`" in md
        assert "_No supplier purchase orders observed._" in md


def test_action_queue_tie_breaks_by_ascending_score_then_supplier_id() -> None:
    # Three DUAL_SOURCE_URGENT suppliers all with $0.00 recoverable_cents:
    #   SUP-Z has score 57 (lower score -> #1)
    #   SUP-B and SUP-A both have score 65 -> SUP-A before SUP-B by supplier_id!
    pos = [
        _make_po(
            po_id="PO-1",
            supplier_id="SUP-Z",
            ordered_qty=100,
            received_qty=60,  # 60% fill -> 12 pts; 0 OTIF + 12 + 25 + 20 = 57
            actual_lead_days=20,
            citation="[po:1]",
        ),
        _make_po(
            po_id="PO-2",
            supplier_id="SUP-B",
            ordered_qty=100,
            received_qty=100,  # 100% fill -> 20 pts; 0 OTIF + 20 + 25 + 20 = 65
            actual_lead_days=20,
            citation="[po:2]",
        ),
        _make_po(
            po_id="PO-3",
            supplier_id="SUP-A",
            ordered_qty=100,
            received_qty=100,  # 100% fill -> 20 pts; 0 OTIF + 20 + 25 + 20 = 65
            actual_lead_days=20,
            citation="[po:3]",
        ),
    ]
    rep = audit_supplier_scorecards(pos)
    actions = rep["action_queue"]
    assert [a["supplier_id"] for a in actions] == ["SUP-Z", "SUP-A", "SUP-B"]
    assert [a["score"] for a in actions] == [57, 65, 65]
    assert [a["recoverable_cents"] for a in actions] == [0, 0, 0]
    assert [a["priority"] for a in actions] == [1, 2, 3]


def test_cents_input_fields_and_optional_field_defaults() -> None:
    minimal_po: dict[str, Any] = {
        "supplier_id": "SUP-MIN",
        "ordered_qty": 100,
        "received_qty": 100,
        "promised_lead_days": 7,
        "actual_lead_days": 7,
        "contract_unit_cost_cents": 500,
        "actual_unit_cost_cents": 550,
    }
    rep = audit_supplier_scorecards([minimal_po])
    po_out = rep["audited_pos"][0]
    assert po_out["po_id"] == "PO-0001"
    assert po_out["supplier_name"] == "SUP-MIN"
    assert po_out["sku"] == "UNSPECIFIED"
    assert po_out["defect_qty"] == 0
    assert po_out["citation"] == "[po:1]"
    assert po_out["cost_creep_cents"] == 5000
    assert po_out["cost_creep_bps"] == 1000


def test_non_mutation_of_caller_inputs_and_global_weights() -> None:
    raw_list = make_demo_supplier_pos(seed=42, shop="Immutable Shop")
    list_snapshot = copy.deepcopy(raw_list)
    wrapper = {"shop": "Immutable Shop", "purchase_orders": copy.deepcopy(raw_list)}
    wrapper_snapshot = copy.deepcopy(wrapper)

    rep_list = audit_supplier_scorecards(raw_list)
    rep_wrap = audit_supplier_scorecards(wrapper)

    assert raw_list == list_snapshot
    assert wrapper == wrapper_snapshot

    rep_snapshot = copy.deepcopy(rep_list)
    _ = render_supplier_terminal(rep_list)
    _ = render_supplier_markdown(rep_list)
    assert rep_list == rep_snapshot

    # Mutating score_weights in returned report must not affect module global SCORE_WEIGHTS
    rep_wrap["score_weights"]["otif"] = 999
    assert SCORE_WEIGHTS["otif"] == 35
    assert sum(SCORE_WEIGHTS.values()) == 100


# ---------------------------------------------------------------------------
# 6. Strict Input Validation (NaN / Inf / bool / Negative / defect > received)
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("bad_creep", [-1, -100, True, False, 300.5, float("nan"), float("inf"), "300"])
def test_validation_rejects_invalid_creep_alert_bps(bad_creep: Any) -> None:
    with pytest.raises(ValueError, match="creep_alert_bps"):
        audit_supplier_scorecards([], creep_alert_bps=bad_creep)


@pytest.mark.parametrize("bad_pct", [-0.1, 100.1, float("nan"), float("inf"), float("-inf"), True, False, None, "abc"])
def test_validation_rejects_invalid_otif_floor_and_defect_ceiling(bad_pct: Any) -> None:
    with pytest.raises(ValueError, match="otif_floor_pct"):
        audit_supplier_scorecards([], otif_floor_pct=bad_pct)
    with pytest.raises(ValueError, match="defect_ceiling_pct"):
        audit_supplier_scorecards([], defect_ceiling_pct=bad_pct)


@pytest.mark.parametrize("bad_ordered", [0, -10, 10.5, True, False, None, float("nan"), float("inf")])
def test_validation_rejects_invalid_ordered_qty(bad_ordered: Any) -> None:
    po = _make_po()
    po["ordered_qty"] = bad_ordered
    with pytest.raises(ValueError, match="ordered_qty"):
        audit_supplier_scorecards([po])


@pytest.mark.parametrize("bad_received", [-1, 10.5, True, False, None, float("nan"), float("inf")])
def test_validation_rejects_invalid_received_qty(bad_received: Any) -> None:
    po = _make_po()
    po["received_qty"] = bad_received
    with pytest.raises(ValueError, match="received_qty"):
        audit_supplier_scorecards([po])


@pytest.mark.parametrize(
    ("received", "bad_defect"),
    [
        (100, -1),
        (100, 101),
        (0, 1),
        (100, 1.5),
        (100, True),
        (100, False),
        (100, None),
        (100, float("nan")),
        (100, float("inf")),
    ],
)
def test_validation_rejects_invalid_defect_qty_and_defect_gt_received(
    received: int, bad_defect: Any
) -> None:
    po = _make_po(ordered_qty=100, received_qty=received)
    po["defect_qty"] = bad_defect
    with pytest.raises(ValueError, match="defect_qty"):
        audit_supplier_scorecards([po])


@pytest.mark.parametrize(
    "field",
    ["contract_unit_cost_usd", "actual_unit_cost_usd", "promised_lead_days", "actual_lead_days"],
)
@pytest.mark.parametrize("bad_val", [-0.01, float("nan"), float("inf"), float("-inf"), True, False, None, "bad"])
def test_validation_rejects_nonfinite_negative_bool_costs_and_lead_days(
    field: str, bad_val: Any
) -> None:
    po = _make_po()
    po[field] = bad_val
    with pytest.raises(ValueError, match=field):
        audit_supplier_scorecards([po])


def test_validation_rejects_missing_required_fields_and_malformed_containers() -> None:
    with pytest.raises(ValueError, match="supplier_id"):
        audit_supplier_scorecards([_make_po(supplier_id="   ")])

    po_no_contract = _make_po()
    del po_no_contract["contract_unit_cost_usd"]
    with pytest.raises(ValueError, match="contract_unit_cost"):
        audit_supplier_scorecards([po_no_contract])

    po_no_actual = _make_po()
    del po_no_actual["actual_unit_cost_usd"]
    with pytest.raises(ValueError, match="actual_unit_cost"):
        audit_supplier_scorecards([po_no_actual])

    bad_row_list: Any = ["not-a-dict"]
    with pytest.raises(ValueError, match="must be a dict"):
        audit_supplier_scorecards(bad_row_list)

    with pytest.raises(ValueError, match="must be a list"):
        audit_supplier_scorecards({"pos": "not-a-list"})

    with pytest.raises(ValueError, match="must be a list"):
        audit_supplier_scorecards({"purchase_orders": 123})

    bad_scalar: Any = 42
    with pytest.raises(ValueError, match="pos must be"):
        audit_supplier_scorecards(bad_scalar)


# ---------------------------------------------------------------------------
# 7. 50-Trial Randomized Conservation & Scorecard Invariant Fuzz Suite
# ---------------------------------------------------------------------------


def test_randomized_50_trial_conservation_and_scorecard_fuzz() -> None:
    rng = random.Random(20261207)

    for trial in range(50):
        n_suppliers = rng.randint(1, 7)
        n_pos = rng.randint(1, 30)
        sup_ids = [f"SUP-FZ-{i + 1}" for i in range(n_suppliers)]

        pos: list[dict[str, Any]] = []
        for idx in range(n_pos):
            sup_id = rng.choice(sup_ids)
            ordered = rng.randint(1, 2000)
            # Mix zero receipts, short shipments, exact fills, and over-shipments
            roll = rng.random()
            if roll < 0.08:
                received = 0
            elif roll < 0.35:
                received = rng.randint(1, ordered)
            elif roll < 0.85:
                received = ordered
            else:
                received = ordered + rng.randint(1, 150)

            defect = 0 if received == 0 else rng.randint(0, max(0, min(received, int(received * 0.25) + 1)))
            promised = rng.randint(1, 30)
            actual = max(0, promised + rng.randint(-5, 15))
            contract_cents = rng.randint(0, 50000)
            # Mix price discounts (-15%), exact contract, and cost creep (+25%)
            delta_factor = Decimal(rng.randint(85, 125)) / Decimal(100)
            actual_cents = int(
                (Decimal(contract_cents) * delta_factor).quantize(Decimal(1), rounding=ROUND_HALF_UP)
            )
            if contract_cents == 0 and rng.random() < 0.5:
                actual_cents = rng.randint(0, 500)

            pos.append(
                {
                    "po_id": f"PO-T{trial}-{idx + 1}",
                    "supplier_id": sup_id,
                    "supplier_name": f"Vendor {sup_id}",
                    "sku": f"SKU-{rng.randint(1, 8)}",
                    "ordered_qty": ordered,
                    "received_qty": received,
                    "defect_qty": defect,
                    "promised_lead_days": promised,
                    "actual_lead_days": actual,
                    "contract_unit_cost_usd": float(Decimal(contract_cents) / Decimal(100)),
                    "actual_unit_cost_usd": float(Decimal(actual_cents) / Decimal(100)),
                    "citation": f"[po:{idx + 1}]",
                }
            )

        creep_bps = rng.choice([0, 150, 300, 500])
        otif_floor = rng.choice([75.0, 90.0, 95.0])
        defect_ceil = rng.choice([1.0, 2.0, 5.0])

        rep = audit_supplier_scorecards(
            pos,
            creep_alert_bps=creep_bps,
            otif_floor_pct=otif_floor,
            defect_ceiling_pct=defect_ceil,
            shop=f"Fuzz Shop {trial}",
        )

        # Deterministic repeatability
        assert rep == audit_supplier_scorecards(
            pos,
            creep_alert_bps=creep_bps,
            otif_floor_pct=otif_floor,
            defect_ceiling_pct=defect_ceil,
            shop=f"Fuzz Shop {trial}",
        )

        # Conservation flags & exact 0c residuals
        assert rep["creep_conservation_verified"] is True
        assert rep["creep_conservation_residual_cents"] == 0
        assert rep["score_conservation_verified"] is True

        suppliers = rep["suppliers"]
        audited = rep["audited_pos"]
        assert len(audited) == n_pos

        assert sum(s["total_contract_spend_cents"] for s in suppliers) == rep["total_contract_spend_cents"]
        assert sum(s["total_actual_spend_cents"] for s in suppliers) == rep["total_actual_spend_cents"]
        assert (
            sum(s["net_cost_creep_cents"] for s in suppliers)
            == rep["total_net_cost_creep_cents"]
            == rep["total_actual_spend_cents"] - rep["total_contract_spend_cents"]
        )
        assert sum(s["total_overcharge_cents"] for s in suppliers) == rep["total_overcharge_cents"]
        assert sum(s["total_savings_cents"] for s in suppliers) == rep["total_savings_cents"]
        assert (
            rep["total_overcharge_cents"] - rep["total_savings_cents"]
            == rep["total_net_cost_creep_cents"]
        )
        assert sum(s["total_defect_loss_cents"] for s in suppliers) == rep["total_defect_loss_cents"]
        assert (
            sum(s["recoverable_cents"] for s in suppliers)
            == rep["total_recoverable_cents"]
            == rep["total_overcharge_cents"] + rep["total_defect_loss_cents"]
        )

        # Exact 100-pt component conservation per supplier
        for s in suppliers:
            cpts = s["component_pts"]
            assert set(cpts.keys()) == set(SCORE_WEIGHTS.keys())
            for k, max_w in SCORE_WEIGHTS.items():
                assert 0 <= cpts[k] <= max_w
            assert sum(cpts.values()) == s["score"]
            assert 0 <= s["score"] <= 100
            assert s["grade"] in SUPPLIER_GRADES
            assert s["verdict"] in SUPPLIER_VERDICTS
            assert math.isfinite(s["otif_pct"])
            assert math.isfinite(s["fill_rate_pct"])
            assert math.isfinite(s["defect_rate_pct"])

        # Action queue ordering invariant: descending recoverable_cents, ascending score, supplier_id
        actions = rep["action_queue"]
        assert [a["priority"] for a in actions] == list(range(1, len(actions) + 1))
        for prev, nxt in zip(actions, actions[1:], strict=False):
            prev_key = (-prev["recoverable_cents"], prev["score"], prev["supplier_id"])
            nxt_key = (-nxt["recoverable_cents"], nxt["score"], nxt["supplier_id"])
            assert prev_key <= nxt_key


# ---------------------------------------------------------------------------
# 8. Terminal & Markdown Renderers: Layout, Sanitization, Escaping & Resilience
# ---------------------------------------------------------------------------


def test_render_supplier_terminal_content_and_single_line_sanitization() -> None:
    pos = make_demo_supplier_pos(seed=42, shop="North\nStar\r\nGoods")
    rep = audit_supplier_scorecards(pos)
    term = render_supplier_terminal(rep)

    assert "OMNI-ONE SUPPLIER OTIF SCORECARD & UNIT COST-CREEP AUDITOR" in term
    assert "North Star Goods" in term
    assert "North\nStar" not in term
    assert SUPPLIER_SCHEMA_VERSION in term
    assert "SUPPLY_RISK_ALERT" in term
    assert "Cost-Creep VERIFIED (0c drift)" in term
    assert "Scorecard VERIFIED (100-pt exact)" in term
    assert "$47,882.00" in term
    assert "$49,038.50" in term
    assert "$1,156.50" in term
    assert "$988.90" in term
    assert "$2,145.40" in term
    for sup_id in (
        "SUP-PACIFIC-TEXTILES",
        "SUP-APEX-CERAMICS",
        "SUP-VALLEY-PACK",
        "SUP-NOVA-ROAST",
    ):
        assert sup_id in term
    assert "#1 [NEGOTIATE_REBATE] SUP-APEX-CERAMICS" in term
    assert "#2 [AUDIT_QUALITY] SUP-NOVA-ROAST" in term
    assert "#3 [DUAL_SOURCE_URGENT] SUP-VALLEY-PACK" in term
    assert "[po:5]" in term
    assert "[po:12]" in term
    assert "[po:9]" in term


def test_render_supplier_markdown_tables_pipe_escaping_and_defensive_empty_dict() -> None:
    pos = [
        _make_po(
            po_id="PO|1\nX",
            supplier_id="SUP|PIPE",
            supplier_name="Pipe | & Line\nBreak Vendor",
            sku="SKU|1",
            contract_unit_cost_usd=10.00,
            actual_unit_cost_usd=11.00,
            citation="[po:1]",
        )
    ]
    rep = audit_supplier_scorecards(pos, shop="Shop | Pipe\nCo")
    md = render_supplier_markdown(rep)

    assert "## Omni-One Supplier OTIF Scorecard & Cost-Creep Auditor: Shop \\| Pipe Co" in md
    assert "`SUP\\|PIPE`" in md
    assert "Pipe \\| & Line Break Vendor" in md
    assert "VERIFIED (`0` cents drift)" in md
    assert "VERIFIED (`100`-pt exact)" in md
    assert "| Priority | Action | Supplier |" in md
    assert "`[po:1]`" in md

    # Defensive rendering on empty / partial dicts never crashes
    assert "NO_DATA" in render_supplier_markdown({})
    assert "NO_DATA" in render_supplier_terminal({})


def test_renderers_preserve_explicit_zero_creep_threshold() -> None:
    pos = [_make_po(contract_unit_cost_usd=10.00, actual_unit_cost_usd=10.00)]
    rep = audit_supplier_scorecards(pos, creep_alert_bps=0)
    assert rep["creep_alert_bps"] == 0

    term = render_supplier_terminal(rep)
    md = render_supplier_markdown(rep)
    assert "Creep Alert >= +0bps" in term
    assert "Cost Creep `< +0bps`" in md
