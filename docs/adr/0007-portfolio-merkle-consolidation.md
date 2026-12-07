# ADR-0007: Hierarchical RFC-6962 Portfolio Merkle Consolidation, Minor-Unit FX Aggregation & Intercompany Elimination

- **Status:** Accepted
- **Date:** 2026-12-07
- **Deciders:** Omni-One Core Architecture
- **Related:** [ADR-0001](./0001-zero-llm-arithmetic.md), [ADR-0002](./0002-pure-sidecar-contract-stability.md), [ADR-0003](./0003-vcp-v1-rfc6962-rfc8785-parity.md), [ADR-0005](./0005-self-verifying-audit-packets.md), [ADR-0006](./0006-robust-mad-iqr-margin-sentinel.md)

---

## Status

**Accepted** — Implemented as a pure deterministic sidecar in `src/omni_one/packs/portfolio_consolidator.py` (`PORTFOLIO_SCHEMA_VERSION = "portfolio-1.0"`, exposed via `omni-one portfolio`), composing VCP v1 RFC-6962 / RFC-8785 cryptographic primitives (`src/omni_one/core/proof.py`), 12-currency exact `Decimal` minor-unit FX normalization (`src/omni_one/packs/fx_normalize.py`), and balanced double-entry general ledger exports (`src/omni_one/packs/accounting_ledger.py`).

---

## Context

Growing e-commerce operators, multi-brand founders, and small holding LLCs rarely operate a single storefront in a single currency. A typical portfolio runs $K$ legally or operationally distinct shops — for example, a US Shopify flagship (`USD`), an EU Etsy boutique (`EUR`), a UK Amazon storefront (`GBP`), and a Japan D2C store (`JPY`) — frequently sharing a central warehouse or internal wholesale entity that bills sister shops for inventory or fulfillment.

While Omni-One already provides single-shop VCP v1 closes ([ADR-0003](./0003-vcp-v1-rfc6962-rfc8785-parity.md)), self-verifying single-shop Audit Packets ([ADR-0005](./0005-self-verifying-audit-packets.md)), 12-currency FX translation (`src/omni_one/packs/fx_normalize.py`), and a single-currency Sunday operational ranking pack (`src/omni_one/packs/rollup_close.py`), formal **multi-shop financial consolidation** for CPAs, tax preparers, and SBA/asset-backed lenders breaks down under the three ad-hoc consolidation practices common in small-business finance:

### 1. Why Summing Floating-Point Localized USD Approximations Fails CPA Audits
Naive multi-shop aggregators convert each subsidiary's P&L lines into USD using binary IEEE-754 `float` multiplication (`amount * rate`), round each displayed line independently to 2 decimal places, and sum the resulting floats across shops. This produces three immediate audit defects:

- **Penny-footing failures (broken P&L identity):** Suppose three foreign shops each convert `gmv`, `fees`, `shipping`, `cogs`, and `true_profit` via floating-point multiplication and round independently. Because $\operatorname{round}(a) - \operatorname{round}(b) \neq \operatorname{round}(a - b)$, the rolled-up report routinely displays $\sum \text{true\_profit}_k \neq \sum \text{gmv}_k - \sum \text{fees}_k - \sum \text{shipping}_k - \sum \text{cogs}_k$ by `±$0.01` to `±$0.05` across $K$ shops. In public accounting, a consolidated income statement whose line items do not foot to the exact minor unit is an automatic review exception.
- **IEEE-754 binary accumulation drift & zero-decimal currency corruption:** Representing decimal currency values as binary floats (`0.1 + 0.2 = 0.30000000000000004`) introduces order-dependent rounding jitter when summing across shops, while hardcoding 2 decimal places (`round(x, 2)` or `* 100`) silently corrupts zero-decimal base currencies such as `JPY` (`decimals = 0`).
- **Silent cross-rate skew:** If Subsidiary A translates `EUR -> USD` using Monday's spot rate while Subsidiary B uses Friday's cached rate, consolidated totals blend incompatible valuation bases without an auditable rate citation.

### 2. Why Opaque Consolidation Spreadsheets Destroy Cryptographic Chain of Custody
Even when every individual subsidiary produces a VCP-verified `close.json` and `proof.json`, exporting $K$ closes into an Excel or Google Sheets consolidation tab severs cryptographic verifiability at the exact moment an external CPA or lender reviews the consolidated numbers:

- **Unverifiable lineage:** A lender reviewing a holding company's `$412,850.00` consolidated profit cannot tell whether Subsidiary #3's figures were copied verbatim from its VCP-sealed close, manually adjusted in a spreadsheet cell, accidentally pasted twice, or whether an unprofitable subsidiary was omitted from the roll-up.
- **All-or-nothing disclosure friction:** Asking an auditor or brand partner to re-ingest all $K$ raw shop folders just to confirm that Subsidiary #2's close is included in the parent roll-up leaks unrelated brands' customer PII, DMs, supplier unit costs, and unit economics.

### 3. Why Ignoring Intercompany Transfers Distorts Consolidated Financials
When Subsidiary A (e.g., a central roasting or manufacturing shop) sells `$12,000` of inventory to Sister Shop B inside the same holding group, naive summation counts that `$12,000` as external revenue in Shop A and external COGS in Shop B. Although net profit dollars happen to cancel, consolidated GMV and COGS are artificially inflated by `$12,000`, depressing consolidated profit margin ($\frac{P}{G + E} < \frac{P}{G}$) and violating GAAP (ASC 810) / IFRS 10 consolidation principles. Conversely, manual one-sided adjustments that trim revenue without symmetrically eliminating counterparty COGS break the fundamental profit identity.

---

## Decision

Omni-One consolidates multi-shop portfolios via a **100% deterministic, zero-LLM, pure-Python consolidation architecture** anchored by four interlocking mathematical and cryptographic invariants.

### 1. Hierarchical RFC-6962 Portfolio Merkle Tree (`portfolio_merkle_root`)
Portfolio consolidation extends VCP v1 ([ADR-0003](./0003-vcp-v1-rfc6962-rfc8785-parity.md)) vertically into a **two-tier RFC-6962 domain-separated Merkle hierarchy**, reusing `hash_leaf`, `hash_node`, `merkle_root`, `merkle_proof`, `verify_merkle_proof`, and `canonical_json` verbatim from `src/omni_one/core/proof.py`:

```text
                       portfolio_merkle_root
                       /                   \
             H(0x01 || L_1 || L_2)   H(0x01 || L_3 || L_4)
               /             \         /             \
             L_1             L_2     L_3             L_4     <-- Tier 2: RFC-6962 leaves
              |               |       |               |          H(0x00 || JCS(shop_commitment_k))
         [Shop 1 USD]   [Shop 2 EUR] [Shop 3 GBP] [Shop 4 JPY]
          close_digest   close_digest close_digest close_digest
          evidence_root  evidence_root ...          ...       <-- Tier 1: Child VCP v1 proofs
          inputs_root    inputs_root  ...          ...           (ADR-0003, per subsidiary)
```

- **Canonical subsidiary leaf commitment:** Each subsidiary $k \in \{1, \dots, K\}$ is sorted deterministically by shop name (`portfolio_leaves` ordering) so permuting input order never changes the consolidated root. Each leaf commits to a canonical RFC-8785 JCS object (`_canonical_leaf_dict` / `_LEAF_FIELDS`) binding:
  1. Subsidiary identity and native currency (`shop`, `currency`),
  2. Child VCP v1 cryptographic anchors (`close_digest`, `evidence_root`, `inputs_root`, `chain_hash`), and
  3. Exact normalized base-currency minor-unit profit (`true_profit_base_minor`).
- **RFC-6962 domain separation:**
  $$L_k = \operatorname{SHA\text{-}256}\!\bigl(\texttt{0x00} \parallel \operatorname{UTF8}(\operatorname{JCS}(\text{subsidiary\_commitment}_k))\bigr)$$
  $$N(u, v) = \operatorname{SHA\text{-}256}\!\bigl(\texttt{0x01} \parallel \operatorname{bytes}(u) \parallel \operatorname{bytes}(v)\bigr)$$
  Odd tree levels promote by duplicating the rightmost node (`level.append(level[-1])`), and an empty portfolio ($K = 0$) maps to `_EMPTY_ROOT = SHA-256(b"OMNI-ONE:VCP:EMPTY")`, maintaining 100% parity with `src/omni_one/core/proof.py`.
- **$O(\log K)$ subsidiary inclusion proofs & two-hop lineage:**
  - `merkle_proof(leaf_hashes, k)` issues an $O(\log_2 K)$ inclusion path stored on every leaf entry so `verify_portfolio_rollup()` and third-party verifiers confirm via `verify_merkle_proof()` that Subsidiary $k$'s exact VCP close commitment (`close_digest`, `evidence_root`, `inputs_root`, `chain_hash`, and `true_profit_base_minor`) is included verbatim in `portfolio_merkle_root` — without exposing any sibling shop's financials or PII.
  - Composing a Tier-2 subsidiary proof ($O(\log_2 K)$) with a Tier-1 VCP selective-disclosure claim proof ($O(\log_2 N_k)$) produces an end-to-end $O(\log K + \log N_k)$ proof chain from a single `[file:line]`-cited CSV row inside one store up to the holding company's consolidated Merkle root.
  - Any `$0.01` edit to any child shop's close, any silent swap of a child `close_digest`, or any omitted/injected subsidiary deterministically invalidates `portfolio_merkle_root` and fails `verify_portfolio_rollup()`.

### 2. Cross-Currency Exact Minor-Unit Aggregation
All multi-currency arithmetic executes strictly in exact `decimal.Decimal` and signed integer minor units ($\mathbb{Z}$), delegating per-shop translation to `normalize_close_currency()` in `src/omni_one/packs/fx_normalize.py`:

1. **Single pinned FX rate table per consolidation run:** One validated `Decimal` rate snapshot (`parse_fx_rates()` from `DEFAULT_FX_RATES_TO_USD` or an explicit offline JSON/CSV `--rates-file` loaded via `load_fx_rates_file()`) governs every subsidiary and every intercompany elimination in the roll-up, attaching explicit `[fx:FROM->TO@RATE]` citations.
2. **Exact per-subsidiary quantization (`ROUND_HALF_UP`):** Each subsidiary $k$'s P&L components `(gmv, fees, shipping, cogs)` are translated to base reporting currency $B$ (respecting currency minor-unit precision $d_B$, e.g., $d_{\text{USD}} = d_{\text{EUR}} = d_{\text{GBP}} = 2$ and $d_{\text{JPY}} = 0$) as exact integers $(g_k, f_k, s_k, c_k) \in \mathbb{Z}^4$. Per-subsidiary profit is defined strictly from those integer minor units:
   $$p_k = g_k - f_k - s_k - c_k \in \mathbb{Z}$$
3. **Exact integer portfolio summation:** Pre-elimination consolidated totals are computed exclusively over integer minor units — never by summing floats:
   $$G = \sum_{k=1}^{K} g_k, \qquad F = \sum_{k=1}^{K} f_k, \qquad S = \sum_{k=1}^{K} s_k, \qquad C = \sum_{k=1}^{K} c_k, \qquad P = \sum_{k=1}^{K} p_k$$
   By exact integer linearity in $\mathbb{Z}$, the consolidated accounting identity holds with **provably zero rounding residual** across any $K$ shops and any combination of the 12 supported currencies:
   $$P - (G - F - S - C) \equiv 0 \quad (\text{exact minor units})$$
4. **Display projection last:** Human-readable floats (`_minor_to_float`), currency strings (`_format_minor`), and exact basis-point margins (`margin_bps`, `margin_pct`) are projected *only after* integer aggregation completes.

### 3. Symmetric Intercompany Revenue / COGS Elimination
To eliminate internal holding-group transfers without violating the exact P&L identity:

- **Strict transfer validation:** Each intercompany elimination entry specifies `(from_shop, to_shop, amount, currency, memo)` with a strictly positive finite `Decimal` amount and distinct counterparties (`from_shop != to_shop`). Self-transfers, negative/zero amounts, non-finite values, or unknown currencies fail closed with `ValueError`.
- **Same-table FX minor-unit translation:** Every elimination amount is converted into base currency $B$ using `convert_money()` against the exact same pinned `Decimal` rate table (`ROUND_HALF_UP` to $d_B$ decimals), yielding integer minor units $e_j \in \mathbb{Z}_{>0}$ and total elimination $E = \sum_{j=1}^{M} e_j \in \mathbb{Z}_{\ge 0}$, each carrying its `[fx:FROM->TO@RATE]` provenance citation.
- **Symmetric consolidation adjustment & Profit-Neutrality Theorem:**
  $$G_{\text{net}} = G - E, \qquad C_{\text{net}} = C - E, \qquad F_{\text{net}} = F, \qquad S_{\text{net}} = S$$
  $$P_{\text{net}} = G_{\text{net}} - F_{\text{net}} - S_{\text{net}} - C_{\text{net}} = (G - E) - F - S - (C - E) = G - F - S - C = P$$
  Removing $E$ symmetrically from consolidated GMV and consolidated COGS:
  1. Eliminates double-counted internal revenue and internal cost of goods sold,
  2. Preserves exact consolidated `true_profit` (`P_net == P`, `net_profit_impact_minor == 0`) to `0` minor-unit residual, and
  3. Recalculates true external-revenue margin ($\frac{P_{\text{net}}}{G_{\text{net}}} \times 100\%$) honestly without internal transfer dilution.
- **Full audit schedule & optional consolidated double-entry ledger:** Both pre-elimination (`gross_kpis`) and post-elimination (`consolidated_kpis`) minor-unit totals plus every itemized elimination line (`intercompany_eliminations.items`) are emitted alongside `portfolio_merkle_root`, and an optional balanced consolidated double-entry general ledger (`consolidated_ledger` in QBO CSV, Xero CSV, Beancount, and JSON) anchors its `vcp_anchor` directly to `portfolio_merkle_root`.

### 4. Pure-Sidecar Isolation & Zero-LLM Determinism
- Strictly obeys [ADR-0001](./0001-zero-llm-arithmetic.md) (`$0.00`, 100% offline stdlib + `Decimal` math, zero LLM arithmetic) and [ADR-0002](./0002-pure-sidecar-contract-stability.md): `consolidate_portfolio()` **never** mutates any child `close` dict, child `proof` dict, `rates`, `intercompany_eliminations`, `close_accounting_payload()`, or Seed-42 golden KPIs.

### Architecture Comparison Summary

| Criterion | Manual Spreadsheet Roll-Up | Float-Sum USD Aggregator | **Hierarchical RFC-6962 Portfolio Merkle + Minor-Unit FX (Chosen)** |
|---|---|---|---|
| Exact P&L footing (`true_profit == gmv - fees - shipping - cogs`) | Fragile / manual plugs | **Fails** (`±$0.01–$0.05` drift) | **Exact (`0` minor-unit residual in $\mathbb{Z}$)** |
| Zero-decimal currency safety (`JPY`) | Error-prone formulas | Often corrupted by `/ 100` | **Native per-currency precision ($d_B \in \{0, 2\}$)** |
| Proves subsidiary close verbatim without leaking sibling PII | **No** | **No** | **Yes ($O(\log K)$ RFC-6962 inclusion proof)** |
| Symmetric intercompany elimination preserving `true_profit` | Ad-hoc / opaque cells | Often breaks identity | **Exact ($G - E, C - E \implies P_{\text{net}} \equiv P$)** |
| Input-order invariance & `$0` offline reproducibility | **No** | Order-dependent float sum | **Yes (canonical sort + exact $\mathbb{Z}$ + JCS)** |

---

## Consequences

### Positive
- **CPA-ready exact footing across all 12 currencies:** Every consolidated P&L — whether 2 domestic shops in `USD` or 12 cross-border subsidiaries rolled into `EUR` or `JPY` — satisfies `true_profit_minor == gmv_minor - fees_minor - shipping_minor - cogs_minor` identically with zero rounding plug lines.
- **Cryptographic tamper evidence across multi-entity groups:** A lender, buyer during M&A due diligence, or external CPA can verify via `verify_portfolio_rollup()` in $O(\log K)$ hashes that Subsidiary $k$'s VCP-sealed close is faithfully represented in `portfolio_merkle_root`, and trace individual claims down to `[file:line]` source rows via two-hop VCP verification.
- **Accurate consolidated margins under intercompany trade:** Symmetric revenue/COGS elimination prevents internal fulfillment or wholesale transfers from inflating holding-company GMV or artificially depressing reported profit margins while guaranteeing exact profit neutrality (`net_profit_impact_minor == 0`).
- **Minimal cryptographic surface:** Reusing `src/omni_one/core/proof.py` (`hash_leaf`, `hash_node`, `merkle_root`, `merkle_proof`, `verify_merkle_proof`, `canonical_json`) and `src/omni_one/packs/fx_normalize.py` (`normalize_close_currency`, `convert_money`) guarantees zero drift between single-shop proofs and portfolio roll-ups.

### Trade-offs & Mitigations
- **Symmetric elimination assumes no unrealized intercompany profit deferred in ending inventory:** Under full GAAP ASC 810 / IFRS 10 consolidation, if Subsidiary A sells goods to Subsidiary B at a markup and Subsidiary B has not yet sold those units to external customers at period close, the unrealized profit embedded in ending inventory must also be deferred against consolidated profit and inventory asset accounts. *Mitigation:* Omni-One explicitly scopes automated intercompany eliminations to symmetric realized-period revenue/COGS elimination (guaranteed profit-neutral), exposes every elimination entry in `intercompany_eliminations.items`, and pairs cleanly with period-end CPA adjusting journal entries (`src/omni_one/packs/accounting_ledger.py`).
- **Single closing/average FX rate snapshot per consolidation run:** Translating all P&L components using a single pinned rate table omits historical transaction-date spot translation and equity Cumulative Translation Adjustment (CTA) balance-sheet accounts. *Mitigation:* Operators can supply official period-average or closing FX rates via offline `--rates-file` (`load_fx_rates_file()`), every translated figure carries an auditable `[fx:FROM->TO@RATE]` citation, and `fx_normalize.py` provides deterministic `±2% / ±5%` FX sensitivity matrices.
- **Merkle root depends on canonical subsidiary ordering:** Because binary Merkle trees are order-sensitive, ad-hoc list ordering would yield different `portfolio_merkle_root` hashes for the same set of shops. *Mitigation:* Subsidiary leaf records are sorted canonically by shop name prior to leaf hashing and tree construction, making `portfolio_merkle_root` invariant to input list permutation.

---

## Verification

| Invariant | Source Location | Enforcing Tests |
|---|---|---|
| RFC-6962 `0x00`/`0x01` domain-separated Merkle roots, `O(log K)` inclusion proofs & RFC-8785 JCS parity | `src/omni_one/core/proof.py` (`hash_leaf`, `hash_node`, `merkle_root`, `merkle_proof`, `verify_merkle_proof`, `canonical_json`) | `tests/unit/test_proof_vcp.py`, `tests/unit/test_property_invariants.py` |
| 12-currency exact `Decimal` minor-unit FX translation (`ROUND_HALF_UP`, zero-decimal `JPY`, `true_profit_minor == gmv - fees - shipping - cogs`) | `src/omni_one/packs/fx_normalize.py` (`normalize_close_currency`, `convert_money`, `parse_fx_rates`, `load_fx_rates_file`) | `tests/unit/test_fx_normalize.py`, `tests/unit/test_property_invariants.py` |
| Hierarchical `portfolio_merkle_root`, `O(log K)` subsidiary proofs, order-invariance, symmetric intercompany elimination neutrality & consolidated GL verification | `src/omni_one/packs/portfolio_consolidator.py` (`consolidate_portfolio`, `verify_portfolio_rollup`, `make_demo_portfolio`) | `tests/unit/test_portfolio_consolidator.py`, `tests/unit/test_proof_vcp.py`, `tests/unit/test_fx_normalize.py` |
| Pure-sidecar isolation (child `close_digest` & Seed-42 golden KPIs untouched) | `src/omni_one/packs/seller_close.py`, `src/omni_one/core/proof.py` | `tests/unit/test_contract_close.py`, `tests/unit/test_proof_vcp.py` |

```bash
PYTHONPATH=src python3 -m pytest \
  tests/unit/test_portfolio_consolidator.py \
  tests/unit/test_proof_vcp.py \
  tests/unit/test_fx_normalize.py \
  tests/unit/test_property_invariants.py \
  tests/unit/test_contract_close.py -q
```
