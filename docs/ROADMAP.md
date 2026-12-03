# Roadmap

**Shipped (v2.0): Verifiable Autonomous Close OS.**
- **Verifiable Close Protocol (VCP v1)**: RFC-8785 JCS + RFC-6962 SHA-256 Merkle proofs (`inputs_root`, `evidence_root`, `close_digest`, `chain_hash`), $O(\log N)$ selective disclosure, CLI `omni-one verify --recompute`, and 100% offline Web Crypto SHA-256 verification in the Accountant PWA.
- **Unit Economics & Counterfactual Simulator**: universal supplier invoice COGS catalog, per-SKU P&L / GMROI / BCG quadrants, working-capital knapsack reorder optimizer (`--budget`), deterministic What-If simulator (`omni-one simulate`), ranked profit playbooks, and 0–100 Operating Health Score.
- **Unified 10-Channel Ingest & Payout Reconciliation**: Shopify/Etsy/Amazon/TikTok/eBay/WooCommerce/Faire/Stripe/PayPal/Square + WhatsApp/Email DMs with zero GMV double-counting and automated unpaid-order / fee-discrepancy leak detection.
- **Longitudinal Close Memory**: DuckDB + atomic JSON chain (`omni-one close --remember` / `omni-one history`), persistent supplier cost memory across days, `>=5%` supplier cost drift alerts, EWMA SKU velocity, Day-over-Day deltas, and `money_at_risk -> $0` clean-close streaks.
- **Zero-Retention Browser Upload & Full MCP JSON-RPC 2.0**: real multi-file upload in Close PWA (`POST /api/v1/seller/close/upload`) + standards-compliant 20-tool MCP server (`2024-11-05`).

**Next (v2.1): Autonomous Distribution.**
- Hosted close-by-email (forward inbox -> verified close reply + `proof.json`)
- Shelf-photo inventory counts (Vision -> `inventory.csv` diff)
- Review auto-triage webhooks & one-click supplier PO dispatch network

Principles that never change: $0 default, offline-first, cryptographically cited numbers,
zero LLM arithmetic, no phantom tasks, mock-by-default LLM, laptop-private data.
Propose a scenario via `.github/ISSUE_TEMPLATE/seller_scenario.yml`.
