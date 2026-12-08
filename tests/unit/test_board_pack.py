"""Comprehensive unit tests for Workstream 18B: Deterministic 8-Engine Board Deck & Investor Governance Orchestrator (`boardpack-1.0`)."""
from __future__ import annotations

import copy
import re
from datetime import datetime
from typing import Any

import pytest

from omni_one.packs.board_pack import (
    BOARD_PACK_HTML_CSP,
    BOARD_PACK_SCHEMA_VERSION,
    BOARD_PACK_STATUSES,
    GOVERNANCE_GRADES,
    PILLAR_ENGINE_IDS,
    PILLAR_WEIGHTS,
    RESOLUTION_SEVERITIES,
    SCHEMA_VERSION,
    _grade_for_score,
    _verify_strict_csp_html,
    demo_board_pack_payload,
    format_board_pack_markdown,
    generate_board_pack,
    render_board_pack_html,
    verify_board_pack_merkle_chain,
)

_HEX64_RE = re.compile(r"^[0-9a-f]{64}$")


def _flip_hex_char(hex_str: str) -> str:
    replacement = "0" if hex_str[0] != "0" else "1"
    return replacement + hex_str[1:]


def _make_all_clean_payload() -> dict[str, Any]:
    """Build a realistic all-8-pillars healthy override payload achieving 100/100 Grade A BOARD_READY."""
    payload = demo_board_pack_payload()

    # 1. financial_statements: canonical demo is already 15/15 TIED_OUT_CLEAN
    # 2. subscription_metrics: clear dunning subscribers so involuntary churn == 0
    for row in payload["engine_inputs"]["subscription_metrics"]:
        if row.get("status") == "DUNNING":
            row["status"] = "ACTIVE"
            row["failed_payment_attempts"] = 0
            row["days_past_due"] = 0

    # 3. cash_runway: strong opening cash + NET15 supplier terms -> COMFORTABLE (13/13)
    payload["engine_inputs"]["cash_runway"]["opening_cash_usd"] = 10000.0
    payload["engine_inputs"]["cash_runway"]["supplier_terms"] = "NET15"

    # 4. cap_table: healthy founder control > 50%, clean exits -> HEALTHY (12/12)
    payload["engine_inputs"]["cap_table"]["safes"] = []
    payload["engine_inputs"]["cap_table"]["convertible_notes"] = []
    payload["engine_inputs"]["cap_table"]["round_terms"]["pre_money_valuation_usd"] = 25000000.0
    payload["engine_inputs"]["cap_table"]["round_terms"]["new_money_usd"] = 2000000.0
    payload["engine_inputs"]["cap_table"]["round_terms"]["target_option_pool_pct"] = 8.0
    payload["engine_inputs"]["cap_table"]["new_investors"] = [
        {"holder_id": "INV-1", "name": "Lead VC", "investment_usd": 2000000.0}
    ]
    payload["engine_inputs"]["cap_table"]["exit_valuations_usd"] = [
        35000000.0,
        60000000.0,
        100000000.0,
    ]

    # 5. debt_covenants: fixed term loan only, strong EBITDA & cash -> COMPLIANT (15/15)
    payload["engine_inputs"]["debt_covenants"]["financial_metrics"]["ebitda_usd"] = 2000000.0
    payload["engine_inputs"]["debt_covenants"]["financial_metrics"]["cash_usd"] = 800000.0
    payload["engine_inputs"]["debt_covenants"]["facilities"] = [
        fac
        for fac in payload["engine_inputs"]["debt_covenants"]["facilities"]
        if fac["facility_type"] == "TERM_LOAN"
    ]

    # 6. treasury_sweep: 2 FDIC-insured operating accounts at floor -> OPTIMIZED (11/11)
    payload["engine_inputs"]["treasury_sweep"]["accounts"] = [
        {
            "account_id": "CHK-01",
            "name": "Op Checking",
            "institution": "Bank A",
            "bank_charter": "Bank A",
            "account_type": "DEPOSITORY_CHECKING",
            "balance_usd": 100000.0,
            "apy_pct": 4.85,
        },
        {
            "account_id": "CHK-02",
            "name": "Payroll Checking",
            "institution": "Bank B",
            "bank_charter": "Bank B",
            "account_type": "DEPOSITORY_CHECKING",
            "balance_usd": 100000.0,
            "apy_pct": 4.85,
        },
    ]

    # 7. rev_rec: 3 diversified short-term contracts -> AUDIT_READY with 0 alerts (11/11)
    payload["engine_inputs"]["rev_rec"]["contracts"] = [
        {
            "contract_id": f"CTR-CLEAN-{i}",
            "customer_name": f"Customer {i}",
            "description": "6-Month SaaS",
            "billing_period": "2026-12",
            "contract_value_usd": 12000.0,
            "credit_memos": [],
            "obligations": [
                {
                    "obligation_id": f"POB-{i}",
                    "name": "SaaS Subscription",
                    "ssp_usd": 12000.0,
                    "recognition_method": "RATABLE_MONTHLY",
                    "start_period": "2026-12",
                    "term_months": 6,
                }
            ],
        }
        for i in range(1, 4)
    ]

    # 8. intercompany_consolidation: align IC-03 AR/AP so mismatch == 0 -> CONSOLIDATED_CLEAN (11/11)
    ic = payload["engine_inputs"]["intercompany_consolidation"]
    ic["entities"][0]["balance_sheet"]["interco_receivable"] = 12000.0
    ic["entities"][0]["balance_sheet"]["cash"] += 350.0
    for pair in ic["intercompany_pairs"]:
        if pair["pair_id"] == "IC-03":
            pair["seller_amount_local"] = 12000.0

    return payload


@pytest.fixture(scope="module")
def demo_pack() -> dict[str, Any]:
    return generate_board_pack(demo=True)


@pytest.fixture(scope="module")
def clean_pack() -> dict[str, Any]:
    return generate_board_pack(_make_all_clean_payload())


# ---------------------------------------------------------------------------
# 1. Public Contract, Constants & Top-Level Schema
# ---------------------------------------------------------------------------


def test_public_constants_and_weights_sum_to_100() -> None:
    assert SCHEMA_VERSION == "boardpack-1.0"
    assert BOARD_PACK_SCHEMA_VERSION == "boardpack-1.0"
    assert BOARD_PACK_HTML_CSP == "default-src 'none'; style-src 'unsafe-inline'; img-src data:;"
    assert PILLAR_ENGINE_IDS == (
        "financial_statements",
        "subscription_metrics",
        "cash_runway",
        "cap_table",
        "debt_covenants",
        "treasury_sweep",
        "rev_rec",
        "intercompany_consolidation",
    )
    assert len(PILLAR_ENGINE_IDS) == 8
    assert tuple(PILLAR_WEIGHTS.keys()) == PILLAR_ENGINE_IDS
    assert tuple(PILLAR_WEIGHTS.values()) == (15, 12, 13, 12, 15, 11, 11, 11)
    assert sum(PILLAR_WEIGHTS.values()) == 100
    assert BOARD_PACK_STATUSES == (
        "BOARD_READY",
        "ACTION_ITEMS_REQUIRED",
        "CRITICAL_GOVERNANCE_ALERT",
    )
    assert GOVERNANCE_GRADES == ("A", "B", "C", "D", "F")
    assert RESOLUTION_SEVERITIES == ("CRITICAL", "HIGH", "MEDIUM", "INFO")


def test_top_level_required_keys_and_types(demo_pack: dict[str, Any]) -> None:
    required_keys = {
        "schema_version",
        "company_name",
        "quarter",
        "prepared_for",
        "generated_at",
        "status",
        "governance_score",
        "governance_grade",
        "summary",
        "summary_text",
        "pillar_count",
        "pillars",
        "governance_rubric",
        "board_resolutions",
        "executive_kpis",
        "merkle_chain",
        "board_pack_merkle_root",
        "all_subengines_verified",
        "merkle_chain_verified",
        "governance_score_valid",
        "strict_csp_html_verified",
        "rendered_markdown",
        "rendered_html",
        "deterministic",
        "offline",
        "free",
    }
    assert required_keys.issubset(demo_pack.keys())
    assert demo_pack["schema_version"] == "boardpack-1.0"
    assert demo_pack["company_name"] == "Omni-One Holdings Inc."
    assert demo_pack["quarter"] == "2026-Q4"
    assert demo_pack["prepared_for"] == "Board of Directors & Institutional Investors"
    assert demo_pack["pillar_count"] == 8
    assert isinstance(demo_pack["governance_score"], int)
    assert isinstance(demo_pack["governance_grade"], str)
    assert demo_pack["summary"] == demo_pack["summary_text"]
    assert demo_pack["deterministic"] is True
    assert demo_pack["offline"] is True
    assert demo_pack["free"] is True


def test_generated_at_is_timezone_aware_utc_iso8601(demo_pack: dict[str, Any]) -> None:
    dt = datetime.fromisoformat(demo_pack["generated_at"])
    assert dt.tzinfo is not None
    assert dt.utcoffset() is not None
    assert dt.utcoffset().total_seconds() == 0.0


def test_demo_flag_and_demo_payload_produce_identical_seal(demo_pack: dict[str, Any]) -> None:
    from_payload = generate_board_pack(demo_board_pack_payload())
    assert from_payload["board_pack_merkle_root"] == demo_pack["board_pack_merkle_root"]
    assert from_payload["governance_score"] == demo_pack["governance_score"]
    assert from_payload["governance_grade"] == demo_pack["governance_grade"]
    assert from_payload["status"] == demo_pack["status"]
    assert from_payload["board_resolutions"] == demo_pack["board_resolutions"]
    assert from_payload["rendered_markdown"] == demo_pack["rendered_markdown"]
    assert from_payload["rendered_html"] == demo_pack["rendered_html"]


def test_determinism_across_repeated_executions() -> None:
    r1 = generate_board_pack(demo=True)
    r2 = generate_board_pack(demo=True)
    assert r1["board_pack_merkle_root"] == r2["board_pack_merkle_root"]
    assert r1["merkle_chain"] == r2["merkle_chain"]
    assert r1["pillars"] == r2["pillars"]
    assert r1["governance_rubric"] == r2["governance_rubric"]
    assert r1["board_resolutions"] == r2["board_resolutions"]
    assert r1["executive_kpis"] == r2["executive_kpis"]
    assert r1["rendered_markdown"] == r2["rendered_markdown"]
    assert r1["rendered_html"] == r2["rendered_html"]


# ---------------------------------------------------------------------------
# 2. Demo Golden Metrics & All 8 Institutional Pillars
# ---------------------------------------------------------------------------


def test_demo_golden_governance_summary_and_invariants(demo_pack: dict[str, Any]) -> None:
    assert demo_pack["governance_score"] == 63
    assert demo_pack["governance_grade"] == "D"
    assert demo_pack["status"] == "CRITICAL_GOVERNANCE_ALERT"
    assert demo_pack["all_subengines_verified"] is True
    assert demo_pack["merkle_chain_verified"] is True
    assert demo_pack["governance_score_valid"] is True
    assert demo_pack["strict_csp_html_verified"] is True
    assert _HEX64_RE.match(demo_pack["board_pack_merkle_root"])


def test_pillar_order_matches_canonical_engine_ids(demo_pack: dict[str, Any]) -> None:
    ids = tuple(p["pillar_id"] for p in demo_pack["pillars"])
    assert ids == PILLAR_ENGINE_IDS
    rubric_ids = tuple(r["pillar_id"] for r in demo_pack["governance_rubric"])
    assert rubric_ids == PILLAR_ENGINE_IDS


def test_pillar_1_financial_statements_golden(demo_pack: dict[str, Any]) -> None:
    p = demo_pack["pillars"][0]
    assert p["pillar_id"] == "financial_statements"
    assert p["status"] == "TIED_OUT_CLEAN"
    assert p["verified"] is True
    assert p["verification_checks"] == {
        "balance_sheet_balanced": True,
        "retained_earnings_reconciled": True,
        "cash_flow_reconciled": True,
        "three_statement_tied_out": True,
    }
    assert p["earned_points"] == 15
    assert p["max_points"] == 15
    assert p["alert_count"] == 0
    assert p["merkle_root_source"] == "derived:rfc6962_canonical_sha256"
    assert _HEX64_RE.match(p["merkle_root"])
    assert p["kpis"]["net_revenue_cents"] == 46_075_000
    assert p["kpis"]["ebitda_cents"] == 8_327_000
    assert p["kpis"]["net_income_cents"] == 5_662_760


def test_pillar_2_subscription_metrics_golden(demo_pack: dict[str, Any]) -> None:
    p = demo_pack["pillars"][1]
    assert p["pillar_id"] == "subscription_metrics"
    assert p["status"] == "HYPERGROWTH"
    assert p["verified"] is True
    assert p["verification_checks"] == {"mrr_conservation_verified": True}
    assert p["earned_points"] == 10
    assert p["max_points"] == 12
    assert p["alert_count"] == 3
    assert p["merkle_root_source"] == "derived:rfc6962_canonical_sha256"
    assert p["kpis"]["ending_mrr_cents"] == 106_600
    assert p["kpis"]["arr_cents"] == 1_279_200
    assert p["kpis"]["nrr_pct"] == 113.99
    assert p["kpis"]["dunning_at_risk_arr_cents"] == 284_400


def test_pillar_3_cash_runway_golden(demo_pack: dict[str, Any]) -> None:
    p = demo_pack["pillars"][2]
    assert p["pillar_id"] == "cash_runway"
    assert p["status"] == "SQUEEZE_RISK"
    assert p["verified"] is True
    assert p["verification_checks"] == {"conservation_verified": True}
    assert p["earned_points"] == 4
    assert p["max_points"] == 13
    assert p["alert_count"] == 4
    assert p["merkle_root_source"] == "derived:rfc6962_canonical_sha256"
    assert p["kpis"]["trough_balance_cents"] == -17_340
    assert p["kpis"]["trough_day"] == 3
    assert p["kpis"]["best_term_alternative"] == "NET15"
    assert p["kpis"]["best_term_lift_cents"] == 93_440


def test_pillar_4_cap_table_golden(demo_pack: dict[str, Any]) -> None:
    p = demo_pack["pillars"][3]
    assert p["pillar_id"] == "cap_table"
    assert p["status"] == "CONTROL_ALERT"
    assert p["verified"] is True
    assert p["verification_checks"] == {
        "share_conservation_verified": True,
        "ownership_conservation_verified": True,
        "exit_conservation_verified": True,
    }
    assert p["earned_points"] == 8
    assert p["max_points"] == 12
    assert p["alert_count"] == 4
    assert p["merkle_root_source"] == "native:cap_table_merkle_root"
    assert p["kpis"]["post_money_valuation_cents"] == 1_500_000_000
    assert p["kpis"]["founder_post_pct"] == 49.96


def test_pillar_5_debt_covenants_golden(demo_pack: dict[str, Any]) -> None:
    p = demo_pack["pillars"][4]
    assert p["pillar_id"] == "debt_covenants"
    assert p["status"] == "COVENANT_BREACH"
    assert p["verified"] is True
    assert p["verification_checks"] == {
        "amortization_conservation_verified": True,
        "debt_service_conservation_verified": True,
        "journal_balanced": True,
    }
    assert p["earned_points"] == 4
    assert p["max_points"] == 15
    assert p["alert_count"] == 4
    assert p["merkle_root_source"] == "native:debt_merkle_root"
    assert p["kpis"]["total_debt_cents"] == 118_000_000
    assert p["kpis"]["covenant_breach_count"] == 2
    assert p["kpis"]["dscr"] == 0.99
    assert p["kpis"]["fccr"] == 0.83


def test_pillar_6_treasury_sweep_golden(demo_pack: dict[str, Any]) -> None:
    p = demo_pack["pillars"][5]
    assert p["pillar_id"] == "treasury_sweep"
    assert p["status"] == "FDIC_RISK_CRITICAL"
    assert p["verified"] is True
    assert p["verification_checks"] == {
        "sweep_conservation_verified": True,
        "transfer_conservation_verified": True,
        "fdic_compliance_verified": True,
        "liquidity_floor_verified": True,
        "journal_balanced": True,
    }
    assert p["earned_points"] == 4
    assert p["max_points"] == 11
    assert p["alert_count"] == 4
    assert p["merkle_root_source"] == "native:treasury_merkle_root"
    assert p["kpis"]["total_cash_cents"] == 145_000_000
    assert p["kpis"]["pre_sweep_uninsured_cents"] == 80_000_000
    assert p["kpis"]["post_sweep_uninsured_cents"] == 0
    assert p["kpis"]["incremental_gross_yield_cents"] == 5_311_492


def test_pillar_7_rev_rec_golden(demo_pack: dict[str, Any]) -> None:
    p = demo_pack["pillars"][6]
    assert p["pillar_id"] == "rev_rec"
    assert p["status"] == "AUDIT_READY"
    assert p["verified"] is True
    assert p["verification_checks"] == {
        "ssp_conservation_verified": True,
        "recognition_conservation_verified": True,
        "rollforward_conservation_verified": True,
        "liability_split_verified": True,
        "journal_balanced": True,
    }
    assert p["earned_points"] == 10
    assert p["max_points"] == 11
    assert p["alert_count"] == 4
    assert p["merkle_root_source"] == "native:revrec_merkle_root"
    assert p["kpis"]["ending_deferred_cents"] == 8_040_000
    assert p["kpis"]["period_recognized_cents"] == 1_210_000
    assert p["kpis"]["book_to_bill_ratio"] == 1.49


def test_pillar_8_intercompany_consolidation_golden(demo_pack: dict[str, Any]) -> None:
    p = demo_pack["pillars"][7]
    assert p["pillar_id"] == "intercompany_consolidation"
    assert p["status"] == "RECONCILIATION_ACTION_NEEDED"
    assert p["verified"] is True
    assert p["verification_checks"] == {
        "all_entities_balanced": True,
        "eliminations_balanced": True,
        "consolidated_balanced": True,
        "consolidation_conservation_verified": True,
        "cta_conservation_verified": True,
    }
    assert p["earned_points"] == 8
    assert p["max_points"] == 11
    assert p["alert_count"] == 3
    assert p["merkle_root_source"] == "native:consolidation_merkle_root"
    assert p["kpis"]["consolidated_revenue_cents"] == 50_380_000
    assert p["kpis"]["total_eliminations_cents"] == 12_955_000
    assert p["kpis"]["total_mismatch_cents"] == 35_000


def test_executive_kpis_rollup_parity(demo_pack: dict[str, Any]) -> None:
    k = demo_pack["executive_kpis"]
    assert k["gaap_net_revenue_usd"] == 460750.0
    assert k["arr_usd"] == 12792.0
    assert k["total_debt_usd"] == 1180000.0
    assert k["treasury_total_cash_usd"] == 1450000.0
    assert k["pre_sweep_uninsured_usd"] == 800000.0
    assert k["deferred_revenue_ending_usd"] == 80400.0
    assert k["consolidated_revenue_usd"] == 503800.0
    assert k["total_alerts_count"] == sum(p["alert_count"] for p in demo_pack["pillars"])
    assert k["resolution_count"] == len(demo_pack["board_resolutions"])
    assert k["total_resolution_exposure_cents"] == sum(
        r["impact_usd_cents"] for r in demo_pack["board_resolutions"]
    )


# ---------------------------------------------------------------------------
# 3. Merkle-of-Merkles Provenance Chain & 1-Cent Tamper Sensitivity
# ---------------------------------------------------------------------------


def test_merkle_chain_structure_and_inclusion_proofs(demo_pack: dict[str, Any]) -> None:
    mc = demo_pack["merkle_chain"]
    assert mc["algorithm"] == "SHA-256-Merkle-RFC6962"
    assert mc["domain_separation"] == {"leaf_prefix_hex": "00", "node_prefix_hex": "01"}
    assert mc["leaf_count"] == 8
    assert mc["tree_depth"] == 3
    assert mc["native_root_count"] == 5
    assert mc["derived_root_count"] == 3
    assert mc["verified"] is True
    assert mc["board_pack_merkle_root"] == demo_pack["board_pack_merkle_root"]

    commitments = mc["pillar_commitments"]
    assert len(commitments) == 8
    for comm, pillar in zip(commitments, demo_pack["pillars"], strict=True):
        assert comm["pillar_id"] == pillar["pillar_id"]
        assert comm["child_merkle_root"] == pillar["merkle_root"]
        assert comm["leaf_hash"] == pillar["merkle_leaf_hash"]
        assert _HEX64_RE.match(comm["child_merkle_root"])
        assert _HEX64_RE.match(comm["leaf_hash"])
        assert len(comm["merkle_proof"]) == 3


def test_independent_merkle_chain_verifier_passes(
    demo_pack: dict[str, Any],
    clean_pack: dict[str, Any],
) -> None:
    v_demo = verify_board_pack_merkle_chain(demo_pack)
    assert v_demo["verified"] is True
    assert v_demo["failed_checks"] == []
    assert v_demo["recomputed_root"] == demo_pack["board_pack_merkle_root"]

    v_clean = verify_board_pack_merkle_chain(clean_pack)
    assert v_clean["verified"] is True
    assert v_clean["failed_checks"] == []
    assert v_clean["recomputed_root"] != demo_pack["board_pack_merkle_root"]


@pytest.mark.parametrize(
    ("engine_id", "mutator"),
    [
        (
            "financial_statements",
            lambda d: d["income_activity"].__setitem__(
                "gross_revenue_usd", d["income_activity"]["gross_revenue_usd"] + 0.01
            ),
        ),
        (
            "subscription_metrics",
            lambda lst: lst[0].__setitem__("curr_mrr_usd", lst[0]["curr_mrr_usd"] + 0.01),
        ),
        (
            "cash_runway",
            lambda d: d.__setitem__("opening_cash_usd", d["opening_cash_usd"] + 0.01),
        ),
        (
            "cap_table",
            lambda d: d["round_terms"].__setitem__(
                "pre_money_valuation_usd",
                d["round_terms"]["pre_money_valuation_usd"] + 0.01,
            ),
        ),
        (
            "debt_covenants",
            lambda d: d["facilities"][0].__setitem__(
                "opening_principal_usd",
                d["facilities"][0]["opening_principal_usd"] + 0.01,
            ),
        ),
        (
            "treasury_sweep",
            lambda d: d["accounts"][0].__setitem__(
                "balance_usd", d["accounts"][0]["balance_usd"] + 0.01
            ),
        ),
        (
            "rev_rec",
            lambda d: d["contracts"][0].__setitem__(
                "contract_value_usd", d["contracts"][0]["contract_value_usd"] + 0.01
            ),
        ),
        (
            "intercompany_consolidation",
            lambda d: d["entities"][0]["income_statement"].__setitem__(
                "revenue", d["entities"][0]["income_statement"]["revenue"] + 0.01
            ),
        ),
    ],
)
def test_one_cent_mutation_in_each_pillar_mutates_child_and_master_merkle_root(
    demo_pack: dict[str, Any],
    engine_id: str,
    mutator: Any,
) -> None:
    payload = demo_board_pack_payload()
    mutator(payload["engine_inputs"][engine_id])
    mutated = generate_board_pack(payload, include_html=False)

    base_roots = {p["pillar_id"]: p["merkle_root"] for p in demo_pack["pillars"]}
    mut_roots = {p["pillar_id"]: p["merkle_root"] for p in mutated["pillars"]}

    # Target pillar's child root and leaf hash MUST change
    assert mut_roots[engine_id] != base_roots[engine_id]
    # All other 7 pillars' child roots MUST remain strictly unchanged
    for other_id in PILLAR_ENGINE_IDS:
        if other_id != engine_id:
            assert mut_roots[other_id] == base_roots[other_id]
    # Master board_pack_merkle_root MUST mutate and remain cryptographically valid
    assert mutated["board_pack_merkle_root"] != demo_pack["board_pack_merkle_root"]
    assert mutated["merkle_chain_verified"] is True
    assert verify_board_pack_merkle_chain(mutated)["verified"] is True


def test_tamper_master_merkle_root_fails_verification(demo_pack: dict[str, Any]) -> None:
    tampered = copy.deepcopy(demo_pack)
    tampered["board_pack_merkle_root"] = _flip_hex_char(tampered["board_pack_merkle_root"])
    ver = verify_board_pack_merkle_chain(tampered)
    assert ver["verified"] is False
    assert "board_pack_merkle_root" in ver["failed_checks"]


def test_tamper_child_root_in_commitment_fails_verification(demo_pack: dict[str, Any]) -> None:
    tampered = copy.deepcopy(demo_pack)
    tampered["merkle_chain"]["pillar_commitments"][4]["child_merkle_root"] = _flip_hex_char(
        tampered["merkle_chain"]["pillar_commitments"][4]["child_merkle_root"]
    )
    ver = verify_board_pack_merkle_chain(tampered)
    assert ver["verified"] is False
    assert "leaf_hash:debt_covenants" in ver["failed_checks"]
    assert "board_pack_merkle_root" in ver["failed_checks"]


def test_tamper_merkle_proof_sibling_fails_verification(demo_pack: dict[str, Any]) -> None:
    tampered = copy.deepcopy(demo_pack)
    tampered["merkle_chain"]["pillar_commitments"][0]["merkle_proof"][0]["hash"] = _flip_hex_char(
        tampered["merkle_chain"]["pillar_commitments"][0]["merkle_proof"][0]["hash"]
    )
    ver = verify_board_pack_merkle_chain(tampered)
    assert ver["verified"] is False
    assert "merkle_proof:financial_statements" in ver["failed_checks"]


def test_tamper_company_metadata_after_sealing_fails_verification(demo_pack: dict[str, Any]) -> None:
    tampered = copy.deepcopy(demo_pack)
    tampered["company_name"] = "Tampered Corp"
    ver = verify_board_pack_merkle_chain(tampered)
    assert ver["verified"] is False
    assert "board_pack_merkle_root" in ver["failed_checks"]


def test_verify_merkle_chain_rejects_non_dict() -> None:
    bad_input: Any = "not-a-dict"
    ver = verify_board_pack_merkle_chain(bad_input)
    assert ver["verified"] is False


# ---------------------------------------------------------------------------
# 4. 100-Point Governance Rubric, Score Invariants & Grade Boundaries
# ---------------------------------------------------------------------------


def test_rubric_sum_invariants_and_sub_breakdowns(demo_pack: dict[str, Any]) -> None:
    rubric = demo_pack["governance_rubric"]
    assert len(rubric) == 8
    assert sum(r["max_points"] for r in rubric) == 100
    assert sum(r["earned_points"] for r in rubric) == demo_pack["governance_score"]
    assert 0 <= demo_pack["governance_score"] <= 100
    assert demo_pack["governance_score_valid"] is True

    for item in rubric:
        assert item["deducted_points"] == item["max_points"] - item["earned_points"]
        assert sum(b["max"] for b in item["breakdown"]) == item["max_points"]
        assert sum(b["earned"] for b in item["breakdown"]) == item["earned_points"]
        assert 0 <= item["earned_points"] <= item["max_points"]


@pytest.mark.parametrize(
    ("score", "expected_grade"),
    [
        (100, "A"),
        (90, "A"),
        (89, "B"),
        (80, "B"),
        (79, "C"),
        (70, "C"),
        (69, "D"),
        (60, "D"),
        (59, "F"),
        (0, "F"),
    ],
)
def test_governance_grade_boundaries(score: int, expected_grade: str) -> None:
    assert _grade_for_score(score) == expected_grade


def test_all_clean_overrides_achieve_100_grade_a_board_ready(clean_pack: dict[str, Any]) -> None:
    assert clean_pack["governance_score"] == 100
    assert clean_pack["governance_grade"] == "A"
    assert clean_pack["status"] == "BOARD_READY"
    assert clean_pack["board_resolutions"] == []
    assert clean_pack["all_subengines_verified"] is True
    assert clean_pack["merkle_chain_verified"] is True
    assert clean_pack["governance_score_valid"] is True
    assert clean_pack["strict_csp_html_verified"] is True
    for p in clean_pack["pillars"]:
        assert p["earned_points"] == p["max_points"]


def test_action_items_required_status_when_criticals_cleared_but_medium_remains() -> None:
    # Start from all-clean 100/100, keep demo intercompany $350 mismatch (MEDIUM resolution)
    payload = _make_all_clean_payload()
    payload["engine_inputs"]["intercompany_consolidation"] = demo_board_pack_payload()[
        "engine_inputs"
    ]["intercompany_consolidation"]
    res = generate_board_pack(payload, include_html=False)
    assert res["governance_score"] == 97
    assert res["governance_grade"] == "A"
    assert res["status"] == "ACTION_ITEMS_REQUIRED"
    assert len(res["board_resolutions"]) == 1
    assert res["board_resolutions"][0]["severity"] == "MEDIUM"
    assert res["board_resolutions"][0]["resolution_id"] == "RES-INTERCO-SUSPENSE-CLEAR"


def test_grade_f_when_financial_statements_shows_net_loss_and_negative_ocf() -> None:
    payload = demo_board_pack_payload()
    fs = payload["engine_inputs"]["financial_statements"]
    # Drive operating loss + negative OCF while keeping opening BS balanced
    fs["income_activity"]["gross_revenue_usd"] = 120000.0
    fs["income_activity"]["returns_and_discounts_usd"] = 5000.0
    fs["income_activity"]["cogs_usd"] = 85000.0
    res = generate_board_pack(payload, include_html=False)
    assert res["governance_score"] < 60
    assert res["governance_grade"] == "F"
    assert res["status"] == "CRITICAL_GOVERNANCE_ALERT"
    res_ids = {r["resolution_id"] for r in res["board_resolutions"]}
    assert "RES-FS-NET-LOSS-PLAN" in res_ids
    assert "RES-FS-NEG-OCF-BRIDGE" in res_ids


def test_fixing_debt_covenants_alone_increases_score_by_11_points(demo_pack: dict[str, Any]) -> None:
    clean_debt = _make_all_clean_payload()["engine_inputs"]["debt_covenants"]
    res = generate_board_pack({"engine_inputs": {"debt_covenants": clean_debt}}, include_html=False)
    # Demo debt was 4/15; clean debt is 15/15 -> +11 points (63 -> 74, Grade C)
    assert res["governance_score"] == demo_pack["governance_score"] + 11
    assert res["governance_grade"] == "C"
    assert res["pillars"][4]["status"] == "COMPLIANT"
    assert res["pillars"][4]["earned_points"] == 15


def test_fixing_treasury_sweep_alone_increases_score_by_7_points(demo_pack: dict[str, Any]) -> None:
    clean_ts = _make_all_clean_payload()["engine_inputs"]["treasury_sweep"]
    res = generate_board_pack({"engine_inputs": {"treasury_sweep": clean_ts}}, include_html=False)
    # Demo treasury was 4/11; clean treasury is 11/11 -> +7 points (63 -> 70, Grade C)
    assert res["governance_score"] == demo_pack["governance_score"] + 7
    assert res["governance_grade"] == "C"
    assert res["pillars"][5]["status"] == "OPTIMIZED"
    assert res["pillars"][5]["earned_points"] == 11


def test_fixing_cash_runway_alone_increases_score_by_9_points(demo_pack: dict[str, Any]) -> None:
    clean_rw = _make_all_clean_payload()["engine_inputs"]["cash_runway"]
    res = generate_board_pack({"engine_inputs": {"cash_runway": clean_rw}}, include_html=False)
    # Demo cash runway was 4/13; clean cash runway is 13/13 -> +9 points (63 -> 72, Grade C)
    assert res["governance_score"] == demo_pack["governance_score"] + 9
    assert res["governance_grade"] == "C"
    assert res["pillars"][2]["status"] == "COMFORTABLE"
    assert res["pillars"][2]["earned_points"] == 13


# ---------------------------------------------------------------------------
# 5. Prioritized Dollar-Quantified Board Resolutions
# ---------------------------------------------------------------------------


def test_demo_resolutions_strict_deterministic_ranking(demo_pack: dict[str, Any]) -> None:
    resolutions = demo_pack["board_resolutions"]
    assert len(resolutions) == 9
    sort_keys = [
        (r["severity_rank"], -r["impact_usd_cents"], r["resolution_id"]) for r in resolutions
    ]
    assert sort_keys == sorted(sort_keys)
    assert [r["rank"] for r in resolutions] == list(range(1, len(resolutions) + 1))

    # Top 3 CRITICAL motions sorted descending by impact_usd_cents
    assert [r["resolution_id"] for r in resolutions[:3]] == [
        "RES-DEBT-COVENANT-CURE",
        "RES-TREASURY-FDIC-SWEEP",
        "RES-RUNWAY-DEFICIT-BRIDGE",
    ]
    assert [r["severity"] for r in resolutions[:3]] == ["CRITICAL", "CRITICAL", "CRITICAL"]
    assert resolutions[0]["impact_usd_cents"] == 118_000_000
    assert resolutions[1]["impact_usd_cents"] == 80_000_000
    assert resolutions[2]["impact_usd_cents"] == 93_440


def test_resolutions_exact_cent_to_usd_parity(demo_pack: dict[str, Any]) -> None:
    for r in demo_pack["board_resolutions"]:
        assert isinstance(r["impact_usd_cents"], int)
        assert not isinstance(r["impact_usd_cents"], bool)
        assert r["impact_usd_cents"] >= 0
        assert round(r["impact_usd"] * 100) == r["impact_usd_cents"]
        assert r["pillar_id"] in PILLAR_ENGINE_IDS
        assert r["owner"]
        assert r["target_timeline"]
        assert r["citation"]


def test_cash_runway_tight_generates_high_buffer_restore_resolution() -> None:
    payload = _make_all_clean_payload()
    # SPLIT_50_50 with $850 opening cash produces TIGHT (trough $293.80 < $500 safety buffer)
    rw = demo_board_pack_payload()["engine_inputs"]["cash_runway"]
    rw["supplier_terms"] = "SPLIT_50_50"
    payload["engine_inputs"]["cash_runway"] = rw
    res = generate_board_pack(payload, include_html=False)
    assert res["pillars"][2]["status"] == "TIGHT"
    assert res["status"] == "ACTION_ITEMS_REQUIRED"
    assert len(res["board_resolutions"]) == 1
    assert res["board_resolutions"][0]["resolution_id"] == "RES-RUNWAY-BUFFER-RESTORE"
    assert res["board_resolutions"][0]["severity"] == "HIGH"


def test_subscription_metrics_churn_alert_resolution() -> None:
    payload = _make_all_clean_payload()
    # Construct high-churn subscription ledger triggering CONTRACTION_RISK
    payload["engine_inputs"]["subscription_metrics"] = [
        {
            "subscriber_id": f"SUB-CHURN-{i}",
            "plan": "Pro ($200/mo)",
            "status": "CHURNED" if i <= 3 else "ACTIVE",
            "prev_mrr_usd": 200.0,
            "curr_mrr_usd": 0.0 if i <= 3 else 200.0,
            "failed_payment_attempts": 0,
            "days_past_due": 0,
            "months_active": 6,
        }
        for i in range(1, 6)
    ]
    res = generate_board_pack(payload, include_html=False)
    assert res["pillars"][1]["status"] in ("CONTRACTION_RISK", "CHURN_ALERT")
    res_ids = {r["resolution_id"] for r in res["board_resolutions"]}
    assert "RES-SUBS-RETENTION-SAVE" in res_ids


def test_treasury_sweep_recommended_generates_yield_resolution() -> None:
    payload = _make_all_clean_payload()
    # $300k across 2 insured banks at 0.5% APY -> no FDIC breach, but SWEEP_ACTION_RECOMMENDED
    payload["engine_inputs"]["treasury_sweep"]["accounts"] = [
        {
            "account_id": "CHK-01",
            "name": "Op Checking",
            "institution": "Bank A",
            "bank_charter": "Bank A",
            "account_type": "DEPOSITORY_CHECKING",
            "balance_usd": 150000.0,
            "apy_pct": 0.50,
        },
        {
            "account_id": "CHK-02",
            "name": "Payroll Checking",
            "institution": "Bank B",
            "bank_charter": "Bank B",
            "account_type": "DEPOSITORY_CHECKING",
            "balance_usd": 150000.0,
            "apy_pct": 0.50,
        },
    ]
    res = generate_board_pack(payload, include_html=False)
    assert res["pillars"][5]["status"] == "SWEEP_ACTION_RECOMMENDED"
    res_ids = {r["resolution_id"] for r in res["board_resolutions"]}
    assert "RES-TREASURY-YIELD-SWEEP" in res_ids


# ---------------------------------------------------------------------------
# 6. Custom Per-Engine Overrides & Metadata Precedence
# ---------------------------------------------------------------------------


def test_partial_single_engine_override_marks_only_that_pillar_custom() -> None:
    clean_ts = _make_all_clean_payload()["engine_inputs"]["treasury_sweep"]
    res = generate_board_pack({"engine_inputs": {"treasury_sweep": clean_ts}}, include_html=False)
    custom_flags = {p["pillar_id"]: p["used_custom_override"] for p in res["pillars"]}
    assert custom_flags["treasury_sweep"] is True
    for pid in PILLAR_ENGINE_IDS:
        if pid != "treasury_sweep":
            assert custom_flags[pid] is False


def test_subscription_metrics_override_accepts_wrapper_dict() -> None:
    records = demo_board_pack_payload()["engine_inputs"]["subscription_metrics"]
    res = generate_board_pack(
        {
            "engine_inputs": {
                "subscription_metrics": {
                    "records": records,
                    "gross_margin_pct": 75.0,
                    "period_label": "2026-12",
                }
            }
        },
        include_html=False,
    )
    assert res["pillars"][1]["used_custom_override"] is True
    assert res["pillars"][1]["verified"] is True


def test_cash_runway_override_accepts_direct_close_dict() -> None:
    close_doc = demo_board_pack_payload()["engine_inputs"]["cash_runway"]["close"]
    res = generate_board_pack(
        {"engine_inputs": {"cash_runway": close_doc}},
        include_html=False,
    )
    assert res["pillars"][2]["used_custom_override"] is True
    assert res["pillars"][2]["verified"] is True


def test_debt_covenants_override_supports_sofr_shock_bps(demo_pack: dict[str, Any]) -> None:
    dc_payload = demo_board_pack_payload()["engine_inputs"]["debt_covenants"]
    dc_payload["sofr_shock_bps"] = 300
    res = generate_board_pack({"engine_inputs": {"debt_covenants": dc_payload}}, include_html=False)
    assert res["pillars"][4]["kpis"]["annual_debt_service_cents"] > (
        demo_pack["pillars"][4]["kpis"]["annual_debt_service_cents"]
    )
    assert res["pillars"][4]["merkle_root"] != demo_pack["pillars"][4]["merkle_root"]
    assert res["board_pack_merkle_root"] != demo_pack["board_pack_merkle_root"]


def test_metadata_override_precedence() -> None:
    # Payload metadata used when kwargs stay default
    r1 = generate_board_pack(
        {
            "company_name": "Meridian Commerce Group",
            "quarter": "2027-Q1",
            "prepared_for": "Series B Lead Investors",
        },
        include_html=False,
    )
    assert r1["company_name"] == "Meridian Commerce Group"
    assert r1["quarter"] == "2027-Q1"
    assert r1["prepared_for"] == "Series B Lead Investors"

    # Explicit non-default kwargs override payload metadata
    r2 = generate_board_pack(
        {
            "company_name": "Meridian Commerce Group",
            "quarter": "2027-Q1",
            "prepared_for": "Series B Lead Investors",
        },
        company_name="Apex Global Holdings",
        quarter="2027-Q2",
        prepared_for="Audit Committee",
        include_html=False,
    )
    assert r2["company_name"] == "Apex Global Holdings"
    assert r2["quarter"] == "2027-Q2"
    assert r2["prepared_for"] == "Audit Committee"
    assert r2["board_pack_merkle_root"] != r1["board_pack_merkle_root"]


# ---------------------------------------------------------------------------
# 7. Strict-CSP Zero-CDN Printable HTML & include_html=False
# ---------------------------------------------------------------------------


def test_html_enforces_strict_csp_zero_cdn_and_zero_jpeg(demo_pack: dict[str, Any]) -> None:
    html_doc = demo_pack["rendered_html"]
    assert demo_pack["strict_csp_html_verified"] is True
    assert f'<meta http-equiv="Content-Security-Policy" content="{BOARD_PACK_HTML_CSP}">' in html_doc
    assert "http://" not in html_doc.lower()
    assert "https://" not in html_doc.lower()
    assert "//cdn" not in html_doc.lower()
    assert ".jpg" not in html_doc.lower()
    assert ".jpeg" not in html_doc.lower()
    assert "<script" not in html_doc.lower()
    assert "<link" not in html_doc.lower()
    assert ".tbl-wrap" in html_doc
    assert "overflow-x: auto" in html_doc
    assert "@media print" in html_doc


def test_html_contains_inline_svg_8_pillar_scorecard_and_merkle_footer(
    demo_pack: dict[str, Any],
) -> None:
    html_doc = demo_pack["rendered_html"]
    assert "<svg" in html_doc
    assert "</svg>" in html_doc
    assert "Board Readiness Governance Score 63 out of 100, Grade D" in html_doc
    for short_label in (
        "GAAP Financials",
        "Subscriptions",
        "Cash Runway",
        "Cap Table",
        "Debt Covenants",
        "Treasury Sweep",
        "ASC 606 RevRec",
        "Consolidation",
    ):
        assert short_label in html_doc
    assert demo_pack["board_pack_merkle_root"] in html_doc
    for p in demo_pack["pillars"]:
        assert p["merkle_root"] in html_doc


def test_html_escapes_xss_in_metadata_and_stays_strict_csp_verified() -> None:
    xss_company = '<script>alert("xss")</script> & "Holdings"'
    xss_quarter = '<img src=x onerror=alert(1)> 2026-Q4'
    xss_prepared = '<b>Board</b> & "Lenders"'
    res = generate_board_pack(
        demo=True,
        company_name=xss_company,
        quarter=xss_quarter,
        prepared_for=xss_prepared,
        include_html=True,
    )
    html_doc = res["rendered_html"]
    assert res["strict_csp_html_verified"] is True
    assert "<script" not in html_doc.lower()
    assert "&lt;script&gt;alert(&quot;xss&quot;)&lt;/script&gt;" in html_doc
    assert "&lt;img src=x onerror=alert(1)&gt;" in html_doc
    assert "&lt;b&gt;Board&lt;/b&gt;" in html_doc


def test_include_html_false_omits_html_and_on_demand_render_matches(
    demo_pack: dict[str, Any],
) -> None:
    no_html = generate_board_pack(demo=True, include_html=False)
    assert no_html["rendered_html"] == ""
    assert no_html["strict_csp_html_verified"] is False
    assert no_html["board_pack_merkle_root"] == demo_pack["board_pack_merkle_root"]
    assert no_html["governance_score"] == demo_pack["governance_score"]
    assert no_html["merkle_chain_verified"] is True
    assert no_html["all_subengines_verified"] is True

    on_demand = render_board_pack_html(no_html)
    assert on_demand == demo_pack["rendered_html"]
    assert _verify_strict_csp_html(
        on_demand, expected_merkle_root=no_html["board_pack_merkle_root"]
    )


def test_clean_pack_html_renders_ok_banner_and_passes_strict_csp(
    clean_pack: dict[str, Any],
) -> None:
    html_doc = clean_pack["rendered_html"]
    assert clean_pack["strict_csp_html_verified"] is True
    assert "Zero open Board governance resolutions" in html_doc
    assert "Board Readiness Governance Score 100 out of 100, Grade A" in html_doc


def test_verify_strict_csp_html_helper_rejects_violations() -> None:
    good = generate_board_pack(demo=True)["rendered_html"]
    assert _verify_strict_csp_html(good) is True
    assert _verify_strict_csp_html("") is False
    assert _verify_strict_csp_html(good.replace("default-src 'none'", "default-src *")) is False
    assert _verify_strict_csp_html(good + '<script>alert(1)</script>') is False
    assert _verify_strict_csp_html(good + "https://cdn.example.com/app.js") is False
    assert _verify_strict_csp_html(good + "photo.jpg") is False
    assert _verify_strict_csp_html(good + "photo.JPEG") is False
    assert _verify_strict_csp_html(good.replace("@media print", "@media screen")) is False
    assert _verify_strict_csp_html(good, expected_merkle_root="0" * 64) is False


# ---------------------------------------------------------------------------
# 8. Markdown Formatting & Pipe Safety
# ---------------------------------------------------------------------------


def test_markdown_contains_all_pillars_resolutions_and_merkle_root(
    demo_pack: dict[str, Any],
) -> None:
    md = demo_pack["rendered_markdown"]
    assert md == format_board_pack_markdown(demo_pack)
    assert "Omni-One Holdings Inc." in md
    assert "2026-Q4" in md
    assert "Grade `D` (`63/100`)" in md
    assert demo_pack["board_pack_merkle_root"] in md
    for pid in PILLAR_ENGINE_IDS:
        assert f"`{pid}`" in md
    for res_item in demo_pack["board_resolutions"]:
        assert res_item["resolution_id"] in md


def test_markdown_escapes_pipes_in_company_and_prepared_for() -> None:
    res = generate_board_pack(
        demo=True,
        company_name="Alpha | Beta Holdings",
        prepared_for="Board | Audit Committee",
        include_html=False,
    )
    md = res["rendered_markdown"]
    assert r"Alpha \| Beta Holdings" in md
    assert r"Board \| Audit Committee" in md


def test_clean_pack_markdown_renders_zero_resolutions_message(clean_pack: dict[str, Any]) -> None:
    md = clean_pack["rendered_markdown"]
    assert "Grade `A` (`100/100`)" in md
    assert "No open Board governance resolutions" in md


# ---------------------------------------------------------------------------
# 9. Input Immutability & Invalid Input Validation
# ---------------------------------------------------------------------------


def test_input_payload_never_mutated() -> None:
    payload = demo_board_pack_payload()
    snapshot = copy.deepcopy(payload)
    res = generate_board_pack(payload, include_html=True)
    assert payload == snapshot

    res_snapshot = copy.deepcopy(res)
    _ = format_board_pack_markdown(res)
    _ = render_board_pack_html(res)
    _ = verify_board_pack_merkle_chain(res)
    assert res == res_snapshot


def test_missing_payload_when_demo_false_raises() -> None:
    with pytest.raises(ValueError, match="board_payload is required"):
        generate_board_pack()


@pytest.mark.parametrize("bad_payload", ["bad", 123, [1, 2], True])
def test_non_dict_board_payload_raises(bad_payload: Any) -> None:
    with pytest.raises(ValueError, match="board_payload must be a dict or None"):
        generate_board_pack(bad_payload)


@pytest.mark.parametrize("bad_bool", [1, 0, "true", None])
def test_non_bool_demo_or_include_html_raises(bad_bool: Any) -> None:
    with pytest.raises(ValueError, match="demo must be a bool"):
        generate_board_pack(demo=bad_bool)
    with pytest.raises(ValueError, match="include_html must be a bool"):
        generate_board_pack(demo=True, include_html=bad_bool)


@pytest.mark.parametrize("field_name", ["company_name", "quarter", "prepared_for"])
@pytest.mark.parametrize("bad_val", ["", "   ", 123, ["x"]])
def test_invalid_metadata_strings_raise(field_name: str, bad_val: Any) -> None:
    with pytest.raises(ValueError, match=field_name):
        generate_board_pack(demo=True, **{field_name: bad_val})


def test_non_dict_engine_inputs_raises() -> None:
    with pytest.raises(ValueError, match="engine_inputs must be a dict"):
        generate_board_pack({"engine_inputs": ["financial_statements"]})


def test_unknown_engine_id_in_engine_inputs_raises() -> None:
    with pytest.raises(ValueError, match="unsupported engine"):
        generate_board_pack({"engine_inputs": {"rogue_engine": {}}})


@pytest.mark.parametrize(
    ("engine_id", "bad_override"),
    [
        ("financial_statements", [1, 2, 3]),
        ("subscription_metrics", "invalid"),
        ("cash_runway", "invalid"),
        ("cash_runway", {"close": {}, "unsupported_kwarg": 123}),
        ("cap_table", [1]),
        ("debt_covenants", [1]),
        ("treasury_sweep", [1]),
        ("rev_rec", [1]),
        ("intercompany_consolidation", [1]),
    ],
)
def test_invalid_per_engine_override_types_raise(engine_id: str, bad_override: Any) -> None:
    with pytest.raises(ValueError):
        generate_board_pack({"engine_inputs": {engine_id: bad_override}}, include_html=False)
