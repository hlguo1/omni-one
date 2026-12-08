"""
Deterministic ASC 842 / IFRS 16 Lease Accounting Engine (`lease842-1.0`).
=========================================================================
Pure deterministic, stdlib-only, offline, $0 exact-`Decimal` / exact-`Fraction`
lease accounting, Right-of-Use (ROU) asset & lease liability amortization, footnote
maturity tie-out, and CPA journal entry engine for commerce brands, CFOs,
controllers, and auditors.

Capabilities:
  1. Multi-Lease ASC 842 / IFRS 16 Commencement & Exact Amortization (`0c` drift):
       - Builds exact monthly cash payment schedules (`t = 1..N`) honoring initial
         or mid-term free-rent abatement months (`$0.00` cash rent) and compounded
         annual rent escalations (`escalation_pct` stepped up every 12 months in
         exact `Decimal` rounded `ROUND_HALF_UP`).
       - Computes exact **Initial Lease Liability** as the present value of future
         lease payments discounted at the monthly Incremental Borrowing Rate
         (`IBR / 12`) in high-precision `Decimal` (`prec=50`, rounded `ROUND_HALF_UP`
         to exact integer cents).
       - Computes exact **Initial ROU Asset** =
         `initial_lease_liability + initial_direct_costs - lease_incentives`.
       - Amortizes the Lease Liability across `t = 1..N` with natural liability
         accretion during free-rent months (`principal_reduction = cash - interest < 0`)
         and exact `$0.00` terminal payoff at `t == N` (`liability_conservation_verified`).
  2. Operating Lease (Straight-Line) vs Finance Lease (Front-Loaded) Accounting:
       - **OPERATING (ASC 842-20)**: Apportions total lifetime lease cost
         (`sum(cash) + initial_direct_costs - lease_incentives`) evenly across all
         `N` months via exact rational (`fractions.Fraction`) **Hamilton Largest-Remainder**
         (`<= 1c` spread), computing ROU amortization as `straight_line_expense - interest`
         so that `sum(rou_amortization) == initial_rou_asset` and `ending_rou == 0`
         hold algebraically to exact `0c` (`straight_line_verified`, `rou_conservation_verified`).
       - **FINANCE (ASC 842-20)**: Apportions `initial_rou_asset` straight-line via
         exact Hamilton Largest-Remainder (`sum(rou_amortization) == initial_rou_asset`,
         `ending_rou == 0`) and records front-loaded `total_expense = interest + rou_amortization`.
  3. ASC 842-20-50-6 Footnote Maturity Analysis & Exact PV Tie-Out:
       - Buckets undiscounted lease payments into `Year 1`, `Year 2`, `Year 3`,
         `Year 4`, `Year 5`, and `Thereafter` separately for Operating, Finance, and
         Total leases, proving
         `total_undiscounted_payments - total_imputed_interest == total_initial_lease_liability`
         to exact `0c` (`maturity_tieout_verified`).
  4. ASC 842-20-45-1 Short-Term (`<=12m`) vs Long-Term (`>12m`) Liability Split &
     ASC 842-20-50-4(g) Weighted-Average Term & Discount Rate:
       - Computes exact Short-Term vs Long-Term Lease Liability split both at
         commencement and as of the end of `report_month_index`, proving
         `short_term_liability + long_term_liability == total_liability` (`0c` drift,
         `liability_split_verified`).
       - Computes liability-weighted average remaining lease term (months/years) and
         weighted-average IBR discount rate across Total, Operating, and Finance leases.
  5. Balanced CPA ASC 842 Journal Entries (`DR == CR`, `0c` drift) &
     Order-Invariant RFC-6962 SHA-256 Merkle Anchor (`lease842_merkle_root`):
       - Emits balanced double-entry CPA journals for both Initial Commencement
         Recognition (`1710/1720`, `2710/2720`, `1010`) and Active Period
         `report_month_index` Lease Expense, Interest, ROU Amortization, Principal
         Reduction / Free-Rent Accretion, and Cash Outflow (`6410/6420/7010`,
         `2710/2720`, `1715/1725`, `1010`; `journal_balanced`).
       - Anchors all deterministic claims under a 64-char hex RFC-6962 SHA-256 Merkle
         root (`0x00` leaf / `0x01` internal node over RFC-8785 JCS canonical JSON,
         invariant to lease input ordering and excluding volatile `generated_at`).

Design guarantees:
- 100% exact `decimal.Decimal` integer-cent math (`ROUND_HALF_UP`) & exact `Fraction`
  Hamilton Largest-Remainder apportionment: zero floating-point drift.
- Pure sidecar: NEVER mutates caller `lease_payload` (`copy.deepcopy`).
- Zero third-party dependencies (Python stdlib only), zero LLM spend, offline, $0,
  Python 3.10-3.12 compatible (`datetime.now(timezone.utc)`).
"""
from __future__ import annotations

import copy
import hashlib
from collections.abc import Sequence
from datetime import datetime, timezone
from decimal import Decimal, localcontext
from typing import Any

from omni_one.core.exact_math import HUNDRED as _HUNDRED
from omni_one.core.exact_math import ONE as _ONE
from omni_one.core.exact_math import ZERO as _ZERO
from omni_one.core.exact_math import as_dict as _as_dict
from omni_one.core.exact_math import cents_field as _cents_field
from omni_one.core.exact_math import cents_to_usd as _cents_to_usd
from omni_one.core.exact_math import clean_single_line as _clean_single_line
from omni_one.core.exact_math import dec_to_float_2dp as _dec_to_float_2dp
from omni_one.core.exact_math import dec_to_float_4dp as _dec_to_float_4dp
from omni_one.core.exact_math import fmt_pct as _fmt_pct
from omni_one.core.exact_math import fmt_usd as _fmt_usd
from omni_one.core.exact_math import hamilton_apportion, hash_node
from omni_one.core.exact_math import hash_leaf as _hash_leaf
from omni_one.core.exact_math import jcs_dumps as _canonical_json
from omni_one.core.exact_math import md_cell as _md_escape
from omni_one.core.exact_math import merkle_root as _core_merkle_root
from omni_one.core.exact_math import opt_float as _opt_float
from omni_one.core.exact_math import parse_money_cents as _parse_money_cents
from omni_one.core.exact_math import parse_strict_bool as _parse_strict_bool
from omni_one.core.exact_math import parse_strict_decimal as _parse_strict_decimal
from omni_one.core.exact_math import parse_strict_int as _parse_strict_int
from omni_one.core.exact_math import round_int_half_up as _round_int_half_up
from omni_one.core.exact_math import safe_int as _safe_int

SCHEMA_VERSION = "lease842-1.0"
LEASE_ACCOUNTING_SCHEMA_VERSION = SCHEMA_VERSION

LEASE_CLASSIFICATIONS: tuple[str, ...] = (
    "OPERATING",
    "FINANCE",
)

LEASE_STATUSES: tuple[str, ...] = (
    "ASC842_COMPLIANT",
    "REVIEW_REQUIRED",
)

ALERT_CODES: tuple[str, ...] = (
    "FREE_RENT_ACCRETION_DETECTED",
    "FINANCE_LEASE_DEBT_COVENANT_IMPACT",
    "LEASE_ESCALATION_STEP_UP",
    "WEIGHTED_AVG_TERM_CONCENTRATION",
)

ALERT_SEVERITIES: tuple[str, ...] = (
    "CRITICAL",
    "HIGH",
    "MEDIUM",
    "INFO",
)

_SEVERITY_RANK: dict[str, int] = {
    "CRITICAL": 0,
    "HIGH": 1,
    "MEDIUM": 2,
    "INFO": 3,
}

LEASE_CHART_OF_ACCOUNTS: dict[str, dict[str, str]] = {
    "1010": {
        "code": "1010",
        "name": "Cash & Cash Equivalents",
        "account_type": "ASSET",
    },
    "1710": {
        "code": "1710",
        "name": "Operating Lease Right-of-Use (ROU) Asset",
        "account_type": "ASSET",
    },
    "1715": {
        "code": "1715",
        "name": "Accumulated Amortization — Operating Lease ROU Asset",
        "account_type": "CONTRA_ASSET",
    },
    "1720": {
        "code": "1720",
        "name": "Finance Lease Right-of-Use (ROU) Asset",
        "account_type": "ASSET",
    },
    "1725": {
        "code": "1725",
        "name": "Accumulated Amortization — Finance Lease ROU Asset",
        "account_type": "CONTRA_ASSET",
    },
    "2710": {
        "code": "2710",
        "name": "Operating Lease Liability",
        "account_type": "LIABILITY",
    },
    "2720": {
        "code": "2720",
        "name": "Finance Lease Liability",
        "account_type": "LIABILITY",
    },
    "6410": {
        "code": "6410",
        "name": "Operating Lease Expense (ASC 842 Straight-Line)",
        "account_type": "EXPENSE",
    },
    "6420": {
        "code": "6420",
        "name": "Finance Lease ROU Asset Amortization Expense",
        "account_type": "EXPENSE",
    },
    "7010": {
        "code": "7010",
        "name": "Finance Lease Interest Expense",
        "account_type": "EXPENSE",
    },
}

_TWELVE = Decimal(12)

_DEFAULT_SHOP = "our shop"
_DEFAULT_PERIOD = "2026-12"
_MAX_LEASE_TERM_MONTHS = 600  # 50 years

# Alert thresholds
_ACCRETION_HIGH_CENTS = 2_500_000  # $25,000.00
_ACCRETION_HIGH_MONTHS = 6
_FINANCE_HIGH_LIABILITY_CENTS = 25_000_000  # $250,000.00
_FINANCE_HIGH_SHARE_PCT = Decimal("25.00")
_ESCALATION_HIGH_PCT = Decimal("5.00")
_ESCALATION_MEDIUM_PCT = Decimal("3.00")
_CONCENTRATION_SINGLE_MEDIUM_PCT = Decimal("50.00")
_CONCENTRATION_SINGLE_HIGH_PCT = Decimal("75.00")
_CONCENTRATION_TERM_MEDIUM_MONTHS = Decimal("60.00")
_CONCENTRATION_TERM_HIGH_MONTHS = Decimal("84.00")
_CONCENTRATION_SHORT_TERM_MEDIUM_PCT = Decimal("60.00")

_MATURITY_BUCKET_SPECS: tuple[tuple[str, str, str], ...] = (
    ("year_1", "YEAR_1", "Year 1"),
    ("year_2", "YEAR_2", "Year 2"),
    ("year_3", "YEAR_3", "Year 3"),
    ("year_4", "YEAR_4", "Year 4"),
    ("year_5", "YEAR_5", "Year 5"),
    ("thereafter", "THEREAFTER", "Thereafter"),
)

_EMPTY_MERKLE_ROOT = hashlib.sha256(b"OMNI-ONE:LEASE842:EMPTY").hexdigest()
_hash_node = hash_node


# ---------------------------------------------------------------------------
# Lease-Specific Validation, Hamilton Apportionment & Merkle Wrappers
# ---------------------------------------------------------------------------


def _parse_rate_pct(
    value: Any,
    name: str,
    *,
    min_pct: Decimal = _ZERO,
    max_pct: Decimal = _HUNDRED,
) -> Decimal:
    """Strictly parse a percentage scalar in `[min_pct, max_pct]`."""
    dec = _parse_strict_decimal(value, name)
    if dec < min_pct or dec > max_pct:
        raise ValueError(f"{name} must be in [{min_pct}, {max_pct}], got {value!r}")
    return dec


def _apportion_hamilton(total_units: int, weights: Sequence[int | Decimal]) -> list[int]:
    """Apportion non-negative integer `total_units` via canonical `exact_math.hamilton_apportion`."""
    return hamilton_apportion(
        total_units,
        weights,
        allow_negative_total=False,
        equal_fallback_on_zero_weights=True,
    )


def _merkle_root(leaf_hashes: Sequence[str]) -> str:
    """Compute binary RFC-6962 Merkle root with Lease842 domain empty root."""
    return _core_merkle_root(leaf_hashes, empty_root=_EMPTY_MERKLE_ROOT)


# ---------------------------------------------------------------------------
# Deterministic Realistic 3-Lease Commerce/Brand ASC 842 Demo Fixture
# ---------------------------------------------------------------------------


def demo_lease_accounting_payload() -> dict[str, Any]:
    """Return a realistic, deterministic 3-lease commerce/brand ASC 842 / IFRS 16 portfolio.

    Portfolio (`as_of_period = "2026-12"`):
      1. `LSE-WH-01` — `Fulfillment Warehouse — Dallas TX` (`OPERATING`, `36` months):
           * `$12,000.00/mo` base rent, `3.0%` annual escalation every 12 months
           * `2` initial free-rent abatement months (`[1, 2]`, `$0.00` cash rent)
           * `IBR = 6.60%` annual (`0.55%/mo`), `$6,000.00` initial direct costs,
             `$4,000.00` tenant improvement lease incentive
      2. `LSE-HQ-02` — `Flagship Retail & HQ Studio` (`OPERATING`, `24` months):
           * `$8,500.00/mo` flat rent, `0%` escalation, `0` free months
           * `IBR = 6.00%` annual (`0.50%/mo`), `$2,000.00` initial direct costs, `$0.00` incentive
      3. `LSE-EQ-03` — `Automated Packaging & Pallet Conveyor` (`FINANCE`, `36` months):
           * `$3,200.00/mo` flat rent, `0%` escalation, `0` free months
           * `IBR = 7.20%` annual (`0.60%/mo`), `$0.00` initial direct costs, `$0.00` incentive
    """
    return {
        "shop_name": _DEFAULT_SHOP,
        "as_of_period": _DEFAULT_PERIOD,
        "leases": [
            {
                "lease_id": "LSE-WH-01",
                "name": "Fulfillment Warehouse — Dallas TX",
                "lessor": "Prologis Industrial REIT",
                "classification": "OPERATING",
                "term_months": 36,
                "base_monthly_rent_usd": 12_000.00,
                "annual_escalation_pct": 3.0,
                "free_rent_months": [1, 2],
                "ibr_annual_pct": 6.60,
                "initial_direct_costs_usd": 6_000.00,
                "lease_incentives_usd": 4_000.00,
            },
            {
                "lease_id": "LSE-HQ-02",
                "name": "Flagship Retail & HQ Studio",
                "lessor": "SoHo Urban Properties LLC",
                "classification": "OPERATING",
                "term_months": 24,
                "base_monthly_rent_usd": 8_500.00,
                "annual_escalation_pct": 0.0,
                "free_rent_months": [],
                "ibr_annual_pct": 6.00,
                "initial_direct_costs_usd": 2_000.00,
                "lease_incentives_usd": 0.00,
            },
            {
                "lease_id": "LSE-EQ-03",
                "name": "Automated Packaging & Pallet Conveyor",
                "lessor": "Apex Industrial Equipment Finance",
                "classification": "FINANCE",
                "term_months": 36,
                "base_monthly_rent_usd": 3_200.00,
                "annual_escalation_pct": 0.0,
                "free_rent_months": [],
                "ibr_annual_pct": 7.20,
                "initial_direct_costs_usd": 0.00,
                "lease_incentives_usd": 0.00,
            },
        ],
    }


# ---------------------------------------------------------------------------
# Strict Input Parsing & Normalization
# ---------------------------------------------------------------------------


def _parse_free_rent_months(raw_free: Any, *, term_months: int, context: str) -> list[int]:
    """Strictly parse `free_rent_months` as either a list of 1-indexed months or a leading count."""
    if raw_free is None:
        return []
    if isinstance(raw_free, bool):
        raise ValueError(f"{context}.free_rent_months must be a list of month indices or int count, got {raw_free!r}")
    if isinstance(raw_free, int):
        if raw_free < 0 or raw_free > term_months:
            raise ValueError(
                f"{context}.free_rent_months count must be in [0, {term_months}], got {raw_free!r}"
            )
        return list(range(1, raw_free + 1))
    if isinstance(raw_free, (list, tuple)):
        months: set[int] = set()
        for idx, item in enumerate(raw_free):
            m = _parse_strict_int(
                item,
                f"{context}.free_rent_months[{idx}]",
                min_value=1,
                max_value=term_months,
            )
            months.add(m)
        return sorted(months)
    raise ValueError(
        f"{context}.free_rent_months must be a list of month indices or int count, got {type(raw_free).__name__}"
    )


def _parse_leases(payload: dict[str, Any]) -> list[dict[str, Any]]:
    """Strictly parse and validate all lease contracts in `lease_payload['leases']`."""
    raw_leases = payload.get("leases")
    if raw_leases is None:
        raise ValueError("lease_payload.leases is required and must be a list")
    if not isinstance(raw_leases, list):
        raise ValueError(f"lease_payload.leases must be a list, got {type(raw_leases).__name__}")

    parsed: list[dict[str, Any]] = []
    seen_ids: set[str] = set()

    for idx, entry in enumerate(raw_leases):
        ctx = f"leases[{idx}]"
        if not isinstance(entry, dict):
            raise ValueError(f"{ctx} must be a dict, got {type(entry).__name__}")

        raw_id = _clean_single_line(entry.get("lease_id") or entry.get("id") or "")
        lease_id = raw_id or f"LSE-{idx + 1:02d}"
        if lease_id in seen_ids:
            raise ValueError(f"Duplicate lease_id {lease_id!r} at {ctx}")
        seen_ids.add(lease_id)

        name = _clean_single_line(entry.get("name") or entry.get("description") or lease_id)
        lessor = _clean_single_line(entry.get("lessor") or "Landlord / Lessor")

        raw_cls = _clean_single_line(
            entry.get("classification") or entry.get("lease_type") or ""
        ).upper()
        if raw_cls not in LEASE_CLASSIFICATIONS:
            raise ValueError(
                f"{ctx}.classification must be one of {LEASE_CLASSIFICATIONS}, got {entry.get('classification')!r}"
            )

        raw_term = entry.get("term_months")
        if raw_term is None:
            raw_term = entry.get("lease_term_months")
        if raw_term is None:
            raise ValueError(f"{ctx}.term_months is required")
        term_months = _parse_strict_int(
            raw_term,
            f"{ctx}.term_months",
            min_value=1,
            max_value=_MAX_LEASE_TERM_MONTHS,
        )

        base_rent_c = _parse_money_cents(
            entry,
            usd_keys=("base_monthly_rent_usd", "monthly_rent_usd", "base_rent_usd"),
            cents_keys=("base_monthly_rent_cents", "monthly_rent_cents", "base_rent_cents"),
            context=ctx,
            allow_negative=False,
            allow_zero=True,
            required=True,
        )
        assert base_rent_c is not None

        raw_esc = entry.get("annual_escalation_pct")
        if raw_esc is None:
            raw_esc = entry.get("escalation_pct", 0)
        if raw_esc is None:
            raw_esc = 0
        esc_pct = _parse_rate_pct(raw_esc, f"{ctx}.annual_escalation_pct")

        free_months = _parse_free_rent_months(
            entry.get("free_rent_months"),
            term_months=term_months,
            context=ctx,
        )

        raw_ibr = entry.get("ibr_annual_pct")
        if raw_ibr is None:
            raw_ibr = entry.get("discount_rate_pct")
        if raw_ibr is None:
            raw_ibr = entry.get("annual_rate_pct")
        if raw_ibr is None:
            raw_ibr = entry.get("ibr_pct")
        if raw_ibr is None:
            raise ValueError(f"{ctx}.ibr_annual_pct is required")
        ibr_pct = _parse_rate_pct(raw_ibr, f"{ctx}.ibr_annual_pct")

        idc_c = _parse_money_cents(
            entry,
            usd_keys=("initial_direct_costs_usd", "idc_usd"),
            cents_keys=("initial_direct_costs_cents", "idc_cents"),
            context=ctx,
            allow_negative=False,
            allow_zero=True,
            required=False,
            default_cents=0,
        )
        assert idc_c is not None

        inc_c = _parse_money_cents(
            entry,
            usd_keys=("lease_incentives_usd", "incentives_usd", "ti_allowance_usd"),
            cents_keys=("lease_incentives_cents", "incentives_cents", "ti_allowance_cents"),
            context=ctx,
            allow_negative=False,
            allow_zero=True,
            required=False,
            default_cents=0,
        )
        assert inc_c is not None

        parsed.append(
            {
                "lease_id": lease_id,
                "name": name,
                "lessor": lessor,
                "classification": raw_cls,
                "term_months": term_months,
                "base_monthly_rent_cents": base_rent_c,
                "annual_escalation_pct": esc_pct,
                "free_rent_months": free_months,
                "ibr_annual_pct": ibr_pct,
                "initial_direct_costs_cents": idc_c,
                "lease_incentives_cents": inc_c,
            }
        )

    return parsed


# ---------------------------------------------------------------------------
# Exact ASC 842 Lease Valuation, Amortization & Maturity Tie-Out Engine
# ---------------------------------------------------------------------------


def _build_cash_payment_schedule(
    *,
    term_months: int,
    base_monthly_rent_cents: int,
    annual_escalation_pct: Decimal,
    free_rent_months: list[int],
) -> list[int]:
    """Build exact monthly cash rent schedule (`t = 1..N`) in integer cents (`ROUND_HALF_UP`)."""
    free_set = set(free_rent_months)
    payments: list[int] = []
    with localcontext() as ctx:
        ctx.prec = 50
        esc_mult = _ONE + (annual_escalation_pct / _HUNDRED)
        for month in range(1, term_months + 1):
            if month in free_set:
                payments.append(0)
                continue
            year_idx = (month - 1) // 12
            if year_idx == 0 or annual_escalation_pct == _ZERO:
                payments.append(base_monthly_rent_cents)
            else:
                factor = esc_mult**year_idx
                payments.append(_round_int_half_up(Decimal(base_monthly_rent_cents) * factor))
    return payments


def _compute_present_value_cents(
    cash_payments_cents: Sequence[int],
    *,
    ibr_annual_pct: Decimal,
) -> int:
    """Compute exact PV of monthly lease payments at `r_m = IBR / 12` in integer cents (`ROUND_HALF_UP`)."""
    if not cash_payments_cents:
        return 0
    if ibr_annual_pct == _ZERO:
        return sum(cash_payments_cents)

    with localcontext() as ctx:
        ctx.prec = 50
        r_m = (ibr_annual_pct / _HUNDRED) / _TWELVE
        one_plus_r = _ONE + r_m
        discount_factor = _ONE
        pv_dec = _ZERO
        for pay_c in cash_payments_cents:
            discount_factor *= one_plus_r
            if pay_c != 0:
                pv_dec += Decimal(pay_c) / discount_factor
        return _round_int_half_up(pv_dec)


def _compute_maturity_buckets(
    cash_payments_cents: Sequence[int],
    *,
    initial_lease_liability_cents: int,
) -> dict[str, Any]:
    """Compute ASC 842-20-50-6 undiscounted maturity buckets (`Year 1..5` + `Thereafter`) and PV tie-out."""
    buckets = {
        "year_1": 0,
        "year_2": 0,
        "year_3": 0,
        "year_4": 0,
        "year_5": 0,
        "thereafter": 0,
    }
    for idx, pay_c in enumerate(cash_payments_cents):
        year_num = (idx // 12) + 1
        if year_num == 1:
            buckets["year_1"] += pay_c
        elif year_num == 2:
            buckets["year_2"] += pay_c
        elif year_num == 3:
            buckets["year_3"] += pay_c
        elif year_num == 4:
            buckets["year_4"] += pay_c
        elif year_num == 5:
            buckets["year_5"] += pay_c
        else:
            buckets["thereafter"] += pay_c

    total_undiscounted_c = sum(buckets.values())
    imputed_interest_c = total_undiscounted_c - initial_lease_liability_cents

    out: dict[str, Any] = {}
    for key, _, _ in _MATURITY_BUCKET_SPECS:
        c_val = buckets[key]
        out[f"{key}_cents"] = c_val
        out[f"{key}_usd"] = _cents_to_usd(c_val)
    out["total_undiscounted_cents"] = total_undiscounted_c
    out["total_undiscounted_usd"] = _cents_to_usd(total_undiscounted_c)
    out["imputed_interest_cents"] = imputed_interest_c
    out["imputed_interest_usd"] = _cents_to_usd(imputed_interest_c)
    out["present_value_liability_cents"] = initial_lease_liability_cents
    out["present_value_liability_usd"] = _cents_to_usd(initial_lease_liability_cents)
    return out


def _compute_st_lt_split(
    *,
    starting_liability_cents: int,
    schedule: list[dict[str, Any]],
    after_month_index: int,
) -> tuple[int, int]:
    """Compute ASC 842-20-45-1 Short-Term (`<=12m`) vs Long-Term (`>12m`) Lease Liability split."""
    n = len(schedule)
    if starting_liability_cents <= 0 or after_month_index >= n:
        return 0, 0
    horizon_month = min(after_month_index + 12, n)
    ending_after_12m_c = int(schedule[horizon_month - 1]["ending_liability_cents"])
    long_term_c = min(starting_liability_cents, max(0, ending_after_12m_c))
    short_term_c = starting_liability_cents - long_term_c
    return short_term_c, long_term_c


def _audit_single_lease(
    spec: dict[str, Any],
    *,
    report_month_index: int,
) -> dict[str, Any]:
    """Compute complete ASC 842 schedules, maturity buckets, and proofs for a single lease."""
    lease_id = str(spec["lease_id"])
    name = str(spec["name"])
    lessor = str(spec["lessor"])
    classification = str(spec["classification"])
    term_months = int(spec["term_months"])
    base_rent_c = int(spec["base_monthly_rent_cents"])
    esc_pct: Decimal = spec["annual_escalation_pct"]
    free_months: list[int] = list(spec["free_rent_months"])
    free_set = set(free_months)
    ibr_pct: Decimal = spec["ibr_annual_pct"]
    idc_c = int(spec["initial_direct_costs_cents"])
    inc_c = int(spec["lease_incentives_cents"])

    # 1. Monthly Cash Payment Schedule & Present Value Lease Liability
    cash_payments = _build_cash_payment_schedule(
        term_months=term_months,
        base_monthly_rent_cents=base_rent_c,
        annual_escalation_pct=esc_pct,
        free_rent_months=free_months,
    )
    total_undiscounted_c = sum(cash_payments)
    initial_liability_c = _compute_present_value_cents(
        cash_payments,
        ibr_annual_pct=ibr_pct,
    )
    initial_rou_c = initial_liability_c + idc_c - inc_c
    if initial_rou_c < 0:
        raise ValueError(
            f"Lease {lease_id}: lease_incentives_usd ({_fmt_usd(inc_c)}) exceeds "
            f"initial_lease_liability + initial_direct_costs ({_fmt_usd(initial_liability_c + idc_c)}), "
            "which would create a negative Initial ROU Asset"
        )

    total_lease_cost_c = total_undiscounted_c + idc_c - inc_c
    imputed_interest_c = total_undiscounted_c - initial_liability_c

    # 2. Pre-apportion Straight-Line Components via Exact Hamilton Largest-Remainder
    equal_weights = [1] * term_months
    if classification == "OPERATING":
        sl_expenses = _apportion_hamilton(total_lease_cost_c, equal_weights)
        fin_rou_amorts: list[int] = []
    else:
        sl_expenses = []
        fin_rou_amorts = _apportion_hamilton(initial_rou_c, equal_weights)

    # 3. Build Monthly Lease Liability + ROU Asset + Expense Schedule (t = 1..N)
    schedule: list[dict[str, Any]] = []
    opening_liab_c = initial_liability_c
    opening_rou_c = initial_rou_c

    with localcontext() as ctx:
        ctx.prec = 50
        r_m = (ibr_pct / _HUNDRED) / _TWELVE
        monthly_rate_pct = ibr_pct / _TWELVE

        for month in range(1, term_months + 1):
            cash_c = cash_payments[month - 1]
            lease_year = ((month - 1) // 12) + 1
            is_free = month in free_set

            # Lease Liability Schedule
            if month < term_months:
                interest_c = _round_int_half_up(Decimal(opening_liab_c) * r_m)
                principal_red_c = cash_c - interest_c
                ending_liab_c = opening_liab_c - principal_red_c
            else:
                principal_red_c = opening_liab_c
                interest_c = cash_c - principal_red_c
                ending_liab_c = 0

            # ROU Asset & Lease Expense Schedule
            if classification == "OPERATING":
                sl_exp_c = sl_expenses[month - 1]
                if month < term_months:
                    rou_amort_c = sl_exp_c - interest_c
                    ending_rou_c = opening_rou_c - rou_amort_c
                else:
                    rou_amort_c = opening_rou_c
                    ending_rou_c = 0
                total_exp_c = interest_c + rou_amort_c
            else:
                rou_amort_c = fin_rou_amorts[month - 1]
                ending_rou_c = opening_rou_c - rou_amort_c
                total_exp_c = interest_c + rou_amort_c

            schedule.append(
                {
                    "month": month,
                    "lease_year": lease_year,
                    "is_free_rent": is_free,
                    "cash_payment_cents": cash_c,
                    "cash_payment_usd": _cents_to_usd(cash_c),
                    "opening_liability_cents": opening_liab_c,
                    "opening_liability_usd": _cents_to_usd(opening_liab_c),
                    "interest_cents": interest_c,
                    "interest_usd": _cents_to_usd(interest_c),
                    "principal_reduction_cents": principal_red_c,
                    "principal_reduction_usd": _cents_to_usd(principal_red_c),
                    "ending_liability_cents": ending_liab_c,
                    "ending_liability_usd": _cents_to_usd(ending_liab_c),
                    "opening_rou_cents": opening_rou_c,
                    "opening_rou_usd": _cents_to_usd(opening_rou_c),
                    "rou_amortization_cents": rou_amort_c,
                    "rou_amortization_usd": _cents_to_usd(rou_amort_c),
                    "ending_rou_cents": ending_rou_c,
                    "ending_rou_usd": _cents_to_usd(ending_rou_c),
                    "total_expense_cents": total_exp_c,
                    "total_expense_usd": _cents_to_usd(total_exp_c),
                }
            )

            opening_liab_c = ending_liab_c
            opening_rou_c = ending_rou_c

    # 4. Maturity Buckets & ST / LT Liability Splits
    maturity_buckets = _compute_maturity_buckets(
        cash_payments,
        initial_lease_liability_cents=initial_liability_c,
    )
    st_init_c, lt_init_c = _compute_st_lt_split(
        starting_liability_cents=initial_liability_c,
        schedule=schedule,
        after_month_index=0,
    )

    period_1_snapshot = dict(schedule[0])
    if report_month_index <= term_months:
        rm_row = schedule[report_month_index - 1]
        report_month_snapshot: dict[str, Any] = {
            **rm_row,
            "active": True,
        }
        rm_end_liab_c = int(rm_row["ending_liability_cents"])
        rm_st_c, rm_lt_c = _compute_st_lt_split(
            starting_liability_cents=rm_end_liab_c,
            schedule=schedule,
            after_month_index=report_month_index,
        )
    else:
        report_month_snapshot = {
            "month": report_month_index,
            "lease_year": ((report_month_index - 1) // 12) + 1,
            "active": False,
            "is_free_rent": False,
            "cash_payment_cents": 0,
            "cash_payment_usd": 0.0,
            "opening_liability_cents": 0,
            "opening_liability_usd": 0.0,
            "interest_cents": 0,
            "interest_usd": 0.0,
            "principal_reduction_cents": 0,
            "principal_reduction_usd": 0.0,
            "ending_liability_cents": 0,
            "ending_liability_usd": 0.0,
            "opening_rou_cents": 0,
            "opening_rou_usd": 0.0,
            "rou_amortization_cents": 0,
            "rou_amortization_usd": 0.0,
            "ending_rou_cents": 0,
            "ending_rou_usd": 0.0,
            "total_expense_cents": 0,
            "total_expense_usd": 0.0,
        }
        rm_end_liab_c = 0
        rm_st_c = 0
        rm_lt_c = 0

    # 5. Per-Lease Conservation & ASC 842 Mathematical Invariants (0c tolerance)
    sum_cash_c = sum(int(r["cash_payment_cents"]) for r in schedule)
    sum_interest_c = sum(int(r["interest_cents"]) for r in schedule)
    sum_princ_c = sum(int(r["principal_reduction_cents"]) for r in schedule)
    sum_rou_amort_c = sum(int(r["rou_amortization_cents"]) for r in schedule)
    sum_expense_c = sum(int(r["total_expense_cents"]) for r in schedule)

    row_liab_ok = all(
        int(r["opening_liability_cents"]) - int(r["principal_reduction_cents"])
        == int(r["ending_liability_cents"])
        and int(r["cash_payment_cents"])
        == int(r["interest_cents"]) + int(r["principal_reduction_cents"])
        for r in schedule
    )
    liability_ok = (
        row_liab_ok
        and sum_princ_c == initial_liability_c
        and int(schedule[-1]["ending_liability_cents"]) == 0
        and sum_interest_c == imputed_interest_c
    )

    row_rou_ok = all(
        int(r["opening_rou_cents"]) - int(r["rou_amortization_cents"])
        == int(r["ending_rou_cents"])
        and int(r["total_expense_cents"])
        == int(r["interest_cents"]) + int(r["rou_amortization_cents"])
        for r in schedule
    )
    rou_ok = (
        row_rou_ok
        and sum_rou_amort_c == initial_rou_c
        and int(schedule[-1]["ending_rou_cents"]) == 0
    )

    if classification == "OPERATING":
        exp_vals = [int(r["total_expense_cents"]) for r in schedule]
        straight_line_ok = (
            sum_expense_c == total_lease_cost_c
            and (max(exp_vals) - min(exp_vals) <= 1)
        )
    else:
        amort_vals = [int(r["rou_amortization_cents"]) for r in schedule]
        straight_line_ok = (
            sum_expense_c == total_lease_cost_c
            and (max(amort_vals) - min(amort_vals) <= 1)
        )

    bucket_sum_c = sum(
        int(maturity_buckets[f"{key}_cents"]) for key, _, _ in _MATURITY_BUCKET_SPECS
    )
    maturity_ok = (
        bucket_sum_c == sum_cash_c == total_undiscounted_c
        and (total_undiscounted_c - imputed_interest_c) == initial_liability_c
    )

    split_ok = (
        st_init_c >= 0
        and lt_init_c >= 0
        and (st_init_c + lt_init_c) == initial_liability_c
        and rm_st_c >= 0
        and rm_lt_c >= 0
        and (rm_st_c + rm_lt_c) == rm_end_liab_c
    )

    accretion_months = [
        int(r["month"]) for r in schedule if int(r["principal_reduction_cents"]) < 0
    ]
    total_accretion_c = sum(
        -int(r["principal_reduction_cents"])
        for r in schedule
        if int(r["principal_reduction_cents"]) < 0
    )
    has_escalation_step_up = esc_pct > _ZERO and term_months > 12 and base_rent_c > 0

    return {
        "lease_id": lease_id,
        "name": name,
        "lessor": lessor,
        "classification": classification,
        "term_months": term_months,
        "base_monthly_rent_cents": base_rent_c,
        "base_monthly_rent_usd": _cents_to_usd(base_rent_c),
        "annual_escalation_pct": _dec_to_float_2dp(esc_pct),
        "free_rent_months": free_months,
        "free_rent_month_count": len(free_months),
        "ibr_annual_pct": _dec_to_float_2dp(ibr_pct),
        "monthly_discount_rate_pct": _dec_to_float_4dp(monthly_rate_pct),
        "initial_direct_costs_cents": idc_c,
        "initial_direct_costs_usd": _cents_to_usd(idc_c),
        "lease_incentives_cents": inc_c,
        "lease_incentives_usd": _cents_to_usd(inc_c),
        "initial_lease_liability_cents": initial_liability_c,
        "initial_lease_liability_usd": _cents_to_usd(initial_liability_c),
        "initial_rou_asset_cents": initial_rou_c,
        "initial_rou_asset_usd": _cents_to_usd(initial_rou_c),
        "short_term_liability_cents": st_init_c,
        "short_term_liability_usd": _cents_to_usd(st_init_c),
        "long_term_liability_cents": lt_init_c,
        "long_term_liability_usd": _cents_to_usd(lt_init_c),
        "report_month_short_term_liability_cents": rm_st_c,
        "report_month_short_term_liability_usd": _cents_to_usd(rm_st_c),
        "report_month_long_term_liability_cents": rm_lt_c,
        "report_month_long_term_liability_usd": _cents_to_usd(rm_lt_c),
        "total_undiscounted_payments_cents": total_undiscounted_c,
        "total_undiscounted_payments_usd": _cents_to_usd(total_undiscounted_c),
        "total_imputed_interest_cents": imputed_interest_c,
        "total_imputed_interest_usd": _cents_to_usd(imputed_interest_c),
        "total_lease_cost_cents": total_lease_cost_c,
        "total_lease_cost_usd": _cents_to_usd(total_lease_cost_c),
        "total_principal_reduction_cents": sum_princ_c,
        "total_principal_reduction_usd": _cents_to_usd(sum_princ_c),
        "total_rou_amortization_cents": sum_rou_amort_c,
        "total_rou_amortization_usd": _cents_to_usd(sum_rou_amort_c),
        "total_expense_cents": sum_expense_c,
        "total_expense_usd": _cents_to_usd(sum_expense_c),
        "free_rent_accretion_months": accretion_months,
        "total_accretion_cents": total_accretion_c,
        "total_accretion_usd": _cents_to_usd(total_accretion_c),
        "has_escalation_step_up": has_escalation_step_up,
        "period_1_snapshot": period_1_snapshot,
        "report_month_snapshot": report_month_snapshot,
        "maturity_buckets": maturity_buckets,
        "amortization_schedule": schedule,
        "liability_conservation_verified": liability_ok,
        "rou_conservation_verified": rou_ok,
        "straight_line_verified": straight_line_ok,
        "maturity_tieout_verified": maturity_ok,
        "liability_split_verified": split_ok,
    }


def _build_portfolio_maturity_schedule(
    leases: list[dict[str, Any]],
) -> tuple[list[dict[str, Any]], bool]:
    """Assemble consolidated ASC 842-20-50-6 Footnote Maturity Analysis table & tie-out proof."""
    op_leases = [x for x in leases if x["classification"] == "OPERATING"]
    fin_leases = [x for x in leases if x["classification"] == "FINANCE"]

    rows: list[dict[str, Any]] = []
    op_bucket_sum = 0
    fin_bucket_sum = 0

    for key, code, label in _MATURITY_BUCKET_SPECS:
        op_c = sum(int(x["maturity_buckets"][f"{key}_cents"]) for x in op_leases)
        fin_c = sum(int(x["maturity_buckets"][f"{key}_cents"]) for x in fin_leases)
        tot_c = op_c + fin_c
        op_bucket_sum += op_c
        fin_bucket_sum += fin_c
        rows.append(
            {
                "bucket": label,
                "bucket_code": code,
                "row_type": "MATURITY_BUCKET",
                "operating_cents": op_c,
                "operating_usd": _cents_to_usd(op_c),
                "finance_cents": fin_c,
                "finance_usd": _cents_to_usd(fin_c),
                "total_cents": tot_c,
                "total_usd": _cents_to_usd(tot_c),
            }
        )

    tot_undisc_c = op_bucket_sum + fin_bucket_sum
    rows.append(
        {
            "bucket": "Total Undiscounted Lease Payments",
            "bucket_code": "TOTAL_UNDISCOUNTED",
            "row_type": "SUBTOTAL",
            "operating_cents": op_bucket_sum,
            "operating_usd": _cents_to_usd(op_bucket_sum),
            "finance_cents": fin_bucket_sum,
            "finance_usd": _cents_to_usd(fin_bucket_sum),
            "total_cents": tot_undisc_c,
            "total_usd": _cents_to_usd(tot_undisc_c),
        }
    )

    op_imp_c = sum(int(x["total_imputed_interest_cents"]) for x in op_leases)
    fin_imp_c = sum(int(x["total_imputed_interest_cents"]) for x in fin_leases)
    tot_imp_c = op_imp_c + fin_imp_c
    rows.append(
        {
            "bucket": "Less: Imputed Interest",
            "bucket_code": "LESS_IMPUTED_INTEREST",
            "row_type": "RECONCILIATION",
            "operating_cents": -op_imp_c,
            "operating_usd": _cents_to_usd(-op_imp_c),
            "finance_cents": -fin_imp_c,
            "finance_usd": _cents_to_usd(-fin_imp_c),
            "total_cents": -tot_imp_c,
            "total_usd": _cents_to_usd(-tot_imp_c),
        }
    )

    op_liab_c = sum(int(x["initial_lease_liability_cents"]) for x in op_leases)
    fin_liab_c = sum(int(x["initial_lease_liability_cents"]) for x in fin_leases)
    tot_liab_c = op_liab_c + fin_liab_c
    rows.append(
        {
            "bucket": "Total Lease Liabilities (Present Value)",
            "bucket_code": "TOTAL_LEASE_LIABILITIES",
            "row_type": "TIE_OUT",
            "operating_cents": op_liab_c,
            "operating_usd": _cents_to_usd(op_liab_c),
            "finance_cents": fin_liab_c,
            "finance_usd": _cents_to_usd(fin_liab_c),
            "total_cents": tot_liab_c,
            "total_usd": _cents_to_usd(tot_liab_c),
        }
    )

    tieout_ok = (
        (op_bucket_sum - op_imp_c) == op_liab_c
        and (fin_bucket_sum - fin_imp_c) == fin_liab_c
        and (tot_undisc_c - tot_imp_c) == tot_liab_c
        and all(bool(x["maturity_tieout_verified"]) for x in leases)
    )
    return rows, tieout_ok


# ---------------------------------------------------------------------------
# Balanced CPA ASC 842 Journal Entry Generator (Initial + Active Period)
# ---------------------------------------------------------------------------


def _make_journal_line(
    account_code: str,
    *,
    entry_type: str,
    entry_group: str,
    entry_date: str,
    debit_cents: int = 0,
    credit_cents: int = 0,
    memo: str,
    citation: str,
) -> dict[str, Any]:
    acct = LEASE_CHART_OF_ACCOUNTS[account_code]
    return {
        "entry_type": entry_type,
        "entry_group": entry_group,
        "entry_date": entry_date,
        "account_code": acct["code"],
        "account_name": acct["name"],
        "account_type": acct["account_type"],
        "debit_cents": debit_cents,
        "debit_usd": _cents_to_usd(debit_cents),
        "credit_cents": credit_cents,
        "credit_usd": _cents_to_usd(credit_cents),
        "memo": memo,
        "citation": citation,
    }


def _build_lease_cpa_journal(
    leases: list[dict[str, Any]],
    *,
    as_of_period: str,
    report_month_index: int,
) -> tuple[list[dict[str, Any]], int, int, bool]:
    """Build balanced double-entry CPA ASC 842 journal for Initial Recognition + Active Period."""
    entries: list[dict[str, Any]] = []
    op_leases = [x for x in leases if x["classification"] == "OPERATING"]
    fin_leases = [x for x in leases if x["classification"] == "FINANCE"]

    commencement_date = f"{as_of_period}-01"
    period_label = f"Period {report_month_index:02d}"
    period_group = f"PERIOD_{report_month_index:02d}_ACTIVITY"

    # 1. Initial Recognition — Operating Leases
    op_init_rou_c = sum(int(x["initial_rou_asset_cents"]) for x in op_leases)
    op_init_liab_c = sum(int(x["initial_lease_liability_cents"]) for x in op_leases)
    op_net_idc_c = sum(
        int(x["initial_direct_costs_cents"]) - int(x["lease_incentives_cents"])
        for x in op_leases
    )
    if op_init_rou_c > 0 or op_init_liab_c > 0 or op_net_idc_c != 0:
        if op_init_rou_c > 0:
            entries.append(
                _make_journal_line(
                    "1710",
                    entry_type="INITIAL_RECOGNITION_OPERATING",
                    entry_group="INITIAL_RECOGNITION",
                    entry_date=commencement_date,
                    debit_cents=op_init_rou_c,
                    memo=(
                        f"Initial recognition of ASC 842 Operating Lease ROU Assets "
                        f"({len(op_leases)} lease{'s' if len(op_leases) != 1 else ''})"
                    ),
                    citation="[lease842:init_op_rou]",
                )
            )
        if op_net_idc_c < 0:
            entries.append(
                _make_journal_line(
                    "1010",
                    entry_type="INITIAL_RECOGNITION_OPERATING",
                    entry_group="INITIAL_RECOGNITION",
                    entry_date=commencement_date,
                    debit_cents=-op_net_idc_c,
                    memo="Net cash received from operating lease tenant incentives exceeding initial direct costs",
                    citation="[lease842:init_op_cash_in]",
                )
            )
        if op_init_liab_c > 0:
            entries.append(
                _make_journal_line(
                    "2710",
                    entry_type="INITIAL_RECOGNITION_OPERATING",
                    entry_group="INITIAL_RECOGNITION",
                    entry_date=commencement_date,
                    credit_cents=op_init_liab_c,
                    memo=(
                        f"Initial recognition of ASC 842 Operating Lease Liabilities "
                        f"({len(op_leases)} lease{'s' if len(op_leases) != 1 else ''})"
                    ),
                    citation="[lease842:init_op_liab]",
                )
            )
        if op_net_idc_c > 0:
            entries.append(
                _make_journal_line(
                    "1010",
                    entry_type="INITIAL_RECOGNITION_OPERATING",
                    entry_group="INITIAL_RECOGNITION",
                    entry_date=commencement_date,
                    credit_cents=op_net_idc_c,
                    memo="Net cash paid for operating lease initial direct costs less tenant incentives",
                    citation="[lease842:init_op_cash_out]",
                )
            )

    # 2. Initial Recognition — Finance Leases
    fin_init_rou_c = sum(int(x["initial_rou_asset_cents"]) for x in fin_leases)
    fin_init_liab_c = sum(int(x["initial_lease_liability_cents"]) for x in fin_leases)
    fin_net_idc_c = sum(
        int(x["initial_direct_costs_cents"]) - int(x["lease_incentives_cents"])
        for x in fin_leases
    )
    if fin_init_rou_c > 0 or fin_init_liab_c > 0 or fin_net_idc_c != 0:
        if fin_init_rou_c > 0:
            entries.append(
                _make_journal_line(
                    "1720",
                    entry_type="INITIAL_RECOGNITION_FINANCE",
                    entry_group="INITIAL_RECOGNITION",
                    entry_date=commencement_date,
                    debit_cents=fin_init_rou_c,
                    memo=(
                        f"Initial recognition of ASC 842 Finance Lease ROU Assets "
                        f"({len(fin_leases)} lease{'s' if len(fin_leases) != 1 else ''})"
                    ),
                    citation="[lease842:init_fin_rou]",
                )
            )
        if fin_net_idc_c < 0:
            entries.append(
                _make_journal_line(
                    "1010",
                    entry_type="INITIAL_RECOGNITION_FINANCE",
                    entry_group="INITIAL_RECOGNITION",
                    entry_date=commencement_date,
                    debit_cents=-fin_net_idc_c,
                    memo="Net cash received from finance lease incentives exceeding initial direct costs",
                    citation="[lease842:init_fin_cash_in]",
                )
            )
        if fin_init_liab_c > 0:
            entries.append(
                _make_journal_line(
                    "2720",
                    entry_type="INITIAL_RECOGNITION_FINANCE",
                    entry_group="INITIAL_RECOGNITION",
                    entry_date=commencement_date,
                    credit_cents=fin_init_liab_c,
                    memo=(
                        f"Initial recognition of ASC 842 Finance Lease Liabilities "
                        f"({len(fin_leases)} lease{'s' if len(fin_leases) != 1 else ''})"
                    ),
                    citation="[lease842:init_fin_liab]",
                )
            )
        if fin_net_idc_c > 0:
            entries.append(
                _make_journal_line(
                    "1010",
                    entry_type="INITIAL_RECOGNITION_FINANCE",
                    entry_group="INITIAL_RECOGNITION",
                    entry_date=commencement_date,
                    credit_cents=fin_net_idc_c,
                    memo="Net cash paid for finance lease initial direct costs less lease incentives",
                    citation="[lease842:init_fin_cash_out]",
                )
            )

    # 3. Active Period — Operating Leases (Straight-Line Expense, Principal/Accretion, ROU Amort, Cash)
    op_p_exp_c = sum(int(x["report_month_snapshot"]["total_expense_cents"]) for x in op_leases)
    op_p_princ_c = sum(
        int(x["report_month_snapshot"]["principal_reduction_cents"]) for x in op_leases
    )
    op_p_rou_amort_c = sum(
        int(x["report_month_snapshot"]["rou_amortization_cents"]) for x in op_leases
    )
    op_p_cash_c = sum(int(x["report_month_snapshot"]["cash_payment_cents"]) for x in op_leases)

    if op_p_exp_c != 0 or op_p_princ_c != 0 or op_p_rou_amort_c != 0 or op_p_cash_c != 0:
        if op_p_exp_c > 0:
            entries.append(
                _make_journal_line(
                    "6410",
                    entry_type="PERIOD_OPERATING_LEASE",
                    entry_group=period_group,
                    entry_date=as_of_period,
                    debit_cents=op_p_exp_c,
                    memo=f"{period_label} ASC 842 straight-line operating lease expense",
                    citation=f"[lease842:p{report_month_index}:op_exp]",
                )
            )
        elif op_p_exp_c < 0:
            entries.append(
                _make_journal_line(
                    "6410",
                    entry_type="PERIOD_OPERATING_LEASE",
                    entry_group=period_group,
                    entry_date=as_of_period,
                    credit_cents=-op_p_exp_c,
                    memo=f"{period_label} ASC 842 operating lease expense credit adjustment",
                    citation=f"[lease842:p{report_month_index}:op_exp_cr]",
                )
            )

        if op_p_princ_c > 0:
            entries.append(
                _make_journal_line(
                    "2710",
                    entry_type="PERIOD_OPERATING_LEASE",
                    entry_group=period_group,
                    entry_date=as_of_period,
                    debit_cents=op_p_princ_c,
                    memo=f"{period_label} net operating lease liability principal reduction",
                    citation=f"[lease842:p{report_month_index}:op_liab_dr]",
                )
            )
        elif op_p_princ_c < 0:
            entries.append(
                _make_journal_line(
                    "2710",
                    entry_type="PERIOD_OPERATING_LEASE",
                    entry_group=period_group,
                    entry_date=as_of_period,
                    credit_cents=-op_p_princ_c,
                    memo=f"{period_label} operating lease liability interest accretion (free-rent abatement)",
                    citation=f"[lease842:p{report_month_index}:op_liab_accrete]",
                )
            )

        if op_p_rou_amort_c > 0:
            entries.append(
                _make_journal_line(
                    "1715",
                    entry_type="PERIOD_OPERATING_LEASE",
                    entry_group=period_group,
                    entry_date=as_of_period,
                    credit_cents=op_p_rou_amort_c,
                    memo=f"{period_label} operating lease ROU asset amortization",
                    citation=f"[lease842:p{report_month_index}:op_rou_amort]",
                )
            )
        elif op_p_rou_amort_c < 0:
            entries.append(
                _make_journal_line(
                    "1715",
                    entry_type="PERIOD_OPERATING_LEASE",
                    entry_group=period_group,
                    entry_date=as_of_period,
                    debit_cents=-op_p_rou_amort_c,
                    memo=f"{period_label} operating lease ROU asset accretion adjustment",
                    citation=f"[lease842:p{report_month_index}:op_rou_adj]",
                )
            )

        if op_p_cash_c > 0:
            entries.append(
                _make_journal_line(
                    "1010",
                    entry_type="PERIOD_OPERATING_LEASE",
                    entry_group=period_group,
                    entry_date=as_of_period,
                    credit_cents=op_p_cash_c,
                    memo=f"{period_label} cash rent paid on operating leases",
                    citation=f"[lease842:p{report_month_index}:op_cash]",
                )
            )

    # 4. Active Period — Finance Leases (Front-Loaded Interest, Straight-Line ROU Amort, Principal, Cash)
    fin_p_int_c = sum(int(x["report_month_snapshot"]["interest_cents"]) for x in fin_leases)
    fin_p_rou_amort_c = sum(
        int(x["report_month_snapshot"]["rou_amortization_cents"]) for x in fin_leases
    )
    fin_p_princ_c = sum(
        int(x["report_month_snapshot"]["principal_reduction_cents"]) for x in fin_leases
    )
    fin_p_cash_c = sum(int(x["report_month_snapshot"]["cash_payment_cents"]) for x in fin_leases)

    if fin_p_int_c != 0 or fin_p_rou_amort_c != 0 or fin_p_princ_c != 0 or fin_p_cash_c != 0:
        if fin_p_int_c > 0:
            entries.append(
                _make_journal_line(
                    "7010",
                    entry_type="PERIOD_FINANCE_LEASE",
                    entry_group=period_group,
                    entry_date=as_of_period,
                    debit_cents=fin_p_int_c,
                    memo=f"{period_label} ASC 842 finance lease interest expense",
                    citation=f"[lease842:p{report_month_index}:fin_int]",
                )
            )
        elif fin_p_int_c < 0:
            entries.append(
                _make_journal_line(
                    "7010",
                    entry_type="PERIOD_FINANCE_LEASE",
                    entry_group=period_group,
                    entry_date=as_of_period,
                    credit_cents=-fin_p_int_c,
                    memo=f"{period_label} ASC 842 finance lease interest true-up credit",
                    citation=f"[lease842:p{report_month_index}:fin_int_cr]",
                )
            )

        if fin_p_rou_amort_c > 0:
            entries.append(
                _make_journal_line(
                    "6420",
                    entry_type="PERIOD_FINANCE_LEASE",
                    entry_group=period_group,
                    entry_date=as_of_period,
                    debit_cents=fin_p_rou_amort_c,
                    memo=f"{period_label} ASC 842 finance lease straight-line ROU amortization expense",
                    citation=f"[lease842:p{report_month_index}:fin_amort_exp]",
                )
            )

        if fin_p_princ_c > 0:
            entries.append(
                _make_journal_line(
                    "2720",
                    entry_type="PERIOD_FINANCE_LEASE",
                    entry_group=period_group,
                    entry_date=as_of_period,
                    debit_cents=fin_p_princ_c,
                    memo=f"{period_label} finance lease liability principal reduction",
                    citation=f"[lease842:p{report_month_index}:fin_liab_dr]",
                )
            )
        elif fin_p_princ_c < 0:
            entries.append(
                _make_journal_line(
                    "2720",
                    entry_type="PERIOD_FINANCE_LEASE",
                    entry_group=period_group,
                    entry_date=as_of_period,
                    credit_cents=-fin_p_princ_c,
                    memo=f"{period_label} finance lease liability interest accretion (free-rent abatement)",
                    citation=f"[lease842:p{report_month_index}:fin_liab_accrete]",
                )
            )

        if fin_p_rou_amort_c > 0:
            entries.append(
                _make_journal_line(
                    "1725",
                    entry_type="PERIOD_FINANCE_LEASE",
                    entry_group=period_group,
                    entry_date=as_of_period,
                    credit_cents=fin_p_rou_amort_c,
                    memo=f"{period_label} finance lease ROU asset accumulated amortization",
                    citation=f"[lease842:p{report_month_index}:fin_rou_amort]",
                )
            )

        if fin_p_cash_c > 0:
            entries.append(
                _make_journal_line(
                    "1010",
                    entry_type="PERIOD_FINANCE_LEASE",
                    entry_group=period_group,
                    entry_date=as_of_period,
                    credit_cents=fin_p_cash_c,
                    memo=f"{period_label} cash payment on finance leases",
                    citation=f"[lease842:p{report_month_index}:fin_cash]",
                )
            )

    total_dr_c = sum(int(e["debit_cents"]) for e in entries)
    total_cr_c = sum(int(e["credit_cents"]) for e in entries)
    balanced = total_dr_c == total_cr_c
    return entries, total_dr_c, total_cr_c, balanced


# ---------------------------------------------------------------------------
# Alerts Engine & Compliance Status Classification
# ---------------------------------------------------------------------------


def _build_alerts(
    *,
    leases: list[dict[str, Any]],
    portfolio_summary: dict[str, Any],
) -> list[dict[str, Any]]:
    alerts: list[dict[str, Any]] = []
    sorted_leases = sorted(leases, key=lambda x: str(x["lease_id"]))

    # 1. FREE_RENT_ACCRETION_DETECTED
    for lease in sorted_leases:
        acc_months: list[int] = list(lease["free_rent_accretion_months"])
        acc_c = int(lease["total_accretion_cents"])
        if acc_months and acc_c > 0:
            sev = (
                "HIGH"
                if (acc_c >= _ACCRETION_HIGH_CENTS or len(acc_months) >= _ACCRETION_HIGH_MONTHS)
                else "MEDIUM"
            )
            months_str = ", ".join(str(m) for m in acc_months)
            alerts.append(
                {
                    "code": "FREE_RENT_ACCRETION_DETECTED",
                    "severity": sev,
                    "scope": str(lease["lease_id"]),
                    "lease_id": str(lease["lease_id"]),
                    "amount_cents": acc_c,
                    "amount_usd": _cents_to_usd(acc_c),
                    "title": (
                        f"{lease['lease_id']} Free-Rent Liability Accretion "
                        f"({_fmt_usd(acc_c)} over {len(acc_months)} mo)"
                    ),
                    "message": (
                        f"{lease['name']} ({lease['classification']}) has rent abatement in "
                        f"month(s) [{months_str}] where cash rent ($0.00) is below monthly "
                        f"interest accrual, increasing lease liability by {_fmt_usd(acc_c)} "
                        f"while ASC 842 straight-line expense continues evenly."
                    ),
                }
            )

    # 2. FINANCE_LEASE_DEBT_COVENANT_IMPACT
    fin_leases = [x for x in sorted_leases if x["classification"] == "FINANCE"]
    fin_liab_c = int(portfolio_summary["finance_initial_lease_liability_cents"])
    tot_liab_c = int(portfolio_summary["total_initial_lease_liability_cents"])
    if fin_leases and fin_liab_c > 0:
        fin_share = (
            (Decimal(fin_liab_c) * _HUNDRED) / Decimal(tot_liab_c)
            if tot_liab_c > 0
            else _ZERO
        )
        sev = (
            "HIGH"
            if (fin_liab_c >= _FINANCE_HIGH_LIABILITY_CENTS or fin_share >= _FINANCE_HIGH_SHARE_PCT)
            else "MEDIUM"
        )
        fin_ids = ", ".join(str(x["lease_id"]) for x in fin_leases)
        alerts.append(
            {
                "code": "FINANCE_LEASE_DEBT_COVENANT_IMPACT",
                "severity": sev,
                "scope": "FINANCE_LEASES",
                "lease_id": fin_leases[0]["lease_id"] if len(fin_leases) == 1 else None,
                "amount_cents": fin_liab_c,
                "amount_usd": _cents_to_usd(fin_liab_c),
                "title": (
                    f"Finance Lease Debt Covenant Impact ({_fmt_usd(fin_liab_c)}, "
                    f"{_dec_to_float_2dp(fin_share):.2f}% of Portfolio)"
                ),
                "message": (
                    f"{len(fin_leases)} ASC 842 Finance Lease(s) ({fin_ids}) add "
                    f"{_fmt_usd(fin_liab_c)} of balance-sheet lease debt (front-loaded interest "
                    f"plus ROU amortization). Verify inclusion in bank credit agreement Total Debt / "
                    f"EBITDA leverage, DSCR, and FCCR covenant definitions."
                ),
            }
        )

    # 3. LEASE_ESCALATION_STEP_UP
    for lease in sorted_leases:
        if bool(lease["has_escalation_step_up"]):
            esc_dec = Decimal(str(lease["annual_escalation_pct"]))
            sev = (
                "HIGH"
                if esc_dec >= _ESCALATION_HIGH_PCT
                else ("MEDIUM" if esc_dec >= _ESCALATION_MEDIUM_PCT else "INFO")
            )
            base_c = int(lease["base_monthly_rent_cents"])
            max_cash_c = max(int(r["cash_payment_cents"]) for r in lease["amortization_schedule"])
            step_delta_c = max(0, max_cash_c - base_c)
            alerts.append(
                {
                    "code": "LEASE_ESCALATION_STEP_UP",
                    "severity": sev,
                    "scope": str(lease["lease_id"]),
                    "lease_id": str(lease["lease_id"]),
                    "amount_cents": step_delta_c,
                    "amount_usd": _cents_to_usd(step_delta_c),
                    "title": (
                        f"{lease['lease_id']} Annual Rent Escalation Step-Up "
                        f"({lease['annual_escalation_pct']:.2f}%/yr)"
                    ),
                    "message": (
                        f"{lease['name']} escalates {lease['annual_escalation_pct']:.2f}% "
                        f"annually over {lease['term_months']} months, stepping monthly cash rent "
                        f"from {_fmt_usd(base_c)} to {_fmt_usd(max_cash_c)} (+{_fmt_usd(step_delta_c)}/mo "
                        f"peak step-up); reflected in straight-line ASC 842 expense and footnote schedule."
                    ),
                }
            )

    # 4. WEIGHTED_AVG_TERM_CONCENTRATION
    if sorted_leases and tot_liab_c > 0:
        wavg_term_dec = Decimal(str(portfolio_summary["weighted_avg_remaining_term_months"]))
        st_liab_c = int(portfolio_summary["short_term_liability_cents"])
        st_share_dec = (Decimal(st_liab_c) * _HUNDRED) / Decimal(tot_liab_c)

        top_lease = max(
            sorted_leases,
            key=lambda x: (int(x["initial_lease_liability_cents"]), str(x["lease_id"])),
        )
        top_liab_c = int(top_lease["initial_lease_liability_cents"])
        top_share_dec = (Decimal(top_liab_c) * _HUNDRED) / Decimal(tot_liab_c)

        single_concentrated = (
            len(sorted_leases) >= 2 and top_share_dec > _CONCENTRATION_SINGLE_MEDIUM_PCT
        )
        long_term_concentrated = wavg_term_dec >= _CONCENTRATION_TERM_MEDIUM_MONTHS
        short_term_wall = st_share_dec >= _CONCENTRATION_SHORT_TERM_MEDIUM_PCT

        if single_concentrated or long_term_concentrated or short_term_wall:
            is_high = (
                (len(sorted_leases) >= 2 and top_share_dec >= _CONCENTRATION_SINGLE_HIGH_PCT)
                or wavg_term_dec >= _CONCENTRATION_TERM_HIGH_MONTHS
            )
            sev = "HIGH" if is_high else "MEDIUM"
            drivers: list[str] = []
            if single_concentrated:
                drivers.append(
                    f"single-lease concentration in {top_lease['lease_id']} "
                    f"({_dec_to_float_2dp(top_share_dec):.2f}% of liability)"
                )
            if long_term_concentrated:
                drivers.append(
                    f"long weighted-average term ({float(wavg_term_dec):.2f} mo / "
                    f"{portfolio_summary['weighted_avg_remaining_term_years']:.2f} yr)"
                )
            if short_term_wall:
                drivers.append(
                    f"near-term rollover wall ({_dec_to_float_2dp(st_share_dec):.2f}% "
                    f"maturing within 12 months)"
                )
            alerts.append(
                {
                    "code": "WEIGHTED_AVG_TERM_CONCENTRATION",
                    "severity": sev,
                    "scope": "PORTFOLIO_CONCENTRATION",
                    "lease_id": str(top_lease["lease_id"]) if single_concentrated else None,
                    "amount_cents": top_liab_c if single_concentrated else tot_liab_c,
                    "amount_usd": _cents_to_usd(top_liab_c if single_concentrated else tot_liab_c),
                    "title": (
                        f"Lease Term & Liability Concentration "
                        f"(Wtd Avg {float(wavg_term_dec):.2f} mo)"
                    ),
                    "message": (
                        f"Portfolio lease commitment ({_fmt_usd(tot_liab_c)} total PV liability) "
                        f"exhibits {', '.join(drivers)}. Monitor renewal options, exit clauses, "
                        f"and ASC 842-20-50-4(g) footnote disclosures."
                    ),
                }
            )

    alerts.sort(
        key=lambda a: (
            _SEVERITY_RANK.get(str(a["severity"]), 99),
            str(a["code"]),
            str(a["scope"]),
            str(a["title"]),
        )
    )
    return alerts


def _classify_status(
    *,
    alerts: list[dict[str, Any]],
    all_invariants_verified: bool,
) -> str:
    if not all_invariants_verified:
        return "REVIEW_REQUIRED"
    if any(str(a["severity"]) in ("CRITICAL", "HIGH") for a in alerts):
        return "REVIEW_REQUIRED"
    return "ASC842_COMPLIANT"


# ---------------------------------------------------------------------------
# Main Public Audit Entrypoint
# ---------------------------------------------------------------------------


def audit_leases(
    lease_payload: dict[str, Any] | None = None,
    *,
    demo: bool = False,
    shop_name: str = _DEFAULT_SHOP,
    as_of_period: str = _DEFAULT_PERIOD,
    report_month_index: int = 1,
) -> dict[str, Any]:
    """Run deterministic ASC 842 / IFRS 16 lease accounting, schedules, maturity tie-out & CPA journal.

    Pure sidecar: deep-copies `lease_payload` immediately and NEVER mutates caller inputs.
    Uses exact `Decimal` integer-cent arithmetic (`ROUND_HALF_UP`) and exact `Fraction`
    Hamilton Largest-Remainder straight-line apportionment, proves all 6 exact-cent
    mathematical invariants (`0c` drift), emits balanced commencement + active-period CPA
    journal entries (`DR == CR`), and anchors all deterministic claims under an
    order-invariant RFC-6962 SHA-256 Merkle root (`lease842_merkle_root`).
    """
    _parse_strict_bool(demo, "demo")
    resolved_month = _parse_strict_int(
        report_month_index,
        "report_month_index",
        min_value=1,
        max_value=_MAX_LEASE_TERM_MONTHS,
    )

    if lease_payload is None:
        if demo:
            working = copy.deepcopy(demo_lease_accounting_payload())
        else:
            raise ValueError("lease_payload is required when demo=False")
    else:
        if not isinstance(lease_payload, dict):
            raise ValueError(
                f"lease_payload must be a dict or None, got {type(lease_payload).__name__}"
            )
        working = copy.deepcopy(lease_payload)

    resolved_shop = (
        _clean_single_line(
            shop_name if shop_name != _DEFAULT_SHOP else (working.get("shop_name") or shop_name)
        )
        or _DEFAULT_SHOP
    )
    resolved_period = (
        _clean_single_line(
            as_of_period
            if as_of_period != _DEFAULT_PERIOD
            else (working.get("as_of_period") or as_of_period)
        )
        or _DEFAULT_PERIOD
    )

    # 1. Parse & Validate Leases
    lease_specs = _parse_leases(working)
    if lease_specs:
        max_term = max(int(s["term_months"]) for s in lease_specs)
        if resolved_month > max_term:
            raise ValueError(
                f"report_month_index ({resolved_month}) exceeds maximum lease term ({max_term})"
            )

    # 2. Evaluate Each Lease (Exact Decimal PV + Liability + ROU + Hamilton Straight-Line)
    leases_out: list[dict[str, Any]] = [
        _audit_single_lease(spec, report_month_index=resolved_month) for spec in lease_specs
    ]

    # 3. Consolidated Portfolio Summary & ASC 842-20-50-4(g) Weighted Averages
    op_leases = [x for x in leases_out if x["classification"] == "OPERATING"]
    fin_leases = [x for x in leases_out if x["classification"] == "FINANCE"]

    op_init_rou_c = sum(int(x["initial_rou_asset_cents"]) for x in op_leases)
    op_init_liab_c = sum(int(x["initial_lease_liability_cents"]) for x in op_leases)
    fin_init_rou_c = sum(int(x["initial_rou_asset_cents"]) for x in fin_leases)
    fin_init_liab_c = sum(int(x["initial_lease_liability_cents"]) for x in fin_leases)

    tot_init_rou_c = op_init_rou_c + fin_init_rou_c
    tot_init_liab_c = op_init_liab_c + fin_init_liab_c

    st_liab_c = sum(int(x["short_term_liability_cents"]) for x in leases_out)
    lt_liab_c = sum(int(x["long_term_liability_cents"]) for x in leases_out)

    rm_end_rou_c = sum(int(x["report_month_snapshot"]["ending_rou_cents"]) for x in leases_out)
    rm_end_liab_c = sum(
        int(x["report_month_snapshot"]["ending_liability_cents"]) for x in leases_out
    )
    rm_st_liab_c = sum(int(x["report_month_short_term_liability_cents"]) for x in leases_out)
    rm_lt_liab_c = sum(int(x["report_month_long_term_liability_cents"]) for x in leases_out)

    tot_undisc_c = sum(int(x["total_undiscounted_payments_cents"]) for x in leases_out)
    tot_imp_int_c = sum(int(x["total_imputed_interest_cents"]) for x in leases_out)
    tot_idc_c = sum(int(x["initial_direct_costs_cents"]) for x in leases_out)
    tot_inc_c = sum(int(x["lease_incentives_cents"]) for x in leases_out)
    tot_life_cost_c = sum(int(x["total_lease_cost_cents"]) for x in leases_out)

    period_op_exp_c = sum(
        int(x["report_month_snapshot"]["total_expense_cents"]) for x in op_leases
    )
    period_fin_int_c = sum(int(x["report_month_snapshot"]["interest_cents"]) for x in fin_leases)
    period_fin_amort_c = sum(
        int(x["report_month_snapshot"]["rou_amortization_cents"]) for x in fin_leases
    )
    period_tot_exp_c = period_op_exp_c + period_fin_int_c + period_fin_amort_c
    period_cash_c = sum(int(x["report_month_snapshot"]["cash_payment_cents"]) for x in leases_out)
    period_princ_c = sum(
        int(x["report_month_snapshot"]["principal_reduction_cents"]) for x in leases_out
    )

    def _weighted_avg_term_and_ibr(
        subset: list[dict[str, Any]],
        specs_by_id: dict[str, dict[str, Any]],
    ) -> tuple[float, float, float]:
        denom_c = sum(int(x["initial_lease_liability_cents"]) for x in subset)
        if denom_c <= 0:
            return 0.0, 0.0, 0.0
        with localcontext() as ctx:
            ctx.prec = 50
            denom_d = Decimal(denom_c)
            w_term_m = (
                sum(
                    (
                        Decimal(int(x["initial_lease_liability_cents"]))
                        * Decimal(int(x["term_months"]))
                        for x in subset
                    ),
                    _ZERO,
                )
                / denom_d
            )
            w_term_y = w_term_m / _TWELVE
            w_ibr = (
                sum(
                    (
                        Decimal(int(x["initial_lease_liability_cents"]))
                        * specs_by_id[str(x["lease_id"])]["ibr_annual_pct"]
                        for x in subset
                    ),
                    _ZERO,
                )
                / denom_d
            )
            return (
                _dec_to_float_2dp(w_term_m),
                _dec_to_float_2dp(w_term_y),
                _dec_to_float_2dp(w_ibr),
            )

    specs_by_id = {str(s["lease_id"]): s for s in lease_specs}
    wavg_term_m, wavg_term_y, wavg_ibr = _weighted_avg_term_and_ibr(leases_out, specs_by_id)
    op_wavg_term_m, _, op_wavg_ibr = _weighted_avg_term_and_ibr(op_leases, specs_by_id)
    fin_wavg_term_m, _, fin_wavg_ibr = _weighted_avg_term_and_ibr(fin_leases, specs_by_id)

    portfolio_summary: dict[str, Any] = {
        "lease_count": len(leases_out),
        "operating_lease_count": len(op_leases),
        "finance_lease_count": len(fin_leases),
        "total_initial_rou_asset_cents": tot_init_rou_c,
        "total_initial_rou_asset_usd": _cents_to_usd(tot_init_rou_c),
        "total_initial_lease_liability_cents": tot_init_liab_c,
        "total_initial_lease_liability_usd": _cents_to_usd(tot_init_liab_c),
        "operating_initial_rou_asset_cents": op_init_rou_c,
        "operating_initial_rou_asset_usd": _cents_to_usd(op_init_rou_c),
        "operating_initial_lease_liability_cents": op_init_liab_c,
        "operating_initial_lease_liability_usd": _cents_to_usd(op_init_liab_c),
        "finance_initial_rou_asset_cents": fin_init_rou_c,
        "finance_initial_rou_asset_usd": _cents_to_usd(fin_init_rou_c),
        "finance_initial_lease_liability_cents": fin_init_liab_c,
        "finance_initial_lease_liability_usd": _cents_to_usd(fin_init_liab_c),
        "short_term_liability_cents": st_liab_c,
        "short_term_liability_usd": _cents_to_usd(st_liab_c),
        "long_term_liability_cents": lt_liab_c,
        "long_term_liability_usd": _cents_to_usd(lt_liab_c),
        "report_month_ending_rou_asset_cents": rm_end_rou_c,
        "report_month_ending_rou_asset_usd": _cents_to_usd(rm_end_rou_c),
        "report_month_ending_liability_cents": rm_end_liab_c,
        "report_month_ending_liability_usd": _cents_to_usd(rm_end_liab_c),
        "report_month_short_term_liability_cents": rm_st_liab_c,
        "report_month_short_term_liability_usd": _cents_to_usd(rm_st_liab_c),
        "report_month_long_term_liability_cents": rm_lt_liab_c,
        "report_month_long_term_liability_usd": _cents_to_usd(rm_lt_liab_c),
        "total_undiscounted_payments_cents": tot_undisc_c,
        "total_undiscounted_payments_usd": _cents_to_usd(tot_undisc_c),
        "total_imputed_interest_cents": tot_imp_int_c,
        "total_imputed_interest_usd": _cents_to_usd(tot_imp_int_c),
        "total_initial_direct_costs_cents": tot_idc_c,
        "total_initial_direct_costs_usd": _cents_to_usd(tot_idc_c),
        "total_lease_incentives_cents": tot_inc_c,
        "total_lease_incentives_usd": _cents_to_usd(tot_inc_c),
        "total_lifetime_lease_cost_cents": tot_life_cost_c,
        "total_lifetime_lease_cost_usd": _cents_to_usd(tot_life_cost_c),
        "weighted_avg_remaining_term_months": wavg_term_m,
        "weighted_avg_remaining_term_years": wavg_term_y,
        "weighted_avg_discount_rate_pct": wavg_ibr,
        "operating_weighted_avg_term_months": op_wavg_term_m,
        "operating_weighted_avg_discount_rate_pct": op_wavg_ibr,
        "finance_weighted_avg_term_months": fin_wavg_term_m,
        "finance_weighted_avg_discount_rate_pct": fin_wavg_ibr,
        "period_total_lease_expense_cents": period_tot_exp_c,
        "period_total_lease_expense_usd": _cents_to_usd(period_tot_exp_c),
        "period_operating_lease_expense_cents": period_op_exp_c,
        "period_operating_lease_expense_usd": _cents_to_usd(period_op_exp_c),
        "period_finance_interest_expense_cents": period_fin_int_c,
        "period_finance_interest_expense_usd": _cents_to_usd(period_fin_int_c),
        "period_finance_rou_amortization_cents": period_fin_amort_c,
        "period_finance_rou_amortization_usd": _cents_to_usd(period_fin_amort_c),
        "period_cash_outflow_cents": period_cash_c,
        "period_cash_outflow_usd": _cents_to_usd(period_cash_c),
        "period_principal_reduction_cents": period_princ_c,
        "period_principal_reduction_usd": _cents_to_usd(period_princ_c),
    }

    # 4. ASC 842-20-50-6 Consolidated Footnote Maturity Analysis
    maturity_schedule, maturity_tieout_verified = _build_portfolio_maturity_schedule(leases_out)

    # 5. Balanced CPA ASC 842 Journal Entries (Commencement + Active Period)
    journal_entries, total_dr_c, total_cr_c, journal_balanced = _build_lease_cpa_journal(
        leases_out,
        as_of_period=resolved_period,
        report_month_index=resolved_month,
    )

    # 6. Strict Verification of All 6 Exact-Cent ASC 842 Invariants (0c drift)
    liability_conservation_verified = all(
        bool(x["liability_conservation_verified"]) for x in leases_out
    ) and sum(int(x["total_principal_reduction_cents"]) for x in leases_out) == tot_init_liab_c

    rou_conservation_verified = all(
        bool(x["rou_conservation_verified"]) for x in leases_out
    ) and sum(int(x["total_rou_amortization_cents"]) for x in leases_out) == tot_init_rou_c

    straight_line_verified = all(bool(x["straight_line_verified"]) for x in leases_out) and (
        sum(int(x["total_expense_cents"]) for x in leases_out) == tot_life_cost_c
    )

    liability_split_verified = (
        all(bool(x["liability_split_verified"]) for x in leases_out)
        and (st_liab_c + lt_liab_c) == tot_init_liab_c
        and (rm_st_liab_c + rm_lt_liab_c) == rm_end_liab_c
    )

    if not liability_conservation_verified:
        raise AssertionError("ASC 842 lease liability 0c conservation invariant violated")
    if not rou_conservation_verified:
        raise AssertionError("ASC 842 ROU asset 0c conservation invariant violated")
    if not straight_line_verified:
        raise AssertionError("ASC 842 straight-line lease cost 0c invariant violated")
    if not maturity_tieout_verified:
        raise AssertionError("ASC 842-20-50-6 footnote maturity PV 0c tie-out violated")
    if not liability_split_verified:
        raise AssertionError("ASC 842-20-45-1 ST/LT lease liability 0c split invariant violated")
    if not journal_balanced:
        raise AssertionError(
            f"ASC 842 CPA journal out of balance: DR {total_dr_c} != CR {total_cr_c}"
        )

    all_invariants_ok = (
        liability_conservation_verified
        and rou_conservation_verified
        and straight_line_verified
        and maturity_tieout_verified
        and liability_split_verified
        and journal_balanced
    )

    # 7. Alerts & Executive Compliance Status
    alerts = _build_alerts(
        leases=leases_out,
        portfolio_summary=portfolio_summary,
    )
    status = _classify_status(
        alerts=alerts,
        all_invariants_verified=all_invariants_ok,
    )

    # 8. Deterministic, Lease-Order-Invariant RFC-6962 SHA-256 Merkle Root (excludes generated_at)
    merkle_claims: list[dict[str, Any]] = [
        {
            "claim_type": "lease842_header",
            "schema_version": SCHEMA_VERSION,
            "shop_name": resolved_shop,
            "as_of_period": resolved_period,
            "report_month_index": resolved_month,
            "status": status,
            "portfolio_summary": portfolio_summary,
            "liability_conservation_verified": liability_conservation_verified,
            "rou_conservation_verified": rou_conservation_verified,
            "straight_line_verified": straight_line_verified,
            "maturity_tieout_verified": maturity_tieout_verified,
            "liability_split_verified": liability_split_verified,
            "journal_balanced": journal_balanced,
            "total_debits_cents": total_dr_c,
            "total_credits_cents": total_cr_c,
        }
    ]
    for lease in sorted(leases_out, key=lambda x: str(x["lease_id"])):
        merkle_claims.append({"claim_type": "lease", "data": lease})
    merkle_claims.append({"claim_type": "maturity_schedule", "rows": maturity_schedule})
    merkle_claims.append(
        {
            "claim_type": "lease842_cpa_journal",
            "total_debits_cents": total_dr_c,
            "total_credits_cents": total_cr_c,
            "journal_balanced": journal_balanced,
            "entries": journal_entries,
        }
    )
    merkle_claims.append(
        {
            "claim_type": "lease842_alerts",
            "alerts": alerts,
        }
    )

    leaf_hashes = [_hash_leaf(_canonical_json(claim)) for claim in merkle_claims]
    lease842_merkle_root = _merkle_root(leaf_hashes)

    # 9. Executive Summary Strings
    summary = (
        f"{resolved_shop} ASC 842 / IFRS 16 Lease Portfolio ({resolved_period}, Period {resolved_month}) "
        f"[{status}]: {len(leases_out)} lease{'s' if len(leases_out) != 1 else ''} "
        f"({len(op_leases)} Operating / {len(fin_leases)} Finance) | "
        f"Initial ROU Asset {_fmt_usd(tot_init_rou_c)} / Lease Liability {_fmt_usd(tot_init_liab_c)} "
        f"(ST {_fmt_usd(st_liab_c)} + LT {_fmt_usd(lt_liab_c)}) | "
        f"Period-{resolved_month} Lease Expense {_fmt_usd(period_tot_exp_c)} vs Cash {_fmt_usd(period_cash_c)}"
    )
    summary_text = (
        f"{summary}. Undiscounted Payments {_fmt_usd(tot_undisc_c)} - Imputed Interest "
        f"{_fmt_usd(tot_imp_int_c)} = PV Liability {_fmt_usd(tot_init_liab_c)} (0c tie-out); "
        f"Wtd Avg Term {wavg_term_m:.2f} mo ({wavg_term_y:.2f} yr), Wtd Avg IBR {wavg_ibr:.2f}%; "
        f"CPA Journal DR == CR {_fmt_usd(total_dr_c)}; {len(alerts)} alert(s) raised."
    )

    generated_at = datetime.now(timezone.utc).isoformat()

    result: dict[str, Any] = {
        "schema_version": SCHEMA_VERSION,
        "shop_name": resolved_shop,
        "as_of_period": resolved_period,
        "report_month_index": resolved_month,
        "generated_at": generated_at,
        "status": status,
        "summary": summary,
        "summary_text": summary_text,
        "portfolio_summary": portfolio_summary,
        "leases": leases_out,
        "maturity_schedule": maturity_schedule,
        "journal_entries": journal_entries,
        "total_debits_cents": total_dr_c,
        "total_credits_cents": total_cr_c,
        "total_debits_usd": _cents_to_usd(total_dr_c),
        "total_credits_usd": _cents_to_usd(total_cr_c),
        "alerts": alerts,
        "liability_conservation_verified": liability_conservation_verified,
        "rou_conservation_verified": rou_conservation_verified,
        "straight_line_verified": straight_line_verified,
        "maturity_tieout_verified": maturity_tieout_verified,
        "liability_split_verified": liability_split_verified,
        "journal_balanced": journal_balanced,
        "merkle_leaf_count": len(leaf_hashes),
        "lease842_merkle_root": lease842_merkle_root,
        "deterministic": True,
        "offline": True,
        "free": True,
    }
    result["rendered_markdown"] = format_lease_accounting_markdown(result)
    return result


# ---------------------------------------------------------------------------
# Pipe-Safe GitHub-Flavored Markdown CFO / CPA ASC 842 Renderer
# ---------------------------------------------------------------------------


def format_lease_accounting_markdown(result: dict[str, Any]) -> str:
    """Render an institutional CFO/CPA/auditor-ready pipe-safe GitHub-flavored Markdown ASC 842 report."""
    rep = _as_dict(result)
    shop = _md_escape(rep.get("shop_name") or _DEFAULT_SHOP)
    period = _md_escape(rep.get("as_of_period") or _DEFAULT_PERIOD)
    report_month = _safe_int(rep.get("report_month_index"), 1)
    schema = _md_escape(rep.get("schema_version") or SCHEMA_VERSION)
    status = _md_escape(rep.get("status") or "ASC842_COMPLIANT")
    summary = _clean_single_line(rep.get("summary") or rep.get("summary_text") or "")
    merkle = _md_escape(rep.get("lease842_merkle_root") or "")

    ps = _as_dict(rep.get("portfolio_summary"))
    leases = [x for x in (rep.get("leases") or []) if isinstance(x, dict)]
    maturity_rows = [m for m in (rep.get("maturity_schedule") or []) if isinstance(m, dict)]
    journal_entries = [j for j in (rep.get("journal_entries") or []) if isinstance(j, dict)]
    alerts = [a for a in (rep.get("alerts") or []) if isinstance(a, dict)]

    tot_rou_c = _cents_field(ps, "total_initial_rou_asset_cents", "total_initial_rou_asset_usd")
    tot_liab_c = _cents_field(
        ps, "total_initial_lease_liability_cents", "total_initial_lease_liability_usd"
    )
    st_liab_c = _cents_field(ps, "short_term_liability_cents", "short_term_liability_usd")
    lt_liab_c = _cents_field(ps, "long_term_liability_cents", "long_term_liability_usd")
    tot_undisc_c = _cents_field(
        ps, "total_undiscounted_payments_cents", "total_undiscounted_payments_usd"
    )
    tot_imp_c = _cents_field(ps, "total_imputed_interest_cents", "total_imputed_interest_usd")
    p_exp_c = _cents_field(
        ps, "period_total_lease_expense_cents", "period_total_lease_expense_usd"
    )
    p_cash_c = _cents_field(ps, "period_cash_outflow_cents", "period_cash_outflow_usd")
    w_term = _opt_float(ps, "weighted_avg_remaining_term_months")
    w_ibr = _opt_float(ps, "weighted_avg_discount_rate_pct")
    op_cnt = _safe_int(ps.get("operating_lease_count"), 0)
    fin_cnt = _safe_int(ps.get("finance_lease_count"), 0)

    def _badge(flag: bool) -> str:
        return "PASS (`0c`)" if flag else "FAIL"

    lines: list[str] = [
        f"## Omni-One ASC 842 / IFRS 16 Lease Accounting & Footnote Disclosure Report: {shop}",
        "",
        f"> **{summary or f'ASC 842 lease accounting audit ({status})'}**",
        "",
        (
            f"- **Status**: `{status}` | **As-Of Period**: `{period}` (Active Month `{report_month}`) | "
            f"**Portfolio**: `{len(leases)}` leases (`{op_cnt}` Operating / `{fin_cnt}` Finance) | "
            f"**Schema**: `{schema}`"
        ),
        (
            f"- **Balance Sheet (Commencement)**: Initial ROU Asset **`{_fmt_usd(tot_rou_c)}`** | "
            f"Initial Lease Liability **`{_fmt_usd(tot_liab_c)}`** "
            f"(Short-Term `<=12m`: **`{_fmt_usd(st_liab_c)}`** + Long-Term `>12m`: **`{_fmt_usd(lt_liab_c)}`**)"
        ),
        (
            f"- **ASC 842-20-50 Disclosures**: Undiscounted Payments **`{_fmt_usd(tot_undisc_c)}`** | "
            f"Imputed Interest **`{_fmt_usd(tot_imp_c)}`** | "
            f"Wtd Avg Term **`{f'{w_term:.2f} mo' if w_term is not None else 'N/A'}`** | "
            f"Wtd Avg IBR **`{_fmt_pct(w_ibr)}`** | "
            f"Period-{report_month} Expense **`{_fmt_usd(p_exp_c)}`** vs Cash **`{_fmt_usd(p_cash_c)}`**"
        ),
        (
            f"- **6-Way Exact-Cent ASC 842 Proofs**: "
            f"Liability {_badge(bool(rep.get('liability_conservation_verified')))} | "
            f"ROU Asset {_badge(bool(rep.get('rou_conservation_verified')))} | "
            f"Straight-Line {_badge(bool(rep.get('straight_line_verified')))} | "
            f"Maturity Tie-Out {_badge(bool(rep.get('maturity_tieout_verified')))} | "
            f"ST/LT Split {_badge(bool(rep.get('liability_split_verified')))} | "
            f"CPA Journal {_badge(bool(rep.get('journal_balanced')))}"
        ),
        f"- **RFC-6962 Lease842 Merkle Root**: `{merkle}`",
    ]

    # Section 1: Lease Portfolio Schedule & Commencement Balance Sheet
    lines.extend(["", f"### 1. Lease Portfolio Register & Commencement Valuation (`{len(leases)}`)", ""])
    if not leases:
        lines.append("_No active ASC 842 lease contracts in portfolio._")
    else:
        lines.extend(
            [
                "| Lease ID | Name | Class | Term | Base Rent | Escalation | Free Mo | IBR | Initial ROU Asset | Initial Liability | ST (`<=12m`) | LT (`>12m`) |",
                "| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
            ]
        )
        for lease in leases:
            lid = _md_escape(lease.get("lease_id") or "")
            lname = _md_escape(lease.get("name") or "")
            lcls = _md_escape(lease.get("classification") or "")
            term = _safe_int(lease.get("term_months"), 0)
            rent_c = _cents_field(lease, "base_monthly_rent_cents", "base_monthly_rent_usd")
            esc_s = _fmt_pct(_opt_float(lease, "annual_escalation_pct"))
            free_cnt = _safe_int(lease.get("free_rent_month_count"), 0)
            ibr_s = _fmt_pct(_opt_float(lease, "ibr_annual_pct"))
            rou_c = _cents_field(lease, "initial_rou_asset_cents", "initial_rou_asset_usd")
            liab_c = _cents_field(
                lease, "initial_lease_liability_cents", "initial_lease_liability_usd"
            )
            st_c = _cents_field(lease, "short_term_liability_cents", "short_term_liability_usd")
            lt_c = _cents_field(lease, "long_term_liability_cents", "long_term_liability_usd")
            lines.append(
                f"| `{lid}` | {lname} | `{lcls}` | {term} mo | {_fmt_usd(rent_c)} | {esc_s} | "
                f"{free_cnt} | {ibr_s} | **{_fmt_usd(rou_c)}** | **{_fmt_usd(liab_c)}** | "
                f"{_fmt_usd(st_c)} | {_fmt_usd(lt_c)} |"
            )

    # Section 2: Active Period Snapshot (Operating Straight-Line vs Finance Front-Loaded)
    lines.extend(["", f"### 2. Active Period `{report_month}` Expense, Amortization & Cash Flow Snapshot", ""])
    if not leases:
        lines.append("_No active period lease activity._")
    else:
        lines.extend(
            [
                "| Lease ID | Class | Cash Paid | Interest | Principal / Accretion | ROU Amortization | Total Lease Expense | Ending Liability | Ending ROU |",
                "| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
            ]
        )
        for lease in leases:
            lid = _md_escape(lease.get("lease_id") or "")
            lcls = _md_escape(lease.get("classification") or "")
            snap = _as_dict(lease.get("report_month_snapshot"))
            cash_c = _cents_field(snap, "cash_payment_cents", "cash_payment_usd")
            int_c = _cents_field(snap, "interest_cents", "interest_usd")
            princ_c = _cents_field(snap, "principal_reduction_cents", "principal_reduction_usd")
            amort_c = _cents_field(snap, "rou_amortization_cents", "rou_amortization_usd")
            exp_c = _cents_field(snap, "total_expense_cents", "total_expense_usd")
            end_l_c = _cents_field(snap, "ending_liability_cents", "ending_liability_usd")
            end_r_c = _cents_field(snap, "ending_rou_cents", "ending_rou_usd")
            lines.append(
                f"| `{lid}` | `{lcls}` | {_fmt_usd(cash_c)} | {_fmt_usd(int_c)} | "
                f"{_fmt_usd(princ_c, signed=princ_c < 0)} | {_fmt_usd(amort_c)} | "
                f"**{_fmt_usd(exp_c)}** | {_fmt_usd(end_l_c)} | {_fmt_usd(end_r_c)} |"
            )

    # Section 3: ASC 842-20-50-6 Footnote Maturity Analysis & PV Tie-Out
    lines.extend(["", "### 3. ASC 842-20-50-6 Footnote Maturity Analysis & PV Tie-Out", ""])
    if not maturity_rows:
        lines.append("_No maturity schedule rows available._")
    else:
        lines.extend(
            [
                "| Maturity Bucket | Operating Leases | Finance Leases | Total Portfolio |",
                "| --- | ---: | ---: | ---: |",
            ]
        )
        for row in maturity_rows:
            bucket = _md_escape(row.get("bucket") or "")
            rtype = str(row.get("row_type") or "")
            op_c = _cents_field(row, "operating_cents", "operating_usd")
            fin_c = _cents_field(row, "finance_cents", "finance_usd")
            tot_c = _cents_field(row, "total_cents", "total_usd")
            if rtype in ("SUBTOTAL", "TIE_OUT"):
                lines.append(
                    f"| **{bucket}** | **{_fmt_usd(op_c)}** | **{_fmt_usd(fin_c)}** | **{_fmt_usd(tot_c)}** |"
                )
            else:
                lines.append(
                    f"| {bucket} | {_fmt_usd(op_c)} | {_fmt_usd(fin_c)} | {_fmt_usd(tot_c)} |"
                )

    # Section 4: Balanced CPA ASC 842 Journal Entries
    lines.extend(
        [
            "",
            f"### 4. Balanced CPA ASC 842 Journal Entries (Commencement + Period `{report_month}`)",
            "",
        ]
    )
    if not journal_entries:
        lines.append("_No ASC 842 journal entries posted (`$0.00` DR == `$0.00` CR)._")
    else:
        lines.extend(
            [
                "| Entry Type | GL Account | Account Name | Type | Debit | Credit | Memo |",
                "| --- | --- | --- | --- | ---: | ---: | --- |",
            ]
        )
        sum_dr_c = 0
        sum_cr_c = 0
        for entry in journal_entries:
            etype = _md_escape(entry.get("entry_type") or "")
            acode = _md_escape(entry.get("account_code") or "")
            aname = _md_escape(entry.get("account_name") or "")
            atype = _md_escape(entry.get("account_type") or "")
            dr_c = _cents_field(entry, "debit_cents", "debit_usd")
            cr_c = _cents_field(entry, "credit_cents", "credit_usd")
            sum_dr_c += dr_c
            sum_cr_c += cr_c
            dr_s = _fmt_usd(dr_c) if dr_c > 0 else ""
            cr_s = _fmt_usd(cr_c) if cr_c > 0 else ""
            memo = _md_escape(entry.get("memo") or "")
            lines.append(
                f"| `{etype}` | `{acode}` | {aname} | `{atype}` | {dr_s} | {cr_s} | {memo} |"
            )
        lines.append(
            f"| **TOTAL** | | **Balanced ASC 842 CPA Journal (`0c` drift)** | | "
            f"**{_fmt_usd(sum_dr_c)}** | **{_fmt_usd(sum_cr_c)}** | |"
        )

    # Section 5: ASC 842 Alerts & Audit Disclosures
    lines.extend(["", f"### 5. ASC 842 Lease Alerts & Audit Disclosures (`{len(alerts)}`)", ""])
    if not alerts:
        lines.append("_No free-rent accretion, finance lease debt, escalation, or concentration alerts raised._")
    else:
        lines.extend(
            [
                "| Severity | Code | Scope | Impact | Title | Detail |",
                "| --- | --- | --- | ---: | --- | --- |",
            ]
        )
        for alert in alerts:
            sev = _md_escape(alert.get("severity") or "INFO").upper()
            code = _md_escape(alert.get("code") or "")
            scope = _md_escape(alert.get("scope") or "PORTFOLIO")
            amt_c = _cents_field(alert, "amount_cents", "amount_usd")
            title = _md_escape(alert.get("title") or "")
            msg = _md_escape(alert.get("message") or "")
            lines.append(
                f"| `{sev}` | `{code}` | `{scope}` | {_fmt_usd(amt_c)} | **{title}** | {msg} |"
            )

    # Section 6: Cryptographic Integrity Anchor
    lines.extend(
        [
            "",
            "### 6. Cryptographic Integrity Anchor (RFC-6962 SHA-256)",
            "",
            f"- **Lease842 Merkle Root**: `{merkle}`",
            (
                f"- **Invariants**: "
                f"Liability {_badge(bool(rep.get('liability_conservation_verified')))} | "
                f"ROU {_badge(bool(rep.get('rou_conservation_verified')))} | "
                f"Straight-Line {_badge(bool(rep.get('straight_line_verified')))} | "
                f"Maturity {_badge(bool(rep.get('maturity_tieout_verified')))} | "
                f"ST/LT Split {_badge(bool(rep.get('liability_split_verified')))} | "
                f"CPA Journal {_badge(bool(rep.get('journal_balanced')))}"
            ),
        ]
    )

    return "\n".join(lines).rstrip() + "\n"


__all__ = [
    "SCHEMA_VERSION",
    "LEASE_ACCOUNTING_SCHEMA_VERSION",
    "LEASE_CLASSIFICATIONS",
    "LEASE_STATUSES",
    "ALERT_CODES",
    "ALERT_SEVERITIES",
    "LEASE_CHART_OF_ACCOUNTS",
    "demo_lease_accounting_payload",
    "audit_leases",
    "format_lease_accounting_markdown",
]
