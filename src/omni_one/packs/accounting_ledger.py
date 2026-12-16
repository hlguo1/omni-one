"""
Balanced Double-Entry General Ledger & CPA Export Engine (Pure Deterministic Sidecar).
======================================================================================
Translates a sealed Omni-One Daily Close (plus optional Tax Reserve Vault snapshot)
into an auditable, penny-exact double-entry general ledger journal and exports ready
for QuickBooks Online, Xero, and Beancount plain-text accounting.

Design guarantees:
- 100% exact `decimal.Decimal` integer-cent math (`ROUND_HALF_UP`):
  `total_debits_cents == total_credits_cents` holds mathematically on every input
  (profitable close, zero-GMV close, net loss / negative clearing payout, tax vault
  enabled/disabled, arbitrary fractional pennies).
- Pure sidecar: never mutates `close` or `tax_reserve`.
- Every journal line cites its source (`[close:kpis]`, `[tax_reserve:...]`) and
  anchors to the close's Verifiable Close Protocol (`evidence_root`, `close_digest`).
- Zero third-party dependencies, zero LLM arithmetic, offline, $0.
"""
from __future__ import annotations

import csv
import io
import json
import math
import re
from datetime import date
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation
from pathlib import Path
from typing import Any

from omni_one.core.proof import compute_close_digest

_CENT = Decimal("0.01")
_HUNDRED = Decimal(100)
_ISO_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")

CHART_OF_ACCOUNTS: dict[str, dict[str, str]] = {
    "1010": {
        "code": "1010",
        "name": "Assets:MarketplaceClearing",
        "account_type": "Asset",
        "normal_balance": "debit",
    },
    "1020": {
        "code": "1020",
        "name": "Assets:TaxReserveVault",
        "account_type": "Asset",
        "normal_balance": "debit",
    },
    "1200": {
        "code": "1200",
        "name": "Assets:Inventory",
        "account_type": "Asset",
        "normal_balance": "debit",
    },
    "2100": {
        "code": "2100",
        "name": "Liabilities:SalesTaxPayable",
        "account_type": "Liability",
        "normal_balance": "credit",
    },
    "2200": {
        "code": "2200",
        "name": "Liabilities:EstimatedIncomeTax",
        "account_type": "Liability",
        "normal_balance": "credit",
    },
    "4000": {
        "code": "4000",
        "name": "Income:GrossMerchandiseSales",
        "account_type": "Income",
        "normal_balance": "credit",
    },
    "5000": {
        "code": "5000",
        "name": "Expenses:CostOfGoodsSold",
        "account_type": "Expense",
        "normal_balance": "debit",
    },
    "5100": {
        "code": "5100",
        "name": "Expenses:PlatformAndPaymentFees",
        "account_type": "Expense",
        "normal_balance": "debit",
    },
    "5200": {
        "code": "5200",
        "name": "Expenses:OutboundShipping",
        "account_type": "Expense",
        "normal_balance": "debit",
    },
}


def _to_cents(value: Any) -> int:
    """Convert any numeric value to exact integer cents using `ROUND_HALF_UP`."""
    if value is None or isinstance(value, bool):
        return 0
    if isinstance(value, Decimal):
        dec = value
    elif isinstance(value, int):
        dec = Decimal(value)
    elif isinstance(value, float):
        if math.isnan(value) or math.isinf(value):
            return 0
        # Converting via str(float) avoids IEEE-754 binary noise (e.g. 2.675 -> 2.674999...).
        dec = Decimal(str(value))
    else:
        raw = str(value).strip().replace(",", "")
        if not raw:
            return 0
        try:
            dec = Decimal(raw)
        except (InvalidOperation, ValueError):
            return 0
    if dec.is_nan() or dec.is_infinite():
        return 0
    quantized = dec.quantize(_CENT, rounding=ROUND_HALF_UP)
    return int(quantized * _HUNDRED)


def _cents_to_usd(cents: int) -> float:
    return float(Decimal(cents) / _HUNDRED)


def _cents_to_str(cents: int) -> str:
    return f"{Decimal(cents) / _HUNDRED:.2f}"


def _as_dict(value: Any) -> dict[str, Any]:
    return value if isinstance(value, dict) else {}


def _clean_single_line(text: str) -> str:
    return " ".join(str(text or "").replace("\r", " ").replace("\n", " ").split())


def _escape_beancount_str(text: str) -> str:
    cleaned = _clean_single_line(text)
    return cleaned.replace("\\", "\\\\").replace('"', '\\"')


def _normalize_date(raw_date: str) -> str:
    candidate = str(raw_date or "").strip()
    if _ISO_DATE_RE.match(candidate):
        return candidate
    if len(candidate) >= 10 and _ISO_DATE_RE.match(candidate[:10]):
        return candidate[:10]
    return date.today().isoformat()


def _make_entry(
    account_code: str,
    *,
    debit_cents: int = 0,
    credit_cents: int = 0,
    memo: str,
    citation: str,
    entry_group: str,
) -> dict[str, Any]:
    acct = CHART_OF_ACCOUNTS[account_code]
    return {
        "account_code": acct["code"],
        "account_name": acct["name"],
        "account_type": acct["account_type"],
        "debit_usd": _cents_to_usd(debit_cents),
        "credit_usd": _cents_to_usd(credit_cents),
        "debit_cents": debit_cents,
        "credit_cents": credit_cents,
        "memo": _clean_single_line(memo),
        "citation": _clean_single_line(citation),
        "entry_group": entry_group,
    }


def _append_signed_line(
    entries: list[dict[str, Any]],
    account_code: str,
    signed_debit_cents: int,
    *,
    debit_memo: str,
    credit_memo: str,
    citation: str,
    entry_group: str,
) -> None:
    """Append a balanced non-zero entry; positive -> debit, negative -> credit, 0 -> skip."""
    if signed_debit_cents == 0:
        return
    if signed_debit_cents > 0:
        entries.append(
            _make_entry(
                account_code,
                debit_cents=signed_debit_cents,
                credit_cents=0,
                memo=debit_memo,
                citation=citation,
                entry_group=entry_group,
            )
        )
    else:
        entries.append(
            _make_entry(
                account_code,
                debit_cents=0,
                credit_cents=-signed_debit_cents,
                memo=credit_memo,
                citation=citation,
                entry_group=entry_group,
            )
        )


def build_double_entry_journal(
    close: dict[str, Any],
    *,
    tax_reserve: dict[str, Any] | None = None,
    shop: str = "",
    date_str: str = "",
    include_tax_entries: bool = True,
    currency: str = "USD",
) -> dict[str, Any]:
    """Build a penny-exact, mathematically balanced double-entry journal from a close dict.

    Pure sidecar: reads `close` and optional `tax_reserve` without mutating either input.
    """
    kpis = _as_dict(close.get("kpis"))
    proof = _as_dict(close.get("proof"))

    resolved_shop = _clean_single_line(shop or str(close.get("shop") or "our shop")) or "our shop"
    resolved_date = _normalize_date(date_str or str(close.get("date") or ""))
    resolved_currency = re.sub(r"[^A-Z0-9._-]", "", str(currency or "USD").strip().upper()) or "USD"

    evidence_root = str(proof.get("evidence_root") or "").strip()
    close_digest_raw = str(proof.get("close_digest") or "").strip()
    if close_digest_raw:
        close_digest = close_digest_raw
    else:
        try:
            close_digest = compute_close_digest(close)
        except ValueError:
            def _sanitize_nonfinite(obj: Any) -> Any:
                if isinstance(obj, float):
                    return obj if math.isfinite(obj) else 0.0
                if isinstance(obj, dict):
                    return {k: _sanitize_nonfinite(v) for k, v in obj.items()}
                if isinstance(obj, list):
                    return [_sanitize_nonfinite(v) for v in obj]
                if isinstance(obj, tuple):
                    return tuple(_sanitize_nonfinite(v) for v in obj)
                return obj

            close_digest = compute_close_digest(_sanitize_nonfinite(close))
    compact_date = resolved_date.replace("-", "")
    journal_id = f"JE-{compact_date}-{close_digest[:8]}"

    gmv_cents = _to_cents(kpis.get("gmv", 0))
    fees_cents = _to_cents(kpis.get("fees", 0))
    shipping_cents = _to_cents(kpis.get("shipping", 0))
    cogs_cents = _to_cents(kpis.get("cogs", 0))
    # Exact integer-cent clearing settlement guarantees Operating Close balances identically.
    net_payout_cents = gmv_cents - fees_cents - shipping_cents

    entries: list[dict[str, Any]] = []

    # ---- Entry 1: Operating Close ----
    # Net payout clearing (Asset 1010): Debit when positive payout, Credit when negative net.
    _append_signed_line(
        entries,
        "1010",
        net_payout_cents,
        debit_memo="Net marketplace clearing payout receivable",
        credit_memo="Net marketplace clearing deficit payable",
        citation="[close:kpis]",
        entry_group="operating_close",
    )
    # Platform & payment fees (Expense 5100): Debit positive fees.
    _append_signed_line(
        entries,
        "5100",
        fees_cents,
        debit_memo="Marketplace platform and payment processing fees",
        credit_memo="Marketplace fee rebate / credit adjustment",
        citation="[close:kpis]",
        entry_group="operating_close",
    )
    # Outbound shipping (Expense 5200): Debit positive shipping.
    _append_signed_line(
        entries,
        "5200",
        shipping_cents,
        debit_memo="Outbound order fulfillment and shipping labels",
        credit_memo="Outbound shipping carrier refund / credit",
        citation="[close:kpis]",
        entry_group="operating_close",
    )
    # Gross merchandise sales (Income 4000): Credit positive GMV (signed_debit = -gmv).
    _append_signed_line(
        entries,
        "4000",
        -gmv_cents,
        debit_memo="Gross merchandise sales reversal / net refunds",
        credit_memo="Gross merchandise sales revenue",
        citation="[close:kpis]",
        entry_group="operating_close",
    )
    # Cost of Goods Sold (Expense 5000) & Inventory relief (Asset 1200).
    _append_signed_line(
        entries,
        "5000",
        cogs_cents,
        debit_memo="Cost of goods sold for settled orders",
        credit_memo="Cost of goods sold reversal / returned units",
        citation="[close:kpis]",
        entry_group="operating_close",
    )
    _append_signed_line(
        entries,
        "1200",
        -cogs_cents,
        debit_memo="Inventory restocked from returns adjustment",
        credit_memo="Inventory relief for units sold",
        citation="[close:kpis]",
        entry_group="operating_close",
    )

    # ---- Entry 2: Tax Vault Reserve (optional) ----
    tax_entries_included = False
    if include_tax_entries and isinstance(tax_reserve, dict):
        sales_tax_cents = _to_cents(tax_reserve.get("sales_tax_escrow_usd", 0))
        income_tax_cents = _to_cents(tax_reserve.get("income_tax_reserve_usd", 0))

        if sales_tax_cents > 0:
            entries.append(
                _make_entry(
                    "1020",
                    debit_cents=sales_tax_cents,
                    credit_cents=0,
                    memo="Transfer sales tax escrow to Tax Reserve Vault",
                    citation="[tax_reserve:sales_tax_escrow]",
                    entry_group="tax_reserve",
                )
            )
            entries.append(
                _make_entry(
                    "2100",
                    debit_cents=0,
                    credit_cents=sales_tax_cents,
                    memo="Accrue sales tax payable liability",
                    citation="[tax_reserve:sales_tax_escrow]",
                    entry_group="tax_reserve",
                )
            )
            tax_entries_included = True

        if income_tax_cents > 0:
            entries.append(
                _make_entry(
                    "1020",
                    debit_cents=income_tax_cents,
                    credit_cents=0,
                    memo="Transfer estimated income tax reserve to Tax Reserve Vault",
                    citation="[tax_reserve:income_tax_reserve]",
                    entry_group="tax_reserve",
                )
            )
            entries.append(
                _make_entry(
                    "2200",
                    debit_cents=0,
                    credit_cents=income_tax_cents,
                    memo="Accrue estimated quarterly income tax liability",
                    citation="[tax_reserve:income_tax_reserve]",
                    entry_group="tax_reserve",
                )
            )
            tax_entries_included = True

    total_debits_cents = sum(int(e["debit_cents"]) for e in entries)
    total_credits_cents = sum(int(e["credit_cents"]) for e in entries)
    if total_debits_cents != total_credits_cents:
        raise AssertionError(
            f"Double-entry imbalance detected: debits={total_debits_cents} != credits={total_credits_cents}"
        )

    return {
        "journal_id": journal_id,
        "shop": resolved_shop,
        "date": resolved_date,
        "currency": resolved_currency,
        "balanced": total_debits_cents == total_credits_cents,
        "total_debits_usd": _cents_to_usd(total_debits_cents),
        "total_credits_usd": _cents_to_usd(total_credits_cents),
        "total_debits_cents": total_debits_cents,
        "total_credits_cents": total_credits_cents,
        "entry_count": len(entries),
        "tax_entries_included": tax_entries_included,
        "entries": entries,
        "vcp_anchor": {
            "evidence_root": evidence_root,
            "close_digest": close_digest,
        },
        "deterministic": True,
        "free": True,
        "offline": True,
    }


def _entry_cents(entry: dict[str, Any]) -> tuple[int, int]:
    """Read `(debit_cents, credit_cents)` from an entry, falling back to `*_usd`."""
    debit_c = (
        int(entry["debit_cents"])
        if "debit_cents" in entry and entry["debit_cents"] is not None
        else _to_cents(entry.get("debit_usd", 0))
    )
    credit_c = (
        int(entry["credit_cents"])
        if "credit_cents" in entry and entry["credit_cents"] is not None
        else _to_cents(entry.get("credit_usd", 0))
    )
    return debit_c, credit_c


def journal_to_qbo_csv(journal: dict[str, Any]) -> str:
    """Serialize a double-entry journal to QuickBooks Online Journal Entry CSV."""
    buf = io.StringIO()
    writer = csv.writer(buf, lineterminator="\n")
    writer.writerow(["JournalNo", "JournalDate", "AccountName", "Debits", "Credits", "Description", "Name"])

    journal_no = str(journal.get("journal_id") or "")
    journal_date = str(journal.get("date") or "")
    shop_name = str(journal.get("shop") or "")

    for entry in journal.get("entries") or []:
        debit_cents, credit_cents = _entry_cents(entry)
        debits_str = _cents_to_str(debit_cents) if debit_cents > 0 else ""
        credits_str = _cents_to_str(credit_cents) if credit_cents > 0 else ""
        memo = str(entry.get("memo") or "").strip()
        citation = str(entry.get("citation") or "").strip()
        desc = f"{memo} {citation}".strip()
        writer.writerow(
            [
                journal_no,
                journal_date,
                str(entry.get("account_name") or ""),
                debits_str,
                credits_str,
                desc,
                shop_name,
            ]
        )

    return buf.getvalue()


def journal_to_xero_csv(journal: dict[str, Any]) -> str:
    """Serialize a double-entry journal to Xero Manual Journal CSV.

    Debits are positive amounts; credits are negative amounts. Sum of `*Amount` == 0.00.
    """
    buf = io.StringIO()
    writer = csv.writer(buf, lineterminator="\n")
    writer.writerow(["*Narration", "*Date", "Description", "*AccountCode", "*TaxRate", "*Amount"])

    journal_id = str(journal.get("journal_id") or "")
    journal_date = str(journal.get("date") or "")
    shop_name = str(journal.get("shop") or "")
    narration = f"Omni-One Daily Close {journal_date} - {shop_name} ({journal_id})".strip()

    for entry in journal.get("entries") or []:
        debit_cents, credit_cents = _entry_cents(entry)
        signed_cents = debit_cents - credit_cents
        memo = str(entry.get("memo") or "").strip()
        citation = str(entry.get("citation") or "").strip()
        desc = f"{memo} {citation}".strip()
        writer.writerow(
            [
                narration,
                journal_date,
                desc,
                str(entry.get("account_code") or ""),
                "Tax Exempt (0%)",
                _cents_to_str(signed_cents),
            ]
        )

    return buf.getvalue()


def journal_to_beancount(journal: dict[str, Any]) -> str:
    """Serialize a double-entry journal into clean, valid Beancount plain-text syntax."""
    j_date = _normalize_date(str(journal.get("date") or ""))
    shop = _escape_beancount_str(str(journal.get("shop") or "our shop"))
    journal_id = _escape_beancount_str(str(journal.get("journal_id") or "JE-CLOSE"))
    currency = re.sub(r"[^A-Z0-9._-]", "", str(journal.get("currency") or "USD").strip().upper()) or "USD"
    balanced_bool = "TRUE" if bool(journal.get("balanced")) else "FALSE"

    anchor = _as_dict(journal.get("vcp_anchor"))
    evidence_root = _escape_beancount_str(str(anchor.get("evidence_root") or ""))
    close_digest = _escape_beancount_str(str(anchor.get("close_digest") or ""))
    entries = list(journal.get("entries") or [])

    lines: list[str] = [
        f"; Omni-One Verifiable Double-Entry Close Ledger ({journal_id})",
        f"; Shop: {shop} | Date: {j_date} | Currency: {currency} | Balanced: {balanced_bool}",
        "",
    ]

    # Emit Beancount `open` directives for every account referenced in this journal.
    used_accounts = sorted({str(e.get("account_name") or "") for e in entries if e.get("account_name")})
    if used_accounts:
        for acct in used_accounts:
            lines.append(f"{j_date} open {acct} {currency}")
        lines.append("")

    def _emit_txn(narration: str, tx_id: str, group_entries: list[dict[str, Any]]) -> None:
        lines.append(f'{j_date} * "{shop}" "{_escape_beancount_str(narration)}"')
        lines.append(f'  journal_id: "{tx_id}"')
        lines.append(f'  evidence_root: "{evidence_root}"')
        lines.append(f'  close_digest: "{close_digest}"')
        lines.append(f"  balanced: {balanced_bool}")
        max_acct_len = max((len(str(e.get("account_name") or "")) for e in group_entries), default=32)
        pad_width = max(34, max_acct_len + 2)
        for e in group_entries:
            acct = str(e.get("account_name") or "")
            debit_cents, credit_cents = _entry_cents(e)
            amt_str = _cents_to_str(debit_cents - credit_cents)
            memo = _clean_single_line(str(e.get("memo") or ""))
            cite = _clean_single_line(str(e.get("citation") or ""))
            comment = f"{memo} {cite}".strip()
            suffix = f"  ; {comment}" if comment else ""
            lines.append(f"  {acct:<{pad_width}} {amt_str:>12} {currency}{suffix}")
        lines.append("")

    if not entries:
        lines.append(f'{j_date} event "omni-one-close" "Zero-activity close ({journal_id})"')
        lines.append(f'  journal_id: "{journal_id}"')
        lines.append(f'  evidence_root: "{evidence_root}"')
        lines.append(f'  close_digest: "{close_digest}"')
        lines.append(f"  balanced: {balanced_bool}")
        lines.append("")
        return "\n".join(lines)

    op_entries = [e for e in entries if e.get("entry_group") != "tax_reserve"]
    tax_entries = [e for e in entries if e.get("entry_group") == "tax_reserve"]

    if op_entries:
        _emit_txn(f"Omni-One Daily Close ({journal_id})", journal_id, op_entries)
    if tax_entries:
        _emit_txn(f"Omni-One Tax Reserve Vault ({journal_id}-TAX)", f"{journal_id}-TAX", tax_entries)

    return "\n".join(lines)


def write_ledger_exports(journal: dict[str, Any], out_dir: str | Path) -> list[str]:
    """Write JSON, QuickBooks CSV, Xero CSV, and Beancount ledger exports to `out_dir`."""
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)

    files: list[tuple[str, str]] = [
        ("ledger_journal.json", json.dumps(journal, indent=2, default=str) + "\n"),
        ("qbo_journal.csv", journal_to_qbo_csv(journal)),
        ("xero_journal.csv", journal_to_xero_csv(journal)),
        ("close.beancount", journal_to_beancount(journal)),
    ]

    written: list[str] = []
    for filename, content in files:
        target = out / filename
        target.write_text(content, encoding="utf-8")
        written.append(str(target))
    return written


__all__ = [
    "CHART_OF_ACCOUNTS",
    "build_double_entry_journal",
    "journal_to_beancount",
    "journal_to_qbo_csv",
    "journal_to_xero_csv",
    "write_ledger_exports",
]
