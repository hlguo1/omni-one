"""Comprehensive unit tests for Visa VAMP / Mastercard ECP Chargeback Defense Shield."""
from __future__ import annotations

import copy
import hashlib
import json
import math
import random
import re
import time
from decimal import Decimal
from typing import Any

import pytest

from omni_one.packs import chargeback_shield
from omni_one.packs.chargeback_shield import (
    CHARGEBACK_SCHEMA_VERSION,
    DISPUTE_STATUSES,
    EVENT_TYPES,
    MASTERCARD_ECP_STATUSES,
    NETWORK_THRESHOLDS,
    OVERALL_STATUSES,
    REASON_CODES,
    VISA_VAMP_STATUSES,
    audit_chargeback_shield,
    make_demo_chargeback_events,
    pseudonymize_customer,
    render_chargeback_markdown,
    render_chargeback_terminal,
)

_CUST_HASH_RE = re.compile(r"^cust_[0-9a-f]{12}$")


def _order(
    *,
    event_id: str = "ORD-1",
    order_count: int = 1,
    amount_usd: Any = 100.0,
    sku: str = "SKU-A",
    customer_email: str = "",
    citation: str = "[orders:1]",
) -> dict[str, Any]:
    return {
        "event_id": event_id,
        "event_type": "ORDER",
        "order_count": order_count,
        "amount_usd": amount_usd,
        "sku": sku,
        "customer_email": customer_email,
        "reason_code": "",
        "dispute_status": "",
        "has_avs_match": True,
        "has_delivery_proof": True,
        "citation": citation,
    }


def _ret(
    *,
    event_id: str = "RET-1",
    amount_usd: Any = 100.0,
    sku: str = "SKU-A",
    customer_email: str = "buyer@example.com",
    reason_code: str = "sizing_fit",
    citation: str = "[orders:2]",
) -> dict[str, Any]:
    return {
        "event_id": event_id,
        "event_type": "RETURN",
        "order_count": 1,
        "amount_usd": amount_usd,
        "sku": sku,
        "customer_email": customer_email,
        "reason_code": reason_code,
        "dispute_status": "",
        "has_avs_match": True,
        "has_delivery_proof": True,
        "citation": citation,
    }


def _cb(
    *,
    event_id: str = "CB-1",
    amount_usd: Any = 100.0,
    sku: str = "SKU-A",
    customer_email: str = "disputer@example.com",
    reason_code: str = "fraudulent",
    dispute_status: str = "OPEN",
    has_avs_match: bool = True,
    has_delivery_proof: bool = True,
    citation: str = "[disputes:1]",
) -> dict[str, Any]:
    return {
        "event_id": event_id,
        "event_type": "CHARGEBACK",
        "order_count": 1,
        "amount_usd": amount_usd,
        "sku": sku,
        "customer_email": customer_email,
        "reason_code": reason_code,
        "dispute_status": dispute_status,
        "has_avs_match": has_avs_match,
        "has_delivery_proof": has_delivery_proof,
        "citation": citation,
    }


def test_public_api_and_constants_contract() -> None:
    assert CHARGEBACK_SCHEMA_VERSION == "chargeback-1.0"
    assert NETWORK_THRESHOLDS == {
        "visa_early_warning_bps": 65,
        "visa_vamp_breach_bps": 90,
        "mastercard_ecp_breach_bps": 100,
        "excessive_breach_bps": 180,
    }
    assert EVENT_TYPES == ("ORDER", "RETURN", "CHARGEBACK")
    assert DISPUTE_STATUSES == ("OPEN", "WON", "LOST")
    assert set(REASON_CODES) == {
        "fraudulent",
        "product_not_received",
        "product_unacceptable",
        "subscription_canceled",
        "sizing_fit",
        "defective",
    }
    assert "EXCESSIVE" in VISA_VAMP_STATUSES
    assert "BREACH" in MASTERCARD_ECP_STATUSES
    assert "NETWORK_BREACH" in OVERALL_STATUSES
    assert {
        "CHARGEBACK_SCHEMA_VERSION",
        "NETWORK_THRESHOLDS",
        "pseudonymize_customer",
        "make_demo_chargeback_events",
        "audit_chargeback_shield",
        "render_chargeback_terminal",
        "render_chargeback_markdown",
    }.issubset(set(chargeback_shield.__all__))


def test_pseudonymize_customer_salted_sha256_contract() -> None:
    expected = (
        "cust_" + hashlib.sha256(b"omni-one-v32:serial.buyer@example.com").hexdigest()[:12]
    )
    assert pseudonymize_customer("serial.buyer@example.com") == expected
    assert pseudonymize_customer("  SERIAL.BUYER@EXAMPLE.COM  ") == expected
    assert _CUST_HASH_RE.match(expected)

    alt_salt = pseudonymize_customer("serial.buyer@example.com", salt="custom-salt-99")
    assert _CUST_HASH_RE.match(alt_salt)
    assert alt_salt != expected
    assert pseudonymize_customer("alice@example.com") != pseudonymize_customer("bob@example.com")


def test_demo_determinism_exact_metrics_and_conservation() -> None:
    events_a = make_demo_chargeback_events(seed=42, shop="Harbor Goods")
    events_b = make_demo_chargeback_events(seed=42, shop="Harbor Goods")
    assert events_a == events_b

    t0 = time.perf_counter()
    report_a = audit_chargeback_shield(events_a, shop="Harbor Goods")
    elapsed_ms = (time.perf_counter() - t0) * 1000.0
    report_b = audit_chargeback_shield(events_b, shop="Harbor Goods")

    assert report_a == report_b
    assert elapsed_ms < 50.0  # Compact demo executes in <2ms locally

    assert report_a["schema_version"] == CHARGEBACK_SCHEMA_VERSION
    assert report_a["shop"] == "Harbor Goods"
    assert report_a["pii_redacted"] is True
    assert report_a["deterministic"] is True
    assert report_a["offline"] is True
    assert report_a["free"] is True
    assert report_a["loss_conservation_verified"] is True

    # Exact demo thresholds & counts
    assert report_a["total_orders"] == 350
    assert report_a["gross_sales_cents"] == 3611000
    assert report_a["gross_sales_usd"] == 36110.0

    assert report_a["return_count"] == 9
    assert report_a["return_amount_cents"] == 96500
    assert report_a["return_amount_usd"] == 965.0
    assert report_a["return_rate_bps"] == 257
    assert report_a["return_rate_pct"] == 2.57

    assert report_a["chargeback_count"] == 4
    assert report_a["open_chargeback_count"] == 3
    assert report_a["won_chargeback_count"] == 0
    assert report_a["lost_chargeback_count"] == 1
    assert report_a["dispute_rate_bps"] == 114
    assert report_a["dispute_rate_pct"] == 1.14

    assert report_a["visa_vamp_status"] == "BREACH"
    assert report_a["mastercard_ecp_status"] == "BREACH"
    assert report_a["overall_status"] == "NETWORK_BREACH"
    assert report_a["disputes_until_visa_breach"] == 0
    assert report_a["disputes_until_mastercard_breach"] == 0

    assert report_a["chargeback_principal_cents"] == 55900
    assert report_a["chargeback_fee_cents"] == 6000
    assert report_a["total_chargeback_loss_cents"] == 61900
    assert report_a["total_chargeback_loss_usd"] == 619.0
    assert report_a["total_combined_loss_cents"] == 158400
    assert report_a["total_combined_loss_usd"] == 1584.0
    assert (
        report_a["return_amount_cents"]
        + report_a["chargeback_principal_cents"]
        + report_a["chargeback_fee_cents"]
        == report_a["total_combined_loss_cents"]
    )

    assert report_a["recoverable_open_cents"] == 54000
    assert report_a["recoverable_open_usd"] == 540.0
    assert len(report_a["representment_queue"]) == 3

    # Serial returner & high-defect SKU checks
    assert report_a["flagged_customer_count"] == 1
    flagged = report_a["flagged_customers"][0]
    assert flagged["customer_hash"] == pseudonymize_customer("serial.buyer@example.com")
    assert flagged["order_count"] == 5
    assert flagged["return_count"] == 4
    assert flagged["return_rate_pct"] == 80.0
    assert flagged["total_loss_cents"] == 46100

    assert report_a["defect_alert_sku_count"] == 1
    defect_skus = [s for s in report_a["sku_defect_radar"] if s["status"] == "DEFECT_ALERT"]
    assert len(defect_skus) == 1
    assert defect_skus[0]["sku"] == "SKU-CERAMIC-LAMP"
    assert defect_skus[0]["order_count"] == 30
    assert defect_skus[0]["return_count"] == 6
    assert defect_skus[0]["return_rate_pct"] == 20.0

    # Alternate seed stays deterministic and distinct in amounts while preserving structure
    events_99 = make_demo_chargeback_events(seed=99)
    assert events_99 == make_demo_chargeback_events(seed=99)
    assert events_99 != events_a
    rep_99 = audit_chargeback_shield(events_99)
    assert rep_99["total_orders"] == 350
    assert rep_99["chargeback_count"] == 4
    assert rep_99["loss_conservation_verified"] is True


def test_strict_pii_redaction_proof_demo_and_adversarial() -> None:
    # 1. Demo dataset proof: ZERO raw emails anywhere in JSON, terminal, or Markdown
    demo_events = make_demo_chargeback_events(seed=42, shop="Linen & Clay")
    raw_demo_emails = {
        str(ev["customer_email"]).strip()
        for ev in demo_events
        if str(ev.get("customer_email") or "").strip()
    }
    assert "serial.buyer@example.com" in raw_demo_emails
    assert len(raw_demo_emails) >= 8

    report = audit_chargeback_shield(demo_events, shop="Linen & Clay")
    assert report["pii_redacted"] is True

    serialized = json.dumps(report)
    terminal = render_chargeback_terminal(report)
    markdown = render_chargeback_markdown(report)

    for email in raw_demo_emails:
        assert email not in serialized
        assert email.lower() not in serialized.lower()
        assert email not in terminal
        assert email not in markdown

    # Verify all emitted hashes strictly match cust_<12hex>
    for item in report["representment_queue"]:
        assert _CUST_HASH_RE.match(item["customer_hash"])
    for cust in report["flagged_customers"]:
        assert _CUST_HASH_RE.match(cust["customer_hash"])

    # 2. Adversarial injection: emails, customer names, and card numbers stuffed into
    #    citations, SKUs, event_ids, and shop name
    secret_email = "vip.victim@secret-domain.io"
    secret_name = "Victoria Secretname"
    secret_card = "4111-2222-3333-4444"
    adversarial_events = [
        {
            "event_id": f"ORD-{secret_email}",
            "event_type": "ORDER",
            "order_count": 2,
            "amount_usd": 400.0,
            "sku": f"SKU-{secret_name}",
            "customer_email": secret_email,
            "customer_name": secret_name,
            "card_number": secret_card,
            "citation": f"[orders:1] {secret_email} {secret_card}",
        },
        {
            "event_id": "RET-ADV-1",
            "event_type": "RETURN",
            "order_count": 1,
            "amount_usd": 200.0,
            "sku": f"SKU-{secret_name}",
            "customer_email": secret_email,
            "customer_name": secret_name,
            "reason_code": "defective",
            "citation": f"[orders:2] buyer={secret_name}",
        },
        {
            "event_id": f"CB-{secret_card}",
            "event_type": "CHARGEBACK",
            "order_count": 1,
            "amount_usd": 200.0,
            "sku": f"SKU-{secret_name}",
            "customer_email": secret_email,
            "customer_name": secret_name,
            "card_number": secret_card,
            "reason_code": "fraudulent",
            "dispute_status": "OPEN",
            "has_avs_match": True,
            "has_delivery_proof": True,
            "citation": f"[disputes:9] {secret_email} card {secret_card}",
        },
    ]
    adv_report = audit_chargeback_shield(
        adversarial_events,
        salt="top-secret-salt",
        shop=f"Store {secret_email}",
    )
    adv_json = json.dumps(adv_report)
    adv_term = render_chargeback_terminal(adv_report)
    adv_md = render_chargeback_markdown(adv_report)

    for forbidden in (secret_email, secret_name, secret_card):
        assert forbidden not in adv_json
        assert forbidden not in adv_term
        assert forbidden not in adv_md
    assert adv_report["pii_redacted"] is True


@pytest.mark.parametrize(
    ("total_orders", "cb_count", "expected_bps", "expected_pct", "expected_visa", "expected_mc", "visa_hr", "mc_hr"),
    [
        (1000, 0, 0, 0.0, "COMPLIANT", "COMPLIANT", 9, 10),
        (1000, 5, 50, 0.5, "COMPLIANT", "COMPLIANT", 4, 5),
        (10000, 64, 64, 0.64, "COMPLIANT", "COMPLIANT", 26, 36),
        (10000, 65, 65, 0.65, "EARLY_WARNING", "COMPLIANT", 25, 35),
        (1000, 8, 80, 0.8, "EARLY_WARNING", "COMPLIANT", 1, 2),
        (10000, 89, 89, 0.89, "EARLY_WARNING", "COMPLIANT", 1, 11),
        (1000, 9, 90, 0.9, "BREACH", "COMPLIANT", 0, 1),
        (10000, 99, 99, 0.99, "BREACH", "COMPLIANT", 0, 1),
        (1000, 10, 100, 1.0, "BREACH", "BREACH", 0, 0),
        (10000, 179, 179, 1.79, "BREACH", "BREACH", 0, 0),
        (1000, 18, 180, 1.8, "EXCESSIVE", "EXCESSIVE", 0, 0),
        (500, 12, 240, 2.4, "EXCESSIVE", "EXCESSIVE", 0, 0),
    ],
)
def test_all_four_network_regimes_and_exact_headroom(
    total_orders: int,
    cb_count: int,
    expected_bps: int,
    expected_pct: float,
    expected_visa: str,
    expected_mc: str,
    visa_hr: int,
    mc_hr: int,
) -> None:
    events: list[dict[str, Any]] = [
        _order(event_id="ORD-BULK", order_count=total_orders, amount_usd=total_orders * 50.0)
    ]
    for i in range(cb_count):
        events.append(
            _cb(
                event_id=f"CB-{i + 1}",
                amount_usd=50.0,
                customer_email=f"cust{i}@example.com",
                citation=f"[disputes:{i + 1}]",
            )
        )
    rep = audit_chargeback_shield(events)
    assert rep["dispute_rate_bps"] == expected_bps
    assert rep["dispute_rate_pct"] == expected_pct
    assert rep["visa_vamp_status"] == expected_visa
    assert rep["mastercard_ecp_status"] == expected_mc
    assert rep["disputes_until_visa_breach"] == visa_hr
    assert rep["disputes_until_mastercard_breach"] == mc_hr
    assert rep["loss_conservation_verified"] is True


def test_headroom_exact_step_transition_property() -> None:
    """Adding `headroom - 1` disputes stays unbreached; adding `headroom` hits breach."""
    for total_orders in (100, 250, 335, 350, 777, 1000):
        base = audit_chargeback_shield([_order(order_count=total_orders, amount_usd=10000.0)])
        v_hr = base["disputes_until_visa_breach"]
        m_hr = base["disputes_until_mastercard_breach"]
        assert v_hr >= 1
        assert m_hr >= v_hr

        # At v_hr - 1 disputes: Visa NOT breached
        if v_hr - 1 >= 0:
            ev_before = [_order(order_count=total_orders, amount_usd=10000.0)] + [
                _cb(event_id=f"CB-{i}", customer_email=f"u{i}@example.com") for i in range(v_hr - 1)
            ]
            rep_before = audit_chargeback_shield(ev_before)
            assert rep_before["visa_vamp_status"] in ("COMPLIANT", "EARLY_WARNING")
            assert rep_before["disputes_until_visa_breach"] == 1

        # At v_hr disputes: Visa BREACHED with 0 headroom
        ev_at = [_order(order_count=total_orders, amount_usd=10000.0)] + [
            _cb(event_id=f"CB-{i}", customer_email=f"u{i}@example.com") for i in range(v_hr)
        ]
        rep_at = audit_chargeback_shield(ev_at)
        assert rep_at["visa_vamp_status"] in ("BREACH", "EXCESSIVE")
        assert rep_at["disputes_until_visa_breach"] == 0

        # At m_hr disputes: Mastercard BREACHED with 0 headroom
        ev_mc = [_order(order_count=total_orders, amount_usd=10000.0)] + [
            _cb(event_id=f"CB-{i}", customer_email=f"m{i}@example.com") for i in range(m_hr)
        ]
        rep_mc = audit_chargeback_shield(ev_mc)
        assert rep_mc["mastercard_ecp_status"] in ("BREACH", "EXCESSIVE")
        assert rep_mc["disputes_until_mastercard_breach"] == 0


def test_overall_status_all_five_regimes() -> None:
    # 1. NO_DATA
    assert audit_chargeback_shield([])["overall_status"] == "NO_DATA"

    # 2. HEALTHY (compliant network, low returns, no flagged customers or defect SKUs)
    healthy_events = [
        _order(order_count=500, amount_usd=25000.0, sku="SKU-GOOD"),
        _ret(amount_usd=50.0, sku="SKU-GOOD", customer_email="oneoff@example.com"),
        _cb(amount_usd=50.0, sku="SKU-GOOD", customer_email="onecb@example.com"),
    ]
    rep_healthy = audit_chargeback_shield(healthy_events)
    assert rep_healthy["visa_vamp_status"] == "COMPLIANT"
    assert rep_healthy["mastercard_ecp_status"] == "COMPLIANT"
    assert rep_healthy["overall_status"] == "HEALTHY"

    # 3. RETURN_ABUSE_ALERT (compliant network, but serial returner or defect SKU)
    abuse_events = [
        _order(order_count=500, amount_usd=25000.0, sku="SKU-GOOD"),
        _order(order_count=2, amount_usd=200.0, sku="SKU-GOOD", customer_email="abuser@example.com"),
        _ret(event_id="R1", amount_usd=100.0, sku="SKU-GOOD", customer_email="abuser@example.com"),
    ]
    rep_abuse = audit_chargeback_shield(abuse_events)
    assert rep_abuse["visa_vamp_status"] == "COMPLIANT"
    assert rep_abuse["flagged_customer_count"] == 1
    assert rep_abuse["overall_status"] == "RETURN_ABUSE_ALERT"

    # 4. EARLY_WARNING (Visa 65..89 bps)
    ew_events = [_order(order_count=1000, amount_usd=50000.0)] + [
        _cb(event_id=f"CB-{i}", customer_email=f"u{i}@example.com") for i in range(7)
    ]
    assert audit_chargeback_shield(ew_events)["overall_status"] == "EARLY_WARNING"

    # 5. NETWORK_BREACH (Visa >= 90 bps)
    breach_events = [_order(order_count=100, amount_usd=5000.0), _cb(event_id="CB-1")]
    assert audit_chargeback_shield(breach_events)["overall_status"] == "NETWORK_BREACH"


def test_customer_risk_clustering_rules_normalization_and_sorting() -> None:
    events = [
        _order(event_id="B", order_count=300, amount_usd=30000.0, sku="SKU-A"),
        # Customer 1: repeat chargeback (2 CBs) -> CRITICAL, highest loss ($600 + $30 fees = $630)
        _order(event_id="O1", amount_usd=300.0, customer_email="repeat.cb@example.com"),
        _cb(event_id="CB1", amount_usd=300.0, customer_email="  REPEAT.CB@EXAMPLE.COM  "),
        _cb(event_id="CB2", amount_usd=300.0, customer_email="repeat.cb@example.com"),
        # Customer 2: serial returner (3 returns, 0 orders recorded -> still flagged via return_count >= 3, $450)
        _ret(event_id="R1", amount_usd=150.0, customer_email="serial3@example.com"),
        _ret(event_id="R2", amount_usd=150.0, customer_email="SERIAL3@example.com"),
        _ret(event_id="R3", amount_usd=150.0, customer_email="serial3@example.com"),
        # Customer 3: 2 orders + 1 return (50.0% return rate -> flagged, $120)
        _order(event_id="O3", order_count=2, amount_usd=240.0, customer_email="half.ret@example.com"),
        _ret(event_id="R4", amount_usd=120.0, customer_email="half.ret@example.com"),
        # Customer 4: 1 order + 1 return (order_count < 2 and return_count < 3 -> NOT flagged)
        _order(event_id="O4", order_count=1, amount_usd=80.0, customer_email="single@example.com"),
        _ret(event_id="R5", amount_usd=80.0, customer_email="single@example.com"),
        # Customer 5: 3 orders + 1 return (33.33% < 50% -> NOT flagged)
        _order(event_id="O5", order_count=3, amount_usd=300.0, customer_email="normal@example.com"),
        _ret(event_id="R6", amount_usd=100.0, customer_email="normal@example.com"),
    ]
    rep = audit_chargeback_shield(events)
    flagged = rep["flagged_customers"]
    assert len(flagged) == 3

    # Sorted by descending total_loss_cents
    losses = [c["total_loss_cents"] for c in flagged]
    assert losses == [63000, 45000, 12000]
    assert losses == sorted(losses, reverse=True)

    assert flagged[0]["customer_hash"] == pseudonymize_customer("repeat.cb@example.com")
    assert flagged[0]["risk_level"] == "CRITICAL"
    assert "REPEAT_CHARGEBACK" in flagged[0]["risk_flags"]

    assert flagged[1]["customer_hash"] == pseudonymize_customer("serial3@example.com")
    assert "SERIAL_RETURNER" in flagged[1]["risk_flags"]
    assert flagged[1]["return_count"] == 3

    assert flagged[2]["customer_hash"] == pseudonymize_customer("half.ret@example.com")
    assert "HIGH_RETURN_RATE" in flagged[2]["risk_flags"]
    assert flagged[2]["return_rate_pct"] == 50.0


def test_customer_id_fallback_when_email_absent() -> None:
    events = [
        _order(event_id="O1", order_count=50, amount_usd=5000.0),
        {
            "event_id": "R1",
            "event_type": "RETURN",
            "amount_usd": 50.0,
            "sku": "SKU-X",
            "customer_id": "CUST_RAW_98765",
        },
        {
            "event_id": "R2",
            "event_type": "RETURN",
            "amount_usd": 50.0,
            "sku": "SKU-X",
            "customer_id": "CUST_RAW_98765",
        },
        {
            "event_id": "R3",
            "event_type": "RETURN",
            "amount_usd": 50.0,
            "sku": "SKU-X",
            "customer_id": "cust_raw_98765",
        },
    ]
    rep = audit_chargeback_shield(events)
    assert rep["flagged_customer_count"] == 1
    assert rep["flagged_customers"][0]["customer_hash"] == pseudonymize_customer("CUST_RAW_98765")
    assert "CUST_RAW_98765" not in json.dumps(rep)


def test_sku_defect_radar_thresholds_sorting_and_conservation() -> None:
    events = [
        # SKU-DEFECT-RET: 20 orders, 3 returns (15.0% exact boundary, >=2 returns) -> DEFECT_ALERT ($300)
        _order(event_id="O1", order_count=20, amount_usd=2000.0, sku="SKU-DEFECT-RET"),
        _ret(event_id="R1", amount_usd=100.0, sku="SKU-DEFECT-RET", reason_code="defective", customer_email="a@example.com"),
        _ret(event_id="R2", amount_usd=100.0, sku="SKU-DEFECT-RET", reason_code="defective", customer_email="b@example.com"),
        _ret(event_id="R3", amount_usd=100.0, sku="SKU-DEFECT-RET", reason_code="defective", customer_email="c@example.com"),
        # SKU-DEFECT-CB: 100 orders, 0 returns, 2 chargebacks -> DEFECT_ALERT ($400 + $30 = $430)
        _order(event_id="O2", order_count=100, amount_usd=20000.0, sku="SKU-DEFECT-CB"),
        _cb(event_id="CB1", amount_usd=200.0, sku="SKU-DEFECT-CB", customer_email="d@example.com"),
        _cb(event_id="CB2", amount_usd=200.0, sku="SKU-DEFECT-CB", customer_email="e@example.com"),
        # SKU-LOW-SAMPLE: 2 orders, 1 return (50% but return_count < 2) -> WATCH, NOT DEFECT_ALERT ($50)
        _order(event_id="O3", order_count=2, amount_usd=100.0, sku="SKU-LOW-SAMPLE"),
        _ret(event_id="R4", amount_usd=50.0, sku="SKU-LOW-SAMPLE", reason_code="sizing_fit", customer_email="f@example.com"),
        # SKU-BELOW-15: 20 orders, 2 returns (10.0% < 15.0%) -> WATCH ($160)
        _order(event_id="O4", order_count=20, amount_usd=1600.0, sku="SKU-BELOW-15"),
        _ret(event_id="R5", amount_usd=80.0, sku="SKU-BELOW-15", customer_email="g@example.com"),
        _ret(event_id="R6", amount_usd=80.0, sku="SKU-BELOW-15", customer_email="h@example.com"),
        # SKU-CLEAN: 50 orders, 0 returns, 0 CBs -> HEALTHY ($0)
        _order(event_id="O5", order_count=50, amount_usd=2500.0, sku="SKU-CLEAN"),
    ]
    rep = audit_chargeback_shield(events)
    radar = rep["sku_defect_radar"]
    by_sku = {s["sku"]: s for s in radar}

    assert rep["defect_alert_sku_count"] == 2
    assert by_sku["SKU-DEFECT-RET"]["status"] == "DEFECT_ALERT"
    assert by_sku["SKU-DEFECT-RET"]["return_rate_pct"] == 15.0
    assert by_sku["SKU-DEFECT-CB"]["status"] == "DEFECT_ALERT"
    assert by_sku["SKU-LOW-SAMPLE"]["status"] == "WATCH"
    assert by_sku["SKU-BELOW-15"]["status"] == "WATCH"
    assert by_sku["SKU-CLEAN"]["status"] == "HEALTHY"

    # Sorted descending by combined_loss_cents
    combined_losses = [s["combined_loss_cents"] for s in radar]
    assert combined_losses == sorted(combined_losses, reverse=True)
    assert [s["sku"] for s in radar] == [
        "SKU-DEFECT-CB",
        "SKU-DEFECT-RET",
        "SKU-BELOW-15",
        "SKU-LOW-SAMPLE",
        "SKU-CLEAN",
    ]

    # Exact SKU rollup conservation
    assert sum(s["order_count"] for s in radar) == rep["total_orders"]
    assert sum(s["gross_sales_cents"] for s in radar) == rep["gross_sales_cents"]
    assert sum(s["combined_loss_cents"] for s in radar) == rep["total_combined_loss_cents"]


def test_representment_queue_all_reason_codes_tiers_and_ranking() -> None:
    events = [
        _order(order_count=500, amount_usd=50000.0),
        _cb(
            event_id="CB-FRAUD-HIGH",
            amount_usd=300.0,
            reason_code="fraudulent",
            dispute_status="OPEN",
            has_avs_match=True,
            has_delivery_proof=True,
            citation="[disputes:10]",
        ),
        _cb(
            event_id="CB-FRAUD-LOW",
            amount_usd=120.0,
            reason_code="fraudulent",
            dispute_status="OPEN",
            has_avs_match=False,
            has_delivery_proof=False,
            citation="[disputes:11]",
        ),
        _cb(
            event_id="CB-PNR-HIGH",
            amount_usd=250.0,
            reason_code="product_not_received",
            dispute_status="OPEN",
            has_avs_match=False,
            has_delivery_proof=True,
            citation="[disputes:12]",
        ),
        _cb(
            event_id="CB-PNR-LOW",
            amount_usd=110.0,
            reason_code="product_not_received",
            dispute_status="OPEN",
            has_avs_match=True,
            has_delivery_proof=False,
            citation="[disputes:13]",
        ),
        _cb(
            event_id="CB-UNACC-MED",
            amount_usd=200.0,
            reason_code="product_unacceptable",
            dispute_status="OPEN",
            has_avs_match=True,
            has_delivery_proof=True,
            citation="[disputes:14]",
        ),
        _cb(
            event_id="CB-SUB-HIGH",
            amount_usd=180.0,
            reason_code="subscription_canceled",
            dispute_status="OPEN",
            has_avs_match=True,
            has_delivery_proof=True,
            citation="[disputes:15]",
        ),
        _cb(
            event_id="CB-DEF-MED",
            amount_usd=160.0,
            reason_code="defective",
            dispute_status="OPEN",
            has_avs_match=True,
            has_delivery_proof=True,
            citation="[disputes:16]",
        ),
        _cb(
            event_id="CB-SIZE-HIGH",
            amount_usd=140.0,
            reason_code="sizing_fit",
            dispute_status="OPEN",
            has_avs_match=True,
            has_delivery_proof=True,
            citation="[disputes:17]",
        ),
        _cb(
            event_id="CB-OTHER-MED",
            amount_usd=130.0,
            reason_code="duplicate",
            dispute_status="OPEN",
            has_avs_match=True,
            has_delivery_proof=False,
            citation="[disputes:18]",
        ),
        # WON and LOST must NOT appear in representment_queue, but still count in dispute totals
        _cb(
            event_id="CB-WON-EXCL",
            amount_usd=500.0,
            reason_code="fraudulent",
            dispute_status="WON",
            citation="[disputes:19]",
        ),
        _cb(
            event_id="CB-LOST-EXCL",
            amount_usd=400.0,
            reason_code="fraudulent",
            dispute_status="LOST",
            citation="[disputes:20]",
        ),
    ]
    rep = audit_chargeback_shield(events, dispute_fee_usd=15.0)
    queue = rep["representment_queue"]

    assert rep["chargeback_count"] == 11
    assert rep["open_chargeback_count"] == 9
    assert rep["won_chargeback_count"] == 1
    assert rep["lost_chargeback_count"] == 1
    assert len(queue) == 9

    # Ranked descending by recoverable_cents (principal + $15 fee)
    recovs = [q["recoverable_cents"] for q in queue]
    assert recovs == sorted(recovs, reverse=True)
    assert sum(recovs) == rep["recoverable_open_cents"]

    by_id = {q["event_id"]: q for q in queue}
    assert "CB-WON-EXCL" not in by_id
    assert "CB-LOST-EXCL" not in by_id

    assert by_id["CB-FRAUD-HIGH"]["win_probability_tier"] == "HIGH"
    assert by_id["CB-FRAUD-LOW"]["win_probability_tier"] == "LOW"
    assert by_id["CB-PNR-HIGH"]["win_probability_tier"] == "HIGH"
    assert by_id["CB-PNR-LOW"]["win_probability_tier"] == "LOW"
    assert by_id["CB-UNACC-MED"]["win_probability_tier"] == "MEDIUM"
    assert by_id["CB-SUB-HIGH"]["win_probability_tier"] == "HIGH"
    assert by_id["CB-DEF-MED"]["win_probability_tier"] == "MEDIUM"
    assert by_id["CB-SIZE-HIGH"]["win_probability_tier"] == "HIGH"
    assert by_id["CB-OTHER-MED"]["win_probability_tier"] == "MEDIUM"

    # Verify concrete evidence checklist coverage & verbatim citations
    assert any("AVS/CVV" in step for step in by_id["CB-FRAUD-HIGH"]["evidence_checklist"])
    assert any("POD" in step for step in by_id["CB-PNR-HIGH"]["evidence_checklist"])
    assert any("return policy" in step.lower() for step in by_id["CB-UNACC-MED"]["evidence_checklist"])
    assert any("ToS consent timestamp" in step for step in by_id["CB-SUB-HIGH"]["evidence_checklist"])
    assert by_id["CB-SUB-HIGH"]["citation"] == "[disputes:15]"
    assert by_id["CB-FRAUD-HIGH"]["recoverable_cents"] == 31500
    assert by_id["CB-FRAUD-HIGH"]["recoverable_usd"] == 315.0


def test_exact_decimal_rounding_and_custom_dispute_fee() -> None:
    events = [
        _order(event_id="O1", order_count=100, amount_usd="1000.005"),  # ROUND_HALF_UP -> 100001c
        _ret(event_id="R1", amount_usd="19.995", customer_email="a@example.com"),  # -> 2000c
        _cb(event_id="C1", amount_usd="49.995", customer_email="b@example.com"),  # -> 5000c
        {
            "event_id": "C2",
            "event_type": "CHARGEBACK",
            "amount_cents": 3333,
            "sku": "SKU-A",
            "dispute_status": "OPEN",
        },
    ]
    rep = audit_chargeback_shield(events, dispute_fee_usd=25.50)
    assert rep["gross_sales_cents"] == 100001
    assert rep["return_amount_cents"] == 2000
    assert rep["chargeback_principal_cents"] == 8333
    assert rep["dispute_fee_cents"] == 2550
    assert rep["chargeback_fee_cents"] == 5100
    assert rep["total_chargeback_loss_cents"] == 13433
    assert rep["total_combined_loss_cents"] == 15433
    assert rep["loss_conservation_verified"] is True

    # Zero dispute fee is valid
    rep_zero_fee = audit_chargeback_shield(events, dispute_fee_usd=0.0)
    assert rep_zero_fee["chargeback_fee_cents"] == 0
    assert rep_zero_fee["total_chargeback_loss_cents"] == 8333
    assert rep_zero_fee["loss_conservation_verified"] is True


def test_randomized_50_trial_conservation_and_invariant_fuzz() -> None:
    rng = random.Random(20261207)
    sku_pool = ["SKU-01", "SKU-02", "SKU-03", "SKU-04", "SKU-05"]
    reason_pool = list(REASON_CODES)
    status_pool = list(DISPUTE_STATUSES)

    for trial in range(50):
        events: list[dict[str, Any]] = []
        raw_emails: set[str] = set()
        n_bulk = rng.randint(1, 5)
        for b in range(n_bulk):
            oc = rng.randint(10, 120)
            amt = round(oc * rng.uniform(15.0, 180.0), 2)
            events.append(
                _order(
                    event_id=f"T{trial}-OB-{b}",
                    order_count=oc,
                    amount_usd=amt,
                    sku=rng.choice(sku_pool),
                )
            )
        n_ret = rng.randint(0, 15)
        for r in range(n_ret):
            em = f"buyer{rng.randint(1, 6)}@fuzz{trial}.example.com"
            raw_emails.add(em)
            events.append(
                _ret(
                    event_id=f"T{trial}-R-{r}",
                    amount_usd=round(rng.uniform(10.0, 250.0), 2),
                    sku=rng.choice(sku_pool),
                    customer_email=em,
                    reason_code=rng.choice(reason_pool),
                )
            )
        n_cb = rng.randint(0, 10)
        for c in range(n_cb):
            em = f"disp{rng.randint(1, 5)}@fuzz{trial}.example.com"
            raw_emails.add(em)
            events.append(
                _cb(
                    event_id=f"T{trial}-CB-{c}",
                    amount_usd=round(rng.uniform(20.0, 300.0), 2),
                    sku=rng.choice(sku_pool),
                    customer_email=em,
                    reason_code=rng.choice(reason_pool),
                    dispute_status=rng.choice(status_pool),
                    has_avs_match=rng.choice([True, False]),
                    has_delivery_proof=rng.choice([True, False]),
                )
            )

        fee = round(rng.uniform(0.0, 35.0), 2)
        rep = audit_chargeback_shield(events, dispute_fee_usd=fee, salt=f"fuzz-{trial}")

        # 1. Exact penny conservation
        assert rep["loss_conservation_verified"] is True
        assert (
            rep["return_amount_cents"]
            + rep["chargeback_principal_cents"]
            + rep["chargeback_fee_cents"]
            == rep["total_combined_loss_cents"]
        )
        assert rep["chargeback_fee_cents"] == rep["chargeback_count"] * rep["dispute_fee_cents"]
        assert rep["total_chargeback_loss_cents"] == (
            rep["chargeback_principal_cents"] + rep["chargeback_fee_cents"]
        )

        # 2. SKU rollup conservation
        assert sum(s["order_count"] for s in rep["sku_defect_radar"]) == rep["total_orders"]
        assert sum(s["gross_sales_cents"] for s in rep["sku_defect_radar"]) == rep["gross_sales_cents"]
        assert (
            sum(s["combined_loss_cents"] for s in rep["sku_defect_radar"])
            == rep["total_combined_loss_cents"]
        )

        # 3. Representment queue exact open sum & descending sort
        recovs = [q["recoverable_cents"] for q in rep["representment_queue"]]
        assert recovs == sorted(recovs, reverse=True)
        assert sum(recovs) == rep["recoverable_open_cents"]
        assert len(rep["representment_queue"]) == rep["open_chargeback_count"]

        # 4. Headroom <-> breach consistency
        if rep["total_orders"] > 0:
            assert (rep["visa_vamp_status"] in ("BREACH", "EXCESSIVE")) == (
                rep["disputes_until_visa_breach"] == 0
            )
            assert (rep["mastercard_ecp_status"] in ("BREACH", "EXCESSIVE")) == (
                rep["disputes_until_mastercard_breach"] == 0
            )

        # 5. Zero PII leakage & JSON round-trip
        dumped = json.dumps(rep)
        assert rep["pii_redacted"] is True
        for em in raw_emails:
            assert em not in dumped
        assert json.loads(dumped)["total_combined_loss_cents"] == rep["total_combined_loss_cents"]


def test_empty_events_and_zero_order_edge_cases() -> None:
    rep_empty = audit_chargeback_shield([])
    assert rep_empty["overall_status"] == "NO_DATA"
    assert rep_empty["visa_vamp_status"] == "NO_DATA"
    assert rep_empty["mastercard_ecp_status"] == "NO_DATA"
    assert rep_empty["total_orders"] == 0
    assert rep_empty["dispute_rate_bps"] == 0
    assert rep_empty["dispute_rate_pct"] == 0.0
    assert rep_empty["disputes_until_visa_breach"] == 0
    assert rep_empty["disputes_until_mastercard_breach"] == 0
    assert rep_empty["total_combined_loss_cents"] == 0
    assert rep_empty["loss_conservation_verified"] is True
    assert rep_empty["pii_redacted"] is True
    assert rep_empty["representment_queue"] == []
    assert rep_empty["flagged_customers"] == []
    assert rep_empty["sku_defect_radar"] == []

    # Empty wrapper dict also produces NO_DATA
    assert audit_chargeback_shield({})["overall_status"] == "NO_DATA"

    # Zero orders with an open chargeback -> no divide-by-zero, losses & queue still accounted
    rep_no_orders = audit_chargeback_shield([_cb(event_id="CB-ORPHAN", amount_usd=75.0)])
    assert rep_no_orders["total_orders"] == 0
    assert rep_no_orders["visa_vamp_status"] == "NO_DATA"
    assert rep_no_orders["mastercard_ecp_status"] == "NO_DATA"
    assert rep_no_orders["disputes_until_visa_breach"] == 0
    assert rep_no_orders["disputes_until_mastercard_breach"] == 0
    assert rep_no_orders["total_chargeback_loss_cents"] == 9000
    assert rep_no_orders["recoverable_open_cents"] == 9000
    assert rep_no_orders["loss_conservation_verified"] is True
    assert rep_no_orders["overall_status"] == "RETURN_ABUSE_ALERT"


def test_wrapper_dict_events_and_orders_keys() -> None:
    demo = make_demo_chargeback_events(seed=42, shop="Wrapped Shop")
    rep_list = audit_chargeback_shield(demo, shop="Wrapped Shop")
    rep_events_wrap = audit_chargeback_shield({"events": demo, "shop": "Wrapped Shop"})
    rep_orders_wrap = audit_chargeback_shield({"orders": demo, "shop": "Wrapped Shop"})
    assert rep_events_wrap == rep_list
    assert rep_orders_wrap == rep_list


def test_non_mutation_of_caller_inputs_reports_and_globals() -> None:
    events = make_demo_chargeback_events(seed=42, shop="Immutable Store")
    wrapper = {"shop": "Immutable Store", "events": events}
    wrapper_snapshot = copy.deepcopy(wrapper)

    report = audit_chargeback_shield(wrapper)
    assert wrapper == wrapper_snapshot

    report_snapshot = copy.deepcopy(report)
    _ = render_chargeback_terminal(report)
    _ = render_chargeback_markdown(report)
    assert report == report_snapshot

    # Mutating returned report's network_thresholds must not mutate module constant
    report["network_thresholds"]["visa_vamp_breach_bps"] = 9999
    assert NETWORK_THRESHOLDS["visa_vamp_breach_bps"] == 90


@pytest.mark.parametrize(
    "bad_fee",
    [float("nan"), float("inf"), float("-inf"), -0.01, True, False, None, "abc", Decimal("NaN")],
)
def test_rejects_invalid_dispute_fee(bad_fee: Any) -> None:
    with pytest.raises(ValueError, match="dispute_fee_usd"):
        audit_chargeback_shield([], dispute_fee_usd=bad_fee)


@pytest.mark.parametrize(
    "bad_amount",
    [float("nan"), float("inf"), float("-inf"), -1.0, True, False, "invalid", Decimal("Infinity")],
)
def test_rejects_invalid_event_amount(bad_amount: Any) -> None:
    with pytest.raises(ValueError, match="amount_usd"):
        audit_chargeback_shield([_order(amount_usd=bad_amount)])


@pytest.mark.parametrize(
    "bad_count",
    [-1, 1.5, float("nan"), float("inf"), True, False, "three"],
)
def test_rejects_invalid_order_count(bad_count: Any) -> None:
    with pytest.raises(ValueError, match="order_count"):
        audit_chargeback_shield([_order(order_count=bad_count)])


def test_rejects_invalid_structure_event_type_and_dispute_status() -> None:
    bad_top: Any = "not-a-list"
    with pytest.raises(ValueError, match="events must be"):
        audit_chargeback_shield(bad_top)

    with pytest.raises(ValueError, match="events wrapper"):
        audit_chargeback_shield({"events": 123})

    bad_rows: Any = ["not-a-dict"]
    with pytest.raises(ValueError, match="must be a dict"):
        audit_chargeback_shield(bad_rows)

    with pytest.raises(ValueError, match="event_type"):
        audit_chargeback_shield([{"event_type": "UNKNOWN_KIND", "amount_usd": 10.0}])

    with pytest.raises(ValueError, match="dispute_status"):
        audit_chargeback_shield([_cb(dispute_status="PENDING_MAGIC")])


def test_render_terminal_and_markdown_full_empty_and_sanitization() -> None:
    # 1. Full demo report rendering
    demo_rep = audit_chargeback_shield(make_demo_chargeback_events(seed=42, shop="Oak & Loom"))
    term = render_chargeback_terminal(demo_rep)
    md = render_chargeback_markdown(demo_rep)

    assert "OMNI-ONE CHARGEBACK VAMP/ECP & RETURN-FRAUD SHIELD" in term
    assert "Oak & Loom" in term
    assert "NETWORK_BREACH" in term
    assert "VERIFIED (0c drift)" in term
    assert "SKU-CERAMIC-LAMP" in term
    assert "DEFECT_ALERT" in term
    assert "CB-3001" in term
    assert "serial.buyer@example.com" not in term
    assert term.endswith("\n")

    assert "## Omni-One Chargeback VAMP/ECP & Return-Fraud Defense Shield: Oak & Loom" in md
    assert "VERIFIED (`0` cents drift)" in md
    assert "### Evidence-Grounded Representment Queue" in md
    assert "### Privacy-Safe Customer Risk Clusters" in md
    assert "### High-Defect SKU Radar" in md
    assert "SKU-CERAMIC-LAMP" in md
    assert "serial.buyer@example.com" not in md
    assert md.endswith("\n")

    # 2. NO_DATA rendering
    empty_rep = audit_chargeback_shield([], shop="Empty Shop")
    empty_term = render_chargeback_terminal(empty_rep)
    empty_md = render_chargeback_markdown(empty_rep)
    assert "NO_DATA" in empty_term
    assert "No order, return, or chargeback events provided." in empty_term
    assert "_No order, return, or chargeback events provided._" in empty_md

    # 3. Single-line sanitization & Markdown pipe escaping
    dirty_events = [
        _order(order_count=20, amount_usd=2000.0, sku="SKU|PIPE\nLINE2"),
        _ret(event_id="R1", amount_usd=100.0, sku="SKU|PIPE\nLINE2", customer_email="x@example.com"),
        _ret(event_id="R2", amount_usd=100.0, sku="SKU|PIPE\nLINE2", customer_email="y@example.com"),
        _ret(event_id="R3", amount_usd=100.0, sku="SKU|PIPE\nLINE2", customer_email="z@example.com"),
        _cb(
            event_id="CB|1\nX",
            amount_usd=100.0,
            sku="SKU|PIPE\nLINE2",
            customer_email="cb@example.com",
            citation="[disputes:1]\ninjected",
        ),
    ]
    dirty_rep = audit_chargeback_shield(dirty_events, shop="Shop|A\nLine2")
    assert "\n" not in dirty_rep["shop"]
    assert "\n" not in dirty_rep["summary"]
    dirty_md = render_chargeback_markdown(dirty_rep)
    assert "Shop\\|A Line2" in dirty_md
    assert "SKU\\|PIPE LINE2" in dirty_md
    # Every Markdown table row must be a single line (no broken multiline table cells)
    for line in dirty_md.splitlines():
        if line.startswith("|"):
            assert line.endswith("|")


def test_renderers_handle_minimal_or_empty_dict_safely() -> None:
    term = render_chargeback_terminal({})
    md = render_chargeback_markdown({})
    assert "NO_DATA" in term
    assert "NO_DATA" in md


def test_chargeback_without_customer_email_gets_pseudonymized_guest_hash() -> None:
    events = [
        _order(order_count=100, amount_usd=5000.0),
        _cb(event_id="CB-ANON", amount_usd=80.0, customer_email=""),
    ]
    rep = audit_chargeback_shield(events)
    assert len(rep["representment_queue"]) == 1
    q = rep["representment_queue"][0]
    assert _CUST_HASH_RE.match(q["customer_hash"])
    assert rep["flagged_customer_count"] == 0
    assert math.isclose(rep["recoverable_open_usd"], 95.0)


def test_salt_rotation_preserves_financials_and_rotates_all_hashes() -> None:
    demo = make_demo_chargeback_events(seed=42)
    rep_a = audit_chargeback_shield(demo, salt="merchant-salt-alpha")
    rep_b = audit_chargeback_shield(demo, salt="merchant-salt-beta")

    assert rep_a["total_combined_loss_cents"] == rep_b["total_combined_loss_cents"]
    assert rep_a["dispute_rate_bps"] == rep_b["dispute_rate_bps"]
    assert rep_a["recoverable_open_cents"] == rep_b["recoverable_open_cents"]

    hashes_a = {c["customer_hash"] for c in rep_a["flagged_customers"]} | {
        q["customer_hash"] for q in rep_a["representment_queue"]
    }
    hashes_b = {c["customer_hash"] for c in rep_b["flagged_customers"]} | {
        q["customer_hash"] for q in rep_b["representment_queue"]
    }
    assert hashes_a
    assert hashes_a.isdisjoint(hashes_b)


def test_reason_code_breakdown_conservation_and_descending_sort() -> None:
    demo = make_demo_chargeback_events(seed=42)
    rep = audit_chargeback_shield(demo)
    breakdown = rep["reason_code_breakdown"]
    assert len(breakdown) == 6
    losses = [row["combined_loss_cents"] for row in breakdown]
    assert losses == sorted(losses, reverse=True)
    assert sum(losses) == rep["total_combined_loss_cents"]
    assert sum(row["return_amount_cents"] for row in breakdown) == rep["return_amount_cents"]
    assert (
        sum(row["chargeback_loss_cents"] for row in breakdown)
        == rep["total_chargeback_loss_cents"]
    )


def test_boolean_flag_string_and_numeric_coercion() -> None:
    events = [
        _order(order_count=200, amount_usd=20000.0),
        {
            "event_id": "CB-STR-TRUE",
            "event_type": "CHARGEBACK",
            "amount_usd": 150.0,
            "sku": "SKU-A",
            "reason_code": "fraudulent",
            "dispute_status": "OPEN",
            "has_avs_match": "yes",
            "has_delivery_proof": "true",
        },
        {
            "event_id": "CB-STR-FALSE",
            "event_type": "CHARGEBACK",
            "amount_usd": 120.0,
            "sku": "SKU-A",
            "reason_code": "fraudulent",
            "dispute_status": "OPEN",
            "has_avs_match": "false",
            "has_delivery_proof": 0,
        },
    ]
    rep = audit_chargeback_shield(events)
    by_id = {q["event_id"]: q for q in rep["representment_queue"]}
    assert by_id["CB-STR-TRUE"]["has_avs_match"] is True
    assert by_id["CB-STR-TRUE"]["has_delivery_proof"] is True
    assert by_id["CB-STR-TRUE"]["win_probability_tier"] == "HIGH"
    assert by_id["CB-STR-FALSE"]["has_avs_match"] is False
    assert by_id["CB-STR-FALSE"]["has_delivery_proof"] is False
    assert by_id["CB-STR-FALSE"]["win_probability_tier"] == "LOW"


def test_currency_string_amounts_and_metadata_pii_scrubbing() -> None:
    amex_pan = "3782-822463-10005"
    secret_email = "meta.buyer@private.org"
    events = [
        {
            "event_id": "ORD-META-1",
            "event_type": "ORDER",
            "order_count": 20,
            "amount_usd": "$1,250.50",
            "sku": "SKU-LUX",
            "metadata": {"customer_email": secret_email, "card_number": amex_pan},
            "citation": f"[orders:1] paid {amex_pan}",
        },
        {
            "event_id": "CB-META-1",
            "event_type": "CHARGEBACK",
            "amount_usd": "$250.25",
            "sku": "SKU-LUX",
            "reason_code": "fraudulent",
            "dispute_status": "OPEN",
            "has_avs_match": True,
            "has_delivery_proof": True,
            "metadata": {"customer_email": secret_email, "card_number": amex_pan},
            "citation": f"[disputes:1] {secret_email} {amex_pan}",
        },
    ]
    rep = audit_chargeback_shield(events)
    assert rep["gross_sales_cents"] == 125050
    assert rep["chargeback_principal_cents"] == 25025
    assert rep["loss_conservation_verified"] is True
    dumped = json.dumps(rep)
    assert secret_email not in dumped
    assert amex_pan not in dumped
    assert rep["representment_queue"][0]["customer_hash"] == pseudonymize_customer(secret_email)


def test_healthy_report_renders_clean_empty_queues_in_terminal_and_markdown() -> None:
    events = [_order(order_count=500, amount_usd=25000.0, sku="SKU-CLEAN")]
    rep = audit_chargeback_shield(events, shop="Calm Goods")
    assert rep["overall_status"] == "HEALTHY"
    term = render_chargeback_terminal(rep)
    md = render_chargeback_markdown(rep)
    assert "No OPEN chargebacks currently awaiting representment." in term
    assert "No serial returners or repeat-dispute customer accounts flagged." in term
    assert "_No OPEN chargebacks currently awaiting representment._" in md
    assert "_No serial returners or repeat-dispute customer accounts flagged._" in md

