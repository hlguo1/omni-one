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
        "Live Close Workbench",
        "inputs_root",
        "evidence_root",
        "close_digest",
        "chain_hash",
        "0 Ruff · 0 Mypy",
        "4-Layer Engineering Contract",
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



