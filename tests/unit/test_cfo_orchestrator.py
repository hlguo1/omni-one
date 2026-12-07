"""Unit tests for the Unified Autonomous CFO Decision Brief Orchestrator (`cfo_orchestrator.py`)."""
from __future__ import annotations

import copy
import re
from typing import Any

import pytest

from omni_one.core.proof import (
    build_close_proof,
    canonical_json,
    hash_leaf,
    merkle_root,
    verify_merkle_proof,
)
from omni_one.packs.cfo_orchestrator import (
    ACTION_CATEGORIES,
    ACTION_URGENCIES,
    CFO_BRIEF_SCHEMA_VERSION,
    CFO_HTML_CSP,
    build_cfo_brief,
    render_cfo_brief_html,
    render_cfo_brief_markdown,
    render_cfo_brief_terminal,
    verify_cfo_brief,
)

EXPECTED_ENGINES = sorted(
    [
        "daily_close",
        "tax_cash_reserve",
        "accounting_ledger",
        "cash_runway",
        "margin_sentinel",
        "fee_auditor",
        "pricing_optimizer",
        "dead_stock",
        "cohort_ltv",
        "landed_cost",
    ]
)
HEX64_RE = re.compile(r"^[0-9a-f]{64}$")
URGENCY_RANK = {u: i for i, u in enumerate(ACTION_URGENCIES)}


def _flip_hex_char(hex_str: str) -> str:
    first = hex_str[0]
    replacement = "0" if first != "0" else "1"
    return replacement + hex_str[1:]


def _make_healthy_custom_close(shop: str = "Solstice Goods") -> dict[str, Any]:
    return {
        "date": "2026-10-15",
        "shop": shop,
        "locale": "en",
        "headline": "Healthy profitable day with clean fees and balanced inventory",
        "kpis": {
            "gmv": 1200.0,
            "fees": 35.40,
            "shipping": 48.0,
            "net": 1116.60,
            "cogs": 320.0,
            "true_profit": 796.60,
            "margin_pct": 66.38,
            "orders": 20,
            "aov": 60.0,
            "money_at_risk_usd": 0.0,
        },
        "sku_pnl": [
            {
                "sku_norm": "linen_apron",
                "product": "Botanical Linen Apron",
                "units_sold": 12,
                "daily_velocity": 12.0,
                "on_hand": 180,
                "gmv": 720.0,
                "fees": 21.24,
                "shipping": 28.80,
                "cogs": 192.0,
                "unit_cogs": 16.0,
                "avg_price": 60.0,
                "true_profit": 477.96,
                "margin_pct": 66.38,
                "quadrant": "STAR",
                "channels": {"shopify": {"gmv": 720.0, "fees": 21.24, "orders": 12}},
                "citation": "[shopify_orders.csv:2]",
            },
            {
                "sku_norm": "ceramic_mug",
                "product": "Speckled Ceramic Mug",
                "units_sold": 8,
                "daily_velocity": 8.0,
                "on_hand": 120,
                "gmv": 480.0,
                "fees": 14.16,
                "shipping": 19.20,
                "cogs": 128.0,
                "unit_cogs": 16.0,
                "avg_price": 60.0,
                "true_profit": 318.64,
                "margin_pct": 66.38,
                "quadrant": "STAR",
                "channels": {"shopify": {"gmv": 480.0, "fees": 14.16, "orders": 8}},
                "citation": "[shopify_orders.csv:3]",
            },
        ],
        "reorder_sheet": [],
        "reply_queue": [],
        "money_leaks": [],
        "listing_fixes": [],
        "do_today": [],
        "po_draft": "",
    }


def _make_underwater_custom_close() -> dict[str, Any]:
    return {
        "date": "2026-10-16",
        "shop": "Discount Outlet",
        "locale": "en",
        "headline": "Margin pressure with underwater SKU and customer complaint",
        "kpis": {
            "gmv": 200.0,
            "fees": 32.0,
            "shipping": 30.0,
            "net": 138.0,
            "cogs": 145.0,
            "true_profit": -7.0,
            "margin_pct": -3.5,
            "orders": 5,
            "aov": 40.0,
            "money_at_risk_usd": 40.0,
        },
        "sku_pnl": [
            {
                "sku_norm": "heavy_vase",
                "product": "Heavy Glass Vase",
                "units_sold": 5,
                "daily_velocity": 5.0,
                "on_hand": 10,
                "gmv": 200.0,
                "fees": 32.0,
                "shipping": 30.0,
                "cogs": 145.0,
                "unit_cogs": 29.0,
                "avg_price": 40.0,
                "true_profit": -7.0,
                "margin_pct": -3.5,
                "quadrant": "MARGIN_BLEEDER",
                "citation": "[orders.csv:5]",
            }
        ],
        "reorder_sheet": [
            {
                "product": "Heavy Glass Vase",
                "on_hand": 10,
                "sold_7d": 35,
                "daily_velocity": 5.0,
                "days_left": 2.0,
                "reorder_qty": 60,
                "unit_cost": 29.0,
                "est_cost_usd": 1740.0,
                "urgency": "ORDER TODAY",
                "supplier": "GlassWorks",
                "citation": "[inventory.csv:2]",
            }
        ],
        "reply_queue": [
            {
                "channel": "dm",
                "customer": "Pat",
                "summary": "Vase arrived broken, want refund",
                "draft": "Sorry Pat, reshipping today.",
                "citation": "[dm.txt:1]",
                "priority": "P0-reply-in-2h",
            }
        ],
        "money_leaks": [
            {
                "leak": "fee_creep",
                "amount_usd": 32.0,
                "note": "Fees reached 16% of GMV",
                "evidence": "[orders.csv:5]",
            }
        ],
        "listing_fixes": [],
        "do_today": [],
        "po_draft": "",
    }


# ---------------------------------------------------------------------------
# 1. Demo CFO Brief Core Contract & Cryptographic Sealing
# ---------------------------------------------------------------------------


def test_demo_cfo_brief_orchestrates_all_10_engines_and_verifies() -> None:
    brief = build_cfo_brief(demo=True, seed=42, shop="Maya Craft Studio", include_html=True)

    assert brief["schema_version"] == CFO_BRIEF_SCHEMA_VERSION
    assert brief["shop"] == "Maya Craft Studio"
    assert brief["mode"] == "demo"
    assert brief["deterministic"] is True
    assert brief["llm_arithmetic"] is False
    assert brief["free"] is True
    assert brief["offline"] is True

    # All 10 engines orchestrated & committed in sorted order
    assert brief["engine_count"] == 10
    commitments = brief["engine_commitments"]
    assert len(commitments) == 10
    assert [c["engine"] for c in commitments] == EXPECTED_ENGINES
    assert sorted(brief["engines"].keys()) == EXPECTED_ENGINES

    # Valid 64-hex RFC-6962 Merkle root & independent recomputation
    root = brief["cfo_brief_merkle_root"]
    assert HEX64_RE.match(root)
    leaves = []
    for comm in commitments:
        assert HEX64_RE.match(comm["summary_sha256"])
        assert HEX64_RE.match(comm["leaf_hash"])
        expected_leaf = hash_leaf(
            canonical_json(
                {
                    "engine": comm["engine"],
                    "schema_version": comm["schema_version"],
                    "status": comm["status"],
                    "summary_sha256": comm["summary_sha256"],
                }
            )
        )
        assert comm["leaf_hash"] == expected_leaf
        assert verify_merkle_proof(comm["leaf_hash"], comm["merkle_proof"], root) is True
        leaves.append(expected_leaf)
    assert merkle_root(leaves) == root

    # Independent verifier passes all checks
    ver = verify_cfo_brief(brief)
    assert ver["verified"] is True
    assert ver["cfo_brief_merkle_root"] == root
    assert ver["failed_checks"] == []
    assert all(chk["ok"] for chk in ver["checks"])
    assert "VERIFIED" in ver["summary"]

    # Priority actions ranked, valid, and cent-conserved
    actions = brief["priority_actions"]
    assert len(actions) >= 6
    assert brief["impact_conservation_verified"] is True
    assert sum(a["impact_30d_cents"] for a in actions) == brief["total_30d_impact_cents"]
    assert brief["total_30d_impact_cents"] > 0
    assert [a["rank"] for a in actions] == list(range(1, len(actions) + 1))

    sort_keys = [
        (URGENCY_RANK[a["urgency"]], -a["impact_30d_cents"], a["engine"], a["title"])
        for a in actions
    ]
    assert sort_keys == sorted(sort_keys)
    for act in actions:
        assert act["category"] in ACTION_CATEGORIES
        assert act["urgency"] in ACTION_URGENCIES
        assert act["citation"]
        assert act["action"]

    # 5-pillar CFO health score & grade consistency
    pillars = brief["pillars"]
    assert set(pillars.keys()) == {
        "cash_solvency",
        "margin_integrity",
        "fee_cleanliness",
        "ledger_and_proof",
        "inventory_velocity",
    }
    assert all(isinstance(v, int) and 0 <= v <= 20 for v in pillars.values())
    assert sum(pillars.values()) == brief["cfo_health_score"]
    assert 0 <= brief["cfo_health_score"] <= 100
    assert brief["executive_grade"] in ("A", "B", "C", "D")

    # Executive KPIs & VCP anchor
    kpis = brief["executive_kpis"]
    assert kpis["gmv_usd"] == 274.0
    assert kpis["true_profit_usd"] == 169.09
    assert kpis["ledger_balanced"] is True
    assert kpis["opportunity_30d_cents"] == brief["total_30d_impact_cents"]
    assert kpis["active_alerts_count"] > 0
    assert brief["vcp_anchor"]["proof_verified"] is True
    assert HEX64_RE.match(brief["vcp_anchor"]["close_digest"])
    assert HEX64_RE.match(brief["vcp_anchor"]["evidence_root"])


def test_include_html_flag_controls_html_brief_presence() -> None:
    brief_no_html = build_cfo_brief(demo=True, seed=42, include_html=False)
    assert "html_brief" not in brief_no_html
    assert verify_cfo_brief(brief_no_html)["verified"] is True

    brief_with_html = build_cfo_brief(demo=True, seed=42, include_html=True)
    assert "html_brief" in brief_with_html
    assert brief_with_html["html_brief"] == render_cfo_brief_html(brief_no_html)


# ---------------------------------------------------------------------------
# 2. HTML Board / Lender Pack Security (Strict CSP, Zero CDN, XSS Protection)
# ---------------------------------------------------------------------------


def test_html_brief_enforces_strict_csp_zero_cdn_and_escapes_xss() -> None:
    xss_shop = '<script>alert("xss")</script> & "Maya\'s Studio"'
    brief = build_cfo_brief(demo=True, seed=42, shop=xss_shop, include_html=True)
    html_doc = brief["html_brief"]

    assert f'<meta http-equiv="Content-Security-Policy" content="{CFO_HTML_CSP}">' in html_doc
    assert "http://" not in html_doc
    assert "https://" not in html_doc
    assert "<script" not in html_doc.lower()
    assert "&lt;script&gt;alert(&quot;xss&quot;)&lt;/script&gt;" in html_doc
    assert "<svg" in html_doc
    assert brief["cfo_brief_merkle_root"] in html_doc
    assert "Cash Solvency" in html_doc
    assert "Inventory Velocity" in html_doc
    assert "CONSERVATION VERIFIED" in html_doc


# ---------------------------------------------------------------------------
# 3. Cryptographic & Accounting Tamper Detection
# ---------------------------------------------------------------------------


def test_tamper_priority_action_one_cent_fails_verification() -> None:
    brief = build_cfo_brief(demo=True, seed=42)
    assert verify_cfo_brief(brief)["verified"] is True

    # Tamper impact_30d_cents by 1 cent
    t1 = copy.deepcopy(brief)
    t1["priority_actions"][0]["impact_30d_cents"] += 1
    v1 = verify_cfo_brief(t1)
    assert v1["verified"] is False
    assert "impact_conservation" in v1["failed_checks"]

    # Tamper impact_30d_usd by 1 cent
    t2 = copy.deepcopy(brief)
    t2["priority_actions"][0]["impact_30d_usd"] = round(
        t2["priority_actions"][0]["impact_30d_usd"] + 0.01, 2
    )
    v2 = verify_cfo_brief(t2)
    assert v2["verified"] is False
    assert "impact_conservation" in v2["failed_checks"]


def test_tamper_engine_commitment_summary_sha256_fails_verification() -> None:
    brief = build_cfo_brief(demo=True, seed=42)
    tampered = copy.deepcopy(brief)
    tampered["engine_commitments"][3]["summary_sha256"] = _flip_hex_char(
        tampered["engine_commitments"][3]["summary_sha256"]
    )
    ver = verify_cfo_brief(tampered)
    assert ver["verified"] is False
    assert "engine_leaf_hashes" in ver["failed_checks"]
    assert "cfo_brief_merkle_root" in ver["failed_checks"]
    assert "merkle_inclusion_proofs" in ver["failed_checks"]


def test_tamper_merkle_root_and_proof_path_fails_verification() -> None:
    brief = build_cfo_brief(demo=True, seed=42)

    # Modify 1 char in cfo_brief_merkle_root
    t_root = copy.deepcopy(brief)
    t_root["cfo_brief_merkle_root"] = _flip_hex_char(t_root["cfo_brief_merkle_root"])
    v_root = verify_cfo_brief(t_root)
    assert v_root["verified"] is False
    assert "cfo_brief_merkle_root" in v_root["failed_checks"]
    assert "merkle_inclusion_proofs" in v_root["failed_checks"]

    # Modify 1 char in a single engine's O(log M) Merkle proof sibling hash
    t_path = copy.deepcopy(brief)
    t_path["engine_commitments"][0]["merkle_proof"][0]["hash"] = _flip_hex_char(
        t_path["engine_commitments"][0]["merkle_proof"][0]["hash"]
    )
    v_path = verify_cfo_brief(t_path)
    assert v_path["verified"] is False
    assert "merkle_inclusion_proofs" in v_path["failed_checks"]


def test_tamper_engine_summary_ledger_or_pillars_fails_verification() -> None:
    brief = build_cfo_brief(demo=True, seed=42)

    # Modify 1 field inside engines['fee_auditor']
    t_eng = copy.deepcopy(brief)
    t_eng["engines"]["fee_auditor"]["total_overcharge_usd"] += 1.0
    v_eng = verify_cfo_brief(t_eng)
    assert v_eng["verified"] is False
    assert "engine_summary_digests" in v_eng["failed_checks"]

    # Tamper ledger_balanced flag
    t_led = copy.deepcopy(brief)
    t_led["executive_kpis"]["ledger_balanced"] = False
    v_led = verify_cfo_brief(t_led)
    assert v_led["verified"] is False
    assert "ledger_balanced" in v_led["failed_checks"]

    # Tamper health pillar score without matching total
    t_pil = copy.deepcopy(brief)
    t_pil["pillars"]["cash_solvency"] = min(20, t_pil["pillars"]["cash_solvency"] + 1)
    v_pil = verify_cfo_brief(t_pil)
    assert v_pil["verified"] is False
    assert "health_score_pillars" in v_pil["failed_checks"]

    # Tamper executive grade
    t_grd = copy.deepcopy(brief)
    t_grd["executive_grade"] = "A" if t_grd["executive_grade"] != "A" else "D"
    v_grd = verify_cfo_brief(t_grd)
    assert v_grd["verified"] is False
    assert "health_score_pillars" in v_grd["failed_checks"]


def test_verify_cfo_brief_rejects_malformed_inputs() -> None:
    assert verify_cfo_brief("not-a-dict")["verified"] is False  # type: ignore[arg-type]
    assert verify_cfo_brief({})["verified"] is False


# ---------------------------------------------------------------------------
# 4. Custom Close (Non-Demo Mode), Edge Cases & Input Validation
# ---------------------------------------------------------------------------


def test_custom_close_healthy_non_demo_mode() -> None:
    custom_close = _make_healthy_custom_close()
    custom_proof = build_close_proof(custom_close)

    brief = build_cfo_brief(
        close=custom_close,
        proof=custom_proof,
        demo=False,
        opening_cash_usd=5000.0,
        income_tax_rate_pct=25.0,
        include_html=True,
    )

    assert brief["mode"] == "custom_close"
    assert brief["shop"] == "Solstice Goods"
    assert brief["as_of_date"] == "2026-10-15"
    assert brief["engine_count"] == 10
    assert brief["executive_kpis"]["gmv_usd"] == 1200.0
    assert brief["executive_kpis"]["true_profit_usd"] == 796.60
    assert brief["executive_kpis"]["ledger_balanced"] is True
    assert brief["engines"]["margin_sentinel"]["status"] == "INSUFFICIENT_DATA"
    assert brief["engines"]["margin_sentinel"]["observations"] == 1
    assert brief["engines"]["cash_runway"]["status"] == "COMFORTABLE"
    assert brief["engines"]["fee_auditor"]["status"] == "CLEAN"
    assert brief["cfo_health_score"] >= 85
    assert brief["executive_grade"] == "A"
    assert brief["vcp_anchor"]["close_digest"] == custom_proof["close_digest"]
    assert brief["vcp_anchor"]["proof_verified"] is True
    assert verify_cfo_brief(brief)["verified"] is True


def test_custom_close_underwater_triggers_p0_defense_and_verifies() -> None:
    underwater = _make_underwater_custom_close()
    brief = build_cfo_brief(close=underwater, demo=False, opening_cash_usd=400.0)

    assert brief["mode"] == "custom_close"
    assert brief["engines"]["pricing_optimizer"]["underwater_count"] == 1
    assert brief["engines"]["cash_runway"]["status"] == "SQUEEZE_RISK"
    p0_engines = {a["engine"] for a in brief["priority_actions"] if a["urgency"] == "P0_TODAY"}
    assert "pricing_optimizer" in p0_engines
    assert "cash_runway" in p0_engines
    assert "daily_close" in p0_engines
    assert brief["impact_conservation_verified"] is True
    assert verify_cfo_brief(brief)["verified"] is True


def test_custom_close_zero_gmv_and_missing_date_is_safe_and_reproducible() -> None:
    zero_close: dict[str, Any] = {
        "shop": "Day Zero Shop",
        "kpis": {
            "gmv": 0.0,
            "fees": 0.0,
            "shipping": 0.0,
            "cogs": 0.0,
            "true_profit": 0.0,
            "margin_pct": 0.0,
            "orders": 0,
        },
    }
    b1 = build_cfo_brief(close=zero_close, demo=False, opening_cash_usd=1000.0)
    b2 = build_cfo_brief(close=zero_close, demo=False, opening_cash_usd=1000.0)

    assert b1 == b2
    assert b1["cfo_brief_merkle_root"] == b2["cfo_brief_merkle_root"]
    assert b1["executive_kpis"]["ledger_balanced"] is True
    assert b1["impact_conservation_verified"] is True
    assert verify_cfo_brief(b1)["verified"] is True


def test_build_cfo_brief_input_validation() -> None:
    with pytest.raises(ValueError, match="close"):
        build_cfo_brief(close=None, demo=False)
    with pytest.raises(ValueError, match="close"):
        build_cfo_brief(close="bad")  # type: ignore[arg-type]
    with pytest.raises(ValueError, match="proof"):
        build_cfo_brief(demo=True, proof="bad")  # type: ignore[arg-type]
    with pytest.raises(ValueError, match="seed"):
        build_cfo_brief(demo=True, seed=True)  # type: ignore[arg-type]
    with pytest.raises(ValueError, match="opening_cash_usd"):
        build_cfo_brief(demo=True, opening_cash_usd=float("nan"))
    with pytest.raises(ValueError, match="income_tax_rate_pct"):
        build_cfo_brief(demo=True, income_tax_rate_pct=float("inf"))


# ---------------------------------------------------------------------------
# 5. Deterministic Reproducibility
# ---------------------------------------------------------------------------


def test_deterministic_reproducibility_across_same_and_distinct_seeds() -> None:
    b1 = build_cfo_brief(demo=True, seed=42, shop="Deterministic Co", include_html=True)
    b2 = build_cfo_brief(demo=True, seed=42, shop="Deterministic Co", include_html=True)
    b3 = build_cfo_brief(demo=True, seed=99, shop="Deterministic Co", include_html=False)

    assert b1["cfo_brief_merkle_root"] == b2["cfo_brief_merkle_root"]
    assert b1 == b2
    assert b1["html_brief"] == b2["html_brief"]

    assert b3["cfo_brief_merkle_root"] != b1["cfo_brief_merkle_root"]
    assert verify_cfo_brief(b3)["verified"] is True


# ---------------------------------------------------------------------------
# 6. Pure-Sidecar Non-Mutation Guarantee
# ---------------------------------------------------------------------------


def test_pure_sidecar_never_mutates_inputs_or_brief() -> None:
    custom_close = _make_healthy_custom_close()
    custom_proof = build_close_proof(custom_close)
    close_before = copy.deepcopy(custom_close)
    proof_before = copy.deepcopy(custom_proof)

    brief = build_cfo_brief(
        close=custom_close,
        proof=custom_proof,
        demo=False,
        include_html=True,
    )
    assert custom_close == close_before
    assert custom_proof == proof_before

    brief_before = copy.deepcopy(brief)
    _ = verify_cfo_brief(brief)
    _ = render_cfo_brief_html(brief)
    _ = render_cfo_brief_terminal(brief)
    _ = render_cfo_brief_markdown(brief)
    assert brief == brief_before


# ---------------------------------------------------------------------------
# 7. Terminal & Markdown Executive Renderers
# ---------------------------------------------------------------------------


def test_terminal_and_markdown_renderers() -> None:
    brief = build_cfo_brief(demo=True, seed=42, shop="North | Studio")

    term = render_cfo_brief_terminal(brief)
    assert "OMNI-ONE AUTONOMOUS CFO DECISION BRIEF" in term
    assert "North | Studio" in term
    assert f"Grade {brief['executive_grade']} ({brief['cfo_health_score']}/100)" in term
    assert brief["cfo_brief_merkle_root"] in term
    assert "CFO HEALTH PILLARS" in term
    assert "RANKED PRIORITY ACTIONS" in term
    for eng in EXPECTED_ENGINES:
        assert eng in term

    md = render_cfo_brief_markdown(brief)
    assert "## Omni-One Autonomous CFO Decision Brief:" in md
    assert r"North \| Studio" in md
    assert "### Executive KPIs" in md
    assert "### 5-Pillar CFO Health Breakdown" in md
    assert "### Ranked Priority Actions" in md
    assert "### Cryptographic RFC-6962 Seal" in md
    assert brief["cfo_brief_merkle_root"] in md
    for eng in EXPECTED_ENGINES:
        assert f"`{eng}`" in md
