"""Comprehensive unit tests for `omni_one.core.exact_math` canonical arithmetic & RFC-6962 Merkle kernel."""
from __future__ import annotations

import ast
import hashlib
import math
import subprocess
import sys
import time
from decimal import Decimal
from fractions import Fraction
from pathlib import Path
from typing import Any

import pytest

from omni_one.core import exact_math as em
from omni_one.core.exact_math import (
    EMPTY_MERKLE_ROOT,
    FOUR_PLACES,
    HUNDRED,
    LEAF_PREFIX,
    NODE_PREFIX,
    ONE,
    TWO_PLACES,
    ZERO,
    cents_to_usd,
    clean_single_line,
    fmt_pct,
    fmt_usd,
    hamilton_apportion,
    hash_leaf,
    hash_node,
    is_hex64,
    jcs_dumps,
    jcs_normalize,
    md_cell,
    merkle_inclusion_proof,
    merkle_root,
    parse_money_cents,
    parse_strict_bool,
    parse_strict_decimal,
    parse_strict_int,
    ratio_bps,
    round_decimal,
    round_half_up_fraction,
    to_cents,
    to_decimal,
    verify_merkle_inclusion_proof,
)
from omni_one.core.proof import (
    canonical_json as vcp_canonical_json,
)
from omni_one.core.proof import (
    hash_leaf as vcp_hash_leaf,
)
from omni_one.core.proof import (
    hash_node as vcp_hash_node,
)
from omni_one.core.proof import (
    merkle_proof as vcp_merkle_proof,
)
from omni_one.core.proof import (
    merkle_root as vcp_merkle_root,
)
from omni_one.core.proof import (
    verify_merkle_proof as vcp_verify_merkle_proof,
)


def _flip_hex_bit(hex_str: str, pos: int = 0) -> str:
    """Flip the lowest bit of the hex nibble at `pos` (deterministic 1-bit tamper)."""
    nibble = int(hex_str[pos], 16) ^ 1
    return hex_str[:pos] + f"{nibble:x}" + hex_str[pos + 1 :]


# ---------------------------------------------------------------------------
# 1. Pure Stdlib-Only AST Hygiene & Fast Import Smoke Checks
# ---------------------------------------------------------------------------


def test_pure_stdlib_only_imports_zero_type_ignore_and_py310_hygiene() -> None:
    src_path = Path(em.__file__).resolve()
    src_text = src_path.read_text(encoding="utf-8")

    assert "type: ignore" not in src_text
    assert "datetime.UTC" not in src_text
    assert "utcnow(" not in src_text

    tree = ast.parse(src_text)
    stdlib_names = set(sys.stdlib_module_names)
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                top = alias.name.split(".")[0]
                assert top in stdlib_names, f"Non-stdlib import: {alias.name}"
        elif isinstance(node, ast.ImportFrom) and node.module:
            top = node.module.split(".")[0]
            assert top in stdlib_names, f"Non-stdlib from-import: {node.module}"


def test_constants_and_fast_side_effect_free_import() -> None:
    assert Decimal(0) == ZERO
    assert Decimal(1) == ONE
    assert Decimal(100) == HUNDRED
    assert Decimal("0.01") == TWO_PLACES
    assert Decimal("0.0001") == FOUR_PLACES
    assert LEAF_PREFIX == b"\x00"
    assert NODE_PREFIX == b"\x01"
    assert hashlib.sha256(b"").hexdigest() == EMPTY_MERKLE_ROOT

    t0 = time.perf_counter()
    proc = subprocess.run(
        [sys.executable, "-c", "import omni_one.core.exact_math"],
        capture_output=True,
        text=True,
        check=True,
    )
    elapsed_ms = (time.perf_counter() - t0) * 1000.0
    assert proc.stdout == ""
    assert proc.stderr == ""
    assert elapsed_ms < 2000.0


# ---------------------------------------------------------------------------
# 2. Money, Decimal, Ratio & Markdown Helpers
# ---------------------------------------------------------------------------


def test_to_decimal_conversions_and_edge_cases() -> None:
    assert to_decimal(42) == Decimal(42)
    assert to_decimal(-0.0) == ZERO
    assert to_decimal(123.45) == Decimal("123.45")
    assert to_decimal(Decimal("99.95")) == Decimal("99.95")
    assert to_decimal(Fraction(1, 4)) == Decimal("0.25")
    assert to_decimal("$1,234,567.89") == Decimal("1234567.89")
    assert to_decimal("-$420.50") == Decimal("-420.50")
    assert to_decimal("+$19.99") == Decimal("19.99")
    assert to_decimal(None) == ZERO
    assert to_decimal(True) == ZERO
    assert to_decimal(False) == ZERO
    assert to_decimal(float("nan")) == ZERO
    assert to_decimal(float("inf")) == ZERO
    assert to_decimal(Decimal("NaN")) == ZERO
    assert to_decimal("   ") == ZERO
    assert to_decimal("not-a-number") == ZERO


def test_round_decimal_half_up_and_negative_zero_normalization() -> None:
    assert round_decimal(Decimal("12.345")) == Decimal("12.35")
    assert round_decimal(Decimal("12.344")) == Decimal("12.34")
    assert round_decimal(Decimal("-12.345")) == Decimal("-12.35")
    assert round_decimal(Decimal("1.23455"), FOUR_PLACES) == Decimal("1.2346")
    neg_zero = round_decimal(Decimal("-0.001"), TWO_PLACES)
    assert neg_zero == ZERO
    assert not neg_zero.is_signed()


@pytest.mark.parametrize(
    ("raw", "expected_cents"),
    [
        (0, 0),
        (0.0, 0),
        (-0.0, 0),
        (Decimal("-0.001"), 0),
        (Decimal("0.004"), 0),
        (Decimal("0.005"), 1),
        (Decimal("-0.005"), -1),
        (Decimal("12.345"), 1235),
        (Decimal("-12.345"), -1235),
        (19.995, 2000),
        ("$1,234.56", 123456),
        ("-$1,234.565", -123457),
        (Fraction(1, 8), 13),  # 0.125 -> 13c ROUND_HALF_UP
        (None, 0),
        (True, 0),
        (float("nan"), 0),
    ],
)
def test_to_cents_round_half_up_and_edge_cases(raw: Any, expected_cents: int) -> None:
    assert to_cents(raw) == expected_cents


def test_cents_to_usd_and_positive_zero() -> None:
    z = cents_to_usd(0)
    assert z == 0.0
    assert not math.copysign(1.0, z) < 0
    assert cents_to_usd(123456) == 1234.56
    assert cents_to_usd(-9905) == -99.05


@pytest.mark.parametrize(
    ("num", "den", "expected_bps"),
    [
        (25, 100, 2500),
        (1, 3, 3333),
        (2, 3, 6667),
        (1, 20_000, 1),  # exact 0.5 bps -> 1 bps ROUND_HALF_UP
        (-1, 20_000, -1),
        (Decimal("12.34"), Decimal("100.00"), 1234),
        (500, 0, 0),
        (0, 0, 0),
    ],
)
def test_ratio_bps_exact_half_up(num: Any, den: Any, expected_bps: int) -> None:
    assert ratio_bps(num, den) == expected_bps


def test_fmt_usd_fmt_pct_and_md_cell() -> None:
    assert fmt_usd(0) == "$0.00"
    assert fmt_usd(0, signed=True) == "+$0.00"
    assert fmt_usd(1234567) == "$12,345.67"
    assert fmt_usd(-1234567) == "-$12,345.67"
    assert fmt_usd(-1234567, signed=True) == "-$12,345.67"
    assert fmt_usd(1234567, signed=True) == "+$12,345.67"

    assert fmt_pct(12.345) == "12.35%"
    assert fmt_pct(-4.2, signed=True) == "-4.20%"
    assert fmt_pct(4.2, signed=True, decimals=1) == "+4.2%"
    assert fmt_pct(None) == "N/A"
    assert fmt_pct(float("nan")) == "N/A"
    assert fmt_pct(float("inf")) == "N/A"

    assert clean_single_line("  hello\r\n  world \t ") == "hello world"
    assert md_cell("A | B\nC | D") == "A \\| B C \\| D"
    assert md_cell(None) == ""
    assert md_cell(0) == "0"


def test_strict_parsers_and_round_half_up_fraction() -> None:
    assert parse_strict_bool(True, "flag") is True
    with pytest.raises(ValueError):
        parse_strict_bool(1, "flag")

    assert parse_strict_decimal("$1,250.50", "amt") == Decimal("1250.50")
    with pytest.raises(ValueError):
        parse_strict_decimal(True, "amt")
    with pytest.raises(ValueError):
        parse_strict_decimal(float("inf"), "amt")

    assert parse_strict_int("42", "n", min_value=1, max_value=100) == 42
    with pytest.raises(ValueError):
        parse_strict_int("42.5", "n")

    assert parse_money_cents(
        {"amount_usd": "$12.345"},
        usd_keys=("amount_usd",),
        cents_keys=("amount_cents",),
        context="row",
    ) == 1235
    assert round_half_up_fraction(Fraction(5, 2)) == 3
    assert round_half_up_fraction(Fraction(-5, 2)) == -3


# ---------------------------------------------------------------------------
# 3. Exact Fraction Hamilton Largest-Remainder Apportionment
# ---------------------------------------------------------------------------


def test_hamilton_apportion_positive_and_prime_weights() -> None:
    alloc = hamilton_apportion(100, [1, 1, 1])
    assert alloc == [34, 33, 33]
    assert sum(alloc) == 100

    prime_alloc = hamilton_apportion(10_000_001, [3, 7, 11, 13])
    assert sum(prime_alloc) == 10_000_001
    assert all(x >= 0 for x in prime_alloc)

    dec_alloc = hamilton_apportion(
        1_000_003,
        [Decimal("4.65"), Decimal("4.80"), Decimal("4.70")],
    )
    assert sum(dec_alloc) == 1_000_003

    frac_alloc = hamilton_apportion(
        997,
        [Fraction(1, 3), Fraction(1, 6), Fraction(1, 2)],
    )
    assert sum(frac_alloc) == 997
    assert frac_alloc == [332, 166, 499]


def test_hamilton_apportion_deterministic_tie_breaking() -> None:
    assert hamilton_apportion(1, [1, 1, 1]) == [1, 0, 0]
    assert hamilton_apportion(2, [1, 1, 1]) == [1, 1, 0]
    assert hamilton_apportion(5, [1, 1, 1, 1]) == [2, 1, 1, 1]
    assert hamilton_apportion(1, [Decimal("1.0"), Fraction(1, 1), 1]) == [1, 0, 0]


def test_hamilton_apportion_negative_totals_and_conservation() -> None:
    neg = hamilton_apportion(-100, [1, 1, 1])
    assert neg == [-34, -33, -33]
    assert sum(neg) == -100

    neg_prime = hamilton_apportion(-10_000_001, [3, 7, 11, 13])
    pos_prime = hamilton_apportion(10_000_001, [3, 7, 11, 13])
    assert neg_prime == [-x for x in pos_prime]
    assert sum(neg_prime) == -10_000_001


def test_hamilton_apportion_zero_weights_and_errors() -> None:
    assert hamilton_apportion(100, [0, 3, 0, 7]) == [0, 30, 0, 70]
    assert hamilton_apportion(7, [0, 1, 0, 1, 0]) == [0, 4, 0, 3, 0]
    assert hamilton_apportion(0, [0, 0, 0]) == [0, 0, 0]
    assert hamilton_apportion(0, [1, 2, 3]) == [0, 0, 0]
    assert hamilton_apportion(0, []) == []

    with pytest.raises(ValueError):
        hamilton_apportion(10, [0, 0])
    with pytest.raises(ValueError):
        hamilton_apportion(-10, [0, 0])
    with pytest.raises(ValueError):
        hamilton_apportion(5, [])
    with pytest.raises(ValueError):
        hamilton_apportion(5, [1, -1])
    bad_total: Any = True
    with pytest.raises(ValueError):
        hamilton_apportion(bad_total, [1, 1])
    bad_weights: Any = [True, 1]
    with pytest.raises(ValueError):
        hamilton_apportion(5, bad_weights)
    with pytest.raises(ValueError):
        hamilton_apportion(5, [Decimal("NaN"), Decimal("1")])


def test_hamilton_apportion_quota_fairness_within_one_unit() -> None:
    weights = [Fraction(3, 17), Fraction(5, 19), Fraction(7, 23), Fraction(11, 29)]
    total = 123_457
    alloc = hamilton_apportion(total, weights)
    assert sum(alloc) == total
    total_w = sum(weights)
    for got, w in zip(alloc, weights, strict=True):
        exact_q = Fraction(total) * w / total_w
        assert abs(Fraction(got) - exact_q) < 1


# ---------------------------------------------------------------------------
# 4. RFC-8785 JCS & RFC-6962 Merkle Parity + Inclusion Proof Verification
# ---------------------------------------------------------------------------


def test_jcs_normalize_and_jcs_dumps_match_vcp_proof_bit_for_bit() -> None:
    samples: list[Any] = [
        {"b": 274.0, "a": -0.0, "c": 0.0, "d": True, "e": None},
        {"nested": [1.0, 2.5, {"z": "café", "a": 100.0}], "tuple": (3.0, 4.25)},
        {"large_int_float": 1e16, "exact_int_float": 999999999999999.0},
    ]
    for sample in samples:
        assert jcs_dumps(sample) == vcp_canonical_json(sample)

    dec_sample = {"zero": Decimal("-0.00"), "whole": Decimal("250.00"), "frac": Decimal("12.34")}
    assert jcs_normalize(dec_sample) == {"zero": 0, "whole": 250, "frac": 12.34}
    assert jcs_dumps(dec_sample) == '{"frac":12.34,"whole":250,"zero":0}'


def test_hash_leaf_and_hash_node_domain_separation_and_vcp_parity() -> None:
    for payload in ['{"k":"v"}', "plain text", b"\x00\x01binary-payload"]:
        assert hash_leaf(payload) == vcp_hash_leaf(payload)
        assert is_hex64(hash_leaf(payload))

    left = hash_leaf("left")
    right = hash_leaf("right")
    assert hash_node(left, right) == vcp_hash_node(left, right)
    assert hash_node(left, right) != hash_node(right, left)
    # RFC-6962 domain separation: 0x00 || (bytes_left + bytes_right) != 0x01 || (bytes_left + bytes_right)
    concat_bytes = bytes.fromhex(left) + bytes.fromhex(right)
    assert hash_leaf(concat_bytes) != hash_node(left, right)


def test_merkle_root_empty_and_vcp_parity_across_tree_sizes() -> None:
    assert merkle_root([]) == hashlib.sha256(b"").hexdigest() == EMPTY_MERKLE_ROOT

    for n in (1, 2, 3, 5, 8, 13, 15):
        leaves = [hash_leaf(jcs_dumps({"idx": i, "val": i * 1.5})) for i in range(n)]
        assert merkle_root(leaves) == vcp_merkle_root(leaves)


@pytest.mark.parametrize("n", [1, 2, 3, 5, 8, 13, 15])
def test_merkle_inclusion_proof_exhaustive_and_1bit_tamper_rejection(n: int) -> None:
    leaves = [hash_leaf(jcs_dumps({"leaf": i, "cents": (i + 1) * 12345})) for i in range(n)]
    root = merkle_root(leaves)
    assert root == vcp_merkle_root(leaves)

    for idx in range(n):
        proof = merkle_inclusion_proof(leaves, idx)
        assert proof == vcp_merkle_proof(leaves, idx)
        assert verify_merkle_inclusion_proof(leaves[idx], proof, root) is True
        assert vcp_verify_merkle_proof(leaves[idx], proof, root) is True

        # 1-bit tamper on leaf hash
        assert verify_merkle_inclusion_proof(_flip_hex_bit(leaves[idx], 0), proof, root) is False
        assert verify_merkle_inclusion_proof(_flip_hex_bit(leaves[idx], 63), proof, root) is False

        # 1-bit tamper on root
        assert verify_merkle_inclusion_proof(leaves[idx], proof, _flip_hex_bit(root, 17)) is False

        # 1-bit tamper & side flip on every sibling step in proof
        cur = leaves[idx]
        for step_idx in range(len(proof)):
            bad_hash_proof = [dict(s) for s in proof]
            bad_hash_proof[step_idx]["hash"] = _flip_hex_bit(proof[step_idx]["hash"], 5)
            assert verify_merkle_inclusion_proof(leaves[idx], bad_hash_proof, root) is False

            step = proof[step_idx]
            if step["hash"] != cur:
                bad_side_proof = [dict(s) for s in proof]
                bad_side_proof[step_idx]["side"] = "left" if step["side"] == "right" else "right"
                assert verify_merkle_inclusion_proof(leaves[idx], bad_side_proof, root) is False
            cur = hash_node(cur, step["hash"]) if step["side"] == "right" else hash_node(step["hash"], cur)

        if proof:
            assert verify_merkle_inclusion_proof(leaves[idx], proof[:-1], root) is False
            assert verify_merkle_inclusion_proof(leaves[idx], [*proof, proof[-1]], root) is False


def test_merkle_inclusion_proof_invalid_inputs() -> None:
    leaves = [hash_leaf("a"), hash_leaf("b")]
    root = merkle_root(leaves)

    with pytest.raises(IndexError):
        merkle_inclusion_proof([], 0)
    with pytest.raises(IndexError):
        merkle_inclusion_proof(leaves, -1)
    with pytest.raises(IndexError):
        merkle_inclusion_proof(leaves, 2)

    valid_proof = merkle_inclusion_proof(leaves, 0)
    assert verify_merkle_inclusion_proof("not-hex", valid_proof, root) is False
    assert verify_merkle_inclusion_proof(leaves[0].upper(), valid_proof, root) is False
    assert verify_merkle_inclusion_proof(leaves[0], valid_proof, "short") is False
    assert verify_merkle_inclusion_proof(leaves[0], "bad-proof", root) is False  # type: ignore[arg-type]
    assert verify_merkle_inclusion_proof(leaves[0], [{"side": "up", "hash": leaves[1]}], root) is False
    assert verify_merkle_inclusion_proof(leaves[0], [{"side": "right", "hash": "bad"}], root) is False


# ---------------------------------------------------------------------------
# 5. All 6 Flagship Packs Golden Merkle Root Parity
# ---------------------------------------------------------------------------


def test_all_six_flagship_packs_emit_exact_golden_merkle_roots() -> None:
    from omni_one.packs.board_pack import generate_board_pack
    from omni_one.packs.inventory_costing import audit_inventory_costing
    from omni_one.packs.lease_accounting import audit_leases
    from omni_one.packs.tax_provision import compute_tax_provision
    from omni_one.packs.treasury_sweep import optimize_treasury_sweep
    from omni_one.packs.valuation_engine import run_valuation

    assert (
        optimize_treasury_sweep(demo=True)["treasury_merkle_root"]
        == "6b4cfa0b616804d8f7b6a6939fe8fcc16939569dabb02df7e829cca4541298ad"
    )
    assert (
        audit_inventory_costing(demo=True)["invcost_merkle_root"]
        == "04bed628198616c979236c6ace8c77a799fd9f4cdecb83c17d41e8798d8d1179"
    )
    assert (
        compute_tax_provision(demo=True)["taxprov_merkle_root"]
        == "81fb19a92aa68e3595a91b8afb4871ebf722e773c6ae2309c2e4efa1164935f7"
    )
    assert (
        generate_board_pack(demo=True)["board_pack_merkle_root"]
        == "cb9b0106d58c57649b55912dc191fbca6ec2ceb69522327e0f4688900ca704eb"
    )
    assert (
        audit_leases(demo=True)["lease842_merkle_root"]
        == "024b1da38e8b88ff7ef756e5ef6b133ba6023df2801f7e8041e7bacff5f77707"
    )
    assert (
        run_valuation(demo=True)["valuation_merkle_root"]
        == "50241a2b768467154e9667af693b409d606e4ea61ede70ff3a7c5e2954b3f514"
    )
