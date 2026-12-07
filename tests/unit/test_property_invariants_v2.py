"""Full-Platform Deterministic Algebraic Property & Fuzz Invariant Suite (v2.3–v2.7).

Stdlib-only, seedable (`random.Random(seed)`) property-based fuzz suite proving
820+ randomized algebraic, cryptographic, privacy, accounting, and optimization
invariants across Omni-One's v2.3–v2.7 deterministic engines in < 5 seconds:

1. **FX Multi-Currency Identity** (150 close trials + 50 cross-rate/JPY trials):
   - Covers all 12 `SUPPORTED_CURRENCIES` (including zero-decimal `JPY`), uniform
     and mixed cross-border modes, SKU P&L rows, and sensitivity matrices.
   - `identity_verified is True`, `identity_residual_minor == 0`, exact
     `true_profit_minor == gmv_minor - fees_minor - shipping_minor - cogs_minor`.
2. **Fee Auditor Exact Recovery** (120 trials):
   - Random clean multi-channel orders across all 8 `DEFAULT_FEE_SCHEDULES`
     channels yield `$0.00` overcharge (`status == "CLEAN"`).
   - Injecting exact random penny overcharge `+$X` on any channel recovers exact
     `$X` penny-for-penny with `status == "OVERCHARGED"` and ready dispute tickets.
3. **Portfolio Merkle Consolidation Invariants** (80 trials):
   - **Permutation invariance**: shuffling child shop order yields the exact
     identical 64-hex `portfolio_merkle_root`.
   - **Intercompany elimination profit invariance**: eliminating `$E` reduces
     consolidated GMV and COGS by exact `$E` while leaving `true_profit` unchanged
     (`net_profit_impact_minor == 0`).
   - **1-cent tamper sensitivity**: flipping 1 minor unit in ANY child leaf fails
     `verify_portfolio_rollup()` 100% of the time.
4. **Cash Runway Conservation & Monotonicity** (120 trials):
   - Exact per-day and horizon-wide integer-cent conservation across randomized
     opening cash, bills, POs, payout lags, and 15–60d horizons (`conservation_verified is True`).
   - Monotonicity: `NET30 >= NET15 >= SPLIT_50_50 >= NET0` trough balances.
   - Solvency bound: reducing `opening_cash_usd` by `max_safe_owner_draw_today_usd`
     keeps the new trough `>= safety_buffer_usd - 0.01` (exact cents `>= buffer`).
5. **Cohort Retention Zero-PII & Conservation** (80 trials):
   - Random customer emails and names NEVER leak anywhere in JSON, terminal, or
     Markdown outputs (`pii_redacted is True`).
   - Exact partition conservation across RFM segments, monthly cohorts, first vs.
     repeat GMV, and win-back opportunity totals.
6. **IRS 1099-K / Schedule C & 1040-ES Penny Conservation** (120 trials):
   - Random positive and net-loss multi-close rollups verify
     `reconciliation_verified is True`, `residual_cents == 0`, exact 4-quarter
     Form 1040-ES voucher cent conservation, and `$0.00` estimated tax on net loss.
7. **Pricing Optimizer Non-Regression & Bundle Savings** (100 trials):
   - Randomized profitable and underwater SKUs with elasticities in `[-3.5, -1.15]`:
     non-regression (`projected_daily_profit_usd >= current_daily_profit_usd - 0.01`)
     on every profitable SKU, underwater SKUs strictly above `break_even_price_usd`,
     and strictly positive 2-pack & 3-pack shipping savings whenever shipping > 0.
"""
from __future__ import annotations

import copy
import json
import random
import re
from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal
from typing import Any

from omni_one.core.proof import build_close_proof, canonical_json, hash_leaf
from omni_one.packs.cash_runway import (
    SUPPORTED_SUPPLIER_TERMS,
    simulate_cash_runway,
)
from omni_one.packs.cohort_ltv import (
    RFM_SEGMENTS,
    analyze_customer_cohorts,
    render_cohort_markdown,
    render_cohort_terminal,
)
from omni_one.packs.fee_auditor import (
    DEFAULT_FEE_SCHEDULES,
    audit_marketplace_fees,
)
from omni_one.packs.fx_normalize import (
    DEFAULT_FX_RATES_TO_USD,
    SUPPORTED_CURRENCIES,
    convert_money,
    cross_rate,
    normalize_close_currency,
)
from omni_one.packs.portfolio_consolidator import (
    consolidate_portfolio,
    verify_portfolio_rollup,
)
from omni_one.packs.pricing_optimizer import optimize_sku_pricing
from omni_one.packs.tax_season import reconcile_1099k_schedule_c

_HEX_CHARS = frozenset("0123456789abcdef")
_EMAIL_RE = re.compile(r"[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}")
_ALL_CURRENCIES: tuple[str, ...] = tuple(SUPPORTED_CURRENCIES.keys())
_ALL_CHANNELS: tuple[str, ...] = tuple(DEFAULT_FEE_SCHEDULES.keys())
_CENT = Decimal("0.01")
_HUNDRED = Decimal(100)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _dec_to_cents(value: Decimal) -> int:
    return int(value.quantize(_CENT, rounding=ROUND_HALF_UP) * _HUNDRED)


def _cents_to_usd(cents: int) -> float:
    return float(Decimal(cents) / _HUNDRED)


def _random_money_amount(rng: random.Random, currency: str, *, allow_negative: bool = False) -> Any:
    """Generate a realistic monetary amount appropriate for `currency` (incl. JPY & HALF_UP edges)."""
    decimals = int(SUPPORTED_CURRENCIES[currency]["decimals"])
    if decimals == 0:
        lo = -500_000 if allow_negative else 0
        return rng.randint(lo, 2_500_000)
    if rng.random() < 0.15:
        return rng.choice([0.0, 0.005, 19.995, 2.675, 123.455, "999.995"])
    lo_f = -2_500.0 if allow_negative else 0.0
    return round(rng.uniform(lo_f, 25_000.0), 2)


def _random_fx_rates_override(rng: random.Random) -> dict[str, str] | None:
    """Optionally synthesize a deterministic positive Decimal FX rate override dict."""
    if rng.random() < 0.45:
        return None
    override: dict[str, str] = {}
    sample_ccys = rng.sample([c for c in _ALL_CURRENCIES if c != "USD"], k=rng.randint(1, 5))
    for ccy in sample_ccys:
        base_rate = Decimal(DEFAULT_FX_RATES_TO_USD[ccy])
        jitter = Decimal(str(round(rng.uniform(0.85, 1.15), 4)))
        new_rate = (base_rate * jitter).quantize(Decimal("0.000001"), rounding=ROUND_HALF_UP)
        if new_rate <= 0:
            new_rate = Decimal("0.000100")
        override[ccy] = format(new_rate, "f")
    return override


def _scheduled_fee_cents(channel: str, gmv_cents: int) -> int:
    sched = DEFAULT_FEE_SCHEDULES[channel]
    rate_pct = Decimal(str(sched["rate_pct"]))
    fixed_usd = Decimal(str(sched["fixed_usd"]))
    gmv_dec = Decimal(gmv_cents) / _HUNDRED
    expected_dec = (gmv_dec * rate_pct / _HUNDRED) + fixed_usd
    return _dec_to_cents(expected_dec)


# ---------------------------------------------------------------------------
# 1. FX Multi-Currency Identity (150 close trials + 50 cross-rate/JPY trials)
# ---------------------------------------------------------------------------


def test_fx_multi_currency_identity_150_trials() -> None:
    rng = random.Random(20260701)
    assert len(_ALL_CURRENCIES) == 12
    assert SUPPORTED_CURRENCIES["JPY"]["decimals"] == 0

    seen_base: set[str] = set()
    seen_source: set[str] = set()

    for idx in range(150):
        # Guarantee uniform coverage across all 12 currencies (including zero-decimal JPY).
        if idx < 24:
            base_ccy = _ALL_CURRENCIES[idx % 12]
            src_ccy = _ALL_CURRENCIES[(idx * 5 + 3) % 12]
        elif idx < 36:
            # Explicit JPY-as-base and JPY-as-source edge trials.
            base_ccy = "JPY" if idx % 2 == 0 else _ALL_CURRENCIES[idx % 12]
            src_ccy = _ALL_CURRENCIES[(idx + 1) % 12] if idx % 2 == 0 else "JPY"
        else:
            base_ccy = rng.choice(_ALL_CURRENCIES)
            src_ccy = rng.choice(_ALL_CURRENCIES)

        seen_base.add(base_ccy)
        seen_source.add(src_ccy)

        mixed_mode = idx % 3 == 0
        comp_ccy: dict[str, str] | None = None
        if mixed_mode:
            comp_ccy = {
                "gmv": rng.choice(_ALL_CURRENCIES),
                "fees": rng.choice(_ALL_CURRENCIES),
                "shipping": rng.choice(_ALL_CURRENCIES),
                "cogs": "JPY" if idx % 6 == 0 else rng.choice(_ALL_CURRENCIES),
            }
            seen_source.update(comp_ccy.values())

        gmv_ccy = comp_ccy["gmv"] if comp_ccy else src_ccy
        fees_ccy = comp_ccy["fees"] if comp_ccy else src_ccy
        ship_ccy = comp_ccy["shipping"] if comp_ccy else src_ccy
        cogs_ccy = comp_ccy["cogs"] if comp_ccy else src_ccy

        zero_close = idx % 17 == 0
        if zero_close:
            gmv_val: Any = 0.0
            fees_val: Any = 0.0
            ship_val: Any = 0.0
            cogs_val: Any = 0.0
        else:
            gmv_val = _random_money_amount(rng, gmv_ccy, allow_negative=(idx % 13 == 0))
            fees_val = _random_money_amount(rng, fees_ccy, allow_negative=(idx % 19 == 0))
            ship_val = _random_money_amount(rng, ship_ccy)
            cogs_val = _random_money_amount(rng, cogs_ccy)

        skus = [
            {
                "product": f"SKU-{idx}-{s_i}",
                "sku_norm": f"sku_{idx}_{s_i}",
                "units_sold": rng.randint(1, 50),
                "gmv": _random_money_amount(rng, gmv_ccy),
                "fees": _random_money_amount(rng, fees_ccy),
                "shipping": _random_money_amount(rng, ship_ccy),
                "cogs": _random_money_amount(rng, cogs_ccy),
            }
            for s_i in range(rng.randint(1, 3))
        ]

        close: dict[str, Any] = {
            "shop": f"FX Shop #{idx}",
            "date": f"2026-{(idx % 12) + 1:02d}-{(idx % 28) + 1:02d}",
            "kpis": {
                "gmv": gmv_val,
                "fees": fees_val,
                "shipping": ship_val,
                "cogs": cogs_val,
                "orders": rng.randint(0, 250),
                "money_at_risk_usd": _random_money_amount(rng, gmv_ccy),
            },
            "sku_pnl": skus,
        }
        rates = _random_fx_rates_override(rng)

        close_snap = copy.deepcopy(close)
        comp_snap = copy.deepcopy(comp_ccy)
        rates_snap = copy.deepcopy(rates)

        report = normalize_close_currency(
            close,
            base_currency=base_ccy,
            source_currency=src_ccy,
            component_currencies=comp_ccy,
            rates=rates,
        )

        # Pure-sidecar immutability.
        assert close == close_snap
        assert comp_ccy == comp_snap
        assert rates == rates_snap

        # Exact minor-unit P&L identity with zero residual.
        assert report["identity_verified"] is True
        assert report["identity_residual_minor"] == 0

        nk = report["normalized_kpis"]
        mu = nk["minor_units"]
        assert isinstance(mu["gmv"], int)
        assert isinstance(mu["fees"], int)
        assert isinstance(mu["shipping"], int)
        assert isinstance(mu["cogs"], int)
        assert isinstance(mu["true_profit"], int)

        assert mu["net"] == mu["gmv"] - mu["fees"] - mu["shipping"]
        assert mu["true_profit"] == mu["gmv"] - mu["fees"] - mu["shipping"] - mu["cogs"]

        expected_decimals = 0 if base_ccy == "JPY" else 2
        assert report["base_decimals"] == expected_decimals
        assert nk["decimals"] == expected_decimals
        if base_ccy == "JPY":
            assert nk["true_profit"] == float(mu["true_profit"])
            assert "." not in nk["formatted"]["true_profit"]

        # Every normalized SKU satisfies exact minor-unit identity.
        assert len(report["sku_pnl"]) == len(skus)
        for sku_out in report["sku_pnl"]:
            assert sku_out["identity_verified"] is True
            sm = sku_out["minor_units"]
            assert sm["true_profit"] == sm["gmv"] - sm["fees"] - sm["shipping"] - sm["cogs"]

        # 0.0% sensitivity shock must exactly match baseline minor-unit profit.
        base_shock_rows = [r for r in report["sensitivity_matrix"] if r["shock_pct"] == 0.0]
        assert len(base_shock_rows) == 1
        assert base_shock_rows[0]["true_profit_minor"] == mu["true_profit"]
        assert base_shock_rows[0]["profit_delta_minor"] == 0

    assert seen_base == set(_ALL_CURRENCIES)
    assert seen_source == set(_ALL_CURRENCIES)


def test_fx_cross_rate_identity_and_jpy_zero_decimal_50_trials() -> None:
    rng = random.Random(202607011)
    for idx in range(50):
        ccy = _ALL_CURRENCIES[idx % 12]
        rates = _random_fx_rates_override(rng)
        assert cross_rate(ccy, ccy, rates=rates) == Decimal(1)

        # Round-trip same-currency convert_money preserves exact minor units.
        amt = _random_money_amount(rng, ccy, allow_negative=(idx % 5 == 0))
        same = convert_money(amt, ccy, ccy, rates=rates)
        assert same["rate"] == 1.0
        assert same["decimals"] == SUPPORTED_CURRENCIES[ccy]["decimals"]

        # Converting any currency into zero-decimal JPY produces integer yen with no decimal point.
        to_jpy = convert_money(amt, ccy, "JPY", rates=rates)
        assert to_jpy["decimals"] == 0
        assert isinstance(to_jpy["minor_units"], int)
        assert to_jpy["converted_amount"] == float(to_jpy["minor_units"])
        assert "." not in to_jpy["formatted"]


# ---------------------------------------------------------------------------
# 2. Fee Auditor Exact Recovery (120 trials)
# ---------------------------------------------------------------------------


def test_fee_auditor_exact_recovery_120_trials() -> None:
    rng = random.Random(20260702)
    assert len(_ALL_CHANNELS) == 8
    seen_channels: set[str] = set()

    for trial in range(120):
        primary_ch = _ALL_CHANNELS[trial % len(_ALL_CHANNELS)]
        seen_channels.add(primary_ch)

        n_orders = rng.randint(4, 10)
        order_channels = [primary_ch] + [rng.choice(_ALL_CHANNELS) for _ in range(n_orders - 1)]
        seen_channels.update(order_channels)

        clean_events: list[dict[str, Any]] = []
        order_gmvs_cents: list[int] = []
        order_expected_fees_cents: list[int] = []

        for idx, ch in enumerate(order_channels):
            gmv_cents = rng.randint(1500, 45000)  # $15.00 .. $450.00
            exp_fee_cents = _scheduled_fee_cents(ch, gmv_cents)
            order_gmvs_cents.append(gmv_cents)
            order_expected_fees_cents.append(exp_fee_cents)

            clean_events.append(
                {
                    "timestamp": f"2026-10-{(idx % 28) + 1:02d}T12:00:00Z",
                    "source": "orders" if idx % 3 != 0 else "payout",
                    "entity_id": f"order:{ch}:T{trial}-{idx}",
                    "value": _cents_to_usd(gmv_cents),
                    "metadata": {
                        "channel": ch,
                        "order_id": f"ORD-{trial}-{idx}",
                        "product": f"Item {idx}",
                        "gmv": _cents_to_usd(gmv_cents),
                        "fees": _cents_to_usd(exp_fee_cents),
                        "source_file": f"{ch}_orders.csv",
                        "line": idx + 2,
                        "shop": f"Audit Shop #{trial}",
                    },
                }
            )

        clean_snap = copy.deepcopy(clean_events)

        # 1) Clean orders yield exact $0.00 overcharge under BOTH default and zero tolerances.
        clean_default = audit_marketplace_fees(clean_events, shop=f"Audit Shop #{trial}")
        clean_strict = audit_marketplace_fees(
            clean_events,
            tolerance_usd=0.0,
            tolerance_bps=0,
            shop=f"Audit Shop #{trial}",
        )
        assert clean_events == clean_snap

        for rep in (clean_default, clean_strict):
            assert rep["status"] == "CLEAN"
            assert rep["orders_audited"] == n_orders
            assert rep["overcharged_orders"] == 0
            assert rep["total_overcharge_cents"] == 0
            assert rep["total_overcharge_usd"] == 0.0
            assert rep["overcharges"] == []
            assert rep["dispute_tickets"] == {}

        # 2) Inject exact random penny overcharge +$X on 1..3 orders; verify penny-for-penny recovery.
        overcharged_events = copy.deepcopy(clean_events)
        strict_mode = trial % 2 == 1
        n_inject = rng.randint(1, min(3, n_orders))
        target_indices = rng.sample(range(n_orders), k=n_inject)
        # Always include index 0 (primary_ch) so all 8 channels are directly tested for recovery.
        if 0 not in target_indices:
            target_indices[0] = 0

        expected_total_overcharge_cents = 0
        expected_by_channel: dict[str, int] = {}

        for ti in target_indices:
            ch = order_channels[ti]
            gmv_c = order_gmvs_cents[ti]
            if strict_mode:
                # Arbitrary exact penny overcharge starting from +$0.01 (1 cent).
                inject_cents = rng.choice([1, 2, 5, 7, 13, rng.randint(1, 15000)])
            else:
                # Default tolerance (>$0.05 and >=25 bps): guarantee clean exceedance above both.
                min_bps_cents = (gmv_c * 35) // 10_000 + 10
                inject_cents = rng.randint(max(10, min_bps_cents), max(25, min_bps_cents) + 8000)

            new_fee_cents = order_expected_fees_cents[ti] + inject_cents
            overcharged_events[ti]["metadata"]["fees"] = _cents_to_usd(new_fee_cents)
            expected_total_overcharge_cents += inject_cents
            expected_by_channel[ch] = expected_by_channel.get(ch, 0) + inject_cents

        ov_snap = copy.deepcopy(overcharged_events)
        if strict_mode:
            ov_report = audit_marketplace_fees(
                overcharged_events,
                tolerance_usd=0.0,
                tolerance_bps=0,
                shop=f"Audit Shop #{trial}",
            )
        else:
            ov_report = audit_marketplace_fees(
                overcharged_events,
                shop=f"Audit Shop #{trial}",
            )

        assert overcharged_events == ov_snap
        assert ov_report["status"] == "OVERCHARGED"
        assert ov_report["overcharged_orders"] == len(target_indices)
        assert ov_report["total_overcharge_cents"] == expected_total_overcharge_cents
        assert ov_report["total_overcharge_usd"] == _cents_to_usd(expected_total_overcharge_cents)
        assert sum(item["overcharge_cents"] for item in ov_report["overcharges"]) == (
            expected_total_overcharge_cents
        )

        for ch, ch_ov_cents in expected_by_channel.items():
            assert ov_report["by_channel"][ch]["overcharge_cents"] == ch_ov_cents
            assert ov_report["by_channel"][ch]["overcharge_usd"] == _cents_to_usd(ch_ov_cents)
            assert ch in ov_report["dispute_tickets"]
            claim_str = f"${Decimal(ch_ov_cents) / _HUNDRED:.2f}"
            assert claim_str in ov_report["dispute_tickets"][ch]

    assert seen_channels == set(_ALL_CHANNELS)


# ---------------------------------------------------------------------------
# 3. Portfolio Merkle Consolidation Invariants (80 trials)
# ---------------------------------------------------------------------------


def _build_random_portfolio_shops(
    rng: random.Random,
    trial: int,
    k_shops: int,
) -> list[dict[str, Any]]:
    shops: list[dict[str, Any]] = []
    for s_idx in range(k_shops):
        ccy = _ALL_CURRENCIES[(trial * 3 + s_idx) % len(_ALL_CURRENCIES)]
        gmv = _random_money_amount(rng, ccy)
        fees = _random_money_amount(rng, ccy)
        shipping = _random_money_amount(rng, ccy)
        cogs = _random_money_amount(rng, ccy)
        shop_name = f"Sub-{trial:02d}-{chr(65 + s_idx)}"
        close_doc: dict[str, Any] = {
            "shop": shop_name,
            "date": f"2026-10-{(s_idx % 28) + 1:02d}",
            "kpis": {
                "gmv": float(gmv),
                "fees": float(fees),
                "shipping": float(shipping),
                "cogs": float(cogs),
                "orders": rng.randint(1, 150),
                "money_at_risk_usd": 0.0,
            },
        }
        proof = build_close_proof(close_doc)
        shops.append(
            {
                "shop": shop_name,
                "currency": ccy,
                "close": close_doc,
                "proof": proof,
            }
        )
    return shops


def test_portfolio_merkle_consolidation_invariants_80_trials() -> None:
    rng = random.Random(20260703)

    for trial in range(80):
        k_shops = rng.randint(2, 6)
        base_ccy = _ALL_CURRENCIES[trial % len(_ALL_CURRENCIES)]
        rates = _random_fx_rates_override(rng)
        shops = _build_random_portfolio_shops(rng, trial, k_shops)

        # Build a non-trivial permutation of `shops`.
        shuffled_shops = list(shops)
        rng.shuffle(shuffled_shops)
        if shuffled_shops == shops:
            shuffled_shops.reverse()

        # Build 1..2 intercompany eliminations in base currency (exact minor units).
        base_dec = int(SUPPORTED_CURRENCIES[base_ccy]["decimals"])
        n_elims = rng.randint(1, 2)
        elims: list[dict[str, Any]] = []
        expected_elim_minor = 0
        for e_i in range(n_elims):
            if base_dec == 0:
                amt_minor = rng.randint(100, 50_000)
                amt_val: Any = amt_minor
            else:
                amt_minor = rng.randint(100, 250_000)
                amt_val = _cents_to_usd(amt_minor)
            expected_elim_minor += amt_minor
            elims.append(
                {
                    "from_shop": shops[0]["shop"],
                    "to_shop": shops[-1]["shop"],
                    "amount": amt_val,
                    "currency": base_ccy,
                    "memo": f"Internal transfer #{e_i + 1}",
                }
            )

        shops_snap = copy.deepcopy(shops)
        elims_snap = copy.deepcopy(elims)

        r_base = consolidate_portfolio(
            shops,
            base_currency=base_ccy,
            rates=rates,
            intercompany_eliminations=None,
            include_ledger=False,
            portfolio_name=f"HoldCo #{trial}",
        )
        r_elim = consolidate_portfolio(
            shops,
            base_currency=base_ccy,
            rates=rates,
            intercompany_eliminations=elims,
            include_ledger=(trial % 4 == 0),
            portfolio_name=f"HoldCo #{trial}",
        )
        r_shuf = consolidate_portfolio(
            shuffled_shops,
            base_currency=base_ccy,
            rates=rates,
            intercompany_eliminations=elims,
            include_ledger=False,
            portfolio_name=f"HoldCo #{trial}",
        )

        # Pure-sidecar immutability.
        assert shops == shops_snap
        assert elims == elims_snap

        # 1) Permutation invariance: identical 64-hex portfolio_merkle_root.
        root = r_elim["portfolio_merkle_root"]
        assert len(root) == 64
        assert set(root) <= _HEX_CHARS
        assert root == r_shuf["portfolio_merkle_root"]
        assert root == r_base["portfolio_merkle_root"]
        assert r_elim["consolidated_kpis"]["minor_units"] == r_shuf["consolidated_kpis"]["minor_units"]
        assert r_elim["identity_verified"] is True
        assert r_elim["identity_residual_minor"] == 0

        # Independent verifier passes on untampered rollups.
        assert verify_portfolio_rollup(r_base)["verified"] is True
        assert verify_portfolio_rollup(r_elim)["verified"] is True
        assert verify_portfolio_rollup(r_shuf)["verified"] is True

        # 2) Intercompany elimination profit invariance: exact -$E on GMV & COGS, 0 profit impact.
        base_mu = r_base["consolidated_kpis"]["minor_units"]
        elim_mu = r_elim["consolidated_kpis"]["minor_units"]
        assert r_elim["intercompany_eliminations"]["total_amount_base_minor"] == expected_elim_minor
        assert r_elim["intercompany_eliminations"]["net_profit_impact_minor"] == 0
        assert elim_mu["gmv"] == base_mu["gmv"] - expected_elim_minor
        assert elim_mu["cogs"] == base_mu["cogs"] - expected_elim_minor
        assert elim_mu["fees"] == base_mu["fees"]
        assert elim_mu["shipping"] == base_mu["shipping"]
        assert elim_mu["true_profit"] == base_mu["true_profit"]
        assert r_elim["consolidated_kpis"]["true_profit"] == r_base["consolidated_kpis"]["true_profit"]

        # 3) 1-cent (1-minor-unit) tamper sensitivity on EVERY child leaf fails 100% of the time.
        leaves = r_elim["portfolio_leaves"]
        assert len(leaves) == k_shops
        for leaf_idx in range(k_shops):
            delta = 1 if (trial + leaf_idx) % 2 == 0 else -1
            tampered = dict(r_elim)
            tampered_leaves = [dict(lf) for lf in leaves]
            tampered_leaves[leaf_idx]["true_profit_base_minor"] = (
                int(tampered_leaves[leaf_idx]["true_profit_base_minor"]) + delta
            )
            tampered["portfolio_leaves"] = tampered_leaves

            v_res = verify_portfolio_rollup(tampered)
            assert v_res["verified"] is False
            assert v_res["failed_checks"]

            # Even if an attacker also recomputes leaf_hash to match the tampered profit,
            # the frozen RFC-6962 portfolio_merkle_root rejects the forgery 100% of the time.
            forged_leaf = dict(tampered_leaves[leaf_idx])
            forged_payload = {
                "shop": forged_leaf["shop"],
                "currency": forged_leaf["currency"],
                "close_digest": forged_leaf["close_digest"],
                "evidence_root": forged_leaf["evidence_root"],
                "inputs_root": forged_leaf["inputs_root"],
                "chain_hash": forged_leaf["chain_hash"],
                "true_profit_base_minor": forged_leaf["true_profit_base_minor"],
            }
            forged_leaf["leaf_hash"] = hash_leaf(canonical_json(forged_payload))
            forged_leaves = [dict(lf) for lf in leaves]
            forged_leaves[leaf_idx] = forged_leaf
            forged_report = dict(r_elim)
            forged_report["portfolio_leaves"] = forged_leaves

            f_res = verify_portfolio_rollup(forged_report)
            assert f_res["verified"] is False
            assert "portfolio_merkle_root" in f_res["failed_checks"]


# ---------------------------------------------------------------------------
# 4. Cash Runway Conservation & Monotonicity (120 trials)
# ---------------------------------------------------------------------------


def test_cash_runway_conservation_monotonicity_and_solvency_120_trials() -> None:
    rng = random.Random(20260704)
    solvency_drawn_checked = 0
    zero_draw_checked = 0

    for trial in range(120):
        horizon_days = rng.randint(15, 60)
        payout_lag_days = rng.randint(0, 14)
        terms = SUPPORTED_SUPPLIER_TERMS[trial % len(SUPPORTED_SUPPLIER_TERMS)]

        gmv_cents = rng.randint(5000, 250_000)  # $50 .. $2,500/day
        fees_cents = rng.randint(0, gmv_cents // 4)
        ship_cents = rng.randint(0, gmv_cents // 5)
        cogs_cents = rng.randint(0, gmv_cents // 2)
        profit_cents = gmv_cents - fees_cents - ship_cents - cogs_cents

        # Include odd-cent POs to stress SPLIT_50_50 exact cent conservation.
        po_cents = rng.randint(101, 400_000)
        if trial % 4 == 0 and po_cents % 2 == 0:
            po_cents += 1

        close_doc: dict[str, Any] = {
            "shop": f"Runway Shop #{trial}",
            "date": f"2026-{(trial % 12) + 1:02d}-{(trial % 28) + 1:02d}",
            "kpis": {
                "gmv": _cents_to_usd(gmv_cents),
                "fees": _cents_to_usd(fees_cents),
                "shipping": _cents_to_usd(ship_cents),
                "cogs": _cents_to_usd(cogs_cents),
                "true_profit": _cents_to_usd(profit_cents),
            },
            "reorder_sheet": [
                {
                    "product": "Core SKU",
                    "reorder_qty": 20,
                    "est_cost_usd": _cents_to_usd(po_cents),
                }
            ],
        }

        n_bills = rng.randint(0, 5)
        fixed_bills = [
            {
                "name": f"Bill #{b_i + 1}",
                "day": rng.randint(1, horizon_days),
                "amount_usd": _cents_to_usd(rng.randint(500, 120_000)),
            }
            for b_i in range(n_bills)
        ]

        # Mix comfortable (positive safe draw) and tight/squeeze opening cash regimes.
        opening_cash_cents = (
            rng.randint(-50_000, 150_000) if trial % 3 == 0 else rng.randint(250_000, 1_500_000)
        )

        safety_buffer_cents = rng.randint(0, 200_000)
        q_tax_day = None if trial % 5 == 0 else rng.randint(1, horizon_days)
        tax_reserve = {
            "sales_tax_escrow_usd": _cents_to_usd(rng.randint(0, 15_000)),
            "income_tax_reserve_usd": _cents_to_usd(rng.randint(0, 25_000)),
        }

        close_snap = copy.deepcopy(close_doc)
        bills_snap = copy.deepcopy(fixed_bills)
        tax_snap = copy.deepcopy(tax_reserve)

        report = simulate_cash_runway(
            close_doc,
            opening_cash_usd=_cents_to_usd(opening_cash_cents),
            horizon_days=horizon_days,
            payout_lag_days=payout_lag_days,
            supplier_terms=terms,
            fixed_bills=fixed_bills,
            tax_reserve=tax_reserve,
            quarterly_tax_day=q_tax_day,
            safety_buffer_usd=_cents_to_usd(safety_buffer_cents),
        )

        # Pure-sidecar immutability.
        assert close_doc == close_snap
        assert fixed_bills == bills_snap
        assert tax_reserve == tax_snap

        # 1) Exact per-day and global integer-cent conservation.
        assert report["conservation_verified"] is True
        ledger = report["daily_ledger"]
        assert len(ledger) == horizon_days
        assert ledger[0]["opening_cents"] == opening_cash_cents

        for i, row in enumerate(ledger):
            expected_closing = (
                row["opening_cents"]
                + row["inflows_cents"]
                - row["po_outflows_cents"]
                - row["bills_outflows_cents"]
                - row["tax_outflows_cents"]
            )
            assert row["closing_cents"] == expected_closing
            if i > 0:
                assert row["opening_cents"] == ledger[i - 1]["closing_cents"]

        totals = report["totals"]
        assert (
            opening_cash_cents
            + totals["total_inflows_cents"]
            - totals["total_po_outflows_cents"]
            - totals["total_bills_outflows_cents"]
            - totals["total_tax_outflows_cents"]
            == report["ending_balance_cents"]
        )
        assert ledger[-1]["closing_cents"] == report["ending_balance_cents"]
        assert min(r["closing_cents"] for r in ledger) == report["trough_balance_cents"]

        # Exact cent conservation on SPLIT_50_50 schedules (horizon_days >= 15 guarantees both legs hit).
        if terms == "SPLIT_50_50":
            assert totals["total_po_outflows_cents"] == po_cents

        # 2) Monotonicity across supplier terms: NET30 >= NET15 >= SPLIT_50_50 >= NET0.
        wif = report["what_if_terms"]
        assert wif["NET30"]["trough_balance_cents"] >= wif["NET15"]["trough_balance_cents"]
        assert wif["NET15"]["trough_balance_cents"] >= wif["SPLIT_50_50"]["trough_balance_cents"]
        assert wif["SPLIT_50_50"]["trough_balance_cents"] >= wif["NET0"]["trough_balance_cents"]
        assert wif["NET30"]["trough_balance_usd"] >= wif["NET15"]["trough_balance_usd"]
        assert wif["NET15"]["trough_balance_usd"] >= wif["NET0"]["trough_balance_usd"]

        # 3) Solvency bound for max_safe_owner_draw_today_usd.
        draw_cents = report["max_safe_owner_draw_today_cents"]
        draw_usd = report["max_safe_owner_draw_today_usd"]
        if report["trough_balance_cents"] < safety_buffer_cents or opening_cash_cents < safety_buffer_cents:
            zero_draw_checked += 1
            assert draw_cents == 0
            assert draw_usd == 0.0
        else:
            if draw_cents > 0:
                solvency_drawn_checked += 1
            new_opening_cents = opening_cash_cents - draw_cents
            after_draw = simulate_cash_runway(
                close_doc,
                opening_cash_usd=_cents_to_usd(new_opening_cents),
                horizon_days=horizon_days,
                payout_lag_days=payout_lag_days,
                supplier_terms=terms,
                fixed_bills=fixed_bills,
                tax_reserve=tax_reserve,
                quarterly_tax_day=q_tax_day,
                safety_buffer_usd=_cents_to_usd(safety_buffer_cents),
            )
            assert after_draw["conservation_verified"] is True
            assert after_draw["trough_balance_cents"] >= safety_buffer_cents
            assert after_draw["trough_balance_usd"] >= _cents_to_usd(safety_buffer_cents) - 0.01
            assert after_draw["max_safe_owner_draw_today_cents"] == 0

    assert solvency_drawn_checked >= 50
    assert zero_draw_checked >= 20


# ---------------------------------------------------------------------------
# 5. Cohort Retention Zero-PII & Conservation (80 trials)
# ---------------------------------------------------------------------------

_FIRST_NAMES: tuple[str, ...] = (
    "Aurelia",
    "Kenji",
    "Mateo",
    "Nadia",
    "Priya",
    "Bastien",
    "Freya",
    "Darius",
    "Yuki",
    "Soraya",
    "Callum",
    "Zelma",
)
_LAST_NAMES: tuple[str, ...] = (
    "Lindqvist",
    "Watanabe",
    "Castellanos",
    "Benali",
    "Subramanian",
    "Beauregard",
    "Kowalski",
    "Okafor",
    "Vandenberg",
    "Solberg",
    "Alvarez",
    "Petrova",
)
_PRODUCT_POOL: tuple[str, ...] = (
    "Ceramic Mug",
    "Linen Apron",
    "Beeswax Candle",
    "Olive Wood Board",
    "Stoneware Pitcher",
    "Botanical Print",
)


def test_cohort_retention_zero_pii_and_conservation_80_trials() -> None:
    rng = random.Random(20260705)
    base_date = date(2026, 4, 1)

    for trial in range(80):
        n_customers = 0 if trial == 0 else rng.randint(3, 18)
        pii_emails: list[str] = []
        pii_names: list[str] = []
        events: list[dict[str, Any]] = []
        line_no = 1

        for c_idx in range(n_customers):
            first = _FIRST_NAMES[(trial + c_idx) % len(_FIRST_NAMES)]
            last = _LAST_NAMES[(trial * 3 + c_idx) % len(_LAST_NAMES)]
            full_name = f"{first} {last} #{trial:02d}{c_idx:02d}"
            email = f"{first.lower()}.{last.lower()}.{trial}_{c_idx}@buyer-priv.example"
            pii_names.append(full_name)
            pii_emails.append(email)

            n_orders = rng.randint(1, 5)
            day_offset = rng.randint(0, 150)
            for o_i in range(n_orders):
                order_dt = base_date + timedelta(days=day_offset)
                day_offset += rng.randint(1, 35)
                line_no += 1

                gmv_cents = rng.randint(1200, 35000)
                fees_cents = rng.randint(50, gmv_cents // 5)
                ship_cents = rng.randint(0, 1500)
                product = rng.choice(_PRODUCT_POOL)

                # Deliberately embed raw PII in product/citation on some rows to verify scrubbing.
                if (trial + c_idx + o_i) % 9 == 0:
                    product_field = f"{product} for {full_name} ({email})"
                    cite_field = f"[shopify_orders.csv:{line_no}] buyer {email}"
                else:
                    product_field = product
                    cite_field = f"[shopify_orders.csv:{line_no}] {product}"

                events.append(
                    {
                        "timestamp": f"{order_dt.isoformat()}T14:30:00Z",
                        "source": "orders",
                        "entity_id": f"order:shopify:{trial}-{c_idx}-{o_i}",
                        "value": _cents_to_usd(gmv_cents),
                        "metadata": {
                            "channel": "shopify" if o_i % 2 == 0 else "etsy",
                            "order_id": f"CH-{trial}-{c_idx}-{o_i}",
                            "date": order_dt.isoformat(),
                            "customer_email": email,
                            "customer_name": full_name,
                            "product": product_field,
                            "gmv": _cents_to_usd(gmv_cents),
                            "fees": _cents_to_usd(fees_cents),
                            "shipping": _cents_to_usd(ship_cents),
                            "source_file": "shopify_orders.csv",
                            "line": line_no,
                            "citation": cite_field,
                        },
                    }
                )

        events_snap = copy.deepcopy(events)
        ref_date_str = "2026-11-30"
        report = analyze_customer_cohorts(
            events,
            cac_usd=round(rng.uniform(5.0, 45.0), 2),
            reference_date=ref_date_str,
            cogs_fallback_pct=round(rng.uniform(15.0, 45.0), 1),
            shop=f"Cohort Shop #{trial}",
        )
        assert events == events_snap

        # 1) Zero-PII across JSON, terminal, and Markdown outputs.
        assert report["pii_redacted"] is True
        json_text = json.dumps(report, ensure_ascii=False)
        term_text = render_cohort_terminal(report)
        md_text = render_cohort_markdown(report)

        for rendered in (json_text, term_text, md_text):
            assert _EMAIL_RE.search(rendered) is None
            lowered = rendered.lower()
            for raw_email in pii_emails:
                assert raw_email.lower() not in lowered
            for raw_name in pii_names:
                assert raw_name.lower() not in lowered

        for target in report["winback_targets"]:
            chash = str(target["customer_hash"])
            assert chash.startswith("cust_") and len(chash) == 17

        # 2) Exact partition conservation across segments, cohorts, repeat GMV, and win-back.
        segments = report["segments"]
        assert tuple(segments.keys()) == RFM_SEGMENTS

        seg_cust_sum = sum(int(seg["customer_count"]) for seg in segments.values())
        seg_orders_sum = sum(int(seg["total_orders"]) for seg in segments.values())
        seg_gmv_usd_sum = sum(float(seg["gmv_usd"]) for seg in segments.values())
        seg_gmv_cents_sum = sum(int(seg["gmv_cents"]) for seg in segments.values())

        assert seg_cust_sum == report["total_customers"] == n_customers
        assert seg_orders_sum == report["total_orders"]
        assert abs(seg_gmv_usd_sum - float(report["total_gmv_usd"])) <= 0.01

        cohort_cust_sum = sum(int(c["cohort_size"]) for c in report["cohorts"])
        cohort_orders_sum = sum(int(c["total_orders"]) for c in report["cohorts"])
        cohort_gmv_cents_sum = sum(int(c["total_gmv_cents"]) for c in report["cohorts"])

        assert cohort_cust_sum == report["total_customers"]
        assert cohort_orders_sum == report["total_orders"]
        assert cohort_gmv_cents_sum == seg_gmv_cents_sum

        assert (
            abs(
                (float(report["first_order_gmv_usd"]) + float(report["repeat_gmv_usd"]))
                - float(report["total_gmv_usd"])
            )
            <= 0.01
        )
        winback_sum = sum(float(w["estimated_winback_usd"]) for w in report["winback_targets"])
        assert abs(winback_sum - float(report["total_winback_opportunity_usd"])) <= 0.01


# ---------------------------------------------------------------------------
# 6. IRS 1099-K / Schedule C & 1040-ES Penny Conservation (120 trials)
# ---------------------------------------------------------------------------


def test_tax_season_1099k_schedule_c_and_1040es_120_trials() -> None:
    rng = random.Random(20260706)
    net_loss_seen = 0
    positive_profit_seen = 0
    mod4_seen: set[int] = set()

    for trial in range(120):
        n_closes = rng.randint(1, 6)
        force_net_loss = trial % 3 == 0
        closes: list[dict[str, Any]] = []

        for c_i in range(n_closes):
            if force_net_loss:
                gmv_c = rng.randint(0, 200_000)
                fees_c = rng.randint(10_000, 80_000)
                ship_c = rng.randint(10_000, 80_000)
                cogs_c = gmv_c + rng.randint(50_000, 200_000)
            else:
                gmv_c = rng.randint(150_000, 1_500_000)
                fees_c = rng.randint(0, gmv_c // 8)
                ship_c = rng.randint(0, gmv_c // 10)
                cogs_c = rng.randint(0, gmv_c // 3)

            closes.append(
                {
                    "shop": f"Tax Shop #{trial}",
                    "date": f"2026-{((trial + c_i) % 12) + 1:02d}-{((c_i * 5) % 28) + 1:02d}",
                    "kpis": {
                        "gmv": _cents_to_usd(gmv_c),
                        "fees": _cents_to_usd(fees_c),
                        "shipping": _cents_to_usd(ship_c),
                        "cogs": _cents_to_usd(cogs_c),
                        "orders": rng.randint(1, 300),
                    },
                }
            )

        sales_tax_c = rng.randint(0, 150_000)
        returns_c = rng.randint(0, 80_000)
        home_office_c = rng.randint(0, 150_000)
        other_deductions = [
            {
                "name": f"Expense #{d_i + 1}",
                "category": "software",
                "amount_usd": _cents_to_usd(rng.randint(100, 60_000)),
            }
            for d_i in range(rng.randint(0, 3))
        ]

        recorded_gmv_c = sum(_dec_to_cents(Decimal(str(c["kpis"]["gmv"]))) for c in closes)
        expected_1099k_c = recorded_gmv_c + sales_tax_c + returns_c
        # Vary 1099-K input: None (auto), exact match, slight variance, or explicit mismatch.
        mode_1099k = trial % 4
        if mode_1099k == 0:
            gross_1099k_arg: float | None = None
        elif mode_1099k == 1:
            gross_1099k_arg = _cents_to_usd(expected_1099k_c)
        elif mode_1099k == 2:
            gross_1099k_arg = _cents_to_usd(expected_1099k_c + rng.randint(200, 40_000))
        else:
            gross_1099k_arg = _cents_to_usd(max(0, expected_1099k_c - rng.randint(200, 40_000)))

        fed_pct = round(rng.uniform(10.0, 37.0), 2)
        state_pct = round(rng.uniform(0.0, 13.3), 2)
        vault_usd = _cents_to_usd(rng.randint(0, 500_000))

        closes_snap = copy.deepcopy(closes)
        deduct_snap = copy.deepcopy(other_deductions)

        report = reconcile_1099k_schedule_c(
            closes,
            form_1099k_gross_usd=gross_1099k_arg,
            tax_year=2026,
            sales_tax_passthrough_usd=_cents_to_usd(sales_tax_c),
            returns_allowances_usd=_cents_to_usd(returns_c),
            other_deductions=other_deductions,
            home_office_usd=_cents_to_usd(home_office_c),
            federal_marginal_pct=fed_pct,
            state_tax_pct=state_pct,
            tax_vault_balance_usd=vault_usd,
        )

        # Pure-sidecar immutability.
        assert closes == closes_snap
        assert other_deductions == deduct_snap

        # 1) Exact Schedule C algebraic conservation (residual == 0 cents).
        assert report["reconciliation_verified"] is True
        assert report["residual_cents"] == 0
        sc = report["schedule_c"]
        assert sc["reconciliation_verified"] is True
        assert sc["residual_cents"] == 0

        recomputed_line31 = (
            sc["line_1_gross_receipts_cents"]
            - sc["line_2_returns_allowances_cents"]
            - sc["sales_tax_passthrough_cents"]
            - sc["line_4_cogs_cents"]
            - sc["line_10_commissions_fees_cents"]
            - sc["line_27a_shipping_postage_cents"]
            - sc["line_27b_other_deductions_cents"]
            - sc["line_30_home_office_cents"]
        )
        assert recomputed_line31 == sc["line_31_net_profit_cents"]

        # 2) Exact 4-quarter Form 1040-ES penny conservation & <= 1-cent fairness spread.
        vouchers = report["quarterly_vouchers"]
        assert len(vouchers) == 4
        v_cents = [int(v["amount_cents"]) for v in vouchers]
        total_tax_cents = int(report["tax_estimate"]["total_estimated_tax_cents"])
        assert sum(v_cents) == total_tax_cents
        assert report["quarterly_vouchers_sum_cents"] == total_tax_cents
        assert max(v_cents) - min(v_cents) <= 1

        # 3) Net-loss implies $0.00 estimated tax across SE, federal, state, and all 4 vouchers.
        if sc["line_31_net_profit_cents"] <= 0:
            net_loss_seen += 1
            assert total_tax_cents == 0
            assert report["total_estimated_tax_usd"] == 0.0
            assert report["tax_estimate"]["self_employment_tax_cents"] == 0
            assert report["tax_estimate"]["federal_income_tax_cents"] == 0
            assert report["tax_estimate"]["state_income_tax_cents"] == 0
            assert v_cents == [0, 0, 0, 0]
            assert report["vault"]["vault_status"] == "NO_TAX_DUE"
        else:
            positive_profit_seen += 1
            mod4_seen.add(total_tax_cents % 4)
            assert total_tax_cents > 0

    assert net_loss_seen >= 30
    assert positive_profit_seen >= 60
    assert mod4_seen == {0, 1, 2, 3}


# ---------------------------------------------------------------------------
# 7. Pricing Optimizer Non-Regression & Bundle Savings (100 trials)
# ---------------------------------------------------------------------------


def test_pricing_optimizer_non_regression_and_bundle_savings_100_trials() -> None:
    rng = random.Random(20260707)
    underwater_checked = 0
    profitable_checked = 0

    for trial in range(100):
        default_e = round(rng.uniform(-3.5, -1.15), 2)
        fixed_tx_fee = round(rng.choice([0.0, 0.10, 0.30, 0.45, 0.49]), 2)
        max_inc = round(rng.uniform(10.0, 35.0), 1)
        max_cut = round(rng.uniform(5.0, 25.0), 1)
        min_floor = round(rng.uniform(10.0, 30.0), 1)
        target_margin = round(rng.uniform(max(35.0, min_floor + 10.0), 65.0), 1)

        sku_rows: list[dict[str, Any]] = []
        elasticity_by_sku: dict[str, float] = {}
        expected_shipping_positive: dict[str, bool] = {}

        # Always include 2 profitable SKUs and 1 underwater SKU per trial.
        for s_i in range(3):
            is_underwater_seed = s_i == 2
            units = rng.randint(2, 40)
            unit_cogs = round(rng.uniform(4.0, 35.0), 2)
            unit_shipping = 0.0 if (trial % 10 == 0 and s_i == 0) else round(rng.uniform(1.5, 11.0), 2)
            fee_rate = round(rng.uniform(0.029, 0.15), 4)
            break_even_est = (unit_cogs + unit_shipping + fixed_tx_fee) / (1.0 - fee_rate)

            if is_underwater_seed:
                # Strictly underwater price (< break-even).
                price = round(max(1.0, break_even_est * rng.uniform(0.55, 0.92)), 2)
            else:
                # Strictly profitable price (comfortably > break-even).
                price = round(break_even_est * rng.uniform(1.25, 2.40) + 1.0, 2)

            gmv = round(price * units, 2)
            fees = round(gmv * fee_rate, 2)
            shipping_total = round(unit_shipping * units, 2)
            cogs_total = round(unit_cogs * units, 2)

            sku_key = f"sku_{trial}_{s_i}"
            sku_rows.append(
                {
                    "sku": sku_key,
                    "sku_norm": sku_key,
                    "product": f"Product {trial}-{s_i}",
                    "units_sold": units,
                    "daily_velocity": round(rng.uniform(0.5, 15.0), 2),
                    "gmv": gmv,
                    "fees": fees,
                    "shipping": shipping_total,
                    "cogs": cogs_total,
                    "unit_cogs": unit_cogs,
                    "unit_shipping": unit_shipping,
                    "variable_fee_rate": fee_rate,
                    "citation": f"[orders.csv:{s_i + 2}]",
                }
            )
            if s_i == 1:
                elasticity_by_sku[sku_key] = round(rng.uniform(-3.5, -1.15), 2)
            expected_shipping_positive[sku_key] = unit_shipping > 0.0

        close_doc: dict[str, Any] = {
            "shop": f"Pricing Shop #{trial}",
            "date": "2026-10-15",
            "sku_pnl": sku_rows,
        }
        close_snap = copy.deepcopy(close_doc)
        e_snap = copy.deepcopy(elasticity_by_sku)

        report = optimize_sku_pricing(
            close_doc,
            target_margin_pct=target_margin,
            min_margin_floor_pct=min_floor,
            default_elasticity=default_e,
            elasticity_by_sku=elasticity_by_sku,
            max_price_increase_pct=max_inc,
            max_price_cut_pct=max_cut,
            fixed_tx_fee_usd=fixed_tx_fee,
            bundle_2pack_discount_pct=round(rng.uniform(5.0, 12.0), 1),
            bundle_3pack_discount_pct=round(rng.uniform(8.0, 18.0), 1),
        )

        # Pure-sidecar immutability.
        assert close_doc == close_snap
        assert elasticity_by_sku == e_snap

        skus_out = report["skus"]
        assert len(skus_out) == 3
        assert (
            report["underwater_count"]
            + report["raise_candidates"]
            + report["trim_candidates"]
            + report["hold_optimal_count"]
            == report["sku_count"]
        )

        for entry in skus_out:
            sku_key = str(entry["sku"])
            action = str(entry["recommended_action"])
            cur_profit = float(entry["current_daily_profit_usd"])
            proj_profit = float(entry["projected_daily_profit_usd"])
            opt_price = float(entry["optimal_price_usd"])
            be_price = float(entry["break_even_price_usd"])

            if action == "FIX_UNDERWATER":
                underwater_checked += 1
                # Underwater SKUs MUST always be recommended strictly above break-even.
                assert opt_price > be_price
                assert float(entry["optimal_unit_profit_usd"]) >= 0.0
            else:
                profitable_checked += 1
                # Profitable SKUs MUST satisfy non-regression guarantee.
                assert proj_profit >= cur_profit - 0.01
                assert float(entry["daily_profit_lift_usd"]) >= -0.01

            # Bundle 2-pack & 3-pack shipping + fixed-fee savings strictly positive when shipping > 0.
            b2 = entry["bundle_2pack"]
            b3 = entry["bundle_3pack"]
            if expected_shipping_positive[sku_key]:
                assert float(b2["shipping_and_fee_saved_usd"]) > 0.0
                assert float(b3["shipping_and_fee_saved_usd"]) > 0.0
                assert float(b3["shipping_and_fee_saved_usd"]) > float(b2["shipping_and_fee_saved_usd"])

    assert underwater_checked >= 100
    assert profitable_checked >= 200
