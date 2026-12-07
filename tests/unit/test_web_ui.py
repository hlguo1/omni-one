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

    # Zero decorative .jpg pictures in the pure-engineering showcase
    assert ".jpg" not in showcase.text.lower()
    for removed in (
        "/assets/hero-vault.jpg",
        "/assets/merkle-craft.jpg",
        "/assets/architecture-maquette.jpg",
    ):
        assert client.get(removed).status_code == 404, removed

    # Key pure-product interactive artifacts and specifications are rendered
    for marker in (
        "Edition 3.1",
        "Live Close Workbench",
        "inputs_root",
        "evidence_root",
        "close_digest",
        "chain_hash",
        "0 Ruff · 0 Mypy",
        "0 DeprecationWarnings",
        "4-Layer Engineering Contract",
        "Handbook · 18 Chapters",
        "42 Tools · 21 URIs · 4 Prompts",
        "All (42)",
        "Sidecars (19)",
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
        "runway-studio",
        "runwaySvg",
        "runwayOpeningSlider",
        "runwayLagSlider",
        "SPLIT_50_50",
        "8-Channel Fee Auditor",
        "Browser CFO Studio",
        "#cfoStudio",
        "ADR-0007",
        "ADR-0008",
        "ADR-0009",
        "ADR-0010",
        "ADR-0011",
        "ADR-0012",
        "Quad-Facade",
        "24-Engine Benchmarks",
        "2,180+ Property Proofs",
        "12 FX Currencies",
        "13-file Audit Packet",
        "@omni-one/sdk-ts",
        "172/172",
        "29 endpoints",
        "16ms",
        "6.0ms",
        "6.6ms",
        "2,000+",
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
        "Audit Packets & Multi-Currency FX",
        "Margin Sentinel & Zero-Network Digests",
        "Fee Schedule Auditor, Portfolio Consolidation & Shell Completions",
        "Cash Runway, Privacy-Safe Cohorts & Modular CLI",
        "IRS 1099-K Tax Season, Pricing Optimizer & Triple-Facade Architecture",
        "Landed-Cost Tariff Shield, Dead-Stock Liquidation & Exact Apportionment",
        "Autonomous CFO Orchestrator, Ad-Spend POAS & Quad-Facade SDK",
        "18 · Recurring Revenue (MRR/NRR), 50-State Economic Nexus & Browser CFO Studio",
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
        "accounting_ledger",
        "diff_closes",
        "@omni-one/sdk-ts",
        "172/172",
        "2,180+",
        "16.05 ms",
        "9,096 rows/sec",
        "9.67 ms",
        "923.1 roundtrips/sec",
        "0.636 ms",
        "0.959 ms",
        "1.06 ms",
        "mrr_conservation_verified",
        "sales_conservation_verified",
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
        "schedule_c_to_csv",
        "simulateRunwayCents",
        "renderRunwayStudio",
        "conservation_verified",
    ):
        assert marker in showcase_js, marker
