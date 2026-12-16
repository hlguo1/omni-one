"""
Margin Sentinel — Longitudinal Drift & Early-Warning Engine.
=============================================================
100% deterministic, stdlib-only, offline, $0 pure sidecar that monitors a
chronological series of Omni-One Daily Closes (full close bundles or compact
`CloseMemory` history rows) to detect silent margin erosion before it compounds
into a monthly profit crisis.

Statistical Foundation (zero LLM arithmetic, outlier-robust):
  1. Historical Baseline Window:
     Uses `series[:-1]` for `len >= 3` (or full series for `len < 3`), preventing
     a sudden latest-day shock or multi-day silent creep from contaminating the
     reference distribution (50% breakdown point via Median & MAD).
  2. Exact Robust Statistics:
     - Median & MAD (Median Absolute Deviation)
     - Iglewicz-Hoaglin Modified Z-Score: `0.6745 * (latest - median) / mad`,
       with a deterministic relative/bps fallback when `mad == 0` so flat
       baselines still catch real shifts without dividing by zero.
     - Tukey Q1 / Q3 / IQR & 1.5*IQR fences
     - OLS linear trend slope per close (`improving | stable | deteriorating`)
  3. Six Dollar-Quantified Early-Warning Detectors:
     - `margin_erosion`:       margin_pct <= -2.0 pts (-200 bps) or mod-z <= -2.5
     - `fee_rate_creep`:       fees/gmv >= +0.75 pts (+75 bps) or mod-z >= 2.5
     - `shipping_ratio_spike`: shipping/gmv >= +1.0 pt (+100 bps) or mod-z >= 2.5
     - `cogs_drift`:           cogs/gmv >= +1.5 pts (+150 bps) or mod-z >= 2.5
     - `gmv_velocity_drop`:    gmv <= -20% AND (mod-z <= -2.0 or < lower fence)
     - `risk_exposure_surge`:  money_at_risk >= +$50 AND (>= +50% or mod-z >= 2.5)
  4. Non-Overlapping 30-Day Dollar Impact Accounting:
     Because `margin_pct = 100% - fee_rate - shipping_rate - cogs_rate`, cost-rate
     drags overlap with composite `margin_erosion`. Total 30-day impact takes
     `max(margin_erosion_drag, fee_drag + shipping_drag + cogs_drag)` plus
     independent `gmv_velocity_drop` (profit-weighted 30d drag) and conservative
     1x `risk_exposure_surge` incremental exposure — never double-counting.
  5. VCP Cryptographic Chain Audit:
     Verifies consecutive `chain_prev == prior.chain_hash` links (and full
     SHA-256 `compute_chain_hash` integrity when explicit proof roots + shop
     metadata are present).

Pure sidecar: NEVER mutates caller inputs.
"""
from __future__ import annotations

import math
import random
from datetime import date, timedelta
from typing import Any

from omni_one.core.proof import (
    GENESIS_CHAIN,
    canonical_json,
    compute_chain_hash,
    compute_close_digest,
    sha256_text,
)

SENTINEL_SCHEMA_VERSION = "sentinel-1.0"

_MOD_Z_CONSTANT = 0.6745
_MEAN_AD_TO_MAD_SCALE = 0.84535  # 0.6745 / (1 / 1.253314): aligns MeanAD fallback with Iglewicz-Hoaglin
_HEX_CHARS = frozenset("0123456789abcdefABCDEF")

_METRIC_ORDER: tuple[str, ...] = (
    "margin_pct",
    "fee_rate_pct",
    "shipping_rate_pct",
    "cogs_rate_pct",
    "gmv",
    "money_at_risk_usd",
)

_METRIC_SPECS: dict[str, dict[str, Any]] = {
    "margin_pct": {
        "label": "True Margin (%)",
        "unit": "pct",
        "higher_is_better": True,
        "slope_eps": 0.15,
        "flat_floor_abs": 0.54,  # 54 bps -> |mod_z| == 2.5 aligns with 200 bps threshold
        "flat_floor_rel": 0.0,
    },
    "fee_rate_pct": {
        "label": "Fee Rate (% GMV)",
        "unit": "pct",
        "higher_is_better": False,
        "slope_eps": 0.05,
        "flat_floor_abs": 0.20,  # 20 bps -> |mod_z| == 2.5 aligns with 75 bps threshold
        "flat_floor_rel": 0.0,
    },
    "shipping_rate_pct": {
        "label": "Shipping Rate (% GMV)",
        "unit": "pct",
        "higher_is_better": False,
        "slope_eps": 0.08,
        "flat_floor_abs": 0.27,  # 27 bps -> |mod_z| == 2.5 aligns with 100 bps threshold
        "flat_floor_rel": 0.0,
    },
    "cogs_rate_pct": {
        "label": "COGS Rate (% GMV)",
        "unit": "pct",
        "higher_is_better": False,
        "slope_eps": 0.10,
        "flat_floor_abs": 0.40,  # 40 bps -> |mod_z| == 2.5 aligns with 150 bps threshold
        "flat_floor_rel": 0.0,
    },
    "gmv": {
        "label": "Daily GMV ($)",
        "unit": "usd",
        "higher_is_better": True,
        "slope_eps": 1.0,
        "slope_rel": 0.015,
        "flat_floor_abs": 10.0,
        "flat_floor_rel": 0.05,
    },
    "money_at_risk_usd": {
        "label": "Money at Risk ($)",
        "unit": "usd",
        "higher_is_better": False,
        "slope_eps": 5.0,
        "slope_rel": 0.03,
        "flat_floor_abs": 10.0,
        "flat_floor_rel": 0.05,
    },
}

_SEVERITY_RANK: dict[str, int] = {
    "WATCH": 1,
    "ALERT": 2,
    "CRITICAL": 3,
}

_COST_RATE_ALERT_CODES = frozenset({"fee_rate_creep", "shipping_ratio_spike", "cogs_drift"})


def _as_dict(value: Any) -> dict[str, Any]:
    return value if isinstance(value, dict) else {}


def _to_float(value: Any) -> float | None:
    if value is None or isinstance(value, bool):
        return None
    try:
        num = float(value)
    except (TypeError, ValueError):
        return None
    if math.isnan(num) or math.isinf(num):
        return None
    return num


def _to_int(value: Any, default: int) -> int:
    if value is None or isinstance(value, bool):
        return default
    try:
        num = float(value)
        if math.isnan(num) or math.isinf(num):
            return default
        return int(round(num))
    except (TypeError, ValueError):
        return default


def _is_sha256_hex(value: str) -> bool:
    return len(value) == 64 and all(ch in _HEX_CHARS for ch in value)


def _pick_metric(kpis: dict[str, Any], data: dict[str, Any], raw: dict[str, Any], key: str) -> float | None:
    for container in (kpis, data, raw):
        if key in container:
            val = _to_float(container.get(key))
            if val is not None:
                return val
    return None


def _normalize_observation(raw: dict[str, Any], idx: int) -> dict[str, Any]:
    """Normalize either a full Daily Close dict or a compact CloseMemory history row."""
    kpis = _as_dict(raw.get("kpis"))
    data = _as_dict(raw.get("data"))
    proof = _as_dict(raw.get("proof"))

    seq_raw = _to_int(raw.get("seq"), idx + 1)
    seq = seq_raw if seq_raw > 0 else (idx + 1)
    date_str = str(raw.get("date") or proof.get("date") or "").strip()
    obs_shop = str(raw.get("shop") or proof.get("shop") or "").strip()

    gmv = _pick_metric(kpis, data, raw, "gmv")
    gmv_val = gmv if gmv is not None else 0.0

    fees_raw = _pick_metric(kpis, data, raw, "fees")
    fees_val = fees_raw if fees_raw is not None else 0.0

    shipping_raw = _pick_metric(kpis, data, raw, "shipping")
    shipping_val = shipping_raw if shipping_raw is not None else 0.0

    cogs_raw = _pick_metric(kpis, data, raw, "cogs")
    cogs_val = cogs_raw if cogs_raw is not None else 0.0

    tp_raw = _pick_metric(kpis, data, raw, "true_profit")
    true_profit = tp_raw if tp_raw is not None else gmv_val - fees_val - shipping_val - cogs_val

    margin_raw = _pick_metric(kpis, data, raw, "margin_pct")
    if margin_raw is not None:
        margin_pct = margin_raw
    elif gmv_val > 0.0:
        margin_pct = (true_profit / gmv_val) * 100.0
    else:
        margin_pct = 0.0

    risk_raw = _pick_metric(kpis, data, raw, "money_at_risk_usd")
    money_at_risk = risk_raw if risk_raw is not None else 0.0

    if gmv_val > 0.0:
        fee_rate_pct = (fees_val / gmv_val) * 100.0
        shipping_rate_pct = (shipping_val / gmv_val) * 100.0
        cogs_rate_pct = (cogs_val / gmv_val) * 100.0
    else:
        fee_rate_pct = 0.0
        shipping_rate_pct = 0.0
        cogs_rate_pct = 0.0

    chain_prev = str(proof.get("chain_prev") or raw.get("chain_prev") or "").strip()
    chain_hash = str(proof.get("chain_hash") or raw.get("chain_hash") or "").strip()
    close_digest = str(proof.get("close_digest") or raw.get("close_digest") or "").strip()
    evidence_root = str(
        proof.get("evidence_root") or data.get("evidence_root") or raw.get("evidence_root") or ""
    ).strip()
    inputs_root = str(
        proof.get("inputs_root") or data.get("inputs_root") or raw.get("inputs_root") or ""
    ).strip()
    raw_cc = proof.get("claim_count") if "claim_count" in proof else data.get("claim_count", raw.get("claim_count"))
    raw_fc = (
        proof.get("input_files_count")
        if "input_files_count" in proof
        else data.get("input_files_count", raw.get("input_files_count"))
    )
    claim_count = raw_cc if isinstance(raw_cc, int) and not isinstance(raw_cc, bool) else None
    input_files_count = raw_fc if isinstance(raw_fc, int) and not isinstance(raw_fc, bool) else None

    return {
        "index": idx,
        "seq": seq,
        "date": date_str,
        "shop": obs_shop,
        "gmv": gmv_val,
        "fees": fees_val,
        "shipping": shipping_val,
        "cogs": cogs_val,
        "true_profit": true_profit,
        "margin_pct": margin_pct,
        "fee_rate_pct": fee_rate_pct,
        "shipping_rate_pct": shipping_rate_pct,
        "cogs_rate_pct": cogs_rate_pct,
        "money_at_risk_usd": money_at_risk,
        "chain_prev": chain_prev,
        "chain_hash": chain_hash,
        "close_digest": close_digest,
        "evidence_root": evidence_root,
        "inputs_root": inputs_root,
        "claim_count": claim_count,
        "input_files_count": input_files_count,
    }


# ---------------------------------------------------------------------------
# Pure stdlib robust statistics
# ---------------------------------------------------------------------------


def _median(values: list[float]) -> float:
    n = len(values)
    if n == 0:
        return 0.0
    ordered = sorted(values)
    mid = n // 2
    if n % 2 == 1:
        return ordered[mid]
    return (ordered[mid - 1] + ordered[mid]) / 2.0


def _mad(values: list[float], med: float | None = None) -> float:
    if len(values) < 2:
        return 0.0
    m = _median(values) if med is None else med
    return _median([abs(x - m) for x in values])


def _tukey_quartiles(values: list[float]) -> tuple[float, float, float, float, float]:
    """Return `(q1, q3, iqr, lower_fence, upper_fence)` via exact Tukey hinges."""
    n = len(values)
    if n == 0:
        return 0.0, 0.0, 0.0, 0.0, 0.0
    if n == 1:
        v = values[0]
        return v, v, 0.0, v, v
    ordered = sorted(values)
    mid = n // 2
    lower = ordered[:mid]
    upper = ordered[mid:] if n % 2 == 0 else ordered[mid + 1 :]
    q1 = _median(lower)
    q3 = _median(upper)
    iqr = q3 - q1
    lower_fence = q1 - 1.5 * iqr
    upper_fence = q3 + 1.5 * iqr
    return q1, q3, iqr, lower_fence, upper_fence


def _ols_slope(values: list[float]) -> float:
    """Compute exact ordinary least squares slope per observation index."""
    n = len(values)
    if n < 2:
        return 0.0
    x_mean = (n - 1) / 2.0
    y_mean = sum(values) / n
    sxx = (n * (n * n - 1)) / 12.0
    if sxx <= 0.0:
        return 0.0
    sxy = sum((i - x_mean) * (y - y_mean) for i, y in enumerate(values))
    return sxy / sxx


def _modified_z(
    latest: float,
    baseline: list[float],
    med: float,
    mad_val: float,
    *,
    flat_floor_abs: float,
    flat_floor_rel: float,
) -> float:
    """Compute Iglewicz-Hoaglin Modified Z-Score with flat-baseline (`mad == 0`) fallback."""
    delta = latest - med
    if delta == 0.0:
        return 0.0
    if mad_val > 0.0:
        return _MOD_Z_CONSTANT * delta / mad_val
    # Flat or >50%-constant baseline: fall back to MeanAD (when meaningful) floored by
    # a domain-calibrated relative/bps scale so zero-MAD baselines still detect real shifts.
    mean_ad = (sum(abs(x - med) for x in baseline) / len(baseline)) if baseline else 0.0
    floor_scale = max(flat_floor_abs, abs(med) * flat_floor_rel)
    effective_mad = max(mean_ad * _MEAN_AD_TO_MAD_SCALE, floor_scale)
    if effective_mad <= 0.0:
        return 0.0
    return _MOD_Z_CONSTANT * delta / effective_mad


def _classify_trend(
    slope: float,
    baseline_median: float,
    spec: dict[str, Any],
    observations: int,
) -> str:
    if observations < 2:
        return "stable"
    threshold = max(
        float(spec.get("slope_eps", 0.0)),
        abs(baseline_median) * float(spec.get("slope_rel", 0.0)),
    )
    if abs(slope) < threshold:
        return "stable"
    higher_is_better = bool(spec.get("higher_is_better", True))
    if slope > 0.0:
        return "improving" if higher_is_better else "deteriorating"
    return "deteriorating" if higher_is_better else "improving"


def _compute_metric_stats(metric_key: str, values: list[float]) -> dict[str, Any]:
    spec = _METRIC_SPECS[metric_key]
    n = len(values)
    if n == 0:
        return {
            "baseline_median": 0.0,
            "mad": 0.0,
            "q1": 0.0,
            "q3": 0.0,
            "iqr": 0.0,
            "lower_fence": 0.0,
            "upper_fence": 0.0,
            "latest": 0.0,
            "delta": 0.0,
            "modified_z": 0.0,
            "slope_per_close": 0.0,
            "trend": "stable",
        }

    baseline = values[:-1] if n >= 3 else list(values)
    latest = values[-1]
    med = _median(baseline)
    mad_val = _mad(baseline, med)
    q1, q3, iqr, lower_fence, upper_fence = _tukey_quartiles(baseline)
    delta = latest - med
    mod_z = _modified_z(
        latest,
        baseline,
        med,
        mad_val,
        flat_floor_abs=float(spec["flat_floor_abs"]),
        flat_floor_rel=float(spec["flat_floor_rel"]),
    )
    slope = _ols_slope(values)
    trend = _classify_trend(slope, med, spec, n)

    return {
        "baseline_median": round(med, 4),
        "mad": round(mad_val, 4),
        "q1": round(q1, 4),
        "q3": round(q3, 4),
        "iqr": round(iqr, 4),
        "lower_fence": round(lower_fence, 4),
        "upper_fence": round(upper_fence, 4),
        "latest": round(latest, 4),
        "delta": round(delta, 4),
        "modified_z": round(mod_z, 3),
        "slope_per_close": round(slope, 4),
        "trend": trend,
    }


# ---------------------------------------------------------------------------
# VCP longitudinal hash-chain audit
# ---------------------------------------------------------------------------


def _audit_series_vcp_chain(obs: list[dict[str, Any]]) -> dict[str, Any]:
    """Verify VCP hash-chain continuity across consecutive observations in `obs`."""
    n = len(obs)
    if n < 2:
        return {
            "checked": False,
            "links_checked": 0,
            "chain_intact": False,
            "broken_indices": [],
        }

    has_any_chain = any(o["chain_hash"] or o["chain_prev"] for o in obs)
    if not has_any_chain:
        return {
            "checked": False,
            "links_checked": 0,
            "chain_intact": False,
            "broken_indices": [],
        }

    broken: set[int] = set()
    links_checked = 0

    for i in range(1, n):
        prev_hash = obs[i - 1]["chain_hash"]
        curr_prev = obs[i]["chain_prev"]
        links_checked += 1
        if not prev_hash or not curr_prev or curr_prev != prev_hash:
            broken.add(i)

    # When an entry includes explicit shop + full 64-hex SHA-256 VCP proof fields,
    # also verify its self-hash via `compute_chain_hash` so tampering even the tail
    # entry's chain_hash is caught.
    for i, entry in enumerate(obs):
        if (
            entry["shop"]
            and entry["date"]
            and entry["chain_prev"]
            and _is_sha256_hex(entry["chain_hash"])
            and _is_sha256_hex(entry["close_digest"])
            and _is_sha256_hex(entry["evidence_root"])
            and _is_sha256_hex(entry["inputs_root"])
        ):
            recomputed = compute_chain_hash(
                entry["chain_prev"],
                entry["close_digest"],
                entry["evidence_root"],
                entry["inputs_root"],
                entry["shop"],
                entry["date"],
                claim_count=entry.get("claim_count"),
                input_files_count=entry.get("input_files_count"),
            )
            if recomputed != entry["chain_hash"]:
                broken.add(i)

    broken_list = sorted(broken)
    return {
        "checked": links_checked > 0,
        "links_checked": links_checked,
        "chain_intact": links_checked > 0 and len(broken_list) == 0,
        "broken_indices": broken_list,
    }


# ---------------------------------------------------------------------------
# Six dollar-quantified early-warning anomaly detectors
# ---------------------------------------------------------------------------


def _detect_anomalies(
    metrics: dict[str, dict[str, Any]],
    latest_obs: dict[str, Any],
) -> list[dict[str, Any]]:
    alerts: list[dict[str, Any]] = []
    latest_gmv = max(0.0, float(latest_obs["gmv"]))
    citation = f"[sentinel:close_{int(latest_obs['seq'])}]"

    # 1. Margin erosion: <= -2.0 pct pts (-200 bps) or modified_z <= -2.5
    m_stat = metrics["margin_pct"]
    m_delta = float(m_stat["delta"])
    m_z = float(m_stat["modified_z"])
    if m_delta <= -2.0 or m_z <= -2.5:
        if m_delta <= -5.0 or m_z <= -4.5:
            sev = "CRITICAL"
        elif m_delta <= -2.5 or m_z <= -3.0:
            sev = "ALERT"
        else:
            sev = "WATCH"
        impact_30d = round(abs(m_delta / 100.0) * latest_gmv * 30.0, 2)
        alerts.append(
            {
                "code": "margin_erosion",
                "severity": sev,
                "metric": "margin_pct",
                "baseline": round(float(m_stat["baseline_median"]), 2),
                "latest": round(float(m_stat["latest"]), 2),
                "delta": round(m_delta, 2),
                "modified_z": round(m_z, 3),
                "estimated_30d_impact_usd": impact_30d,
                "title": (
                    f"True margin eroded {m_delta:+.2f} pts "
                    f"({float(m_stat['baseline_median']):.2f}% -> {float(m_stat['latest']):.2f}%)"
                ),
                "action": (
                    "Audit fee, shipping, and supplier COGS drivers immediately; "
                    "pause margin-dilutive promos until contribution margin recovers."
                ),
                "citation": citation,
            }
        )

    # 2. Fee rate creep: >= +0.75 pct pts (+75 bps) or modified_z >= 2.5
    f_stat = metrics["fee_rate_pct"]
    f_delta = float(f_stat["delta"])
    f_z = float(f_stat["modified_z"])
    if latest_gmv > 0.0 and (f_delta >= 0.75 or f_z >= 2.5):
        if f_delta >= 2.5 or f_z >= 4.5:
            sev = "CRITICAL"
        elif f_delta >= 1.25 or f_z >= 3.0:
            sev = "ALERT"
        else:
            sev = "WATCH"
        impact_30d = round(abs(f_delta / 100.0) * latest_gmv * 30.0, 2)
        alerts.append(
            {
                "code": "fee_rate_creep",
                "severity": sev,
                "metric": "fee_rate_pct",
                "baseline": round(float(f_stat["baseline_median"]), 2),
                "latest": round(float(f_stat["latest"]), 2),
                "delta": round(f_delta, 2),
                "modified_z": round(f_z, 3),
                "estimated_30d_impact_usd": impact_30d,
                "title": (
                    f"Fee rate crept up {f_delta:+.2f} pts "
                    f"({float(f_stat['baseline_median']):.2f}% -> {float(f_stat['latest']):.2f}% of GMV)"
                ),
                "action": (
                    "Audit marketplace & payment processor take-rates, review offsite-ad or "
                    "surcharge lines, and shift mix or adjust list pricing."
                ),
                "citation": citation,
            }
        )

    # 3. Shipping ratio spike: >= +1.0 pct pt (+100 bps) or modified_z >= 2.5
    s_stat = metrics["shipping_rate_pct"]
    s_delta = float(s_stat["delta"])
    s_z = float(s_stat["modified_z"])
    if latest_gmv > 0.0 and (s_delta >= 1.0 or s_z >= 2.5):
        if s_delta >= 3.0 or s_z >= 4.5:
            sev = "CRITICAL"
        elif s_delta >= 1.5 or s_z >= 3.0:
            sev = "ALERT"
        else:
            sev = "WATCH"
        impact_30d = round(abs(s_delta / 100.0) * latest_gmv * 30.0, 2)
        alerts.append(
            {
                "code": "shipping_ratio_spike",
                "severity": sev,
                "metric": "shipping_rate_pct",
                "baseline": round(float(s_stat["baseline_median"]), 2),
                "latest": round(float(s_stat["latest"]), 2),
                "delta": round(s_delta, 2),
                "modified_z": round(s_z, 3),
                "estimated_30d_impact_usd": impact_30d,
                "title": (
                    f"Shipping ratio spiked {s_delta:+.2f} pts "
                    f"({float(s_stat['baseline_median']):.2f}% -> {float(s_stat['latest']):.2f}% of GMV)"
                ),
                "action": (
                    "Inspect carrier DIM-weight and zone surcharges, raise the free-shipping "
                    "threshold, or re-rate parcel dimensions."
                ),
                "citation": citation,
            }
        )

    # 4. COGS drift: >= +1.5 pct pts (+150 bps) or modified_z >= 2.5
    c_stat = metrics["cogs_rate_pct"]
    c_delta = float(c_stat["delta"])
    c_z = float(c_stat["modified_z"])
    if latest_gmv > 0.0 and (c_delta >= 1.5 or c_z >= 2.5):
        if c_delta >= 4.0 or c_z >= 4.5:
            sev = "CRITICAL"
        elif c_delta >= 2.0 or c_z >= 3.0:
            sev = "ALERT"
        else:
            sev = "WATCH"
        impact_30d = round(abs(c_delta / 100.0) * latest_gmv * 30.0, 2)
        alerts.append(
            {
                "code": "cogs_drift",
                "severity": sev,
                "metric": "cogs_rate_pct",
                "baseline": round(float(c_stat["baseline_median"]), 2),
                "latest": round(float(c_stat["latest"]), 2),
                "delta": round(c_delta, 2),
                "modified_z": round(c_z, 3),
                "estimated_30d_impact_usd": impact_30d,
                "title": (
                    f"COGS ratio drifted up {c_delta:+.2f} pts "
                    f"({float(c_stat['baseline_median']):.2f}% -> {float(c_stat['latest']):.2f}% of GMV)"
                ),
                "action": (
                    "Check recent supplier invoices for unit-cost increases, inspect low-margin "
                    "SKU mix shift, and renegotiate supplier pricing or update retail prices."
                ),
                "citation": citation,
            }
        )

    # 5. GMV velocity drop: <= -20% AND (modified_z <= -2.0 or below lower Tukey fence)
    g_stat = metrics["gmv"]
    g_base = float(g_stat["baseline_median"])
    g_latest = float(g_stat["latest"])
    g_delta = float(g_stat["delta"])
    g_z = float(g_stat["modified_z"])
    g_low_fence = float(g_stat["lower_fence"])
    if g_base > 0.0:
        g_pct_change = g_delta / g_base
        if g_pct_change <= -0.20 and (g_z <= -2.0 or g_latest < g_low_fence):
            if g_pct_change <= -0.40 or g_z <= -4.5:
                sev = "CRITICAL"
            elif g_pct_change <= -0.25 or g_z <= -3.0:
                sev = "ALERT"
            else:
                sev = "WATCH"
            base_margin_frac = float(m_stat["baseline_median"]) / 100.0
            profit_factor = base_margin_frac if base_margin_frac > 0.0 else 1.0
            impact_30d = round(abs(g_delta) * profit_factor * 30.0, 2)
            alerts.append(
                {
                    "code": "gmv_velocity_drop",
                    "severity": sev,
                    "metric": "gmv",
                    "baseline": round(g_base, 2),
                    "latest": round(g_latest, 2),
                    "delta": round(g_delta, 2),
                    "modified_z": round(g_z, 3),
                    "estimated_30d_impact_usd": impact_30d,
                    "title": (
                        f"GMV velocity dropped {g_pct_change * 100.0:.1f}% "
                        f"(${g_base:,.2f} -> ${g_latest:,.2f})"
                    ),
                    "action": (
                        "Verify hero-SKU inventory availability, storefront checkout health, "
                        "and ad/traffic conversion rate immediately."
                    ),
                    "citation": citation,
                }
            )

    # 6. Risk exposure surge: >= +$50 AND (>= +50% over baseline or modified_z >= 2.5)
    r_stat = metrics["money_at_risk_usd"]
    r_base = float(r_stat["baseline_median"])
    r_latest = float(r_stat["latest"])
    r_delta = float(r_stat["delta"])
    r_z = float(r_stat["modified_z"])
    rel_surge = (r_base <= 0.0) or ((r_delta / r_base) >= 0.50)
    if r_delta >= 50.0 and (rel_surge or r_z >= 2.5):
        if r_delta >= 250.0 or r_z >= 5.0:
            sev = "CRITICAL"
        elif r_delta >= 100.0 or r_z >= 3.0:
            sev = "ALERT"
        else:
            sev = "WATCH"
        # Conservative 1x incremental exposure delta (avoids inflating lingering tickets by 30x).
        impact_30d = round(r_delta, 2)
        alerts.append(
            {
                "code": "risk_exposure_surge",
                "severity": sev,
                "metric": "money_at_risk_usd",
                "baseline": round(r_base, 2),
                "latest": round(r_latest, 2),
                "delta": round(r_delta, 2),
                "modified_z": round(r_z, 3),
                "estimated_30d_impact_usd": impact_30d,
                "title": (
                    f"Money at risk surged +${r_delta:,.2f} "
                    f"(${r_base:,.2f} -> ${r_latest:,.2f})"
                ),
                "action": (
                    "Clear P0 customer reply queue within 2 hours and proactively resolve "
                    "delayed/damaged orders before refunds and 1-star reviews lock in."
                ),
                "citation": citation,
            }
        )

    alerts.sort(
        key=lambda a: (
            -_SEVERITY_RANK.get(str(a["severity"]), 0),
            -float(a["estimated_30d_impact_usd"]),
            -abs(float(a["modified_z"])),
            str(a["code"]),
        )
    )
    return alerts


def _compute_total_30d_impact(alerts: list[dict[str, Any]]) -> float:
    """Compute non-overlapping 30-day dollar drag across flagged alerts.

    Cost-rate alerts (`fee_rate_creep`, `shipping_ratio_spike`, `cogs_drift`)
    are direct components of composite `margin_erosion`, so we take
    `max(margin_erosion_drag, sum(cost_rate_drags))` to avoid double-counting,
    then add independent volume (`gmv_velocity_drop`) and exposure
    (`risk_exposure_surge`) impacts.
    """
    margin_drag = sum(
        float(a["estimated_30d_impact_usd"])
        for a in alerts
        if a["code"] == "margin_erosion"
    )
    cost_rate_drag = sum(
        float(a["estimated_30d_impact_usd"])
        for a in alerts
        if a["code"] in _COST_RATE_ALERT_CODES
    )
    independent_drag = sum(
        float(a["estimated_30d_impact_usd"])
        for a in alerts
        if a["code"] not in _COST_RATE_ALERT_CODES and a["code"] != "margin_erosion"
    )
    return round(max(margin_drag, cost_rate_drag) + independent_drag, 2)


def _compute_severity_and_status(
    alerts: list[dict[str, Any]],
    *,
    sufficient_history: bool,
) -> tuple[int, str]:
    if not sufficient_history:
        return 0, "INSUFFICIENT_DATA"
    if not alerts:
        return 0, "HEALTHY"

    score = 0
    max_rank = 0
    for alert in alerts:
        sev = str(alert["severity"])
        rank = _SEVERITY_RANK.get(sev, 1)
        if rank > max_rank:
            max_rank = rank
        abs_z = abs(float(alert.get("modified_z", 0.0)))
        if sev == "CRITICAL":
            score += 45 + min(12, int(abs_z))
        elif sev == "ALERT":
            score += 28 + min(8, int(abs_z))
        else:
            score += 15 + min(5, int(abs_z))

    score = max(0, min(100, score))
    if max_rank >= 3 or score >= 70:
        status = "CRITICAL"
    elif max_rank >= 2 or score >= 35:
        status = "ALERT"
    else:
        status = "WATCH"
    return score, status


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------


def analyze_margin_sentinel(
    series: list[dict[str, Any]],
    *,
    shop: str = "our shop",
    min_history: int = 3,
) -> dict[str, Any]:
    """Analyze a chronological close series for longitudinal margin drift & anomalies.

    Pure sidecar: NEVER mutates `series` or any nested dicts. Accepts either full
    Daily Close dicts (`{"date", "kpis", "proof"}`) or compact `CloseMemory`
    history rows (`{"seq", "date", "gmv", "true_profit", "margin_pct", ..., "data"}`).
    """
    required_history = max(1, int(min_history))
    obs = [
        _normalize_observation(item, idx)
        for idx, item in enumerate(series or [])
        if isinstance(item, dict)
    ]
    n = len(obs)
    sufficient_history = n >= required_history

    inferred_shop = ""
    for entry in reversed(obs):
        if entry["shop"]:
            inferred_shop = entry["shop"]
            break
    effective_shop = (
        shop.strip()
        if (shop and shop.strip() and shop.strip() != "our shop")
        else (inferred_shop or (shop.strip() if shop else "our shop") or "our shop")
    )

    metrics: dict[str, dict[str, Any]] = {
        key: _compute_metric_stats(key, [float(o[key]) for o in obs])
        for key in _METRIC_ORDER
    }

    vcp_chain = _audit_series_vcp_chain(obs)
    alerts = _detect_anomalies(metrics, obs[-1]) if (sufficient_history and n > 0) else []
    total_impact = _compute_total_30d_impact(alerts)
    severity_score, status = _compute_severity_and_status(
        alerts,
        sufficient_history=sufficient_history,
    )

    chain_tag = ""
    if vcp_chain["checked"]:
        chain_tag = " · VCP CHAIN INTACT" if vcp_chain["chain_intact"] else " · VCP CHAIN BROKEN"

    if not sufficient_history:
        needed = max(0, required_history - n)
        summary = (
            f"INSUFFICIENT_DATA ({n}/{required_history} closes) — "
            f"record {needed} more close{'s' if needed != 1 else ''} to activate Margin Sentinel.{chain_tag}"
        )
    elif status == "HEALTHY":
        m = metrics["margin_pct"]
        summary = (
            f"HEALTHY ({n} closes) · Margin {float(m['latest']):.1f}% "
            f"({float(m['delta']):+.1f} pts vs {float(m['baseline_median']):.1f}% baseline) · "
            f"0 alerts · $0.00/30d drag{chain_tag}"
        )
    else:
        alert_word = "alert" if len(alerts) == 1 else "alerts"
        summary = (
            f"{status} (score {severity_score}/100 · {len(alerts)} {alert_word}) · "
            f"Est. ${total_impact:,.2f}/30d profit drag · Top: {alerts[0]['title']}{chain_tag}"
        )

    return {
        "schema_version": SENTINEL_SCHEMA_VERSION,
        "shop": effective_shop,
        "observations": n,
        "sufficient_history": sufficient_history,
        "status": status,
        "severity_score": severity_score,
        "total_estimated_30d_impact_usd": total_impact,
        "vcp_chain": vcp_chain,
        "metrics": metrics,
        "alerts": alerts,
        "summary": summary,
        "deterministic": True,
        "free": True,
        "offline": True,
    }


def make_demo_sentinel_series(
    seed: int = 42,
    days: int = 14,
    *,
    shop: str = "our shop",
    inject_drift: bool = True,
) -> list[dict[str, Any]]:
    """Build a deterministic, VCP hash-chained longitudinal close series.

    When `inject_drift=True`, days 1–10 hold a healthy ~61.7% margin baseline
    and days 11–14 exhibit silent fee-rate + supplier COGS creep that triggers
    `ALERT`/`CRITICAL` with concrete 30-day dollar drag.
    When `inject_drift=False`, all days remain within normal operating bounds
    and `analyze_margin_sentinel` classifies the shop as `HEALTHY`.
    """
    n_days = max(0, int(days))
    if n_days == 0:
        return []

    rng = random.Random(seed)
    start_day = date(2026, 10, 1)
    drift_start = max(1, n_days - 4) if n_days >= 5 else max(1, n_days - 1)
    shop_name = (shop or "our shop").strip() or "our shop"

    series: list[dict[str, Any]] = []
    prev_hash = GENESIS_CHAIN

    # Smooth quasi-periodic micro-waves + tiny bounded noise keep MAD realistic
    # across all seeds so healthy runs never false-trigger on degenerate MAD.
    phase = (seed % 11) * 0.37

    for i in range(n_days):
        day_str = (start_day + timedelta(days=i)).isoformat()
        seq = i + 1
        wave_a = math.sin(i * 1.15 + phase)
        wave_b = math.cos(i * 0.85 + phase * 0.5)
        wave_c = math.sin(i * 1.45 - phase)

        gmv = round(520.0 + 14.0 * wave_a + rng.uniform(-3.0, 3.0), 2)
        fee_rate = 6.80 + 0.14 * wave_b + rng.uniform(-0.03, 0.03)
        ship_rate = 5.50 + 0.16 * wave_c + rng.uniform(-0.03, 0.03)
        cogs_rate = 26.00 + 0.18 * wave_a + rng.uniform(-0.04, 0.04)
        money_at_risk = round(max(0.0, 24.0 + 4.0 * wave_b + rng.uniform(-1.5, 1.5)), 2)

        if inject_drift and i >= drift_start:
            step = i - drift_start + 1
            # Silent compounding fee-rate & supplier COGS creep over the final 4 days.
            fee_rate += 0.55 * step
            cogs_rate += 1.15 * step

        fees = round(gmv * fee_rate / 100.0, 2)
        shipping = round(gmv * ship_rate / 100.0, 2)
        cogs = round(gmv * cogs_rate / 100.0, 2)
        net = round(gmv - fees - shipping, 2)
        true_profit = round(gmv - fees - shipping - cogs, 2)
        margin_pct = round((true_profit / gmv) * 100.0, 2) if gmv > 0.0 else 0.0
        orders = max(1, int(round(gmv / 28.0)))
        aov = round(gmv / orders, 2)

        kpis: dict[str, Any] = {
            "gmv": gmv,
            "fees": fees,
            "shipping": shipping,
            "net": net,
            "cogs": cogs,
            "true_profit": true_profit,
            "margin_pct": margin_pct,
            "orders": orders,
            "aov": aov,
            "money_at_risk_usd": money_at_risk,
        }

        close_doc: dict[str, Any] = {
            "seq": seq,
            "date": day_str,
            "shop": shop_name,
            "locale": "en",
            "headline": (
                f"Profit ${true_profit:.2f} ({margin_pct:.1f}%) · "
                f"GMV ${gmv:.2f} · ${money_at_risk:.2f} at risk"
            ),
            "kpis": kpis,
            "do_today": [],
            "reorder_sheet": [],
            "reply_queue": [],
            "money_leaks": [],
            "listing_fixes": [],
            "po_draft": "",
            "free": True,
            "offline": True,
        }

        close_digest = compute_close_digest(close_doc)
        evidence_root = sha256_text(canonical_json({"date": day_str, "kpis": kpis}))
        inputs_root = sha256_text(
            canonical_json({"shop": shop_name, "date": day_str, "seq": seq, "seed": seed})
        )
        chain_hash = compute_chain_hash(
            prev_hash,
            close_digest,
            evidence_root,
            inputs_root,
            shop_name,
            day_str,
        )
        close_doc["proof"] = {
            "vcp_version": "vcp-1.0",
            "algorithm": "SHA-256-Merkle-RFC6962",
            "shop": shop_name,
            "date": day_str,
            "inputs_root": inputs_root,
            "evidence_root": evidence_root,
            "close_digest": close_digest,
            "chain_prev": prev_hash,
            "chain_hash": chain_hash,
            "deterministic": True,
            "llm_arithmetic": False,
        }

        prev_hash = chain_hash
        series.append(close_doc)

    return series


# ---------------------------------------------------------------------------
# Terminal & Markdown renderers
# ---------------------------------------------------------------------------


def _fmt_metric_val(value: float, unit: str, *, signed: bool = False) -> str:
    if unit == "usd":
        if signed:
            sign = "+" if value >= 0.0 else "-"
            return f"{sign}${abs(value):,.2f}"
        return f"${value:,.2f}"
    if signed:
        return f"{value:+.2f}%"
    return f"{value:.2f}%"


def render_sentinel_terminal(report: dict[str, Any]) -> str:
    """Render a crisp ASCII/UTF-8 terminal dashboard for a Margin Sentinel report."""
    shop = str(report.get("shop") or "our shop")
    status = str(report.get("status") or "UNKNOWN")
    score = int(report.get("severity_score", 0) or 0)
    obs_count = int(report.get("observations", 0) or 0)
    total_impact = float(report.get("total_estimated_30d_impact_usd", 0.0) or 0.0)
    summary = str(report.get("summary") or "")
    metrics = _as_dict(report.get("metrics"))
    alerts = [a for a in (report.get("alerts") or []) if isinstance(a, dict)]
    vcp = _as_dict(report.get("vcp_chain"))

    bar = "=" * 78
    sep = "-" * 78
    lines: list[str] = [
        bar,
        f"OMNI-ONE MARGIN SENTINEL | {shop} | {status} (score {score}/100)",
        summary,
        bar,
        "",
        f"LONGITUDINAL METRICS ({obs_count} closes)",
        sep,
        (
            f"  {'Metric':<22} {'Baseline':>10} {'Latest':>10} "
            f"{'Delta':>10} {'Mod-Z':>7} {'Slope/Cl':>9}  {'Trend'}"
        ),
        sep,
    ]

    for key in _METRIC_ORDER:
        m = _as_dict(metrics.get(key))
        spec = _METRIC_SPECS[key]
        unit = str(spec["unit"])
        base_s = _fmt_metric_val(float(m.get("baseline_median", 0.0) or 0.0), unit)
        lat_s = _fmt_metric_val(float(m.get("latest", 0.0) or 0.0), unit)
        del_s = _fmt_metric_val(float(m.get("delta", 0.0) or 0.0), unit, signed=True)
        z_val = float(m.get("modified_z", 0.0) or 0.0)
        slope = float(m.get("slope_per_close", 0.0) or 0.0)
        slope_s = f"{slope:+.3f}"
        trend = str(m.get("trend") or "stable")
        lines.append(
            f"  {str(spec['label']):<22} {base_s:>10} {lat_s:>10} "
            f"{del_s:>10} {z_val:>+7.2f} {slope_s:>9}  {trend}"
        )

    lines.extend(["", f"EARLY-WARNING ALERTS (Est. ${total_impact:,.2f}/30d non-overlapping drag)", sep])
    if alerts:
        for alert in alerts:
            sev = str(alert.get("severity") or "WATCH")
            code = str(alert.get("code") or "")
            impact = float(alert.get("estimated_30d_impact_usd", 0.0) or 0.0)
            impact_s = f"${impact:,.2f}"
            cite = str(alert.get("citation") or "")
            title = str(alert.get("title") or "")
            action = str(alert.get("action") or "")
            lines.append(f"  [{sev:<8}] {code:<22} Est. {impact_s:>11}/30d  {cite}")
            lines.append(f"             {title}")
            lines.append(f"             Action: {action}")
    elif status == "INSUFFICIENT_DATA":
        lines.append("  Insufficient history — record additional closes to enable anomaly alerts.")
    else:
        lines.append("  No anomalies detected — all monitored margin drivers within baseline.")

    broken = list(vcp.get("broken_indices") or [])
    broken_str = ", ".join(str(i) for i in broken) if broken else "none"
    lines.extend(
        [
            "",
            "VCP CRYPTOGRAPHIC CHAIN AUDIT",
            sep,
            (
                f"  Checked: {bool(vcp.get('checked'))} | "
                f"Links: {int(vcp.get('links_checked', 0) or 0)} | "
                f"Intact: {bool(vcp.get('chain_intact'))} | "
                f"Broken indices: {broken_str}"
            ),
            bar,
        ]
    )
    return "\n".join(lines) + "\n"


def render_sentinel_markdown(report: dict[str, Any]) -> str:
    """Render a PR/Slack/digest-ready Markdown Margin Sentinel report."""
    shop = str(report.get("shop") or "our shop")
    status = str(report.get("status") or "UNKNOWN")
    schema = str(report.get("schema_version") or SENTINEL_SCHEMA_VERSION)
    score = int(report.get("severity_score", 0) or 0)
    obs_count = int(report.get("observations", 0) or 0)
    total_impact = float(report.get("total_estimated_30d_impact_usd", 0.0) or 0.0)
    summary = str(report.get("summary") or "")
    metrics = _as_dict(report.get("metrics"))
    alerts = [a for a in (report.get("alerts") or []) if isinstance(a, dict)]
    vcp = _as_dict(report.get("vcp_chain"))

    lines: list[str] = [
        f"## Omni-One Margin Sentinel: {shop} — `{status}`",
        "",
        f"> **{summary}**",
        "",
        (
            f"- **Schema**: `{schema}` | **Observations**: `{obs_count}` | "
            f"**Severity Score**: `{score}/100` | "
            f"**Est. 30-Day Impact**: `${total_impact:,.2f}`"
        ),
        "",
        "### Longitudinal Metrics",
        "",
        "| Metric | Baseline Median | Latest | Delta | Mod-Z | Slope/Close | Trend |",
        "| --- | ---: | ---: | ---: | ---: | ---: | --- |",
    ]

    for key in _METRIC_ORDER:
        m = _as_dict(metrics.get(key))
        spec = _METRIC_SPECS[key]
        unit = str(spec["unit"])
        base_s = _fmt_metric_val(float(m.get("baseline_median", 0.0) or 0.0), unit)
        lat_s = _fmt_metric_val(float(m.get("latest", 0.0) or 0.0), unit)
        del_s = _fmt_metric_val(float(m.get("delta", 0.0) or 0.0), unit, signed=True)
        z_val = float(m.get("modified_z", 0.0) or 0.0)
        slope = float(m.get("slope_per_close", 0.0) or 0.0)
        trend = str(m.get("trend") or "stable")
        lines.append(
            f"| {spec['label']} | {base_s} | {lat_s} | {del_s} | "
            f"{z_val:+.2f} | {slope:+.3f} | `{trend}` |"
        )

    lines.extend(["", "### Early-Warning Alerts", ""])
    if alerts:
        lines.extend(
            [
                "| Severity | Code | Est. 30d Impact | Citation | Detail & Action |",
                "| --- | --- | ---: | --- | --- |",
            ]
        )
        for alert in alerts:
            sev = str(alert.get("severity") or "WATCH")
            code = str(alert.get("code") or "")
            impact = float(alert.get("estimated_30d_impact_usd", 0.0) or 0.0)
            cite = str(alert.get("citation") or "")
            title = str(alert.get("title") or "")
            action = str(alert.get("action") or "")
            lines.append(
                f"| `{sev}` | `{code}` | ${impact:,.2f} | `{cite}` | **{title}** — {action} |"
            )
    elif status == "INSUFFICIENT_DATA":
        lines.append("_Insufficient history — record additional closes to activate anomaly alerts._")
    else:
        lines.append("_No anomalies detected — all monitored margin drivers are within baseline._")

    broken = list(vcp.get("broken_indices") or [])
    broken_str = ", ".join(str(i) for i in broken) if broken else "none"
    lines.extend(
        [
            "",
            "### VCP Cryptographic Chain Audit",
            "",
            (
                f"- **Checked**: `{bool(vcp.get('checked'))}` | "
                f"**Links Checked**: `{int(vcp.get('links_checked', 0) or 0)}` | "
                f"**Chain Intact**: `{bool(vcp.get('chain_intact'))}` | "
                f"**Broken Indices**: `{broken_str}`"
            ),
        ]
    )
    return "\n".join(lines) + "\n"


__all__ = [
    "SENTINEL_SCHEMA_VERSION",
    "analyze_margin_sentinel",
    "make_demo_sentinel_series",
    "render_sentinel_terminal",
    "render_sentinel_markdown",
]
