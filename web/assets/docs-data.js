/**
 * Omni-One v4.1 — Structured Knowledge Base for Showcase, Quickstart & Living Docs
 * ============================================================================
 * Zero external JSON fetches needed: works seamlessly over https://, localhost,
 * and offline file:// with instant search and zero layout shift.
 */
(function (rootScope) {
  "use strict";

  /** Interactive Hero Persona Profiles (powers Live Interactive Close Workbench) */
  var PERSONAS = {
    maya: {
      id: "maya",
      name: "Maya's Handmade Shop",
      role: "Solo Maker · Etsy + Shopify + IG DMs",
      caption: "Golden Demo · seed 42 · 8 orders · 42 claims",
      cmd: "omni-one close --folder ./inbox --shop \"Maya's Shop\"",
      latency: "184ms",
      channels: ["Shopify", "Etsy", "IG DMs", "OCR Invoice"],
      channelsShort: "Shopify · Etsy · IG DMs · OCR",
      ordersCount: "8 orders",
      claimsCount: "42 [file:line]",
      citations: ["orders.csv:4-11", "inventory.csv:3", "ig_dms.txt:14", "invoice.png:OCR"],
      healthScore: "74/100",
      healthBadge: "GRADE B",
      gmv: 274.00,
      trueProfit: 169.09,
      marginPct: "61.7% landed margin",
      safeSpend: 86.82,
      safeNote: "after $42.27 tax · $40 restock",
      taxVault: 42.27,
      restock: 40.00,
      urgentNote: "Reorder Tote Bag Handmade ×10 today (2.3 days left)",
      digest: "f4d24d2d637b…049e6d"
    },
    carlos: {
      id: "carlos",
      name: "Atelier Norte Apparel",
      role: "4-Person Brand · Shopify + Amazon + TikTok + Stripe",
      caption: "4-Channel Close · 142 orders · 318 claims",
      cmd: "omni-one close --folder ./inbox --shop \"Atelier Norte\"",
      latency: "241ms",
      channels: ["Shopify", "Amazon", "TikTok Shop", "Stripe"],
      channelsShort: "Shopify · Amazon · TikTok · Stripe",
      ordersCount: "142 orders",
      claimsCount: "318 [file:line]",
      citations: ["shopify.csv:18-160", "amazon_fee.csv:42", "tiktok.csv:9", "stripe.csv:27"],
      healthScore: "81/100",
      healthBadge: "SOLID",
      gmv: 4280.00,
      trueProfit: 2214.60,
      marginPct: "51.7% landed margin",
      safeSpend: 1120.95,
      safeNote: "after $553.65 tax · $540 restock",
      taxVault: 553.65,
      restock: 540.00,
      urgentNote: "Heavyweight Linen Overshirt ×45 PO drafted ($540.00)",
      digest: "8a91e4c01b3f…c912a4"
    },
    priya: {
      id: "priya",
      name: "Meridian Fractional CFO",
      role: "CPA Advisory · 12-Client Multi-Shop Rollup",
      caption: "12-Shop Rollup · 684 orders · 1,420 claims",
      cmd: "omni-one portfolio --demo --base USD --verify",
      latency: "312ms",
      channels: ["USD · EUR · GBP Shops", "Shopify", "Stripe", "Square POS"],
      channelsShort: "Multi-Shop · USD · EUR · GBP",
      ordersCount: "638 orders",
      claimsCount: "1,420 [file:line]",
      citations: ["portfolio_merkle.json:1", "cpa_ledger.csv:88", "payouts.csv:114", "proof.json:L6"],
      healthScore: "94/100",
      healthBadge: "AUDIT-READY",
      gmv: 47615.33,
      trueProfit: 14215.32,
      marginPct: "29.85% portfolio margin",
      safeSpend: 5853.99,
      safeNote: "after $7,087.73 tax · $1,273.60 PO",
      taxVault: 7087.73,
      restock: 1273.60,
      urgentNote: "Verified 3-shop RFC-6962 portfolio_merkle_root (10/10 checks)",
      digest: "eb20c69a948e…24be911"
    }
  };

  /** 5 Interactive Getting Started Wizard Tracks */
  var ONBOARD_TRACKS = {
    unix: {
      id: "unix",
      label: "macOS / Linux",
      time: "~60 seconds",
      summary: "Install once in a clean virtualenv, run FASB ASC 842 / IFRS 16 Lease Accounting and the 5-Year CAPM/WACC DCF & Comps Valuation Engine alongside ASC 740 Tax Provision, 8-Engine Board Pack, Treasury FDIC Sweep & GAAP 3-Statements, and verify the whole repo (5,004+ proofs!) with make verify.",
      steps: [
        {
          num: "01",
          title: "Clone & install offline core ($0 dependencies)",
          cmd: "git clone https://github.com/hlguo1/omni-one.git && cd omni-one && pip install -r requirements-seller.txt && pip install -e .",
          note: "Runs completely offline on Python 3.10–3.12 with SELLER_MAX_LLM_USD=0.0, root ARCHITECTURE.md codebase map, Quad-Facade modular architecture (ADR-0008..0022 · 22 ADRs · 6.0 ms SDK / 6.6 ms CLI import), HISTORIC 5,004+ property proofs & make verify."
        },
        {
          num: "02",
          title: "Run ASC 842 Lease Accounting & 5-Year CAPM/WACC DCF Valuation",
          cmd: "omni-one lease-accounting --demo && omni-one valuation --demo",
          note: "ASC 842 Lease Accounting (ROU $677,584.19 · Liab $673,584.19 [$222.3k ST + $451.3k LT] · Footnote $740,289.60 - $66,705.41 == $673,584.19 · $709,449.81 GL 0c) + 5-Yr DCF Valuation (WACC 12.48125% · Blended EV $24,577,437.81 · Equity $24,847,437.81 · $1.4604/sh · Rule-of-40 50.0% · 5-Method Football Field)."
        },
        {
          num: "03",
          title: "Compile 8-Engine Board Pack, GAAP Lender Pack & 10-Engine CFO Brief",
          cmd: "omni-one board-pack --demo --html-out ./omni-board-pack.html && omni-one cfo --demo --verify --html-out ./cfo_brief.html",
          note: "Depth-3 Merkle-of-Merkles Board Pack (63/100 D · 9 resolutions · 28,093B strict-CSP HTML) + 10-engine Merkle-sealed Autonomous CFO Decision Brief ($6,526.90/30d across 10 ranked actions)."
        }
      ]
    },
    mcp: {
      id: "mcp",
      label: "Claude / Cursor MCP",
      time: "~30 seconds",
      summary: "Connect modular MCP v4.1 (62 MCP Tools · 41 URIs!): attach all 62 tools, 41 live resource URIs (39 concrete + 2 URI templates), and 4 zero-math prompts from src/omni_one/mcp/ (v4.1.0) with atomic config backups.",
      steps: [
        {
          num: "01",
          title: "Preview or install MCP server config safely",
          cmd: "omni-one mcp install --client claude --dry-run && omni-one mcp install --client claude",
          note: "Supports --client claude | claude-code | cursor | windsurf | print. Creates a timestamped .bak backup and fails closed on corrupt JSON."
        },
        {
          num: "02",
          title: "Verify all stdio protocol invariants (MCP v4.1 · 62 Tools · 41 URIs)",
          cmd: "omni-one mcp inspect",
          note: "Checks strict stdout isolation, protocol negotiation (2024-11-05 & 2025-03-26), 62/62 tool schemas (incl. lease_accounting, valuation, tax_provision, board_pack, treasury_sweep, inventory_costing, debt_covenants, rev_rec, cap_table, intercompany, payroll, shipping_audit, budget_variance, suppliers, ar_aging, promo_audit, statements, rebalance, payouts, chargebacks, subscriptions, nexus & cfo_brief), 41 resource URIs (incl. omni://shop/lease-accounting & omni://shop/valuation), and 4 prompts."
        },
        {
          num: "03",
          title: "Ask Claude grounded valuation & ASC 842 lease questions (zero LLM math)",
          cmd: "\"Read omni://shop/lease-accounting and omni://shop/valuation — quote exact ASC 842 ROU Asset ($677,584.19), Lease Liability ($673,584.19), WACC (12.48125%), Blended DCF EV ($24,577,437.81), Equity Value ($24,847,437.81 · $1.4604/sh), and Rule-of-40 (50.00%) verbatim.\"",
          note: "Claude reads deterministic JSON from your local snapshot — never inventing or rounding a single ROU cent, IBR discount factor, CAPM WACC basis point, or RFC-6962 Merkle root."
        }
      ]
    },
    browser: {
      id: "browser",
      label: "Zero-Install Browser PWA",
      time: "Instant (0s)",
      summary: "No Python, no terminal, no cloud account. Open our 2 Executive Browser PWA Studios (/close/#cfoStudio & /accountant/#statementsStudio) plus ALL 9 Live Interactive Zero-CDN Studios (#runway-studio, #poas-studio, #nexus-studio, #vcp-studio, #captable-studio, #debt-studio, #treasury-studio, #board-studio & #valuation-studio) in Showcase Edition 4.1 directly over file:// with WiFi off.",
      steps: [
        {
          num: "01",
          title: "Explore the Golden Demo & Browser CFO Studio in Daily Close PWA",
          cmd: "./close/index.html?demo=1",
          actionHref: "./close/index.html?demo=1",
          actionLabel: "Launch Daily Close + CFO Studio →",
          note: "Includes Simple/CFO views, live #cfoStudio (5-pillar score bars, ranked $6,526.90/30d actions, VERIFIED 8/8 badge, 1-click omni-cfo-brief.html download & offline fallback), plus QuickBooks/Xero/Beancount & Audit Packet .zip downloads."
        },
        {
          num: "02",
          title: "Generate 3-Statement Lender Packs (#statementsStudio) & verify Audit Packets offline",
          cmd: "./accountant/index.html#statementsStudio",
          actionHref: "./accountant/index.html#statementsStudio",
          actionLabel: "Open Accountant Verifier + 3-Stmt Studio →",
          note: "Live GAAP 3-Statement Lender Pack Studio (#statementsStudio: 4-way 0c tie-out, Lender Ratios 3.81x CR / 0.77x D/E & 1-click omni-financial-statements.html download) + offline 13-file Audit Packet Folder Verifier on file:// with WiFi off."
        },
        {
          num: "03",
          title: "Simulate 5-Year DCF Valuation (#valuation-studio), Boardroom Governance, FDIC Sweeps, Debt, Cap Tables, VCP, Nexus, POAS & Runway offline",
          cmd: "#valuation-studio",
          actionHref: "#valuation-studio",
          actionLabel: "Jump to #valuation-studio Simulator ↓",
          note: "9 live zero-CDN SVG studios right on this page (#runway-studio, #poas-studio, #nexus-studio, #vcp-studio, #captable-studio, #debt-studio, #treasury-studio, #board-studio, #valuation-studio) plus our 3-minute visual export guide for Shopify, Etsy, Amazon, TikTok Shop, Square, and Stripe."
        }
      ]
    },
    docker: {
      id: "docker",
      label: "Docker & Self-Host",
      time: "~90 seconds",
      summary: "Spin up the full FastAPI REST server (Quad-Facade api/routes/ per ADR-0009..ADR-0022), OpenAPI docs, and all offline PWAs including both Executive Studios (/close/#cfoStudio & /accountant/#statementsStudio) in a single verified container.",
      steps: [
        {
          num: "01",
          title: "Start the complete Omni-One container stack",
          cmd: "docker compose up -d",
          note: "Serves Showcase Edition 4.1 (with all 9 studios: #runway-studio, #poas-studio, #nexus-studio, #vcp-studio, #captable-studio, #debt-studio, #treasury-studio, #board-studio & #valuation-studio) at /showcase/, Daily Close PWA + CFO Studio at /close/, Accountant Verifier + 3-Statement Studio at /accountant/, and OpenAPI at /api/docs."
        },
        {
          num: "02",
          title: "Verify health & readiness probes",
          cmd: "curl -sf http://localhost:5003/health && curl -sf http://localhost:5003/readiness",
          note: "Every release is verified in GitHub Actions against full Docker build + health + live /api/v1/auto/close."
        },
        {
          num: "03",
          title: "Call ASC 842 Lease Accounting or 5-Year DCF Valuation REST APIs",
          cmd: "curl -sf -X POST http://localhost:5003/api/v1/seller/valuation -H 'Content-Type: application/json' -d '{\"demo\": true}'",
          note: "1-to-1 parity with Quad-Facade Python OmniOneClient (client.py -> sdk/) and @omni-one/sdk-ts v4.1.0 (432/432 offline checks · 86/86 contract PASS · REGEN PASS · 49 typed endpoints)."
        }
      ]
    },
    windows: {
      id: "windows",
      label: "Windows PowerShell",
      time: "~60 seconds",
      summary: "Native Windows PowerShell setup with UTF-8 safe CSV handling, atomic file replacements, and Cursor/Claude MCP v4.1 (62 tools · 41 URIs) support.",
      steps: [
        {
          num: "01",
          title: "Create isolated venv & install Omni-One",
          cmd: "py -3.12 -m venv .venv; .\\.venv\\Scripts\\Activate.ps1; pip install -r requirements-seller.txt; pip install -e .",
          note: "Uses pure-Python stdlib + lightweight scientific deps; zero WSL required, 0 DeprecationWarnings."
        },
        {
          num: "02",
          title: "Run ASC 842 Lease Accounting, 5-Year DCF Valuation & 8-Engine Board Pack",
          cmd: "omni-one lease-accounting --demo; omni-one valuation --demo; omni-one board-pack --demo --html-out .\\omni-board-pack.html",
          note: "ASC 842 Leases (ROU $677.6k · Liab $673.6k · $709.4k GL), 5-Yr DCF Valuation (Blended EV $24.58M · Equity $24.85M · $1.4604/sh · Rule-of-40 50.0%), and 8-Engine Board Pack (Score 63/100 D)."
        },
        {
          num: "03",
          title: "Connect Cursor or Claude Desktop on Windows",
          cmd: "omni-one mcp install --client cursor",
          note: "Automatically resolves %APPDATA% paths and writes sys.executable so venv imports never fail (all 62 tools & 41 URIs)."
        }
      ]
    }
  };

  /** 28 Living Documentation Chapters (Full Reader Right Inside the Showcase) */
  var DOCS_CHAPTERS = [
    {
      id: "quickstart",
      num: "Doc 01",
      track: "Shop Owner",
      title: "60-Second Shop Owner Quickstart",
      readTime: "2 min read",
      sourcePath: "docs/wiki/01-owner-60-second-start.md",
      summary: "From messy exports to an 8-file verifiable morning close — zero OAuth integrations, zero cloud accounts, zero spreadsheet formulas.",
      diagram: "./assets/diagrams/01-morning-close-flow.svg",
      diagramCaption: "End-to-end deterministic morning close flow: messy files in → 8 cited, cryptographically sealed artifacts out.",
      sections: [
        {
          heading: "Why sellers close the day instead of staring at dashboards",
          body: "Small omnichannel shops and venture-backed brands drown in fragmented tabs: quarterly ASC 740 tax provisions and IRC §41 R&D credits slip past IRC §6655 safe harbors, fragmented investor board decks hide simultaneous bank covenant breaches and $800k FDIC exposure, unverified FIFO/LIFO/WAVG layers hide LCNRV inventory write-downs, 1.13x RBF advances mask a 40.62% effective APR, and circular Series A pool shuffles hide founder dilution. Omni-One ingests whatever raw files you drop in one folder — with zero column renaming — and outputs concrete morning & boardroom decisions in under a second."
        },
        {
          heading: "The 8-file Morning Bundle (+ 2 Executive Browser PWA Studios, 8 Live SVG Studios & 13-File Audit Packet)",
          bullets: [
            "morning_brief.html — 26.9 KB zero-CDN printable executive card with 3 inline SVG charts and 1-click mailto: POs",
            "omni-board-pack.html & #board-studio — 28,093-byte strict-CSP 8-Engine Boardroom Packet sealed by a depth-3 RFC-6962 Merkle-of-Merkles Master Root (cb9b0106d58c...) plus live interactive Governance Simulator",
            "cfo_brief.html & /close/#cfoStudio — 19.8 KB strict-CSP 10-engine Autonomous CFO Decision Brief sealed with RFC-6962 cfo_brief_merkle_root plus live Browser CFO Studio",
            "omni-financial-statements.html & /accountant/#statementsStudio — strict-CSP GAAP 3-Statement Lender Pack with 4-way 0c tie-out ($467,360.00 A == L+E) plus live Accountant PWA 3-Statement Studio",
            "close.json & close.csv — Complete cited P&L, KPIs, SKU unit economics, and payout reconciliation",
            "reorder.csv & po.txt — Stockout urgency ranked by profit-at-risk plus ready-to-send supplier purchase orders",
            "replies.txt — Prioritized P0/P1 customer reply drafts citing exact [file:line] order evidence",
            "proof.json — RFC-6962 SHA-256 Merkle receipt sealing every raw input byte and every extracted claim (tamper-testable live in #vcp-studio; Series A modeled in #captable-studio; covenants in #debt-studio; FDIC T-bill sweep in #treasury-studio; 8-pillar boardroom in #board-studio)"
          ]
        }
      ],
      codeTitle: "Run your first verified close (+ v4.0 ASC 740 Tax Provision & 8-Engine Board Pack)",
      codeLang: "bash",
      code: "omni-one onboard --demo --non-interactive\n# -> GMV $274.00 · True Profit $169.09 (61.7%) · Safe to Spend $86.82\n# -> Wrote 8 files including morning_brief.html & proof.json\n\n# Run ASC 740 Tax Provision ($188,267.75 · 22.15% ETR · $37.8k R&D credit) & 8-Engine Board Pack (Score 63/100 D):\nomni-one tax-provision --demo && omni-one board-pack --demo --html-out ./omni-board-pack.html\nomni-one statements --demo --html-out ./omni-financial-statements.html"
    },
    {
      id: "tax-vault",
      num: "Doc 02",
      track: "Shop Owner",
      title: "Money Walk & Safe-to-Spend Tax Vault",
      readTime: "3 min read",
      sourcePath: "docs/wiki/02-money-and-tax-vault.md",
      summary: "Translate landed accrual profit into exact daily bank transfers for IRS quarterly taxes, sales tax escrow, urgent restocks, and dispute buffers.",
      diagram: "./assets/diagrams/04-safe-to-spend-waterfall.svg",
      diagramCaption: "Golden Demo cash walk from $274.00 Gross Sales down to $86.82 Safe-to-Spend cash.",
      sections: [
        {
          heading: "The founder cash trap solved mathematically",
          body: "Accrual profit tells you whether your unit economics work, not whether your bank balance is safe to spend. Implemented as a pure sidecar in src/omni_one/packs/tax_cash_reserve.py, Omni-One peels off Sales Tax Escrow, Income Tax Vault (default 25%), and Urgent Restock PO cash before reporting your Safe-to-Spend owner draw — plus flags your next IRS quarterly deadline."
        },
        {
          heading: "Pure-Sidecar Guarantee",
          bullets: [
            "Reads close.json without ever mutating build_daily_close() or close_accounting_payload()",
            "Computes quarterly_tax_projection_usd scaled cleanly from your close period_days",
            "Separates Safe-to-Spend ($86.82) from post-dispute-buffer exposure ($102.75 at risk in 3 DMs)",
            "Accessible via CLI, REST (POST /api/v1/seller/tax-reserve), MCP tool tax_cash_reserve, and omni://shop/tax-reserve"
          ]
        }
      ],
      codeTitle: "Compute Safe-to-Spend via Python SDK or REST",
      codeLang: "python",
      code: "from omni_one.client import OmniOneClient\n\nclient = OmniOneClient()\nvault = client.tax_cash_reserve(demo=True, income_tax_rate_pct=25.0, sales_tax_rate_pct=0.0)\nprint(vault[\"daily_transfer_note\"])          # Move $42.27 to Tax Sub-Account today\nprint(vault[\"safe_to_spend_from_period_usd\"]) # 86.82\nprint(vault[\"next_irs_due_date\"])            # 2027-01-15"
    },
    {
      id: "vcp-proof",
      num: "Doc 03",
      track: "CPA & Lender",
      title: "VCP v1 Cryptography & Selective Disclosure",
      readTime: "4 min read",
      sourcePath: "docs/wiki/03-proof-certificates-and-cpa.md",
      summary: "Prove a single KPI like kpi:true_profit = $169.09 to a bank, landlord, or acquirer using an O(log N) RFC-6962 Merkle path while customer PII stays strictly redacted.",
      diagram: "./assets/diagrams/02-vcp-merkle-selective-disclosure.svg",
      diagramCaption: "Selective disclosure Merkle inclusion proof: reveal 1 leaf + 6 sibling hashes, redact 41 other claims and all customer PII.",
      sections: [
        {
          heading: "Four mathematical commitments in every close",
          bullets: [
            "inputs_root — Merkle root over every raw source file's relative path, byte length, and SHA-256 digest",
            "evidence_root — Binary RFC-6962 Merkle root (0x00 leaf / 0x01 node) over all extracted [file:line] claims",
            "close_digest — Canonical RFC-8785 JCS SHA-256 over the deterministic accounting payload",
            "chain_hash — Longitudinal link tying today's close cryptographically to yesterday's close (GENESIS on day 1)"
          ]
        },
        {
          heading: "Works offline even over file://",
          body: "Because browsers disable window.crypto.subtle on file:// origins, Omni-One bundles a zero-dependency pure-JS FIPS 180-4 SHA-256 engine with RFC-8785 float normalization (274.0 → 274) inside web/accountant/app.js, packs/proof_card.py, and web/assets/crypto-vcp.js — verified bit-for-bit against Python in CI."
        }
      ],
      codeTitle: "Issue and independently verify a zero-PII proof certificate",
      codeLang: "bash",
      code: "# Export a standalone JSON + printable HTML certificate for a single KPI\nomni-one prove ./close_today --claim kpi:true_profit --out ./lender_cert\n\n# Independently verify offline (exits 0 only on bit-exact RFC-6962 match)\nomni-one prove --verify ./lender_cert.json\n\n# Or verify the entire close bundle + source folder + longitudinal hash chain\nomni-one verify ./close_today --source ./raw_exports"
    },
    {
      id: "daily-habits",
      num: "Doc 04",
      track: "Shop Owner",
      title: "Drop-Folder Watcher & Persistent Done-List",
      readTime: "2 min read",
      sourcePath: "docs/wiki/04-daily-habits-watch-and-done.md",
      summary: "Eliminate manual commands and stateless nagging: auto-close on new CSV drops and remember completed tasks across consecutive days.",
      sections: [
        {
          heading: "Safe, debounced folder watching",
          body: "packs/watcher.py computes a deterministic SHA-256 state hash of your inbox directory on each polling tick, ignores in-flight browser download extensions (.crdownload, .part, .tmp, .download), debounces multi-file bursts, and rejects dangerous paths (system roots like /etc or /proc, escaping symlinks, and recursive out_dir loops)."
        },
        {
          heading: "Lock-free atomic Done-List",
          body: "packs/action_checklist.py assigns deterministic IDs (chk_<category>_<hash>) to every P0 reply, urgent reorder, and tax transfer, persisting completion state via atomic POSIX rename under data/checklists/<slug>.json. Tomorrow's close preserves what you already checked off without ever colliding with DuckDB locks."
        }
      ],
      codeTitle: "Hands-free daily loop",
      codeLang: "bash",
      code: "# Terminal 1: watch your Downloads/shop_inbox continuously\nomni-one watch ~/shop_inbox --out ~/shop_closes --shop \"Maya's Shop\" --interval 5\n\n# Terminal 2: review & check off today's highest-leverage actions\nomni-one checklist --shop \"Maya's Shop\"\nomni-one done chk_reorder_a1b2c3d4 --shop \"Maya's Shop\" --note \"PO sent to Acme\""
    },
    {
      id: "mcp-copilot",
      num: "Doc 05",
      track: "Developer & AI",
      title: "Modular MCP v4.1 Copilot Guide — 62 Tools · 41 URIs (Claude · Cursor · Windsurf)",
      readTime: "4 min read",
      sourcePath: "docs/wiki/05-mcp-ai-copilot-guide.md · src/omni_one/mcp/",
      summary: "Decomposed monolithic 1,796-LOC mcp_server.py into 6 cohesive modules delivering MCP v4.1: 62 schema-complete tools, 41 resource URIs (39 concrete + 2 URI templates), and 4 grounded Zero-LLM-Arithmetic Prompts over strictly isolated stdio.",
      diagram: "./assets/diagrams/03-mcp-architecture.svg",
      diagramCaption: "Modular MCP v4.1 separation of concerns: AI copilots converse naturally while all arithmetic stays strictly inside deterministic Python.",
      sections: [
        {
          heading: "Modular src/omni_one/mcp/ Architecture (Quad-Facade · ADR-0008..ADR-0022)",
          body: "Omni-One v4.1 (SERVER_INFO.version == '4.1.0') runs 6 cohesive modules — common.py, tools.py, resources.py, prompts.py, protocol.py, and __init__.py — behind a thin backward-compatible src/omni_one/mcp_server.py facade (mapped in root ARCHITECTURE.md alongside cli_commands/, api/routes/, and sdk/ in ADR-0011..ADR-0022). Tool dispatch redirects stdout to stderr so JSON-RPC framing is never corrupted, and prompts enforce verbatim quoting of deterministic outputs."
        },
        {
          heading: "Protocol Negotiation & Live Resources (62 Tools · 41 URIs · 4 Prompts)",
          bullets: [
            "Negotiates both MCP 2024-11-05 (default backward compatibility) and 2025-03-26",
            "62 Tools: adds lease_accounting (FASB ASC 842 / IFRS 16 Lease Accounting: ROU $677,584.19, Liability $673,584.19 [ST $222,291.41 + LT $451,292.78], Footnote $740,289.60 - $66,705.41 == $673,584.19, $709,449.81 balanced GL 0c drift) and valuation (5-Year CAPM/WACC DCF & Comps Valuation: WACC 12.48125%, Blended EV $24,577,437.81, Equity $24,847,437.81 [$1.4604/sh], Rule-of-40 50.0%, 5-Method Football Field) alongside tax_provision, board_pack, treasury_sweep, inventory_costing, debt_covenants, rev_rec, cap_table, intercompany, payroll, shipping_audit, budget_variance, suppliers, ar_aging, promo_audit, statements, rebalance, payouts, chargebacks, subscriptions, nexus, cfo_brief, ad_roas, landed_cost, dead_stock, tax_season, pricing_optimizer, cash_runway, cohort_ltv, fee_audit, portfolio_consolidate, margin_sentinel, notify_payload, audit_packet, fx_normalize, accounting_ledger, and diff_closes",
            "39 Concrete Resources: omni://shop/lease-accounting, omni://shop/valuation, omni://shop/tax-provision, omni://shop/board-pack, omni://shop/treasury-sweep, omni://shop/inventory-costing, omni://shop/debt-covenants, omni://shop/rev-rec, omni://shop/cap-table, omni://shop/intercompany, omni://shop/payroll, omni://shop/shipping-audit, omni://shop/budget-variance, omni://shop/suppliers, omni://shop/ar-aging, omni://shop/promo-audit, omni://shop/statements, omni://shop/rebalance, omni://shop/payouts, omni://shop/chargebacks, omni://shop/subscriptions, omni://shop/nexus, omni://shop/cfo-brief, omni://shop/ad-roas, omni://shop/latest, omni://shop/tax-reserve, omni://shop/ledger, omni://shop/audit-manifest, omni://shop/sentinel, omni://shop/fee-audit, omni://portfolio/consolidated, omni://shop/runway, omni://shop/cohorts, omni://shop/tax-season, omni://shop/pricing, omni://shop/landed-cost, omni://shop/dead-stock, omni://shop/checklist, omni://vcp/spec",
            "2 URI Templates: omni://shop/{shop}/history and omni://shop/{shop}/claim/{claim_id}",
            "4 Grounded Prompts: morning_close_briefing, draft_customer_replies, draft_supplier_po, audit_and_prove_claim"
          ]
        }
      ],
      codeTitle: "Install, inspect, and serve Modular MCP v4.1 (62 Tools · 41 URIs)",
      codeLang: "bash",
      code: "# 1. Safe atomic client configuration (with .bak backup + sys.executable)\nomni-one mcp install --client claude      # or cursor | windsurf | claude-code | print\n\n# 2. Run the live JSON-RPC protocol inspector\nomni-one mcp inspect\n# -> PASS: initialize (4.1.0), tools/list (62), resources/list (39), templates (2), prompts (4)\n\n# 3. Clean removal anytime\nomni-one mcp uninstall --client claude"
    },
    {
      id: "architecture",
      num: "Doc 06",
      track: "Developer & AI",
      title: "4-Layer Architecture, 45 Pure Sidecars, ARCHITECTURE.md & Quad-Facade Parity (ADR-0011..ADR-0022)",
      readTime: "5 min read",
      sourcePath: "ARCHITECTURE.md · docs/wiki/06-architecture-and-sidecars.md · ADR-0008..0022",
      summary: "How 173+ typed Python modules (PEP 561 py.typed) maintain 5,000+ passing offline tests, HISTORIC 5,004+ full-platform algebraic property proofs (3,424 in v3 across 26 engines), root ARCHITECTURE.md & make verify, ALL 7/7 Core Wiki Handbooks, 22 Accepted ADRs (ADR-0022), 44-Engine Benchmarks, 9 Live Zero-CDN Browser Studios (#runway-studio, #poas-studio, #nexus-studio, #vcp-studio, #captable-studio, #debt-studio, #treasury-studio, #board-studio, #valuation-studio) + 2 Executive PWA Studios, Quad-Facade modularization across MCP/CLI/REST/SDK (ADR-0011..ADR-0022), exact Hamilton apportionment (ADR-0010), 0 Ruff · 0 Mypy · 0 DeprecationWarnings, and CI link gating.",
      sections: [
        {
          heading: "The Pure-Sidecar Rule, Root ARCHITECTURE.md & Quad-Facade Modular Architecture (ADR-0002..ADR-0022)",
          body: "Every v2.1–v4.1 capability (45 pure sidecars & orchestrators — adding FASB ASC 842 / IFRS 16 Lease Accounting and 5-Year CAPM/WACC DCF & Comps Valuation Engine alongside ASC 740 Tax Provision, 8-Engine Board Pack Orchestrator, Corporate Treasury FDIC Sweep, ASC 330 Perpetual Inventory Costing, Debt Covenants, ASC 606 Revenue Recognition, Startup Cap Table, Multi-Entity Intercompany Consolidation, Employer Payroll Burden, Parcel Shipping Carrier DIM/GSR Auditor, FP&A Budget-vs-Actuals, Supplier OTIF Scorecard, B2B Wholesale AR Aging & CECL Shield, Promo Margin Auditor, GAAP 3-Statement Package, Multi-Warehouse Inventory Rebalancer, Multi-Processor Payout Reconciler, Visa/Mastercard Chargeback Shield, Subscription MRR Waterfall, 51-Jurisdiction US Nexus Monitor, Autonomous CFO Brief Orchestrator, Ad-Spend POAS Engine, Landed-Cost Tariff Shield, Dead-Stock Liquidation Planner, IRS 1099-K Tax Season Engine, SKU Pricing Optimizer, Cash Runway Planner, Privacy-Safe Cohorts, 8-Channel Fee Auditor, Portfolio Consolidator, Shell Completions, Margin Sentinel, Zero-Network Digests, Self-Verifying Audit Packets, 12-Currency FX, Double-Entry Ledger, Close Diff, Tax Vault, Morning Brief HTML, Proof Cards, Action Checklists, Folder Watcher, and MCP Installer) is documented in our matklad-inspired root ARCHITECTURE.md and runs behind thin backward-compatible facades across ALL FOUR user-facing surfaces: MCP (mcp_server.py -> mcp/), CLI (cli.py -> cli_commands/), REST API (api/ops.py -> api/routes/), and Python SDK (client.py -> sdk/{transport,core_closes,finance_sidecars,ops_sidecars}.py)."
        },
        {
          heading: "HISTORIC 5,004+ Full-Platform Algebraic Property Proofs, 22 ADRs (ADR-0022) & Docs Link Gate",
          bullets: [
            "ADR-0022 codifies exact integer-cent FASB ASC 842 / IFRS 16 Lease Accounting (liability_conservation_verified, rou_conservation_verified, straight_line_verified, maturity_tieout_verified, liability_split_verified, journal_balanced all True, 0c drift; ROU $677,584.19, Liability $673,584.19 [ST $222,291.41 + LT $451,292.78], Footnote $740,289.60 - $66,705.41 == $673,584.19, $709,449.81 GL) and 5-Year CAPM/WACC DCF & Comps Football Field Valuation (ufcf_conservation_verified, dcf_conservation_verified, ev_bridge_verified, sensitivity_monotonicity_verified all True, 0c drift; WACC 12.48125%, Blended EV $24,577,437.81, Equity $24,847,437.81 [$1.4604/sh], Rule-of-40 50.0%)",
            "ADR-0021 codifies exact integer-cent ASC 740 Corporate Income Tax Provision & IRC §41 R&D Credit (M-1 $850k -> $840k, IRC §41 $37,800, Provision $188,267.75 / 22.15% ETR, Q4 Due $40,000, $213,096 GL) and the 8-Engine Boardroom Governance & Merkle-of-Merkles Board Pack Orchestrator (Score 63/100 D, 9 ranked resolutions, depth-3 master root cb9b0106d58c..., 28,093-byte strict-CSP HTML)",
            "ADR-0020..ADR-0015 codify Treasury FDIC Sweep & ASC 330 Costing, Debt Schedule & ASC 606 Deferred Revenue Waterfall, exact rational Startup Cap Table & ASC 830 Intercompany Consolidation, statutory wage-cap Payroll Burden & ROUND_CEILING Shipping DIM/GSR Audits, 3-way FP&A Price/Volume + Supplier Cost-Creep conservation, 5-bucket CECL AR aging, and signed-exact rational Hamilton promo stacking conservation",
            "tests/unit/test_property_invariants.py + _v2.py + _v3.py cross the HISTORIC 5,000+ PROOFS MILESTONE with 5,004+ deterministic randomized algebraic proofs (3,424 in v3 across 26 engines) covering every core & sidecar invariant from VCP Merkle, JCS & Ledger through ASC 740 Tax Provision, 8-Engine Board Pack, ASC 842 Lease Accounting & 5-Year DCF Valuation",
            "Root OSS Governance: ARCHITECTURE.md, modernized CONTRIBUTING.md & SECURITY.md, unified Makefile (make verify), .github/PULL_REQUEST_TEMPLATE.md, ALL 7/7 Core Wiki Handbooks, 9 Live Zero-CDN Studios (#runway-studio, #poas-studio, #nexus-studio, #vcp-studio, #captable-studio, #debt-studio, #treasury-studio, #board-studio, #valuation-studio) + 2 Executive Browser PWA Studios (/close/#cfoStudio & /accountant/#statementsStudio), Zero DeprecationWarnings & scripts/check_docs_links.py (0 broken links)"
          ]
        }
      ],
      codeTitle: "Verify the entire v4.1 architecture, 5,004+ property proofs & docs gates",
      codeLang: "bash",
      code: "make verify                                    # 1-command full OSS gate (ruff + mypy + docs + pytest + 5,004+ proofs + TS SDK)\nnode sdks/ts/tests/run.mjs                     # -> 432/432 @omni-one/sdk-ts v4.1 checks PASS (86/86 contract · REGEN PASS)\npython3 evals/run.py --corpus evals/corpus     # -> 6/6 shops PASS (golden $169.09, 0 warnings)"
    },
    {
      id: "cli-api-sdk",
      num: "Doc 07",
      track: "Developer & AI",
      title: "CLI (42 Tabs), REST OpenAPI & Quad-Facade Python / TypeScript SDK v4.1 Reference",
      readTime: "4 min read",
      sourcePath: "docs/wiki/07-cli-api-sdk-reference.md · docs/API.md · sdks/ts/",
      summary: "One consistent contract across 42 modular CLI commands/tabs (plus bash/zsh/fish completions & JSON diagnostics), Quad-Facade FastAPI close & sidecar routes (including /lease-accounting, /valuation, /tax-provision, /board-pack, /treasury-sweep, /inventory-costing, /debt-covenants, /rev-rec, /cap-table, /intercompany, /payroll, /shipping-audit, /budget-variance, /suppliers, /ar-aging, /promo-audit, /statements, /rebalance, /payouts, /chargebacks, /subscriptions, /nexus, /cfo, /ad-roas, /landed-cost, /dead-stock, /tax-season, /pricing, /runway, /cohorts, /fee-audit, /portfolio, /sentinel, /notify, /audit-packet and /fx), typed Quad-Facade Python SDK (PEP 561 py.typed), and zero-dependency @omni-one/sdk-ts v4.1.0.",
      sections: [
        {
          heading: "Core Endpoints & Full Python / TypeScript SDK Parity (v4.1)",
          bullets: [
            "12 Autonomous Close Routes: /api/v1/{seller,cashflow,returns,forecast,revops,ops,reputation,rollup,pipeline,micro,vision,auto}/close",
            "42 v2.1–v4.1 Pure-Sidecar & Orchestration Routes: POST /api/v1/seller/{lease-accounting,valuation,tax-provision,board-pack,treasury-sweep,inventory-costing,debt-covenants,rev-rec,cap-table,intercompany,payroll,shipping-audit,budget-variance,suppliers,ar-aging,promo-audit,statements,rebalance,payouts,chargebacks,subscriptions,nexus,cfo,ad-roas,landed-cost,dead-stock,tax-season,pricing,runway,cohorts,fee-audit,portfolio,sentinel,notify,audit-packet,fx,ledger,diff,prove,tax-reserve}, GET|POST /api/v1/seller/{digest.html,checklist}",
            "Quad-Facade Python SDK (src/omni_one/client.py -> src/omni_one/sdk/, 0 # type: ignore, 6.0 ms cold import): transparent local vs. HTTP parity incl. .audit_leases(), .run_valuation(), .compute_tax_provision(), .generate_board_pack(), .optimize_treasury_sweep(), .audit_inventory_costing(), .audit_debt_covenants(), .run_rev_rec_waterfall(), .simulate_cap_table(), .consolidate_intercompany(), .audit_payroll_burden(), .audit_shipping_invoices(), .analyze_budget_variance(), .audit_suppliers(), .audit_ar_aging(), .audit_promo_margins(), .build_financial_statements(), .plan_warehouse_rebalance(), .reconcile_payouts(), .audit_chargebacks(), .analyze_subscriptions(), .audit_nexus(), .cfo_brief(), .analyze_ad_roas(), .compute_landed_costs(), .analyze_dead_stock(), .reconcile_tax_season(), .optimize_pricing(), .simulate_cash_runway(), .analyze_cohorts(), .fee_audit(), .consolidate_portfolio(), .margin_sentinel(), .notify_payload(), .audit_packet(), and .fx_normalize()",
            "TypeScript SDK (@omni-one/sdk-ts v4.1.0 in sdks/ts/): zero-dependency Fetch client for Node 18+ & browsers with 432/432 offline checks passing, 86/86 contract checks passing, and REGEN PASS across 49 typed endpoints (adding auditLeases and runValuation)"
          ]
        }
      ],
      codeTitle: "Quad-Facade Python SDK & @omni-one/sdk-ts v4.1 parity",
      codeLang: "python",
      code: "from omni_one.client import OmniOneClient\n\n# In-process offline Quad-Facade Python SDK (client.py -> sdk/, 0 # type: ignore)\nlocal = OmniOneClient.local()\nleases = local.audit_leases(demo=True)\nval = local.run_valuation(demo=True)\nassert leases[\"maturity_tieout_verified\"] and leases[\"liability_split_verified\"] and leases[\"journal_balanced\"]\nassert val[\"ufcf_conservation_verified\"] and val[\"dcf_conservation_verified\"] and val[\"ev_bridge_verified\"]\n\n# TypeScript SDK (@omni-one/sdk-ts v4.1.0) mirrors every method 1-to-1:\n# const leases = await client.auditLeases({ demo: true });\n# const val = await client.runValuation({ demo: true });"
    },
    {
      id: "omnichannel",
      num: "Doc 08",
      track: "Developer & AI",
      title: "10 Marketplace Parsers & Offline Tesseract OCR",
      readTime: "3 min read",
      sourcePath: "docs/DAILY_CLOSE.md",
      summary: "Automatic schema sniffing across 10 commerce platforms plus local receipt/invoice photo OCR with fuzzy header recovery.",
      sections: [
        {
          heading: "Zero-config multi-channel normalization",
          body: "packs/omnichannel.py inspects raw CSV headers and disambiguates overlapping column names (for example, guarding PayPal's single-substring 'gross' headers from false-matching Shopify or Stripe exports). Every currency string, BOM marker, locale decimal, and missing fee column is normalized deterministically."
        },
        {
          heading: "Supported Native Channels",
          bullets: [
            "Storefronts & Marketplaces: Shopify, Etsy, Amazon Seller Central, TikTok Shop, WooCommerce, eBay",
            "Payment & POS Rails: Stripe, Square POS, PayPal",
            "Unstructured Evidence: Instagram/WhatsApp DM exports + JPEG/PNG supplier invoices via free local Tesseract OCR"
          ]
        }
      ],
      codeTitle: "Auto-sniff a mixed folder with zero flags",
      codeLang: "bash",
      code: "# Automatically sniffs every CSV, DM log, and invoice photo and selects the right closes\nomni-one auto --folder ./messy_exports --out ./auto_today\n# Emits AUTO.txt explaining exactly which parsers and close engines ran and why"
    },
    {
      id: "ledger-diff",
      num: "Doc 09",
      track: "CPA & Lender",
      title: "Double-Entry Accounting Ledger (QuickBooks / Xero / Beancount) & Close Diff",
      readTime: "4 min read",
      sourcePath: "src/omni_one/packs/accounting_ledger.py · close_diff.py",
      summary: "Translate any sealed Daily Close into a penny-exact Decimal double-entry journal for QuickBooks Online, Xero, or Beancount — and run git-style Profit Variance Bridges across consecutive closes with VCP chain auditing.",
      sections: [
        {
          heading: "Balanced Double-Entry General Ledger (Decimal Integer-Cent Exactness)",
          body: "Implemented as a pure deterministic sidecar in src/omni_one/packs/accounting_ledger.py using exact decimal.Decimal integer-cent math (ROUND_HALF_UP), guaranteeing total_debits_cents == total_credits_cents mathematically on every input ($380.47 debits = $380.47 credits across 8 postings on the golden demo with Tax Reserve Vault). Uses a standardized 9-account Chart of Accounts (1010..5200), cites [close:kpis] and [tax_reserve:income_tax_reserve], anchors every transaction to VCP evidence_root and close_digest, and exports native QuickBooks Online CSV (qbo), Xero Manual Journal CSV (xero), and plain-text Beancount."
        },
        {
          heading: "Cryptographic Close Diff — git diff for Financial Closes",
          bullets: [
            "Exact Decimal Profit Variance Bridge (bridge_residual_usd <= $0.01): decomposes day-over-day true profit (+$84.66, -172 bps on demo pair) into GMV (+$149.00), fees (-$7.44), outbound shipping (-$15.00), and COGS (-$41.90)",
            "Per-SKU Profit & Margin Movers: ranks top_gainers (+Ceramic Mug +$64.21, +Tote Bag Handmade +$36.08) and top_decliners (-Knitted Scarf -$15.63) alongside added and removed SKUs",
            "Operations & Reorders: tracks newly urgent reorders (Ceramic Mug), resolved reorders (Tote Bag Handmade), reply queue deltas (-1), and money leak deltas (+1)",
            "VCP Cryptographic Chain Audit: verifies proof_a.chain_hash against proof_b.chain_prev to classify CHAIN_INTACT, CHAIN_BROKEN, or UNLINKED across CLI (omni-one diff), REST (POST /api/v1/seller/diff), and MCP (diff_closes)"
          ]
        }
      ],
      codeTitle: "Export balanced CPA journals & diff consecutive closes",
      codeLang: "bash",
      code: "# Export penny-exact balanced double-entry journal (qbo | xero | beancount | json | all)\nomni-one ledger --demo --format beancount\n# -> JE-20261207-21fba89c · Balanced: TRUE · Debits $380.47 == Credits $380.47\n\n# Diff two closes: Profit Variance Bridge + SKU movers + VCP CHAIN_INTACT audit\nomni-one diff --demo\n# -> 2026-10-10 -> 2026-10-11: Profit +$84.66 (-172 bps) · GMV +$149.00 · CHAIN_INTACT"
    },
    {
      id: "benchmarks-adrs",
      num: "Doc 10",
      track: "Developer & AI",
      title: "Reproducible 44-Engine Benchmarks, 22 Accepted ADRs (ADR-0022) & 5,004+ Proofs Milestone",
      readTime: "5 min read",
      sourcePath: "ARCHITECTURE.md · docs/BENCHMARKS.md · docs/adr/README.md",
      summary: "Verified offline wall-clock telemetry across all 44 deterministic engine workloads captured on a 2-vCPU reference VM (Linux 6.18.65, Intel Xeon @ 2.30GHz, CPython 3.12.16, SELLER_LLM=mock, $0.0 spend), HISTORIC 5,004+ algebraic property proofs (3,424 in v3 across 26 engines), root ARCHITECTURE.md codebase map + make verify OSS governance, and 22 Accepted ADRs (ADR-0001..ADR-0022) governing determinism, sidecar stability, VCP parity, lock-free concurrency, audit packets, Margin Sentinel, Portfolio Merkle Consolidation, Quad-Facade Modular Architecture, Exact Hamilton Apportionment, Recurring Revenue & Nexus, Payouts & Chargebacks, GAAP 3-Statements & Multi-Warehouse Rebalancing (ADR-0014), B2B Wholesale AR Aging & Promo Margin Auditor (ADR-0015), FP&A Budget-vs-Actuals & Supplier OTIF Scorecard (ADR-0016), Employer Payroll Burden & Parcel Shipping DIM/GSR Auditor (ADR-0017), Startup Cap Table & Intercompany Consolidation (ADR-0018), Debt Schedule & ASC 606 Deferred Revenue (ADR-0019), Corporate Treasury FDIC Sweep & ASC 330 Costing (ADR-0020), ASC 740 Corporate Tax Provision & 8-Engine Merkle-of-Merkles Board Pack (ADR-0021), and FASB ASC 842 / IFRS 16 Lease Accounting & 5-Year CAPM/WACC DCF Valuation (ADR-0022).",
      sections: [
        {
          heading: "Measured Reference VM Benchmarks (benchmarks/bench_suite.py · 44 deterministic workloads)",
          bullets: [
            "cold_import_ms: 16.19 ms median (6.0 ms Quad-Facade SDK · 6.6 ms modular CLI facade · 61.8 imports/sec) — isolated subprocess import omni_one via PEP 562 lazy exports",
            "omnichannel_ingest_rows_per_sec: 9,312 rows/sec (161.1 ms median) — 1,500 mixed Shopify + Etsy + Stripe CSV rows",
            "daily_close_with_vcp_ms: 205.9 ms median (4.9 closes/sec) — seed-42 briefing, scenarios, SKU P&L, playbooks & VCP sealing",
            "vcp_merkle_tree_500_claims_ms: 9.59 ms median (104.3 trees/sec) — 500 JCS leaf hashes + 9-level RFC-6962 SHA-256 tree",
            "vcp_selective_disclosure_verify_per_sec: 916.7 roundtrips/sec (1.09 ms median) — prove_claim + verify_merkle_proof on depth-9 tree",
            "morning_brief_html_ms: 0.636 ms median (1,574 renders/sec) — single-file 26,885-byte strict-CSP zero-CDN HTML with 3 inline SVGs",
            "payout_reconciler: 1.13 ms median (886.8 reconciliations/sec) & chargeback_shield: 1.95 ms median (512.5 audits/sec)",
            "financial_statements: 1.65 ms median (606.6 packages/sec) & warehouse_rebalancer: 1.92 ms median (521.0 plans/sec)",
            "tax_provision & board_pack joined in v4.1 by lease_accounting & valuation_engine — scaling the offline benchmark suite to 44 deterministic workloads"
          ]
        },
        {
          heading: "22 Accepted ADRs (docs/adr/ · ADR-0001..ADR-0022), HISTORIC 5,004+ Proofs & Root ARCHITECTURE.md",
          bullets: [
            "Root OSS Governance: matklad-inspired ARCHITECTURE.md codebase map, modernized CONTRIBUTING.md & SECURITY.md, unified Makefile (make verify 1-command gate), and .github/PULL_REQUEST_TEMPLATE.md",
            "ADR-0001 — Zero-LLM Arithmetic & $0.0 Default Budget Gate (docs/adr/0001-zero-llm-arithmetic.md)",
            "ADR-0002 — Pure-Sidecar Isolation & Golden Contract Stability (docs/adr/0002-pure-sidecar-contract-stability.md)",
            "ADR-0003 — VCP v1: RFC-6962 Merkle Trees, RFC-8785 JCS & Pure-JS FIPS 180-4 Parity (docs/adr/0003-vcp-v1-rfc6962-rfc8785-parity.md)",
            "ADR-0004 — Lock-Free Atomic Snapshots & DuckDB Contention Isolation (docs/adr/0004-lock-free-atomic-snapshots.md)",
            "ADR-0005 — Self-Verifying Audit Packets & Zero-Dependency Standalone verify.py (docs/adr/0005-self-verifying-audit-packets.md)",
            "ADR-0006 — Robust MAD / IQR / OLS Margin Sentinel Over VCP Hash-Chained Closes (docs/adr/0006-robust-mad-iqr-margin-sentinel.md)",
            "ADR-0007 — Hierarchical RFC-6962 Portfolio Merkle Consolidation, Minor-Unit FX Aggregation & Intercompany Elimination (docs/adr/0007-portfolio-merkle-consolidation.md)",
            "ADR-0008 — Modular Facade + Domain-Package Pattern for CLI & MCP Entrypoints (docs/adr/0008-modular-cli-and-mcp-facades.md)",
            "ADR-0009 — Triple-Facade Modular Architecture — REST API Route Decomposition (docs/adr/0009-triple-facade-api-modularization.md)",
            "ADR-0010 — Exact Hamilton Largest-Remainder Apportionment & Zero-Penny-Drift Guarantees (docs/adr/0010-exact-apportionment-and-zero-penny-drift.md)",
            "ADR-0011 — Quad-Facade Python SDK Architecture & Autonomous CFO Brief Orchestration (docs/adr/0011-quad-facade-sdk-and-cfo-orchestration.md)",
            "ADR-0012 — Deterministic Recurring Revenue (MRR Waterfall / Dunning) & 51-Jurisdiction US Economic Nexus Architecture (docs/adr/0012-recurring-revenue-and-economic-nexus.md)",
            "ADR-0013 — Multi-Processor Payout & Bank Settlement Reconciliation + Visa VAMP / Mastercard ECP Chargeback Shield Architecture (docs/adr/0013-payout-reconciliation-and-chargeback-shield.md)",
            "ADR-0014 — Exact-Cent GAAP 3-Statement Tie-Out & Multi-Warehouse Inventory Rebalancing Architecture (docs/adr/0014-gaap-three-statement-tie-out-and-warehouse-rebalancing.md)",
            "ADR-0015 — B2B Wholesale AR Aging (ASC 326 CECL) & Promo Discount-Stacking Margin Auditor Architecture (docs/adr/0015-b2b-ar-aging-and-promo-margin-auditor.md)",
            "ADR-0016 — FP&A Budget-vs-Actuals, Price/Volume Decomposition & Supplier OTIF Scorecard Architecture (docs/adr/0016-fpa-budget-variance-and-supplier-scorecard.md)",
            "ADR-0017 — Employer Payroll Burden (Wage-Cap & Marginal Commissions) & Parcel Shipping Carrier DIM-Weight / GSR Auditor Architecture (docs/adr/0017-payroll-burden-and-shipping-dim-auditor.md)",
            "ADR-0018 — Startup Cap Table (Exact Rational SAFE/Note/Pool-Shuffle & Exit Waterfall) & Multi-Entity Intercompany Consolidation (ASC 830 FX CTA & Eliminations) (docs/adr/0018-cap-table-and-intercompany-consolidation.md)",
            "ADR-0019 — Debt Schedule, Bank Covenants & SOFR Rate-Shock Stress + ASC 606 Revenue Recognition & Deferred Revenue Waterfall (docs/adr/0019-debt-covenants-and-asc606-rev-rec.md)",
            "ADR-0020 — Corporate Treasury FDIC Sweep & US T-Bill Yield Ladder + ASC 330 Perpetual Inventory Costing (FIFO/LIFO/WAVG) & LCNRV Audit (docs/adr/0020-treasury-sweep-and-inventory-costing.md)",
            "ADR-0021 — ASC 740 Corporate Income Tax Provision (M-1 / IRC §41 R&D Credit) & 8-Engine Boardroom Governance Merkle-of-Merkles Orchestrator (docs/adr/0021-v40-tax-provision-and-board-pack-orchestrator.md)",
            "ADR-0022 — FASB ASC 842 / IFRS 16 Lease Accounting (ROU / Footnote Maturity) & 5-Year CAPM/WACC DCF Valuation + Comps Football Field (docs/adr/0022-asc842-lease-accounting-and-dcf-valuation.md)",
            "Static Gates: make verify · 0 ruff · 0 mypy --check-untyped-defs · 0 DeprecationWarnings · PEP 561 py.typed · HISTORIC 5,004+ full-platform property proofs (3,424 in v3 across 26 engines) · make check-docs (0 broken links)"
          ]
        }
      ],
      codeTitle: "Reproduce 44-engine benchmarks, make verify & 5,004+ property proofs locally",
      codeLang: "bash",
      code: "# Run full 44-engine offline benchmark suite or fast CI smoke\nPYTHONPATH=src python3 benchmarks/bench_suite.py\nPYTHONPATH=src python3 benchmarks/bench_suite.py --quick\n\n# Run 1-command full OSS verification gate + HISTORIC 5,004+ property proofs\nmake verify\nPYTHONPATH=src python3 -m pytest tests/unit/test_benchmarks_smoke.py tests/unit/test_property_invariants.py tests/unit/test_property_invariants_v2.py tests/unit/test_property_invariants_v3.py -q"
    },
    {
      id: "audit-packet-fx",
      num: "Doc 11",
      track: "CPA & Global",
      title: "11 · Audit Packets & Multi-Currency FX",
      readTime: "4 min read",
      sourcePath: "src/omni_one/packs/audit_packet.py · fx_normalize.py · ADR-0005",
      summary: "Hand any CPA, SBA loan underwriter, or auditor a bit-for-bit reproducible 13-file Audit Packet .zip they can verify with stock python3 verify.py or 100% offline in the Accountant Verifier PWA — plus normalize cross-border closes across 12 global currencies with exact Decimal math.",
      sections: [
        {
          heading: "Self-Verifying 13-File Audit Packets & Offline Browser Folder Verifier (ADR-0005)",
          body: "Implemented as a pure sidecar in src/omni_one/packs/audit_packet.py (PACKET_VERSION = 'omni-audit-packet-1.0'), every Audit Packet bundles manifest.json (with RFC-6962 packet_merkle_root), close.json, close.csv, proof.json, disclosure_proof.json, certificate.html, morning_brief.html, ledger/{journal.json,qbo_journal.csv,xero_journal.csv,close.beancount}, VERIFY_README.txt, and an embedded stdlib-only verify.py. In web/accountant/, CPAs can also verify unzipped Audit Packet folders 100% offline in any browser (including file:// with WiFi off) with bit-for-bit Python ↔ JS parity over RFC-6962 packet_merkle_root, per-file SHA-256 checksums, VCP close_digest, and double-entry balance."
        },
        {
          heading: "Deterministic 12-Currency FX Normalization & Sensitivity Matrix",
          bullets: [
            "12 Global Currencies: USD, EUR, GBP, CAD, AUD, JPY (0 decimals), CNY, CHF, MXN, SEK, NZD, SGD via exact decimal.Decimal cross-rates",
            "Mixed Cross-Border Components: model EUR sales/fees, GBP outbound shipping, and CNY supplier COGS converted cleanly into any reporting base currency",
            "Exact Minor-Unit P&L Identity: true_profit == gmv - fees - shipping - cogs holds mathematically with zero penny/yen drift and [fx:FROM->TO@RATE] citations",
            "5-Point FX Stress Test: deterministic uniform non-base currency shocks (-5%, -2%, 0%, +2%, +5%) plus offline JSON/CSV rate overrides (--rates-file)",
            "Full Surface Parity: CLI (omni-one audit-packet / omni-one fx), REST (POST /api/v1/seller/audit-packet / POST /api/v1/seller/fx), MCP (audit_packet + fx_normalize + omni://shop/audit-manifest), and 1-click Close PWA .zip downloads"
          ]
        }
      ],
      codeTitle: "Build & verify a 13-file Audit Packet + run cross-border FX normalization",
      codeLang: "bash",
      code: "# 1. Build reproducible 13-file Audit Packet + .zip & verify with ZERO Omni-One install\nomni-one audit-packet --demo --out ./audit_packet --zip ./audit_packet.zip\npython3 ./audit_packet/verify.py   # -> 5/5 layers VERIFIED (or drop folder in web/accountant/)\n\n# 2. Cross-border FX normalization (EUR sales/fees, GBP shipping, CNY COGS -> EUR)\nomni-one fx --demo --base EUR --components gmv=EUR,fees=EUR,shipping=GBP,cogs=CNY\n# -> True Profit €221.03 (80.67%) · Identity: VERIFIED · 5-point sensitivity (-5%..+5%)"
    },
    {
      id: "sentinel-notify",
      num: "Doc 12",
      track: "Ops & Early-Warning",
      title: "12 · Margin Sentinel & Zero-Network Digests",
      readTime: "4 min read",
      sourcePath: "src/omni_one/packs/margin_sentinel.py · notify_formats.py · ADR-0006",
      summary: "Catch silent margin erosion across VCP hash-chained closes using outlier-proof Median+MAD Modified Z-Scores, Tukey IQR fences, and closed-form OLS slopes — then format zero-network Slack, Discord, Microsoft Teams, and Email digests with verbatim [file:line] citations and VCP proof footers.",
      sections: [
        {
          heading: "Margin Sentinel Longitudinal Drift & Early-Warning Engine (ADR-0006)",
          body: "Classical Gaussian mean/stddev detectors have a 0% breakdown point — a single 6x Black Friday spike blinds them for a month. Implemented in src/omni_one/packs/margin_sentinel.py (schema_version: 'sentinel-1.0'), Margin Sentinel combines Iglewicz-Hoaglin Median+MAD Modified Z-Score (0.6745 * (x - median) / MAD, 50% breakdown point with MeanAD zero-MAD fallback), non-parametric Tukey IQR fences (1.5x / 3.0x), and closed-form OLS linear trend slopes across CloseMemory's VCP hash chain. Six dollar-quantified detectors (margin_erosion, fee_rate_creep, shipping_ratio_spike, cogs_drift, gmv_velocity_drop, risk_exposure_surge) compute non-overlapping 30-day profit drag ($1,050.33/30d on the 14-close demo) alongside full VCP chain integrity auditing."
        },
        {
          heading: "Zero-Network Notification & Digest Formatters (Slack · Discord · MS Teams · Email)",
          bullets: [
            "Slack Block Kit (channel: 'slack'): deterministic blocks (<=50 blocks, header <=150 chars), Slack mrkdwn &<> escaping, KPI fields, urgent actions, and VCP close_digest/evidence_root context footer",
            "Discord Embeds (channel: 'discord'): health-colored embed (#059669 healthy / #D97706 watch / #DC2626 critical) within Discord's 6,000-char limit",
            "Microsoft Teams Adaptive Cards v1.4 (channel: 'teams'): schema-valid application/vnd.microsoft.card.adaptive payload with TextBlock header, FactSet KPIs, and verbatim [file:line] citations",
            "Email Digests (channel: 'email'): inline-CSS HTML (zero <script> or external URLs, 100% html.escape(..., quote=True) XSS safety, CR/LF-stripped headers) paired with clean plain-text body",
            "Full Surface Parity: CLI (omni-one sentinel / omni-one notify), REST (POST /api/v1/seller/sentinel & /notify), MCP (margin_sentinel, notify_payload & omni://shop/sentinel), Python OmniOneClient, and @omni-one/sdk-ts v2.8.0"
          ]
        }
      ],
      codeTitle: "Run Margin Sentinel & emit escaped Slack / Discord / Teams / Email digests",
      codeLang: "bash",
      code: "# 1. Longitudinal MAD/IQR/OLS drift detection + VCP chain integrity audit\nomni-one sentinel --demo\n# -> CRITICAL (100/100 · 3 alerts) · Est. $1,050.33/30d drag · VCP CHAIN INTACT (13 links)\n\n# 2. Zero-network Slack Block Kit / Discord / MS Teams v1.4 / Email payload builders\nomni-one notify --demo --channel slack\nomni-one notify --demo --channel teams --out ./teams_card.json"
    },
    {
      id: "fee-portfolio-dx",
      num: "Doc 13",
      track: "Global & DX",
      title: "13 · Fee Schedule Auditor, Portfolio Consolidation & Shell Completions",
      readTime: "5 min read",
      sourcePath: "packs/fee_auditor.py · portfolio_consolidator.py · shell_completion.py · ADR-0007",
      summary: "Recover silent marketplace overcharges across 8 channels with copy-paste dispute tickets, consolidate multi-shop cross-border portfolios under a hierarchical RFC-6962 Merkle root with symmetric intercompany eliminations, and wire zero-dependency bash/zsh/fish shell completions.",
      sections: [
        {
          heading: "8-Channel Marketplace & Payment Fee Schedule Auditor (fee-audit-1.0)",
          body: "Implemented as an exact-Decimal pure sidecar in src/omni_one/packs/fee_auditor.py, Omni-One audits orders and payment settlements against published fee schedules for 8 channels (shopify, etsy, amazon, stripe, paypal, square, tiktok, ebay) plus custom overrides. Every variance is calculated in exact integer cents (ROUND_HALF_UP), classified by root cause (etsy_offsite_ads_surcharge, cross_border_or_fx_surcharge, category_or_weight_tier_misclassification), annualized ($29.40/day · $882.00/30d · $10,731.00/yr on demo), and formatted into copy-paste Platform Fee Dispute Tickets preserving verbatim [file:line] citations."
        },
        {
          heading: "Multi-Shop Cross-Border Portfolio Consolidator & CLI DX (ADR-0007)",
          bullets: [
            "Cross-Currency Minor-Unit Aggregation (portfolio-1.0): consolidates N shops across all 12 ISO currencies (USD + EUR + GBP -> USD/EUR/JPY) with provably zero rounding residual (true_profit_minor == gmv_minor - fees_minor - shipping_minor - cogs_minor)",
            "Symmetric Intercompany Eliminations: deducts internal transfers equally from GMV and COGS (net_profit_impact_minor == 0) while restoring true external revenue margins",
            "Hierarchical RFC-6962 Portfolio Merkle Root: seals sorted child VCP commitments into portfolio_merkle_root with per-shop O(log K) inclusion proofs, 10-check verify_portfolio_rollup(), capital-allocation rankings (SCALE_WINNER / CORE_PERFORMER / MARGIN_WATCH / CAPITAL_PROTECT), and a balanced Consolidated Double-Entry GL (QBO/Xero/Beancount)",
            "CLI Developer Ergonomics: zero-dependency dynamic completions (omni-one completion bash|zsh|fish) plus machine-readable omni-one version --json and omni-one doctor --json",
            "Full Surface Parity: CLI (fee-audit / portfolio / completion), REST (POST /api/v1/seller/fee-audit & /portfolio), MCP v2.8 (fee_audit, portfolio_consolidate, omni://shop/fee-audit, omni://portfolio/consolidated), Python SDK & @omni-one/sdk-ts v2.8.0 (143/143 offline checks)"
          ]
        }
      ],
      codeTitle: "Audit 8-channel fees, consolidate multi-shop portfolios & enable completions",
      codeLang: "bash",
      code: "# 1. Audit marketplace & processor fees + print copy-paste dispute tickets\nomni-one fee-audit --demo --tickets\n# -> OVERCHARGED (4/10 orders) · $29.40/day · $882.00/30d · $10,731.00/yr · 2 tickets\n\n# 2. Multi-shop cross-border consolidation (USD+EUR+GBP -> USD) + Merkle verify\nomni-one portfolio --demo --base USD --verify\n# -> GMV $47,615.33 · True Profit $14,215.32 (29.85%) · VERIFIED (10/10 checks)\n\n# 3. Dynamic zero-dependency shell completions & JSON diagnostics\neval \"$(omni-one completion zsh)\" && omni-one version --json && omni-one doctor --json"
    },
    {
      id: "runway-cohorts-cli",
      num: "Doc 14",
      track: "Treasury & Retention",
      title: "14 · Cash Runway, Privacy-Safe Cohorts & Modular CLI",
      readTime: "5 min read",
      sourcePath: "packs/cash_runway.py · cohort_ltv.py · cli_commands/ · ADR-0008",
      summary: "Model exact integer-cent 30/60/90-day working-capital cash trajectories and 4-term supplier negotiation lift, run zero-PII SHA-256 customer cohort retention & RFM/LTV win-back queues, and build on Omni-One's 149-LOC modular CLI facade (ADR-0008).",
      sections: [
        {
          heading: "Working-Capital Cash Runway & Supplier Terms Planner (runway-1.0)",
          body: "Implemented as an exact-Decimal pure sidecar in src/omni_one/packs/cash_runway.py, Omni-One projects daily cash balances over 1..365 days with exact per-day conservation (conservation_verified: True). It models 8-channel marketplace payout lags (PayPal/Square 1d, Shopify/Stripe 2d, Etsy/eBay 3d, TikTok 7d, Amazon 14d), recurring fixed bills, and quarterly tax vault remittances — computing exact trough balance & date, max_safe_owner_draw_today_usd, ranked [runway:day_N] alerts, and 4-term supplier negotiation lift (NET0 -$173.40 SQUEEZE_RISK -> SPLIT_50_50 +$293.80 [+$467.20 lift] -> NET15/NET30 +$761.00 COMFORTABLE [+$934.40 lift] on demo)."
        },
        {
          heading: "Privacy-Safe Customer Cohorts & RFM/LTV (cohort-ltv-1.0) + Modular CLI Facade (ADR-0008)",
          bullets: [
            "Zero-PII Pseudonymization (pii_redacted: True): every raw buyer identifier is immediately hashed via SHA-256 (cust_<12-hex>) while preserving verbatim [file:line] order citations ([shopify_orders.csv:19], [etsy_orders.csv:14])",
            "Monthly Retention Cohorts, LTV:CAC & 6 RFM Segments: demo spans 75 orders across 36 pseudonymized buyers ($5,036.00 GMV, 58.33% repeat rate, 4.48x gross-profit LTV:CAC at $18.00 CAC, 0.47 orders payback) partitioned cleanly across CHAMPIONS, LOYAL, AT_RISK_WHALE, NEW_PROMISING, ONE_TIME_BUYER, and HIBERNATING with 11 win-back targets ($787.00 est. recovery)",
            "Modular CLI Facade (ADR-0008): decomposed 2,056-LOC cli.py into 149-LOC backward-compatible facade + 5 cohesive domain modules under src/omni_one/cli_commands/ (common.py, core_ops.py, sidecars.py, mcp_cli.py, closes.py) — 6.6 ms cold import, 0 warnings, lossless Typer completion introspection",
            "Full Surface Parity: CLI (omni-one runway / cohorts), REST (POST /api/v1/seller/runway & /cohorts), MCP v2.8 (cash_runway, cohort_ltv, omni://shop/runway, omni://shop/cohorts), Python SDK & @omni-one/sdk-ts v2.8.0"
          ]
        }
      ],
      codeTitle: "Run Working-Capital Runway & Privacy-Safe Cohorts from CLI",
      codeLang: "bash",
      code: "# 1. Working-Capital Cash Runway & 4-term supplier negotiation lift (exact Decimal cents)\nomni-one runway --demo\n# -> SQUEEZE_RISK -$173.40 (NET0 D3) | SPLIT_50_50 +$293.80 (+$467.20) | NET15/30 +$761.00 (+$934.40)\n\n# 2. Zero-PII SHA-256 Customer Cohorts, 6 RFM Segments & Cited Win-Back Queue\nomni-one cohorts --demo\n# -> PII REDACTED · 75 orders · 36 customers · 58.33% repeat · 4.48x LTV:CAC · $787.00 win-back"
    },
    {
      id: "tax-pricing-triple-facade",
      num: "Doc 15",
      track: "Tax, Pricing & Core",
      title: "15 · IRS 1099-K Tax Season, Pricing Optimizer & Triple-Facade Architecture",
      readTime: "5 min read",
      sourcePath: "packs/tax_season.py · pricing_optimizer.py · api/routes/ · ADR-0009",
      summary: "Reconcile IRS Form 1099-K Box 1a gross volume directly to Schedule C Line 31 & 4-quarter Form 1040-ES vouchers with 0¢ drift, optimize SKU charm prices & shipping-amortized 2/3-pack bundles via exact Decimal Lerner math, and complete Omni-One's Triple-Facade Modular Architecture (ADR-0009).",
      sections: [
        {
          heading: "IRS Form 1099-K ↔ Schedule C Reconciliation & Quarterly 1040-ES Engine (tax-season-1.0)",
          body: "Implemented as an exact-Decimal pure sidecar in src/omni_one/packs/tax_season.py, Omni-One bridges marketplace Form 1099-K Box 1a gross volume ($104,832.97 on the 12-close TY 2026 demo) directly to IRS Schedule C (Form 1040) Lines 1–31 ($42,886.00 net profit) with exact algebraic verification (reconciliation_verified: True, residual_cents == 0). It classifies CP2000 audit variance (MATCHED, OVERREPORTED_1099K_REVIEW, UNDERREPORTED_1099K), calculates Schedule SE (15.3% on 92.35%) + federal/state tax ($16,820.77 vs $41,117.66 naive gross — saving $24,296.89), allocates penny-exact 4-quarter Form 1040-ES vouchers (Q1 $4,205.20, Q2–Q4 $4,205.19), quantifies the Tax Reserve Vault funding gap ($5,382.65 at 68.0% coverage), anchors every close to VCP digests, and exports CPA-ready CSV via schedule_c_to_csv()."
        },
        {
          heading: "Unit-Economics SKU Pricing & Bundle Optimizer (pricing-1.0) + Triple-Facade REST API (ADR-0009)",
          bullets: [
            "Break-Even, Target Floors & Lerner Charm Prices: exact Decimal break_even_price_usd, min_floor_price_usd (25%), and target_margin_price_usd (55%), solving constant-elasticity (e = -1.35) Lerner profit-maximizing charm prices (.99/.95/.00) within guardrails (-15%..+20%) — delivering +$21.30/30d (+$259.15/yr) across 4 SKUs on the golden demo close (3 RAISE_PRICE, 1 HOLD_OPTIMAL, 0 FIX_UNDERWATER)",
            "Shipping-Amortized 2-Pack & 3-Pack Bundles: models 2-pack (-8%) and 3-pack (-12%) single-parcel bundles saving outbound shipping labels + $0.30 fixed transaction fees per shipment (e.g. Knitted Scarf 3-pack @ $142.56 saves $9.60 ship+fee, 61.3% margin, +$55.42 profit lift vs 1x order)",
            "Triple-Facade Modular Architecture (ADR-0009): decomposed monolithic 1,678-LOC src/omni_one/api/ops.py into a 65-LOC backward-compatible facade (-96.1%) over src/omni_one/api/routes/{meta,seller_sidecars,domain_closes}.py — completing facade parity with mcp_server.py -> mcp/ and cli.py -> cli_commands/ with bit-for-bit OpenAPI and singleton COUNTERS (len == 20) parity",
            "Full Surface Parity: CLI (omni-one tax-season / pricing), REST (POST /api/v1/seller/tax-season & /pricing), MCP v2.8 (tax_season, pricing_optimizer, omni://shop/tax-season, omni://shop/pricing), Python SDK & @omni-one/sdk-ts v2.8.0"
          ]
        }
      ],
      codeTitle: "Reconcile IRS 1099-K Schedule C & optimize SKU pricing / bundles",
      codeLang: "bash",
      code: "# 1. IRS Form 1099-K <-> Schedule C Reconciliation, CP2000 Audit & 4x Form 1040-ES\nomni-one tax-season --demo\n# -> 1099-K $104,832.97 -> Schedule C Line 31 $42,886.00 · Saves $24,296.89 · MATCHED (0c drift)\n\n# 2. Unit-Economics SKU Pricing & Shipping-Amortized 2/3-Pack Bundles\nomni-one pricing --demo\n# -> 4 SKUs (3 RAISE_PRICE, 1 HOLD_OPTIMAL) · +$21.30/30d (+$259.15/yr) · Top 3-pk +$55.42 lift"
    },
    {
      id: "landed-cost-dead-stock",
      num: "Doc 16",
      track: "Supply Chain & Cash",
      title: "16 · Landed-Cost Tariff Shield, Dead-Stock Liquidation & Exact Apportionment",
      readTime: "5 min read",
      sourcePath: "packs/landed_cost.py · dead_stock.py · ADR-0010",
      summary: "Eliminate hidden import margin illusions with exact Hamilton Largest-Remainder landed-cost apportionment & +10%/+25%/+50% tariff stress tests, unlock trapped cash from aging inventory via 5-tier cash-positive markdown ladders, and verify every invariant across 1,560+ full-platform algebraic property proofs.",
      sections: [
        {
          heading: "Landed-Cost Allocation & Customs/Tariff Margin Shield (landed-cost-1.0 · ADR-0010)",
          body: "Implemented as a pure deterministic sidecar in src/omni_one/packs/landed_cost.py, Omni-One apportions freight ($420), marine insurance ($65), customs brokerage ($145), packaging ($110), and 3PL receiving ($90) across multi-SKU import shipments using exact rational Hamilton Largest-Remainder integer-cent math (apportion_cents -> apportionment_verified: True, apportionment_residual_cents == 0) across 4 allocation bases (value, weight, units, volume) and 8 HTS tariff categories (textiles 12.0%, ceramics 8.5%, leather_bags 16.0%, electronics 3.5%, prints_paper 0.0%, jewelry 5.5%, cosmetics 4.0%, general 6.5%). On demo shipment SHIP-DEMO-042 (280 units), $1,375.00 factory + $830.00 shared + $139.25 duty = $2,344.25 landed (+70.49% hidden markup), exposing a 1,413 bps naive-vs-true margin illusion (71.46% -> 57.33%), stress-testing +10%/+25%/+50% tariff shocks (duty $826.75, margin 47.31%, -1002 bps at +50%) with exact margin-defending retail prices, and emitting a ready-to-import CloseMemory cost_catalog_patch with [landed:SHIP-DEMO-042:<SKU>] citations."
        },
        {
          heading: "Dead-Stock, Carrying-Cost & Liquidation Markdown Planner (dead-stock-1.0) + 1,560+ Property Proofs",
          bullets: [
            "Exact Capital Conservation (capital_conservation_verified: True): audits every SKU across 5 deterministic classifications (FAST_MOVER, HEALTHY, OVERSTOCK, SLOW_MOVER, DEAD_STOCK) with exact Days of Supply (DOS), GMROI, and monthly carrying bleed — on demo: $7,204.00 trapped ($5,660.00 dead+slow across 2 dead + 1 slow, $1,050.00 overstock), bleeding $144.08/mo ($1,728.96/yr)",
            "5-Tier Cash-Positive Liquidation Markdown Ladder (0%/15%/25%/40%/60%): enforces exact ROUND_CEILING min_cash_positive_clearance_price_usd ($4.92 at 8.5% fee + $4.50 ship) so clearance never burns net cash — demo liquidation plan frees $9,725.97 cash + $699.60 carrying cost avoided ($10,425.57 net recovery) with verbatim [inventory.csv:line] citations",
            "1,560+ Full-Platform Algebraic Property Proofs & ADR-0010: tests/unit/test_property_invariants.py + test_property_invariants_v2.py verify invariants across VCP Merkle, JCS, Ledger, Diff, FX, Fee Auditor, Portfolio, Cash Runway, Cohort Zero-PII, Tax Season, Pricing, Landed-Cost Apportionment & Dead-Stock Conservation",
            "Full v2.8 Surface Parity: CLI (omni-one landed-cost / dead-stock), REST (POST /api/v1/seller/landed-cost & /dead-stock), MCP v2.8 (38 tools · 17 URIs incl. landed_cost, dead_stock, omni://shop/landed-cost, omni://shop/dead-stock), Python SDK & @omni-one/sdk-ts v2.8.0 (143/143 offline checks across 25 typed endpoints) + 20-engine benchmarks"
          ]
        }
      ],
      codeTitle: "Run Landed-Cost Tariff Shield & Dead-Stock Liquidation Planner",
      codeLang: "bash",
      code: "# 1. Exact 0c Hamilton Landed-Cost Apportionment & +10%/+25%/+50% Tariff Stress Tests\nomni-one landed-cost --demo\n# -> SHIP-DEMO-042: factory $1,375 + shared $830 + duty $139.25 = $2,344.25 (1413 bps illusion · 0c residual)\n\n# 2. Dead-Stock Carrying Bleed & 5-Tier Cash-Positive Liquidation Markdown Planner\nomni-one dead-stock --demo\n# -> $7,204 trapped ($5,660 dead+slow) · $144.08/mo bleed -> frees $9,725.97 cash + $699.60 carry avoided"
    },
    {
      id: "cfo-ad-roas-quad-facade",
      num: "Doc 17",
      track: "Executive & Growth",
      title: "17 · Autonomous CFO Orchestrator, Ad-Spend POAS & Quad-Facade SDK",
      readTime: "5 min read",
      sourcePath: "packs/cfo_orchestrator.py · ad_roas.py · sdk/ · ADR-0011",
      summary: "Compose 10 deterministic engines into ONE RFC-6962 Merkle-sealed Autonomous CFO Decision Brief ($6,526.90/30d across 10 ranked actions + strict-CSP HTML), stop negative-POAS ad bleed with exact Hamilton zero-sum budget reallocation (+$13,585.24/30d lift), and complete Omni-One's Quad-Facade Modular Architecture (52-LOC client.py -> sdk/, 0 # type: ignore, 6.0 ms cold import).",
      sections: [
        {
          heading: "Unified Autonomous CFO Decision Brief Orchestrator (cfo-brief-1.0 · ADR-0011)",
          body: "Implemented as a pure deterministic fan-out/fan-in orchestrator in src/omni_one/packs/cfo_orchestrator.py, Omni-One computes the anchor Daily Close + VCP proof once and orchestrates 10 core deterministic engines (daily_close, tax_cash_reserve, accounting_ledger, cash_runway, margin_sentinel, fee_auditor, pricing_optimizer, dead_stock, cohort_ltv, landed_cost) into ONE globally ranked Priority Action Plan ($6,526.90/30d across 10 actions — 4 P0_TODAY, 6 P1_THIS_WEEK — on demo, impact_conservation_verified: True). It derives a deterministic 5-pillar CFO Health Score (0–100 + executive grade: Cash Solvency, Margin Integrity, Fee Cleanliness, Ledger & Proof, Inventory Velocity), seals every engine commitment into a canonical RFC-6962 cfo_brief_merkle_root (b5df28699473... with O(log M) inclusion proofs and independent 8-check verify_cfo_brief()), and renders a zero-CDN strict-CSP printable cfo_brief.html (19.6 KB)."
        },
        {
          heading: "Multi-Channel Ad-Spend POAS, Break-Even ROAS & Stop-Loss Engine (ad-roas-1.0) + Quad-Facade SDK",
          bullets: [
            "True Contribution-Margin POAS & Break-Even ROAS: evaluates 6 paid channels (email_klaviyo, google, etsy_ads, meta, pinterest, tiktok_ads) against exact Break-Even ROAS (1.82x at 55% margin) and Target ROAS (2.50x at 15% target profit), computing blended POAS (1.193x) and 4-tier stop-loss verdicts (SCALE, OPTIMIZE, CAP_BUDGET, PAUSE_IMMEDIATELY)",
            "Exact Hamilton Zero-Sum Budget Reallocation (budget_conservation_verified: True, 0c drift): shifts $970.00 from 2 paused (TikTok -$550, Pinterest -$260) + 1 capped (Meta -$160) campaigns into 2 SCALE winners (Klaviyo +$762.54, Google +$207.46) for +$3,169.89/7d (+$13,585.24/30d) projected profit lift while preserving verbatim [ads_export.csv:line] citations",
            "Quad-Facade Modular Architecture (ADR-0011): completes thin-facade decomposition across all 4 surfaces — MCP (mcp_server.py -> mcp/), CLI (cli.py -> cli_commands/), REST API (65-LOC api/ops.py -> api/routes/), and Python SDK (client.py 1,952 -> 52 LOC -> sdk/{transport,core_closes,finance_sidecars,ops_sidecars}.py, 49/49 methods bit-for-bit identical, 0 # type: ignore, 6.0 ms cold import)",
            "Full v3.0 Surface Parity: CLI (omni-one cfo / ad-roas), REST (POST /api/v1/seller/cfo & /ad-roas), MCP v3.0 (40 tools · 19 URIs incl. cfo_brief, ad_roas, omni://shop/cfo-brief, omni://shop/ad-roas), Python SDK, @omni-one/sdk-ts v3.0.0 (155/155 offline checks across 27 typed endpoints), 22-engine benchmarks & 1,580+ property proofs"
          ]
        }
      ],
      codeTitle: "Run 10-Engine Autonomous CFO Brief & Ad-Spend POAS Stop-Loss",
      codeLang: "bash",
      code: "# 1. Run 10-engine Autonomous CFO Decision Brief, verify RFC-6962 Merkle root & render strict-CSP HTML\nomni-one cfo --demo --verify --html-out ./cfo_brief.html\n# -> Grade D (48/100) · 10 engines sealed (root b5df28699473) · $6,526.90/30d (10 actions) · VERIFIED (8/8)\n\n# 2. Multi-Channel Ad-Spend POAS, Break-Even ROAS & Hamilton Zero-Sum Budget Reallocation\nomni-one ad-roas --demo\n# -> B/E 1.82x · 1.193x POAS · shifts $970.00 (0c drift) -> +$3,169.89/7d (+$13,585.24/30d) lift"
    },
    {
      id: "subscriptions-nexus-cfo-studio",
      num: "Doc 18",
      track: "Recurring & Compliance",
      title: "18 · Recurring Revenue (MRR/NRR), 50-State Economic Nexus & Browser CFO Studio",
      readTime: "6 min read",
      sourcePath: "packs/subscription_metrics.py · nexus_monitor.py · web/close/ · ADR-0012",
      summary: "Prove every recurring-revenue dollar with exact-cent MRR conservation ($858 -> $1,066, NRR 113.99%, GRR 93.12%, Quick Ratio 4.53x, $237/mo dunning queue), monitor all 50 US states + DC for Wayfair economic sales-tax nexus ($945,400 gross sales, 2 TRIGGERED FL & GA, $14,791.68 est. exposure), and run the live Interactive Autonomous CFO Brief Studio directly inside the Daily Close PWA (/close/).",
      sections: [
        {
          heading: "Subscription MRR Waterfall, NRR/GRR & Dunning Recovery (subscriptions-1.0 · ADR-0012)",
          body: "Implemented as a pure deterministic sidecar in src/omni_one/packs/subscription_metrics.py (0.959 ms median / 1,043 analyses/sec), Omni-One audits DTC and SaaS subscription books in exact integer cents with a strict algebraic conservation proof: Starting MRR + New + Expansion + Reactivation - Contraction - Churn == Ending MRR (mrr_conservation_verified: True, 0c drift). On the 15-account, 3-plan demo (seed=42: Studio Wholesale $149/mo, Roaster Reserve $59/mo, Starter Box $29/mo), Starting MRR $858.00 + New $88.00 + Expansion $120.00 + Reactivation $59.00 - Contraction $30.00 - Churn $29.00 == Ending MRR $1,066.00 (Net +$208.00, ARR $12,792.00), yielding NRR 113.99%, GRR 93.12%, Quick Ratio 4.53x, ARPU $76.14, Implied LTV $719.35, and Status HYPERGROWTH. Its prioritized dunning recovery queue flags $237.00/mo ($2,844.00/yr) at risk across 3 failed-payment accounts (SUB-1013 $149/mo 11d past due [subs:14], SUB-1014 $59/mo [subs:15], SUB-1015 $29/mo [subs:16])."
        },
        {
          heading: "US 50-State (+ DC) Economic Sales-Tax Nexus Monitor (nexus-1.0 · ADR-0012) & Browser CFO Studio",
          bullets: [
            "Complete 51-Jurisdiction Statutory Registry (1.06 ms median / 943.5 audits/sec): embeds all 50 US states + DC across 4 deterministic rule types — 5 NOMAD NO_STATE_SALES_TAX (AK, DE, MT, NH, OR), 1 NY SALES_AND_TXNS ($500k AND 100 txns), 19 SALES_OR_TXNS, and 26 SALES_ONLY — with exact-cent conservation (sales_conservation_verified: True)",
            "Demo Nexus Exposure Audit (seed=42, 9 active states, 2,126 orders): $945,400.00 total US gross sales ($916,820.00 taxable) surfaces 2 TRIGGERED jurisdictions — FL ($118,450.00 / 118.45% of $100k threshold, est. exposure $8,016.84 [nexus:FL]) and GA (236 orders / 118.00% of 200-txn threshold, est. exposure $6,774.84 [nexus:GA]) — plus 2 APPROACHING (WA 86.42%, PA 82.15%) and $14,791.68 total estimated back-tax exposure",
            "Interactive Autonomous CFO Brief Studio in /close/ (#cfoStudio): invokes live POST /api/v1/seller/cfo with 5-pillar CFO Health Score bars, ranked $6,526.90/30d priority actions, RFC-6962 VERIFIED 8/8 badge, 1-click omni-cfo-brief.html printable export, and deterministic offline fallback",
            "Full v3.1 Surface Parity: CLI (omni-one subscriptions / nexus), REST (POST /api/v1/seller/subscriptions & /nexus), MCP v3.1 (42 tools · 21 URIs incl. subscriptions, nexus, omni://shop/subscriptions, omni://shop/nexus), Python SDK, @omni-one/sdk-ts v3.1.0 (172/172 offline checks, 86/86 contract PASS, 29 endpoints), 24-engine benchmarks, 12 accepted ADRs (ADR-0001–0012), 5 modernized Core Wiki Handbooks & 2,180+ property proofs"
          ]
        }
      ],
      codeTitle: "Audit Subscription MRR/Dunning & 51-Jurisdiction US Economic Nexus",
      codeLang: "bash",
      code: "# 1. Subscription MRR Waterfall, NRR/GRR & Dunning Recovery Queue (0c conservation)\nomni-one subscriptions --demo\n# -> $858 -> $1,066 MRR (+$208 · ARR $12,792) · NRR 113.99% · GRR 93.12% · QR 4.53x · $237/mo dunning\n\n# 2. US 50-State (+ DC) Economic Sales-Tax Nexus Monitor (Wayfair thresholds)\nomni-one nexus --demo\n# -> $945,400 gross · 2 TRIGGERED (FL $8,016.84, GA $6,774.84) · 2 APPROACHING (WA, PA) · $14,791.68 exp."
    },
    {
      id: "payouts-chargebacks-poas",
      num: "Doc 19",
      track: "Treasury & Risk",
      title: "19 · Multi-Processor Payout Reconciliation & Visa/Mastercard Chargeback Shield",
      readTime: "6 min read",
      sourcePath: "packs/payout_reconciler.py · chargeback_shield.py · #poas-studio · ADR-0013",
      summary: "Reconcile multi-processor payout batches (Shopify Payments, Stripe, Amazon Seller, PayPal) against raw bank deposits to the exact cent with balanced CPA clearing journals ($23,164.25 DR == CR), defend merchant accounts against Visa VAMP (90 bps) & Mastercard ECP (100 bps) breaches with SHA-256 PII-redacted return-fraud analytics, and simulate ad-spend profitability live in #poas-studio.",
      sections: [
        {
          heading: "Multi-Processor Payout & Bank Settlement Reconciler (payouts-1.0 · ADR-0013)",
          body: "Implemented as a pure deterministic sidecar in src/omni_one/packs/payout_reconciler.py (1.18 ms median / 849.7 reconciliations/sec), Omni-One matches multi-processor payout batches against raw bank deposits using exact integer-cent Decimal arithmetic with algebraic proof (reconciliation_conservation_verified: True, 0c drift). On the 5-batch / 5-deposit demo (seed=42 across shopify_payments, stripe, amazon_seller, paypal): Total Gross Sales $22,770.00 -> Expected Payouts $19,595.56 -> Bank Deposited $16,551.91 -> Net Variance -$3,043.65, reconciling 3/5 matched (PAY-SHP-001, PAY-STR-002, PAY-AMZ-005), flagging 1 short-paid batch (PAY-PPL-003 -$47.50), 1 in-transit settlement (PAY-SHP-004 $3,180.40), 1 unmatched bank deposit (DEP-UNK-901 +$184.25), and 1 rolling reserve holdback (PAY-AMZ-005 $410.00 net held: $620.00 held - $210.00 released) — while emitting a balanced 10-line CPA clearing journal (clearing_journal_balanced: True, debits == credits == $23,164.25)."
        },
        {
          heading: "Visa VAMP / Mastercard ECP Chargeback & Return-Fraud Defense Shield (chargeback-1.0 · ADR-0013) + #poas-studio",
          bullets: [
            "Card-Network Compliance & Combined Loss Conservation (1.91 ms median / 524.6 audits/sec): on the 350-order demo ($36,110.00 gross, seed=42), 9 returns ($965.00, 2.57%) + 4 chargebacks (1.14% / 114 bps -> BREACH on BOTH Visa VAMP 90 bps and Mastercard ECP 100 bps with 0 dispute headroom) produce $559.00 dispute principal + $60.00 dispute fees = $619.00 chargeback loss -> $1,584.00 total combined loss (loss_conservation_verified: True, 0c drift)",
            "Evidence-Ready Dispute Recovery Queue ($540.00 open recoverable): prioritizes 3 open chargebacks (CB-3001 $271.00, CB-3002 $160.00, CB-3003 $109.00) with reason-code evidence checklists (AVS/CVV, carrier POD, delivery photos) and response deadlines",
            "Strict Zero-PII Return-Fraud & Defect SKU Detection (pii_redacted: True): pseudonymizes every buyer via SHA-256 (zero raw emails anywhere), flagging 1 serial returner (cust_8dcb96ac487d — 5 orders / 4 returns / 80.00% / $461.00) and 1 high-defect SKU (SKU-CERAMIC-LAMP — 20.00% return rate / $673.00 loss)",
            "Live Interactive #poas-studio + Full v3.2 Parity: browser-native Ad-Spend POAS & Stop-Loss SVG waterfall studio right below #runway-studio; CLI (omni-one payouts / chargebacks), REST (POST /api/v1/seller/payouts & /chargebacks), MCP v3.2 (44 tools · 23 URIs incl. omni://shop/payouts & omni://shop/chargebacks), @omni-one/sdk-ts v3.2.0 (31 endpoints · 195/195 checks · 86/86 contract PASS · REGEN PASS), 26 benchmarks, 13 accepted ADRs (ADR-0001–0013), ALL 7/7 modernized Core Wiki Handbooks & 2,464+ property proofs"
          ]
        }
      ],
      codeTitle: "Reconcile Multi-Processor Payouts & Audit Visa/Mastercard Chargeback Shield",
      codeLang: "bash",
      code: "# 1. Multi-Processor Payout <-> Bank Settlement Reconciler + Balanced CPA Clearing Journal\nomni-one payouts --demo\n# -> Gross $22,770.00 -> Expected $19,595.56 -> Bank $16,551.91 (Net -$3,043.65 · 0c drift)\n# -> 3/5 matched · PAY-PPL-003 -$47.50 · PAY-SHP-004 $3,180.40 · DEP-UNK-901 +$184.25 · Journal $23,164.25 BALANCED\n\n# 2. Visa VAMP / Mastercard ECP Chargeback & Zero-PII Return-Fraud Defense Shield\nomni-one chargebacks --demo\n# -> 350 orders ($36,110) · 4 CBs (114 bps -> VAMP & ECP BREACH) · $1,584.00 loss · $540.00 open · PII REDACTED"
    },
    {
      id: "statements-rebalance-lender-studio",
      num: "Doc 20",
      track: "GAAP & Logistics",
      title: "20 · GAAP 3-Statement Financial Package & Multi-Warehouse Rebalancing",
      readTime: "6 min read",
      sourcePath: "packs/financial_statements.py · warehouse_rebalancer.py · web/accountant/ · ADR-0014",
      summary: "Compile a 4-way exact-cent tied-out GAAP 3-Statement Financial Package & SBA Lender Pack (Assets $467,360.00 == Liabilities $202,732.40 + Equity $264,627.60, 0c drift, Current Ratio 3.81x, live inside Accountant PWA /accountant/#statementsStudio), and eliminate critical multi-warehouse stockouts (4 -> 0) via 5 strictly profitable transfers ($32,602.00 net ROI, 20.20x multiple, 0-unit & 0c conservation).",
      sections: [
        {
          heading: "GAAP 3-Statement Financial Package & SBA Lender Pack (statements-1.0 · ADR-0014)",
          body: "Implemented as a pure deterministic integer-cent sidecar in src/omni_one/packs/financial_statements.py (1.65 ms median / 606.6 packages/sec), Omni-One compiles a complete lender-ready US GAAP 3-Statement Financial Package — Income Statement, Indirect-Method Cash Flow Statement (ASC 230), and Comparative Balance Sheet — with a mathematically guaranteed 4-way exact-cent tie-out (balance_sheet_balanced: True, retained_earnings_reconciled: True, cash_flow_reconciled: True, three_statement_tied_out: True, 0c drift). On the 2026-Q3 demo (seed=42, as of 2026-09-30): Gross Revenue $485,000.00 - Returns $24,250.00 = Net Revenue $460,750.00, Gross Profit $294,880.00 (64.00%), EBITDA $83,270.00 (18.07%), Net Income $56,627.60 (12.29%), Operating Cash Flow $59,860.00 (Free Cash Flow $41,360.00, 105.71% cash conversion), Ending Cash $168,360.00, and Comparative Balance Sheet Total Assets $467,360.00 == Total Liabilities $202,732.40 + Total Equity $264,627.60 (0c imbalance). Lender Ratios: Current Ratio 3.81x, Quick Ratio 2.21x, Debt-to-Equity 0.77x, Working Capital $265,027.60, ROE 21.40%. Emits printable zero-CDN strict-CSP omni-financial-statements.html and runs live inside the Accountant PWA 3-Statement Lender Pack Studio (/accountant/#statementsStudio)."
        },
        {
          heading: "Multi-Warehouse Inventory Rebalancer & Safety-Stock Engine (rebalance-1.0 · ADR-0014)",
          bullets: [
            "Zero-Drift Multi-Node Network Optimization (1.92 ms median / 521.0 plans/sec): audits 4 nodes (US-WEST-LA, US-EAST-NJ, US-CENTRAL-TX, FBA-ONT8) x 4 SKUs = 16 warehouse-SKU cells at 95.0% service level (z=1.65, 30d target cover, 35d donor floor), cutting critical stockouts (DOC < 5d) from 4 -> 0 post-plan",
            "5 Strictly Profitable Inter-Warehouse Transfers (1,350 units): transfer cost $1,698.00 -> avoided stockout profit $34,300.00 -> Net ROI $32,602.00 (20.20x blended ROI multiple across XFER-001..XFER-005: SKU-TOTE-BLK 440u & 324u, SKU-HOODIE-M 180u & 38u, SKU-COFFEE-12OZ 368u) with verbatim [inv:line] source -> destination citations",
            "Exact Unit & Financial Conservation Proofs: guarantees unit_conservation_verified: True (0 unit drift across all 4 SKUs pre- vs. post-transfer) and financial_conservation_verified: True (0c drift across cost, avoided profit & net ROI)",
            "Full v3.3 Surface Parity: CLI (omni-one statements / rebalance), REST (POST /api/v1/seller/statements & /rebalance), MCP v3.3 (46 tools · 25 URIs incl. omni://shop/statements & omni://shop/rebalance), Python SDK (build_financial_statements / plan_warehouse_rebalance), @omni-one/sdk-ts v3.3.0 (33 endpoints · 216/216 checks · 86/86 contract PASS · REGEN PASS), 2 Executive Browser PWA Studios (/close/#cfoStudio & /accountant/#statementsStudio), 28 benchmarks, 14 accepted ADRs (ADR-0001–0014) & 2,724+ property proofs (1,144 in v3)"
          ]
        }
      ],
      codeTitle: "Compile GAAP 3-Statement Lender Pack & Run Multi-Warehouse Inventory Rebalancer",
      codeLang: "bash",
      code: "# 1. GAAP 3-Statement Financial Package + Printable Zero-CDN Strict-CSP SBA Lender Pack HTML\nomni-one statements --demo --html-out ./omni-financial-statements.html\n# -> Net Rev $460,750.00 · GP $294,880.00 (64.00%) · EBITDA $83,270.00 · NI $56,627.60 · OCF $59,860.00\n# -> Assets $467,360.00 == Liab $202,732.40 + Equity $264,627.60 (0c) · 4/4 GAAP TIE-OUT VERIFIED · CR 3.81x\n\n# 2. Multi-Warehouse Inventory Rebalancer (4 nodes x 4 SKUs = 16 cells · 0-unit & 0c conservation)\nomni-one rebalance --demo\n# -> Stockouts 4 -> 0 · 5 transfers (1,350u) · Cost $1,698.00 -> Avoided $34,300.00 -> Net ROI $32,602.00 (20.20x)"
    },
    {
      id: "ar-aging-promo-auditor",
      num: "Doc 21",
      track: "B2B AR & Margin",
      title: "21 · B2B Wholesale AR Aging (CECL) & Promo Discount-Stacking Auditor",
      readTime: "6 min read",
      sourcePath: "packs/ar_aging.py · promo_auditor.py · ARCHITECTURE.md · ADR-0015",
      summary: "Protect wholesale receivables with exact integer-cent 5-bucket AR aging & ASC 326 CECL reserves ($51,800.00 Open AR -> $4,852.75 allowance -> $46,947.25 Net Realizable AR, 32.4d DSO, 3 Credit Shield blocks, 0c drift), stop coupon leakage & stacked-discount margin bleed via signed-exact rational Hamilton Largest-Remainder apportionment ($763.93/30d projected margin saved, 0c drift), and navigate the entire repo with root ARCHITECTURE.md & make verify.",
      sections: [
        {
          heading: "B2B Wholesale AR Aging & ASC 326 CECL Credit Shield (ar_aging-1.0 · ADR-0015)",
          body: "Implemented as a pure deterministic integer-cent sidecar in src/omni_one/packs/ar_aging.py, Omni-One classifies open B2B/wholesale invoices across 5 aging buckets (CURRENT, DAYS_1_30, DAYS_31_60, DAYS_61_90, DAYS_OVER_90) using a monotonic ASC 326 CECL reserve schedule (0.5% / 2.0% / 8.0% / 25.0% / 65.0%), asserting exact algebraic conservation (ar_conservation_verified: True, allowance_conservation_verified: True, 0c drift). On the seed=42 demo (as of 2026-11-15, 6 wholesale accounts / 10 open invoices across all 5 buckets): Total Open AR $51,800.00 ($29,350.00 current + $22,450.00 past due = 43.34%), ASC 326 CECL Allowance $4,852.75 (9.37% effective reserve) -> Net Realizable AR $46,947.25, DSO 32.4d (2/10 NET 30 implied APR: 36.73%), 3 blocked accounts (ACC-METRO CREDIT_HOLD @ 108d, ACC-HARBOR OVER_LIMIT @ 115%, ACC-SUMMIT PAST_DUE_STOP @ 75d), and 5 prioritized collections actions preserving verbatim [ar:row] citations."
        },
        {
          heading: "Promo, Coupon & Discount-Stacking Margin Auditor (promo-1.0 · ADR-0015) & Root ARCHITECTURE.md",
          bullets: [
            "Exact Signed-Rational Hamilton Multi-Code Apportionment: audits post-promo contribution P&L and splits stacked multi-code order discounts & profit/loss across participating codes with 0c residual (discount_conservation_verified: True & profit_conservation_verified: True)",
            "Demo Margin Bleed Audit (seed=42, 7d, 19 orders: 15 promo, 4 full-price, 3 stacked BUNDLE20+WELCOME15 @ 35%, 9 negative-margin): Total Gross $2,405.00 -> Discounts $600.75 (30.73%) -> Net Revenue $1,804.25 -> Net Profit +$302.74 (16.78%), Negative-Margin Bleed $113.75 + Excess Discount above 25% cap $178.25 -> Projected 30d Margin Saved $763.93 (VIP40 leaked $607.50/30d, BUNDLE20+WELCOME15 stacked $156.43/30d, SAVE20 capped $50.91/30d) with verbatim [orders:row] citations",
            "World-Class OSS Architecture & Governance: ships matklad-inspired root ARCHITECTURE.md codebase map, modernized CONTRIBUTING.md & SECURITY.md, unified Makefile (make verify), .github/PULL_REQUEST_TEMPLATE.md, and ADR-0015 (15 accepted ADRs)",
            "Full v3.4 Surface Parity: CLI (omni-one ar-aging / promo-audit), REST (POST /api/v1/seller/ar-aging & /promo-audit), MCP v3.4 (48 tools · 27 URIs incl. omni://shop/ar-aging & omni://shop/promo-audit), Python SDK (audit_ar_aging / audit_promo_margins), @omni-one/sdk-ts v3.4.0 (35 endpoints · 238/238 checks · 86/86 contract PASS · REGEN PASS), 30-engine benchmark milestone & 3,004+ property proofs (1,424 in v3)"
          ]
        }
      ],
      codeTitle: "Audit B2B Wholesale AR Aging (CECL) & Promo Discount-Stacking Margin Bleed",
      codeLang: "bash",
      code: "# 1. B2B Wholesale AR Aging & ASC 326 CECL Credit Shield (exact 0c conservation)\nomni-one ar-aging --demo\n# -> Open AR $51,800.00 ($22,450.00 past due · 43.34%) · CECL $4,852.75 (9.37%) -> Net $46,947.25\n# -> DSO 32.4d · 2/10 NET 30 APR 36.73% · 3 blocked (ACC-METRO, ACC-HARBOR, ACC-SUMMIT) · 5 actions\n\n# 2. Promo, Coupon & Discount-Stacking Margin Auditor (signed Hamilton 0c conservation)\nomni-one promo-audit --demo\n# -> Gross $2,405.00 -> Disc $600.75 (30.73%) -> Net $1,804.25 -> Profit +$302.74 (16.78%)\n# -> Bleed $113.75 + Excess $178.25 -> Projected 30d Saved $763.93 (VIP40, BUNDLE20+WELCOME15, SAVE20)"
    },
    {
      id: "budget-variance-suppliers-mcp50",
      num: "Doc 22",
      track: "FP&A & Procurement",
      title: "22 · FP&A Budget-vs-Actuals, Supplier OTIF Scorecards & 50-Tool MCP Milestone",
      readTime: "6 min read",
      sourcePath: "packs/budget_variance.py · supplier_scorecard.py · #nexus-studio · ADR-0016",
      summary: "Decompose YTD Revenue & Net Income variances into exact integer-cent Price/Volume bridges and Full-Year Reforecasts (Budget $1,200,000 -> Actual $1,264,850 [+$64,850 = Vol +$123,000 + Price -$58,150], FY Reforecast NI $154,971.60, 0c drift), audit Supplier OTIF & silent unit-cost creep ($2,145.40 Total Recoverable across 4 vendors, 0c drift), hit the 50 MCP Tools Milestone (50 tools · 29 URIs · 4 prompts), and simulate US sales-tax nexus live in #nexus-studio.",
      sections: [
        {
          heading: "FP&A Budget-vs-Actuals, Price/Volume Variance & Reforecast Engine (budget-1.0 · ADR-0016)",
          body: "Implemented as a pure deterministic integer-cent sidecar in src/omni_one/packs/budget_variance.py, Omni-One compares YTD Budget vs. Actual P&L lines with a strict 3-way conservation proof (variance_conservation_verified: True, pv_conservation_verified: True, reforecast_conservation_verified: True, 0c drift). On the FY2026 2026-YTD-Q3 demo (seed=42, 9 completed months): YTD Revenue Budget $1,200,000.00 vs Actual $1,264,850.00 (+$64,850.00 / +5.40% FAVORABLE) decomposes exactly into Volume Variance +$123,000.00 + Price Variance -$58,150.00 (0c drift across SKU-TOTE-BLK, SKU-MUG-CER, SKU-COFFEE-12OZ, SKU-HOODIE-M). YTD Net Income tracks Budget $116,280.00 vs Actual $100,859.60 (-$15,420.40 / -13.26%, BUDGET_OVERRUN_ALERT), surfacing 6 material drivers led by Paid Marketing (-$44,460.00) and COGS (-$36,000.00), and reforecasting Full-Year Net Income from FY Budget $170,392.00 down to $154,971.60 ($100,859.60 YTD + $54,112.00 Remaining) with verbatim [bva:row] citations."
        },
        {
          heading: "Supplier OTIF Scorecard & Cost-Creep Auditor (supplier-1.0 · ADR-0016) + 50 MCP Tools & #nexus-studio",
          bullets: [
            "Exact Vendor Cost-Creep & Weighted OTIF Scoring (creep_conservation_verified: True, score_conservation_verified: True, 0c drift): on the seed=42 demo (14 POs across 4 suppliers), Portfolio OTIF is 78.57% (11/14), Fill Rate 89.30%, and Defect Rate 1.70%; Contract Spend $47,882.00 vs Actual Spend $49,038.50 exposes $1,156.50 overcharge (+242bps) + $988.90 defect loss = $2,145.40 Total Recoverable",
            "Actionable Supplier Grades & Directives: SUP-PACIFIC-TEXTILES 100 (A · PREFERRED_PARTNER), SUP-NOVA-ROAST 83 (B · AUDIT_QUALITY · $825.80 recov), SUP-APEX-CERAMICS 82 (B · NEGOTIATE_REBATE · +856bps creep · $1,164.30 recov), and SUP-VALLEY-PACK 57 (F · DUAL_SOURCE_URGENT · 0.0% OTIF · $138.60 recov) with verbatim [po:row] citations",
            "50 MCP Tools Milestone & 3rd Live Zero-CDN Studio (#nexus-studio): MCP v3.5 crosses 50 schema-complete tools · 29 URIs (27 concrete incl. omni://shop/budget-variance & omni://shop/suppliers + 2 templates) · 4 grounded prompts, while Showcase Edition 3.5 launches #nexus-studio (50-State Economic Sales-Tax Nexus Radar: default $14,791.68 -> FL registered $6,774.84 -> FL+GA registered $0.00) alongside #runway-studio & #poas-studio",
            "Full v3.5 Surface Parity: CLI (omni-one budget-variance / suppliers), REST (POST /api/v1/seller/budget-variance & /suppliers), Python SDK (analyze_budget_variance / audit_suppliers), @omni-one/sdk-ts v3.5.0 (37 endpoints · 260/260 checks · 86/86 contract PASS · REGEN PASS), 32-engine benchmarks, 16 accepted ADRs (ADR-0001–0016) & 3,284+ property proofs (1,704 in v3 across 14 engines)"
          ]
        }
      ],
      codeTitle: "Run FP&A Budget-vs-Actuals (Price/Volume) & Supplier OTIF Cost-Creep Audit",
      codeLang: "bash",
      code: "# 1. FP&A Budget-vs-Actuals, Price/Volume Decomposition & Full-Year Reforecast (3-way 0c conservation)\nomni-one budget-variance --demo\n# -> YTD Rev $1,200,000.00 -> $1,264,850.00 (+$64,850.00 / +5.40% = Vol +$123,000.00 + Price -$58,150.00 · 0c)\n# -> YTD NI $116,280.00 -> $100,859.60 (-$15,420.40 · BUDGET_OVERRUN_ALERT) · FY Reforecast NI $154,971.60\n\n# 2. Supplier OTIF Scorecard & Cost-Creep Auditor (exact 0c conservation · 14 POs across 4 vendors)\nomni-one suppliers --demo\n# -> OTIF 78.57% (11/14) · Fill 89.30% · Defect 1.70% · Overcharge $1,156.50 (+242bps) + Defects $988.90 = $2,145.40\n# -> SUP-PACIFIC-TEXTILES 100(A) · SUP-NOVA-ROAST 83(B) · SUP-APEX-CERAMICS 82(B, +856bps) · SUP-VALLEY-PACK 57(F)"
    },
    {
      id: "payroll-shipping-vcp-studio",
      num: "Doc 23",
      track: "Labor, Freight & Crypto",
      title: "23 · Payroll Burden, Shipping Carrier DIM/GSR Audits & Live VCP Tamper Playground",
      readTime: "6 min read",
      sourcePath: "packs/payroll_burden.py · shipping_auditor.py · #vcp-studio · ADR-0017",
      summary: "Compute exact integer-cent employer payroll burden with statutory FICA SS ($168.6k) & FUTA ($7k) wage caps, cliff-free marginal commissions with refund clawbacks, Labor Efficiency Ratio (LER 9.33), and a balanced accrual journal ($42,543.86 DR == CR, 0c drift); recover 38.19% ($205.10 of $537.00) in parcel carrier GSR late refunds, duplicate/surcharge disputes, and exact ROUND_CEILING DIM-weight traps; and tamper-test real 6-hop RFC-6962 Merkle proofs live in #vcp-studio.",
      sections: [
        {
          heading: "Employer Payroll Burden, Marginal Commissions & Balanced Accrual Journal (payroll-1.0 · ADR-0017)",
          body: "Implemented as a pure stdlib-only integer-cent sidecar in src/omni_one/packs/payroll_burden.py (1.56 ms median / 642.1/s), Omni-One audits fully loaded payroll with statutory YTD wage-cap employer tax math (FICA Social Security 6.2% capped at $168,600, FUTA+SUTA 3.4% capped at $7,000, Medicare 1.45% and Workers' Comp 1.2% uncapped), continuous cliff-free marginal commission tiers ($0-$25k @ 5%, $25k-$75k @ 8%, $75k+ @ 12%) with refund clawback deductions, direct-vs-indirect Labor Efficiency Ratio (LER), and a strictly balanced 5-line CPA accrual journal (payroll_conservation_verified: True, journal_balanced: True, 0c drift). On the seed=42 2026-11 demo (6 employees / 5.5 FTE): Base $29,900.00 + OT $1,152.00 + Net Commissions $5,500.00 ($440.00 clawback saved: EMP-002 Marcus Chen $3,850.00 / $360.00 saved, EMP-003 Priya Nair $1,650.00 / $80.00 saved) = Gross $36,552.00; Employer Burden $5,991.86 (16.39% effective; EMP-001 Elena Vance hits SS $168.6k & FUTA $7k caps, EMP-006 Jordan Kim hits FUTA $7k cap) -> Fully Loaded $42,543.86 (28.75% of $148,000.00 net revenue, LABOR_RATIO_ALERT, LER 9.33, Rev/FTE $26,909.09), with balanced accrual journal Debits == Credits == $42,543.86 and verbatim [payroll:2]..[payroll:7] citations."
        },
        {
          heading: "Parcel Shipping Carrier DIM-Weight & GSR Auditor (shipping-1.0 · ADR-0017) + #vcp-studio",
          bullets: [
            "Exact ROUND_CEILING DIM Math & Non-Overlapping Recovery Conservation (2.04 ms median / 489.6/s, shipping_conservation_verified: True, 0c drift, recoverable <= billed): audits 16 shipments across UPS, FedEx, USPS & DHL (seed=42, DIM divisor 139, RECOVERY_ALERT) — Total Billed $537.00 breaks down with 0c drift into Claimable Carrier Refunds $149.60 (5 ready-to-file tickets: 2 GSR late $102.70 [FedEx SHP-1002 $54.20, UPS SHP-1001 $48.50], 1 duplicate $18.75 [UPS SHP-1003], 2 surcharge disputes $28.15 [FedEx SHP-1005 $22.50, UPS SHP-1004 $5.65]) + Optimization Savings $55.50 (3 DIM traps $42.00 / +33 lb billed air [DHL SHP-1008 $23.50, FedEx SHP-1007 $10.25, UPS SHP-1006 $8.25] + 2 rate-shop switches $13.50 [FedEx->USPS SHP-1010 $7.10, UPS->USPS SHP-1009 $6.40]) = Total Recoverable $205.10 (38.19%, Net Optimized Spend $331.90) with verbatim [ship:1]..[ship:10] citations",
            "4th Live Zero-CDN Interactive Browser Studio (#vcp-studio): synchronous pure-JS FIPS 180-4 SHA-256 with RFC-6962 domain separation (0x00 leaf / 0x01 node) verifying the authentic 6-hop golden proof for kpi:true_profit ($169.09 -> leaf 32d98235... -> root f4d24d2d637b04f7...) with inline SVG Merkle tree (#vcp-svg), Golden / +$0.01 / +$1.00 presets, live Hamming bit-flip counter, and instant VERIFIED <-> TAMPERED flips right below #runway-studio, #poas-studio & #nexus-studio",
            "Full v3.6 8-Surface Parity: CLI (omni-one payroll / shipping-audit · 32 CLI tabs), REST (POST /api/v1/seller/payroll & /shipping-audit), MCP v3.6 (52 tools · 31 URIs [29 concrete incl. omni://shop/payroll & omni://shop/shipping-audit + 2 templates] · 4 prompts), Python SDK (audit_payroll_burden / audit_shipping_invoices), @omni-one/sdk-ts v3.6.0 (39 endpoints · 282/282 checks · 86/86 contract PASS · REGEN PASS), 34-engine benchmarks, 17 accepted ADRs (ADR-0001–0017), 35 pure sidecars & 3,564+ property proofs (1,984 in v3 across 16 engines)"
          ]
        }
      ],
      codeTitle: "Run Employer Payroll Burden & Parcel Shipping Carrier DIM/GSR Auditor",
      codeLang: "bash",
      code: "# 1. Employer Payroll Burden, Wage Caps ($168.6k SS / $7k FUTA), Commissions & Balanced Accrual GL (0c drift)\nomni-one payroll --demo\n# -> 6 emp (5.5 FTE) · Gross $36,552.00 + Burden $5,991.86 (16.39%) = Fully Loaded $42,543.86 (28.75% Rev · LER 9.33)\n# -> Net Comm $5,500.00 ($440.00 clawback saved) · Accrual GL $42,543.86 BALANCED (payroll_conservation_verified=True)\n\n# 2. Parcel Shipping Carrier DIM-Weight & GSR Invoice Auditor (UPS / FedEx / USPS / DHL · 0c drift)\nomni-one shipping-audit --demo\n# -> 16 shipments · Billed $537.00 -> Refunds $149.60 (5 tickets) + DIM/Rate Opt $55.50 (5 actions) = $205.10 (38.19%)"
    },
    {
      id: "cap-table-intercompany-captable-studio",
      num: "Doc 24",
      track: "Equity & Multi-Entity",
      title: "24 · Cap-Table Dilution, Multi-Entity Consolidation & Live #captable-studio",
      readTime: "6 min read",
      sourcePath: "packs/cap_table.py · intercompany_consolidation.py · #captable-studio · ADR-0018",
      summary: "Solve circular Series A option-pool shuffles, post-money SAFEs & convertible notes with exact rational fractions.Fraction fixed-point math, Hamilton Largest-Remainder 10,000 bps ownership & iterative Nash exit waterfalls (17,014,513 FD shares, Founders 49.96% CONTROL_ALERT, $20M Exit $11,101,633.37, 0c drift); consolidate multi-entity GBP/USD books with ASC 830 3-rate FX CTA (+$7,400.00), 6 balanced eliminations ($129,550.00 DR == CR) & transparent 1190 suspense ($762,800.00 BS, 0c drift); and model equity rounds live in #captable-studio.",
      sections: [
        {
          heading: "Startup Cap Table, SAFE/Convertible Note Dilution & Exit Waterfall (captable-1.0 · ADR-0018)",
          body: "Implemented as a pure stdlib-only exact rational engine in src/omni_one/packs/cap_table.py, Omni-One solves circular priced-round Series A financing mechanics with zero float drift — asserting 3-way mathematical conservation (share_conservation_verified: True, ownership_conservation_verified: True, exit_conservation_verified: True, 0c drift) anchored to RFC-6962 Merkle root 8cb0ac8b93e8d12736fae4d6072a95b0419265e986eba312839039ace37c921c. On the seed=42 demo (CONTROL_ALERT): Pre-Money $12,000,000.00 + New Money $3,000,000.00 = Post-Money $15,000,000.00 @ $0.8816/sh; 10,000,000 pre-round shares + 901,451 pool top-up + 2,334,423 SAFE shares (SAFE-001 $500k/$5M cap VALUATION_CAP @ $0.393386 -> 1,271,016 sh 7.47%; SAFE-002 $750k/$9M cap DISCOUNT @ $0.705280 -> 1,063,407 sh 6.25%) + 375,737 Note shares (NOTE-001 $250k+$15k=$265k DISCOUNT @ $0.705280 -> 2.21%) + 3,402,902 Series A shares (20.00%) = 17,014,513 FD shares (10,000 bps exact). Founders dilute from 85.00% -> 49.96% (-35.04 pp; CEO 30.56%, CTO 19.40%), Unallocated Pool hits 10.00% (canceled to $0 at exit), Liquidation Preference Stack is $4,515,000.00 (1.0x non-participating), and the Exit Waterfall distributes $8M TAKE_PREFERENCE (Pref $4,515,000.00, Founders $3,219,836.96 40.25%), $20M CONVERT_TO_COMMON (Pref $7,984,114.47, Founders $11,101,633.37 55.51%, Pre-Seed SAFE 3.32x), $50M ($27,754,083.41 / 8.30x) & $100M ($55,508,166.82 / 16.60x) with 0c drift."
        },
        {
          heading: "Multi-Entity Intercompany Consolidation & ASC 830 FX CTA (interco-1.0 · ADR-0018) + #captable-studio",
          bullets: [
            "ASC 830 3-Rate FX Translation, 6 Balanced Eliminations & 5-Way Invariants (all_entities_balanced, eliminations_balanced, consolidated_balanced, consolidation_conservation_verified, cta_conservation_verified all True, 0c drift, Merkle root eb7fc51640ae3d61592a23efeafcfa477a8900f8cc79009649be22e8e42b1f7c): consolidates 3 entities (US-OPCO USD, UK-SUBCO GBP 1.27 avg / 1.30 closing / 1.22 historical, IP-HOLDCO USD · RECONCILIATION_ACTION_NEEDED) — Combined Rev $566,800.00 -> Consolidated Rev $503,800.00 (-$63,000.00 interco rev eliminated), Combined NI $133,560.00 -> Consolidated NI $129,360.00 (-$4,200.00 unrealized inventory profit deferred; GM 68.21%, NM 25.68%), Total Eliminations $129,550.00 (DR == CR, 6 entries), Total ASC 830 FX CTA +$7,400.00, Consolidated Balance Sheet Assets $762,800.00 == Liabilities $166,000.00 + Equity $596,800.00 (0c drift), and IC-03 $350.00 mismatch (US-OPCO $12,350 AR vs UK-SUBCO $12,000 AP) isolated transparently into 1190 Reconciling Interco Suspense",
            "5th Live Zero-CDN Interactive Browser Studio (#captable-studio): pure-JS exact BigInt rational fixed-point + Hamilton 10,000 bps + iterative Nash exit waterfall studio matching Python packs/cap_table.py bit-for-bit, with 3 instant presets (YC Series A $12M/$3M $20M, Downside $8M Exit, Hypergrowth $20M/$5M $100M), 4 sliders (Pre-Money, Series A Raise, Pool %, Exit Valuation), 1x Non-Participating vs 1x Participating toggle, and responsive inline SVG Ownership & Exit Waterfall (#captable-svg) right below #runway-studio, #poas-studio, #nexus-studio & #vcp-studio",
            "Full v3.7 8-Surface Parity: CLI (omni-one cap-table / intercompany · 34 CLI tabs), REST (POST /api/v1/seller/cap-table & /intercompany), MCP v3.7 (54 tools · 33 URIs [31 concrete incl. omni://shop/cap-table & omni://shop/intercompany + 2 templates] · 4 prompts), Python SDK (simulate_cap_table / consolidate_intercompany), @omni-one/sdk-ts v3.7.0 (41 endpoints · 308/308 checks · 86/86 contract PASS · REGEN PASS), 36-engine benchmarks, 18 accepted ADRs (ADR-0001–0018), 37 pure sidecars & 3,844+ property proofs (2,264 in v3 across 18 engines)"
          ]
        }
      ],
      codeTitle: "Run Startup Cap Table Simulator & Multi-Entity Intercompany Consolidation",
      codeLang: "bash",
      code: "# 1. Startup Cap Table, SAFE/Note Dilution & Exit Waterfall (captable-1.0 · 10,000 bps · 0c exit drift)\nomni-one cap-table --demo\n# -> Pre $12M + New $3M = Post $15M @ $0.8816/sh · 17,014,513 FD · Founders 49.96% (CONTROL_ALERT)\n# -> $8M TAKE_PREFERENCE ($3,219,836.96) · $20M CONVERT_TO_COMMON ($11,101,633.37 · SAFE-001 3.32x)\n\n# 2. Multi-Entity Intercompany Consolidation, ASC 830 FX CTA & Eliminations (interco-1.0 · 0c drift)\nomni-one intercompany --demo\n# -> 3 entities (USD+GBP) · Consol Rev $503,800 (-$63k) · NI $129,360 (-$4.2k UIP) · CTA +$7,400 · BS $762,800"
    },
    {
      id: "debt-covenants-rev-rec-debt-studio",
      num: "Doc 25",
      track: "Treasury & GAAP Revenue",
      title: "25 · Debt Covenants, ASC 606 Deferred Revenue & Live #debt-studio",
      readTime: "6 min read",
      sourcePath: "packs/debt_covenants.py · rev_rec.py · #debt-studio · ADR-0019",
      summary: "Audit multi-facility debt schedules, expose predatory 40.62% true effective APR (49.10% EAR) Revenue-Based Financing via exact rational bisection, test 5 bank covenants & 4-scenario SOFR rate shocks ($1,180,000.00 Total Debt, NTM Debt Service $486,357.88, DSCR 0.99x COVENANT_BREACH, EBITDA Cushion -$127,947.35, balanced CPA journal $52,804.83 DR == CR, 0c drift); automate 5-step ASC 606 revenue recognition & 25-month deferred-revenue waterfalls (Net TCV $112,000.00, Ending Deferred $80,400.00 = $60,400.00 ST + $20,000.00 LT, 8.0% gift card breakage, $31,100.00 balanced GL, 0c drift); and stress-test covenants live in #debt-studio.",
      sections: [
        {
          heading: "Debt Schedule, Bank Covenants & SOFR Rate-Shock Stress Engine (debt-1.0 · ADR-0019)",
          body: "Implemented as a pure stdlib-only exact integer-cent sidecar in src/omni_one/packs/debt_covenants.py, Omni-One computes exact level amortization schedules across SBA term loans, floating SOFR revolvers with borrowing-base caps & undrawn fees, ASC 842 capital leases, and Merchant Cash / Revenue-Based Financing (RBF) advances — asserting 3-way mathematical conservation (amortization_conservation_verified: True, debt_service_conservation_verified: True, journal_balanced: True, 0c drift) anchored to RFC-6962 Merkle root 4acea8676a3bd99afeda44c27bafbc8b364c1b4dd804d7ac17b3ba72ed3a1a05. On the seed=42 demo (2026-Q4, COVENANT_BREACH): Total Debt $1,180,000.00 (TERM-01 $600k @ 8.50%/36m + REV-01 $310k drawn on $500k line / $420k borrowing base @ SOFR 4.75% + 325 bps = 8.00% + $110,000.00 availability + RBF-01 $150k @ 1.13x factor / 7m exposing 40.62% true effective APR and 49.10% EAR + LEASE-01 $120k @ 6.00%/24m); Weighted Avg Effective APR 12.28%; NTM Annual Debt Service $486,357.88 ($391,523.80 principal + $74,384.08 interest + $20,450.00 fees). Against LTM EBITDA $480,000.00, Cash $245,000.00, CapEx $40k & Cash Taxes $35k: DSCR 0.99x (>= 1.25x -> BREACH, headroom -0.26x, binding EBITDA Cushion -$127,947.35), FCCR 0.83x (>= 1.15x -> BREACH, headroom -0.32x), Leverage 2.46x (<= 3.50x -> PASS, +1.04x), Min Liquidity $245,000.00 (>= $200k -> PASS, +$45k), Current Ratio 1.45x (>= 1.20x -> PASS, +0.25x). SOFR Shock Ladder (+0/+100/+200/+300 bps) adds +$3,100/+$6,200/+$9,300 annual floating interest (DSCR 0.99x -> 0.98x -> 0.97x -> 0.97x), and the balanced monthly CPA journal posts $52,804.83 DR == CR (0c drift)."
        },
        {
          heading: "ASC 606 Revenue Recognition & Deferred Revenue Waterfall (revrec-1.0 · ADR-0019) + #debt-studio",
          bullets: [
            "5-Step ASC 606 Engine & 5-Way Exact Integer-Cent Invariants (ssp_conservation_verified, recognition_conservation_verified, rollforward_conservation_verified, liability_split_verified, journal_balanced all True, 0c drift, Merkle root 8c5806e9d1c6df0de5e62e920f0a1f2bc83e09831dfdcc9accf63b9c84156498): audits 4 contracts across 25 months (2026-10 -> 2028-10, report_period 2026-12, AUDIT_READY) — Gross TCV $112,500.00 - Credit Memos $500.00 = Net TCV $112,000.00 (Hamilton Largest-Remainder SSP allocation on CTR-001 Northstar Retail distributes the $4,000.00 / 10.00% bundle discount with 0c drift); 2026-12 Rollforward: Beg Deferred $74,500.00 + Billings $18,500.00 - Credit Memos $500.00 - Recognized $12,100.00 = Ending Deferred $80,400.00; Balance Sheet Liability Split: Short-Term (<=12m) $60,400.00 (75.12%) + Long-Term (>12m) $20,000.00 (24.88%) == $80,400.00 (0c drift); Gift Card Breakage (CTR-004, 8.0%): 2026-12 $400.00 (Cumulative $600.00, Book-to-Bill 1.49x); Balanced CPA Period Journal (2026-12): $31,100.00 DR == CR (0c drift)",
            "6th Live Zero-CDN Interactive Browser Studio (#debt-studio): pure-JS exact integer-cent Debt Covenant & SOFR Rate-Shock Stress Simulator mirroring packs/debt_covenants.py bit-for-bit, with 3 instant presets (rbf_breach COVENANT_BREACH 0.99x DSCR -> rbf_refinanced COMPLIANT 1.51x DSCR -> rate_shock SOFR +300 bps COVENANT_WATCH), RBF Advance Active ($150k @ 40.62% APR) ON/OFF toggle, 4 sliders (Annual LTM EBITDA, Revolver Drawn Balance, SOFR Rate Shock 0..+400 bps, Unrestricted Cash Liquidity), and responsive inline SVG (#debt-svg) rendering 4 Bank Covenant Gauge Bars + 4-Scenario SOFR Shock Ladder right below #runway-studio, #poas-studio, #nexus-studio, #vcp-studio & #captable-studio",
            "Full v3.8 8-Surface Parity: CLI (omni-one debt-covenants / rev-rec · 36 CLI tabs), REST (POST /api/v1/seller/debt-covenants & /rev-rec), MCP v3.8 (56 tools · 35 URIs [33 concrete incl. omni://shop/debt-covenants & omni://shop/rev-rec + 2 templates] · 4 prompts), Python SDK (audit_debt_covenants / run_rev_rec_waterfall), @omni-one/sdk-ts v3.8.0 (43 endpoints · 334/334 checks · 86/86 contract PASS · REGEN PASS), 38-engine benchmarks, 19 accepted ADRs (ADR-0001–0019), 39 pure sidecars & 4,124+ property proofs (2,544 in v3 across 20 engines — crossing 4,000+ proofs)"
          ]
        }
      ],
      codeTitle: "Run Debt Covenant Stress Audit & ASC 606 Deferred Revenue Waterfall",
      codeLang: "bash",
      code: "# 1. Debt Schedule, Bank Covenants & SOFR Rate-Shock Stress (debt-1.0 · 0c drift)\nomni-one debt-covenants --demo\n# -> Total Debt $1,180,000.00 · Wtd APR 12.28% · RBF-01 40.62% APR (49.10% EAR) · NTM DS $486,357.88\n# -> DSCR 0.99x & FCCR 0.83x BREACH (EBITDA Cushion -$127,947.35) · SOFR +300bps +$9,300 · GL $52,804.83 DR==CR\n\n# 2. ASC 606 Revenue Recognition & 25-Mo Deferred Revenue Waterfall (revrec-1.0 · 0c drift)\nomni-one rev-rec --demo\n# -> 4 contracts · Net TCV $112,000.00 · 2026-12 End Deferred $80,400.00 ($60,400 ST + $20,000 LT)\n# -> Gift Card Breakage $400.00 (Cum $600.00) · Book-to-Bill 1.49x · CPA GL $31,100.00 DR==CR (AUDIT_READY)"
    },
    {
      id: "treasury-sweep-inventory-costing-treasury-studio",
      num: "Doc 26",
      track: "Treasury & ASC 330",
      title: "26 · Corporate Treasury FDIC Sweep, ASC 330 Costing & Live #treasury-studio",
      readTime: "6 min read",
      sourcePath: "packs/treasury_sweep.py · inventory_costing.py · #treasury-studio · ADR-0020",
      summary: "Eliminate SVB-style uninsured FDIC bank risk ($1,450,000.00 cash -> $800,000.00 [55.17%] uninsured -> $0.00 [0.00%] post-sweep), build a Hamilton-apportioned 4W/13W/26W US T-Bill ladder lifting blended APY from 0.37% -> 4.03% (+366 bps · 4.45% CA TEY · +$53,114.92/yr gross · +$40,849.54/yr after-tax · $5,421.90/yr CA state tax saved · $1,250,000.00 balanced GL 0c drift); audit ASC 330 perpetual inventory costing across FIFO ($23,700), LIFO ($25,595) & Weighted-Average ($24,607.37) with exact $1,895.00 LIFO Reserve Duality, $1,200.00 LCNRV write-down & $24,900.00 balanced GL (0c drift); hit the 20-ADR & 40-Engine Benchmarks Milestones; and simulate FDIC sweeps live in #treasury-studio.",
      sections: [
        {
          heading: "Corporate Treasury FDIC Sweep & US T-Bill Yield Ladder Optimizer (treasury-1.0 · ADR-0020)",
          body: "Implemented as a pure stdlib-only exact integer-cent sidecar in src/omni_one/packs/treasury_sweep.py, Omni-One audits multi-charter bank balances against the $250,000.00 FDIC cap, preserves an instant T+0 operating liquidity floor, sweeps excess idle cash into a state-tax-exempt US Government Money Market Fund and Hamilton-apportioned 4W/13W/26W US Treasury Bill ladder with ACT/360 discount-basis pricing, and asserts 5-way algebraic conservation (sweep_conservation_verified, transfer_conservation_verified, fdic_compliance_verified, liquidity_floor_verified, journal_balanced all True, 0c drift) anchored to RFC-6962 Merkle root 6b4cfa0b616804d8f7b6a6939fe8fcc16939569dabb02df7e829cca4541298ad. On the seed=42 demo (FDIC_RISK_CRITICAL, Total Cash $1,450,000.00 across CHK-01 $920k, SAV-01 $380k & CHK-02 $150k): Pre-Sweep Uninsured $800,000.00 (55.17%) drops to $0.00 (0.00%) post-sweep across Checking $200,000.00 (CHK-01 $50k + CHK-02 $150k), MMF-GOV $250,000.00 (4.45% / 4.91% TEY · T+0 Liquid $450,000.00 / 31.03%), TBILL-4W $328,621.91 (4.65%), TBILL-13W $339,222.61 (4.80%) & TBILL-26W $332,155.48 (4.70%), lifting Blended APY from 0.37% -> 4.03% (+366 bps · 4.45% CA TEY @ 9.30% state), delivering +$53,114.92/yr gross yield (+$40,849.54/yr after-tax · $5,421.90/yr CA state tax saved), and emitting 5 transfers == Balanced CPA GL $1,250,000.00 DR == CR (0c drift)."
        },
        {
          heading: "ASC 330 Perpetual Inventory Costing & LCNRV Auditor (invcost-1.0 · ADR-0020) + #treasury-studio",
          bullets: [
            "Simultaneous Perpetual FIFO / LIFO / Weighted-Average & 5-Way Exact Invariants (gafs_conservation_verified, unit_conservation_verified, lifo_reserve_verified, lcnrv_conservation_verified, journal_balanced all True, 0c drift, Merkle root 04bed628198616c979236c6ace8c77a799fd9f4cdecb83c17d41e8798d8d1179): audits 3 SKUs (940 GAFS units -> 540 sold -> 400 ending, GAFS $40,060.00 = $11,040 open + $29,020 purchases, WRITEDOWN_ACTION_REQUIRED) — FIFO (default) COGS $23,700.00 / Gross End $16,360.00 / LCNRV Write-Down $1,200.00 (SKU-CERAMIC-MUG) / Net End $15,160.00; LIFO COGS $25,595.00 / Gross End $14,465.00 / LCNRV $800.00 / Net End $13,665.00; WEIGHTED_AVERAGE COGS $24,607.37 / Gross End $15,452.63 / LCNRV $1,008.00 / Net End $14,444.63; Exact LIFO Reserve Duality $1,895.00 (FIFO_End - LIFO_End == LIFO_COGS - FIFO_COGS) with $473.75 LIFO Tax Shield (@ 25%) and Balanced FIFO CPA Journal $24,900.00 DR == CR (0c drift)",
            "7th Live Zero-CDN Interactive Browser Studio (#treasury-studio): pure-JS exact integer-cent FDIC Exposure & US T-Bill Sweep Yield Optimizer mirroring packs/treasury_sweep.py bit-for-bit, with 3 instant presets (svb_risk $1.45M / CA 9.3% -> zero_tax_tx $2.0M / 0.0% -> high_tax_nyc $3.0M / 13.3% @ 5.77% 13W TEY), 4 sliders (Total Corporate Cash, Operating Cash Floor, US Treasury 13W Yield, State Income Tax Rate), and responsive inline SVG (#treasury-svg) rendering Before vs After FDIC Protection Stacked Bars + 5-Bucket Post-Sweep Treasury Ladder right below #runway-studio, #poas-studio, #nexus-studio, #vcp-studio, #captable-studio & #debt-studio",
            "Full v3.9 8-Surface Parity & Double Milestone: CLI (omni-one treasury-sweep / inventory-costing · 38 CLI tabs), REST (POST /api/v1/seller/treasury-sweep & /inventory-costing), MCP v3.9 (58 tools · 37 URIs [35 concrete incl. omni://shop/treasury-sweep & omni://shop/inventory-costing + 2 templates] · 4 prompts), Python SDK (optimize_treasury_sweep / audit_inventory_costing), @omni-one/sdk-ts v3.9.0 (45 endpoints · 364/364 checks · 86/86 contract PASS · REGEN PASS), 40-Engine Benchmarks Milestone, 20 Accepted ADRs Milestone (ADR-0001–0020), 41 pure sidecars & 4,404+ property proofs (2,824 in v3 across 22 engines)"
          ]
        }
      ],
      codeTitle: "Run Corporate Treasury FDIC Sweep & ASC 330 Perpetual Inventory Costing Audit",
      codeLang: "bash",
      code: "# 1. Corporate Treasury FDIC Sweep & US T-Bill Ladder Optimizer (treasury-1.0 · 0c drift)\nomni-one treasury-sweep --demo\n# -> Total Cash $1,450,000.00 · Uninsured $800,000.00 (55.17%) -> $0.00 (0.00%) · APY 0.37% -> 4.03% (4.45% TEY)\n# -> Gross +$53,114.92/yr · After-Tax +$40,849.54/yr · CA State Tax Saved $5,421.90/yr · GL $1,250,000.00 DR==CR\n\n# 2. ASC 330 Perpetual Inventory Costing (FIFO / LIFO / WAVG) & LCNRV Audit (invcost-1.0 · 0c drift)\nomni-one inventory-costing --demo\n# -> GAFS $40,060.00 (940u -> 540 sold -> 400 end) · FIFO COGS $23,700.00 · LIFO $25,595.00 · WAVG $24,607.37\n# -> LIFO Reserve $1,895.00 (Tax Shield $473.75) · LCNRV Write-Down $1,200.00 · CPA GL $24,900.00 DR==CR"
    },
    {
      id: "tax-provision-board-pack-board-studio",
      num: "Doc 27",
      track: "Tax & Boardroom",
      title: "27 · Omni-One v4.0: ASC 740 Tax Provision, 8-Engine Board Pack & Live #board-studio",
      readTime: "7 min read",
      sourcePath: "packs/tax_provision.py · board_pack.py · #board-studio · ADR-0021",
      summary: "Close your quarterly ASC 740 corporate income tax provision with exact Schedule M-1 bridge ($850k -> $840k), IRC §41 ASC 14% R&D credit ($37,800), DTA/DTL schedule ($24,828.25 vs $31,362.00), 22.15% ETR ($188,267.75 total provision, 0c residual), IRC §6655 safe-harbor Q4 cash due ($40,000) & $213,096 balanced 7-line CPA GL; compose 8 live deterministic engines into ONE cryptographically sealed Boardroom Governance Pack (Score 63/100 Grade D, 9 ranked Board Resolutions, depth-3 Merkle-of-Merkles master root cb9b0106d58c..., 28,093-byte strict-CSP HTML); hit the 60 MCP Tools & 40 CLI Tabs Milestones; and simulate boardroom remediation live in #board-studio.",
      sections: [
        {
          heading: "ASC 740 Corporate Income Tax Provision, Schedule M-1 Bridge & IRC §41 R&D Credit (taxprov-1.0 · ADR-0021)",
          body: "Implemented as a pure stdlib-only exact integer-cent sidecar in src/omni_one/packs/tax_provision.py, Omni-One bridges GAAP Pre-Tax Book Income to Federal & State Taxable Income via Schedule M-1 permanent (+$15,000.00) and temporary (-$25,000.00) adjustments, applies the IRC §164 state tax deduction ($54,600.00), calculates the IRC §41 Alternative Simplified Credit (ASC 14% R&D Credit: $37,800.00), computes ASC 740 Deferred Tax Assets ($24,828.25) and Liabilities ($31,362.00) at enacted rates (21.00% Federal + 6.50% State [net 5.135%] = 26.135% Combined), reconciles statutory-to-effective tax rate with 0c residual, schedules IRC §6655 quarterly safe-harbor estimated payments, and emits a balanced 7-line CPA accrual journal — asserting 5-way algebraic conservation (m1_bridge_verified, provision_conservation_verified, etr_reconciliation_verified, quarterly_schedule_verified, journal_balanced all True, 0c drift) anchored to 15-leaf RFC-6962 Merkle root 81fb19a92aa68e3595a91b8afb4871ebf722e773c6ae2309c2e4efa1164935f7. On the seed=42 Tax Year 2026 demo (ESTIMATED_PAYMENT_DUE): Pre-Tax Book $850,000.00 -> M-1 Taxable $840,000.00 (Fed Taxable $785,400.00) -> Gross Current $219,534.00 - R&D Credit $37,800.00 = Net Current $181,734.00 + Net Deferred +$6,533.75 = Total Tax Provision $188,267.75 (ETR 22.15%, -399 bps vs statutory) -> Net Income After Tax $661,732.25; Safe Harbor $160,000.00 (4 x $40,000, Paid YTD $120,000.00 -> Q4 Cash Due $40,000.00); Balanced 7-line CPA GL $213,096.00 DR == CR (0c drift)."
        },
        {
          heading: "8-Engine Boardroom Governance & Merkle-of-Merkles Orchestrator (boardpack-1.0 · ADR-0021) + #board-studio",
          bullets: [
            "Live 8-Engine Composition & 4 Master Invariants (all_subengines_verified, governance_score_valid, merkle_chain_verified, strict_csp_html_verified all True): composes financial_statements (15/15), subscription_metrics (10/12), cash_runway (4/13), cap_table (8/12), debt_covenants (4/15), treasury_sweep (4/11), rev_rec (10/11), and intercompany_consolidation (8/11) -> Board Readiness Score 63 / 100 (Grade D · CRITICAL_GOVERNANCE_ALERT) with 9 Ranked Prioritized Board Resolutions (#1 Cure DSCR 0.99x / FCCR 0.83x breach across $1,180,000; #2 Eliminate $800,000 FDIC uninsured exposure & capture +$53,115/yr; #3 Prevent Day-3 cash squeeze via NET15; #4 Review founder 49.96% control governance)",
            "Depth-3 RFC-6962 Merkle-of-Merkles Master Root (8 leaves) & 28,093-byte Zero-CDN Strict-CSP HTML Packet: binds all 8 child engine commitments into master root cb9b0106d58c57649b55912dc191fbca6ec2ceb69522327e0f4688900ca704eb and renders a printable default-src 'none' Boardroom Packet with zero external network requests",
            "8th Live Zero-CDN Interactive Browser Studio (#board-studio): interactive 8-pillar governance scorecard & pure-JS FIPS 180-4 SHA-256 Merkle-of-Merkles Simulator right below #treasury-studio — click 3 boardroom presets (baseline_alert 63/100 D -> post_remediation 90/100 A -> series_b_ready 97/100 A) or flip any of 5 Board Resolution toggles to watch the 8 pillar bars, score gauge, resolution count, and live RFC-6962 depth-3 Master Root rehash instantaneously in-browser",
            "Omni-One v4.0.0 Platform Milestones: 60 MCP Tools Milestone (Core 6 · Proof 5 · Sidecars 37 · Domain 12 · 39 URIs [37 concrete incl. omni://shop/tax-provision & omni://shop/board-pack + 2 templates] · 4 prompts), 40 CLI Tabs Milestone (39 · tax-provision & 40 · board-pack), 27 Living Docs chapters, 42-engine benchmarks, 21 accepted ADRs (ADR-0001–0021), 43 pure sidecars, 4,684+ algebraic property proofs (3,104 in v3 across 24 engines), and @omni-one/sdk-ts v4.0.0 (47 typed endpoints · 396/396 offline checks PASS · 86/86 contract PASS · REGEN PASS)"
          ]
        }
      ],
      codeTitle: "Run ASC 740 Corporate Tax Provision & 8-Engine Merkle-of-Merkles Board Pack",
      codeLang: "bash",
      code: "# 1. ASC 740 Corporate Income Tax Provision, Schedule M-1 & IRC §41 R&D Credit (taxprov-1.0 · 0c drift)\nomni-one tax-provision --demo\n# -> Pre-Tax $850,000.00 -> M-1 Taxable $840,000.00 (Fed $785,400.00) · R&D Credit $37,800.00\n# -> Provision $188,267.75 (ETR 22.15% · -399 bps · 0c) · Q4 Safe Harbor Due $40,000.00 · GL $213,096.00 DR==CR\n\n# 2. 8-Engine Board Pack & Merkle-of-Merkles Orchestrator + Strict-CSP HTML (boardpack-1.0)\nomni-one board-pack --demo --html-out ./omni-board-pack.html\n# -> Score 63/100 (Grade D · CRITICAL_GOVERNANCE_ALERT) · 8/8 engines · 9 resolutions · 28,093B HTML\n# -> Master Root (8 leaves, depth 3): cb9b0106d58c57649b55912dc191fbca6ec2ceb69522327e0f4688900ca704eb"
    },
    {
      id: "lease-accounting-valuation-studio",
      num: "Doc 28",
      track: "Leases & Valuation",
      title: "28 · ASC 842 Lease Accounting, 5-Year DCF Valuation & Live #valuation-studio",
      readTime: "7 min read",
      sourcePath: "packs/lease_accounting.py · valuation_engine.py · #valuation-studio · ADR-0022",
      summary: "Automate FASB ASC 842 / IFRS 16 Operating & Finance Lease ROU/Liability schedules with free-rent abatement & escalations (Initial ROU $677,584.19, Liability $673,584.19 = $222,291.41 ST + $451,292.78 LT, Footnote Maturity Tie-Out $740,289.60 - $66,705.41 == $673,584.19, $709,449.81 balanced 14-line CPA GL, 0c drift); run institutional 5-Year CAPM/WACC DCF & 5-Methodology Comps Football Field valuations (WACC 12.48125%, PV UFCF $5,824,426.34, Gordon EV $22,239,234.44, Exit Multiple EV $26,915,641.18, Blended EV $24,577,437.81, Equity Value $24,847,437.81 [$1.4604/sh], Rule-of-40 50.00%, 0c drift); cross the HISTORIC 5,004+ Property Proofs Milestone; and simulate DCF & Football Field sensitivities live in #valuation-studio.",
      sections: [
        {
          heading: "FASB ASC 842 / IFRS 16 Lease Accounting, ROU Asset & Footnote Maturity Engine (lease842-1.0 · ADR-0022)",
          body: "Implemented as a pure stdlib-only exact integer-cent sidecar in src/omni_one/packs/lease_accounting.py, Omni-One generates full monthly Operating and Finance lease ROU Asset and Lease Liability schedules — accurately modeling rent-free abatement periods (where interest accretes onto liability), annual percentage escalations, Initial Direct Costs, and lease incentives — while proving 6-way exact 0c algebraic conservation (liability_conservation_verified, rou_conservation_verified, straight_line_verified, maturity_tieout_verified, liability_split_verified, journal_balanced all True, 0c drift) anchored to 7-leaf RFC-6962 lease842_merkle_root 024b1da38e8b88ff7ef756e5ef6b133ba6023df2801f7e8041e7bacff5f77707. On the 3-lease demo (ASC842_COMPLIANT: 2 Operating — LSE-WH-01 Dallas Warehouse 36m w/ 2m free-rent + 3% escalations & LSE-HQ-02 HQ Studio 24m; 1 Finance — LSE-EQ-03 Automated Packaging 36m): Total Initial ROU Asset $677,584.19 | Total Initial Lease Liability $673,584.19 (Short-Term <=12m $222,291.41 + Long-Term >12m $451,292.78 == $673,584.19, 0c drift) | ASC 842-20-50-6 Footnote Maturity Tie-Out: Total Undiscounted $740,289.60 - Imputed Interest $66,705.41 == $673,584.19 (0c drift; Weighted-Avg Term 32.58 mo / IBR 6.52%) | Period-1 Expense $23,826.10 vs Cash $11,700.00 (LSE-WH-01 free-rent liability accretion +$2,081.58 M1 / +$2,093.03 M2) | Balanced 14-line CPA Journal $709,449.81 DR == CR (0c drift)."
        },
        {
          heading: "5-Year CAPM/WACC DCF, EV-to-Equity Bridge & Comps Valuation Engine (valuation-1.0 · ADR-0022) + #valuation-studio",
          bullets: [
            "CAPM/WACC Dual DCF, EV Bridge, Rule-of-40 & 4-Way Invariants (ufcf_conservation_verified, dcf_conservation_verified, ev_bridge_verified, sensitivity_monotonicity_verified all True, 0c drift, 13-leaf RFC-6962 valuation_merkle_root 50241a2b768467154e9667af693b409d606e4ea61ede70ff3a7c5e2954b3f514): on the demo (TERMINAL_VALUE_HEAVY): CAPM WACC 12.48125% (Ke 13.625%, After-Tax Kd 6.00%, 85/15 weights) | PV Explicit 5-Yr UFCF $5,824,426.34 | Gordon EV (3.00% g) $22,239,234.44 ($1.3229/sh) | Exit Multiple EV (9.0x Y5 EBITDA) $26,915,641.18 ($1.5978/sh) | Blended DCF EV $24,577,437.81 (TV 76.30%) | EV-to-Equity Bridge (Debt $1,180,000.00, Cash $1,450,000.00, Net Cash +$270,000.00) -> Blended Equity Value $24,847,437.81 ($1.4604/sh across 17,014,513 FD shares) | Rule-of-40 50.00% (RULE_OF_40_OUTPERFORMER) | Composite 60/40 Football Field EV $16.58M – $19.68M – $23.50M ($5.40M – $30.51M full span)",
            "9th Live Zero-CDN Interactive Browser Studio (#valuation-studio): live 5-Year CAPM/WACC DCF & Comps Football Field Simulator right below #board-studio — switch 3 presets (base_case matching exact Python $24.58M EV / $24.85M Equity / $1.4604/sh -> bull_strategic $35M+ / $2.07/sh -> bear_rate_hike WACC compression) or drag 4 sliders (WACC 8–18%, Terminal Growth g 1–4.5%, Exit Multiple 5–15x, Net Cash/Debt -$5M..+$5M) to update the inline SVG #valuation-svg (5-Method Valuation Football Field + live 3×3 WACC × Growth Sensitivity Heatmap) with 0c drift",
            "Omni-One v4.1.0 Historic Platform Milestones: HISTORIC 5,004+ Algebraic Property Proofs Milestone (3,424 in v3 across 26 engines!), 62 MCP Tools (Core 6 · Proof 5 · Sidecars 39 · Domain 12 · 41 URIs [39 concrete incl. omni://shop/lease-accounting & omni://shop/valuation + 2 templates] · 4 prompts), 42 CLI Workbench Tabs (41 · lease-accounting & 42 · valuation), 28 Living Docs chapters, 44-engine benchmarks, 22 accepted ADRs (ADR-0001–0022), 45 pure sidecars, 9 Live Zero-CDN Interactive Browser Studios + 2 Executive PWAs, and @omni-one/sdk-ts v4.1.0 (49 typed endpoints · 432/432 offline checks PASS · 86/86 contract PASS · REGEN PASS)"
          ]
        }
      ],
      codeTitle: "Run ASC 842 Lease Accounting & 5-Year CAPM/WACC DCF Valuation Engine",
      codeLang: "bash",
      code: "# 1. FASB ASC 842 / IFRS 16 Lease Accounting, ROU & Footnote Maturity Engine (lease842-1.0 · 0c drift)\nomni-one lease-accounting --demo\n# -> ASC842_COMPLIANT · 3 leases (2 Op, 1 Fin) · ROU $677,584.19 · Liab $673,584.19 (ST $222,291.41 + LT $451,292.78)\n# -> Footnote $740,289.60 - $66,705.41 == $673,584.19 · P1 Exp $23,826.10 · CPA GL $709,449.81 DR==CR (0c)\n\n# 2. 5-Year CAPM/WACC DCF, EV Bridge & Comps Football Field Valuation Engine (valuation-1.0 · 0c drift)\nomni-one valuation --demo\n# -> WACC 12.48125% · PV UFCF $5,824,426.34 · Gordon $22.24M · Exit $26.92M · Blended EV $24,577,437.81\n# -> Equity Value $24,847,437.81 ($1.4604/sh across 17,014,513 FD) · Rule-of-40 50.00% (OUTPERFORMER)"
    }
  ];

  /** 4 Real Verbatim Source Code Gems from src/omni_one/ */
  var CODE_GEMS = [
    {
      id: "proof",
      file: "src/omni_one/core/proof.py",
      lines: "L42–L98",
      badge: "RFC-8785 JCS + RFC-6962",
      title: "Cross-Language Bit-Exact Merkle Hashing",
      why: "Python's json.dumps serializes 274.0 as '274.0', while JavaScript's JSON.stringify emits '274'. Normalizing whole floats before hashing plus applying RFC-6962 0x00 leaf / 0x01 node domain separation guarantees bit-for-bit SHA-256 parity between Python CLI and offline browser verifiers.",
      code: "def _jcs_normalize(obj: Any) -> Any:\n    \"\"\"RFC-8785 (JCS) normalization so Python and JS hash identically.\"\"\"\n    if isinstance(obj, bool) or obj is None:\n        return obj\n    if isinstance(obj, float):\n        if obj == 0.0:\n            return 0\n        if obj.is_integer() and abs(obj) < 1e15:\n            return int(obj)\n        return obj\n    if isinstance(obj, dict):\n        return {str(k): _jcs_normalize(v) for k, v in obj.items()}\n    if isinstance(obj, (list, tuple)):\n        return [_jcs_normalize(v) for v in obj]\n    return obj\n\ndef hash_leaf(data: bytes | str) -> str:\n    \"\"\"Domain-separated Merkle leaf: SHA-256(0x00 || payload).\"\"\"\n    raw = data.encode(\"utf-8\") if isinstance(data, str) else data\n    return hashlib.sha256(b\"\\x00\" + raw).hexdigest()\n\ndef hash_node(left_hex: str, right_hex: str) -> str:\n    \"\"\"Domain-separated internal node: SHA-256(0x01 || left || right).\"\"\"\n    return hashlib.sha256(\n        b\"\\x01\" + bytes.fromhex(left_hex) + bytes.fromhex(right_hex)\n    ).hexdigest()"
    },
    {
      id: "tax",
      file: "src/omni_one/packs/tax_cash_reserve.py",
      lines: "L74–L118",
      badge: "Pure Sidecar Rule",
      title: "Deterministic Tax Vault & Safe-to-Spend Cash",
      why: "Never mutates build_daily_close(). Consumes the sealed close payload as read-only input, clamps rates defensively, separates IRS quarterly projections from immediate restock PO reserves, and cites exact inventory lines.",
      code: "def compute_tax_cash_reserve(\n    close: dict[str, Any],\n    *,\n    sales_tax_rate_pct: float = 0.0,\n    income_tax_rate_pct: float = 25.0,\n    period_days: int = 7,\n    today: date | None = None,\n) -> dict[str, Any]:\n    kpis = close.get(\"kpis\") or {}\n    gmv = float(kpis.get(\"gmv\", 0.0) or 0.0)\n    true_profit = float(kpis.get(\"true_profit\", 0.0) or 0.0)\n\n    sales_escrow = round(max(0.0, gmv) * _clamp(sales_tax_rate_pct, 0.0, 25.0) / 100.0, 2)\n    income_reserve = round(max(0.0, true_profit) * _clamp(income_tax_rate_pct, 0.0, 60.0) / 100.0, 2)\n    total_tax = round(sales_escrow + income_reserve, 2)\n    urgent_restock, cites = _compute_urgent_reorder_reserve(close)\n\n    safe_to_spend = round(true_profit - total_tax - urgent_restock, 2)\n    return {\n        \"total_tax_reserve_usd\": total_tax,\n        \"urgent_reorder_reserve_usd\": urgent_restock,\n        \"safe_to_spend_from_period_usd\": safe_to_spend,\n        \"deterministic\": True,\n    }"
    },
    {
      id: "checklist",
      file: "src/omni_one/packs/action_checklist.py",
      lines: "L70–L110",
      badge: "Lock-Free Atomic JSON",
      title: "Deterministic Action IDs Across Consecutive Closes",
      why: "Prevents stateless morning nagging without touching DuckDB locks. Every action hashes its category, title, and [file:line] citation into a stable chk_* ID persisted via atomic temp-file + POSIX os.replace().",
      code: "def _add(\n    cat: str,\n    priority: str,\n    title: str,\n    citation: str,\n    impact_usd: float,\n    detail: str = \"\",\n) -> None:\n    iid = _make_item_id(cat, title, citation)  # deterministic chk_<cat>_<sha8>\n    if iid in seen_ids:\n        return\n    seen_ids.add(iid)\n    items.append({\n        \"item_id\": iid,\n        \"category\": cat,\n        \"priority\": priority,\n        \"title\": title,\n        \"citation\": citation,\n        \"impact_usd\": round(max(0.0, float(impact_usd or 0.0)), 2),\n        \"status\": \"open\",\n        \"done_at\": None,\n    })"
    },
    {
      id: "mcp",
      file: "src/omni_one/mcp/ · cli_commands/ · api/routes/ · sdk/",
      lines: "Quad-Facade v4.1",
      badge: "62 Tools · 41 URIs · ADR-0022",
      title: "Quad-Facade Architecture & MCP v4.1 (62 Tools · 41 URIs)",
      why: "Omni-One's Quad-Facade Modular Architecture (mapped in root ARCHITECTURE.md) spans all 4 surfaces: MCP (mcp_server.py -> mcp/), CLI (cli.py -> cli_commands/, 6.6 ms), REST API (api/ops.py -> api/routes/, ADR-0009), and Python SDK (client.py -> sdk/, 6.0 ms, 0 # type: ignore, ADR-0011..0022). Redirects stdout to stderr during tool dispatch and serves 39 concrete MCP URIs (+ 2 URI templates = 41 URIs) including omni://shop/lease-accounting, omni://shop/valuation, omni://shop/tax-provision, and omni://shop/board-pack.",
      code: "with contextlib.redirect_stdout(sys.stderr):\n    result = handler(arguments)\n\n# Modular MCP v4.1 Resource URI Dispatcher (39 concrete + 2 templates = 41 URIs · 62 Tools)\nRESOURCES = [\n    {\"uri\": \"omni://shop/lease-accounting\",  \"mimeType\": \"application/json\"},\n    {\"uri\": \"omni://shop/valuation\",         \"mimeType\": \"application/json\"},\n    {\"uri\": \"omni://shop/tax-provision\",     \"mimeType\": \"application/json\"},\n    {\"uri\": \"omni://shop/board-pack\",        \"mimeType\": \"application/json\"},\n    {\"uri\": \"omni://shop/treasury-sweep\",    \"mimeType\": \"application/json\"},\n    {\"uri\": \"omni://shop/inventory-costing\", \"mimeType\": \"application/json\"},\n    {\"uri\": \"omni://shop/debt-covenants\",    \"mimeType\": \"application/json\"},\n    {\"uri\": \"omni://shop/rev-rec\",           \"mimeType\": \"application/json\"},\n    {\"uri\": \"omni://shop/cap-table\",         \"mimeType\": \"application/json\"},\n    {\"uri\": \"omni://shop/intercompany\",      \"mimeType\": \"application/json\"},\n    {\"uri\": \"omni://shop/payroll\",           \"mimeType\": \"application/json\"},\n    {\"uri\": \"omni://shop/shipping-audit\",    \"mimeType\": \"application/json\"},\n    {\"uri\": \"omni://shop/budget-variance\",   \"mimeType\": \"application/json\"},\n    {\"uri\": \"omni://shop/suppliers\",         \"mimeType\": \"application/json\"},\n    {\"uri\": \"omni://shop/ar-aging\",          \"mimeType\": \"application/json\"},\n    {\"uri\": \"omni://shop/promo-audit\",       \"mimeType\": \"application/json\"},\n    {\"uri\": \"omni://shop/statements\",        \"mimeType\": \"application/json\"},\n    {\"uri\": \"omni://shop/rebalance\",         \"mimeType\": \"application/json\"},\n    {\"uri\": \"omni://shop/payouts\",           \"mimeType\": \"application/json\"},\n    {\"uri\": \"omni://shop/chargebacks\",       \"mimeType\": \"application/json\"},\n    {\"uri\": \"omni://shop/subscriptions\",     \"mimeType\": \"application/json\"},\n    {\"uri\": \"omni://shop/nexus\",             \"mimeType\": \"application/json\"},\n    {\"uri\": \"omni://shop/cfo-brief\",         \"mimeType\": \"application/json\"},\n    {\"uri\": \"omni://shop/ad-roas\",           \"mimeType\": \"application/json\"},\n    {\"uri\": \"omni://shop/latest\",            \"mimeType\": \"application/json\"},\n    {\"uri\": \"omni://shop/tax-reserve\",       \"mimeType\": \"application/json\"},\n    {\"uri\": \"omni://shop/ledger\",            \"mimeType\": \"application/json\"},\n    {\"uri\": \"omni://shop/audit-manifest\",    \"mimeType\": \"application/json\"},\n    {\"uri\": \"omni://shop/sentinel\",          \"mimeType\": \"application/json\"},\n    {\"uri\": \"omni://shop/fee-audit\",         \"mimeType\": \"application/json\"},\n    {\"uri\": \"omni://portfolio/consolidated\", \"mimeType\": \"application/json\"},\n    {\"uri\": \"omni://shop/runway\",            \"mimeType\": \"application/json\"},\n    {\"uri\": \"omni://shop/cohorts\",           \"mimeType\": \"application/json\"},\n    {\"uri\": \"omni://shop/tax-season\",        \"mimeType\": \"application/json\"},\n    {\"uri\": \"omni://shop/pricing\",           \"mimeType\": \"application/json\"},\n    {\"uri\": \"omni://shop/landed-cost\",       \"mimeType\": \"application/json\"},\n    {\"uri\": \"omni://shop/dead-stock\",        \"mimeType\": \"application/json\"},\n    {\"uri\": \"omni://shop/checklist\",         \"mimeType\": \"application/json\"},\n    {\"uri\": \"omni://vcp/spec\",               \"mimeType\": \"text/markdown\"},\n]\n# Prompt contract: quote deterministic tool/resource outputs verbatim;\n# never recompute ASC 842 leases, CAPM/WACC DCF valuations, ASC 740 taxes, or Merkle roots inside the LLM."
    }
  ];

  var MCP_TOOLS = [
    { name: "seller_close", cat: "core", desc: "Full 8-artifact daily close + VCP v1 proof" },
    { name: "seller_briefing", cat: "core", desc: "Executive morning summary & KPIs" },
    { name: "seller_scenarios", cat: "core", desc: "What-If lever simulation & sensitivity" },
    { name: "seller_operations", cat: "core", desc: "Replies, reorders & supplier PO drafts" },
    { name: "simulate_profit", cat: "core", desc: "Price lift / COGS / shipping margin model" },
    { name: "auto", cat: "core", desc: "Auto-sniff messy folder & run matching closes" },
    { name: "verify_close", cat: "proof", desc: "Verify inputs_root, evidence_root & hash chain" },
    { name: "prove_claim", cat: "proof", desc: "Export O(log N) zero-PII selective disclosure" },
    { name: "close_history", cat: "proof", desc: "Longitudinal shop close chain & verification" },
    { name: "diff_closes", cat: "proof", desc: "Profit Variance Bridge, SKU movers & VCP chain audit" },
    { name: "audit_packet", cat: "proof", desc: "Build 13-file self-verifying CPA/SBA Audit Packet + verify.py" },
    { name: "tax_cash_reserve", cat: "sidecar", desc: "Safe-to-Spend cash, tax vault & IRS due date" },
    { name: "accounting_ledger", cat: "sidecar", desc: "Balanced double-entry GL for QuickBooks, Xero & Beancount" },
    { name: "fx_normalize", cat: "sidecar", desc: "12-currency exact Decimal FX normalization & 5-point sensitivity" },
    { name: "margin_sentinel", cat: "sidecar", desc: "MAD/IQR/OLS longitudinal drift & 6 dollar-quantified detectors" },
    { name: "notify_payload", cat: "sidecar", desc: "Zero-network Slack, Discord, MS Teams v1.4 & Email digests" },
    { name: "fee_audit", cat: "sidecar", desc: "8-channel exact Decimal fee schedule auditor & cited dispute tickets" },
    { name: "portfolio_consolidate", cat: "sidecar", desc: "Multi-shop cross-border FX consolidation, intercompany eliminations & RFC-6962 Merkle root" },
    { name: "cash_runway", cat: "sidecar", desc: "Exact-cent 30/60/90d working-capital runway, payout lags & 4-term supplier lift" },
    { name: "cohort_ltv", cat: "sidecar", desc: "Zero-PII SHA-256 customer cohort retention, 6 RFM segments, LTV:CAC & win-back queue" },
    { name: "tax_season", cat: "sidecar", desc: "IRS Form 1099-K <-> Schedule C Line 1-31 bridge, CP2000 audit & 4x Form 1040-ES vouchers" },
    { name: "pricing_optimizer", cat: "sidecar", desc: "Decimal break-even floors, Lerner charm prices & shipping-amortized 2/3-pack bundles" },
    { name: "landed_cost", cat: "sidecar", desc: "Exact 0c Hamilton landed-cost apportionment, 8 HTS categories & +10%/+25%/+50% tariff stress tests" },
    { name: "dead_stock", cat: "sidecar", desc: "Exact-cent dead-stock aging, carrying bleed & 5-tier cash-positive liquidation markdown planner" },
    { name: "ad_roas", cat: "sidecar", desc: "Multi-channel Ad-Spend POAS, Break-Even ROAS (1.82x), 4-tier stop-loss & Hamilton zero-sum reallocation" },
    { name: "cfo_brief", cat: "sidecar", desc: "10-engine Autonomous CFO Decision Brief Orchestrator with RFC-6962 cfo_brief_merkle_root & strict-CSP HTML" },
    { name: "subscriptions", cat: "sidecar", desc: "Exact-cent Subscription MRR waterfall (mrr_conservation_verified), NRR/GRR, Quick Ratio & dunning queue" },
    { name: "nexus", cat: "sidecar", desc: "51-jurisdiction US economic sales-tax nexus monitor (50 states + DC), Wayfair thresholds & exposure" },
    { name: "payouts", cat: "sidecar", desc: "Multi-processor payout <-> bank settlement reconciler (0c drift) & balanced CPA clearing journal ($23,164.25)" },
    { name: "chargebacks", cat: "sidecar", desc: "Visa VAMP / Mastercard ECP chargeback shield, $540.00 dispute recovery & SHA-256 PII-redacted return fraud" },
    { name: "statements", cat: "sidecar", desc: "4-way exact-cent tied-out US GAAP 3-Statement Package (P&L, Indirect Cash Flow, Balance Sheet), Lender Ratios & strict-CSP HTML" },
    { name: "rebalance", cat: "sidecar", desc: "Multi-warehouse safety-stock & strictly profitable inter-warehouse transfer planner (0-unit & 0c conservation · 20.20x ROI)" },
    { name: "ar_aging", cat: "sidecar", desc: "B2B Wholesale AR Aging & ASC 326 CECL Credit Shield (5 buckets, $51,800 AR, $4,852.75 reserve, 32.4d DSO, 3 blocks, 0c drift)" },
    { name: "promo_audit", cat: "sidecar", desc: "Promo, Coupon & Discount-Stacking Margin Auditor (signed Hamilton split, $763.93/30d saved, VIP40 leak & stacking defense, 0c drift)" },
    { name: "budget_variance", cat: "sidecar", desc: "FP&A Budget-vs-Actuals, Price/Volume Variance Decomposition & Full-Year Reforecast (+$64,850 Rev = Vol +$123k + Price -$58.15k, FY NI $154,971.60, 3-way 0c drift)" },
    { name: "suppliers", cat: "sidecar", desc: "Supplier OTIF Scorecard & Cost-Creep Auditor (78.57% OTIF, $1,156.50 overcharge + $988.90 defects = $2,145.40 recoverable, A–F grades, 0c drift)" },
    { name: "payroll", cat: "sidecar", desc: "Employer Payroll Burden, YTD FICA SS ($168.6k) & FUTA ($7k) Wage Caps, Marginal Commissions + Clawbacks, LER (9.33) & Balanced Accrual GL ($42,543.86 · 0c drift)" },
    { name: "shipping_audit", cat: "sidecar", desc: "Parcel Shipping Carrier DIM-Weight (ROUND_CEILING) & GSR Invoice Auditor ($149.60 claimable refunds + $55.50 DIM/rate savings = $205.10 / 38.19% recoverable · 0c drift)" },
    { name: "cap_table", cat: "sidecar", desc: "Startup Cap Table, SAFE/Convertible Note Dilution & Exit Waterfall Simulator (exact rational fixed-point, 17,014,513 FD, 10,000 bps, Founders 49.96%, $20M Exit $11.10M · 0c drift)" },
    { name: "intercompany", cat: "sidecar", desc: "Multi-Entity Intercompany Consolidation, ASC 830 FX CTA (+$7,400), 6 Balanced Eliminations ($129,550 DR == CR) & 1190 Suspense Isolation ($762,800 BS · 0c drift)" },
    { name: "debt_covenants", cat: "sidecar", desc: "Debt Schedule, Bank Covenants & SOFR Rate-Shock Stress Engine ($1.18M debt, RBF 40.62% true APR, DSCR 0.99x COVENANT_BREACH, -$127.9k cushion, $52,804.83 GL · 0c drift)" },
    { name: "rev_rec", cat: "sidecar", desc: "ASC 606 Revenue Recognition & 25-Mo Deferred Revenue Waterfall (Net TCV $112k, End Deferred $80.4k = $60.4k ST + $20k LT, 8% breakage, $31,100.00 GL · 0c drift)" },
    { name: "treasury_sweep", cat: "sidecar", desc: "Corporate Treasury FDIC Sweep & US T-Bill Yield Ladder Optimizer ($1.45M cash, $800k -> $0 uninsured, APY 0.37% -> 4.03% / 4.45% TEY, +$53,114.92/yr gross, $5,421.90/yr CA tax saved, $1.25M GL · 0c drift)" },
    { name: "inventory_costing", cat: "sidecar", desc: "ASC 330 Perpetual Inventory Costing (FIFO/LIFO/WAVG) & LCNRV Valuation Auditor ($40,060 GAFS, FIFO $23,700 / LIFO $25,595 / WAVG $24,607.37, $1,895 LIFO reserve, $1,200 LCNRV, $24,900 GL · 0c drift)" },
    { name: "tax_provision", cat: "sidecar", desc: "ASC 740 Corporate Income Tax Provision, Schedule M-1 Bridge ($850k -> $840k), IRC §41 ASC 14% R&D Credit ($37,800), DTA/DTL, 22.15% ETR ($188,267.75), IRC §6655 Q4 Due ($40k) & $213,096 GL · 0c drift" },
    { name: "board_pack", cat: "sidecar", desc: "8-Engine Boardroom Governance & Merkle-of-Merkles Orchestrator (Score 63/100 Grade D, 9 ranked Board Resolutions, depth-3 master root cb9b0106d58c... & 28,093B strict-CSP HTML)" },
    { name: "lease_accounting", cat: "sidecar", desc: "FASB ASC 842 / IFRS 16 Lease Accounting, ROU ($677,584.19), Liability ($673,584.19 = $222.3k ST + $451.3k LT), Footnote Maturity ($740.3k - $66.7k) & $709,449.81 CPA GL · 0c drift" },
    { name: "valuation", cat: "sidecar", desc: "5-Year CAPM/WACC DCF & Comps Football Field Valuation (WACC 12.48125%, Blended EV $24.58M, Equity $24.85M [$1.4604/sh], Rule-of-40 50.0%, 3x3 monotonic matrix · 0c drift)" },
    { name: "morning_digest", cat: "sidecar", desc: "Render printable zero-CDN morning_brief.html" },
    { name: "action_checklist", cat: "sidecar", desc: "List, sync & mark persistent Done-List actions" },
    { name: "cashflow_close", cat: "domain", desc: "13-week cash runway & payout lag audit" },
    { name: "returns_close", cat: "domain", desc: "Refund root-cause & return-rate leak detection" },
    { name: "forecast_close", cat: "domain", desc: "SKU velocity & stockout horizon forecasting" },
    { name: "revops_close", cat: "domain", desc: "Cohort retention, LTV & channel attribution" },
    { name: "ops_close", cat: "domain", desc: "Fulfillment SLA & carrier exception close" },
    { name: "reputation_close", cat: "domain", desc: "Review sentiment & high-impact reply triage" },
    { name: "rollup_close", cat: "domain", desc: "Multi-shop fractional CFO portfolio rollup" },
    { name: "micro_close", cat: "domain", desc: "Solo maker & local food/craft daily close" },
    { name: "pipeline_close", cat: "domain", desc: "Streaming high-velocity transaction close" },
    { name: "vision_close", cat: "domain", desc: "Offline Tesseract OCR receipt & invoice close" },
    { name: "pipeline_analyze", cat: "domain", desc: "Statistical & anomaly detection pipeline" },
    { name: "vision_analyze", cat: "domain", desc: "Extract structured line items from invoice photo" }
  ];

  var dataApi = {
    PERSONAS: PERSONAS,
    ONBOARD_TRACKS: ONBOARD_TRACKS,
    DOCS_CHAPTERS: DOCS_CHAPTERS,
    CODE_GEMS: CODE_GEMS,
    MCP_TOOLS: MCP_TOOLS
  };

  if (typeof module !== "undefined" && module.exports) {
    module.exports = dataApi;
  } else {
    rootScope.OmniDocsData = dataApi;
  }
})(typeof window !== "undefined" ? window : globalThis);
