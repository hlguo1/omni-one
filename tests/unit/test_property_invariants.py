"""Deterministic Algebraic Property & Fuzz Invariant Suite.

Stdlib-only, seedable (`random.Random(seed)`) property-based tests verifying the
core mathematical, cryptographic, accounting, diff, and rendering invariants of
Omni-One across hundreds of randomized inputs:

1. **VCP RFC-6962 Merkle Tree Invariants** (160 randomized trees, sizes 1..64):
   - Inclusion proofs verify for every leaf against `merkle_root`.
   - Single-bit flips in any leaf payload, leaf hash, or sibling hash fail 100%.
   - Wrong leaf index / proof swapping fails 100%.
   - RFC-6962 `0x00`/`0x01` domain separation blocks second-preimage attacks.
2. **RFC-8785 JCS Canonical JSON Invariants** (220 nested payloads):
   - Deep key-order independence (`canonical_json(a) == canonical_json(shuffled)`).
   - Whole-float & signed-zero normalization (`274.0 -> 274`, `-0.0 -> 0`).
   - Round-trip idempotence (`canonical_json(json.loads(canonical_json(x))) == canonical_json(x)`).
3. **Double-Entry General Ledger Algebraic Invariants** (220 randomized closes):
   - Exact integer-cent conservation: `total_debits_cents == total_credits_cents`.
   - Covers profitable closes, net losses, zero-GMV, refund-heavy negatives,
     extreme fractional cents, and Tax Reserve Vault rates `0..50%`.
   - QuickBooks Online CSV, Xero CSV, and Beancount exports round-trip parse with
     exact `Decimal` debit/credit balance.
4. **Close Diff Profit Bridge Invariants** (160 randomized close pairs):
   - Exact variance bridge identity:
     `gmv_delta - fees_delta - shipping_delta - cogs_delta == profit_delta` (<= $0.01).
   - Self-diff (`diff_closes(c, c)`) produces all-zero KPI/ops deltas and
     `"unchanged"` SKU statuses.
   - Exact antisymmetry (`diff(A, B)` vs `diff(B, A)`).
5. **Zero-Warning Multilingual Vision Chart Rendering**:
   - Katakana, CJK, Hangul, accented, and emoji labels render valid PNG bytes
     with zero `UserWarning`s while keeping unrelated warnings strictly unmuted.
"""
from __future__ import annotations

import base64
import copy
import csv
import io
import json
import random
import re
import warnings
from decimal import Decimal
from typing import Any

import pytest

from omni_one.core.proof import (
    _EMPTY_ROOT,
    canonical_json,
    hash_leaf,
    hash_node,
    merkle_proof,
    merkle_root,
    verify_merkle_proof,
)
from omni_one.core.vision import MPL_AVAILABLE, PIL_AVAILABLE, data_to_chart_base64
from omni_one.packs.accounting_ledger import (
    build_double_entry_journal,
    journal_to_beancount,
    journal_to_qbo_csv,
    journal_to_xero_csv,
)
from omni_one.packs.close_diff import diff_closes
from omni_one.packs.tax_cash_reserve import compute_tax_cash_reserve

_HEX_CHARS = frozenset("0123456789abcdef")
_BEANCOUNT_POSTING_RE = re.compile(
    r"^\s{2}([A-Z][A-Za-z0-9:_-]+)\s+(-?\d+\.\d{2})\s+([A-Z0-9._-]+)(?:\s+;.*)?$"
)
_BEANCOUNT_TXN_HEADER_RE = re.compile(r'^\d{4}-\d{2}-\d{2}\s+\*\s+"')


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _flip_one_bit_bytes(raw: bytes, rng: random.Random) -> bytes:
    """Flip exactly one random bit in `raw` (or return a 1-byte payload if empty)."""
    if not raw:
        return b"\x01"
    buf = bytearray(raw)
    byte_idx = rng.randrange(len(buf))
    bit_mask = 1 << rng.randrange(8)
    buf[byte_idx] ^= bit_mask
    return bytes(buf)


def _flip_one_bit_hex(digest_hex: str, rng: random.Random) -> str:
    """Flip exactly one random bit in a 32-byte lowercase hex digest."""
    raw = bytes.fromhex(digest_hex)
    return _flip_one_bit_bytes(raw, rng).hex()


def _random_json_value(rng: random.Random, depth: int = 0) -> Any:
    """Synthesize a deterministic nested JSON-compatible value with edge-case floats & Unicode."""
    key_pool = [
        "gmv",
        "true_profit",
        "fees",
        "shipping",
        "cogs",
        "orders",
        "a",
        "z",
        "01",
        "10",
        "商品名",
        "café",
        "プリント",
        "🌿_tag",
    ]
    choice = rng.randrange(7) if depth >= 3 else rng.randrange(9)

    if choice == 0:
        return None
    if choice == 1:
        return rng.choice([True, False])
    if choice == 2:
        return rng.randint(-10**9, 10**9)
    if choice == 3:
        return rng.choice([0.0, -0.0, 1.0, -1.0, 274.0, float(rng.randint(-10**10, 10**10))])
    if choice == 4:
        return round(rng.uniform(-50000.0, 50000.0), rng.randint(1, 5))
    if choice == 5:
        return rng.choice(
            [
                "",
                "Maya Craft Studio",
                "手工包 ✨",
                "プリントTシャツ",
                "Bolso Café — €49.95",
                f"val-{rng.randint(0, 9999)}",
            ]
        )
    if choice == 6:
        return [round(rng.uniform(-100.0, 100.0), 2), -0.0, 274.0]
    if choice == 7:
        n_items = rng.randint(0, 4)
        return [_random_json_value(rng, depth + 1) for _ in range(n_items)]

    n_keys = rng.randint(1, 6)
    keys = rng.sample(key_pool, k=min(n_keys, len(key_pool)))
    return {k: _random_json_value(rng, depth + 1) for k in keys}


def _shuffle_dict_keys_deep(obj: Any, rng: random.Random) -> Any:
    """Return a deep copy of `obj` with all dict key insertion orders randomly permuted."""
    if isinstance(obj, dict):
        items = list(obj.items())
        rng.shuffle(items)
        return {k: _shuffle_dict_keys_deep(v, rng) for k, v in items}
    if isinstance(obj, list):
        return [_shuffle_dict_keys_deep(v, rng) for v in obj]
    return obj


def _parse_beancount_transactions(text: str) -> list[list[tuple[str, Decimal, str]]]:
    """Extract Beancount transaction blocks as lists of `(account, Decimal(amount), currency)`."""
    txns: list[list[tuple[str, Decimal, str]]] = []
    current: list[tuple[str, Decimal, str]] | None = None
    for line in text.splitlines():
        if _BEANCOUNT_TXN_HEADER_RE.match(line):
            if current is not None:
                txns.append(current)
            current = []
            continue
        if current is None:
            continue
        if not line.strip():
            txns.append(current)
            current = None
            continue
        m = _BEANCOUNT_POSTING_RE.match(line)
        if m:
            current.append((m.group(1), Decimal(m.group(2)), m.group(3)))
    if current is not None:
        txns.append(current)
    return txns


def _random_close_for_diff(rng: random.Random, idx: int, *, date_str: str) -> dict[str, Any]:
    """Generate a synthetic close bundle with consistent accounting KPIs, SKUs, and ops queues."""
    zero_mode = idx % 15 == 0
    if zero_mode:
        gmv = 0.0
        fees = 0.0
        shipping = 0.0
        cogs = 0.0
        orders = 0
        risk = 0.0
    else:
        gmv = round(rng.uniform(-500.0, 25000.0), 2) if idx % 11 == 0 else round(rng.uniform(10.0, 25000.0), 2)
        fees = round(rng.uniform(-25.0, 3500.0), 2) if idx % 13 == 0 else round(rng.uniform(0.0, 3500.0), 2)
        shipping = round(rng.uniform(0.0, 2000.0), 2)
        cogs = round(rng.uniform(0.0, 14000.0), 2)
        orders = rng.randint(0, 400)
        risk = round(rng.uniform(0.0, 1500.0), 2)

    true_profit = round(gmv - fees - shipping - cogs, 2)
    kpis: dict[str, Any] = {
        "gmv": gmv,
        "fees": fees,
        "shipping": shipping,
        "cogs": cogs,
        "orders": orders,
        "money_at_risk_usd": risk,
    }
    # Mix explicit true_profit and derived true_profit paths
    if idx % 4 != 0:
        kpis["true_profit"] = true_profit

    catalog = [
        "Tote Bag Handmade",
        "Ceramic Mug",
        "Knitted Scarf",
        "Botanical Print",
        "Linen Apron",
        "Wax Candle",
    ]
    chosen = rng.sample(catalog, k=rng.randint(0, len(catalog)))
    sku_pnl = [
        {
            "product": name,
            "gmv": round(rng.uniform(0.0, 2000.0), 2),
            "true_profit": round(rng.uniform(-300.0, 900.0), 2),
            "units_sold": rng.randint(0, 60),
        }
        for name in chosen
    ]
    reorder_sheet = [
        {
            "product": name,
            "urgency": rng.choice(["ORDER TODAY", "ORDER THIS WEEK", "OK"]),
            "on_hand": rng.randint(0, 50),
        }
        for name in chosen
    ]
    reply_queue = [{"id": f"r-{i}"} for i in range(rng.randint(0, 8))]
    money_leaks = [{"id": f"l-{i}"} for i in range(rng.randint(0, 5))]

    return {
        "date": date_str,
        "shop": "Property Diff Shop",
        "kpis": kpis,
        "sku_pnl": sku_pnl,
        "reorder_sheet": reorder_sheet,
        "reply_queue": reply_queue,
        "money_leaks": money_leaks,
    }


# ---------------------------------------------------------------------------
# 1. VCP RFC-6962 Merkle Tree Invariants (160 randomized trees, sizes 1..64)
# ---------------------------------------------------------------------------


def test_vcp_merkle_tree_160_random_trees_inclusion_and_single_bit_tamper() -> None:
    rng = random.Random(20260401)
    # Cover every size 1..64 explicitly, plus 96 additional randomized sizes -> 160 trees total.
    sizes = list(range(1, 65)) + [rng.randint(1, 64) for _ in range(96)]
    assert len(sizes) == 160

    for tree_i, n in enumerate(sizes):
        # Guaranteed unique payloads within each tree (tagged by index + random bytes).
        payloads: list[bytes] = [
            f"t{tree_i}:i{leaf_i}:".encode() + rng.randbytes(rng.randint(0, 48))
            for leaf_i in range(n)
        ]
        leaf_hashes = [hash_leaf(p) for p in payloads]
        root = merkle_root(leaf_hashes)

        assert len(root) == 64
        assert set(root) <= _HEX_CHARS

        # Precompute all inclusion proofs for index-swap checks.
        proofs = [merkle_proof(leaf_hashes, idx) for idx in range(n)]

        for idx in range(n):
            proof = proofs[idx]

            # 1) Authentic proof always verifies.
            assert verify_merkle_proof(leaf_hashes[idx], proof, root) is True

            # 2) Flipping 1 bit in the leaf payload always fails verification.
            tampered_payload = _flip_one_bit_bytes(payloads[idx], rng)
            assert verify_merkle_proof(hash_leaf(tampered_payload), proof, root) is False

            # 3) Flipping 1 bit directly in the leaf hash always fails verification.
            tampered_leaf_hex = _flip_one_bit_hex(leaf_hashes[idx], rng)
            assert verify_merkle_proof(tampered_leaf_hex, proof, root) is False

            # 4) Flipping 1 bit in ANY sibling hash in the proof always fails verification.
            for step_idx in range(len(proof)):
                tampered_proof = [dict(step) for step in proof]
                tampered_proof[step_idx]["hash"] = _flip_one_bit_hex(
                    tampered_proof[step_idx]["hash"], rng
                )
                assert verify_merkle_proof(leaf_hashes[idx], tampered_proof, root) is False

            # 5) Using any other leaf index's hash or proof fails 100% of the time.
            if n >= 2:
                other_idx = (idx + 1 + (rng.randrange(n - 1))) % n
                assert other_idx != idx
                assert verify_merkle_proof(leaf_hashes[other_idx], proof, root) is False
                assert verify_merkle_proof(leaf_hashes[idx], proofs[other_idx], root) is False


def test_vcp_merkle_domain_separation_prevents_second_preimage() -> None:
    rng = random.Random(202604011)

    # Empty root sentinel is distinct from hashing empty payload as a leaf.
    assert merkle_root([]) == _EMPTY_ROOT
    assert merkle_root([]) != hash_leaf(b"")

    for i in range(100):
        a = f"left:{i}:".encode() + rng.randbytes(rng.randint(1, 32))
        b = f"right:{i}:".encode() + rng.randbytes(rng.randint(1, 32))
        left_hex = hash_leaf(a)
        right_hex = hash_leaf(b)

        internal = hash_node(left_hex, right_hex)
        concat_64 = bytes.fromhex(left_hex) + bytes.fromhex(right_hex)

        # Direct domain-separation check: 0x00 || (L || R) != 0x01 || (L || R).
        assert hash_leaf(concat_64) != internal
        # Even prepending 0x01 to leaf payload still gets 0x00 prefix inside hash_leaf.
        assert hash_leaf(b"\x01" + concat_64) != internal
        # Single-leaf tree presenting internal-node preimage cannot forge 2-leaf root.
        assert merkle_root([hash_leaf(concat_64)]) != merkle_root([left_hex, right_hex])

        # 4-leaf subtree collapse attack: presenting two internal nodes as leaves cannot match root.
        c = f"c:{i}:".encode() + rng.randbytes(8)
        d = f"d:{i}:".encode() + rng.randbytes(8)
        h_c, h_d = hash_leaf(c), hash_leaf(d)
        root_4 = merkle_root([left_hex, right_hex, h_c, h_d])
        forged_left = hash_leaf(concat_64)
        forged_right = hash_leaf(bytes.fromhex(h_c) + bytes.fromhex(h_d))
        assert merkle_root([forged_left, forged_right]) != root_4


# ---------------------------------------------------------------------------
# 2. RFC-8785 JCS Canonical JSON Invariants (220 nested payloads)
# ---------------------------------------------------------------------------


def test_jcs_canonical_json_220_nested_payloads_key_order_and_idempotence() -> None:
    rng = random.Random(20260402)
    for _ in range(220):
        payload = _random_json_value(rng, depth=0)
        canonical = canonical_json(payload)

        # Key-order independence across multiple deep recursive permutations.
        for _ in range(3):
            shuffled = _shuffle_dict_keys_deep(payload, rng)
            assert canonical_json(shuffled) == canonical

        # Round-trip idempotence through stdlib JSON parser.
        reparsed = json.loads(canonical)
        assert canonical_json(reparsed) == canonical

        # Valid UTF-8 serialization with non-ASCII preserved (ensure_ascii=False).
        canonical.encode("utf-8")


def test_jcs_whole_float_and_signed_zero_normalization() -> None:
    assert canonical_json({"gmv": 274.0}) == '{"gmv":274}'
    assert canonical_json({"neg_zero": -0.0, "pos_zero": 0.0}) == '{"neg_zero":0,"pos_zero":0}'
    assert (
        canonical_json([1.0, -0.0, 274.0, 274.5, True, False, None])
        == "[1,0,274,274.5,true,false,null]"
    )

    rng = random.Random(202604022)
    for _ in range(200):
        whole = rng.randint(-(10**12), 10**12)
        as_float = float(whole)
        assert canonical_json({"v": as_float}) == f'{{"v":{whole}}}'
        assert canonical_json({"v": as_float}) == canonical_json({"v": whole})
        assert canonical_json(json.loads(canonical_json({"v": as_float}))) == f'{{"v":{whole}}}'


# ---------------------------------------------------------------------------
# 3. Double-Entry General Ledger Algebraic Invariants (220 randomized closes)
# ---------------------------------------------------------------------------


def test_double_entry_ledger_220_randomized_closes_and_export_roundtrips() -> None:
    rng = random.Random(20260403)
    currencies = ["USD", "EUR", "GBP", "CAD", "JPY"]

    for idx in range(220):
        regime = idx % 5
        if regime == 0:
            # Profitable close
            gmv: Any = round(rng.uniform(25.0, 50000.0), 2)
            fees: Any = round(gmv * rng.uniform(0.02, 0.18), 2)
            shipping: Any = round(gmv * rng.uniform(0.01, 0.15), 2)
            cogs: Any = round(gmv * rng.uniform(0.10, 0.45), 2)
        elif regime == 1:
            # Net loss / negative clearing payout (fees + shipping exceed GMV)
            gmv = round(rng.uniform(1.0, 500.0), 2)
            fees = round(gmv + rng.uniform(5.0, 400.0), 2)
            shipping = round(rng.uniform(10.0, 300.0), 2)
            cogs = round(rng.uniform(50.0, 900.0), 2)
        elif regime == 2:
            # Zero-GMV close (half completely zero, half zero GMV with expenses)
            gmv = 0.0
            if idx % 10 == 2:
                fees, shipping, cogs = 0.0, 0.0, 0.0
            else:
                fees = round(rng.uniform(0.0, 75.0), 2)
                shipping = round(rng.uniform(0.0, 40.0), 2)
                cogs = round(rng.uniform(0.0, 120.0), 2)
        elif regime == 3:
            # Extreme fractional cents / repeating decimals / HALF_UP boundaries
            gmv = rng.choice([0.005, 0.0049, 2.675, 19.995, 100.0 / 3.0, 12345.675, "999.995"])
            fees = rng.choice([0.005, 1.005, 7.0 / 3.0, 19.994999, "42.335"])
            shipping = rng.choice([0.004, 0.005, 5.555, 11.0 / 7.0, "8.125"])
            cogs = rng.choice([0.0, 0.005, 33.335, 250.0 / 9.0, "14.445"])
        else:
            # Refund-heavy / negative GMV / carrier credits / returned COGS
            gmv = round(rng.uniform(-4000.0, 4000.0), 2)
            fees = round(rng.uniform(-250.0, 600.0), 2)
            shipping = round(rng.uniform(-150.0, 400.0), 2)
            cogs = round(rng.uniform(-1500.0, 2000.0), 2)

        def _num(x: Any) -> float:
            return float(x)

        close = {
            "shop": f"Ledger Shop #{idx}",
            "date": f"2026-{(idx % 12) + 1:02d}-{(idx % 28) + 1:02d}",
            "kpis": {
                "gmv": gmv,
                "fees": fees,
                "shipping": shipping,
                "cogs": cogs,
                "true_profit": round(_num(gmv) - _num(fees) - _num(shipping) - _num(cogs), 2),
            },
        }

        # Tax vault sweep across 0%..50% (explicitly hitting 0% and 50% boundaries).
        if idx % 7 == 0:
            tax_reserve: dict[str, Any] | None = None
            include_tax = False
        elif idx % 7 == 1:
            tax_reserve = {
                "sales_tax_escrow_usd": rng.choice([0.0, 0.005, round(rng.uniform(0.01, 500.0), 3)]),
                "income_tax_reserve_usd": rng.choice([0.0, 0.005, round(rng.uniform(0.01, 2500.0), 3)]),
            }
            include_tax = True
        else:
            sales_rate = rng.choice([0.0, 5.0, 8.25, 12.5, round(rng.uniform(0.0, 15.0), 2)])
            income_rate = rng.choice([0.0, 15.0, 25.0, 35.0, 50.0, round(rng.uniform(0.0, 50.0), 2)])
            tax_reserve = compute_tax_cash_reserve(
                close,
                sales_tax_rate_pct=sales_rate,
                income_tax_rate_pct=income_rate,
            )
            include_tax = idx % 6 != 0

        currency = currencies[idx % len(currencies)]
        close_snapshot = copy.deepcopy(close)
        tax_snapshot = copy.deepcopy(tax_reserve)

        journal = build_double_entry_journal(
            close,
            tax_reserve=tax_reserve,
            include_tax_entries=include_tax,
            currency=currency,
        )

        # Pure-sidecar immutability check.
        assert close == close_snapshot
        assert tax_reserve == tax_snapshot

        # Core double-entry integer-cent conservation invariants.
        entries = journal["entries"]
        assert journal["balanced"] is True
        assert journal["total_debits_cents"] == journal["total_credits_cents"]
        assert journal["total_debits_cents"] >= 0
        assert journal["entry_count"] == len(entries)

        sum_debits = sum(e["debit_cents"] for e in entries)
        sum_credits = sum(e["credit_cents"] for e in entries)
        assert sum_debits == journal["total_debits_cents"]
        assert sum_credits == journal["total_credits_cents"]

        for entry in entries:
            dc, cc = entry["debit_cents"], entry["credit_cents"]
            assert dc >= 0 and cc >= 0
            assert (dc > 0) != (cc > 0), f"Entry must be strictly one-sided: {entry}"

        expected_total = Decimal(journal["total_debits_cents"]) / Decimal(100)

        # QBO CSV round-trip balance.
        qbo_rows = list(csv.DictReader(io.StringIO(journal_to_qbo_csv(journal))))
        assert len(qbo_rows) == len(entries)
        qbo_debits = sum((Decimal(r["Debits"]) for r in qbo_rows if r["Debits"]), Decimal("0.00"))
        qbo_credits = sum((Decimal(r["Credits"]) for r in qbo_rows if r["Credits"]), Decimal("0.00"))
        assert qbo_debits == qbo_credits == expected_total

        # Xero CSV round-trip balance (debits positive, credits negative -> sum == 0.00).
        xero_rows = list(csv.DictReader(io.StringIO(journal_to_xero_csv(journal))))
        assert len(xero_rows) == len(entries)
        xero_amounts = [Decimal(r["*Amount"]) for r in xero_rows]
        assert sum(xero_amounts, Decimal("0.00")) == Decimal("0.00")
        assert sum((a for a in xero_amounts if a > 0), Decimal("0.00")) == expected_total
        assert sum((-a for a in xero_amounts if a < 0), Decimal("0.00")) == expected_total

        # Beancount round-trip balance (each transaction block balances independently + globally).
        bc_text = journal_to_beancount(journal)
        if not entries:
            assert 'event "omni-one-close"' in bc_text
            assert "balanced: TRUE" in bc_text
        else:
            txns = _parse_beancount_transactions(bc_text)
            assert len(txns) >= 1
            bc_pos = Decimal("0.00")
            bc_neg = Decimal("0.00")
            posting_count = 0
            for postings in txns:
                assert len(postings) >= 2
                assert sum((amt for _, amt, _ in postings), Decimal("0.00")) == Decimal("0.00")
                for _, amt, cur in postings:
                    assert cur == currency
                    posting_count += 1
                    if amt > 0:
                        bc_pos += amt
                    else:
                        bc_neg += -amt
            assert posting_count == len(entries)
            assert bc_pos == bc_neg == expected_total


# ---------------------------------------------------------------------------
# 4. Close Diff Profit Bridge Invariants (160 randomized close pairs)
# ---------------------------------------------------------------------------


def test_close_diff_160_random_pairs_bridge_self_diff_and_antisymmetry() -> None:
    rng = random.Random(20260404)

    for idx in range(160):
        close_a = _random_close_for_diff(rng, idx * 2, date_str="2026-10-10")
        close_b = _random_close_for_diff(rng, idx * 2 + 1, date_str="2026-10-11")
        snap_a = copy.deepcopy(close_a)
        snap_b = copy.deepcopy(close_b)

        diff_ab = diff_closes(close_a, close_b)
        diff_ba = diff_closes(close_b, close_a)
        diff_aa = diff_closes(close_a, close_a)

        # Pure-sidecar immutability.
        assert close_a == snap_a
        assert close_b == snap_b

        # 1) Exact variance bridge identity within $0.01.
        b_ab = diff_ab["profit_bridge"]
        fees_delta = b_ab["fees_b_usd"] - b_ab["fees_a_usd"]
        shipping_delta = b_ab["shipping_b_usd"] - b_ab["shipping_a_usd"]
        cogs_delta = b_ab["cogs_b_usd"] - b_ab["cogs_a_usd"]
        reconstructed_profit_delta = b_ab["gmv_delta_usd"] - fees_delta - shipping_delta - cogs_delta

        assert abs(reconstructed_profit_delta - b_ab["true_profit_delta_usd"]) <= 0.01 + 1e-9
        assert abs(b_ab["bridge_residual_usd"]) <= 0.01 + 1e-9
        assert abs(b_ab["fees_impact_usd"] + fees_delta) <= 1e-9
        assert abs(b_ab["shipping_impact_usd"] + shipping_delta) <= 1e-9
        assert abs(b_ab["cogs_impact_usd"] + cogs_delta) <= 1e-9

        # 2) Self-diff identity: all KPI & operational deltas are zero, SKUs unchanged.
        b_aa = diff_aa["profit_bridge"]
        for zero_key in (
            "gmv_delta_usd",
            "fees_impact_usd",
            "shipping_impact_usd",
            "cogs_impact_usd",
            "true_profit_delta_usd",
            "bridge_residual_usd",
            "margin_delta_bps",
            "margin_delta_pct",
            "orders_delta",
            "aov_delta_usd",
            "money_at_risk_delta_usd",
        ):
            assert b_aa[zero_key] == 0, f"Self-diff {zero_key} != 0: {b_aa[zero_key]}"

        movers_aa = diff_aa["sku_movers"]
        assert movers_aa["top_gainers"] == []
        assert movers_aa["top_decliners"] == []
        assert movers_aa["added_skus"] == []
        assert movers_aa["removed_skus"] == []
        assert all(
            row["status"] == "unchanged" and row["profit_delta_usd"] == 0.0
            for row in movers_aa["all"]
        )

        ops_aa = diff_aa["operations"]
        assert ops_aa["newly_urgent_reorders"] == []
        assert ops_aa["resolved_reorders"] == []
        assert ops_aa["reply_queue_delta"] == 0
        assert ops_aa["leaks_delta"] == 0
        assert "Profit +$0.00 (+0 bps)" in diff_aa["headline"]

        # 3) Exact antisymmetry: diff(A, B) == -diff(B, A).
        b_ba = diff_ba["profit_bridge"]
        for antisym_key in (
            "true_profit_delta_usd",
            "gmv_delta_usd",
            "fees_impact_usd",
            "shipping_impact_usd",
            "cogs_impact_usd",
            "bridge_residual_usd",
            "margin_delta_bps",
            "margin_delta_pct",
            "orders_delta",
            "aov_delta_usd",
            "money_at_risk_delta_usd",
        ):
            assert b_ab[antisym_key] == -b_ba[antisym_key], (
                f"Antisymmetry violated for {antisym_key}: ab={b_ab[antisym_key]}, ba={b_ba[antisym_key]}"
            )

        ops_ab, ops_ba = diff_ab["operations"], diff_ba["operations"]
        assert ops_ab["newly_urgent_reorders"] == ops_ba["resolved_reorders"]
        assert ops_ab["resolved_reorders"] == ops_ba["newly_urgent_reorders"]
        assert ops_ab["reply_queue_delta"] == -ops_ba["reply_queue_delta"]
        assert ops_ab["leaks_delta"] == -ops_ba["leaks_delta"]

        movers_ab, movers_ba = diff_ab["sku_movers"], diff_ba["sku_movers"]
        assert movers_ab["added_skus"] == movers_ba["removed_skus"]
        assert movers_ab["removed_skus"] == movers_ba["added_skus"]


# ---------------------------------------------------------------------------
# 5. Zero-Warning Multilingual Vision Chart Rendering
# ---------------------------------------------------------------------------


@pytest.mark.skipif(not MPL_AVAILABLE, reason="matplotlib not installed")
def test_vision_chart_multilingual_cjk_katakana_emoji_zero_warnings() -> None:
    payload = {
        "labels": [
            "プリントTシャツ",
            "手工包 ✨",
            "陶瓷杯 🌿",
            "수제 가방 🎒",
            "Bolso Café",
            "Emoji 🔥✨",
        ],
        "values": [145.5, 220.0, 98.25, 175.0, 84.0, 62.75],
    }

    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        b64 = data_to_chart_base64(payload, title="売上チャート · 手工包 🌿")

    assert caught == [], f"Unexpected warnings emitted: {[str(w.message) for w in caught]}"
    assert isinstance(b64, str) and len(b64) > 100

    png_bytes = base64.b64decode(b64)
    assert png_bytes.startswith(b"\x89PNG\r\n\x1a\n")
    assert len(png_bytes) > 500

    if PIL_AVAILABLE:
        from PIL import Image

        with Image.open(io.BytesIO(png_bytes)) as img:
            assert img.format == "PNG"
            assert img.size[0] > 0 and img.size[1] > 0


@pytest.mark.skipif(not MPL_AVAILABLE, reason="matplotlib not installed")
def test_vision_chart_warning_filter_is_strictly_scoped() -> None:
    payload = {"labels": ["プリント", "手工包 🌿"], "values": [10.0, 20.0]}
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        b64 = data_to_chart_base64(payload, title="Test ✨")
        warnings.warn("sentinel unrelated warning", UserWarning, stacklevel=1)

    assert b64 is not None
    messages = [str(w.message) for w in caught]
    assert messages == ["sentinel unrelated warning"]
