"""Web UI is served by the same FastAPI process as the API."""


def _client():
    from fastapi.testclient import TestClient

    from omni_one.api.fastapi_app import create_omni_one_app

    return TestClient(create_omni_one_app(), raise_server_exceptions=False)


def test_root_redirects_to_close_pwa():
    client = _client()
    r = client.get("/", follow_redirects=False)
    assert r.status_code == 307
    assert r.headers["location"] == "/close/"


def test_static_ui_is_served():
    client = _client()
    close = client.get("/close/")
    assert close.status_code == 200
    assert "Daily Close" in close.text

    seller = client.get("/seller.html")
    assert seller.status_code == 200
    assert "Seller OS" in seller.text


def test_api_still_responds_with_web_mount():
    client = _client()
    assert client.get("/health").status_code == 200
    assert client.get("/api/v1/openapi-tags").status_code == 200


def test_flagship_showcase_and_assets_served():
    client = _client()
    showcase = client.get("/index.html")
    assert showcase.status_code == 200
    assert "Verifiable Autonomous Close OS" in showcase.text
    assert "./assets/showcase.css" in showcase.text
    assert "./assets/crypto-vcp.js" in showcase.text
    assert "./assets/docs-data.js" in showcase.text
    assert "./assets/showcase.js" in showcase.text

    # Zero decorative .jpg/.jpeg pictures in the pure-engineering showcase
    assert ".jpg" not in showcase.text.lower()
    assert ".jpeg" not in showcase.text.lower()
    for removed in (
        "/assets/hero-vault.jpg",
        "/assets/merkle-craft.jpg",
        "/assets/architecture-maquette.jpg",
    ):
        assert client.get(removed).status_code == 404, removed

    # Key pure-product interactive artifacts and specifications are rendered
    for marker in (
        "Edition 3.3",
        "Live Close Workbench",
        "inputs_root",
        "evidence_root",
        "close_digest",
        "chain_hash",
        "0 Ruff · 0 Mypy",
        "0 DeprecationWarnings",
        "4-Layer Engineering Contract",
        "Handbook · 20 Chapters",
        "46 Tools · 25 URIs · 4 Prompts",
        "All (46)",
        "Sidecars (23)",
        "omni://shop/ledger",
        "omni://shop/audit-manifest",
        "omni://shop/sentinel",
        "omni://shop/fee-audit",
        "omni://portfolio/consolidated",
        "omni://shop/runway",
        "omni://shop/cohorts",
        "omni://shop/tax-season",
        "omni://shop/pricing",
        "omni://shop/landed-cost",
        "omni://shop/dead-stock",
        "omni://shop/ad-roas",
        "omni://shop/cfo-brief",
        "omni://shop/subscriptions",
        "omni://shop/nexus",
        "omni://shop/payouts",
        "omni://shop/chargebacks",
        "omni://shop/statements",
        "omni://shop/rebalance",
        "05 · ledger",
        "06 · diff",
        "07 · audit-packet",
        "08 · fx",
        "09 · sentinel",
        "10 · notify",
        "11 · fee-audit",
        "12 · portfolio",
        "13 · runway",
        "14 · cohorts",
        "15 · tax-season",
        "16 · pricing",
        "17 · landed-cost",
        "18 · dead-stock",
        "19 · ad-roas",
        "20 · cfo",
        "21 · subscriptions",
        "22 · nexus",
        "23 · payouts",
        "24 · chargebacks",
        "25 · statements",
        "26 · rebalance",
        "runway-studio",
        "runwaySvg",
        "runwayOpeningSlider",
        "runwayLagSlider",
        "SPLIT_50_50",
        "poas-studio",
        "poas-svg",
        "poas-margin",
        "poas-spend",
        "poas-rev",
        "data-poas-preset",
        "8-Channel Fee Auditor",
        "Browser CFO Studio",
        "#cfoStudio",
        "#statementsStudio",
        "3-Statement Studio",
        "ADR-0007",
        "ADR-0008",
        "ADR-0009",
        "ADR-0010",
        "ADR-0011",
        "ADR-0012",
        "ADR-0013",
        "ADR-0014",
        "Quad-Facade",
        "28-Engine Benchmarks",
        "29 Pure Sidecars",
        "2,724+ Property Proofs",
        "ALL 7/7 Core Wiki Handbooks",
        "12-currency FX",
        "13-file Audit Packet",
        "@omni-one/sdk-ts",
        "216/216",
        "33 endpoints",
        "6.0ms",
        "6.6ms",
        "3,300+",
    ):
        assert marker in showcase.text, marker

    alias = client.get("/showcase/")
    assert alias.status_code == 200
    assert "../index.html" in alias.text

    for asset in (
        "/assets/showcase.css",
        "/assets/crypto-vcp.js",
        "/assets/docs-data.js",
        "/assets/showcase.js",
        "/assets/diagrams/01-morning-close-flow.svg",
        "/assets/diagrams/02-vcp-merkle-selective-disclosure.svg",
        "/assets/diagrams/03-mcp-architecture.svg",
        "/assets/diagrams/04-safe-to-spend-waterfall.svg",
    ):
        assert client.get(asset).status_code == 200, asset

    docs_js = client.get("/assets/docs-data.js").text
    for marker in (
        "Doc 09",
        "Doc 10",
        "Doc 11",
        "Doc 12",
        "Doc 13",
        "Doc 14",
        "Doc 15",
        "Doc 16",
        "Doc 17",
        "Doc 18",
        "Doc 19",
        "Doc 20",
        "Audit Packets & Multi-Currency FX",
        "Margin Sentinel & Zero-Network Digests",
        "Fee Schedule Auditor, Portfolio Consolidation & Shell Completions",
        "Cash Runway, Privacy-Safe Cohorts & Modular CLI",
        "IRS 1099-K Tax Season, Pricing Optimizer & Triple-Facade Architecture",
        "Landed-Cost Tariff Shield, Dead-Stock Liquidation & Exact Apportionment",
        "Autonomous CFO Orchestrator, Ad-Spend POAS & Quad-Facade SDK",
        "18 · Recurring Revenue (MRR/NRR), 50-State Economic Nexus & Browser CFO Studio",
        "19 · Multi-Processor Payout Reconciliation & Visa/Mastercard Chargeback Shield",
        "20 · GAAP 3-Statement Financial Package & Multi-Warehouse Rebalancing",
        "audit_packet",
        "fx_normalize",
        "margin_sentinel",
        "notify_payload",
        "fee_audit",
        "portfolio_consolidate",
        "cash_runway",
        "cohort_ltv",
        "tax_season",
        "pricing_optimizer",
        "landed_cost",
        "dead_stock",
        "ad_roas",
        "cfo_brief",
        "subscriptions",
        "nexus",
        "payouts",
        "chargebacks",
        "statements",
        "rebalance",
        "omni://shop/audit-manifest",
        "omni://shop/sentinel",
        "omni://shop/fee-audit",
        "omni://portfolio/consolidated",
        "omni://shop/runway",
        "omni://shop/cohorts",
        "omni://shop/tax-season",
        "omni://shop/pricing",
        "omni://shop/landed-cost",
        "omni://shop/dead-stock",
        "omni://shop/ad-roas",
        "omni://shop/cfo-brief",
        "omni://shop/subscriptions",
        "omni://shop/nexus",
        "omni://shop/payouts",
        "omni://shop/chargebacks",
        "omni://shop/statements",
        "omni://shop/rebalance",
        "accounting_ledger",
        "diff_closes",
        "@omni-one/sdk-ts",
        "216/216",
        "2,724+",
        "16.19 ms",
        "9,312 rows/sec",
        "9.59 ms",
        "916.7 roundtrips/sec",
        "0.636 ms",
        "1.65 ms",
        "1.92 ms",
        "mrr_conservation_verified",
        "sales_conservation_verified",
        "reconciliation_conservation_verified",
        "clearing_journal_balanced",
        "loss_conservation_verified",
        "pii_redacted",
        "cust_8dcb96ac487d",
        "SKU-CERAMIC-LAMP",
        "balance_sheet_balanced",
        "retained_earnings_reconciled",
        "cash_flow_reconciled",
        "three_statement_tied_out",
        "unit_conservation_verified",
        "financial_conservation_verified",
        "omni-financial-statements.html",
        "#statementsStudio",
        "#poas-studio",
        "ADR-0001",
        "ADR-0004",
        "ADR-0005",
        "ADR-0006",
        "ADR-0007",
        "ADR-0008",
        "ADR-0009",
        "ADR-0010",
        "ADR-0011",
        "ADR-0012",
        "ADR-0013",
        "ADR-0014",
        "Quad-Facade",
    ):
        assert marker in docs_js, marker

    showcase_js = client.get("/assets/showcase.js").text
    for marker in (
        "audit-packet",
        "omni-audit-packet-1.0",
        "omni-one fx --demo --base EUR",
        "packet_merkle_root",
        "omni-one sentinel --demo",
        "sentinel-1.0",
        "omni-one notify --demo --channel slack",
        "notify-1.0",
        "omni-one fee-audit --demo --tickets",
        "fee-audit-1.0",
        "omni-one portfolio --demo --base USD --verify",
        "portfolio-1.0",
        "portfolio_merkle_root",
        "omni-one runway --demo",
        "runway-1.0",
        "omni-one cohorts --demo",
        "cohort-ltv-1.0",
        "omni-one tax-season --demo",
        "tax-season-1.0",
        "omni-one pricing --demo",
        "pricing-1.0",
        "omni-one landed-cost --demo",
        "landed-cost-1.0",
        "apportionment_verified",
        "omni-one dead-stock --demo",
        "dead-stock-1.0",
        "capital_conservation_verified",
        "omni-one ad-roas --demo",
        "ad-roas-1.0",
        "budget_conservation_verified",
        "omni-one cfo --demo --verify --html-out ./cfo_brief.html",
        "cfo-brief-1.0",
        "cfo_brief_merkle_root",
        "impact_conservation_verified",
        "omni-one subscriptions --demo",
        "subscriptions-1.0",
        "mrr_conservation_verified",
        "omni-one nexus --demo",
        "nexus-1.0",
        "sales_conservation_verified",
        "omni-one payouts --demo",
        "payouts-1.0",
        "reconciliation_conservation_verified",
        "clearing_journal_balanced",
        "omni-one chargebacks --demo",
        "chargeback-1.0",
        "loss_conservation_verified",
        "pii_redacted",
        "cust_8dcb96ac487d",
        "SKU-CERAMIC-LAMP",
        "omni-one statements --demo --html-out ./omni-financial-statements.html",
        "statements-1.0",
        "three_statement_tied_out",
        "balance_sheet_balanced",
        "retained_earnings_reconciled",
        "cash_flow_reconciled",
        "omni-financial-statements.html",
        "#statementsStudio",
        "omni-one rebalance --demo",
        "rebalance-1.0",
        "unit_conservation_verified",
        "financial_conservation_verified",
        "schedule_c_to_csv",
        "simulateRunwayCents",
        "renderRunwayStudio",
        "computePoasCents",
        "renderPoasStudio",
        "drawPoasSvg",
        "poas-studio",
        "poas-svg",
        "conservation_verified",
    ):
        assert marker in showcase_js, marker
