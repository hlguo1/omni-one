# ADR-0006: Robust MAD / IQR / OLS Margin Sentinel Over VCP Hash-Chained Closes

- **Status:** Accepted
- **Date:** 2026-12-07
- **Deciders:** Omni-One Core Architecture
- **Related:** [ADR-0001](./0001-zero-llm-arithmetic.md), [ADR-0002](./0002-pure-sidecar-contract-stability.md), [ADR-0003](./0003-vcp-v1-rfc6962-rfc8785-parity.md), [ADR-0004](./0004-lock-free-atomic-snapshots.md), [ADR-0005](./0005-self-verifying-audit-packets.md)

---

## Status

**Accepted** — Governs Omni-One's deterministic longitudinal anomaly and margin-drift detection sidecar (`src/omni_one/packs/margin_sentinel.py`) consuming VCP v1 hash-chained close histories persisted by `CloseMemory` (`src/omni_one/packs/close_memory.py`).

---

## Context

Solo merchants and 1–5 person e-commerce shops rarely lose profitability overnight because of a single catastrophic bug; they bleed out through **silent margin erosion** (carrier shipping surcharges, stealth platform fee increases, supplier unit-cost creep, rising refund rates, or discount stacking) or **acute operational shocks** (a mispriced SKU, broken shipping profile, or sudden ad-fee spike).

Omni-One already maintains a tamper-evident longitudinal close journal (`CloseMemory` in `src/omni_one/packs/close_memory.py`) that chains each daily close's VCP v1 `chain_hash` to the prior close's `chain_prev` ([ADR-0003](./0003-vcp-v1-rfc6962-rfc8785-parity.md)), recording `gmv`, `fees`, `shipping`, `cogs`, `true_profit`, `margin_pct`, `orders`, and `money_at_risk_usd`. To turn that longitudinal history into trustworthy early-warning alerts, we evaluated three detection paradigms and rejected the two most common industry defaults:

### 1. Why Classical Gaussian Mean / Standard Deviation Breaks on Small Shops
Classical Z-score detectors ($z = (x - \bar{x}) / s$, as used in high-frequency streaming telemetry like `src/omni_one/core/layer_2_statistical.py`) assume symmetric, approximately normal, i.i.d. observations with large sample windows. Daily close series for 1–5 person shops violate every one of those assumptions:

- **Zero breakdown point (Black Friday / viral-day masking):** Both the sample mean $\bar{x}$ and sample standard deviation $s$ have a **0% statistical breakdown point** — a single extreme observation can shift them arbitrarily far. When a handmade shop has a 6× Black Friday rush, a viral TikTok/Instagram post, or a weekend pop-up market, that single spike explodes $s$ and drags $\bar{x}$ upward. For the next 20–30 days, genuine margin erosion or fee leakage sits comfortably inside $\bar{x} \pm 2s$ and is **completely masked** (false negatives), while normal post-event days can be **swamped** as anomalous against the inflated mean (false positives).
- **Small-$N$, skewed financial regimes:** Shops typically evaluate baselines over $N \in [5, 30]$ closes. Financial KPIs are structurally asymmetric — GMV, fees, and `money_at_risk_usd` are strictly bounded below by `$0` and right-skewed, whereas `margin_pct` is left-skewed during refund or COGS shocks. Gaussian symmetric bands miscalibrate both tails under small $N$.
- **Blindness to slow-bleed erosion ("boiling the frog"):** Even an uncontaminated point-in-time outlier check misses a steady `-0.5 pts/day` margin decay across 10 consecutive closes where no single day breaks a `3σ` threshold, yet cumulative profit margin drops `5.0` percentage points in two weeks.

### 2. Why LLM Anomaly Guessing Is Disqualified
Prompting an LLM with historical daily closes and asking *"Do you see any margin anomalies?"* violates Omni-One's foundational invariants ([ADR-0001](./0001-zero-llm-arithmetic.md)):

- **Non-determinism & hallucinated thresholds:** Identical close histories yield inconsistent alert severities, invented percentage deltas, and non-reproducible false alarms across runs and model versions.
- **Violates `$0.0` offline-first guarantees:** Alerting must execute locally on every `omni-one close`, `omni-one watch`, or API poll at `$0.00` marginal cost with zero API keys and zero cloud exfiltration of longitudinal P&L history.
- **Unverifiable audit trail:** External accountants or automated CI/regression tests cannot cryptographically replay or deterministically assert an LLM's subjective intuition.

---

## Decision

Omni-One's **Margin Sentinel** (`src/omni_one/packs/margin_sentinel.py`) uses a **100% deterministic, zero-LLM, pure-Python three-pillar robust statistical engine** anchored directly to the shop's VCP v1 hash-chained close history.

### 1. Pillar 1 — Median + MAD Modified Z-Score (Acute Shock Detection)
Following Iglewicz & Hoaglin (1993), point-in-time shock detection replaces $(\bar{x}, s)$ with the **sample median** and **Median Absolute Deviation (MAD)**:

$$\tilde{x} = \operatorname{median}(x_1, \dots, x_n), \qquad \operatorname{MAD} = \operatorname{median}\!\bigl(|x_i - \tilde{x}|\bigr)$$

$$M_{\text{cur}} = \frac{0.6745 \cdot (x_{\text{cur}} - \tilde{x})}{\operatorname{MAD}}$$

- **50% breakdown point:** Up to half of historical closes can contain extreme Black Friday, Cyber Monday, or viral-day spikes without corrupting the shop's baseline location $\tilde{x}$ or scale $\operatorname{MAD}$.
- **Asymptotic normal consistency:** The constant $0.6745 = \Phi^{-1}(0.75)$ scales $\operatorname{MAD}$ so that $\operatorname{MAD} / 0.6745$ is an asymptotically unbiased estimator of $\sigma$ under normality, giving intuitive severity bands (e.g., $|M| \ge 2.5$ warning / $|M| \ge 3.5$ critical, directional by KPI polarity so margin drops and fee/shipping/risk spikes trigger alerts rather than celebrating healthy margin improvements as failures).
- **Zero-MAD degeneracy guard:** Quiet small shops frequently record identical flat metrics across $>50\%$ of closes (yielding $\operatorname{MAD} = 0$). To avoid division by zero or infinite false positives on tiny rounding jitter, when $\operatorname{MAD} = 0$ the detector falls back deterministically to the **Mean Absolute Deviation** ($\operatorname{MeanAD} = \frac{1}{n}\sum |x_i - \tilde{x}|$, scaled by $1.253314 \approx \sqrt{\pi/2}$), or — if the entire baseline is strictly constant ($\operatorname{MeanAD} = 0$) — applies a bounded material-delta step-change check against $\tilde{x}$ so `$0.00` stays quiet while a real step drop fires cleanly.

### 2. Pillar 2 — Non-Parametric Tukey IQR Fences (Skew-Safe Envelope)
To handle asymmetric financial distributions and tie-heavy baselines where $\operatorname{MAD}$ can under-represent tail dispersion, every monitored series is concurrently checked against **Tukey boxplot fences** computed from quartiles $(Q_1, Q_3)$ with $\operatorname{IQR} = Q_3 - Q_1$:

| Fence Tier | Lower Bound | Upper Bound | Operational Interpretation |
|---|---|---|---|
| **Inner Fence (Mild)** | $Q_1 - 1.5 \cdot \operatorname{IQR}$ | $Q_3 + 1.5 \cdot \operatorname{IQR}$ | Distributional excursion warranting operator inspection |
| **Outer Fence (Extreme)** | $Q_1 - 3.0 \cdot \operatorname{IQR}$ | $Q_3 + 3.0 \cdot \operatorname{IQR}$ | Severe structural break / high-confidence anomaly |

- **Distribution-free & human-auditable:** Tukey fences make zero normality assumptions, preserve natural skewness between $(Q_1, \tilde{x})$ and $(\tilde{x}, Q_3)$, and emit concrete dollar or percentage bounds (`expected [58.2%, 64.1%]`, `observed 49.0%`) that a merchant or CPA can verify on a calculator in seconds.
- **Cross-validation with Modified Z:** Requiring coherent corroboration or escalating severity when *both* $|M|$ and Tukey fences breach suppresses single-estimator artifacts in small-$N$ histories.

### 3. Pillar 3 — Closed-Form OLS Linear Slope (Slow-Bleed Drift Detection)
To catch gradual profitability decay that stays inside single-day MAD and IQR fences, the sentinel fits an **Ordinary Least Squares (OLS) linear trend** across chronological close indices $t \in \{0, 1, \dots, n-1\}$:

$$\hat{\beta}_1 = \frac{\sum_{i=0}^{n-1} (t_i - \bar{t})(y_i - \bar{y})}{\sum_{i=0}^{n-1} (t_i - \bar{t})^2}, \qquad R^2 = 1 - \frac{\sum (y_i - \hat{y}_i)^2}{\sum (y_i - \bar{y})^2}$$

- **Detects chronic erosion early:** A steady `-0.4 pts/close` margin bleed or rising fee-to-GMV ratio triggers a `drift` / `slow_bleed` alert once cumulative slope magnitude and trend consistency ($R^2$ / consecutive window length) cross deterministic materiality thresholds — before cash reserves are depleted.
- **$O(N)$ closed-form stdlib arithmetic:** Computed without `numpy`/`scipy`/`statsmodels` dependencies, executing in microseconds with bit-for-bit reproducibility across Python 3.10, 3.11, and 3.12.

### 4. VCP Hash-Chain Grounding, Warmup Guards & Pure-Sidecar Isolation
- **Tamper-evident baseline (`CloseMemory` + VCP v1):** Margin Sentinel evaluates baselines sourced from `CloseMemory`'s longitudinal journal (`close_history`) and surfaces the result of `CloseMemory.verify_chain(shop)` ([ADR-0003](./0003-vcp-v1-rfc6962-rfc8785-parity.md)). If a historical entry was deleted or altered to conceal prior margin performance, the sentinel flags chain integrity alongside statistical anomalies.
- **Explicit cold-start / warmup contract:** When fewer than the minimum baseline closes exist (e.g., Day 1–3 of a new shop), the sentinel never emits fabricated Z-scores or division-by-zero errors; it explicitly returns a structured warmup/insufficient-history status reporting observations collected vs. required.
- **Pure read-only sidecar ([ADR-0002](./0002-pure-sidecar-contract-stability.md)):** Margin Sentinel **never** mutates `build_daily_close()`, never injects keys into `close_accounting_payload()`, and never alters Seed-42 golden KPIs or VCP `close_digest` hashes. It reads lock-free / DuckDB-backed close history safely across concurrent CLI, watcher, API, and MCP processes ([ADR-0004](./0004-lock-free-atomic-snapshots.md)).

### Detector Comparison Summary

| Criterion | Gaussian Mean / StdDev | LLM Anomaly Guessing | **MAD + Tukey IQR + OLS (Chosen)** |
|---|---|---|---|
| Breakdown point vs. Black Friday / viral spikes | `0%` (severe masking/swamping) | Unbounded / unpredictable | **`50%` (Median/MAD) + `25%` (IQR)** |
| Detects chronic slow-bleed margin drift | No | Unreliable / hallucinates slopes | **Yes (OLS slope + $R^2$)** |
| Deterministic & bit-for-bit reproducible | Yes | **No** (violates ADR-0001) | **Yes (`$0.00`, offline stdlib)** |
| Handles skewed small-$N$ ($N = 5\text{–}30$) KPIs | Poor | Uncalibrated | **Strong (non-parametric)** |
| Verifiable against VCP hash chain | Partial | **No** | **Yes (anchored to `CloseMemory` chain)** |

---

## Consequences

### Positive
- **Immune to viral-day & holiday masking:** A 10× Black Friday sales spike no longer blinds the alert engine for the following month; genuine fee hikes, COGS creep, or refund spikes remain immediately visible.
- **Dual coverage of acute shocks and chronic drift:** MAD + Tukey IQR catch sudden operational breaks on the day they happen, while OLS linear slope catches gradual multi-week margin erosion before it becomes a cash crunch.
- **100% ADR-0001 and ADR-0002 compliant:** Zero LLM calls, `$0.00` marginal cost, sub-millisecond local runtime, zero mutations to `close_accounting_payload()`, and full cross-process safety with `LocalStore`.
- **Transparent, auditable alert payloads:** Every alert reports the exact baseline median, MAD, modified Z-score, Tukey $(Q_1, Q_3, \text{IQR})$ fences, OLS slope, and VCP chain verification status so merchants, CPAs, and downstream webhook/notification sinks know *exactly why* an alert fired.

### Trade-offs & Mitigations
- **OLS slope itself is sensitive to endpoints / extreme spikes:** While Median + MAD and Tukey IQR are high-breakdown robust estimators, ordinary least squares slope has a `0%` breakdown point — a single extreme outlier at the beginning or end of a short window can tilt $\hat{\beta}_1$. *Mitigations:*
  1. OLS drift is evaluated alongside $R^2$ (goodness-of-fit) and minimum window length, so a single isolated spike yields a low $R^2$ and is routed to the MAD/IQR acute-shock detector instead of firing a false structural-drift alert.
  2. Monitored ratio metrics such as `margin_pct`, `fee_rate_pct`, and `shipping_rate_pct` are naturally scale-invariant across volume surges (a 10× Black Friday order surge keeps per-order margin % stable unless unit economics actually shifted).
- **Warmup delay for brand-new shops:** Robust quartile and MAD estimates require several baseline closes before firing statistical alerts. *Mitigation:* Single-close deterministic rules (`money_leaks`, negative unit contribution margin, `ORDER TODAY` stockouts in `seller_close.py` and `unit_economics.py`) protect merchants immediately on Day 1 while longitudinal history accumulates for Margin Sentinel.
- **Seasonality across multi-month horizons:** Weekly or seasonal retail cycles (e.g., Q4 vs. Q1) can shift nominal GMV baselines over long windows. *Mitigation:* Sentinel bounds its active evaluation window to recent trailing closes (e.g., last `30` closes) and prioritizes scale-free margin/cost ratios alongside absolute profit and risk dollars.

---

## Verification

| Invariant | Source Location | Enforcing Tests |
|---|---|---|
| Median + MAD Modified Z-Score (`0.6745 * (x - median) / MAD`), zero-MAD guard & Black Friday / viral-day masking resistance | `src/omni_one/packs/margin_sentinel.py` | `tests/unit/test_margin_sentinel.py` |
| Non-parametric Tukey IQR inner (`1.5×`) & outer (`3.0×`) fence checks on skewed small-$N$ KPIs | `src/omni_one/packs/margin_sentinel.py` | `tests/unit/test_margin_sentinel.py` |
| Closed-form OLS linear slope slow-bleed margin erosion detection & warmup cold-start handling | `src/omni_one/packs/margin_sentinel.py` | `tests/unit/test_margin_sentinel.py` |
| VCP v1 hash-chained longitudinal history integrity (`CloseMemory.verify_chain`) | `src/omni_one/packs/close_memory.py`, `src/omni_one/core/proof.py` | `tests/unit/test_close_memory.py`, `tests/unit/test_proof_vcp.py` |
| Pure-sidecar isolation (golden `close_digest` & KPIs unchanged) & zero-LLM determinism | `src/omni_one/core/proof.py`, `src/omni_one/packs/seller_close.py` | `tests/unit/test_contract_close.py`, `tests/unit/test_property_invariants.py` |

```bash
PYTHONPATH=src python3 -m pytest \
  tests/unit/test_margin_sentinel.py \
  tests/unit/test_close_memory.py \
  tests/unit/test_proof_vcp.py \
  tests/unit/test_contract_close.py -q
```
