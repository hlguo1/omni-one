"""Full-Platform Deterministic Algebraic Property & Fuzz Invariant Suite (v2.8–v3.2).

Stdlib-only, seedable (`random.Random(seed)`) property-based fuzz suite proving
884 deterministic randomized algebraic, cryptographic, working-capital, recurring-revenue,
multi-state tax compliance, multi-processor payout reconciliation, and chargeback-defense
invariants across ALL Omni-One v2.8–v3.2 engines in < 8s (pushing Omni-One's combined
platform mathematical proof suite past 2,464+ trials):

1. **Landed-Cost Apportionment & Tariff Monotonicity** (100 trials):
   - Exact rational Hamilton Largest-Remainder cent conservation (`0`-cent residual across
     1–12 SKUs, FOB prices, weights, volumes, freight, insurance, brokerage, packaging,
     3PL receiving, and HTS duty rates under all `SUPPORTED_ALLOCATION_BASES`:
     `value`, `weight`, `units`, `volume`).
   - Duty-rate monotonicity: strictly increasing one SKU's HTS duty rate monotonically
     increases or preserves its total landed cost, preserves every other SKU's landed cost,
     and never decreases total shipment duty.
   - Strict non-mutation of input items & shock schedules.
2. **Dead-Stock Trapped Capital Conservation & Markdown Ladder** (100 trials):
   - Exact trapped capital conservation across all 5 aging buckets (`DEAD_STOCK`,
     `SLOW_MOVER`, `OVERSTOCK`, `HEALTHY`, `FAST_MOVER`):
     `dead_and_slow_capital_cents + overstock_capital_cents + healthy_and_fast_capital_cents
     == total_trapped_capital_cents` (`capital_conservation_verified is True`).
   - Liquidation recovery bounds (`0 <= recoverable <= retail_value`), cash-positive
     clearance floor soundness, and markdown ladder monotonicity (higher discount pct
     monotonically lowers or preserves clearance price and net unit proceeds).
   - Strict non-mutation of inputs.
3. **Ad-Spend ROAS/POAS Zero-Sum Budget Reallocation & Reciprocal Bounds** (100 trials):
   - Exact zero-sum Hamilton budget reallocation conservation (`budget_conservation_verified is True`,
     `sum(after_spend_cents) == sum(before_spend_cents)` whenever profitable recipients exist,
     and `sum(after_spend_cents) + cash_retained_cents == sum(before_spend_cents)` across all
     2–10 campaign portfolios with contribution margins `15%–85%`).
   - Exact `break_even_roas` reciprocal relationship with contribution margin
     (`break_even_roas * margin_ratio ≈ 1.0`) and contribution-margin monotonicity
     (higher contribution margin strictly lowers or preserves break-even ROAS & target ROAS).
   - Strict non-mutation of inputs.
4. **Autonomous CFO Orchestrator Parametric & 10-Engine RFC-6962 Tamper Matrix** (64 trials):
   - 30 parametric trials across randomized `opening_cash_usd` (`0..50000`) &
     `income_tax_rate_pct` (`0..50`) covering both golden demo mode and randomized custom
     closes: `verify_cfo_brief(brief)["verified"] is True` (8/8 checks),
     `impact_conservation_verified is True`, `sum(pillars.values()) == cfo_health_score`,
     `0 <= cfo_health_score <= 100`, `sum(a["impact_30d_cents"]) == total_30d_impact_cents`.
   - 34 cryptographic tamper sensitivity trials spanning ALL 10 engines: single-byte mutation
     in ANY engine summary dict (10), single-hex-nibble flip in ANY leaf hash (10),
     attacker-forged summary+digest+leaf against frozen `cfo_brief_merkle_root` (10),
     plus Merkle root, action-cent conservation, total-impact conservation, and health-pillar
     tampers (4) — ALL rejected 100% by `verify_cfo_brief()` with non-empty `failed_checks`.
5. **Subscription MRR/ARR Waterfall & Retention Invariants** (130 trials):
   - Across randomized 1–25 subscriber ledgers spanning all 8 `SUBSCRIPTION_STATUSES`
     (`ACTIVE`, `NEW`, `EXPANDED`, `REACTIVATED`, `CONTRACTED`, `CHURNED`, `DUNNING`, `PAUSED`):
     - Exact integer-cent MRR waterfall conservation
       (`starting + new + expansion + reactivation - contraction - churned == ending`,
       `mrr_conservation_verified is True`).
     - Exact `arr_cents == ending_mrr_cents * 12`.
     - Exact retention bounds (`0.0 <= grr_pct <= 100.0`, and `grr_pct <= nrr_pct` whenever
       `starting_mrr_cents > 0`).
     - Finite `quick_ratio` (never `NaN`/`Inf`) and strict non-mutation.
6. **US 50-State (+ DC) Economic Nexus Conservation, Monotonicity & Rules** (130 trials):
   - 100 randomized multi-state + international unmapped order sets spanning all 51 US
     jurisdictions:
     - Exact cross-state + unmapped gross/taxable sales & order conservation
       (`sales_conservation_verified is True`, `sales_residual_cents == 0`).
     - Registration monotonicity: adding any `TRIGGERED` state to `registered_states` drops
       its exposure to `0` and strictly reduces (or preserves if 0 taxable)
       `total_estimated_exposure_cents`.
   - 30 randomized NOMAD invariance & New York `SALES_AND_TXNS` conjunction trials:
     - NOMAD invariance: `$1M–$10M` sales into `AK`, `DE`, `MT`, `NH`, `OR` ALWAYS yield
       `EXEMPT_NO_SALES_TAX` and `0` cents exposure.
     - New York `SALES_AND_TXNS` conjunction: `$600k` / `99` orders and `$400k` / `500` orders
       stay non-triggered, while `$500k` / `100` orders triggers `TRIGGERED`.
   - Strict non-mutation of inputs.
7. **Multi-Processor Payout Reconciliation & CPA Clearing Journal Tie-Out** (130 trials):
   - Across randomized 1–12 multi-processor settlement batches spanning all 7
     `SUPPORTED_PROCESSORS` with matched, short-paid, over-paid, missing/in-transit, and
     orphaned bank deposits (both dict-wrapper and two-arg call conventions, including
     Pass-2 processor+amount matching without explicit `payout_id`):
     - All 4 exact penny conservation identities (`reconciliation_conservation_verified is True`,
       `0c` drift).
     - Exact balanced CPA clearing-account double-entry journal
       (`clearing_journal_balanced is True`, `debits_cents == credits_cents`, `imbalance_cents == 0`).
     - Exact per-processor `by_processor` rollup conservation across all monetary & count totals.
     - Strict `copy.deepcopy` non-mutation of input `batches` and `bank_deposits`.
8. **Visa VAMP / Mastercard ECP Chargeback Shield, Loss Conservation & Zero-PII Proof** (130 trials):
   - Across randomized order/return/chargeback event streams (10–600 orders, 0–25 returns,
     0–12 chargebacks across all `REASON_CODES` & `DISPUTE_STATUSES`, randomized
     `dispute_fee_usd` in `[0, 35]`) with injected synthetic PII emails and names:
     - Exact integer-cent combined-loss conservation (`loss_conservation_verified is True`,
       `return_amount_cents + chargeback_principal_cents + chargeback_fee_cents == total_combined_loss_cents`).
     - Zero-PII-Leak cryptographic invariant (`pii_redacted is True`, zero synthetic PII leakage
       in `json.dumps(report)` across 130/130 trials plus sampled terminal & Markdown renders).
     - Visa VAMP / Mastercard ECP monotonicity under +1 OPEN chargeback injection (`dispute_rate_bps`
       monotonically non-decreasing; `disputes_until_visa_breach` and
       `disputes_until_mastercard_breach` monotonically non-increasing and `>= 0`).
     - Strict `copy.deepcopy` non-mutation of input `events`.
"""
from __future__ import annotations

import copy
import json
import math
import random
from decimal import ROUND_HALF_UP, Decimal
from typing import Any

from omni_one.core.proof import (
    build_close_proof,
    canonical_json,
    hash_leaf,
    sha256_text,
)
from omni_one.packs.ad_roas import (
    AD_VERDICTS,
    SUPPORTED_AD_CHANNELS,
    analyze_ad_roas,
)
from omni_one.packs.cfo_orchestrator import (
    build_cfo_brief,
    verify_cfo_brief,
)
from omni_one.packs.chargeback_shield import (
    DISPUTE_STATUSES,
    MASTERCARD_ECP_STATUSES,
    OVERALL_STATUSES,
    REASON_CODES,
    VISA_VAMP_STATUSES,
    audit_chargeback_shield,
    render_chargeback_markdown,
    render_chargeback_terminal,
)
from omni_one.packs.dead_stock import (
    STOCK_CLASSIFICATIONS,
    analyze_dead_stock,
)
from omni_one.packs.landed_cost import (
    DEFAULT_TARIFF_SCHEDULES,
    SUPPORTED_ALLOCATION_BASES,
    compute_landed_costs,
)
from omni_one.packs.nexus_monitor import (
    STATE_NEXUS_THRESHOLDS,
    audit_economic_nexus,
)
from omni_one.packs.payout_reconciler import (
    BATCH_STATUSES,
    CLEARING_CHART_OF_ACCOUNTS,
    RECONCILIATION_STATUSES,
    SUPPORTED_PROCESSORS,
    reconcile_payouts,
)
from omni_one.packs.subscription_metrics import (
    HEALTH_STATUSES,
    SUBSCRIPTION_STATUSES,
    analyze_subscriptions,
)

_HEX_CHARS = frozenset("0123456789abcdef")
_CENT = Decimal("0.01")
_HUNDRED = Decimal(100)
_TARIFF_CATEGORIES: tuple[str, ...] = tuple(DEFAULT_TARIFF_SCHEDULES.keys())
_ALL_US_STATES: tuple[str, ...] = tuple(sorted(STATE_NEXUS_THRESHOLDS.keys()))
_NOMAD_STATES: tuple[str, ...] = ("AK", "DE", "MT", "NH", "OR")
_TAXABLE_US_STATES: tuple[str, ...] = tuple(
    code for code in _ALL_US_STATES if code not in _NOMAD_STATES
)
_UNMAPPED_CODES: tuple[str | None, ...] = (
    "CA-ON",
    "GB",
    "JP",
    "FR",
    "AU",
    "INTL",
    "ZZ",
    "",
    None,
)
_EXPECTED_CFO_ENGINES: tuple[str, ...] = (
    "accounting_ledger",
    "cash_runway",
    "cohort_ltv",
    "daily_close",
    "dead_stock",
    "fee_auditor",
    "landed_cost",
    "margin_sentinel",
    "pricing_optimizer",
    "tax_cash_reserve",
)
_SUB_PLANS: tuple[str, ...] = (
    "Starter Box ($29/mo)",
    "Roaster Reserve ($59/mo)",
    "Studio Wholesale ($149/mo)",
    "Enterprise Club ($299/mo)",
)
_CHARGEBACK_SKUS: tuple[str, ...] = (
    "SKU-LINEN-THROW",
    "SKU-CERAMIC-LAMP",
    "SKU-ESPRESSO-SUB",
    "SKU-TRAVEL-TOTE",
    "SKU-GLASS-CARAFE",
    "SKU-WOOL-BLANKET",
)
_VISA_STATUS_RANK: dict[str, int] = {
    "NO_DATA": -1,
    "COMPLIANT": 0,
    "EARLY_WARNING": 1,
    "BREACH": 2,
    "EXCESSIVE": 3,
}
_MC_STATUS_RANK: dict[str, int] = {
    "NO_DATA": -1,
    "COMPLIANT": 0,
    "BREACH": 1,
    "EXCESSIVE": 2,
}


# ---------------------------------------------------------------------------
# Shared Helpers
# ---------------------------------------------------------------------------


def _cents_to_usd(cents: int) -> float:
    return float(Decimal(cents) / _HUNDRED)


def _flip_hex_nibble(hex_str: str) -> str:
    """Return a same-length valid 64-hex string differing in exactly one nibble."""
    assert len(hex_str) == 64
    replacement = "0" if hex_str[0] != "0" else "1"
    return replacement + hex_str[1:]


def _tamper_single_char(text: str) -> str:
    """Mutate exactly one character/byte of a non-empty string while preserving length."""
    if not text:
        return "X"
    replacement = "X" if text[0] != "X" else "Y"
    return replacement + text[1:]


# ---------------------------------------------------------------------------
# 1. Landed-Cost Apportionment & Duty-Rate Monotonicity (100 trials)
# ---------------------------------------------------------------------------


def test_landed_cost_apportionment_and_duty_monotonicity_100_trials() -> None:
    rng = random.Random(20260901)
    assert len(SUPPORTED_ALLOCATION_BASES) == 4
    seen_bases: set[str] = set()
    strict_duty_increases = 0

    for trial in range(100):
        basis = SUPPORTED_ALLOCATION_BASES[trial % len(SUPPORTED_ALLOCATION_BASES)]
        seen_bases.add(basis)

        n_skus = 1 if trial == 0 else rng.randint(1, 12)
        zero_shared_edge = trial == 1
        zero_weight_fallback_edge = trial == 5 and basis == "weight"

        if zero_shared_edge:
            freight_c = insurance_c = brokerage_c = packaging_c = receiving_c = 0
        else:
            # Mix prime/odd cents and realistic ocean/air shipment fee pools.
            freight_c = rng.choice([0, 1, 7, 10001, rng.randint(2500, 1_200_000)])
            insurance_c = rng.choice([0, 3, 99, rng.randint(500, 150_000)])
            brokerage_c = rng.choice([0, 13, 14500, rng.randint(1000, 250_000)])
            packaging_c = rng.choice([0, 5, 11000, rng.randint(500, 180_000)])
            receiving_c = rng.choice([0, 11, 9000, rng.randint(500, 120_000)])

        expected_shared_c = freight_c + insurance_c + brokerage_c + packaging_c + receiving_c

        items: list[dict[str, Any]] = []
        for s_idx in range(n_skus):
            units = rng.randint(1, 600)
            factory_unit_c = rng.randint(100, 12_500)  # $1.00 .. $125.00
            retail_unit_c = rng.randint(factory_unit_c + 100, factory_unit_c * 4 + 500)
            weight_kg = 0.0 if zero_weight_fallback_edge else round(rng.uniform(0.05, 18.0), 3)
            volume_cbm = round(rng.uniform(0.0005, 0.25), 4)
            cat = rng.choice(_TARIFF_CATEGORIES)

            row: dict[str, Any] = {
                "sku": f"LC-{trial:03d}-{s_idx:02d}",
                "product": f"Import SKU {trial}-{s_idx}",
                "category": cat,
                "units": units,
                "factory_unit_cost_usd": _cents_to_usd(factory_unit_c),
                "retail_price_usd": _cents_to_usd(retail_unit_c),
                "weight_kg": weight_kg,
                "volume_cbm": volume_cbm,
                "citation": f"[invoice_{trial}.csv:{s_idx + 2}]",
            }
            if (trial + s_idx) % 2 == 0:
                row["tariff_pct"] = round(rng.uniform(0.0, 35.0), 2)
            items.append(row)

        shocks = [0.0, 10.0, 25.0, 50.0]
        target_margin = round(rng.uniform(25.0, 65.0), 1)
        fee_rate = round(rng.uniform(0.0, 20.0), 1)

        items_snap = copy.deepcopy(items)
        shocks_snap = copy.deepcopy(shocks)

        report = compute_landed_costs(
            items,
            freight_usd=_cents_to_usd(freight_c),
            insurance_usd=_cents_to_usd(insurance_c),
            brokerage_usd=_cents_to_usd(brokerage_c),
            packaging_usd=_cents_to_usd(packaging_c),
            receiving_3pl_usd=_cents_to_usd(receiving_c),
            allocation_basis=basis,
            tariff_shock_pcts=shocks,
            target_margin_pct=target_margin,
            fee_rate_pct=fee_rate,
            shipment_id=f"SHIP-{trial:03d}",
            shop=f"Import Shop #{trial}",
        )

        # 1) Strict non-mutation of inputs.
        assert items == items_snap
        assert shocks == shocks_snap

        # 2) Exact Hamilton Largest-Remainder 0-cent residual & shipment-wide conservation.
        assert report["apportionment_verified"] is True
        assert report["apportionment_residual_cents"] == 0
        assert report["item_count"] == n_skus
        assert report["total_shared_costs_cents"] == expected_shared_c
        assert report["allocated_shared_costs_cents"] == expected_shared_c

        out_items = report["items"]
        assert len(out_items) == n_skus
        assert sum(int(it["allocated_shared_cents"]) for it in out_items) == expected_shared_c
        assert sum(int(it["factory_total_cents"]) for it in out_items) == report["total_factory_cents"]
        assert sum(int(it["duty_cents"]) for it in out_items) == report["total_duty_cents"]
        assert sum(int(it["total_landed_cents"]) for it in out_items) == report["total_landed_cents"]
        assert (
            report["total_factory_cents"] + report["total_shared_costs_cents"] + report["total_duty_cents"]
            == report["total_landed_cents"]
        )

        for it in out_items:
            assert it["allocated_shared_cents"] >= 0
            assert it["duty_cents"] >= 0
            assert it["hidden_cost_cents"] == it["allocated_shared_cents"] + it["duty_cents"]
            assert (
                it["total_landed_cents"]
                == it["factory_total_cents"] + it["allocated_shared_cents"] + it["duty_cents"]
            )

        # Tariff stress ladder preserves baseline at +0% and grows monotonically with shock %.
        stress_rows = report["tariff_stress_tests"]
        assert len(stress_rows) == len(shocks)
        assert stress_rows[0]["tariff_shock_pct"] == 0.0
        assert stress_rows[0]["incremental_duty_cents"] == 0
        assert stress_rows[0]["total_landed_cents"] == report["total_landed_cents"]
        for prev_st, next_st in zip(stress_rows, stress_rows[1:], strict=False):
            assert next_st["total_duty_cents"] >= prev_st["total_duty_cents"]
            assert next_st["total_landed_cents"] >= prev_st["total_landed_cents"]

        # 3) Duty-rate monotonicity: strictly increasing 1 SKU's HTS duty rate monotonically
        #    increases or preserves its landed cost, never decreases total duty, and leaves
        #    every other SKU's landed cost invariant.
        target_idx = rng.randrange(n_skus)
        bumped_items = copy.deepcopy(items)
        base_tariff_pct = float(out_items[target_idx]["tariff_pct"])
        delta_pct = round(rng.uniform(1.0, 30.0), 2)
        bumped_items[target_idx]["tariff_pct"] = round(base_tariff_pct + delta_pct, 2)
        bumped_snap = copy.deepcopy(bumped_items)

        bumped_report = compute_landed_costs(
            bumped_items,
            freight_usd=_cents_to_usd(freight_c),
            insurance_usd=_cents_to_usd(insurance_c),
            brokerage_usd=_cents_to_usd(brokerage_c),
            packaging_usd=_cents_to_usd(packaging_c),
            receiving_3pl_usd=_cents_to_usd(receiving_c),
            allocation_basis=basis,
            tariff_shock_pcts=shocks,
            target_margin_pct=target_margin,
            fee_rate_pct=fee_rate,
            shipment_id=f"SHIP-{trial:03d}",
            shop=f"Import Shop #{trial}",
        )
        assert bumped_items == bumped_snap
        assert bumped_report["apportionment_verified"] is True
        assert bumped_report["apportionment_residual_cents"] == 0

        base_target = out_items[target_idx]
        bumped_target = bumped_report["items"][target_idx]
        assert bumped_target["duty_cents"] >= base_target["duty_cents"]
        assert bumped_target["total_landed_cents"] >= base_target["total_landed_cents"]
        assert bumped_target["true_landed_unit_cost_usd"] >= base_target["true_landed_unit_cost_usd"]
        assert bumped_report["total_duty_cents"] >= report["total_duty_cents"]
        assert bumped_report["total_landed_cents"] >= report["total_landed_cents"]

        duty_delta_cents = bumped_target["duty_cents"] - base_target["duty_cents"]
        assert bumped_report["total_duty_cents"] - report["total_duty_cents"] == duty_delta_cents
        assert bumped_report["total_landed_cents"] - report["total_landed_cents"] == duty_delta_cents
        if bumped_target["total_landed_cents"] > base_target["total_landed_cents"]:
            strict_duty_increases += 1

        for other_idx in range(n_skus):
            if other_idx == target_idx:
                continue
            assert bumped_report["items"][other_idx]["allocated_shared_cents"] == (
                out_items[other_idx]["allocated_shared_cents"]
            )
            assert bumped_report["items"][other_idx]["duty_cents"] == out_items[other_idx]["duty_cents"]
            assert bumped_report["items"][other_idx]["total_landed_cents"] == (
                out_items[other_idx]["total_landed_cents"]
            )

    assert seen_bases == set(SUPPORTED_ALLOCATION_BASES)
    assert strict_duty_increases == 100


# ---------------------------------------------------------------------------
# 2. Dead-Stock Capital Conservation & Markdown Ladder (100 trials)
# ---------------------------------------------------------------------------


def test_dead_stock_capital_conservation_and_ladder_100_trials() -> None:
    rng = random.Random(20260902)
    seen_classifications: set[str] = set()
    cash_positive_tiers_checked = 0
    non_cash_positive_tiers_checked = 0

    for trial in range(100):
        # Trial 0 tests empty input; remaining 99 trials span 2..14 SKUs across all 5 buckets.
        n_skus = 0 if trial == 0 else rng.randint(2, 14)
        rows: list[dict[str, Any]] = []

        for s_idx in range(n_skus):
            # Systematically cover every aging bucket across each trial.
            bucket_mode = (trial + s_idx) % 6
            if bucket_mode == 0:
                # DEAD_STOCK via zero velocity
                on_hand = rng.randint(20, 400)
                daily_vel = 0.0
            elif bucket_mode == 1:
                # DEAD_STOCK via DoS > 365
                on_hand = rng.randint(150, 600)
                daily_vel = round(rng.uniform(0.05, on_hand / 420.0), 3)
            elif bucket_mode == 2:
                # SLOW_MOVER (180 < DoS <= 365)
                on_hand = rng.randint(100, 400)
                dos_target = rng.uniform(195.0, 345.0)
                daily_vel = round(on_hand / dos_target, 3)
            elif bucket_mode == 3:
                # OVERSTOCK (90 < DoS <= 180)
                on_hand = rng.randint(80, 350)
                dos_target = rng.uniform(100.0, 170.0)
                daily_vel = round(on_hand / dos_target, 3)
            elif bucket_mode == 4:
                # HEALTHY (30 <= DoS <= 90)
                on_hand = rng.randint(40, 250)
                dos_target = rng.uniform(35.0, 85.0)
                daily_vel = round(on_hand / dos_target, 3)
            else:
                # FAST_MOVER (DoS < 30 or on_hand == 0)
                if (trial + s_idx) % 12 == 5:
                    on_hand = 0
                    daily_vel = round(rng.uniform(0.5, 4.0), 2)
                else:
                    on_hand = rng.randint(5, 80)
                    dos_target = rng.uniform(4.0, 25.0)
                    daily_vel = round(on_hand / dos_target, 3)

            unit_cogs_c = rng.randint(150, 6500)  # $1.50 .. $65.00
            # Occasionally generate low-price items to exercise cash-negative deep discounts.
            if (trial + s_idx) % 7 == 0:
                retail_c = rng.randint(400, 1500)
            else:
                retail_c = rng.randint(unit_cogs_c + 500, unit_cogs_c * 4 + 2000)

            rows.append(
                {
                    "sku": f"DS-{trial:03d}-{s_idx:02d}",
                    "product": f"Warehouse SKU {trial}-{s_idx}",
                    "supplier": f"Vendor {(s_idx % 4) + 1}",
                    "on_hand": on_hand,
                    "daily_velocity": daily_vel,
                    "unit_cogs_usd": _cents_to_usd(unit_cogs_c),
                    "retail_price_usd": _cents_to_usd(retail_c),
                    "citation": f"[inventory_{trial}.csv:{s_idx + 2}]",
                }
            )

        # Exercise both inventory list input and sealed close dict input modes.
        use_close_wrapper = trial > 0 and trial % 5 == 0
        payload: list[dict[str, Any]] | dict[str, Any]
        if use_close_wrapper:
            payload = {
                "shop": f"DeadStock Shop #{trial}",
                "date": f"2026-{(trial % 12) + 1:02d}-{(trial % 28) + 1:02d}",
                "sku_pnl": rows,
            }
        else:
            payload = rows

        monthly_carry = round(rng.uniform(0.5, 6.0), 1)
        fee_rate = round(rng.uniform(0.0, 18.0), 1)
        shipping_usd = _cents_to_usd(rng.randint(0, 950))
        horizon_months = rng.randint(1, 12)
        tiers = [0.0, 10.0, 20.0, 35.0, 50.0, 70.0] if trial % 2 == 0 else [0.0, 15.0, 25.0, 40.0, 60.0]

        payload_snap = copy.deepcopy(payload)
        tiers_snap = copy.deepcopy(tiers)

        report = analyze_dead_stock(
            payload,
            monthly_carrying_cost_pct=monthly_carry,
            fee_rate_pct=fee_rate,
            shipping_per_unit_usd=shipping_usd,
            holding_horizon_months=horizon_months,
            markdown_tiers_pct=tiers,
            shop=f"DeadStock Shop #{trial}",
        )

        # 1) Strict non-mutation of inputs.
        assert payload == payload_snap
        assert tiers == tiers_snap

        # 2) Exact trapped capital conservation across all aging buckets.
        assert report["capital_conservation_verified"] is True
        by_cls = report["by_classification"]
        assert tuple(by_cls.keys()) == STOCK_CLASSIFICATIONS

        dead_and_slow_c = int(report["dead_and_slow_capital_cents"])
        overstock_c = int(report["overstock_capital_cents"])
        healthy_and_fast_c = int(by_cls["HEALTHY"]["trapped_capital_cents"]) + int(
            by_cls["FAST_MOVER"]["trapped_capital_cents"]
        )
        total_trapped_c = int(report["total_trapped_capital_cents"])

        assert dead_and_slow_c == (
            int(by_cls["DEAD_STOCK"]["trapped_capital_cents"])
            + int(by_cls["SLOW_MOVER"]["trapped_capital_cents"])
        )
        assert overstock_c == int(by_cls["OVERSTOCK"]["trapped_capital_cents"])
        assert dead_and_slow_c + overstock_c + healthy_and_fast_c == total_trapped_c
        assert sum(int(s["trapped_capital_cents"]) for s in report["skus"]) == total_trapped_c
        assert sum(int(by_cls[c]["sku_count"]) for c in STOCK_CLASSIFICATIONS) == report["sku_count"]
        assert (
            sum(int(by_cls[c]["units_on_hand"]) for c in STOCK_CLASSIFICATIONS)
            == report["total_units_on_hand"]
        )
        assert (
            sum(int(s["monthly_carrying_cost_cents"]) for s in report["skus"])
            == report["monthly_carrying_bleed_cents"]
        )
        assert report["annual_carrying_bleed_cents"] == report["monthly_carrying_bleed_cents"] * 12
        assert (
            report["projected_net_economic_recovery_cents"]
            == report["projected_cash_freed_cents"] + report["carrying_cost_avoided_cents"]
        )

        # 3) Portfolio-level & SKU-level liquidation recovery bounds + ladder monotonicity.
        assert 0 <= report["projected_cash_freed_cents"] <= report["total_retail_value_cents"]

        for sku in report["skus"]:
            seen_classifications.add(str(sku["classification"]))
            retail_val_c = int(sku["retail_value_cents"])
            min_floor_c = int(sku["min_cash_positive_clearance_price_cents"])

            assert 0 <= int(sku["projected_cash_freed_cents"]) <= retail_val_c
            assert 0 <= int(sku["carrying_cost_avoided_cents"]) <= (
                int(sku["monthly_carrying_cost_cents"]) * horizon_months
            )

            ladder = sku["markdown_ladder"]
            assert len(ladder) == len(tiers)

            for tier in ladder:
                assert 0 <= int(tier["units_cleared"]) <= int(sku["on_hand"])
                if tier["cash_positive"]:
                    cash_positive_tiers_checked += 1
                    assert int(tier["net_cash_per_unit_cents"]) >= 0
                    assert 0 <= int(tier["total_cash_recovered_cents"]) <= retail_val_c
                else:
                    non_cash_positive_tiers_checked += 1
                    assert int(tier["net_cash_per_unit_cents"]) <= 0
                if int(tier["clearance_price_cents"]) < min_floor_c:
                    assert tier["cash_positive"] is False

            # Markdown ladder monotonicity: higher discount pct lowers or preserves clearance
            # price and net unit cash proceeds, while clearing at least as many units.
            for t_lo, t_hi in zip(ladder, ladder[1:], strict=False):
                assert float(t_hi["discount_pct"]) > float(t_lo["discount_pct"])
                assert int(t_hi["clearance_price_cents"]) <= int(t_lo["clearance_price_cents"])
                assert int(t_hi["net_cash_per_unit_cents"]) <= int(t_lo["net_cash_per_unit_cents"])
                assert int(t_hi["units_cleared"]) >= int(t_lo["units_cleared"])
                assert int(t_hi["carrying_cost_avoided_cents"]) >= int(t_lo["carrying_cost_avoided_cents"])

    assert seen_classifications == set(STOCK_CLASSIFICATIONS)
    assert cash_positive_tiers_checked > 1000
    assert non_cash_positive_tiers_checked > 50


# ---------------------------------------------------------------------------
# 3. Ad-Spend ROAS/POAS Zero-Sum Reallocation & Reciprocal Bounds (100 trials)
# ---------------------------------------------------------------------------


def test_ad_roas_zero_sum_reallocation_and_reciprocal_100_trials() -> None:
    rng = random.Random(20260903)
    modes_seen: set[str] = set()
    zero_sum_trials = 0
    strict_be_roas_drops = 0

    for trial in range(100):
        n_campaigns = rng.randint(2, 10)
        if trial == 0:
            cm_pct = 15.0
        elif trial == 1:
            cm_pct = 85.0
        else:
            cm_pct = round(rng.uniform(15.0, 85.0), 2)
        target_profit_pct = round(rng.uniform(0.0, min(20.0, cm_pct - 2.0)), 2)
        period_days = rng.choice([7, 14, 30])
        exact_be_roas = 100.0 / cm_pct

        # Exercise all 3 reallocation regimes:
        #   - majority: mixed profitable + unprofitable (zero_sum_reallocation)
        #   - every 12th: all unprofitable (cash_preservation)
        #   - every 13th: all profitable (hold_steady)
        if trial % 12 == 1:
            regime = "all_losing"
        elif trial % 13 == 2:
            regime = "all_winning"
        else:
            regime = "mixed"

        campaigns: list[dict[str, Any]] = []
        for c_idx in range(n_campaigns):
            ch = SUPPORTED_AD_CHANNELS[(trial + c_idx) % len(SUPPORTED_AD_CHANNELS)]
            spend_c = rng.choice([1001, 2503, 5007, rng.randint(500, 250_000)])
            if regime == "all_losing":
                roas_mult = rng.uniform(0.15, exact_be_roas * 0.90)
            elif regime == "all_winning":
                roas_mult = rng.uniform(exact_be_roas * 1.15, exact_be_roas * 3.50)
            else:
                # Guarantee at least one losing donor (idx 0) and one winning recipient (idx 1).
                if c_idx == 0:
                    roas_mult = rng.uniform(0.10, exact_be_roas * 0.80)
                elif c_idx == 1:
                    roas_mult = rng.uniform(exact_be_roas * 1.60, exact_be_roas * 3.80)
                else:
                    roas_mult = rng.uniform(0.20, exact_be_roas * 3.50)

            rev_c = max(0, int(round(spend_c * roas_mult)))
            orders = rng.randint(0, max(1, rev_c // 2500 + 2))
            clicks = rng.randint(orders, orders * 25 + 20)

            campaigns.append(
                {
                    "campaign_id": f"CMP-{trial:03d}-{c_idx:02d}",
                    "channel": ch,
                    "name": f"{ch.title()} Campaign {c_idx}",
                    "spend_usd": _cents_to_usd(spend_c),
                    "attributed_revenue_usd": _cents_to_usd(rev_c),
                    "orders": orders,
                    "clicks": clicks,
                    "citation": f"[ads_{trial}.csv:{c_idx + 2}]",
                }
            )

        campaigns_snap = copy.deepcopy(campaigns)
        report = analyze_ad_roas(
            campaigns,
            contribution_margin_pct=cm_pct,
            target_profit_margin_pct=target_profit_pct,
            period_days=period_days,
            shop=f"Ad Shop #{trial}",
        )

        # 1) Strict non-mutation of inputs.
        assert campaigns == campaigns_snap

        # 2) Exact zero-sum Hamilton budget reallocation conservation.
        assert report["budget_conservation_verified"] is True
        plan = report["reallocation_plan"]
        assert plan["budget_conservation_verified"] is True
        modes_seen.add(str(plan["mode"]))

        before_by_id = {str(c["campaign_id"]): int(c["spend_cents"]) for c in report["campaigns"]}
        after_by_id = dict(before_by_id)

        for s_out in plan["shifts_out"]:
            cid = str(s_out["campaign_id"])
            after_by_id[cid] -= int(s_out["shift_cents"])
            assert after_by_id[cid] == int(s_out["new_spend_cents"]) >= 0

        for s_in in plan["shifts_in"]:
            cid = str(s_in["campaign_id"])
            after_by_id[cid] += int(s_in["shift_cents"])
            assert after_by_id[cid] == int(s_in["new_spend_cents"])

        total_before_c = sum(before_by_id.values())
        total_after_c = sum(after_by_id.values())
        assert total_before_c == report["total_spend_cents"]
        assert total_after_c + int(plan["cash_retained_cents"]) == total_before_c
        assert (
            int(plan["sum_shifts_in_cents"]) + int(plan["cash_retained_cents"])
            == int(plan["sum_shifts_out_cents"])
        )

        if plan["mode"] == "zero_sum_reallocation":
            zero_sum_trials += 1
            assert int(plan["cash_retained_cents"]) == 0
            assert int(plan["sum_shifts_in_cents"]) == int(plan["sum_shifts_out_cents"]) > 0
            assert total_after_c == total_before_c
        elif plan["mode"] == "cash_preservation":
            assert int(plan["sum_shifts_in_cents"]) == 0
            assert int(plan["cash_retained_cents"]) == int(plan["sum_shifts_out_cents"]) > 0
        else:
            assert plan["mode"] == "hold_steady"
            assert int(plan["sum_shifts_out_cents"]) == 0
            assert int(plan["sum_shifts_in_cents"]) == 0
            assert int(plan["cash_retained_cents"]) == 0
            assert total_after_c == total_before_c

        # Exact campaign, verdict, and channel rollups.
        assert sum(int(c["revenue_cents"]) for c in report["campaigns"]) == (
            report["total_attributed_revenue_cents"]
        )
        assert sum(int(c["gross_contribution_cents"]) for c in report["campaigns"]) == (
            report["total_gross_contribution_cents"]
        )
        assert report["total_net_profit_after_ads_cents"] == (
            report["total_gross_contribution_cents"] - report["total_spend_cents"]
        )
        assert tuple(report["by_verdict"].keys()) == AD_VERDICTS
        assert sum(int(v["spend_cents"]) for v in report["by_verdict"].values()) == total_before_c
        assert sum(int(ch["spend_cents"]) for ch in report["by_channel"].values()) == total_before_c
        assert int(plan["projected_period_profit_lift_cents"]) == (
            int(plan["prevented_net_loss_cents"]) + int(plan["incremental_recipient_profit_cents"])
        )
        assert int(plan["projected_period_profit_lift_cents"]) >= 0

        # Permutation invariance check on every 10th trial.
        if trial % 10 == 0:
            shuffled = list(campaigns)
            rng.shuffle(shuffled)
            shuf_report = analyze_ad_roas(
                shuffled,
                contribution_margin_pct=cm_pct,
                target_profit_margin_pct=target_profit_pct,
                period_days=period_days,
                shop=f"Ad Shop #{trial}",
            )
            assert shuf_report["reallocated_budget_cents"] == report["reallocated_budget_cents"]
            assert (
                shuf_report["reallocation_plan"]["projected_period_profit_lift_cents"]
                == plan["projected_period_profit_lift_cents"]
            )
            assert shuf_report["reallocation_plan"]["shifts_in"] == plan["shifts_in"]

        # 3) Exact break_even_roas reciprocal relationship & contribution-margin monotonicity.
        cm_dec = Decimal(str(cm_pct))
        expected_be = (_HUNDRED / cm_dec).quantize(_CENT, rounding=ROUND_HALF_UP)
        assert Decimal(str(report["break_even_roas"])) == expected_be
        assert abs(float(report["break_even_roas"]) * (cm_pct / 100.0) - 1.0) <= 0.01

        cm_high = round(min(95.0, cm_pct + rng.uniform(2.0, 10.0)), 2)
        assert cm_high > cm_pct
        higher_report = analyze_ad_roas(
            campaigns,
            contribution_margin_pct=cm_high,
            target_profit_margin_pct=target_profit_pct,
            period_days=period_days,
            shop=f"Ad Shop #{trial}",
        )
        assert campaigns == campaigns_snap
        assert higher_report["budget_conservation_verified"] is True
        assert float(higher_report["break_even_roas"]) <= float(report["break_even_roas"])
        assert float(higher_report["target_roas"]) <= float(report["target_roas"])
        assert (
            int(higher_report["total_gross_contribution_cents"])
            >= int(report["total_gross_contribution_cents"])
        )
        assert (
            int(higher_report["total_net_profit_after_ads_cents"])
            >= int(report["total_net_profit_after_ads_cents"])
        )
        if float(higher_report["break_even_roas"]) < float(report["break_even_roas"]):
            strict_be_roas_drops += 1

    assert modes_seen == {"zero_sum_reallocation", "cash_preservation", "hold_steady"}
    assert zero_sum_trials >= 75
    assert strict_be_roas_drops == 100


# ---------------------------------------------------------------------------
# 4. Autonomous CFO Orchestrator: 30 Parametric + 34 RFC-6962 Tamper Trials
# ---------------------------------------------------------------------------


def _build_random_cfo_close(rng: random.Random, trial: int) -> dict[str, Any]:
    """Synthesize a rich randomized Daily Close dict exercising all 10 CFO engines."""
    gmv_c = rng.randint(40_000, 1_500_000)  # $400 .. $15,000
    fees_c = rng.randint(gmv_c // 35, gmv_c // 8)
    ship_c = rng.randint(gmv_c // 30, gmv_c // 7)
    # Mix healthy profitable and thin/loss-making closes.
    if trial % 6 == 0:
        cogs_c = max(0, gmv_c - fees_c - ship_c + rng.randint(500, 25_000))
    else:
        cogs_c = rng.randint(gmv_c // 8, gmv_c // 2)
    net_c = gmv_c - fees_c - ship_c
    profit_c = net_c - cogs_c
    margin_pct = round((profit_c / gmv_c) * 100.0, 2) if gmv_c > 0 else 0.0
    orders = rng.randint(6, 120)
    risk_c = rng.choice([0, 0, rng.randint(2500, 45_000)])

    # Two SKU rows: one core SKU and one slow/underwater candidate.
    u1 = max(2, orders // 2)
    u2 = max(1, orders - u1)
    g1 = gmv_c * 6 // 10
    g2 = gmv_c - g1
    f1 = fees_c * 6 // 10
    f2 = fees_c - f1
    s1 = ship_c * 6 // 10
    s2 = ship_c - s1
    c1 = cogs_c * 6 // 10
    c2 = cogs_c - c1

    date_str = f"2026-{(trial % 12) + 1:02d}-{(trial % 28) + 1:02d}"
    shop_name = f"CFO Parametric Shop #{trial}"

    sku_pnl = [
        {
            "sku_norm": f"hero_sku_{trial}",
            "product": f"Hero Product #{trial}",
            "units_sold": u1,
            "daily_velocity": round(rng.uniform(1.5, 12.0), 2),
            "on_hand": rng.randint(40, 220),
            "gmv": _cents_to_usd(g1),
            "fees": _cents_to_usd(f1),
            "shipping": _cents_to_usd(s1),
            "cogs": _cents_to_usd(c1),
            "unit_cogs": round(_cents_to_usd(c1) / u1, 2),
            "avg_price": round(_cents_to_usd(g1) / u1, 2),
            "true_profit": _cents_to_usd(g1 - f1 - s1 - c1),
            "margin_pct": round(((g1 - f1 - s1 - c1) / g1) * 100.0, 2) if g1 > 0 else 0.0,
            "channels": {"shopify": {"gmv": _cents_to_usd(g1), "fees": _cents_to_usd(f1), "orders": u1}},
            "citation": f"[shopify_orders_{trial}.csv:2]",
        },
        {
            "sku_norm": f"slow_sku_{trial}",
            "product": f"Slow Product #{trial}",
            "units_sold": u2,
            "daily_velocity": round(rng.uniform(0.0, 0.4), 2),
            "on_hand": rng.randint(90, 260),
            "gmv": _cents_to_usd(g2),
            "fees": _cents_to_usd(f2),
            "shipping": _cents_to_usd(s2),
            "cogs": _cents_to_usd(c2),
            "unit_cogs": round(_cents_to_usd(c2) / u2, 2),
            "avg_price": round(_cents_to_usd(g2) / u2, 2),
            "true_profit": _cents_to_usd(g2 - f2 - s2 - c2),
            "margin_pct": round(((g2 - f2 - s2 - c2) / g2) * 100.0, 2) if g2 > 0 else 0.0,
            "channels": {"etsy": {"gmv": _cents_to_usd(g2), "fees": _cents_to_usd(f2), "orders": u2}},
            "citation": f"[etsy_orders_{trial}.csv:3]",
        },
    ]

    reorder_sheet = [
        {
            "product": f"Hero Product #{trial}",
            "on_hand": 15,
            "daily_velocity": 4.0,
            "reorder_qty": 40,
            "est_cost_usd": _cents_to_usd(rng.randint(15_000, 120_000)),
            "urgency": "ORDER TODAY" if trial % 2 == 0 else "THIS WEEK",
            "citation": f"[inventory_{trial}.csv:2]",
        }
    ]
    reply_queue = (
        [
            {
                "priority": "P0_URGENT",
                "customer": "Buyer",
                "citation": f"[messages_{trial}.csv:2]",
            }
        ]
        if risk_c > 0
        else []
    )
    money_leaks = (
        [
            {
                "leak": "shipping_overpay",
                "amount_usd": _cents_to_usd(rng.randint(1500, 18_000)),
                "note": "Audit oversized carrier surcharge",
                "evidence": f"[shipping_{trial}.csv:4]",
            }
        ]
        if trial % 3 == 0
        else []
    )
    events = [
        {
            "timestamp": f"2026-08-{(e_i % 20) + 1:02d}T12:00:00Z",
            "source": "orders",
            "entity_id": f"order:shopify:C{trial}-{e_i}",
            "value": 65.0,
            "metadata": {
                "channel": "shopify",
                "order_id": f"ORD-{trial}-{e_i}",
                "date": f"2026-08-{(e_i % 20) + 1:02d}",
                "customer_email": f"buyer{trial}_{e_i % 3}@example.com",
                "customer_name": f"Customer {trial}-{e_i % 3}",
                "product": f"Hero Product #{trial}",
                "gmv": 65.0,
                "fees": 2.20,
                "shipping": 4.50,
                "source_file": f"orders_{trial}.csv",
                "line": e_i + 2,
            },
        }
        for e_i in range(4)
    ]
    landed_shipment = {
        "shipment_id": f"SHIP-CFO-{trial:03d}",
        "allocation_basis": "value",
        "freight_usd": _cents_to_usd(rng.randint(10_000, 80_000)),
        "insurance_usd": _cents_to_usd(rng.randint(1000, 10_000)),
        "brokerage_usd": _cents_to_usd(rng.randint(5000, 20_000)),
        "packaging_usd": _cents_to_usd(rng.randint(2000, 15_000)),
        "receiving_3pl_usd": _cents_to_usd(rng.randint(2000, 12_000)),
        "items": [
            {
                "sku": f"LC-CFO-{trial}-1",
                "product": f"Hero Product #{trial}",
                "category": "ceramics",
                "units": 100,
                "factory_unit_cost_usd": 8.50,
                "retail_price_usd": 34.00,
                "weight_kg": 0.45,
            },
            {
                "sku": f"LC-CFO-{trial}-2",
                "product": f"Slow Product #{trial}",
                "category": "textiles",
                "units": 60,
                "factory_unit_cost_usd": 11.25,
                "retail_price_usd": 38.00,
                "weight_kg": 0.30,
            },
        ],
    }

    return {
        "date": date_str,
        "shop": shop_name,
        "locale": "en",
        "headline": f"Parametric close #{trial}",
        "kpis": {
            "gmv": _cents_to_usd(gmv_c),
            "fees": _cents_to_usd(fees_c),
            "shipping": _cents_to_usd(ship_c),
            "net": _cents_to_usd(net_c),
            "cogs": _cents_to_usd(cogs_c),
            "true_profit": _cents_to_usd(profit_c),
            "margin_pct": margin_pct,
            "orders": orders,
            "aov": round(_cents_to_usd(gmv_c) / orders, 2),
            "money_at_risk_usd": _cents_to_usd(risk_c),
        },
        "sku_pnl": sku_pnl,
        "reorder_sheet": reorder_sheet,
        "reply_queue": reply_queue,
        "money_leaks": money_leaks,
        "events": events,
        "landed_shipment": landed_shipment,
        "listing_fixes": [],
        "do_today": [],
        "po_draft": "",
    }


def test_cfo_orchestrator_parametric_30_trials() -> None:
    rng = random.Random(20260904)
    demo_checked = 0
    custom_checked = 0

    for trial in range(30):
        # Include exact boundary points (0 cash / 0% tax and $50k cash / 50% tax).
        if trial == 0:
            opening_cash = 0.0
            tax_rate = 0.0
        elif trial == 1:
            opening_cash = 50_000.0
            tax_rate = 50.0
        else:
            opening_cash = round(rng.uniform(0.0, 50_000.0), 2)
            tax_rate = round(rng.uniform(0.0, 50.0), 2)

        # First 2 trials exercise full demo-folder ingestion + VCP sealing at exact
        # (0 cash / 0% tax) and ($50k cash / 50% tax) boundaries; remaining 28 trials
        # exercise rich randomized custom closes across all 10 engines.
        if trial < 2:
            demo_checked += 1
            brief = build_cfo_brief(
                demo=True,
                seed=42 + trial,
                shop=f"Demo CFO Shop #{trial}",
                opening_cash_usd=opening_cash,
                income_tax_rate_pct=tax_rate,
                include_html=False,
            )
        else:
            custom_checked += 1
            close_doc = _build_random_cfo_close(rng, trial)
            proof_doc = build_close_proof(close_doc)
            close_snap = copy.deepcopy(close_doc)
            proof_snap = copy.deepcopy(proof_doc)

            brief = build_cfo_brief(
                close=close_doc,
                proof=proof_doc,
                demo=False,
                opening_cash_usd=opening_cash,
                income_tax_rate_pct=tax_rate,
                include_html=False,
            )
            # Pure-sidecar non-mutation check.
            assert close_doc == close_snap
            assert proof_doc == proof_snap

        brief_snap = copy.deepcopy(brief)
        verdict = verify_cfo_brief(brief)
        assert brief == brief_snap

        # 8/8 cryptographic & accounting verification checks pass.
        assert verdict["verified"] is True
        assert len(verdict["checks"]) == 8
        assert all(c["ok"] is True for c in verdict["checks"])
        assert verdict["failed_checks"] == []

        # Exact 10-engine Merkle commitment seal.
        assert brief["engine_count"] == 10
        assert tuple(sorted(brief["engines"].keys())) == _EXPECTED_CFO_ENGINES
        root = str(brief["cfo_brief_merkle_root"])
        assert len(root) == 64
        assert set(root) <= _HEX_CHARS

        # Exact 5-pillar CFO Health Score bounds & sum parity.
        pillars = brief["pillars"]
        score = int(brief["cfo_health_score"])
        assert len(pillars) == 5
        assert all(isinstance(v, int) and 0 <= v <= 20 for v in pillars.values())
        assert sum(pillars.values()) == score
        assert 0 <= score <= 100

        # Exact integer-cent priority action impact conservation.
        assert brief["impact_conservation_verified"] is True
        actions = brief["priority_actions"]
        assert sum(int(a["impact_30d_cents"]) for a in actions) == int(brief["total_30d_impact_cents"])
        assert brief["engines"]["accounting_ledger"]["balanced"] is True

    assert demo_checked == 2
    assert custom_checked == 28


def test_cfo_orchestrator_10_engine_rfc6962_tamper_matrix_34_trials() -> None:
    base_brief = build_cfo_brief(
        demo=True,
        seed=42,
        shop="Tamper Matrix Shop",
        opening_cash_usd=1250.0,
        income_tax_rate_pct=25.0,
        include_html=False,
    )
    base_snap = copy.deepcopy(base_brief)
    base_check = verify_cfo_brief(base_brief)
    assert base_brief == base_snap
    assert base_check["verified"] is True
    assert len(base_check["checks"]) == 8
    assert base_brief["engine_count"] == 10
    assert len(base_brief["priority_actions"]) >= 1

    tamper_trials_executed = 0

    # 1) 10 trials: single-byte mutation inside EVERY engine's summary dict.
    for eng_name in _EXPECTED_CFO_ENGINES:
        tampered = copy.deepcopy(base_brief)
        orig_summary = str(tampered["engines"][eng_name]["summary"])
        tampered["engines"][eng_name]["summary"] = _tamper_single_char(orig_summary)
        res = verify_cfo_brief(tampered)
        assert res["verified"] is False
        assert "engine_summary_digests" in res["failed_checks"]
        tamper_trials_executed += 1

    # 2) 10 trials: single-hex-nibble flip in EVERY engine's RFC-6962 leaf_hash.
    for idx, comm in enumerate(base_brief["engine_commitments"]):
        assert comm["engine"] == _EXPECTED_CFO_ENGINES[idx]
        tampered = copy.deepcopy(base_brief)
        tampered["engine_commitments"][idx]["leaf_hash"] = _flip_hex_nibble(str(comm["leaf_hash"]))
        res = verify_cfo_brief(tampered)
        assert res["verified"] is False
        assert "engine_leaf_hashes" in res["failed_checks"]
        tamper_trials_executed += 1

    # 3) 10 trials: sophisticated forgery (attacker mutates engine summary AND recomputes
    #    both summary_sha256 and leaf_hash) rejected 100% by frozen cfo_brief_merkle_root.
    for idx, eng_name in enumerate(_EXPECTED_CFO_ENGINES):
        forged = copy.deepcopy(base_brief)
        forged["engines"][eng_name]["summary"] = _tamper_single_char(
            str(forged["engines"][eng_name]["summary"])
        )
        new_sha = sha256_text(canonical_json(forged["engines"][eng_name]))
        forged_comm = forged["engine_commitments"][idx]
        forged_comm["summary_sha256"] = new_sha
        forged_leaf_payload = {
            "engine": forged_comm["engine"],
            "schema_version": forged_comm["schema_version"],
            "status": forged_comm["status"],
            "summary_sha256": new_sha,
        }
        forged_comm["leaf_hash"] = hash_leaf(canonical_json(forged_leaf_payload))

        res = verify_cfo_brief(forged)
        assert res["verified"] is False
        assert "cfo_brief_merkle_root" in res["failed_checks"]
        assert "merkle_inclusion_proofs" in res["failed_checks"]
        tamper_trials_executed += 1

    # 4) 4 structural / root / accounting tamper trials:
    #    a) Single-nibble flip in cfo_brief_merkle_root
    t_root = copy.deepcopy(base_brief)
    t_root["cfo_brief_merkle_root"] = _flip_hex_nibble(str(t_root["cfo_brief_merkle_root"]))
    r_root = verify_cfo_brief(t_root)
    assert r_root["verified"] is False
    assert "cfo_brief_merkle_root" in r_root["failed_checks"]
    assert "merkle_inclusion_proofs" in r_root["failed_checks"]
    tamper_trials_executed += 1

    #    b) 1-cent tamper on priority_actions[0] (updating USD to match, leaving total untouched)
    t_act = copy.deepcopy(base_brief)
    new_act_c = int(t_act["priority_actions"][0]["impact_30d_cents"]) + 1
    t_act["priority_actions"][0]["impact_30d_cents"] = new_act_c
    t_act["priority_actions"][0]["impact_30d_usd"] = _cents_to_usd(new_act_c)
    r_act = verify_cfo_brief(t_act)
    assert r_act["verified"] is False
    assert "impact_conservation" in r_act["failed_checks"]
    tamper_trials_executed += 1

    #    c) 1-cent tamper on total_30d_impact_cents
    t_tot = copy.deepcopy(base_brief)
    t_tot["total_30d_impact_cents"] = int(t_tot["total_30d_impact_cents"]) + 1
    t_tot["total_30d_impact_usd"] = _cents_to_usd(int(t_tot["total_30d_impact_cents"]))
    r_tot = verify_cfo_brief(t_tot)
    assert r_tot["verified"] is False
    assert "impact_conservation" in r_tot["failed_checks"]
    tamper_trials_executed += 1

    #    d) 1-point tamper on cfo_health_score breaking 5-pillar parity
    t_score = copy.deepcopy(base_brief)
    orig_score = int(t_score["cfo_health_score"])
    t_score["cfo_health_score"] = orig_score - 1 if orig_score > 0 else 1
    r_score = verify_cfo_brief(t_score)
    assert r_score["verified"] is False
    assert "health_score_pillars" in r_score["failed_checks"]
    tamper_trials_executed += 1

    assert tamper_trials_executed == 34
    assert base_brief == base_snap


# ---------------------------------------------------------------------------
# 5. Subscription MRR/ARR Waterfall & Retention Invariants (130 trials)
# ---------------------------------------------------------------------------


def test_subscription_metrics_mrr_waterfall_and_retention_130_trials() -> None:
    rng = random.Random(20260905)
    seen_statuses: set[str] = set()
    starting_positive_checked = 0
    quick_ratio_none_seen = 0
    quick_ratio_finite_seen = 0

    for trial in range(130):
        gross_margin = round(rng.uniform(10.0, 95.0), 2)
        rows: list[dict[str, Any]] = []

        if trial == 0:
            # Edge: all-NEW cohort (starting MRR == 0, quick_ratio == None).
            n_subs = 6
            for i in range(n_subs):
                curr_c = rng.randint(999, 29_900)
                rows.append(
                    {
                        "subscriber_id": f"SUB-T{trial}-{i}",
                        "plan": _SUB_PLANS[i % len(_SUB_PLANS)],
                        "status": "NEW",
                        "prev_mrr_usd": 0.0,
                        "curr_mrr_usd": _cents_to_usd(curr_c),
                        "months_active": 1,
                        "citation": f"[subs_{trial}:{i + 2}]",
                    }
                )
        elif trial == 1:
            # Edge: zero-churn / zero-contraction expansion cohort (quick_ratio == None, GRR == 100%).
            for i in range(8):
                prev_c = rng.randint(1900, 14_900)
                curr_c = prev_c if i % 2 == 0 else prev_c + rng.randint(500, 10_000)
                st = "ACTIVE" if curr_c == prev_c else "EXPANDED"
                rows.append(
                    {
                        "subscriber_id": f"SUB-T{trial}-{i}",
                        "plan": _SUB_PLANS[i % len(_SUB_PLANS)],
                        "status": st,
                        "prev_mrr_usd": _cents_to_usd(prev_c),
                        "curr_mrr_usd": _cents_to_usd(curr_c),
                        "months_active": rng.randint(2, 18),
                    }
                )
        elif trial == 2:
            # Edge: 100% churn cohort (GRR == 0%, NRR == 0%).
            for i in range(5):
                prev_c = rng.randint(1999, 14_999)
                rows.append(
                    {
                        "subscriber_id": f"SUB-T{trial}-{i}",
                        "plan": _SUB_PLANS[i % len(_SUB_PLANS)],
                        "status": "CHURNED",
                        "prev_mrr_usd": _cents_to_usd(prev_c),
                        "curr_mrr_usd": 0.0 if i % 2 == 0 else _cents_to_usd(prev_c),
                        "months_active": rng.randint(1, 12),
                    }
                )
        elif trial == 3:
            # Edge: all-PAUSED zero-MRR ledger (status == NO_DATA).
            for i in range(3):
                rows.append(
                    {
                        "subscriber_id": f"SUB-T{trial}-{i}",
                        "plan": _SUB_PLANS[0],
                        "status": "PAUSED",
                        "prev_mrr_usd": 0.0,
                        "curr_mrr_usd": 0.0,
                        "months_active": 4,
                    }
                )
        else:
            n_subs = rng.randint(1, 25)
            for i in range(n_subs):
                status = SUBSCRIPTION_STATUSES[(trial + i) % len(SUBSCRIPTION_STATUSES)]
                plan = rng.choice(_SUB_PLANS)
                failed_attempts = 0
                days_past_due = 0

                if status == "ACTIVE":
                    mrr_c = rng.randint(999, 29_999)
                    prev_c, curr_c = mrr_c, mrr_c
                elif status == "NEW":
                    prev_c, curr_c = 0, rng.randint(999, 29_999)
                elif status == "REACTIVATED":
                    prev_c, curr_c = 0, rng.randint(1900, 29_999)
                elif status == "EXPANDED":
                    prev_c = rng.randint(999, 19_999)
                    curr_c = prev_c + rng.randint(1, 15_000)
                elif status == "CONTRACTED":
                    prev_c = rng.randint(2000, 29_999)
                    curr_c = rng.randint(1, prev_c - 1)
                elif status == "CHURNED":
                    prev_c = rng.randint(999, 29_999)
                    curr_c = 0
                elif status == "DUNNING":
                    mrr_c = rng.randint(1999, 29_999)
                    prev_c, curr_c = mrr_c, mrr_c
                    failed_attempts = rng.randint(1, 4)
                    days_past_due = rng.randint(1, 20)
                else:  # PAUSED
                    prev_c = 0 if (trial + i) % 2 == 0 else rng.randint(999, 9999)
                    curr_c = 0

                use_cents_keys = trial == 5
                row: dict[str, Any] = {
                    "subscriber_id": f"SUB-T{trial:03d}-{i:02d}",
                    "plan": plan,
                    "status": status,
                    "failed_payment_attempts": failed_attempts,
                    "days_past_due": days_past_due,
                    "months_active": rng.randint(1, 36),
                    "citation": f"[subs_{trial}.csv:{i + 2}]",
                }
                if use_cents_keys:
                    row["prev_mrr_cents"] = prev_c
                    row["curr_mrr_cents"] = curr_c
                else:
                    row["prev_mrr_usd"] = _cents_to_usd(prev_c)
                    row["curr_mrr_usd"] = _cents_to_usd(curr_c)
                rows.append(row)

        # Exercise wrapper dict input on trial 4 and list input on all others.
        payload: list[dict[str, Any]] | dict[str, Any] = (
            {"shop": f"Sub Shop #{trial}", "period_label": f"2026-{(trial % 12) + 1:02d}", "subscriptions": rows}
            if trial == 4
            else rows
        )
        payload_snap = copy.deepcopy(payload)

        report = analyze_subscriptions(
            payload,
            gross_margin_pct=gross_margin,
            period_label=f"2026-{(trial % 12) + 1:02d}",
            shop=f"Sub Shop #{trial}",
        )

        # 1) Strict non-mutation of inputs.
        assert payload == payload_snap

        # Track coverage across all 8 subscriber statuses.
        for sub in report["subscribers"]:
            seen_statuses.add(str(sub["status"]))

        # 2) Exact integer-cent MRR waterfall conservation.
        assert report["mrr_conservation_verified"] is True
        assert report["waterfall"]["mrr_conservation_verified"] is True
        reconciled_ending_c = (
            int(report["starting_mrr_cents"])
            + int(report["new_mrr_cents"])
            + int(report["expansion_mrr_cents"])
            + int(report["reactivation_mrr_cents"])
            - int(report["contraction_mrr_cents"])
            - int(report["churned_mrr_cents"])
        )
        assert reconciled_ending_c == int(report["ending_mrr_cents"])
        assert int(report["net_new_mrr_cents"]) == (
            int(report["ending_mrr_cents"]) - int(report["starting_mrr_cents"])
        )

        # Plan & dunning queue exact cent conservation.
        assert sum(int(p["mrr_cents"]) for p in report["by_plan"]) == int(report["ending_mrr_cents"])
        assert sum(int(p["arr_cents"]) for p in report["by_plan"]) == int(report["arr_cents"])
        assert sum(int(p["active_count"]) for p in report["by_plan"]) == int(report["active_subscribers"])
        assert sum(int(d["mrr_cents"]) for d in report["dunning_recovery_queue"]) == int(
            report["dunning_at_risk_mrr_cents"]
        )
        assert int(report["dunning_at_risk_arr_cents"]) == int(report["dunning_at_risk_mrr_cents"]) * 12

        # 3) Exact ARR identity.
        assert int(report["arr_cents"]) == int(report["ending_mrr_cents"]) * 12

        # 4) Exact retention bounds: 0 <= GRR <= 100 and GRR <= NRR whenever starting MRR > 0.
        grr = float(report["grr_pct"])
        nrr = float(report["nrr_pct"])
        assert 0.0 <= grr <= 100.0
        if int(report["starting_mrr_cents"]) > 0:
            starting_positive_checked += 1
            assert grr <= nrr
            assert nrr >= 0.0

        # 5) Finite Quick Ratio (None when zero contraction+churn, finite non-negative float otherwise).
        qr = report["quick_ratio"]
        gross_losses_c = int(report["contraction_mrr_cents"]) + int(report["churned_mrr_cents"])
        if gross_losses_c == 0:
            quick_ratio_none_seen += 1
            assert qr is None
        else:
            quick_ratio_finite_seen += 1
            assert isinstance(qr, float)
            assert math.isfinite(qr)
            assert qr >= 0.0

        assert report["status"] in HEALTH_STATUSES
        assert int(report["arpu_cents"]) >= 0
        assert int(report["implied_ltv_cents"]) >= 0

    assert seen_statuses == set(SUBSCRIPTION_STATUSES)
    assert starting_positive_checked >= 125
    assert quick_ratio_none_seen >= 2
    assert quick_ratio_finite_seen >= 100


# ---------------------------------------------------------------------------
# 6. Economic Nexus Monitor: Conservation, Monotonicity, NOMAD & NY (130 trials)
# ---------------------------------------------------------------------------


def test_nexus_monitor_conservation_and_registration_monotonicity_100_trials() -> None:
    rng = random.Random(20260906)
    assert len(_ALL_US_STATES) == 51
    seen_us_states: set[str] = set()
    monotonicity_checked = 0
    strict_exposure_drops = 0

    for trial in range(100):
        # Guarantee full coverage of all 51 US jurisdictions across the 100 trials.
        guaranteed_state = _ALL_US_STATES[trial % len(_ALL_US_STATES)]
        extra_states = rng.sample(list(_ALL_US_STATES), k=rng.randint(5, 14))
        trial_states = list(dict.fromkeys([guaranteed_state, *extra_states]))

        orders: list[dict[str, Any]] = []
        row_counter = 0

        for st_idx, st_code in enumerate(trial_states):
            meta = STATE_NEXUS_THRESHOLDS[st_code]
            rule = str(meta["rule"])
            sales_thr = meta["sales_threshold_usd"]
            txn_thr = meta["txn_threshold"]

            # Push first 2 taxable states above thresholds so registration monotonicity triggers.
            force_trigger = st_code in _TAXABLE_US_STATES and st_idx < 2
            n_rows_for_state = rng.randint(1, 3)

            if force_trigger:
                if rule == "SALES_AND_TXNS":
                    total_gross_c = rng.randint(52_000_000, 95_000_000)  # $520k .. $950k
                    total_txns = rng.randint(110, 400)
                elif rule == "SALES_OR_TXNS" and trial % 2 == 0:
                    # Trigger via transactions while sales stay below $100k.
                    total_gross_c = rng.randint(3_000_000, 9_500_000)
                    total_txns = rng.randint(int(txn_thr or 200) + 5, 450)
                else:
                    thr_c = int(sales_thr or 100_000) * 100
                    total_gross_c = rng.randint(thr_c + 100_000, thr_c + 25_000_000)
                    total_txns = rng.randint(40, 350)
            else:
                total_gross_c = rng.randint(50_000, 22_000_000)
                total_txns = rng.randint(1, 260)

            rem_gross = total_gross_c
            rem_txns = total_txns
            for r_i in range(n_rows_for_state):
                row_counter += 1
                if r_i == n_rows_for_state - 1:
                    chunk_gross_c = rem_gross
                    chunk_txns = rem_txns
                else:
                    chunk_gross_c = rng.randint(0, rem_gross)
                    chunk_txns = rng.randint(0, rem_txns)
                    rem_gross -= chunk_gross_c
                    rem_txns -= chunk_txns

                # Mix 100% taxable, partial taxable, and occasional 0-taxable (wholesale) rows.
                if (trial + row_counter) % 19 == 0:
                    chunk_taxable_c = 0
                elif (trial + row_counter) % 4 == 0:
                    chunk_taxable_c = int(chunk_gross_c * rng.uniform(0.50, 0.95))
                else:
                    chunk_taxable_c = chunk_gross_c

                # Exercise canonical 2-letter codes, lowercase codes, full state names & US-XX.
                state_repr_mode = (trial + st_idx + r_i) % 4
                if state_repr_mode == 0:
                    state_field = st_code
                elif state_repr_mode == 1:
                    state_field = st_code.lower()
                elif state_repr_mode == 2:
                    state_field = str(meta["name"])
                else:
                    state_field = f"US-{st_code}"

                orders.append(
                    {
                        "order_id": f"NX-{trial:03d}-{row_counter:03d}",
                        "state": state_field,
                        "gross_sales_usd": _cents_to_usd(chunk_gross_c),
                        "taxable_sales_usd": _cents_to_usd(chunk_taxable_c),
                        "order_count": chunk_txns,
                        "citation": f"[nexus_orders_{trial}.csv:{row_counter + 1}]",
                    }
                )

        # Inject 1..3 unmapped / international orders in every trial.
        n_unmapped = rng.randint(1, 3)
        for u_i in range(n_unmapped):
            row_counter += 1
            unmapped_code = rng.choice(_UNMAPPED_CODES)
            u_gross_c = rng.randint(1500, 3_500_000)
            orders.append(
                {
                    "order_id": f"INTL-{trial:03d}-{u_i}",
                    "state": unmapped_code,
                    "gross_sales_usd": _cents_to_usd(u_gross_c),
                    "order_count": rng.randint(1, 40),
                    "citation": f"[intl_{trial}.csv:{u_i + 2}]",
                }
            )

        # Optionally pre-register 0..2 non-forced states so both registered and unregistered exist.
        pre_reg_pool = [s for s in trial_states[2:] if s in _TAXABLE_US_STATES]
        registered_states = rng.sample(pre_reg_pool, k=min(len(pre_reg_pool), rng.randint(0, 2)))
        approaching_pct = round(rng.uniform(55.0, 95.0), 1)

        orders_snap = copy.deepcopy(orders)
        reg_snap = copy.deepcopy(registered_states)

        report = audit_economic_nexus(
            orders,
            registered_states=registered_states,
            approaching_pct=approaching_pct,
            shop=f"Nexus Shop #{trial}",
        )

        # 1) Strict non-mutation of inputs.
        assert orders == orders_snap
        assert registered_states == reg_snap

        # 2) Exact cross-state + unmapped sales, taxable sales & order conservation.
        assert report["jurisdiction_count"] == 51
        assert report["sales_conservation_verified"] is True
        assert report["sales_residual_cents"] == 0

        states_out = report["states"]
        for s_row in states_out:
            seen_us_states.add(str(s_row["state"]))

        mapped_gross_c = sum(int(s["gross_sales_cents"]) for s in states_out)
        mapped_taxable_c = sum(int(s["taxable_sales_cents"]) for s in states_out)
        mapped_orders = sum(int(s["order_count"]) for s in states_out)

        assert mapped_gross_c == int(report["mapped_gross_sales_cents"])
        assert mapped_gross_c + int(report["unmapped_sales_cents"]) == int(
            report["total_gross_sales_cents"]
        )
        assert mapped_taxable_c + int(report["unmapped_taxable_sales_cents"]) == int(
            report["total_taxable_sales_cents"]
        )
        assert mapped_orders + int(report["unmapped_order_count"]) == int(report["total_orders"])
        assert sum(int(s["estimated_exposure_cents"]) for s in states_out) == int(
            report["total_estimated_exposure_cents"]
        )
        assert (
            int(report["triggered_count"])
            + int(report["approaching_count"])
            + int(report["monitor_count"])
            + int(report["registered_count"])
            + int(report["exempt_count"])
            + int(report["safe_count"])
            == int(report["active_state_count"])
            == len(states_out)
        )

        # 3) Registration monotonicity: adding any TRIGGERED state to registered_states drops its
        #    exposure to 0 and strictly reduces (or preserves if 0 taxable) total exposure.
        if report["triggered_states"]:
            monotonicity_checked += 1
            state_by_code = {str(s["state"]): s for s in states_out}
            target_trig = rng.choice(report["triggered_states"])
            prev_state_exposure_c = int(state_by_code[target_trig]["estimated_exposure_cents"])
            prev_total_exposure_c = int(report["total_estimated_exposure_cents"])

            updated_reg = [*registered_states, target_trig]
            updated_reg_snap = copy.deepcopy(updated_reg)
            after_report = audit_economic_nexus(
                orders,
                registered_states=updated_reg,
                approaching_pct=approaching_pct,
                shop=f"Nexus Shop #{trial}",
            )
            assert orders == orders_snap
            assert updated_reg == updated_reg_snap
            assert after_report["sales_conservation_verified"] is True

            after_by_code = {str(s["state"]): s for s in after_report["states"]}
            assert after_by_code[target_trig]["status"] == "REGISTERED"
            assert int(after_by_code[target_trig]["estimated_exposure_cents"]) == 0
            assert target_trig not in after_report["triggered_states"]
            assert int(after_report["total_estimated_exposure_cents"]) == (
                prev_total_exposure_c - prev_state_exposure_c
            )
            if prev_state_exposure_c > 0:
                strict_exposure_drops += 1
                assert int(after_report["total_estimated_exposure_cents"]) < prev_total_exposure_c
            else:
                assert int(after_report["total_estimated_exposure_cents"]) <= prev_total_exposure_c

    assert seen_us_states == set(_ALL_US_STATES)
    assert monotonicity_checked >= 95
    assert strict_exposure_drops >= 90


def test_nexus_monitor_nomad_invariance_and_ny_conjunction_30_trials() -> None:
    rng = random.Random(20260907)

    for trial in range(30):
        # A) NOMAD invariance: arbitrary $1M..$10M sales across AK, DE, MT, NH, OR
        #    ALWAYS yield status EXEMPT_NO_SALES_TAX and exact 0 cents exposure.
        nomad_orders: list[dict[str, Any]] = []
        expected_nomad_gross_c = 0
        expected_nomad_txns = 0
        for code in _NOMAD_STATES:
            gross_c = rng.randint(100_000_000, 1_000_000_000)  # $1,000,000 .. $10,000,000
            txns = rng.randint(500, 50_000)
            expected_nomad_gross_c += gross_c
            expected_nomad_txns += txns
            nomad_orders.append(
                {
                    "state": code,
                    "gross_sales_usd": _cents_to_usd(gross_c),
                    "order_count": txns,
                    "citation": f"[nomad_{trial}:{code}]",
                }
            )

        # Even if caller passes NOMAD states in registered_states on odd trials, they stay EXEMPT.
        nomad_reg = list(_NOMAD_STATES) if trial % 2 == 1 else []
        nomad_snap = copy.deepcopy(nomad_orders)
        nomad_reg_snap = copy.deepcopy(nomad_reg)

        nomad_report = audit_economic_nexus(
            nomad_orders,
            registered_states=nomad_reg,
            shop=f"NOMAD Shop #{trial}",
        )
        assert nomad_orders == nomad_snap
        assert nomad_reg == nomad_reg_snap
        assert nomad_report["sales_conservation_verified"] is True
        assert nomad_report["total_gross_sales_cents"] == expected_nomad_gross_c
        assert nomad_report["total_orders"] == expected_nomad_txns
        assert nomad_report["total_estimated_exposure_cents"] == 0
        assert nomad_report["triggered_states"] == []
        assert nomad_report["registration_queue"] == []
        assert set(nomad_report["exempt_states"]) == set(_NOMAD_STATES)
        for st in nomad_report["states"]:
            assert st["status"] == "EXEMPT_NO_SALES_TAX"
            assert st["threshold_exceeded"] is False
            assert int(st["estimated_exposure_cents"]) == 0
            assert float(st["estimated_exposure_usd"]) == 0.0

        # B) New York SALES_AND_TXNS conjunction invariant ($500,000 AND 100 transactions):
        #    Trial 0 tests exact canonical boundaries ($600k/99, $400k/500, $500k/100);
        #    Trials 1..29 randomize across each of the three conjunction regimes.
        if trial == 0:
            high_sales_low_txns = (600_000.0, 99)
            low_sales_high_txns = (400_000.0, 500)
            both_met = (500_000.0, 100)
        else:
            high_sales_low_txns = (_cents_to_usd(rng.randint(50_000_000, 250_000_000)), rng.randint(1, 99))
            low_sales_high_txns = (_cents_to_usd(rng.randint(1_000_000, 49_999_999)), rng.randint(100, 2500))
            both_met = (_cents_to_usd(rng.randint(50_000_000, 250_000_000)), rng.randint(100, 2500))

        # Case 1: Sales >= $500k but txns < 100 -> MUST stay non-triggered, $0 exposure.
        ny_case1 = [{"state": "NY", "gross_sales_usd": high_sales_low_txns[0], "order_count": high_sales_low_txns[1]}]
        ny_case1_snap = copy.deepcopy(ny_case1)
        rep1 = audit_economic_nexus(ny_case1, shop=f"NY-C1-{trial}")
        assert ny_case1 == ny_case1_snap
        assert rep1["sales_conservation_verified"] is True
        ny1 = rep1["states"][0]
        assert ny1["state"] == "NY"
        assert ny1["rule"] == "SALES_AND_TXNS"
        assert ny1["threshold_exceeded"] is False
        assert ny1["status"] != "TRIGGERED"
        assert int(ny1["estimated_exposure_cents"]) == 0
        assert rep1["triggered_states"] == []

        # Case 2: Sales < $500k but txns >= 100 -> MUST stay non-triggered, $0 exposure.
        ny_case2 = [{"state": "NY", "gross_sales_usd": low_sales_high_txns[0], "order_count": low_sales_high_txns[1]}]
        ny_case2_snap = copy.deepcopy(ny_case2)
        rep2 = audit_economic_nexus(ny_case2, shop=f"NY-C2-{trial}")
        assert ny_case2 == ny_case2_snap
        assert rep2["sales_conservation_verified"] is True
        ny2 = rep2["states"][0]
        assert ny2["threshold_exceeded"] is False
        assert ny2["status"] != "TRIGGERED"
        assert int(ny2["estimated_exposure_cents"]) == 0
        assert rep2["triggered_states"] == []

        # Case 3: Sales >= $500k AND txns >= 100 -> MUST trigger TRIGGERED with positive exposure.
        ny_case3 = [{"state": "NY", "gross_sales_usd": both_met[0], "order_count": both_met[1]}]
        ny_case3_snap = copy.deepcopy(ny_case3)
        rep3 = audit_economic_nexus(ny_case3, shop=f"NY-C3-{trial}")
        assert ny_case3 == ny_case3_snap
        assert rep3["sales_conservation_verified"] is True
        ny3 = rep3["states"][0]
        assert ny3["threshold_exceeded"] is True
        assert ny3["status"] == "TRIGGERED"
        assert int(ny3["estimated_exposure_cents"]) > 0
        assert rep3["triggered_states"] == ["NY"]

        # Registering NY immediately zeros out exposure while preserving exact sales conservation.
        rep3_reg = audit_economic_nexus(ny_case3, registered_states=["NY"], shop=f"NY-C3-{trial}")
        assert ny_case3 == ny_case3_snap
        assert rep3_reg["sales_conservation_verified"] is True
        assert rep3_reg["states"][0]["status"] == "REGISTERED"
        assert int(rep3_reg["total_estimated_exposure_cents"]) == 0


# ---------------------------------------------------------------------------
# 7. Multi-Processor Payout Reconciliation & CPA Clearing Journal (130 trials)
# ---------------------------------------------------------------------------


def test_payout_reconciler_penny_conservation_and_clearing_journal_130_trials() -> None:
    rng = random.Random(20260908)
    assert len(SUPPORTED_PROCESSORS) == 7

    seen_processors: set[str] = set()
    seen_batch_statuses: set[str] = set()
    seen_match_methods: set[str] = set()
    seen_reconcil_statuses: set[str] = set()
    dict_wrapper_trials = 0
    two_arg_trials = 0
    pass2_matches = 0
    unmatched_deposit_trials = 0
    negative_expected_payout_batches = 0

    for trial in range(130):
        if trial == 0:
            # All 7 processors present, all batches cleanly matched (Pass-1 + Pass-2), 0 orphans.
            n_batches = len(SUPPORTED_PROCESSORS)
        elif trial == 1:
            # All batches in transit (empty bank_deposits) -> IN_TRANSIT_ONLY.
            n_batches = 4
        elif trial == 2:
            # Explicit negative expected payouts, split-wire deposit, cents-key batch, short-paid & orphan.
            n_batches = 5
        else:
            n_batches = rng.randint(1, 12)

        batches: list[dict[str, Any]] = []
        bank_deposits: list[dict[str, Any]] = []
        dep_seq = 0

        for b_idx in range(n_batches):
            proc = SUPPORTED_PROCESSORS[(trial + b_idx) % len(SUPPORTED_PROCESSORS)]
            payout_id = f"PAY-T{trial:03d}-{b_idx:02d}"
            settlement_date = f"2026-{(trial % 12) + 1:02d}-{(b_idx % 28) + 1:02d}"
            order_count = rng.randint(0, 250)

            if trial == 0:
                gross_c = rng.randint(80_000, 950_000)
                refunds_c = rng.randint(0, gross_c // 10)
                fees_c = rng.randint(100, gross_c // 12)
                cb_c = rng.choice([0, rng.randint(0, gross_c // 25)])
                ship_c = rng.randint(0, gross_c // 15)
                res_held_c = rng.choice([0, rng.randint(100, gross_c // 15)])
                res_rel_c = rng.choice([0, rng.randint(100, gross_c // 20)])
            elif trial == 2 and b_idx in (0, 1):
                # Force strictly negative expected_payout_cents to verify clearing-journal balance.
                gross_c = rng.randint(5_000, 20_000)
                refunds_c = gross_c + rng.randint(2_500, 15_000)
                fees_c = rng.randint(500, 3_000)
                cb_c = rng.randint(1_000, 8_000)
                ship_c = rng.randint(0, 2_000)
                res_held_c = rng.randint(1_000, 6_000)
                res_rel_c = 0
            else:
                gross_c = rng.choice([0, 1, 999, rng.randint(5_000, 1_500_000)])
                refunds_c = rng.choice([0, rng.randint(0, max(1, gross_c // 4))])
                fees_c = rng.choice([0, rng.randint(0, max(1, gross_c // 5))])
                cb_c = rng.choice([0, 0, rng.randint(0, max(1, gross_c // 6))])
                ship_c = rng.choice([0, rng.randint(0, max(1, gross_c // 8))])
                res_held_c = rng.choice([0, 0, rng.randint(100, max(101, gross_c // 5))])
                res_rel_c = rng.choice([0, 0, rng.randint(100, max(101, gross_c // 6))])

            exp_c = gross_c - refunds_c - fees_c - cb_c - ship_c - res_held_c + res_rel_c
            if exp_c < 0:
                negative_expected_payout_batches += 1

            use_cents_keys = (trial == 2 and b_idx == 2) or (trial == 9)
            batch_row: dict[str, Any] = {
                "payout_id": payout_id,
                "processor": proc,
                "settlement_date": settlement_date,
                "order_count": order_count,
                "citation": f"[payout_{trial}:{b_idx + 2}]",
            }
            if use_cents_keys:
                batch_row["gross_sales_cents"] = gross_c
                batch_row["refunds_cents"] = refunds_c
                batch_row["processor_fees_cents"] = fees_c
                batch_row["chargebacks_cents"] = cb_c
                batch_row["shipping_labels_cents"] = ship_c
                batch_row["reserve_held_cents"] = res_held_c
                batch_row["reserve_released_cents"] = res_rel_c
            else:
                batch_row["gross_sales_usd"] = _cents_to_usd(gross_c)
                batch_row["refunds_usd"] = _cents_to_usd(refunds_c)
                batch_row["processor_fees_usd"] = _cents_to_usd(fees_c)
                batch_row["chargebacks_usd"] = _cents_to_usd(cb_c)
                batch_row["shipping_labels_usd"] = _cents_to_usd(ship_c)
                batch_row["reserve_held_usd"] = _cents_to_usd(res_held_c)
                batch_row["reserve_released_usd"] = _cents_to_usd(res_rel_c)
            batches.append(batch_row)

            # Synthesize bank deposit scenario for this batch.
            dep_date = f"2026-{(trial % 12) + 1:02d}-{min(28, (b_idx % 26) + 2):02d}"
            if trial == 0:
                mode = "pass1_matched" if b_idx % 2 == 0 else "pass2_matched"
            elif trial == 1:
                mode = "missing"
            elif trial == 2:
                if b_idx == 0:
                    mode = "missing"
                elif b_idx == 1:
                    mode = "over_paid"
                elif b_idx == 2:
                    mode = "split_wire"
                elif b_idx == 3:
                    mode = "short_paid"
                else:
                    mode = "pass2_matched"
            else:
                mode = rng.choice(["pass1_matched", "pass2_matched", "short_paid", "over_paid", "missing"])

            # Bank deposit amounts must be non-negative; clamp negative/zero expected modes safely.
            if exp_c < 0 and mode in ("pass1_matched", "pass2_matched", "short_paid", "split_wire"):
                mode = "missing" if b_idx % 2 == 0 else "over_paid"
            elif exp_c == 0 and mode == "short_paid":
                mode = "pass1_matched"

            if mode == "pass1_matched":
                dep_seq += 1
                bank_deposits.append(
                    {
                        "deposit_id": f"DEP-T{trial:03d}-{dep_seq:02d}",
                        "payout_id": payout_id,
                        "processor": proc,
                        "deposit_date": dep_date,
                        "amount_usd": _cents_to_usd(exp_c),
                        "bank_account": "Mercury Operating ****4410",
                        "citation": f"[bank_{trial}:{dep_seq + 1}]",
                    }
                )
            elif mode == "pass2_matched":
                dep_seq += 1
                dep_row: dict[str, Any] = {
                    "deposit_id": f"DEP-T{trial:03d}-{dep_seq:02d}",
                    "processor": proc,
                    "deposit_date": dep_date,
                    "amount_usd": _cents_to_usd(exp_c),
                    "bank_account": "Mercury Operating ****4410",
                    "citation": f"[bank_{trial}:{dep_seq + 1}]",
                }
                if (trial + b_idx) % 2 == 0:
                    dep_row["payout_id"] = None
                bank_deposits.append(dep_row)
            elif mode == "split_wire" and exp_c >= 2:
                part1 = exp_c // 2
                part2 = exp_c - part1
                for part_c in (part1, part2):
                    dep_seq += 1
                    bank_deposits.append(
                        {
                            "deposit_id": f"DEP-T{trial:03d}-{dep_seq:02d}",
                            "payout_id": payout_id,
                            "processor": proc,
                            "deposit_date": dep_date,
                            "amount_cents": part_c,
                            "bank_account": "Mercury Operating ****4410",
                            "citation": f"[bank_{trial}:{dep_seq + 1}]",
                        }
                    )
            elif mode == "short_paid" and exp_c > 0:
                dep_seq += 1
                short_delta = rng.randint(1, exp_c)
                bank_deposits.append(
                    {
                        "deposit_id": f"DEP-T{trial:03d}-{dep_seq:02d}",
                        "payout_id": payout_id,
                        "processor": proc,
                        "deposit_date": dep_date,
                        "amount_usd": _cents_to_usd(exp_c - short_delta),
                        "bank_account": "Mercury Operating ****4410",
                        "citation": f"[bank_{trial}:{dep_seq + 1}]",
                    }
                )
            elif mode == "over_paid":
                dep_seq += 1
                dep_c = 0 if (trial == 2 and b_idx == 1) else max(0, exp_c) + rng.randint(1, 50_000)
                bank_deposits.append(
                    {
                        "deposit_id": f"DEP-T{trial:03d}-{dep_seq:02d}",
                        "payout_id": payout_id,
                        "processor": proc,
                        "deposit_date": dep_date,
                        "amount_usd": _cents_to_usd(dep_c),
                        "bank_account": "Mercury Operating ****4410",
                        "citation": f"[bank_{trial}:{dep_seq + 1}]",
                    }
                )

        # Inject 0..3 orphaned bank deposits on trials >= 2.
        if trial >= 2:
            n_orphans = 2 if trial == 2 else rng.randint(0, 3)
            for o_i in range(n_orphans):
                dep_seq += 1
                orphan_proc = rng.choice(SUPPORTED_PROCESSORS)
                orphan_amt_c = rng.randint(501, 250_003)
                orphan_row: dict[str, Any] = {
                    "deposit_id": f"DEP-ORPH-{trial:03d}-{o_i:02d}",
                    "payout_id": None if o_i % 2 == 0 else f"PAY-UNKNOWN-{trial:03d}-{o_i}",
                    "processor": orphan_proc,
                    "deposit_date": f"2026-{(trial % 12) + 1:02d}-{(o_i % 27) + 1:02d}",
                    "amount_usd": _cents_to_usd(orphan_amt_c),
                    "bank_account": "Mercury Operating ****4410",
                    "citation": f"[bank_orphan_{trial}:{o_i + 1}]",
                }
                bank_deposits.append(orphan_row)

        # Shuffle deposit feed on odd trials to test order-resilience of matching.
        if trial % 2 == 1 and len(bank_deposits) > 1:
            rng.shuffle(bank_deposits)

        batches_snap = copy.deepcopy(batches)
        deposits_snap = copy.deepcopy(bank_deposits)

        # Exercise both two-arg and dict-wrapper call conventions (50% / 50%).
        if trial % 2 == 0:
            two_arg_trials += 1
            report = reconcile_payouts(
                batches,
                bank_deposits,
                shop=f"Payout Shop #{trial}",
            )
            assert batches == batches_snap
            assert bank_deposits == deposits_snap
        else:
            dict_wrapper_trials += 1
            if trial % 6 == 1:
                wrapper: dict[str, Any] = {
                    "shop": f"Payout Shop #{trial}",
                    "settlements": batches,
                    "deposits": bank_deposits,
                }
            else:
                wrapper = {
                    "shop": f"Payout Shop #{trial}",
                    "batches": batches,
                    "bank_deposits": bank_deposits,
                }
            wrapper_snap = copy.deepcopy(wrapper)
            report = reconcile_payouts(wrapper)
            assert wrapper == wrapper_snap
            assert batches == batches_snap
            assert bank_deposits == deposits_snap

        # Track statuses & coverage.
        assert report["status"] in RECONCILIATION_STATUSES
        seen_reconcil_statuses.add(str(report["status"]))
        if trial == 0:
            assert report["status"] == "RECONCILED"
        elif trial == 1:
            assert report["status"] == "IN_TRANSIT_ONLY"

        out_batches = report["batches"]
        out_unmatched = report["unmatched_deposits"]
        assert int(report["batch_count"]) == n_batches == len(out_batches)
        assert int(report["deposit_count"]) == len(bank_deposits)
        assert int(report["unmatched_deposit_count"]) == len(out_unmatched)
        if out_unmatched:
            unmatched_deposit_trials += 1

        assert (
            int(report["matched_count"])
            + int(report["short_paid_count"])
            + int(report["over_paid_count"])
            + int(report["in_transit_count"])
            == n_batches
        )

        # Per-batch exact settlement equation & telemetry tracking.
        for b in out_batches:
            assert b["status"] in BATCH_STATUSES
            seen_processors.add(str(b["processor"]))
            seen_batch_statuses.add(str(b["status"]))
            seen_match_methods.add(str(b["match_method"]))
            if b["match_method"] == "PROCESSOR_AMOUNT":
                pass2_matches += 1
            assert int(b["expected_payout_cents"]) == (
                int(b["gross_sales_cents"])
                - int(b["refunds_cents"])
                - int(b["processor_fees_cents"])
                - int(b["chargebacks_cents"])
                - int(b["shipping_labels_cents"])
                - int(b["reserve_held_cents"])
                + int(b["reserve_released_cents"])
            )
            assert int(b["variance_cents"]) == (
                int(b["bank_deposited_cents"]) - int(b["expected_payout_cents"])
            )
            assert int(b["reserve_net_held_cents"]) == (
                int(b["reserve_held_cents"]) - int(b["reserve_released_cents"])
            )

        # 1) All 4 penny conservation identities (0c drift).
        assert report["reconciliation_conservation_verified"] is True
        sum_batch_expected_c = sum(int(b["expected_payout_cents"]) for b in out_batches)
        sum_batch_deposited_c = sum(int(b["bank_deposited_cents"]) for b in out_batches)
        sum_batch_variance_c = sum(int(b["variance_cents"]) for b in out_batches)
        sum_unmatched_c = sum(int(u["amount_cents"]) for u in out_unmatched)

        assert sum_unmatched_c == int(report["unmatched_deposits_cents"])
        assert sum_batch_deposited_c == int(report["matched_bank_deposited_cents"])
        assert sum_batch_expected_c == int(report["total_expected_payout_cents"])
        assert sum_batch_deposited_c + int(report["unmatched_deposits_cents"]) == int(
            report["total_bank_deposited_cents"]
        )
        assert int(report["total_bank_deposited_cents"]) - int(
            report["total_expected_payout_cents"]
        ) == int(report["net_variance_cents"])
        assert sum_batch_variance_c + int(report["unmatched_deposits_cents"]) == int(
            report["net_variance_cents"]
        )
        assert int(report["total_expected_payout_cents"]) == (
            int(report["total_gross_sales_cents"])
            - int(report["total_refunds_cents"])
            - int(report["total_processor_fees_cents"])
            - int(report["total_chargebacks_cents"])
            - int(report["total_shipping_labels_cents"])
            - int(report["total_reserve_held_cents"])
            + int(report["total_reserve_released_cents"])
        )

        # 2) Exact balanced CPA clearing-account double-entry journal.
        assert report["clearing_journal_balanced"] is True
        journal = report["clearing_journal"]
        assert journal["balanced"] is True
        assert int(journal["imbalance_cents"]) == 0
        assert int(journal["debits_cents"]) == int(journal["credits_cents"])
        assert int(journal["total_debits_cents"]) == int(journal["debits_cents"])
        assert int(journal["total_credits_cents"]) == int(journal["credits_cents"])

        entries = journal["entries"]
        assert len(entries) == int(journal["entry_count"])
        assert sum(int(e["debit_cents"]) for e in entries) == int(journal["debits_cents"])
        assert sum(int(e["credit_cents"]) for e in entries) == int(journal["credits_cents"])
        for entry in entries:
            assert entry["account_code"] in CLEARING_CHART_OF_ACCOUNTS
            dr_c = int(entry["debit_cents"])
            cr_c = int(entry["credit_cents"])
            assert dr_c >= 0 and cr_c >= 0
            assert (dr_c > 0) != (cr_c > 0)

        # 3) Exact per-processor `by_processor` rollup conservation.
        by_proc = report["by_processor"]
        assert sum(int(p["gross_sales_cents"]) for p in by_proc) == int(
            report["total_gross_sales_cents"]
        )
        assert sum(int(p["expected_payout_cents"]) for p in by_proc) == int(
            report["total_expected_payout_cents"]
        )
        assert sum(int(p["bank_deposited_cents"]) for p in by_proc) == int(
            report["total_bank_deposited_cents"]
        )
        assert sum(int(p["in_transit_cents"]) for p in by_proc) == int(
            report["total_in_transit_cents"]
        )
        assert sum(int(p["unmatched_deposits_cents"]) for p in by_proc) == int(
            report["unmatched_deposits_cents"]
        )
        assert sum(int(p["variance_cents"]) for p in by_proc) == int(report["net_variance_cents"])
        assert sum(int(p["refunds_cents"]) for p in by_proc) == int(report["total_refunds_cents"])
        assert sum(int(p["processor_fees_cents"]) for p in by_proc) == int(
            report["total_processor_fees_cents"]
        )
        assert sum(int(p["chargebacks_cents"]) for p in by_proc) == int(
            report["total_chargebacks_cents"]
        )
        assert sum(int(p["shipping_labels_cents"]) for p in by_proc) == int(
            report["total_shipping_labels_cents"]
        )
        assert sum(int(p["reserve_held_cents"]) for p in by_proc) == int(
            report["total_reserve_held_cents"]
        )
        assert sum(int(p["reserve_released_cents"]) for p in by_proc) == int(
            report["total_reserve_released_cents"]
        )
        assert sum(int(p["reserve_net_held_cents"]) for p in by_proc) == int(
            report["total_reserve_net_held_cents"]
        )
        assert sum(int(p["batch_count"]) for p in by_proc) == int(report["batch_count"])
        assert sum(int(p["order_count"]) for p in by_proc) == int(report["total_order_count"])
        assert sum(int(p["unmatched_deposit_count"]) for p in by_proc) == int(
            report["unmatched_deposit_count"]
        )

    assert seen_processors == set(SUPPORTED_PROCESSORS)
    assert seen_batch_statuses == set(BATCH_STATUSES)
    assert {"EXACT_PAYOUT_ID", "PROCESSOR_AMOUNT", "UNMATCHED"} <= seen_match_methods
    assert {"RECONCILED", "IN_TRANSIT_ONLY", "DISCREPANCY_FOUND"} <= seen_reconcil_statuses
    assert dict_wrapper_trials == 65
    assert two_arg_trials == 65
    assert pass2_matches >= 30
    assert unmatched_deposit_trials >= 60
    assert negative_expected_payout_batches >= 2


# ---------------------------------------------------------------------------
# 8. Chargeback Shield: Loss Conservation, Zero-PII & VAMP/ECP Monotonicity (130 trials)
# ---------------------------------------------------------------------------


def test_chargeback_shield_loss_conservation_pii_and_vamp_monotonicity_130_trials() -> None:
    rng = random.Random(20260909)

    seen_reason_codes: set[str] = set()
    seen_dispute_statuses: set[str] = set()
    seen_visa_statuses: set[str] = set()
    seen_mc_statuses: set[str] = set()
    seen_overall_statuses: set[str] = set()
    render_samples_checked = 0
    wrapper_trials = 0
    flagged_customers_seen = 0
    strict_bps_increases = 0
    strict_visa_headroom_drops = 0
    strict_mc_headroom_drops = 0

    for trial in range(130):
        # Cover exact boundaries on trials 0..2 and full randomized space on trials 3..129.
        if trial == 0:
            target_orders = 10
            n_returns = 0
            n_chargebacks = 0
            dispute_fee_usd = 0.0
        elif trial == 1:
            target_orders = 600
            n_returns = 12
            n_chargebacks = 4  # 4/600 = 67 bps -> Visa EARLY_WARNING, Mastercard COMPLIANT
            dispute_fee_usd = 35.0
        elif trial == 2:
            target_orders = 100
            n_returns = 8
            n_chargebacks = 0  # Serial returner -> RETURN_ABUSE_ALERT
            dispute_fee_usd = 15.0
        else:
            target_orders = rng.randint(10, 600)
            n_returns = rng.randint(0, 25)
            n_chargebacks = rng.randint(0, 12)
            dispute_fee_usd = _cents_to_usd(rng.randint(0, 3500))

        # Build synthetic customer PII pool with distinctive canary domain & names.
        n_customers = rng.randint(4, 10)
        customers: list[tuple[str, str]] = [
            (f"customer_{trial}_{j}@pii-canary.example", f"PiiCanary Buyer {trial}-{j}")
            for j in range(n_customers)
        ]
        injected_pii: list[str] = []
        for email, cname in customers:
            injected_pii.append(email)
            injected_pii.append(cname)

        events: list[dict[str, Any]] = []

        # 1) Emit itemized + bulk ORDER events summing to exact target_orders in [10, 600].
        itemized_orders = min(target_orders, rng.randint(4, min(target_orders, 12)))
        for o_i in range(itemized_orders):
            c_email, c_name = customers[o_i % n_customers]
            sku = _CHARGEBACK_SKUS[(trial + o_i) % len(_CHARGEBACK_SKUS)]
            amt_c = rng.randint(1_500, 35_000)
            events.append(
                {
                    "event_id": f"ORD-{trial:03d}-{o_i:02d}",
                    "event_type": "ORDER",
                    "order_count": 1,
                    "amount_usd": _cents_to_usd(amt_c),
                    "sku": sku,
                    "customer_email": c_email,
                    "customer_name": c_name,
                    "reason_code": "",
                    "dispute_status": "",
                    "has_avs_match": True,
                    "has_delivery_proof": True,
                    "citation": f"[orders_{trial}:{o_i + 1}]",
                }
            )

        rem_orders = target_orders - itemized_orders
        if rem_orders > 0:
            n_bulk = rng.randint(1, min(4, rem_orders))
            for b_i in range(n_bulk):
                chunk = rem_orders if b_i == n_bulk - 1 else rng.randint(1, rem_orders - (n_bulk - 1 - b_i))
                rem_orders -= chunk
                sku = _CHARGEBACK_SKUS[(trial + b_i) % len(_CHARGEBACK_SKUS)]
                unit_c = rng.randint(2_000, 18_000)
                bulk_email, bulk_name = customers[0] if b_i == 0 else ("", "")
                events.append(
                    {
                        "event_id": f"ORD-BULK-{trial:03d}-{b_i:02d}",
                        "event_type": "ORDER",
                        "order_count": chunk,
                        "amount_usd": _cents_to_usd(unit_c * chunk),
                        "sku": sku,
                        "customer_email": bulk_email,
                        "customer_name": bulk_name,
                        "reason_code": "",
                        "dispute_status": "",
                        "has_avs_match": True,
                        "has_delivery_proof": True,
                        "citation": f"[orders_bulk_{trial}:{b_i + 1}]",
                    }
                )

        # 2) Emit RETURN events (0..25) across all REASON_CODES with injected PII.
        for r_i in range(n_returns):
            # Bias serial returns onto customer 0 on trial 2 and even trials to trigger risk clusters.
            if trial == 2 or (trial % 2 == 0 and r_i < 4):
                c_email, c_name = customers[0]
            else:
                c_email, c_name = customers[rng.randrange(n_customers)]
            reason = REASON_CODES[(trial + r_i) % len(REASON_CODES)]
            seen_reason_codes.add(reason)
            sku = _CHARGEBACK_SKUS[(trial + r_i) % len(_CHARGEBACK_SKUS)]
            ret_amt_c = rng.randint(500, 25_000)
            cite = (
                f"[orders_{trial}:{c_email}:{r_i + 1}]"
                if (trial % 15 == 0 and r_i == 0)
                else f"[returns_{trial}:{r_i + 1}]"
            )
            ret_row: dict[str, Any] = {
                "event_id": f"RET-{trial:03d}-{r_i:02d}",
                "event_type": "RETURN",
                "order_count": 1,
                "amount_usd": _cents_to_usd(ret_amt_c),
                "sku": sku,
                "customer_email": c_email,
                "customer_name": c_name,
                "reason_code": reason,
                "dispute_status": "",
                "has_avs_match": True,
                "has_delivery_proof": True,
                "citation": cite,
            }
            if trial % 15 == 0 and r_i == 0:
                ret_row["metadata"] = {"buyer_email": c_email, "cardholder_name": c_name}
            events.append(ret_row)

        # 3) Emit CHARGEBACK events (0..12) across all REASON_CODES & OPEN/WON/LOST statuses.
        for c_i in range(n_chargebacks):
            c_email, c_name = customers[(c_i + 1) % n_customers]
            reason = (
                REASON_CODES[(trial + c_i) % len(REASON_CODES)]
                if c_i < 2
                else rng.choice(REASON_CODES)
            )
            d_status = (
                DISPUTE_STATUSES[(trial + c_i) % len(DISPUTE_STATUSES)]
                if c_i < 2
                else rng.choice(DISPUTE_STATUSES)
            )
            seen_reason_codes.add(reason)
            seen_dispute_statuses.add(d_status)
            cb_amt_c = rng.randint(500, 45_000)
            cb_row: dict[str, Any] = {
                "event_id": f"CB-{trial:03d}-{c_i:02d}",
                "event_type": "CHARGEBACK",
                "order_count": 1,
                "sku": _CHARGEBACK_SKUS[(trial + c_i) % len(_CHARGEBACK_SKUS)],
                "customer_email": c_email,
                "customer_name": c_name,
                "reason_code": reason,
                "dispute_status": d_status,
                "has_avs_match": bool(rng.getrandbits(1)),
                "has_delivery_proof": bool(rng.getrandbits(1)),
                "citation": f"[disputes_{trial}:{c_i + 1}]",
            }
            if trial == 7:
                cb_row["amount_cents"] = cb_amt_c
            else:
                cb_row["amount_usd"] = _cents_to_usd(cb_amt_c)
            events.append(cb_row)

        use_wrapper = trial % 4 == 0
        payload: list[dict[str, Any]] | dict[str, Any]
        if use_wrapper:
            wrapper_trials += 1
            payload = {"shop": f"Shield Shop #{trial}", "events": events}
        else:
            payload = events

        payload_snap = copy.deepcopy(payload)
        events_snap = copy.deepcopy(events)
        salt = f"omni-salt-{trial % 7}"

        report = audit_chargeback_shield(
            payload,
            dispute_fee_usd=dispute_fee_usd,
            salt=salt,
            shop=f"Shield Shop #{trial}",
        )

        # 1) Exact copy.deepcopy non-mutation of input events.
        assert payload == payload_snap
        assert events == events_snap

        # Track status coverage.
        assert report["visa_vamp_status"] in VISA_VAMP_STATUSES
        assert report["mastercard_ecp_status"] in MASTERCARD_ECP_STATUSES
        assert report["overall_status"] in OVERALL_STATUSES
        seen_visa_statuses.add(str(report["visa_vamp_status"]))
        seen_mc_statuses.add(str(report["mastercard_ecp_status"]))
        seen_overall_statuses.add(str(report["overall_status"]))
        if int(report["flagged_customer_count"]) > 0:
            flagged_customers_seen += 1

        # 2) Exact integer-cent combined-loss conservation.
        assert report["loss_conservation_verified"] is True
        assert int(report["total_orders"]) == target_orders
        assert int(report["return_count"]) == n_returns
        assert int(report["chargeback_count"]) == n_chargebacks
        assert (
            int(report["open_chargeback_count"])
            + int(report["won_chargeback_count"])
            + int(report["lost_chargeback_count"])
            == n_chargebacks
        )
        assert int(report["chargeback_fee_cents"]) == (
            int(report["chargeback_count"]) * int(report["dispute_fee_cents"])
        )
        assert int(report["total_chargeback_loss_cents"]) == (
            int(report["chargeback_principal_cents"]) + int(report["chargeback_fee_cents"])
        )
        assert (
            int(report["return_amount_cents"])
            + int(report["chargeback_principal_cents"])
            + int(report["chargeback_fee_cents"])
            == int(report["total_combined_loss_cents"])
        )
        assert len(report["representment_queue"]) == int(report["open_chargeback_count"])
        assert sum(int(q["recoverable_cents"]) for q in report["representment_queue"]) == int(
            report["recoverable_open_cents"]
        )

        # Exact SKU radar & reason-code breakdown conservation.
        assert sum(int(s["order_count"]) for s in report["sku_defect_radar"]) == target_orders
        assert sum(int(s["gross_sales_cents"]) for s in report["sku_defect_radar"]) == int(
            report["gross_sales_cents"]
        )
        assert sum(int(s["return_amount_cents"]) for s in report["sku_defect_radar"]) == int(
            report["return_amount_cents"]
        )
        assert sum(int(s["combined_loss_cents"]) for s in report["sku_defect_radar"]) == int(
            report["total_combined_loss_cents"]
        )
        assert sum(int(r["combined_loss_cents"]) for r in report["reason_code_breakdown"]) == int(
            report["total_combined_loss_cents"]
        )

        assert int(report["disputes_until_visa_breach"]) >= 0
        assert int(report["disputes_until_mastercard_breach"]) >= 0

        # 3) Zero-PII-Leak Cryptographic Invariant across JSON + sampled Terminal/Markdown outputs.
        assert report["pii_redacted"] is True
        report_json = json.dumps(report, sort_keys=True)
        report_json_lower = report_json.lower()
        assert "pii-canary.example" not in report_json_lower
        assert "piicanary" not in report_json_lower
        for pii_tok in injected_pii:
            assert pii_tok.lower() not in report_json_lower

        for item in (*report["representment_queue"], *report["flagged_customers"]):
            chash = str(item["customer_hash"])
            assert chash.startswith("cust_")
            assert len(chash) == 17
            assert set(chash[5:]) <= _HEX_CHARS

        if trial % 10 == 0:
            render_samples_checked += 1
            report_snap = copy.deepcopy(report)
            term_out = render_chargeback_terminal(report)
            md_out = render_chargeback_markdown(report)
            assert report == report_snap

            term_lower = term_out.lower()
            md_lower = md_out.lower()
            assert "pii-canary.example" not in term_lower
            assert "piicanary" not in term_lower
            assert "pii-canary.example" not in md_lower
            assert "piicanary" not in md_lower
            for pii_tok in injected_pii:
                assert pii_tok.lower() not in term_lower
                assert pii_tok.lower() not in md_lower

        # 4) Visa VAMP / Mastercard ECP Monotonicity under +1 OPEN chargeback injection.
        extra_email = f"customer_{trial}_extra@pii-canary.example"
        extra_name = f"PiiCanary Extra {trial}"
        extra_cb_c = rng.randint(1_000, 35_000)
        extra_cb: dict[str, Any] = {
            "event_id": f"CB-EXTRA-{trial:03d}",
            "event_type": "CHARGEBACK",
            "order_count": 1,
            "amount_usd": _cents_to_usd(extra_cb_c),
            "sku": _CHARGEBACK_SKUS[trial % len(_CHARGEBACK_SKUS)],
            "customer_email": extra_email,
            "customer_name": extra_name,
            "reason_code": REASON_CODES[trial % len(REASON_CODES)],
            "dispute_status": "OPEN",
            "has_avs_match": True,
            "has_delivery_proof": bool(trial % 2 == 0),
            "citation": f"[disputes_extra_{trial}:1]",
        }
        augmented_events = [*copy.deepcopy(events), extra_cb]
        augmented_payload: list[dict[str, Any]] | dict[str, Any] = (
            {"shop": f"Shield Shop #{trial}", "events": augmented_events}
            if use_wrapper
            else augmented_events
        )
        augmented_snap = copy.deepcopy(augmented_payload)

        after = audit_chargeback_shield(
            augmented_payload,
            dispute_fee_usd=dispute_fee_usd,
            salt=salt,
            shop=f"Shield Shop #{trial}",
        )
        assert augmented_payload == augmented_snap
        assert after["loss_conservation_verified"] is True
        assert after["pii_redacted"] is True

        after_json_lower = json.dumps(after, sort_keys=True).lower()
        assert "pii-canary.example" not in after_json_lower
        assert "piicanary" not in after_json_lower
        assert extra_email.lower() not in after_json_lower
        assert extra_name.lower() not in after_json_lower

        assert int(after["total_orders"]) == int(report["total_orders"])
        assert int(after["chargeback_count"]) == int(report["chargeback_count"]) + 1
        assert int(after["open_chargeback_count"]) == int(report["open_chargeback_count"]) + 1

        # Dispute rate monotonically increases or preserves; headroom monotonically decreases or preserves (>= 0).
        assert int(after["dispute_rate_bps"]) >= int(report["dispute_rate_bps"])
        assert float(after["dispute_rate_pct"]) >= float(report["dispute_rate_pct"])
        assert 0 <= int(after["disputes_until_visa_breach"]) <= int(
            report["disputes_until_visa_breach"]
        )
        assert 0 <= int(after["disputes_until_mastercard_breach"]) <= int(
            report["disputes_until_mastercard_breach"]
        )
        assert int(after["disputes_until_visa_breach"]) == max(
            0, int(report["disputes_until_visa_breach"]) - 1
        )
        assert int(after["disputes_until_mastercard_breach"]) == max(
            0, int(report["disputes_until_mastercard_breach"]) - 1
        )
        assert (
            _VISA_STATUS_RANK[str(after["visa_vamp_status"])]
            >= _VISA_STATUS_RANK[str(report["visa_vamp_status"])]
        )
        assert (
            _MC_STATUS_RANK[str(after["mastercard_ecp_status"])]
            >= _MC_STATUS_RANK[str(report["mastercard_ecp_status"])]
        )

        # Exact integer-cent loss & open-recoverable increment under +1 OPEN chargeback.
        expected_delta_c = extra_cb_c + int(report["dispute_fee_cents"])
        assert (
            int(after["total_combined_loss_cents"]) - int(report["total_combined_loss_cents"])
            == expected_delta_c
        )
        assert (
            int(after["recoverable_open_cents"]) - int(report["recoverable_open_cents"])
            == expected_delta_c
        )

        if int(after["dispute_rate_bps"]) > int(report["dispute_rate_bps"]):
            strict_bps_increases += 1
        if int(after["disputes_until_visa_breach"]) < int(report["disputes_until_visa_breach"]):
            strict_visa_headroom_drops += 1
        if int(after["disputes_until_mastercard_breach"]) < int(
            report["disputes_until_mastercard_breach"]
        ):
            strict_mc_headroom_drops += 1

    assert seen_reason_codes == set(REASON_CODES)
    assert seen_dispute_statuses == set(DISPUTE_STATUSES)
    assert {"COMPLIANT", "EARLY_WARNING", "BREACH", "EXCESSIVE"} <= seen_visa_statuses
    assert {"COMPLIANT", "BREACH", "EXCESSIVE"} <= seen_mc_statuses
    assert {"HEALTHY", "RETURN_ABUSE_ALERT", "EARLY_WARNING", "NETWORK_BREACH"} <= (
        seen_overall_statuses
    )
    assert render_samples_checked == 13
    assert wrapper_trials >= 30
    assert flagged_customers_seen >= 20
    assert strict_bps_increases == 130
    assert strict_visa_headroom_drops >= 20
    assert strict_mc_headroom_drops >= 20
