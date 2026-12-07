"""Comprehensive unit tests for Landed-Cost Allocation & Tariff Margin Shield (`landed_cost.py`)."""
from __future__ import annotations

import ast
import copy
import random
import sys
from decimal import Decimal
from fractions import Fraction
from pathlib import Path
from typing import Any

import pytest

from omni_one.packs import landed_cost
from omni_one.packs.landed_cost import (
    DEFAULT_TARIFF_SCHEDULES,
    LANDED_COST_SCHEMA_VERSION,
    SUPPORTED_ALLOCATION_BASES,
    apportion_cents,
    compute_landed_costs,
    make_demo_landed_shipment,
    render_landed_cost_markdown,
    render_landed_cost_terminal,
)

# ---------------------------------------------------------------------------
# 1. Public API, Constants, Schedules & Stdlib-Only Contract
# ---------------------------------------------------------------------------


def test_public_api_constants_and_stdlib_only_contract() -> None:
    assert LANDED_COST_SCHEMA_VERSION == "landed-cost-1.0"
    assert SUPPORTED_ALLOCATION_BASES == ("value", "weight", "units", "volume")
    assert set(landed_cost.__all__) == {
        "LANDED_COST_SCHEMA_VERSION",
        "SUPPORTED_ALLOCATION_BASES",
        "DEFAULT_TARIFF_SCHEDULES",
        "apportion_cents",
        "compute_landed_costs",
        "make_demo_landed_shipment",
        "render_landed_cost_terminal",
        "render_landed_cost_markdown",
    }

    expected_rates = {
        "textiles": 12.0,
        "ceramics": 8.5,
        "leather_bags": 16.0,
        "electronics": 3.5,
        "prints_paper": 0.0,
        "jewelry": 5.5,
        "cosmetics": 4.0,
        "general": 6.5,
    }
    assert set(DEFAULT_TARIFF_SCHEDULES.keys()) == set(expected_rates.keys())
    for cat, expected_pct in expected_rates.items():
        sched = DEFAULT_TARIFF_SCHEDULES[cat]
        assert sched["tariff_pct"] == expected_pct
        assert isinstance(sched["hs_chapter"], str) and sched["hs_chapter"]
        assert isinstance(sched["label"], str) and sched["label"]

    # Verify landed_cost.py imports Python stdlib modules only (zero third-party deps)
    src_path = Path(landed_cost.__file__).resolve()
    tree = ast.parse(src_path.read_text(encoding="utf-8"))
    stdlib_names = set(sys.stdlib_module_names)
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                top = alias.name.split(".")[0]
                assert top in stdlib_names, f"Non-stdlib import detected: {alias.name}"
        elif isinstance(node, ast.ImportFrom) and node.module:
            top = node.module.split(".")[0]
            assert top in stdlib_names, f"Non-stdlib from-import detected: {node.module}"


# ---------------------------------------------------------------------------
# 2. Exact Hamilton Largest-Remainder Integer-Cent Apportionment
# ---------------------------------------------------------------------------


def test_apportion_cents_prime_denominators_and_tie_breaking() -> None:
    # $1.00 split 3 equal ways -> deterministic index tie-break [34, 33, 33]
    assert apportion_cents(100, [Decimal("1"), Decimal("1"), Decimal("1")]) == [34, 33, 33]

    # $100.00 split 7 equal ways -> 1428 * 7 = 9996, leftover 4 pennies to indices 0..3
    seven_way = apportion_cents(10000, [Decimal("1")] * 7)
    assert seven_way == [1429, 1429, 1429, 1429, 1428, 1428, 1428]
    assert sum(seven_way) == 10000

    # Larger remainder wins over lower index: [0, 1/3, 2/3] -> index 2 gets leftover cent
    assert apportion_cents(100, [Decimal("0"), Decimal("1"), Decimal("2")]) == [0, 33, 67]

    # Sweep tricky prime bucket counts across odd cent pools
    for prime in (3, 5, 7, 11, 13, 17, 19, 23, 29, 31):
        for total in (0, 1, 2, prime - 1, prime + 1, 100, 10000, 999999):
            alloc = apportion_cents(total, [Decimal("1")] * prime)
            assert len(alloc) == prime
            assert sum(alloc) == total
            assert max(alloc) - min(alloc) <= 1


def test_apportion_cents_100_randomized_weights_exact_quota_property() -> None:
    rng = random.Random(202607)
    for trial in range(100):
        n = rng.randint(1, 15)
        total_cents = rng.choice([0, 1, 7, 100, 999, 10000, rng.randint(1, 500_000)])
        weights = [
            Decimal(str(rng.randint(0, 100_000))) / Decimal(rng.choice([1, 10, 100, 1000]))
            for _ in range(n)
        ]
        weights_snapshot = list(weights)

        alloc = apportion_cents(total_cents, weights)
        alloc_repeat = apportion_cents(total_cents, weights)

        # Deterministic & non-mutating
        assert alloc == alloc_repeat
        assert weights == weights_snapshot
        # Exact cent conservation (residual == 0)
        assert sum(alloc) == total_cents
        assert all(c >= 0 for c in alloc)

        # Hamilton quota bound: every bucket is floor(q_i) or ceil(q_i)
        if total_cents > 0:
            frac_w = [Fraction(w) for w in weights]
            sum_w = sum(frac_w, Fraction(0))
            if sum_w == 0:
                frac_w = [Fraction(1)] * n
                sum_w = Fraction(n)
            for idx, fw in enumerate(frac_w):
                exact_q = Fraction(total_cents) * fw / sum_w
                q_floor = exact_q.numerator // exact_q.denominator
                q_ceil = q_floor if exact_q == q_floor else q_floor + 1
                assert q_floor <= alloc[idx] <= q_ceil, f"trial={trial} idx={idx}"


def test_apportion_cents_edge_cases_and_validation() -> None:
    # Empty weights + 0 cents
    assert apportion_cents(0, []) == []
    # Zero cents + positive weights
    assert apportion_cents(0, [Decimal("10"), Decimal("20")]) == [0, 0]
    # All-zero weights falls back to equal split so sum == total_cents
    assert apportion_cents(100, [Decimal("0"), Decimal("0"), Decimal("0")]) == [34, 33, 33]
    # Extreme scale ratio handled losslessly without Decimal truncation drift
    extreme = apportion_cents(100, [Decimal("1e-18"), Decimal("1e18")])
    assert extreme == [0, 100]

    # Invalid inputs raise ValueError
    with pytest.raises(ValueError):
        apportion_cents(100, [])
    with pytest.raises(ValueError):
        apportion_cents(-1, [Decimal("1")])
    with pytest.raises(ValueError):
        apportion_cents(True, [Decimal("1")])  # type: ignore[arg-type]
    with pytest.raises(ValueError):
        apportion_cents(100, [Decimal("-1"), Decimal("2")])
    with pytest.raises(ValueError):
        apportion_cents(100, [Decimal("NaN")])
    with pytest.raises(ValueError):
        apportion_cents(100, [Decimal("Infinity")])


# ---------------------------------------------------------------------------
# 3. Demo Shipment & All 4 Allocation Bases
# ---------------------------------------------------------------------------


def test_demo_shipment_unpacking_and_all_four_allocation_bases() -> None:
    demo = make_demo_landed_shipment(seed=42, shop="Studio Crafted")
    assert demo["freight_usd"] == 420.0
    assert demo["insurance_usd"] == 65.0
    assert demo["brokerage_usd"] == 145.0
    assert demo["packaging_usd"] == 110.0
    assert demo["receiving_3pl_usd"] == 90.0
    assert len(demo["items"]) == 4

    products = [it["product"] for it in demo["items"]]
    categories = [it["category"] for it in demo["items"]]
    assert products == ["Tote Bag Canvas", "Ceramic Mug", "Knitted Scarf", "Botanical Print"]
    assert categories == ["leather_bags", "ceramics", "textiles", "prints_paper"]

    # Direct unpacking into compute_landed_costs(**demo)
    base_report = compute_landed_costs(**demo)
    assert base_report == compute_landed_costs(**demo)
    assert base_report["schema_version"] == LANDED_COST_SCHEMA_VERSION
    assert base_report["deterministic"] is True
    assert base_report["free"] is True
    assert base_report["offline"] is True
    assert base_report["shop"] == "Studio Crafted"
    assert base_report["total_shared_costs_usd"] == 830.0
    assert base_report["total_shared_costs_cents"] == 83000

    # Test all 4 allocation bases on the demo shipment
    allocated_by_basis: dict[str, list[int]] = {}
    for basis in SUPPORTED_ALLOCATION_BASES:
        kwargs = {**demo, "allocation_basis": basis}
        rep = compute_landed_costs(**kwargs)

        assert rep["allocation_basis"] == basis
        assert rep["apportionment_verified"] is True
        assert rep["apportionment_residual_cents"] == 0
        assert rep["item_count"] == 4

        alloc_cents = [it["allocated_shared_cents"] for it in rep["items"]]
        assert sum(alloc_cents) == rep["total_shared_costs_cents"] == 83000
        assert rep["allocated_shared_costs_cents"] == 83000

        # Exact cent conservation across factory + shared + duty == landed
        assert (
            rep["total_factory_cents"] + rep["total_shared_costs_cents"] + rep["total_duty_cents"]
            == rep["total_landed_cents"]
        )
        for it in rep["items"]:
            assert (
                it["factory_total_cents"] + it["allocated_shared_cents"] + it["duty_cents"]
                == it["total_landed_cents"]
            )
            assert it["margin_illusion_bps"] >= 0
            assert it["true_landed_margin_pct"] <= it["naive_margin_pct"]

        allocated_by_basis[basis] = alloc_cents

    # Different physical/economic bases produce distinct shared-cost allocations
    assert len({tuple(v) for v in allocated_by_basis.values()}) == 4

    # Different seeds produce deterministic yet distinct unit counts
    demo_alt = make_demo_landed_shipment(seed=99)
    assert demo_alt == make_demo_landed_shipment(seed=99)
    assert [it["units"] for it in demo_alt["items"]] != [it["units"] for it in demo["items"]]


# ---------------------------------------------------------------------------
# 4. Exact Decimal Formula Verification & Overrides
# ---------------------------------------------------------------------------


def test_exact_decimal_landed_cost_margin_illusion_and_defend_price() -> None:
    # Single item for clean closed-form verification:
    # 10 units @ $10.00 factory = $100.00 (10000c)
    # Shared costs: $15.00 freight + $5.00 brokerage = $20.00 (2000c -> $2.00/unit)
    # Category ceramics (8.5% duty): duty = 10000 * 8.5 / 100 = 850c ($8.50 -> $0.85/unit)
    # Total landed = $128.50 (12850c) -> true_landed_unit_cost_usd = $12.85
    # Hidden markup = ($28.50 / $100.00) * 100 = 28.50%
    # Retail = $40.00, fee_rate_pct = 10.0% -> net after fees = $36.00
    # Naive margin = ($36.00 - $10.00) / $40.00 = 65.00% (6500 bps)
    # True margin  = ($36.00 - $12.85) / $40.00 = 57.875% -> ROUND_HALF_UP 5788 bps (57.88%)
    # Margin illusion = 6500 - 5788 = 712 bps
    # Target margin = 50.0%, fee = 10.0% -> defend denom = 1 - 0.10 - 0.50 = 0.40
    # Baseline defend price = $12.85 / 0.40 = $32.125 -> ROUND_HALF_UP = $32.13
    # Under +50% shock: eff tariff = 58.5%, duty = $58.50 (5850c), landed = $178.50 -> $17.85/u
    # Shock defend price = $17.85 / 0.40 = $44.625 -> ROUND_HALF_UP = $44.63
    report = compute_landed_costs(
        [
            {
                "sku": "MUG-01",
                "product": "Glazed Mug",
                "units": 10,
                "factory_unit_cost_usd": 10.00,
                "retail_price_usd": 40.00,
                "category": "ceramics",
                "citation": "[po_12.csv:3]",
            }
        ],
        freight_usd=15.00,
        brokerage_usd=5.00,
        tariff_shock_pcts=(0.0, 50.0),
        target_margin_pct=50.0,
        fee_rate_pct=10.0,
        shipment_id="SHIP-EXACT-1",
    )

    assert report["apportionment_verified"] is True
    assert report["apportionment_residual_cents"] == 0
    assert report["total_factory_usd"] == 100.00
    assert report["total_shared_costs_usd"] == 20.00
    assert report["total_duty_usd"] == 8.50
    assert report["total_landed_usd"] == 128.50
    assert report["overall_hidden_markup_pct"] == 28.5

    item = report["items"][0]
    assert item["true_landed_unit_cost_usd"] == 12.85
    assert item["hidden_cost_markup_pct"] == 28.5
    assert item["naive_margin_pct"] == 65.0
    assert item["true_landed_margin_pct"] == 57.88
    assert item["margin_illusion_bps"] == 712
    assert item["price_required_to_defend_margin_usd"] == 32.13
    assert item["below_target_margin"] is False
    assert item["underwater"] is False
    assert item["citation"] == "[po_12.csv:3]"
    assert item["landed_citation"] == "[landed:SHIP-EXACT-1:MUG-01]"

    shock_50 = report["tariff_stress_tests"][1]
    assert shock_50["tariff_shock_pct"] == 50.0
    assert shock_50["total_duty_usd"] == 58.50
    assert shock_50["incremental_duty_usd"] == 50.00
    assert shock_50["total_landed_usd"] == 178.50
    s_item = shock_50["items"][0]
    assert s_item["effective_tariff_pct"] == 58.5
    assert s_item["true_landed_unit_cost_usd"] == 17.85
    assert s_item["price_required_to_defend_margin_usd"] == 44.63
    assert s_item["price_increase_required_usd"] == 4.63
    assert s_item["below_target_margin"] is True


def test_tariff_override_including_explicit_zero_and_unknown_category() -> None:
    report = compute_landed_costs(
        [
            {
                "sku": "EXEMPT-1",
                "product": "Duty Free Scarf",
                "units": 20,
                "factory_unit_cost_usd": 10.0,
                "retail_price_usd": 35.0,
                "category": "textiles",  # 12% default, explicitly overridden to 0.0%
                "tariff_pct": 0.0,
            },
            {
                "sku": "UNK-2",
                "product": "Mystery Widget",
                "units": 10,
                "factory_unit_cost_usd": 10.0,
                "retail_price_usd": 30.0,
                "category": "nonexistent_category",  # falls back to general 6.5%
            },
        ],
        freight_usd=30.0,
    )

    exempt, unknown = report["items"]
    assert exempt["tariff_pct"] == 0.0
    assert exempt["tariff_overridden"] is True
    assert exempt["duty_cents"] == 0

    assert unknown["category"] == "general"
    assert unknown["tariff_pct"] == 6.5
    assert unknown["tariff_overridden"] is False
    assert unknown["duty_cents"] == 650


# ---------------------------------------------------------------------------
# 5. Tariff Stress Tests Monotonicity
# ---------------------------------------------------------------------------


def test_tariff_stress_tests_monotonicity() -> None:
    demo = make_demo_landed_shipment(seed=42)
    report = compute_landed_costs(**demo)
    stress = report["tariff_stress_tests"]
    assert [s["tariff_shock_pct"] for s in stress] == [0.0, 10.0, 25.0, 50.0]

    # Baseline (+0%) matches shipment baseline exactly
    s0 = stress[0]
    assert s0["total_duty_cents"] == report["total_duty_cents"]
    assert s0["incremental_duty_cents"] == 0
    assert s0["total_landed_cents"] == report["total_landed_cents"]
    assert s0["margin_drop_bps"] == 0

    # Monotonic across every ascending shock step
    for prev, curr in zip(stress, stress[1:], strict=False):
        assert curr["total_duty_cents"] > prev["total_duty_cents"]
        assert curr["total_landed_cents"] > prev["total_landed_cents"]
        assert curr["total_landed_usd"] > prev["total_landed_usd"]
        assert curr["portfolio_margin_pct"] < prev["portfolio_margin_pct"]
        assert curr["margin_drop_bps"] > prev["margin_drop_bps"]

        for p_item, c_item in zip(prev["items"], curr["items"], strict=True):
            assert c_item["effective_tariff_pct"] > p_item["effective_tariff_pct"]
            assert c_item["total_landed_cents"] > p_item["total_landed_cents"]
            assert c_item["true_landed_unit_cost_usd"] > p_item["true_landed_unit_cost_usd"]
            assert c_item["true_landed_margin_pct"] < p_item["true_landed_margin_pct"]
            assert c_item["margin_drop_bps"] > p_item["margin_drop_bps"]
            assert (
                c_item["price_required_to_defend_margin_usd"]
                > p_item["price_required_to_defend_margin_usd"]
            )

    # Explicit +50% vs +0% check per item on item-level stress array too
    for it in report["items"]:
        s_item_0 = it["tariff_stress_tests"][0]
        s_item_50 = it["tariff_stress_tests"][-1]
        assert s_item_50["total_landed_usd"] > s_item_0["total_landed_usd"]
        assert s_item_50["true_landed_margin_pct"] < s_item_0["true_landed_margin_pct"]


# ---------------------------------------------------------------------------
# 6. Cost Catalog Patch & Citations
# ---------------------------------------------------------------------------


def test_cost_catalog_patch_keys_citations_and_disambiguation() -> None:
    demo = make_demo_landed_shipment(seed=42)
    report = compute_landed_costs(**demo)
    patch = report["cost_catalog_patch"]

    assert set(patch.keys()) == {
        "tote bag canvas",
        "ceramic mug",
        "knitted scarf",
        "botanical print",
    }

    for it in report["items"]:
        entry = patch[it["sku_norm"]]
        assert entry["unit_cost"] == it["true_landed_unit_cost_usd"]
        assert entry["factory_unit_cost"] == it["factory_unit_cost_usd"]
        assert entry["shipment_id"] == report["shipment_id"]
        assert entry["citation"] == f"[landed:{report['shipment_id']}:{it['sku']}]"
        assert entry["citation"].startswith("[landed:") and entry["citation"].endswith("]")

    # Duplicate product names with distinct SKUs do not clobber each other
    dup_report = compute_landed_costs(
        [
            {
                "sku": "TB-S",
                "product": "Tote Bag",
                "units": 10,
                "factory_unit_cost_usd": 4.0,
                "retail_price_usd": 20.0,
            },
            {
                "sku": "TB-L",
                "product": "Tote Bag",
                "units": 10,
                "factory_unit_cost_usd": 6.0,
                "retail_price_usd": 30.0,
            },
        ],
        freight_usd=20.0,
        shipment_id="SHIP-DUP",
    )
    assert len(dup_report["cost_catalog_patch"]) == 2
    assert {e["citation"] for e in dup_report["cost_catalog_patch"].values()} == {
        "[landed:SHIP-DUP:TB-S]",
        "[landed:SHIP-DUP:TB-L]",
    }


# ---------------------------------------------------------------------------
# 7. Empty Items, Edge Cases & Strict Validation Errors
# ---------------------------------------------------------------------------


def test_empty_items_graceful_output_and_edge_cases() -> None:
    empty_zero = compute_landed_costs([], shipment_id="SHIP-EMPTY", shop="Empty Shop")
    assert empty_zero["schema_version"] == LANDED_COST_SCHEMA_VERSION
    assert empty_zero["item_count"] == 0
    assert empty_zero["items"] == []
    assert empty_zero["cost_catalog_patch"] == {}
    assert empty_zero["total_landed_usd"] == 0.0
    assert empty_zero["apportionment_verified"] is True
    assert empty_zero["apportionment_residual_cents"] == 0
    assert len(empty_zero["tariff_stress_tests"]) == 4
    assert "SHIP-EMPTY" in empty_zero["summary"]

    # Empty items with unallocatable shared cost reports honest residual
    empty_with_freight = compute_landed_costs([], freight_usd=50.0)
    assert empty_with_freight["apportionment_residual_cents"] == 5000
    assert empty_with_freight["apportionment_verified"] is False

    # Zero-cost promo item + impossible combined fee+target margin (denom <= 0)
    edge_rep = compute_landed_costs(
        [
            {
                "sku": "PROMO-0",
                "product": "Free Sticker Insert",
                "units": 50,
                "factory_unit_cost_usd": 0.0,
                "retail_price_usd": 0.0,
                "weight_kg": 0.0,
                "volume_cbm": 0.0,
            }
        ],
        freight_usd=25.0,
        allocation_basis="value",
        fee_rate_pct=45.0,
        target_margin_pct=60.0,
    )
    assert edge_rep["apportionment_verified"] is True
    assert edge_rep["apportionment_residual_cents"] == 0
    assert edge_rep["items"][0]["hidden_cost_markup_pct"] == 0.0
    assert edge_rep["items"][0]["price_required_to_defend_margin_usd"] is None


@pytest.mark.parametrize(
    ("items_arg", "kwargs"),
    [
        # Invalid allocation_basis
        ([{"sku": "A", "units": 5, "factory_unit_cost_usd": 4.0, "retail_price_usd": 20.0}], {"allocation_basis": "margin"}),
        ([{"sku": "A", "units": 5, "factory_unit_cost_usd": 4.0, "retail_price_usd": 20.0}], {"allocation_basis": ""}),
        # Negative / non-finite shipment costs
        ([], {"freight_usd": -1.0}),
        ([], {"insurance_usd": -0.01}),
        ([], {"brokerage_usd": float("nan")}),
        ([], {"packaging_usd": float("inf")}),
        ([], {"receiving_3pl_usd": -10.0}),
        # Bad target_margin_pct (must satisfy 0 < target < 90)
        ([], {"target_margin_pct": 0.0}),
        ([], {"target_margin_pct": -5.0}),
        ([], {"target_margin_pct": 90.0}),
        ([], {"target_margin_pct": 95.0}),
        # Bad fee_rate_pct (must satisfy 0 <= fee < 50)
        ([], {"fee_rate_pct": -0.1}),
        ([], {"fee_rate_pct": 50.0}),
        ([], {"fee_rate_pct": 75.0}),
        # Non-positive / invalid units per item
        ([{"sku": "A", "units": 0, "factory_unit_cost_usd": 4.0, "retail_price_usd": 20.0}], {}),
        ([{"sku": "A", "units": -3, "factory_unit_cost_usd": 4.0, "retail_price_usd": 20.0}], {}),
        ([{"sku": "A", "units": None, "factory_unit_cost_usd": 4.0, "retail_price_usd": 20.0}], {}),
        ([{"sku": "A", "units": True, "factory_unit_cost_usd": 4.0, "retail_price_usd": 20.0}], {}),
        # Negative item prices/costs/dimensions/tariff
        ([{"sku": "A", "units": 5, "factory_unit_cost_usd": -1.0, "retail_price_usd": 20.0}], {}),
        ([{"sku": "A", "units": 5, "factory_unit_cost_usd": 4.0, "retail_price_usd": -1.0}], {}),
        ([{"sku": "A", "units": 5, "factory_unit_cost_usd": 4.0, "retail_price_usd": 20.0, "weight_kg": -0.5}], {}),
        ([{"sku": "A", "units": 5, "factory_unit_cost_usd": 4.0, "retail_price_usd": 20.0, "volume_cbm": -0.01}], {}),
        ([{"sku": "A", "units": 5, "factory_unit_cost_usd": 4.0, "retail_price_usd": 20.0, "tariff_pct": -2.0}], {}),
    ],
)
def test_invalid_inputs_raise_value_error(items_arg: list[dict[str, Any]], kwargs: dict[str, Any]) -> None:
    with pytest.raises(ValueError):
        compute_landed_costs(items_arg, **kwargs)


# ---------------------------------------------------------------------------
# 8. Pure-Sidecar Non-Mutation & Renderers
# ---------------------------------------------------------------------------


def test_pure_sidecar_non_mutation_and_renderers() -> None:
    demo = make_demo_landed_shipment(seed=42, shop="Craft | Studio")
    items_input = demo["items"]
    shocks_input = [0.0, 10.0, 25.0, 50.0]  # mutable list

    items_before = copy.deepcopy(items_input)
    shocks_before = copy.deepcopy(shocks_input)
    schedules_before = copy.deepcopy(DEFAULT_TARIFF_SCHEDULES)

    report = compute_landed_costs(
        items_input,
        freight_usd=demo["freight_usd"],
        insurance_usd=demo["insurance_usd"],
        brokerage_usd=demo["brokerage_usd"],
        packaging_usd=demo["packaging_usd"],
        receiving_3pl_usd=demo["receiving_3pl_usd"],
        allocation_basis="value",
        tariff_shock_pcts=shocks_input,
        target_margin_pct=50.0,
        fee_rate_pct=8.5,
        shipment_id=demo["shipment_id"],
        shop=demo["shop"],
    )

    assert items_input == items_before
    assert shocks_input == shocks_before
    assert schedules_before == DEFAULT_TARIFF_SCHEDULES

    report_before = copy.deepcopy(report)
    term = render_landed_cost_terminal(report)
    md = render_landed_cost_markdown(report)
    assert report == report_before

    # Terminal renderer checks
    assert term.endswith("\n")
    assert "OMNI-ONE LANDED-COST & TARIFF MARGIN SHIELD" in term
    assert "VERIFIED (0c residual)" in term
    assert "Tote Bag Canvas" in term
    assert "Ceramic Mug" in term
    assert "Knitted Scarf" in term
    assert "Botanical Print" in term
    assert "+50.0% Tariff Shock" in term
    assert "[landed:SHIP-DEMO-042:TB001]" in term

    # Markdown renderer checks (including pipe escaping)
    assert md.endswith("\n")
    assert "## Omni-One Landed-Cost & Tariff Margin Shield: Craft \\| Studio" in md
    assert "### Per-SKU Landed Cost & Margin Illusion" in md
    assert "### Tariff Margin Shield Stress Tests" in md
    assert "#### Price Defense Plan (+50.0% Tariff Shock)" in md
    assert "### Ready-to-Import Cost Catalog Patch" in md
    assert "[landed:SHIP-DEMO-042:CM002]" in md

    # Defensive rendering on empty report & bare dict
    empty_rep = compute_landed_costs([])
    assert "No shipment items provided." in render_landed_cost_terminal(empty_rep)
    assert "_No shipment items provided._" in render_landed_cost_markdown(empty_rep)
    assert render_landed_cost_terminal({})
    assert render_landed_cost_markdown({})
