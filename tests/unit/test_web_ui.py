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


def test_guide_and_accountant_share_navigation():
    client = _client()
    for page, other in (("accountant", "guide"), ("guide", "accountant")):
        html = client.get(f"/{page}/").text
        header = html.split("<header", 1)[1].split("</header>", 1)[0]
        assert 'class="app-header' in header
        assert 'id="themeBtn"' in header
        for target in ("../index.html", "../close/index.html", f"../{other}/index.html"):
            assert f'href="{target}"' in header
        for asset in ("app-header.css", "app-header.js"):
            assert f"../assets/{asset}" in html
            assert client.get(f"/assets/{asset}").status_code == 200


def test_guide_topics_and_practice_files_are_served():
    client = _client()
    guide = client.get("/guide/").text
    for topic in ("owner", "files", "calculator", "cpa", "dev"):
        assert f'href="#{topic}"' in guide
        assert f'id="rp-{topic}"' in guide
    for asset in ("guide.css", "guide.js", "../close/practice.js"):
        assert f'"{asset}?' in guide
        assert client.get(f"/guide/{asset}").status_code == 200
    assert 'href="../close/index.html?practice=mugs"' in guide
    assert 'src="practice.js"' in client.get("/close/").text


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
    assert "Daily Close for small shops" in showcase.text
    assert "./assets/showcase.css" in showcase.text
    assert "./assets/crypto-vcp.js" in showcase.text
    assert "./assets/docs-data.js" in showcase.text
    assert "./assets/showcase.js" in showcase.text

    # Zero decorative .jpg/.jpeg pictures and zero external CDN <script>/<link> tags
    import re

    assert ".jpg" not in showcase.text.lower()
    assert ".jpeg" not in showcase.text.lower()
    assert (
        re.search(
            r"<(?:script|link)\b[^>]+(?:src|href)=[\"']https?://",
            showcase.text,
            re.IGNORECASE,
        )
        is None
    )
    for removed in (
        "/assets/hero-vault.jpg",
        "/assets/merkle-craft.jpg",
        "/assets/architecture-maquette.jpg",
    ):
        assert client.get(removed).status_code == 404, removed

    # The Portal exposes the sample comparison, download and offline checker.
    for marker in (
        "Edition 4.1",
        "exampleFigures",
        "proof-lab",
        "proofOriginal",
        "proofClaimInput",
        "changeCopyBtn",
        "resetCopyBtn",
        "proofVerdictSeal",
        "downloadCertBtn",
        "./accountant/index.html#proofCheck",
        "Try a sample report",
        "./guide/index.html#dev",
        "./reference.html",
        "04 · Next steps",
        "Start a report",
        "Review a report",
        "Read the guide",
        "studio-deck",
        "studio-tabs-bar",
        "data-studio-tab",
        "data-studio-panel",
        "data-studio-view-all",
        "Show All 9",
        "studio-panel-hidden",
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
        "nexus-studio",
        "nexus-svg",
        "data-nexus-scale",
        "data-nexus-reg",
        "vcp-studio",
        "vcp-svg",
        "vcp-verdict",
        "vcp-claim-input",
        "data-vcp-preset",
        "17a06db4ea1faa22e33709287604718156f37bd97f13803c771ecf1fbb9f4eb2",
        "captable-studio",
        "captable-svg",
        "data-cap-preset",
        "data-cap-liq",
        "cap-pre-money",
        "cap-new-money",
        "cap-pool-pct",
        "cap-exit-val",
        "debt-studio",
        "debt-svg",
        "data-debt-preset",
        "data-debt-rbf",
        "debt-ebitda",
        "debt-revolver",
        "debt-sofr-shock",
        "debt-cash",
        "treasury-studio",
        "treasury-svg",
        "data-treasury-preset",
        "treasury-cash",
        "treasury-floor",
        "treasury-tbill-yield",
        "treasury-state-tax",
        "board-studio",
        "board-svg",
        "data-board-preset",
        "data-board-toggle",
        "88a5c4d13a600255bf5d1b409c7701dbbd41b0d7623f78cb4e6ed30bf1351d5c",
        "valuation-studio",
        "valuation-svg",
        "data-val-preset",
        "val-wacc",
        "val-growth",
        "val-exit-mult",
        "val-net-cash",
        "12.48%",
        "9 scenarios",
        "scenarioSelect",
        "Sample reports",
        "diagrams-atlas",
        "diagramAtlasShell",
        "diagram-viewport",
        "04-safe-to-spend-waterfall.svg",
    ):
        assert marker in showcase.text, marker

    # Sample values are calculated at runtime and tested in scenarios.test.js.
    panels = re.findall(r'data-studio-panel="([^"]+)"', showcase.text)
    assert len(set(panels)) == len(panels) == 9
    assert panels[0] == "runway-studio"
    assert re.findall(r'data-studio-tab="([^"]+)"', showcase.text) == panels
    for panel in panels:
        assert f'<option value="{panel}">' in showcase.text
    for marker in ("scenario-answer", "scenario-reset", "scenario-details", "scenario-visual"):
        assert showcase.text.count(f'class="{marker}"') == len(panels)

    assert 'class="diagram-tabs-bar topic-bar"' in showcase.text
    assert 'class="studio-tabs-bar topic-bar"' in showcase.text

    alias = client.get("/showcase/")
    assert alias.status_code == 200
    assert "../index.html" in alias.text

    for asset in (
        "/assets/showcase.css",
        "/assets/reference.css",
        "/assets/reference.js",
        "/assets/crypto-vcp.js",
        "/assets/docs-data.js",
        "/assets/showcase.js",
        "/assets/diagrams/01-morning-close-flow.svg",
        "/assets/diagrams/02-vcp-merkle-selective-disclosure.svg",
        "/assets/diagrams/03-mcp-architecture.svg",
        "/assets/diagrams/04-safe-to-spend-waterfall.svg",
        "/assets/diagrams/05-saas-vs-local-charging-cost.svg",
        "/assets/diagrams/06-marketplace-fee-charging-comparison.svg",
        "/assets/diagrams/07-engine-latency-benchmark-chart.svg",
        "/assets/diagrams/08-quad-facade-architecture-map.svg",
    ):
        resp = client.get(asset)
        assert resp.status_code == 200, asset
        if asset.endswith(".svg"):
            svg_body = resp.text.lstrip()
            assert svg_body.startswith("<svg"), asset
            assert (
                re.search(
                    r"(?:src|href|xlink:href)\s*=\s*[\"'][^\"']+\.jpe?g",
                    svg_body,
                    re.IGNORECASE,
                )
                is None
            ), asset
            assert (
                re.search(
                    r"<(?:script|link)\b[^>]+(?:src|href)=[\"']https?://",
                    svg_body,
                    re.IGNORECASE,
                )
                is None
            ), asset


def test_portal_keeps_technical_reference_out_of_the_main_page():
    import re

    from omni_one.mcp_server import TOOLS

    client = _client()
    portal = client.get("/index.html").text
    data = client.get("/assets/docs-data.js").text
    controller = client.get("/assets/showcase.js").text
    reference = client.get("/reference.html")
    assert reference.status_code == 200
    assert "./assets/reference.js" in reference.text
    assert "./assets/reference.js" not in portal
    for marker in (
        "4-Layer Engineering Contract",
        "Architecture decisions by release",
        "Handbook",
        "DOCS_CHAPTERS",
        "CODE_GEMS",
        "08-quad-facade-architecture-map.svg",
    ):
        assert marker not in portal + data + controller + reference.text, marker
    for section in ("code-craft", "living-docs", "mcp-theater"):
        assert f'id="{section}"' not in portal
        assert f'href="#{section}"' not in portal
    assert portal.count('class="door-col"') == 3
    assert "omni://shop/" not in portal
    assert "terminalOutput" not in portal
    assert 'href="../reference.html#tools"' in client.get("/guide/").text

    # Match the actual MCP registry and ensure all command links can be opened.
    tool_names = re.findall(r'\{ name: "([^"]+)"', data)
    assert sorted(tool_names) == sorted(TOOLS)
    examples = client.get("/assets/reference.js").text
    commands = set(re.findall(r'cmd: "omni-one ([\w-]+)', examples))
    assert len(commands) == 42
    assert set(re.findall(r'command: "([^"]+)"', data)) <= commands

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
        "omni-one ar-aging --demo",
        "ar_aging-1.0",
        "ar_conservation_verified",
        "allowance_conservation_verified",
        "ACC-METRO",
        "ACC-HARBOR",
        "ACC-SUMMIT",
        "omni-one promo-audit --demo",
        "promo-1.0",
        "discount_conservation_verified",
        "profit_conservation_verified",
        "VIP40",
        "BUNDLE20+WELCOME15",
        "omni-one budget-variance --demo",
        "budget-1.0",
        "variance_conservation_verified",
        "pv_conservation_verified",
        "reforecast_conservation_verified",
        "BUDGET_OVERRUN_ALERT",
        "omni-one suppliers --demo",
        "supplier-1.0",
        "creep_conservation_verified",
        "score_conservation_verified",
        "SUP-PACIFIC-TEXTILES",
        "SUP-NOVA-ROAST",
        "SUP-APEX-CERAMICS",
        "SUP-VALLEY-PACK",
        "omni-one payroll --demo",
        "payroll-1.0",
        "payroll_conservation_verified",
        "journal_balanced",
        "LABOR_RATIO_ALERT",
        "$42,543.86",
        "omni-one shipping-audit --demo",
        "shipping-1.0",
        "shipping_conservation_verified",
        "RECOVERY_ALERT",
        "$205.10",
        "omni-one cap-table --demo",
        "captable-1.0",
        "share_conservation_verified",
        "ownership_conservation_verified",
        "exit_conservation_verified",
        "CONTROL_ALERT",
        "17,014,513",
        "$11,101,633.37",
        "omni-one intercompany --demo",
        "interco-1.0",
        "RECONCILIATION_ACTION_NEEDED",
        "consolidated_balanced",
        "consolidation_conservation_verified",
        "cta_conservation_verified",
        "$503,800.00",
        "$129,360.00",
        "$762,800.00",
        "omni-one debt-covenants --demo",
        "debt-1.0",
        "COVENANT_BREACH",
        "amortization_conservation_verified",
        "debt_service_conservation_verified",
        "$1,180,000.00",
        "$486,357.88",
        "-$127,947.35",
        "40.62%",
        "omni-one rev-rec --demo",
        "revrec-1.0",
        "AUDIT_READY",
        "ssp_conservation_verified",
        "recognition_conservation_verified",
        "rollforward_conservation_verified",
        "liability_split_verified",
        "$112,000.00",
        "$80,400.00",
        "$60,400.00",
        "$20,000.00",
        "omni-one treasury-sweep --demo",
        "treasury-1.0",
        "FDIC_RISK_CRITICAL",
        "sweep_conservation_verified",
        "transfer_conservation_verified",
        "fdic_compliance_verified",
        "liquidity_floor_verified",
        "$1,450,000.00",
        "$800,000.00",
        "$53,114.92",
        "$40,849.54",
        "$5,421.90",
        "$1,250,000.00",
        "omni-one inventory-costing --demo",
        "invcost-1.0",
        "WRITEDOWN_ACTION_REQUIRED",
        "gafs_conservation_verified",
        "lifo_reserve_verified",
        "lcnrv_conservation_verified",
        "$40,060.00",
        "$1,895.00",
        "$24,900.00",
        "omni-one tax-provision --demo",
        "taxprov-1.0",
        "ESTIMATED_PAYMENT_DUE",
        "m1_bridge_verified",
        "provision_conservation_verified",
        "etr_reconciliation_verified",
        "quarterly_schedule_verified",
        "$840,000.00",
        "$37,800.00",
        "$188,267.75",
        "$213,096.00",
        "omni-one board-pack --demo --html-out ./omni-board-pack.html",
        "boardpack-1.0",
        "CRITICAL_GOVERNANCE_ALERT",
        "all_subengines_verified",
        "governance_score_valid",
        "merkle_chain_verified",
        "strict_csp_html_verified",
        "28,093 bytes",
        "omni-one lease-accounting --demo",
        "lease842-1.0",
        "ASC842_COMPLIANT",
        "liability_conservation_verified",
        "rou_conservation_verified",
        "straight_line_verified",
        "maturity_tieout_verified",
        "$677,584.19",
        "$673,584.19",
        "$709,449.81",
        "2cc5a181",
        "omni-one valuation --demo",
        "valuation-1.0",
        "TERMINAL_VALUE_HEAVY",
        "ufcf_conservation_verified",
        "dcf_conservation_verified",
        "ev_bridge_verified",
        "sensitivity_monotonicity_verified",
        "12.48125%",
        "$24,577,437.81",
        "$24,847,437.81",
        "$1.4604/sh",
        "a8bdace9",
        "schedule_c_to_csv",
    ):
        assert marker in examples, marker


def test_portal_displays_all_seven_diagrams_inline():
    import re

    page = _client().get("/index.html").text
    atlas = page.split('<section id="diagrams-atlas"', 1)[1].split("</section>", 1)[0]
    targets = re.findall(r'href="#(diagram-[^"]+)"', atlas)
    cards = re.findall(r'<article id="([^"]+)" class="diagram"([^>]*>.*?)</article>', atlas, re.S)
    assert [name for name, _ in cards] == targets
    assert len(set(targets)) == len(cards) == 7
    sources = set()
    for name, card in cards:
        # The diagram itself is visible even before the optional zoom controls load.
        preview = card.split("<details", 1)[0]
        image = re.search(r'<img src="(\./assets/diagrams/[^"]+\.svg)"[^>]+alt="[^"]+"', preview)
        assert image is not None, name
        assert "hidden" not in preview[: image.end()]
        assert f'href="{image[1]}" download' in card
        assert 'target="_blank"' not in card
        sources.add(image[1])
    assert len(sources) == 7


def test_portal_interactive_calculators_and_diagrams():
    showcase_js = _client().get("/assets/showcase.js").text
    for marker in (
        "88a5c4d13a600255bf5d1b409c7701dbbd41b0d7623f78cb4e6ed30bf1351d5c",
        "#cfoStudio",
        "#statementsStudio",
        "simulateRunwayCents",
        "renderRunwayStudio",
        "computePoasCents",
        "renderPoasStudio",
        "drawPoasSvg",
        "poas-studio",
        "poas-svg",
        "computeNexusCents",
        "renderNexusStudio",
        "drawNexusSvg",
        "nexus-studio",
        "nexus-svg",
        "vcpSha256Bytes",
        "computeVcpStudioTrace",
        "drawVcpStudioSvg",
        "renderVcpStudio",
        "vcp-studio",
        "vcp-svg",
        "computeCapTableStudio",
        "drawCapTableSvg",
        "renderCapTableStudio",
        "captable-studio",
        "captable-svg",
        "computeDebtStudio",
        "drawDebtStudioSvg",
        "renderDebtStudio",
        "debt-studio",
        "debt-svg",
        "computeTreasuryStudio",
        "drawTreasuryStudioSvg",
        "renderTreasuryStudio",
        "treasury-studio",
        "treasury-svg",
        "computeBoardStudio",
        "drawBoardStudioSvg",
        "renderBoardStudio",
        "board-studio",
        "board-svg",
        "computeValuationStudio",
        "drawValuationStudioSvg",
        "renderValuationStudio",
        "valuation-studio",
        "valuation-svg",
        "studio-deck",
        "data-studio-tab",
        "data-studio-panel",
        "activateStudio",
        "jumpToStudio",
        "showScenario",
    ):
        assert marker in showcase_js, marker


def test_blank_close_templates_can_build_an_upload_with_zero_and_missing_fees():
    """Exercise the actual downloads, including the difference between 0 and blank."""
    client = _client()
    rows = {
        "orders.csv": "2026-10-01,X001,Blue Mug,2,30,0,3\n2026-10-01,X002,Tea Pot,1,40,,2\n",
        "supplier_costs.csv": "Blue Mug,5,Local\nTea Pot,10,Local\n",
        "inventory.csv": "Blue Mug,0,Local\nTea Pot,2,Local\n",
    }
    files = []
    for name, data in rows.items():
        template = client.get(f"/close/templates/{name}")
        assert template.status_code == 200
        assert len(template.text.strip().splitlines()) == 1
        files.append(("files", (name, template.text.strip() + "\n" + data, "text/csv")))
    result = client.post("/api/v1/seller/close/upload", files=files)
    assert result.status_code == 200
    close = result.json()
    assert close["ingest_report"]["files_ingested"] == 3
    assert close["kpis"]["fees_estimated_count"] == 1
    assert close["kpis"]["fees"] == 3.20
    assert close["kpis"]["true_profit"] == 41.80
    assert close["reorder_sheet"][0]["days_left"] == 0
