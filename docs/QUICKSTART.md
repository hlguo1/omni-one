# Quickstart (60 seconds, $0)

Want the visual, step-by-step version with diagrams? Start at the **[Omni-One v2.1 Wiki](./wiki/README.md)** or open `web/guide/index.html` offline in your browser.

## 1. Install & Run Your First Verified Close

```bash
git clone https://github.com/garyguo123456789/omni-one.git && cd omni-one
pip install -r requirements-seller.txt && pip install -e .
omni-one doctor                                              # deps + pipeline smoke
omni-one onboard --demo --non-interactive                    # workspace + verified close + Morning Brief HTML + checklist
omni-one close --demo --out ./close_today                    # profit $169.09 · $102.75 at risk · Tote ORDER TODAY
omni-one verify ./close_today                                # offline VCP v1 SHA-256 verification
omni-one prove ./close_today --claim kpi:true_profit --out ./profit_cert  # zero-PII lender/CPA proof card
```

## 2. Run on Your Own Shop (10 Channels Supported)

```bash
mkdir -p /tmp/my_shop
cp ~/Downloads/*orders*.csv ~/Downloads/inventory.csv /tmp/my_shop/
cp examples/my_shop_template/*.csv /tmp/my_shop/             # optional starter templates
omni-one close --folder /tmp/my_shop --out ./close_today --shop "Maya's Handmade" --remember
omni-one watch --folder /tmp/my_shop --out ./closes --shop "Maya's Handmade"   # auto-close new exports
omni-one checklist list                                      # see open actions; mark complete with `omni-one done <id>`
```

## 3. Connect Claude Desktop / Claude Code / Cursor / Windsurf (MCP v2.1)

```bash
omni-one mcp inspect                                         # verify 24 tools · 6 resources · 4 grounded prompts
omni-one mcp install --client print                          # preview JSON snippet
omni-one mcp install --client claude --dry-run               # preview safe config diff (backups automatically)
```

## 4. Local Web PWAs, API Server & Python SDK

```bash
omni-one serve --port 5003 &                                 # Start Portal at / · API docs at /api/docs
PYTHONPATH=src python3 examples/sdk_demo.py
PYTHONPATH=src python3 examples/daily_close_demo.py
```
