"""Grounded MCP prompts for Omni-One v2.3 (all 4 seller prompts with Zero-LLM-Arithmetic rule)."""
from __future__ import annotations

from typing import Any

from omni_one.mcp.common import ZERO_LLM_ARITHMETIC_RULE

MCP_PROMPTS: dict[str, dict[str, Any]] = {
    "morning_close_briefing": {
        "description": "Run the 5-minute Morning Daily Close briefing, Tax Reserve Vault check, and Action Checklist sync.",
        "arguments": [
            {"name": "shop", "description": "Shop display name", "required": False},
            {"name": "folder", "description": "Optional local shop folder path", "required": False},
            {"name": "locale", "description": "Draft language (en|es|zh|fr|de)", "required": False},
            {"name": "cash_budget_usd", "description": "Optional working-capital cap (USD)", "required": False},
        ],
    },
    "draft_customer_replies": {
        "description": "Draft empathetic, policy-grounded replies for every P0/P1 angry customer message in the shop's close.",
        "arguments": [
            {"name": "shop", "description": "Shop display name", "required": False},
            {"name": "folder", "description": "Optional local shop folder path", "required": False},
            {"name": "locale", "description": "Reply language (en|es|zh|fr|de)", "required": False},
        ],
    },
    "draft_supplier_po": {
        "description": "Prepare a supplier reorder email & negotiation ask grounded in exact inventory velocity and invoice COGS.",
        "arguments": [
            {"name": "shop", "description": "Shop display name", "required": False},
            {"name": "folder", "description": "Optional local shop folder path", "required": False},
            {"name": "target_discount_pct", "description": "Optional volume discount ask %", "required": False},
        ],
    },
    "audit_and_prove_claim": {
        "description": "Verify a VCP close bundle and generate a zero-PII selective-disclosure proof certificate for an auditor or lender.",
        "arguments": [
            {"name": "close_dir", "description": "Optional close bundle directory containing close.json + proof.json", "required": False},
            {"name": "claim_id", "description": "Claim ID to disclose (default kpi:true_profit)", "required": False},
            {"name": "recipient", "description": "Lender, landlord, or CPA recipient name", "required": False},
        ],
    },
}

# Backward-compatible alias
PROMPTS = MCP_PROMPTS


def list_mcp_prompts() -> list[dict[str, Any]]:
    """Return standard MCP prompts/list descriptors."""
    return [
        {
            "name": name,
            "description": spec["description"],
            "arguments": spec["arguments"],
        }
        for name, spec in MCP_PROMPTS.items()
    ]


def get_mcp_prompt(name: str, arguments: dict[str, Any] | None = None) -> dict[str, Any]:
    """Build a grounded MCP prompt payload. Raises KeyError if prompt name is unknown."""
    if name not in MCP_PROMPTS:
        raise KeyError(f"Unknown prompt: {name}")
    spec = MCP_PROMPTS[name]
    a = arguments if isinstance(arguments, dict) else {}
    shop = str(a.get("shop") or "our shop")
    folder = str(a.get("folder") or "")
    locale = str(a.get("locale") or "en")

    if name == "morning_close_briefing":
        budget = a.get("cash_budget_usd")
        budget_note = f" with cash_budget_usd={budget}" if budget not in (None, "") else ""
        folder_note = f"folder={folder!r}" if folder else "demo=True"
        text = (
            f"Run the 5-minute Morning Daily Close briefing for shop={shop!r} ({folder_note}, locale={locale!r}){budget_note}.\n"
            "1. Call `seller_close` (set `include_full_proof=True`) and `tax_cash_reserve`.\n"
            "2. Call `action_checklist` with `action='sync_from_close'` so today's actions are persisted.\n"
            "3. Summarize: Headline, True Profit & Margin %, Money at Risk, Safe-to-Spend & daily tax transfer note, "
            "urgent ORDER TODAY reorders, and open checklist item IDs.\n\n"
            f"{ZERO_LLM_ARITHMETIC_RULE}"
        )
    elif name == "draft_customer_replies":
        folder_note = f"folder={folder!r}" if folder else "demo=True"
        text = (
            f"Prepare empathetic, copy-paste customer replies for shop={shop!r} ({folder_note}, locale={locale!r}).\n"
            "1. Call `seller_close` to retrieve `reply_queue` and `kpis.money_at_risk_usd`.\n"
            "2. For each P0/P1 customer message, present the exact customer name, channel, `[file:line]` citation, "
            "and a polished reply in the requested locale without altering any order IDs, dates, or dollar values.\n"
            "3. Remind the owner to mark each sent reply done via `action_checklist(action='mark_done', item_id=...)`.\n\n"
            f"{ZERO_LLM_ARITHMETIC_RULE}"
        )
    elif name == "draft_supplier_po":
        folder_note = f"folder={folder!r}" if folder else "demo=True"
        disc = a.get("target_discount_pct")
        disc_note = (
            f" Also run `simulate_profit(cogs_reduction_pct={disc})` to show the exact projected profit lift."
            if disc not in (None, "")
            else ""
        )
        text = (
            f"Draft a ready-to-send supplier Purchase Order email for shop={shop!r} ({folder_note}).\n"
            "1. Call `seller_close` and inspect `reorder_sheet`, `reorder_plan`, and `po_draft`.\n"
            "2. Call `close_history` to check for any supplier cost drift alerts in the persisted cost catalog.\n"
            f"3. Present the supplier-ready PO preserving exact SKU quantities, days_left, unit costs, and `[file:line]` citations.{disc_note}\n\n"
            f"{ZERO_LLM_ARITHMETIC_RULE}"
        )
    else:  # audit_and_prove_claim
        close_dir = str(a.get("close_dir") or "")
        claim_id = str(a.get("claim_id") or "kpi:true_profit")
        recipient = str(a.get("recipient") or "")
        src_note = f"close_dir={close_dir!r}" if close_dir else "demo=True"
        rec_note = f" for recipient={recipient!r}" if recipient else ""
        text = (
            f"Audit the Verifiable Close Protocol (VCP v1) proof and issue a zero-PII selective-disclosure certificate "
            f"for claim_id={claim_id!r} ({src_note}){rec_note}.\n"
            "1. Call `verify_close` to confirm `verified=True`, `close_digest`, `evidence_root`, and `chain_hash`.\n"
            "2. Call `prove_claim` with `claim_id`, `recipient`, and `include_html=False` (or `True` if user asks for HTML).\n"
            "3. Report the exact verified claim value, `leaf_hash`, `evidence_root`, `merkle_path` length, and redacted fields list.\n\n"
            f"{ZERO_LLM_ARITHMETIC_RULE}"
        )

    return {
        "description": spec["description"],
        "messages": [
            {
                "role": "user",
                "content": {"type": "text", "text": text},
            }
        ],
    }


__all__ = [
    "MCP_PROMPTS",
    "PROMPTS",
    "get_mcp_prompt",
    "list_mcp_prompts",
]
