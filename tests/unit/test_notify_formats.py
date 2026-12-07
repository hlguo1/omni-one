"""Unit tests for Offline Webhook & Digest Notification Payload Builders (`notify_formats.py`)."""
from __future__ import annotations

import copy
import json
import re
from datetime import date
from pathlib import Path
from typing import Any

import pytest

from omni_one.core.proof import build_close_proof
from omni_one.packs import notify_formats
from omni_one.packs.notify_formats import (
    NOTIFY_SCHEMA_VERSION,
    SUPPORTED_CHANNELS,
    _discord_embed_char_count,
    _enforce_discord_embed_limits,
    build_discord_embed,
    build_email_digest,
    build_notification_payload,
    build_slack_blocks,
    build_teams_adaptive_card,
)
from omni_one.packs.seller_close import build_daily_close
from omni_one.packs.seller_os import (
    build_seller_briefing,
    ingest_seller_folder,
    make_seller_demo_folder,
)
from omni_one.packs.seller_scenarios import run_all_scenarios
from omni_one.packs.tax_cash_reserve import compute_tax_cash_reserve

_EXTERNAL_TAG_RE = re.compile(r"<(?:script|link|img|iframe)\b", re.I)
_HTTP_URL_RE = re.compile(r"https?://", re.I)


def _build_demo_bundle(
    tmp_path: Path, shop: str = "Tote Studio"
) -> tuple[dict[str, Any], dict[str, Any], dict[str, Any]]:
    demo_dir = make_seller_demo_folder(tmp_path / "shop", seed=42)
    events, _ = ingest_seller_folder(demo_dir)
    close = build_daily_close(
        events,
        build_seller_briefing(events),
        run_all_scenarios(events),
        date_str="2026-10-11",
        shop=shop,
        source_folder=demo_dir,
    )
    tax = compute_tax_cash_reserve(close, today=date(2026, 10, 11))
    proof = build_close_proof(close, events=events, source_folder=demo_dir)
    return close, tax, proof


def _sample_sentinel(severity: str = "critical") -> dict[str, Any]:
    return {
        "status": severity.upper(),
        "summary": "Margin compression detected on Tote Bag Handmade",
        "alerts": [
            {
                "severity": severity,
                "code": "SKU_MARGIN_DROP",
                "title": "Tote Bag Handmade margin fell 8.4pp vs prior close",
                "product": "Tote Bag Handmade",
                "citation": "[orders.csv:5] Tote Bag Handmade fee spike",
            }
        ],
    }


def _healthy_close() -> dict[str, Any]:
    return {
        "date": "2026-10-11",
        "shop": "Calm Ceramic Co",
        "headline": "Profit $240.00 (50.0%) · $0.00 at risk · 0 reorder(s) TODAY · 0 leak(s)",
        "kpis": {
            "gmv": 480.0,
            "true_profit": 240.0,
            "margin_pct": 50.0,
            "orders": 12,
            "aov": 40.0,
            "money_at_risk_usd": 0.0,
        },
        "health_score": {"score": 94, "grade": "A"},
        "reorder_sheet": [],
        "reply_queue": [],
        "money_leaks": [],
        "proof": {
            "close_digest": "a" * 64,
            "evidence_root": "b" * 64,
            "chain_hash": "c" * 64,
        },
    }


def test_public_api_exports_and_constants() -> None:
    assert NOTIFY_SCHEMA_VERSION == "notify-1.0"
    assert SUPPORTED_CHANNELS == ("slack", "discord", "teams", "email")
    expected = {
        "NOTIFY_SCHEMA_VERSION",
        "SUPPORTED_CHANNELS",
        "build_slack_blocks",
        "build_discord_embed",
        "build_teams_adaptive_card",
        "build_email_digest",
        "build_notification_payload",
    }
    assert expected.issubset(set(notify_formats.__all__))


def test_all_four_channels_golden_demo_kpis_citations_and_vcp(tmp_path: Path) -> None:
    close, tax, proof = _build_demo_bundle(tmp_path)
    sentinel = _sample_sentinel("critical")

    expected_kpis = ("$274.00", "$169.09", "61.7%", "$102.75", "$86.82", "$42.27")
    expected_citations = (
        "[inventory.csv:2]",
        "[instagram_dm.txt:1]",
        "[instagram_dm.txt:4]",
        "[reviews.csv:3]",
        "[orders.csv:5]",
    )
    cd_prefix = proof["close_digest"][:16]
    er_prefix = proof["evidence_root"][:16]

    case_variants = {
        "slack": ("slack", "SLACK", build_slack_blocks),
        "discord": ("discord", "Discord", build_discord_embed),
        "teams": ("teams", "TeAmS", build_teams_adaptive_card),
        "email": ("email", "EMAIL", build_email_digest),
    }

    for channel, (lower_ch, mixed_ch, direct_fn) in case_variants.items():
        direct = direct_fn(close, tax_reserve=tax, proof=proof, sentinel=sentinel)
        dispatched = build_notification_payload(
            close, channel=mixed_ch, tax_reserve=tax, proof=proof, sentinel=sentinel
        )
        # Deterministic parity between direct function and case-insensitive dispatcher
        assert direct == dispatched
        assert direct["channel"] == lower_ch
        assert direct["schema_version"] == NOTIFY_SCHEMA_VERSION

        # JSON serializability roundtrip
        serialized = json.dumps(direct)
        assert json.loads(serialized) == direct

        # Exact KPI numbers preserved
        for kpi_val in expected_kpis:
            assert kpi_val in serialized, f"{kpi_val} missing in {channel}"

        # Urgent reorder tag & verbatim [file:line] citations preserved
        assert "ORDER TODAY" in serialized, f"ORDER TODAY missing in {channel}"
        assert "P0-reply-in-2h" in serialized, f"P0 priority missing in {channel}"
        for cite in expected_citations:
            assert cite in serialized, f"citation {cite} missing in {channel}"

        # Sentinel alert banner & VCP proof prefixes present
        assert "Margin Sentinel" in serialized or "MARGIN SENTINEL" in serialized
        assert cd_prefix in serialized, f"close_digest prefix missing in {channel}"
        assert er_prefix in serialized, f"evidence_root prefix missing in {channel}"


def test_tax_reserve_optional_omission_and_inclusion(tmp_path: Path) -> None:
    close, tax, proof = _build_demo_bundle(tmp_path)

    for ch in SUPPORTED_CHANNELS:
        without_tax = json.dumps(build_notification_payload(close, channel=ch, proof=proof))
        with_tax = json.dumps(
            build_notification_payload(close, channel=ch, tax_reserve=tax, proof=proof)
        )
        assert "Safe-to-Spend" not in without_tax
        assert "Tax Vault" not in without_tax
        assert "Safe-to-Spend" in with_tax
        assert "Tax Vault" in with_tax
        assert "$86.82" in with_tax
        assert "$42.27" in with_tax


def test_slack_block_kit_escaping_and_hard_limits(tmp_path: Path) -> None:
    close, tax, proof = _build_demo_bundle(tmp_path)
    evil_close = copy.deepcopy(close)
    evil_close["shop"] = "A & B <Corp> > All " + ("X" * 300)
    evil_close["headline"] = "Check <!channel> & <https://evil.test|click> > now " + ("H" * 3500)
    evil_close["reorder_sheet"] = [
        {
            "product": f"Prod & <{i}> > Item " + ("P" * 400),
            "on_hand": 1,
            "days_left": 1.2,
            "reorder_qty": 20,
            "supplier": "Sup & Co <Ltd>",
            "urgency": "ORDER TODAY",
            "citation": f"[inventory.csv:{i + 2}] item {i}",
        }
        for i in range(25)
    ]
    evil_close["reply_queue"] = [
        {
            "priority": "P0-reply-in-2h",
            "channel": "dm",
            "customer": f"User<{i}> & Co",
            "summary": "Need <refund> & help > ASAP " + ("R" * 400),
            "citation": f"[dm.txt:{i + 1}] refund",
        }
        for i in range(25)
    ]
    sentinel = {
        "status": "CRITICAL",
        "alerts": [
            {
                "severity": "critical",
                "code": "FEE&SPIKE",
                "title": "Fees > 20% <critical> & rising " + ("S" * 1000),
                "citation": "[orders.csv:9] fee spike",
            }
            for _ in range(10)
        ],
    }

    payload = build_slack_blocks(evil_close, tax_reserve=tax, proof=proof, sentinel=sentinel)
    assert payload["channel"] == "slack"
    assert payload["schema_version"] == NOTIFY_SCHEMA_VERSION
    assert isinstance(payload["text"], str) and len(payload["text"]) <= 3000

    blocks = payload["blocks"]
    assert 1 <= len(blocks) <= 50
    assert blocks[0]["type"] == "header"
    assert blocks[0]["text"]["type"] == "plain_text"
    assert len(blocks[0]["text"]["text"]) <= 150

    assert blocks[-1]["type"] == "context"
    context_text = blocks[-1]["elements"][0]["text"]
    assert proof["close_digest"][:16] in context_text
    assert proof["evidence_root"][:16] in context_text

    # Escaping verification on all mrkdwn text objects & top-level fallback
    assert "&amp;" in payload["text"]
    assert "&lt;Corp&gt;" in payload["text"]
    assert "&gt;" in payload["text"]
    assert "<Corp>" not in payload["text"]

    mrkdwn_blobs: list[str] = []
    for blk in blocks:
        btype = blk["type"]
        if btype == "section":
            if "text" in blk:
                txt = blk["text"]["text"]
                assert len(txt) <= 3000
                mrkdwn_blobs.append(txt)
            if "fields" in blk:
                assert len(blk["fields"]) <= 10
                for fld in blk["fields"]:
                    assert len(fld["text"]) <= 2000
                    mrkdwn_blobs.append(fld["text"])
        elif btype == "context":
            for el in blk["elements"]:
                assert len(el["text"]) <= 3000
                mrkdwn_blobs.append(el["text"])

    combined_mrkdwn = "\n".join(mrkdwn_blobs)
    assert "<!channel>" not in combined_mrkdwn
    assert "<https://evil.test|click>" not in combined_mrkdwn
    assert "<Corp>" not in combined_mrkdwn
    assert "&lt;!channel&gt;" in combined_mrkdwn
    assert "&amp;" in combined_mrkdwn
    assert "&gt;" in combined_mrkdwn
    # Verify no broken trailing entity at truncation boundary
    for blob in mrkdwn_blobs:
        assert not re.search(r"&(?:a|am|amp|l|lt|g|gt)…$", blob)


def test_discord_embed_color_coding_and_hard_limits(tmp_path: Path) -> None:
    # 1. Healthy -> green 0x059669
    healthy = _healthy_close()
    p_healthy = build_discord_embed(
        healthy,
        tax_reserve={
            "safe_to_spend_from_period_usd": 180.0,
            "total_tax_reserve_usd": 60.0,
            "status": "HEALTHY",
        },
    )
    assert p_healthy["embeds"][0]["color"] == 0x059669

    # 2. Watch (demo close: score=74, TIGHT, 1 ORDER TODAY, 3 replies) -> amber 0xD97706
    demo_close, demo_tax, demo_proof = _build_demo_bundle(tmp_path)
    p_watch = build_discord_embed(demo_close, tax_reserve=demo_tax, proof=demo_proof)
    assert p_watch["embeds"][0]["color"] == 0xD97706

    # 3. Critical (critical sentinel alert, negative profit, CASH_SQUEEZE, or low score) -> red 0xDC2626
    p_crit_sentinel = build_discord_embed(
        healthy, sentinel=_sample_sentinel("critical")
    )
    assert p_crit_sentinel["embeds"][0]["color"] == 0xDC2626

    loss_close = copy.deepcopy(healthy)
    loss_close["kpis"]["true_profit"] = -15.50
    p_crit_loss = build_discord_embed(loss_close)
    assert p_crit_loss["embeds"][0]["color"] == 0xDC2626
    assert "-$15.50" in json.dumps(p_crit_loss)

    squeeze_payload = build_discord_embed(
        healthy,
        tax_reserve={
            "safe_to_spend_from_period_usd": -20.0,
            "total_tax_reserve_usd": 50.0,
            "status": "CASH_SQUEEZE",
        },
    )
    assert squeeze_payload["embeds"][0]["color"] == 0xDC2626

    # 4. Discord API hard limits under extreme adversarial payload
    huge_close = copy.deepcopy(demo_close)
    huge_close["shop"] = "MegaShop " + ("M" * 600)
    huge_close["headline"] = "Headline " + ("H" * 5000)
    huge_close["reorder_sheet"] = [
        {
            "product": f"SKU-{i}-" + ("P" * 300),
            "on_hand": 1,
            "days_left": 1.0,
            "reorder_qty": 99,
            "supplier": "BigSupplier " + ("S" * 100),
            "urgency": "ORDER TODAY",
            "citation": f"[inventory.csv:{i + 2}] massive row",
        }
        for i in range(40)
    ]
    huge_close["reply_queue"] = [
        {
            "priority": "P0-reply-in-2h",
            "channel": "dm",
            "customer": f"Cust-{i}",
            "summary": "Urgent message " + ("U" * 500),
            "citation": f"[dm.txt:{i + 1}] urgent",
        }
        for i in range(40)
    ]
    huge_close["money_leaks"] = [
        {
            "leak": f"leak_{i}",
            "amount_usd": 45.0,
            "note": "Leak detail " + ("L" * 500),
            "evidence": f"[orders.csv:{i + 1}] leak",
        }
        for i in range(20)
    ]
    huge_payload = build_discord_embed(
        huge_close,
        tax_reserve=demo_tax,
        proof=demo_proof,
        sentinel=_sample_sentinel("critical"),
    )
    assert len(huge_payload["content"]) <= 2000
    embed = huge_payload["embeds"][0]
    assert len(embed["title"]) <= 256
    assert len(embed["description"]) <= 4096
    assert len(embed["fields"]) <= 25
    for fld in embed["fields"]:
        assert 1 <= len(fld["name"]) <= 256
        assert 1 <= len(fld["value"]) <= 1024
    assert len(embed["footer"]["text"]) <= 2048
    assert _discord_embed_char_count(embed) <= 6000

    # Direct stress test on _enforce_discord_embed_limits with 35 massive fields
    enforced = _enforce_discord_embed_limits(
        {
            "title": "T" * 500,
            "description": "D" * 5000,
            "color": 0xDC2626,
            "fields": [
                {"name": f"N{i}-" + ("N" * 300), "value": "V" * 1500, "inline": False}
                for i in range(35)
            ],
            "footer": {"text": "F" * 3000},
        }
    )
    assert len(enforced["title"]) <= 256
    assert len(enforced["description"]) <= 4096
    assert len(enforced["fields"]) <= 25
    for fld in enforced["fields"]:
        assert len(fld["name"]) <= 256
        assert len(fld["value"]) <= 1024
    assert len(enforced["footer"]["text"]) <= 2048
    assert _discord_embed_char_count(enforced) <= 6000


def test_teams_adaptive_card_v14_schema_structure(tmp_path: Path) -> None:
    close, tax, proof = _build_demo_bundle(tmp_path)
    sentinel = _sample_sentinel("warning")

    payload = build_teams_adaptive_card(close, tax_reserve=tax, proof=proof, sentinel=sentinel)
    assert payload["channel"] == "teams"
    assert payload["schema_version"] == NOTIFY_SCHEMA_VERSION
    assert payload["type"] == "message"
    assert isinstance(payload["attachments"], list) and len(payload["attachments"]) == 1

    attachment = payload["attachments"][0]
    assert attachment["contentType"] == "application/vnd.microsoft.card.adaptive"
    card = attachment["content"]
    assert card["type"] == "AdaptiveCard"
    assert card["version"] == "1.4"
    assert card["$schema"] == "http://adaptivecards.io/schemas/adaptive-card.json"

    body = card["body"]
    assert isinstance(body, list) and len(body) >= 4
    assert body[0]["type"] == "TextBlock"
    assert "Tote Studio" in body[0]["text"]

    # Sentinel Container present
    containers = [b for b in body if b.get("type") == "Container"]
    assert len(containers) == 1
    assert containers[0]["style"] == "warning"

    # FactSet KPIs present with exact values
    fact_sets = [b for b in body if b.get("type") == "FactSet"]
    assert len(fact_sets) == 1
    facts = {f["title"]: f["value"] for f in fact_sets[0]["facts"]}
    assert "$274.00" in facts["GMV"]
    assert facts["True Profit"] == "$169.09"
    assert facts["Margin"] == "61.7%"
    assert facts["Money at Risk"] == "$102.75"
    assert "$86.82" in facts["Safe-to-Spend"]
    assert facts["Tax Vault"] == "$42.27"

    # VCP proof anchor in final TextBlock
    assert body[-1]["type"] == "TextBlock"
    assert proof["close_digest"][:16] in body[-1]["text"]
    assert proof["evidence_root"][:16] in body[-1]["text"]


def test_email_digest_xss_protection_zero_external_assets_and_header_safety(tmp_path: Path) -> None:
    close, tax, proof = _build_demo_bundle(tmp_path)

    # First verify clean golden demo email has zero external URLs / scripts / links
    clean_email = build_email_digest(close, tax_reserve=tax, proof=proof)
    assert clean_email["channel"] == "email"
    assert clean_email["schema_version"] == NOTIFY_SCHEMA_VERSION
    assert "Tote Studio" in clean_email["subject"]
    assert "$169.09" in clean_email["subject"]
    assert "$274.00" in clean_email["preheader"]
    assert "$274.00" in clean_email["text_body"]
    assert "$169.09" in clean_email["text_body"]
    assert "61.7%" in clean_email["text_body"]
    assert "[inventory.csv:2]" in clean_email["text_body"]
    assert "[inventory.csv:2]" in clean_email["html_body"]
    assert "<table" in clean_email["html_body"]
    assert 'style="' in clean_email["html_body"]
    assert not _EXTERNAL_TAG_RE.search(clean_email["html_body"])
    assert not _HTTP_URL_RE.search(clean_email["html_body"])

    # Now inject XSS & header injection vectors across shop, product, customer, summary, sentinel
    xss = "<script>alert(1)</script>"
    img_xss = '<img src=x onerror="alert(2)">'
    evil_close = copy.deepcopy(close)
    evil_close["shop"] = f"Evil {xss}\r\nBcc: attacker@evil.test"
    evil_close["headline"] = f"Headline {img_xss} \u2028\u2029"
    evil_close["reorder_sheet"][0]["product"] = f"Tote {xss}"
    evil_close["reorder_sheet"][0]["supplier"] = f"Acme & {img_xss}"
    evil_close["reply_queue"][0]["customer"] = f"Alice {xss}"
    evil_close["reply_queue"][0]["summary"] = f"Broken {img_xss}"
    evil_close["money_leaks"] = [
        {
            "leak": f"fee_{xss}",
            "amount_usd": 19.99,
            "note": f"Leak {img_xss}",
            "evidence": "[orders.csv:3] fee",
        }
    ]
    evil_sentinel = {
        "status": "CRITICAL",
        "summary": f"Sentinel {xss}",
        "alerts": [
            {
                "severity": "critical",
                "title": f"Alert {img_xss}",
                "citation": "[orders.csv:4] margin",
            }
        ],
    }

    evil_email = build_email_digest(
        evil_close, tax_reserve=tax, proof=proof, sentinel=evil_sentinel
    )
    html_body = evil_email["html_body"]

    # Header injection neutralized
    assert "\r" not in evil_email["subject"]
    assert "\n" not in evil_email["subject"]
    assert evil_email["subject"].startswith("[ALERT] ")

    # XSS payloads strictly escaped
    assert xss not in html_body
    assert img_xss not in html_body
    assert "\u2028" not in html_body
    assert "\u2029" not in html_body
    assert "&lt;script&gt;alert(1)&lt;/script&gt;" in html_body
    assert "&lt;img src=x onerror=&quot;alert(2)&quot;&gt;" in html_body

    # Zero <script>, <link>, <img>, or external http(s):// URLs
    assert not _EXTERNAL_TAG_RE.search(html_body)
    assert not _HTTP_URL_RE.search(html_body)


def test_pure_sidecar_non_mutation_and_empty_inputs(tmp_path: Path) -> None:
    close, tax, proof = _build_demo_bundle(tmp_path)
    sentinel = _sample_sentinel("warning")

    close_snap = copy.deepcopy(close)
    tax_snap = copy.deepcopy(tax)
    proof_snap = copy.deepcopy(proof)
    sentinel_snap = copy.deepcopy(sentinel)

    for ch in SUPPORTED_CHANNELS:
        build_notification_payload(
            close,
            channel=ch,
            tax_reserve=tax,
            proof=proof,
            sentinel=sentinel,
            shop="Override Shop",
        )

    assert close == close_snap
    assert tax == tax_snap
    assert proof == proof_snap
    assert sentinel == sentinel_snap

    # Minimal / empty / NaN inputs across all 4 channels
    empty_close: dict[str, Any] = {
        "kpis": {
            "gmv": float("nan"),
            "true_profit": float("inf"),
            "margin_pct": None,
            "money_at_risk_usd": None,
        }
    }
    ok_sentinel = {"status": "OK", "alerts": []}
    for ch in SUPPORTED_CHANNELS:
        res = build_notification_payload(empty_close, channel=ch, sentinel=ok_sentinel)
        assert res["channel"] == ch
        assert res["schema_version"] == NOTIFY_SCHEMA_VERSION
        blob = json.dumps(res)
        assert json.loads(blob) == res
        assert "$0.00" in blob
        assert "0.0%" in blob
        assert "Margin Sentinel" not in blob
        assert "MARGIN SENTINEL" not in blob


def test_invalid_channel_raises_helpful_value_error(tmp_path: Path) -> None:
    close, _, _ = _build_demo_bundle(tmp_path)
    for bad in ("telegram", "sms", "", "  "):
        with pytest.raises(ValueError) as exc_info:
            build_notification_payload(close, channel=bad)
        msg = str(exc_info.value)
        for ch in SUPPORTED_CHANNELS:
            assert ch in msg


def test_shop_override_parameter(tmp_path: Path) -> None:
    close, tax, proof = _build_demo_bundle(tmp_path, shop="Original Shop")
    for ch in SUPPORTED_CHANNELS:
        payload = build_notification_payload(
            close,
            channel=ch,
            tax_reserve=tax,
            proof=proof,
            shop="Flagship Studio",
        )
        blob = json.dumps(payload)
        assert "Flagship Studio" in blob
    assert close["shop"] == "Original Shop"


def test_margin_sentinel_live_report_interop(tmp_path: Path) -> None:
    """Verify real `margin_sentinel.analyze_margin_sentinel` output renders cleanly across all 4 channels."""
    from omni_one.packs.margin_sentinel import analyze_margin_sentinel, make_demo_sentinel_series

    close, tax, proof = _build_demo_bundle(tmp_path)
    drift_series = make_demo_sentinel_series(seed=42, days=14, shop="Tote Studio", inject_drift=True)
    drift_report = analyze_margin_sentinel(drift_series, shop="Tote Studio")
    assert drift_report["alerts"]
    first_cite = drift_report["alerts"][0]["citation"]
    assert first_cite

    for ch in SUPPORTED_CHANNELS:
        payload = build_notification_payload(
            close,
            channel=ch,
            tax_reserve=tax,
            proof=proof,
            sentinel=drift_report,
        )
        blob = json.dumps(payload)
        assert first_cite in blob, f"sentinel citation {first_cite} missing in {ch}"
        assert "/30d" in blob, f"30-day drag estimate missing in {ch}"
        if ch == "discord":
            assert payload["embeds"][0]["color"] in (0xD97706, 0xDC2626)
        if ch == "email":
            assert not _EXTERNAL_TAG_RE.search(payload["html_body"])
            assert not _HTTP_URL_RE.search(payload["html_body"])

    clean_series = make_demo_sentinel_series(seed=42, days=14, shop="Calm Ceramic Co", inject_drift=False)
    clean_report = analyze_margin_sentinel(clean_series, shop="Calm Ceramic Co")
    assert clean_report["alerts"] == []
    healthy_discord = build_discord_embed(_healthy_close(), sentinel=clean_report)
    assert healthy_discord["embeds"][0]["color"] == 0x059669

