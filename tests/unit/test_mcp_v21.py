"""Comprehensive unit tests for Omni-One MCP Server v2.1."""
from __future__ import annotations

import io
import json
from pathlib import Path

import pytest

import omni_one.infra.store as store_mod
import omni_one.mcp_server as mcp


@pytest.fixture(autouse=True)
def _isolated_data_dir(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Isolate LocalStore / ActionChecklist / CloseMemory state per test."""
    data_dir = tmp_path / "omni_data"
    monkeypatch.setenv("OMNI_DATA_DIR", str(data_dir))
    monkeypatch.setenv("DUCKDB_PATH", str(data_dir / "omni.duckdb"))
    if store_mod._global_store is not None:
        store_mod._global_store.close()
    monkeypatch.setattr(store_mod, "_global_store", None)
    yield
    if store_mod._global_store is not None:
        store_mod._global_store.close()
    store_mod._global_store = None


def test_mcp_26_tools_and_explicit_schemas():
    """All 26 tools are registered and every single one has an explicit valid inputSchema."""
    assert len(mcp.TOOLS) == 26
    assert set(mcp.TOOLS) == set(mcp.TOOL_SCHEMAS)

    resp = mcp.handle_message({"jsonrpc": "2.0", "id": 1, "method": "tools/list"})
    assert resp is not None
    tools = resp["result"]["tools"]
    assert len(tools) == 26
    expected_new = {
        "prove_claim",
        "tax_cash_reserve",
        "morning_digest",
        "action_checklist",
        "accounting_ledger",
        "diff_closes",
    }
    assert expected_new <= {t["name"] for t in tools}

    for tool in tools:
        assert isinstance(tool["description"], str) and len(tool["description"]) >= 12
        schema = tool["inputSchema"]
        assert isinstance(schema, dict)
        assert schema.get("type") == "object"
        assert isinstance(schema.get("properties"), dict)


def test_mcp_initialize_protocol_version_negotiation():
    """Default protocolVersion is 2024-11-05; 2025-03-26 is echoed only when explicitly requested."""
    # Omitted protocolVersion -> default 2024-11-05
    r_default = mcp.handle_message({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}})
    assert r_default is not None
    res = r_default["result"]
    assert res["protocolVersion"] == "2024-11-05"
    assert res["serverInfo"] == {"name": "omni-one", "version": "2.2.0"}
    assert res["capabilities"] == {
        "tools": {"listChanged": False},
        "resources": {"subscribe": False, "listChanged": False},
        "prompts": {"listChanged": False},
    }

    # Explicit 2025-03-26 -> echoed
    r_2025 = mcp.handle_message(
        {
            "jsonrpc": "2.0",
            "id": 2,
            "method": "initialize",
            "params": {"protocolVersion": "2025-03-26"},
        }
    )
    assert r_2025 is not None
    assert r_2025["result"]["protocolVersion"] == "2025-03-26"

    # Unsupported version -> fallback to 2024-11-05
    r_unknown = mcp.handle_message(
        {
            "jsonrpc": "2.0",
            "id": 3,
            "method": "initialize",
            "params": {"protocolVersion": "1999-01-01"},
        }
    )
    assert r_unknown is not None
    assert r_unknown["result"]["protocolVersion"] == "2024-11-05"


def test_mcp_seller_close_to_verify_close_digest_parity():
    """Piping seller_close(include_full_proof=True) -> verify_close MUST verify cleanly (po_draft preserved)."""
    c_resp = mcp.handle_message(
        {
            "jsonrpc": "2.0",
            "id": 10,
            "method": "tools/call",
            "params": {
                "name": "seller_close",
                "arguments": {"demo": True, "seed": 42, "include_full_proof": True},
            },
        }
    )
    assert c_resp is not None and c_resp["result"]["isError"] is False
    close_data = c_resp["result"]["structuredContent"]
    assert "po_draft" in close_data and len(close_data["po_draft"]) > 10
    assert "full_proof" in close_data and isinstance(close_data["full_proof"].get("claims"), list)

    v_resp = mcp.handle_message(
        {
            "jsonrpc": "2.0",
            "id": 11,
            "method": "tools/call",
            "params": {
                "name": "verify_close",
                "arguments": {"close": close_data, "proof": close_data["full_proof"]},
            },
        }
    )
    assert v_resp is not None and v_resp["result"]["isError"] is False
    ver = v_resp["result"]["structuredContent"]
    assert ver["verified"] is True, ver
    checks = {ch["name"]: ch["ok"] for ch in ver["checks"]}
    assert checks["close_digest"] is True
    assert checks["evidence_merkle_root"] is True
    assert checks["chain_hash"] is True


def test_mcp_v21_four_new_tools_via_tools_call(tmp_path: Path):
    """prove_claim, tax_cash_reserve, morning_digest, and action_checklist work via MCP tools/call."""
    # 1) prove_claim: list_claims + single claim + HTML cert
    r_list = mcp.handle_message(
        {
            "jsonrpc": "2.0",
            "id": 20,
            "method": "tools/call",
            "params": {"name": "prove_claim", "arguments": {"demo": True, "list_claims": True}},
        }
    )
    assert r_list is not None and r_list["result"]["isError"] is False
    listed = r_list["result"]["structuredContent"]
    assert listed["claim_count"] >= 5
    assert any(c["claim_id"] == "kpi:true_profit" for c in listed["claims"])

    r_prove = mcp.handle_message(
        {
            "jsonrpc": "2.0",
            "id": 21,
            "method": "tools/call",
            "params": {
                "name": "prove_claim",
                "arguments": {
                    "claim_id": "kpi:true_profit",
                    "demo": True,
                    "recipient": "Community Bank",
                    "include_html": True,
                },
            },
        }
    )
    assert r_prove is not None and r_prove["result"]["isError"] is False
    disc = r_prove["result"]["structuredContent"]
    assert disc["verified"] is True
    assert disc["claim"]["claim_id"] == "kpi:true_profit"
    assert disc["claim"]["value"] == 169.09
    assert disc["recipient"] == "Community Bank"
    assert "OmniProofVerifier" in disc["html"]

    # 2) tax_cash_reserve
    r_tax = mcp.handle_message(
        {
            "jsonrpc": "2.0",
            "id": 22,
            "method": "tools/call",
            "params": {
                "name": "tax_cash_reserve",
                "arguments": {
                    "demo": True,
                    "sales_tax_rate_pct": 8.0,
                    "income_tax_rate_pct": 25.0,
                    "cash_on_hand_usd": 500.0,
                },
            },
        }
    )
    assert r_tax is not None and r_tax["result"]["isError"] is False
    tax = r_tax["result"]["structuredContent"]
    assert tax["sales_tax_escrow_usd"] == round(274.0 * 0.08, 2)
    assert tax["income_tax_reserve_usd"] == round(169.09 * 0.25, 2)
    assert tax["owner_draw_from_cash_usd"] is not None

    # 3) morning_digest (metadata only, include_html=True, out_path allowed + traversal rejected)
    out_file = Path("/tmp") / f"mcp_digest_{tmp_path.name}.html"
    try:
        r_dig = mcp.handle_message(
            {
                "jsonrpc": "2.0",
                "id": 23,
                "method": "tools/call",
                "params": {
                    "name": "morning_digest",
                    "arguments": {"demo": True, "out_path": str(out_file), "include_html": False},
                },
            }
        )
        assert r_dig is not None and r_dig["result"]["isError"] is False
        dig = r_dig["result"]["structuredContent"]
        assert dig["bytes"] > 1000
        assert len(dig["sha256"]) == 64
        assert "html" not in dig
        assert dig["out_path"] == str(out_file)
        assert out_file.exists() and "Omni-One Morning Brief" in out_file.read_text(encoding="utf-8")
    finally:
        out_file.unlink(missing_ok=True)

    r_dig_html = mcp.handle_message(
        {
            "jsonrpc": "2.0",
            "id": 24,
            "method": "tools/call",
            "params": {"name": "morning_digest", "arguments": {"demo": True, "include_html": True}},
        }
    )
    assert r_dig_html is not None and r_dig_html["result"]["isError"] is False
    assert "<!DOCTYPE html>" in r_dig_html["result"]["structuredContent"]["html"]

    r_dig_bad = mcp.handle_message(
        {
            "jsonrpc": "2.0",
            "id": 25,
            "method": "tools/call",
            "params": {"name": "morning_digest", "arguments": {"demo": True, "out_path": "/etc/evil.html"}},
        }
    )
    assert r_dig_bad is not None and r_dig_bad["result"]["isError"] is True

    # 4) action_checklist lifecycle
    shop = "mcp-ck-shop"
    r_sync = mcp.handle_message(
        {
            "jsonrpc": "2.0",
            "id": 26,
            "method": "tools/call",
            "params": {"name": "action_checklist", "arguments": {"action": "sync_from_close", "shop": shop, "demo": True}},
        }
    )
    assert r_sync is not None and r_sync["result"]["isError"] is False
    synced = r_sync["result"]["structuredContent"]
    assert synced["open_count"] >= 2
    first_id = synced["items"][0]["item_id"]

    r_done = mcp.handle_message(
        {
            "jsonrpc": "2.0",
            "id": 27,
            "method": "tools/call",
            "params": {
                "name": "action_checklist",
                "arguments": {"action": "mark_done", "shop": shop, "item_id": first_id, "note": "handled"},
            },
        }
    )
    assert r_done is not None and r_done["result"]["isError"] is False
    assert r_done["result"]["structuredContent"]["done_count"] == 1

    r_open = mcp.handle_message(
        {
            "jsonrpc": "2.0",
            "id": 28,
            "method": "tools/call",
            "params": {"name": "action_checklist", "arguments": {"action": "mark_open", "shop": shop, "item_id": first_id}},
        }
    )
    assert r_open is not None and r_open["result"]["isError"] is False
    assert r_open["result"]["structuredContent"]["done_count"] == 0

    r_clear = mcp.handle_message(
        {
            "jsonrpc": "2.0",
            "id": 29,
            "method": "tools/call",
            "params": {"name": "action_checklist", "arguments": {"action": "clear", "shop": shop}},
        }
    )
    assert r_clear is not None and r_clear["result"]["isError"] is False
    assert r_clear["result"]["structuredContent"]["open_count"] == 0


def test_mcp_resources_list_templates_and_read():
    """resources/list (5), resources/templates/list (2), resources/read for all 7 + -32002 unknown URI."""
    rl = mcp.handle_message({"jsonrpc": "2.0", "id": 30, "method": "resources/list"})
    assert rl is not None
    resources = rl["result"]["resources"]
    assert len(resources) == 5
    uris = [r["uri"] for r in resources]
    assert uris == [
        "omni://shop/latest",
        "omni://shop/checklist",
        "omni://shop/tax-reserve",
        "omni://shop/ledger",
        "omni://vcp/spec",
    ]

    rt = mcp.handle_message({"jsonrpc": "2.0", "id": 31, "method": "resources/templates/list"})
    assert rt is not None
    templates = rt["result"]["resourceTemplates"]
    assert len(templates) == 2
    assert {t["uriTemplate"] for t in templates} == {
        "omni://shop/{shop}/history",
        "omni://shop/{shop}/claim/{claim_id}",
    }

    # Read all 5 concrete resources
    r_latest = mcp.handle_message(
        {"jsonrpc": "2.0", "id": 32, "method": "resources/read", "params": {"uri": "omni://shop/latest"}}
    )
    assert r_latest is not None
    latest_obj = json.loads(r_latest["result"]["contents"][0]["text"])
    assert latest_obj["source"] == "demo_fallback"
    assert latest_obj["kpis"]["true_profit"] == 169.09

    r_ck = mcp.handle_message(
        {"jsonrpc": "2.0", "id": 33, "method": "resources/read", "params": {"uri": "omni://shop/checklist"}}
    )
    assert r_ck is not None
    assert "items" in json.loads(r_ck["result"]["contents"][0]["text"])

    r_tax = mcp.handle_message(
        {"jsonrpc": "2.0", "id": 34, "method": "resources/read", "params": {"uri": "omni://shop/tax-reserve"}}
    )
    assert r_tax is not None
    assert "safe_to_spend_from_period_usd" in json.loads(r_tax["result"]["contents"][0]["text"])

    r_ledger = mcp.handle_message(
        {"jsonrpc": "2.0", "id": 340, "method": "resources/read", "params": {"uri": "omni://shop/ledger"}}
    )
    assert r_ledger is not None
    ledger_obj = json.loads(r_ledger["result"]["contents"][0]["text"])
    assert ledger_obj["source"] == "demo_fallback"
    assert ledger_obj["balanced"] is True
    assert ledger_obj["total_debits_cents"] == ledger_obj["total_credits_cents"] > 0
    assert ledger_obj["tax_entries_included"] is True

    # Persist a snapshot and confirm omni://shop/ledger reads from local_store
    snap_close = {
        "shop": "our shop",
        "date": "2026-10-15",
        "kpis": {"gmv": 100.0, "fees": 5.0, "shipping": 5.0, "cogs": 20.0, "true_profit": 70.0},
    }
    store_mod.LocalStore().save_latest_close("our shop", snap_close)
    r_ledger_saved = mcp.handle_message(
        {"jsonrpc": "2.0", "id": 341, "method": "resources/read", "params": {"uri": "omni://shop/ledger"}}
    )
    assert r_ledger_saved is not None
    ledger_saved = json.loads(r_ledger_saved["result"]["contents"][0]["text"])
    assert ledger_saved["source"] == "local_store"
    assert ledger_saved["balanced"] is True
    assert ledger_saved["date"] == "2026-10-15"

    r_spec = mcp.handle_message(
        {"jsonrpc": "2.0", "id": 35, "method": "resources/read", "params": {"uri": "omni://vcp/spec"}}
    )
    assert r_spec is not None
    spec_content = r_spec["result"]["contents"][0]
    assert spec_content["mimeType"] == "text/markdown"
    assert "Verifiable Close Protocol" in spec_content["text"]

    # Read both templated resources
    r_hist = mcp.handle_message(
        {"jsonrpc": "2.0", "id": 36, "method": "resources/read", "params": {"uri": "omni://shop/My%20Shop/history"}}
    )
    assert r_hist is not None
    hist_obj = json.loads(r_hist["result"]["contents"][0]["text"])
    assert hist_obj["shop"] == "My Shop"

    r_claim = mcp.handle_message(
        {
            "jsonrpc": "2.0",
            "id": 37,
            "method": "resources/read",
            "params": {"uri": "omni://shop/our%20shop/claim/kpi:true_profit"},
        }
    )
    assert r_claim is not None
    claim_obj = json.loads(r_claim["result"]["contents"][0]["text"])
    assert claim_obj["verified"] is True
    assert claim_obj["claim"]["claim_id"] == "kpi:true_profit"

    # Unknown URI -> -32002
    r_bad = mcp.handle_message(
        {"jsonrpc": "2.0", "id": 38, "method": "resources/read", "params": {"uri": "omni://does/not/exist"}}
    )
    assert r_bad is not None
    assert r_bad["error"]["code"] == -32002


def test_mcp_v22_accounting_ledger_and_diff_closes_tools(tmp_path: Path):
    """accounting_ledger and diff_closes MCP tools support JSON/text formats, files, and path guards."""
    # 1) accounting_ledger JSON (with and without tax entries)
    r_ldg = mcp.handle_message(
        {
            "jsonrpc": "2.0",
            "id": 220,
            "method": "tools/call",
            "params": {
                "name": "accounting_ledger",
                "arguments": {"demo": True, "income_tax_rate_pct": 25.0, "sales_tax_rate_pct": 8.0},
            },
        }
    )
    assert r_ldg is not None and r_ldg["result"]["isError"] is False
    ldg = r_ldg["result"]["structuredContent"]
    assert ldg["balanced"] is True
    assert ldg["tax_entries_included"] is True
    assert ldg["total_debits_cents"] == ldg["total_credits_cents"] > 0

    for fmt, marker in (
        ("qbo", "JournalNo,JournalDate,AccountName,Debits,Credits,Description,Name"),
        ("xero", "*Narration,*Date,Description,*AccountCode,*TaxRate,*Amount"),
        ("beancount", "open Assets:MarketplaceClearing USD"),
    ):
        r_fmt = mcp.handle_message(
            {
                "jsonrpc": "2.0",
                "id": 221,
                "method": "tools/call",
                "params": {"name": "accounting_ledger", "arguments": {"demo": True, "format": fmt}},
            }
        )
        assert r_fmt is not None and r_fmt["result"]["isError"] is False
        sc = r_fmt["result"]["structuredContent"]
        assert sc["format"] == fmt and sc["balanced"] is True
        assert marker in sc["content"]

    r_notax = mcp.handle_message(
        {
            "jsonrpc": "2.0",
            "id": 222,
            "method": "tools/call",
            "params": {
                "name": "accounting_ledger",
                "arguments": {"demo": True, "include_tax_entries": False, "format": "json"},
            },
        }
    )
    assert r_notax is not None and r_notax["result"]["isError"] is False
    assert r_notax["result"]["structuredContent"]["tax_entries_included"] is False

    # close_path inside /tmp allowed; /etc rejected
    close_file = tmp_path / "close.json"
    c_demo, _ = mcp._build_demo_close_and_proof(seed=42, shop="Path Shop")
    close_file.write_text(json.dumps(c_demo), encoding="utf-8")
    r_path = mcp.handle_message(
        {
            "jsonrpc": "2.0",
            "id": 223,
            "method": "tools/call",
            "params": {"name": "accounting_ledger", "arguments": {"close_path": str(close_file)}},
        }
    )
    assert r_path is not None and r_path["result"]["isError"] is False
    assert r_path["result"]["structuredContent"]["shop"] == "Path Shop"

    r_ldg_bad = mcp.handle_message(
        {
            "jsonrpc": "2.0",
            "id": 224,
            "method": "tools/call",
            "params": {"name": "accounting_ledger", "arguments": {"close_path": "/etc/passwd"}},
        }
    )
    assert r_ldg_bad is not None and r_ldg_bad["result"]["isError"] is True

    # 2) diff_closes JSON, markdown, terminal, path pair, and path guard
    r_diff = mcp.handle_message(
        {
            "jsonrpc": "2.0",
            "id": 225,
            "method": "tools/call",
            "params": {"name": "diff_closes", "arguments": {"demo": True}},
        }
    )
    assert r_diff is not None and r_diff["result"]["isError"] is False
    diff_obj = r_diff["result"]["structuredContent"]
    assert diff_obj["vcp_chain"]["chain_intact"] is True
    assert diff_obj["profit_bridge"]["bridge_residual_usd"] == 0.0

    for fmt, marker in (("markdown", "## Omni-One Close Diff"), ("terminal", "PROFIT VARIANCE BRIDGE")):
        r_dfmt = mcp.handle_message(
            {
                "jsonrpc": "2.0",
                "id": 226,
                "method": "tools/call",
                "params": {"name": "diff_closes", "arguments": {"demo": True, "format": fmt}},
            }
        )
        assert r_dfmt is not None and r_dfmt["result"]["isError"] is False
        sc = r_dfmt["result"]["structuredContent"]
        assert sc["format"] == fmt and marker in sc["content"]

    from omni_one.packs.close_diff import make_demo_diff_pair

    d1, d2 = make_demo_diff_pair()
    pa = tmp_path / "d1.json"
    pb = tmp_path / "d2.json"
    pa.write_text(json.dumps(d1), encoding="utf-8")
    pb.write_text(json.dumps(d2), encoding="utf-8")
    r_dpair = mcp.handle_message(
        {
            "jsonrpc": "2.0",
            "id": 227,
            "method": "tools/call",
            "params": {"name": "diff_closes", "arguments": {"path_a": str(pa), "path_b": str(pb)}},
        }
    )
    assert r_dpair is not None and r_dpair["result"]["isError"] is False
    assert r_dpair["result"]["structuredContent"]["vcp_chain"]["chain_status"] == "CHAIN_INTACT"

    r_diff_bad = mcp.handle_message(
        {
            "jsonrpc": "2.0",
            "id": 228,
            "method": "tools/call",
            "params": {"name": "diff_closes", "arguments": {"path_a": "/etc", "path_b": str(pb)}},
        }
    )
    assert r_diff_bad is not None and r_diff_bad["result"]["isError"] is True



def test_mcp_prompts_list_and_get_zero_llm_arithmetic():
    """prompts/list (4), prompts/get embeds Zero-LLM-Arithmetic rule in all 4, unknown -> -32602."""
    pl = mcp.handle_message({"jsonrpc": "2.0", "id": 40, "method": "prompts/list"})
    assert pl is not None
    prompts = pl["result"]["prompts"]
    assert len(prompts) == 4
    expected_names = [
        "morning_close_briefing",
        "draft_customer_replies",
        "draft_supplier_po",
        "audit_and_prove_claim",
    ]
    assert [p["name"] for p in prompts] == expected_names

    for idx, pname in enumerate(expected_names, start=41):
        pg = mcp.handle_message(
            {
                "jsonrpc": "2.0",
                "id": idx,
                "method": "prompts/get",
                "params": {"name": pname, "arguments": {"shop": "Maya's Shop", "claim_id": "kpi:gmv"}},
            }
        )
        assert pg is not None and "result" in pg
        msgs = pg["result"]["messages"]
        assert len(msgs) == 1 and msgs[0]["role"] == "user"
        text = msgs[0]["content"]["text"]
        assert "ZERO-LLM-ARITHMETIC" in text

    r_unk = mcp.handle_message(
        {"jsonrpc": "2.0", "id": 49, "method": "prompts/get", "params": {"name": "no_such_prompt"}}
    )
    assert r_unk is not None
    assert r_unk["error"]["code"] == -32602


def test_mcp_serve_stdio_stdout_isolation_and_parse_error(monkeypatch: pytest.MonkeyPatch):
    """serve_stdio redirects accidental prints to stderr and returns -32700 on invalid JSON."""

    def _noisy_tool(args: dict) -> dict:
        print("ACCIDENTAL_STDOUT_NOISE")
        return {"clean": True, "echo": args.get("v")}

    monkeypatch.setitem(mcp.TOOLS, "_test_noisy", _noisy_tool)

    fake_in = io.StringIO(
        "{not-valid-json\n"
        + json.dumps({"jsonrpc": "2.0", "id": 99, "method": "tools/call", "params": {"name": "_test_noisy", "arguments": {"v": 7}}})
        + "\n"
    )
    fake_out = io.StringIO()
    fake_err = io.StringIO()

    monkeypatch.setattr(mcp.sys, "stdin", fake_in)
    monkeypatch.setattr(mcp.sys, "stdout", fake_out)
    monkeypatch.setattr(mcp.sys, "stderr", fake_err)

    mcp.serve_stdio()

    out_lines = [json.loads(line) for line in fake_out.getvalue().strip().splitlines()]
    assert len(out_lines) == 2
    # Line 1: JSON-RPC Parse Error -32700
    assert out_lines[0]["jsonrpc"] == "2.0"
    assert out_lines[0]["error"]["code"] == -32700
    # Line 2: Clean JSON-RPC result with ZERO stray stdout noise
    assert out_lines[1]["id"] == 99
    assert out_lines[1]["result"]["isError"] is False
    assert out_lines[1]["result"]["structuredContent"] == {"clean": True, "echo": 7}
    # Accidental print went safely to stderr
    assert "ACCIDENTAL_STDOUT_NOISE" in fake_err.getvalue()
