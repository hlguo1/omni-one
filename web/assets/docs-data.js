// Shared shop examples, setup steps and MCP tool names.
(function (rootScope) {
  "use strict";

  // Illustrative businesses. The first example uses the bundled seed-42 close.
  var PERSONAS = {
    maya: { id: "maya", caption: "Handmade goods · 8 orders", gmv: 274, trueProfit: 169.09, restock: 40, urgentNote: "Check the tote bags first. At the current sales rate, 2 bags would last about 2 days." },
    carlos: { id: "carlos", caption: "Clothing shop · 142 orders", gmv: 4280, trueProfit: 2214.60, restock: 540, urgentNote: "The restock budget covers 45 shirts at $12 each." },
    priya: { id: "priya", caption: "12 shops · 684 orders", gmv: 47615.33, trueProfit: 14215.32, restock: 1273.60, urgentNote: "Review each shop separately before allocating the restock budget." }
  };

  function setup(id, summary, steps) {
    return { id: id, summary: summary, steps: steps.map(function (step, index) {
      return { num: "0" + (index + 1), title: step[0], note: step[1], cmd: step[2], actionHref: step[3], actionLabel: step[2] };
    }) };
  }
  function install(id, python) {
    return setup(id, "From a project checkout, use a Python 3.10–3.12 virtual environment.", [
      ["Install Omni-One", "This step downloads dependencies.", python + " -m pip install -r requirements-seller.txt && " + python + " -m pip install -e ."],
      ["Build a sample report", "Saves the sample files in close_demo.", "omni-one close --demo --out ./close_demo"],
      ["Check the report", "Compares the report with the proof in the same folder.", "omni-one verify ./close_demo"]
    ]);
  }
  var ONBOARD_TRACKS = {
    unix: install("unix", "python3"),
    windows: install("windows", "python"),
    browser: setup("browser", "Explore a sample without uploading files.", [
      ["See a shop report", "Check sales and costs for eight sample orders.", "Open sample report", "./close/index.html?demo=1"],
      ["Plan for bills", "Change the restock budget and compare what’s left.", "Open profit calculator", "./guide/index.html?example=maya#calculator"],
      ["Prepare your files", "Preview the columns or practice with a two-mug sale.", "See CSV templates", "./guide/index.html#files"]
    ]),
    docker: setup("docker", "Run these commands from the project folder with Docker Compose installed.", [
      ["Start the server", "Build and start the app in the background.", "docker compose up -d"],
      ["Check the server", "Wait for a successful response.", "curl -fsS http://localhost:5003/health"],
      ["Open the local app", "Choose a sample or review your own files.", "Open Daily Close", "http://localhost:5003/close/"]
    ]),
    mcp: setup("mcp", "Install Omni-One first. For Cursor, replace claude with cursor.", [
      ["Check the tools", "Run the local MCP checks.", "omni-one mcp inspect"],
      ["Preview changes", "Review the proposed configuration before writing it.", "omni-one mcp install --client claude --dry-run"],
      ["Save the configuration", "This updates your client settings. Restart the client afterwards.", "omni-one mcp install --client claude"]
    ])
  };

  var MCP_TOOLS = [
    { name: "seller_close", cat: "core", desc: "Build a sales report with costs, profit and proof" },
    { name: "seller_briefing", cat: "core", desc: "Summarize the shop’s results" },
    { name: "seller_scenarios", cat: "core", desc: "Compare possible changes to sales and costs" },
    { name: "seller_operations", cat: "core", desc: "Prepare replies, restock suggestions and supplier orders" },
    { name: "simulate_profit", cat: "core", desc: "Estimate how a price or cost change affects profit" },
    { name: "auto", cat: "core", desc: "Choose a report based on the files in a folder" },
    { name: "verify_close", cat: "proof", desc: "Check a report’s proof and links to earlier reports" },
    { name: "prove_claim", cat: "proof", desc: "Create a proof for one figure" },
    { name: "close_history", cat: "proof", desc: "Review past reports for a shop" },
    { name: "diff_closes", command: "diff", cat: "proof", desc: "Compare two reports and see what changed" },
    { name: "audit_packet", command: "audit-packet", cat: "proof", desc: "Build a ZIP of report files and verification instructions" },
    { name: "tax_cash_reserve", cat: "sidecar", desc: "Estimate a tax reserve and the amount left after restocking" },
    { name: "accounting_ledger", command: "ledger", cat: "sidecar", desc: "Create journal entries for QuickBooks, Xero or Beancount" },
    { name: "fx_normalize", command: "fx", cat: "sidecar", desc: "Convert report amounts between currencies" },
    { name: "margin_sentinel", command: "sentinel", cat: "sidecar", desc: "Flag unusual changes in profit margin" },
    { name: "notify_payload", command: "notify", cat: "sidecar", desc: "Prepare a notification without sending it" },
    { name: "fee_audit", command: "fee-audit", cat: "sidecar", desc: "Compare actual fees with the expected rates" },
    { name: "portfolio_consolidate", command: "portfolio", cat: "sidecar", desc: "Combine reports from several shops" },
    { name: "cash_runway", command: "runway", cat: "sidecar", desc: "Estimate how long cash will last" },
    { name: "cohort_ltv", command: "cohorts", cat: "sidecar", desc: "Compare repeat purchases across customer groups" },
    { name: "tax_season", command: "tax-season", cat: "sidecar", desc: "Organize sales and costs for tax preparation" },
    { name: "pricing_optimizer", command: "pricing", cat: "sidecar", desc: "Estimate break-even prices and bundle margins" },
    { name: "landed_cost", command: "landed-cost", cat: "sidecar", desc: "Estimate product costs after freight and duties" },
    { name: "dead_stock", command: "dead-stock", cat: "sidecar", desc: "Find slow stock and test markdowns" },
    { name: "ad_roas", command: "ad-roas", cat: "sidecar", desc: "Compare ad spending with the profit it generates" },
    { name: "cfo_brief", command: "cfo", cat: "sidecar", desc: "Summarize financial results and suggested next steps" },
    { name: "subscriptions", command: "subscriptions", cat: "sidecar", desc: "Track recurring revenue and missed payments" },
    { name: "nexus", command: "nexus", cat: "sidecar", desc: "Check sales against state tax thresholds" },
    { name: "payouts", command: "payouts", cat: "sidecar", desc: "Match processor payouts with bank deposits" },
    { name: "chargebacks", command: "chargebacks", cat: "sidecar", desc: "Review payment disputes and potential recoveries" },
    { name: "statements", command: "statements", cat: "sidecar", desc: "Prepare an income statement, cash flow and balance sheet" },
    { name: "rebalance", command: "rebalance", cat: "sidecar", desc: "Find stock transfers between warehouses" },
    { name: "ar_aging", command: "ar-aging", cat: "sidecar", desc: "Group unpaid invoices by age and estimate losses" },
    { name: "promo_audit", command: "promo-audit", cat: "sidecar", desc: "Check how discounts affect margins" },
    { name: "budget_variance", command: "budget-variance", cat: "sidecar", desc: "Compare the budget with actual results" },
    { name: "suppliers", command: "suppliers", cat: "sidecar", desc: "Check supplier deliveries and price changes" },
    { name: "payroll", command: "payroll", cat: "sidecar", desc: "Estimate employer payroll costs and commissions" },
    { name: "shipping_audit", command: "shipping-audit", cat: "sidecar", desc: "Check carrier charges and late deliveries" },
    { name: "cap_table", command: "cap-table", cat: "sidecar", desc: "Estimate ownership after a funding round" },
    { name: "intercompany", command: "intercompany", cat: "sidecar", desc: "Combine company accounts and remove internal transactions" },
    { name: "debt_covenants", command: "debt-covenants", cat: "sidecar", desc: "Check loan terms under different interest rates" },
    { name: "rev_rec", command: "rev-rec", cat: "sidecar", desc: "Track revenue earned and revenue still deferred" },
    { name: "treasury_sweep", command: "treasury-sweep", cat: "sidecar", desc: "Compare cash allocation and Treasury bill scenarios" },
    { name: "inventory_costing", command: "inventory-costing", cat: "sidecar", desc: "Compare inventory valuation methods" },
    { name: "tax_provision", command: "tax-provision", cat: "sidecar", desc: "Estimate the corporate tax provision" },
    { name: "board_pack", command: "board-pack", cat: "sidecar", desc: "Combine financial checks into a board report" },
    { name: "lease_accounting", command: "lease-accounting", cat: "sidecar", desc: "Calculate lease assets, liabilities and payments" },
    { name: "valuation", command: "valuation", cat: "sidecar", desc: "Compare business valuation methods" },
    { name: "morning_digest", cat: "sidecar", desc: "Generate a printable daily summary" },
    { name: "action_checklist", cat: "sidecar", desc: "Track which tasks have been completed" },
    { name: "cashflow_close", cat: "domain", desc: "Estimate cash needs over the next 13 weeks" },
    { name: "returns_close", cat: "domain", desc: "Check why items were returned and how much refunds cost" },
    { name: "forecast_close", cat: "domain", desc: "Forecast when products may run out" },
    { name: "revops_close", cat: "domain", desc: "Compare customer retention and sales channels" },
    { name: "ops_close", cat: "domain", desc: "Flag late orders and shipping issues" },
    { name: "reputation_close", cat: "domain", desc: "Identify reviews that need a reply" },
    { name: "rollup_close", cat: "domain", desc: "Combine reports across multiple shops" },
    { name: "micro_close", cat: "domain", desc: "Prepare a report for a small local business" },
    { name: "pipeline_close", cat: "domain", desc: "Process a stream of transactions" },
    { name: "vision_close", cat: "domain", desc: "Read receipts and invoices with local OCR" },
    { name: "pipeline_analyze", cat: "domain", desc: "Flag unusual transaction patterns" },
    { name: "vision_analyze", cat: "domain", desc: "Extract line items from an invoice image" }
  ];

  var dataApi = {
    PERSONAS: PERSONAS,
    ONBOARD_TRACKS: ONBOARD_TRACKS,
    MCP_TOOLS: MCP_TOOLS
  };

  if (typeof module !== "undefined" && module.exports) {
    module.exports = dataApi;
  } else {
    rootScope.OmniDocsData = dataApi;
  }
})(typeof window !== "undefined" ? window : globalThis);
