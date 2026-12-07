"""Unit tests for Balanced Double-Entry General Ledger & CPA Export Engine (accounting_ledger.py)."""
from __future__ import annotations

import copy
import csv
import io
import json
import random
import re
from decimal import Decimal
from pathlib import Path

import pytest

from omni_one.packs.accounting_ledger import (
    CHART_OF_ACCOUNTS,
    build_double_entry_journal,
    journal_to_beancount,
    journal_to_qbo_csv,
    journal_to_xero_csv,
    write_ledger_exports,
)
from omni_one.packs.seller_close import build_daily_close
from omni_one.packs.seller_os import (
    build_seller_briefing,
    ingest_seller_folder,
    make_seller_demo_folder,
)
from omni_one.packs.seller_scenarios import run_all_scenarios
from omni_one.packs.tax_cash_reserve import compute_tax_cash_reserve


def _demo_close(tmp_path: Path) -> dict:
    d = make_seller_demo_folder(tmp_path / "shop", seed=42)
    evs, _ = ingest_seller_folder(d)
    return build_daily_close(
        evs,
        build_seller_briefing(evs),
        run_all_scenarios(evs),
        date_str="2026-10-10",
        shop="Maya Craft Studio",
        source_folder=d,
    )


def test_chart_of_accounts_standard_codes():
    expected = {
        "1010": "Assets:MarketplaceClearing",
        "1020": "Assets:TaxReserveVault",
        "1200": "Assets:Inventory",
        "2100": "Liabilities:SalesTaxPayable",
        "2200": "Liabilities:EstimatedIncomeTax",
        "4000": "Income:GrossMerchandiseSales",
        "5000": "Expenses:CostOfGoodsSold",
        "5100": "Expenses:PlatformAndPaymentFees",
        "5200": "Expenses:OutboundShipping",
    }
    assert set(CHART_OF_ACCOUNTS.keys()) == set(expected.keys())
    for code, name in expected.items():
        assert CHART_OF_ACCOUNTS[code]["code"] == code
        assert CHART_OF_ACCOUNTS[code]["name"] == name
        assert CHART_OF_ACCOUNTS[code]["account_type"] in {"Asset", "Liability", "Income", "Expense"}


def test_golden_demo_close_operating_journal(tmp_path: Path):
    close = _demo_close(tmp_path)
    j = build_double_entry_journal(close)

    assert j["shop"] == "Maya Craft Studio"
    assert j["date"] == "2026-10-10"
    assert j["currency"] == "USD"
    assert j["balanced"] is True
    assert j["deterministic"] is True
    assert j["free"] is True
    assert j["offline"] is True
    assert j["tax_entries_included"] is False
    assert j["journal_id"].startswith("JE-20261010-")

    # Operating close math: GMV 274.00, Fees 16.71, Ship 24.00, Net 233.29, COGS 64.20
    # Total Debits = 23329 + 1671 + 2400 + 6420 = 33820; Total Credits = 27400 + 6420 = 33820
    assert j["total_debits_cents"] == 33820
    assert j["total_credits_cents"] == 33820
    assert j["total_debits_usd"] == 338.20
    assert j["total_credits_usd"] == 338.20
    assert len(j["entries"]) == 6

    by_code = {e["account_code"]: e for e in j["entries"]}
    assert by_code["4000"]["credit_cents"] == 27400
    assert by_code["4000"]["debit_cents"] == 0
    assert by_code["5100"]["debit_cents"] == 1671
    assert by_code["5200"]["debit_cents"] == 2400
    assert by_code["1010"]["debit_cents"] == 23329
    assert by_code["5000"]["debit_cents"] == 6420
    assert by_code["1200"]["credit_cents"] == 6420

    # VCP anchor matches close proof
    assert j["vcp_anchor"]["evidence_root"] == close["proof"]["evidence_root"]
    assert j["vcp_anchor"]["close_digest"] == close["proof"]["close_digest"]
    assert len(j["vcp_anchor"]["evidence_root"]) == 64
    assert len(j["vcp_anchor"]["close_digest"]) == 64


def test_tax_vault_entries_enabled_disabled_and_partial(tmp_path: Path):
    close = _demo_close(tmp_path)
    tax = compute_tax_cash_reserve(close, sales_tax_rate_pct=8.25, income_tax_rate_pct=25.0)
    assert tax["sales_tax_escrow_usd"] == 22.61
    assert tax["income_tax_reserve_usd"] == 42.27

    # Both sales tax and income tax included
    j_full = build_double_entry_journal(close, tax_reserve=tax, include_tax_entries=True)
    assert j_full["balanced"] is True
    assert j_full["tax_entries_included"] is True
    assert j_full["total_debits_cents"] == 33820 + 2261 + 4227
    assert j_full["total_credits_cents"] == j_full["total_debits_cents"]
    assert len(j_full["entries"]) == 10
    tax_codes = [e["account_code"] for e in j_full["entries"] if e["entry_group"] == "tax_reserve"]
    assert tax_codes == ["1020", "2100", "1020", "2200"]

    # Disabled flag suppresses tax entries cleanly
    j_no_tax = build_double_entry_journal(close, tax_reserve=tax, include_tax_entries=False)
    assert j_no_tax["tax_entries_included"] is False
    assert j_no_tax["total_debits_cents"] == 33820
    assert all(e["account_code"] not in {"1020", "2100", "2200"} for e in j_no_tax["entries"])

    # Only income tax (>0), zero sales tax -> skips 2100 cleanly
    j_inc_only = build_double_entry_journal(
        close,
        tax_reserve={"sales_tax_escrow_usd": 0.0, "income_tax_reserve_usd": 42.27},
    )
    assert j_inc_only["balanced"] is True
    assert j_inc_only["total_debits_cents"] == 33820 + 4227
    assert any(e["account_code"] == "2200" for e in j_inc_only["entries"])
    assert not any(e["account_code"] == "2100" for e in j_inc_only["entries"])

    # Only sales tax (>0), zero income tax -> skips 2200 cleanly
    j_sales_only = build_double_entry_journal(
        close,
        tax_reserve={"sales_tax_escrow_usd": 18.50, "income_tax_reserve_usd": 0.0},
    )
    assert j_sales_only["balanced"] is True
    assert j_sales_only["total_debits_cents"] == 33820 + 1850
    assert any(e["account_code"] == "2100" for e in j_sales_only["entries"])
    assert not any(e["account_code"] == "2200" for e in j_sales_only["entries"])


def test_zero_gmv_and_empty_close_balanced():
    j = build_double_entry_journal({"kpis": {"gmv": 0.0, "fees": 0.0, "shipping": 0.0, "cogs": 0.0}}, date_str="2026-10-10")
    assert j["balanced"] is True
    assert j["total_debits_cents"] == 0
    assert j["total_credits_cents"] == 0
    assert j["entries"] == []

    # Exports must still succeed cleanly
    qbo_rows = list(csv.DictReader(io.StringIO(journal_to_qbo_csv(j))))
    xero_rows = list(csv.DictReader(io.StringIO(journal_to_xero_csv(j))))
    bc = journal_to_beancount(j)
    assert qbo_rows == []
    assert xero_rows == []
    assert "evidence_root:" in bc
    assert "close_digest:" in bc
    assert "balanced: TRUE" in bc


def test_net_loss_negative_marketplace_clearing_credits_1010():
    # Fees + Shipping > GMV -> negative net payout -> 1010 is CREDITED
    close = {
        "shop": "Loss Test Shop",
        "date": "2026-10-12",
        "kpis": {"gmv": 10.00, "fees": 5.50, "shipping": 12.25, "cogs": 4.00, "true_profit": -11.75},
    }
    j = build_double_entry_journal(close)
    assert j["balanced"] is True
    assert j["total_debits_cents"] == j["total_credits_cents"] == 2175

    by_code = {e["account_code"]: e for e in j["entries"]}
    assert by_code["1010"]["debit_cents"] == 0
    assert by_code["1010"]["credit_cents"] == 775
    assert by_code["4000"]["credit_cents"] == 1000
    assert by_code["5100"]["debit_cents"] == 550
    assert by_code["5200"]["debit_cents"] == 1225
    assert by_code["5000"]["debit_cents"] == 400
    assert by_code["1200"]["credit_cents"] == 400


def test_exact_zero_net_payout_skips_clearing_line():
    close = {
        "date": "2026-10-12",
        "kpis": {"gmv": 20.00, "fees": 8.00, "shipping": 12.00, "cogs": 0.00},
    }
    j = build_double_entry_journal(close)
    assert j["balanced"] is True
    assert j["total_debits_cents"] == 2000
    assert j["total_credits_cents"] == 2000
    codes = {e["account_code"] for e in j["entries"]}
    assert codes == {"4000", "5100", "5200"}
    assert "1010" not in codes
    assert "5000" not in codes
    assert "1200" not in codes


def test_weird_penny_fractions_round_half_up_and_property_sweep():
    # Classic IEEE-754 pitfalls: 2.675, 10.005, 0.1+0.2, 3.335, 1.995
    tricky_close = {
        "date": "2026-10-12",
        "kpis": {
            "gmv": 10.005,
            "fees": 0.1 + 0.2,
            "shipping": 2.675,
            "cogs": 1.995,
        },
    }
    j = build_double_entry_journal(
        tricky_close,
        tax_reserve={"sales_tax_escrow_usd": 3.335, "income_tax_reserve_usd": "1.005"},
    )
    assert j["balanced"] is True
    assert j["total_debits_cents"] == j["total_credits_cents"]
    by_code = {e["account_code"]: e for e in j["entries"]}
    assert by_code["4000"]["credit_cents"] == 1001  # 10.005 -> 10.01 ROUND_HALF_UP
    assert by_code["5100"]["debit_cents"] == 30     # 0.1+0.2 -> 0.30
    assert by_code["5200"]["debit_cents"] == 268    # 2.675 -> 2.68 ROUND_HALF_UP
    assert by_code["5000"]["debit_cents"] == 200    # 1.995 -> 2.00 ROUND_HALF_UP
    assert by_code["1010"]["debit_cents"] == 1001 - 30 - 268

    # NaN / Inf / None safely treated as 0
    weird = build_double_entry_journal(
        {"kpis": {"gmv": float("nan"), "fees": float("inf"), "shipping": None, "cogs": "bad"}},
        date_str="2026-10-12",
    )
    assert weird["balanced"] is True
    assert weird["entries"] == []

    # Deterministic 250-case sweep across profitable, loss, fractional, and negative scenarios
    rng = random.Random(2026)
    for _ in range(250):
        close_case = {
            "date": "2026-10-15",
            "kpis": {
                "gmv": round(rng.uniform(-50.0, 15000.0), 4),
                "fees": round(rng.uniform(-10.0, 2500.0), 4),
                "shipping": round(rng.uniform(-10.0, 1500.0), 4),
                "cogs": round(rng.uniform(-25.0, 9000.0), 4),
            },
        }
        tax_case = (
            {
                "sales_tax_escrow_usd": round(rng.uniform(-5.0, 900.0), 4),
                "income_tax_reserve_usd": round(rng.uniform(-5.0, 1200.0), 4),
            }
            if rng.random() > 0.3
            else None
        )
        res = build_double_entry_journal(close_case, tax_reserve=tax_case)
        assert res["balanced"] is True
        assert res["total_debits_cents"] == res["total_credits_cents"]
        assert sum(e["debit_cents"] for e in res["entries"]) == res["total_debits_cents"]
        assert sum(e["credit_cents"] for e in res["entries"]) == res["total_credits_cents"]
        for entry in res["entries"]:
            # Never emit $0.00 lines, never both debit & credit on same line
            assert (entry["debit_cents"] > 0) ^ (entry["credit_cents"] > 0)


def test_pure_sidecar_does_not_mutate_inputs(tmp_path: Path):
    close = _demo_close(tmp_path)
    tax = compute_tax_cash_reserve(close, sales_tax_rate_pct=7.5, income_tax_rate_pct=20.0)
    close_snap = copy.deepcopy(close)
    tax_snap = copy.deepcopy(tax)

    _ = build_double_entry_journal(close, tax_reserve=tax)

    assert close == close_snap
    assert tax == tax_snap


def test_qbo_xero_and_beancount_exporters_exact_balance(tmp_path: Path):
    close = _demo_close(tmp_path)
    tax = compute_tax_cash_reserve(close, sales_tax_rate_pct=8.25, income_tax_rate_pct=25.0)
    journal = build_double_entry_journal(close, tax_reserve=tax, shop='Maya "Craft" Studio', currency="eur")

    assert journal["currency"] == "EUR"

    # 1. QBO CSV verification
    qbo_text = journal_to_qbo_csv(journal)
    qbo_reader = csv.DictReader(io.StringIO(qbo_text))
    assert qbo_reader.fieldnames == [
        "JournalNo",
        "JournalDate",
        "AccountName",
        "Debits",
        "Credits",
        "Description",
        "Name",
    ]
    qbo_rows = list(qbo_reader)
    assert len(qbo_rows) == len(journal["entries"])
    qbo_debits = Decimal("0.00")
    qbo_credits = Decimal("0.00")
    for row in qbo_rows:
        assert row["JournalNo"] == journal["journal_id"]
        assert row["JournalDate"] == "2026-10-10"
        assert row["Name"] == 'Maya "Craft" Studio'
        assert "[" in row["Description"]
        # Exactly one side populated per QBO line
        assert bool(row["Debits"]) ^ bool(row["Credits"])
        if row["Debits"]:
            qbo_debits += Decimal(row["Debits"])
        if row["Credits"]:
            qbo_credits += Decimal(row["Credits"])
    assert qbo_debits == qbo_credits == Decimal(journal["total_debits_cents"]) / Decimal(100)

    # 2. Xero CSV verification
    xero_text = journal_to_xero_csv(journal)
    xero_reader = csv.DictReader(io.StringIO(xero_text))
    assert xero_reader.fieldnames == [
        "*Narration",
        "*Date",
        "Description",
        "*AccountCode",
        "*TaxRate",
        "*Amount",
    ]
    xero_rows = list(xero_reader)
    assert len(xero_rows) == len(journal["entries"])
    xero_sum = Decimal("0.00")
    for row, entry in zip(xero_rows, journal["entries"], strict=True):
        assert row["*AccountCode"] == entry["account_code"]
        amt = Decimal(row["*Amount"])
        if entry["debit_cents"] > 0:
            assert amt > 0
        else:
            assert amt < 0
        xero_sum += amt
    assert xero_sum == Decimal("0.00")

    # 3. Beancount syntax & per-transaction balance verification
    bc_text = journal_to_beancount(journal)
    assert f'evidence_root: "{journal["vcp_anchor"]["evidence_root"]}"' in bc_text
    assert f'close_digest: "{journal["vcp_anchor"]["close_digest"]}"' in bc_text
    assert "balanced: TRUE" in bc_text
    assert 'Maya \\"Craft\\" Studio' in bc_text
    assert "2026-10-10 open Assets:MarketplaceClearing EUR" in bc_text

    # Parse transactions and verify each transaction's postings balance to 0.00 EUR
    posting_re = re.compile(r"^\s+([A-Z][A-Za-z0-9:]+)\s+(-?\d+\.\d{2})\s+([A-Z0-9._-]+)")
    txn_blocks = re.split(r"(?m)^(?=\d{4}-\d{2}-\d{2} \* )", bc_text)
    txns = [blk for blk in txn_blocks if re.match(r"^\d{4}-\d{2}-\d{2} \* ", blk)]
    assert len(txns) == 2  # Operating Close + Tax Reserve Vault
    for txn in txns:
        matches = [posting_re.match(ln) for ln in txn.splitlines()]
        postings = [m for m in matches if m is not None]
        assert len(postings) >= 2
        txn_sum = sum((Decimal(m.group(2)) for m in postings), Decimal("0.00"))
        assert txn_sum == Decimal("0.00")
        assert all(m.group(3) == "EUR" for m in postings)


def test_write_ledger_exports_creates_all_four_files(tmp_path: Path):
    close = _demo_close(tmp_path)
    tax = compute_tax_cash_reserve(close, sales_tax_rate_pct=6.0)
    journal = build_double_entry_journal(close, tax_reserve=tax)

    out_dir = tmp_path / "exports" / "ledger"
    paths = write_ledger_exports(journal, out_dir)
    assert len(paths) == 4

    names = [Path(p).name for p in paths]
    assert names == [
        "ledger_journal.json",
        "qbo_journal.csv",
        "xero_journal.csv",
        "close.beancount",
    ]
    for p in paths:
        assert Path(p).is_file()

    loaded_json = json.loads((out_dir / "ledger_journal.json").read_text(encoding="utf-8"))
    assert loaded_json == journal
    assert (out_dir / "qbo_journal.csv").read_text(encoding="utf-8") == journal_to_qbo_csv(journal)
    assert (out_dir / "xero_journal.csv").read_text(encoding="utf-8") == journal_to_xero_csv(journal)
    assert (out_dir / "close.beancount").read_text(encoding="utf-8") == journal_to_beancount(journal)


@pytest.mark.parametrize(
    ("raw_journal_entry", "expected_qbo_debit", "expected_xero_amt"),
    [
        ({"account_code": "1010", "account_name": "Assets:MarketplaceClearing", "debit_usd": 12.5, "credit_usd": 0.0, "memo": "Test", "citation": "[x]"}, "12.50", "12.50"),
        ({"account_code": "4000", "account_name": "Income:GrossMerchandiseSales", "debit_usd": 0.0, "credit_usd": 12.5, "memo": "Test", "citation": "[x]"}, "", "-12.50"),
    ],
)
def test_exporters_fallback_to_usd_when_cents_omitted(
    raw_journal_entry: dict,
    expected_qbo_debit: str,
    expected_xero_amt: str,
):
    j = {
        "journal_id": "JE-MANUAL-1",
        "shop": "Manual Shop",
        "date": "2026-10-10",
        "currency": "USD",
        "balanced": True,
        "entries": [raw_journal_entry],
        "vcp_anchor": {"evidence_root": "", "close_digest": ""},
    }
    qbo = list(csv.DictReader(io.StringIO(journal_to_qbo_csv(j))))
    xero = list(csv.DictReader(io.StringIO(journal_to_xero_csv(j))))
    assert qbo[0]["Debits"] == expected_qbo_debit
    assert xero[0]["*Amount"] == expected_xero_amt
