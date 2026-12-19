// Example output is bundled locally. This page never executes the commands.
(function () {
  "use strict";

  var SESSIONS = {
    onboard: {
      cmd: "omni-one onboard",
      output:
        '<span class="hl-dim"># 60-second guided setup — inbox, verified close &amp; visual brief</span>\n' +
        '<span class="hl-ok">✓</span> Workspace ready: <span class="hl-key">~/omni-one-shop/inbox/</span>\n' +
        '<span class="hl-ok">✓</span> Golden close verified · GMV <span class="hl-ok">$274.00</span> · True Profit <span class="hl-ok">$169.09 (61.7%)</span>\n' +
        '<span class="hl-ok">✓</span> Tax Vault (25%): <span class="hl-key">Move $42.27 to Tax Sub-Account today</span>\n' +
        '<span class="hl-ok">✓</span> Urgent Restock: <span class="hl-key">Tote Bag Handmade ×10 ($40.00)</span> → Safe to Spend: <span class="hl-ok">$86.82</span>\n' +
        '<span class="hl-ok">✓</span> VCP v1 Proof sealed · root <span class="hl-dim">17a06db4ea1f…9f4eb2</span> (44 claims)\n' +
        '<span class="hl-ok">✓</span> Wrote 8 artifacts including <span class="hl-key">morning_brief.html</span> (26.9 KB · 0.636ms)'
    },
    mcp: {
      cmd: "omni-one mcp install --client claude",
      output:
        '<span class="hl-dim"># Atomic config install (.bak backup) + modular src/omni_one/mcp/ v4.1.0 stdio handshake (62 Tools · 41 URIs)</span>\n' +
        '<span class="hl-ok">✓</span> Installed server <span class="hl-key">omni-one</span> into Claude Desktop config\n' +
        '<span class="hl-dim">$ omni-one mcp inspect</span>\n' +
        '<span class="hl-ok">✓</span> Inspector: <span class="hl-ok">PASS</span> · 62 tools · 41 URIs (incl. <span class="hl-key">omni://shop/lease-accounting</span> &amp; <span class="hl-key">omni://shop/valuation</span>) · 4 prompts\n\n' +
        '<span class="hl-dim">→ resources/read</span> {"uri": "<span class="hl-key">omni://shop/valuation</span>"}\n' +
        '<span class="hl-dim">←</span> {"schema_version": "<span class="hl-ok">valuation-1.0</span>", "wacc_pct": <span class="hl-key">12.48125</span>, "blended_ev_usd": <span class="hl-ok">24577437.81</span>, "blended_equity_usd": <span class="hl-ok">24847437.81</span>,\n' +
        '   "implied_share_price_usd": <span class="hl-ok">1.4604</span>, "rule_of_40_pct": <span class="hl-ok">50.0</span>, "dcf_conservation_verified": <span class="hl-ok">true</span>, "ev_bridge_verified": <span class="hl-ok">true</span>}'
    },
    prove: {
      cmd: "omni-one prove ./close_today --claim kpi:true_profit --out lender_cert",
      output:
        '<span class="hl-dim"># O(log N) selective-disclosure proof — PII &amp; supplier costs redacted</span>\n' +
        '<span class="hl-ok">PROOF ISSUED</span> claim=<span class="hl-key">kpi:true_profit</span> · value=<span class="hl-ok">169.09</span> · merkle_depth=<span class="hl-ok">6</span>\n' +
        '  leaf_hash:     <span class="hl-dim">32d9823516903b3109cef33ca9b304bc…2cbca1c</span>\n' +
        '  evidence_root: <span class="hl-ok">17a06db4ea1faa22e337092876047181…f9f4eb2</span>\n' +
        '  redacted:      <span class="hl-dim">[customer_names, customer_dms, reviews, supplier_pricing]</span>\n' +
        '<span class="hl-ok">✓</span> Wrote <span class="hl-key">lender_cert.json</span> + offline <span class="hl-key">lender_cert.html</span>'
    },
    watch: {
      cmd: "omni-one watch ./inbox --out ./closes --interval 5",
      output:
        '<span class="hl-dim"># Debounced drop-folder daemon — ignores .crdownload/.part, blocks escapes</span>\n' +
        '<span class="hl-ok">●</span> Watching <span class="hl-key">./inbox</span> (SHA-256 folder state polling · debounce 2.0s)\n' +
        '<span class="hl-dim">[08:02:14]</span> Detected <span class="hl-key">shopify_orders_today.csv</span> + <span class="hl-key">etsy_ledger.csv</span>\n' +
        '<span class="hl-ok">[08:02:16]</span> Close completed in <span class="hl-ok">205.9ms</span> · chain_hash linked\n' +
        '<span class="hl-ok">[08:02:16]</span> Atomic snapshot updated → <span class="hl-key">omni://shop/latest</span>, <span class="hl-key">omni://shop/lease-accounting</span>, <span class="hl-key">omni://shop/valuation</span> &amp; <span class="hl-key">omni://shop/board-pack</span>'
    },
    ledger: {
      cmd: "omni-one ledger --demo --format beancount",
      output:
        '<span class="hl-dim">; Balanced Double-Entry GL · --format qbo | xero | beancount (Decimal exact)</span>\n' +
        '<span class="hl-ok">✓</span> Journal <span class="hl-key">JE-20261217-33e026c7</span> · Balanced: <span class="hl-ok">TRUE</span> · Debits <span class="hl-ok">$380.47</span> == Credits <span class="hl-ok">$380.47</span>\n' +
        '<span class="hl-dim">  evidence_root: "17a06db4ea1faa22e337092876047181…f9f4eb2"</span>\n' +
        '  Assets:MarketplaceClearing           <span class="hl-ok">233.29 USD</span>  <span class="hl-dim">; [close:kpis]</span>\n' +
        '  Expenses:PlatformAndPaymentFees       <span class="hl-key">16.71 USD</span>  <span class="hl-dim">; [close:kpis]</span>\n' +
        '  Expenses:OutboundShipping             <span class="hl-key">24.00 USD</span>  <span class="hl-dim">; [close:kpis]</span>\n' +
        '  Income:GrossMerchandiseSales        <span class="hl-ok">-274.00 USD</span>  <span class="hl-dim">; [close:kpis]</span>\n' +
        '  Expenses:CostOfGoodsSold              <span class="hl-key">64.20 USD</span>  <span class="hl-dim">; Assets:Inventory -64.20</span>\n' +
        '  Assets:TaxReserveVault                <span class="hl-ok">42.27 USD</span>  <span class="hl-dim">; Liabilities:EstimatedIncomeTax -42.27</span>\n' +
        '<span class="hl-ok">✓</span> Ready for <span class="hl-key">QuickBooks Online CSV</span> · <span class="hl-key">Xero Manual Journal</span> · <span class="hl-key">Beancount</span>'
    },
    diff: {
      cmd: "omni-one diff --demo",
      output:
        '<span class="hl-dim"># git diff for financial closes — Profit Variance Bridge + VCP Chain Audit</span>\n' +
        '<span class="hl-ok">OMNI-ONE CLOSE DIFF</span> · <span class="hl-key">2026-10-10 → 2026-10-11</span> · <span class="hl-ok">CHAIN_INTACT</span>\n' +
        '  Starting True Profit:   <span class="hl-dim">$169.09</span>   (61.71% margin · 8 orders)\n' +
        '  + GMV Change:           <span class="hl-ok">+$149.00</span>  |  - Fees: <span class="hl-key">-$7.44</span>  |  - Ship: <span class="hl-key">-$15.00</span>  |  - COGS: <span class="hl-key">-$41.90</span>\n' +
        '  = Ending True Profit:   <span class="hl-ok">$253.75</span>   (<span class="hl-ok">+$84.66</span>, <span class="hl-key">-172 bps</span> · bridge residual <span class="hl-ok">$0.00</span>)\n' +
        '  SKU Movers:  <span class="hl-ok">+Ceramic Mug +$64.21</span> · <span class="hl-ok">+Tote Bag +$36.08</span> · <span class="hl-key">-Knitted Scarf -$15.63</span>\n' +
        '  Reorders:    +Urgent <span class="hl-key">Ceramic Mug</span> · -Resolved <span class="hl-ok">Tote Bag Handmade</span> · Replies <span class="hl-ok">-1</span>\n' +
        '<span class="hl-ok">✓</span> VCP Chain: <span class="hl-ok">CHAIN_INTACT</span> (roots <span class="hl-dim">17a06db4ea1faa22 → 331a4f732c8be2a0</span>)'
    },
    "audit-packet": {
      cmd: "omni-one audit-packet --demo --out ./audit_packet --zip ./audit_packet.zip",
      output:
        '<span class="hl-dim"># 13-file Self-Verifying CPA &amp; SBA-Lender Audit Packet (ADR-0005 · reproducible .zip)</span>\n' +
        '<span class="hl-ok">OMNI-ONE AUDIT PACKET</span> · <span class="hl-key">omni-audit-packet-1.0</span> · <span class="hl-ok">12 files + manifest.json</span>\n' +
        '  packet_merkle_root: <span class="hl-ok">2208de6d1869ff18bde8ceedacda6f28…0c640a6c</span>\n' +
        '  Double-Entry GL:    <span class="hl-ok">BALANCED</span> · Debits <span class="hl-ok">$380.47</span> == Credits <span class="hl-ok">$380.47</span> (qbo · xero · beancount)\n' +
        '  Disclosed Claim:    <span class="hl-key">kpi:true_profit</span> · <span class="hl-dim">certificate.html + disclosure_proof.json</span>\n' +
        '  Offline Browser:    <span class="hl-ok">web/accountant/</span> verifies folder RFC-6962 root + per-file SHA-256 on <span class="hl-dim">file://</span>\n' +
        '<span class="hl-dim">$ python3 ./audit_packet/verify.py   # ZERO Omni-One installation (stdlib only)</span>\n' +
        '<span class="hl-ok">✓ VERIFIED (5/5 layers)</span> Manifest · Packet Merkle · VCP · Disclosure · GL Balance'
    },
    fx: {
      cmd: "omni-one fx --demo --base EUR --components gmv=EUR,fees=EUR,shipping=GBP,cogs=CNY",
      output:
        '<span class="hl-dim"># 12-Currency Exact Decimal FX Normalization + 5-Point Sensitivity Matrix (fx-1.0)</span>\n' +
        '<span class="hl-ok">FX NORMALIZED (EUR)</span> · <span class="hl-key">mixed_cross_border</span> · <span class="hl-dim">USD EUR GBP CAD AUD JPY CNY CHF MXN SEK NZD SGD</span>\n' +
        '  GMV        EUR 274.00  <span class="hl-dim">@ 1.00000000</span> → <span class="hl-ok">€274.00</span>  <span class="hl-dim">[fx:EUR->EUR@1.00000000]</span>\n' +
        '  Fees       EUR  16.71  <span class="hl-dim">@ 1.00000000</span> → <span class="hl-key">€16.71</span>   <span class="hl-dim">[fx:EUR->EUR@1.00000000]</span>\n' +
        '  Shipping   GBP  24.00  <span class="hl-dim">@ 1.17050691</span> → <span class="hl-key">€28.09</span>   <span class="hl-dim">[fx:GBP->EUR@1.17050691]</span>\n' +
        '  COGS       CNY  64.20  <span class="hl-dim">@ 0.12718894</span> →  <span class="hl-key">€8.17</span>   <span class="hl-dim">[fx:CNY->EUR@0.12718894]</span>\n' +
        '  True Profit: <span class="hl-ok">€221.03</span> (80.67%) · Identity: <span class="hl-ok">VERIFIED</span> · Foreign Cost Share: <span class="hl-key">68.45%</span>\n' +
        '  Sensitivity: <span class="hl-ok">-5% → €222.84 (+66 bps)</span> · <span class="hl-dim">0% → €221.03</span> · <span class="hl-key">+5% → €219.22 (-66 bps)</span>'
    },
    sentinel: {
      cmd: "omni-one sentinel --demo",
      output:
        '<span class="hl-dim"># Margin Sentinel — Median+MAD Mod-Z, Tukey IQR &amp; OLS Slopes (ADR-0006 · sentinel-1.0)</span>\n' +
        '<span class="hl-key">OMNI-ONE MARGIN SENTINEL</span> · <span class="hl-key">CRITICAL (score 100/100 · 3 alerts)</span> · 14 closes\n' +
        '  [CRITICAL] <span class="hl-key">margin_erosion</span>   <span class="hl-dim">61.70% → 54.89% (-6.81 pts · Mod-Z -27.02 · slope -0.425/cl)</span> → <span class="hl-key">$1,050.33/30d</span>\n' +
        '  [CRITICAL] <span class="hl-key">cogs_drift</span>       <span class="hl-dim">26.09% → 30.49% (+4.40 pts · Mod-Z +16.34 · slope +0.278/cl)</span> → <span class="hl-key">$678.46/30d</span>\n' +
        '  [CRITICAL] <span class="hl-key">fee_rate_creep</span>   <span class="hl-dim"> 6.85% →  9.12% (+2.27 pts · Mod-Z +10.68 · slope +0.140/cl)</span> → <span class="hl-key">$349.95/30d</span>\n' +
        '  Non-Overlapping 30d Drag: <span class="hl-key">$1,050.33/30d</span> · <span class="hl-dim">6 detectors · 50% MAD breakdown point</span>\n' +
        '<span class="hl-ok">✓</span> VCP Chain Audit: <span class="hl-ok">CHAIN_INTACT</span> (<span class="hl-dim">13 links · 0 broken · [sentinel:close_14]</span>)'
    },
    notify: {
      cmd: "omni-one notify --demo --channel slack",
      output:
        '<span class="hl-dim"># Zero-Network Notification &amp; Digest Formatters (notify-1.0 · slack | discord | teams | email)</span>\n' +
        '<span class="hl-ok">NOTIFY PAYLOAD READY</span> · channel=<span class="hl-key">slack</span> · schema=<span class="hl-dim">notify-1.0</span> · outbound_http=<span class="hl-ok">0 calls</span>\n' +
        '  Slack Block Kit:  <span class="hl-ok">9 blocks</span> (mrkdwn &amp;&lt;&gt; escaped · header ≤150 · blocks ≤50)\n' +
        '  Fallback text:    <span class="hl-dim">Daily Close · our shop | GMV $274.00 | Profit $169.09 (61.7%) | Safe $86.82</span>\n' +
        '  Discord / Teams:  <span class="hl-dim">Color Embed (8 fields) · MS Teams AdaptiveCard v1.4 (FactSet KPIs)</span>\n' +
        '  Email Digest:     <span class="hl-dim">inline-CSS HTML (7.3 KB, 0 external assets, XSS escaped) + plain text</span>\n' +
        '<span class="hl-ok">✓</span> VCP Footer: <span class="hl-dim">close_digest: 33e026c73aa706d0 · evidence_root: 17a06db4ea1faa22 · [file:line] verbatim</span>'
    },
    "fee-audit": {
      cmd: "omni-one fee-audit --demo --tickets",
      output:
        '<span class="hl-dim"># 8-Channel Exact Decimal Marketplace Fee Auditor &amp; Dispute Tickets (fee-audit-1.0)</span>\n' +
        '<span class="hl-key">OMNI-ONE FEE AUDIT</span> · <span class="hl-key">OVERCHARGED (4/10 orders · 2 channels)</span> · <span class="hl-dim">shopify etsy amazon stripe paypal square tiktok ebay</span>\n' +
        '  [ETSY  ] <span class="hl-key">ETSY-2083</span>  +$12.60 (+1500 bps) <span class="hl-dim">| etsy_offsite_ads_surcharge  | [etsy_settlement.csv:4]</span>\n' +
        '  [ETSY  ] <span class="hl-key">ETSY-2084</span>  +$10.20 (+1500 bps) <span class="hl-dim">| etsy_offsite_ads_surcharge  | [etsy_settlement.csv:5]</span>\n' +
        '  [STRIPE] <span class="hl-key">ch_3Q9003</span>   +$4.50  (+250 bps) <span class="hl-dim">| cross_border_or_fx_surcharge | [stripe_payouts.csv:4]</span>\n' +
        '  [STRIPE] <span class="hl-key">ch_3Q9002</span>   +$2.10  (+150 bps) <span class="hl-dim">| cross_border_or_fx_surcharge | [stripe_payouts.csv:3]</span>\n' +
        '  Recoverable: <span class="hl-ok">$29.40/day</span> · <span class="hl-ok">$882.00/30d</span> · <span class="hl-ok">$10,731.00/yr</span> (exact Decimal cents)\n' +
        '<span class="hl-ok">✓</span> Ready: <span class="hl-key">2 Platform Fee Dispute Tickets</span> (Etsy $22.80 · Stripe $6.60) with verbatim <span class="hl-dim">[file:line]</span> citations'
    },
    portfolio: {
      cmd: "omni-one portfolio --demo --base USD --verify",
      output:
        '<span class="hl-dim"># Multi-Shop Cross-Border Portfolio Consolidator + RFC-6962 Merkle Roll-Up (ADR-0007 · portfolio-1.0)</span>\n' +
        '<span class="hl-ok">PORTFOLIO CONSOLIDATED (USD)</span> · 3 shops (<span class="hl-dim">USD + EUR + GBP → USD</span>) · Identity: <span class="hl-ok">VERIFIED</span>\n' +
        '  Consolidated P&amp;L: GMV <span class="hl-ok">$47,615.33</span> · True Profit <span class="hl-ok">$14,215.32 (29.85%)</span> · Safe-to-Spend <span class="hl-ok">$5,853.99</span>\n' +
        '  #1 <span class="hl-ok">Northstar Goods US</span> (USD)  $8,797.78 (40.26% · +1041 bps)  <span class="hl-ok">SCALE_WINNER</span>\n' +
        '  #2 <span class="hl-key">Atelier Berlin EU</span>  (EUR)  $3,714.73 (25.67% ·  -418 bps)  <span class="hl-key">CORE_PERFORMER</span>\n' +
        '  #3 <span class="hl-dim">Thames Studio UK</span>   (GBP)  $1,702.81 (15.08% · -1477 bps)  <span class="hl-key">MARGIN_WATCH</span>\n' +
        '  Double-Entry GL:  <span class="hl-ok">JE-20261010-eb20c69a</span> · <span class="hl-ok">BALANCED</span> ($78,636.40 DR == CR · QBO/Xero/Beancount)\n' +
        '<span class="hl-ok">✓ VERIFIED (10/10 checks)</span> portfolio_merkle_root <span class="hl-ok">eb20c69a948e344f…b24be911</span> (O(log K) proofs)'
    },
    runway: {
      cmd: "omni-one runway --demo",
      output:
        '<span class="hl-dim"># Working-Capital Cash Runway &amp; Supplier Payment-Terms Planner (runway-1.0 · exact Decimal cents)</span>\n' +
        '<span class="hl-key">OMNI-ONE CASH RUNWAY</span> · <span class="hl-key">SQUEEZE_RISK</span> · 30d horizon · 3d lag · <span class="hl-ok">Conservation: VERIFIED</span>\n' +
        '  Opening Cash: <span class="hl-dim">$850.00</span> · Ending: <span class="hl-ok">$7,730.41</span> · Safe Owner Draw Today: <span class="hl-key">$0.00</span>\n' +
        '  *NET0         Trough <span class="hl-key">-$173.40</span> (D3)   Lift <span class="hl-dim">+$0.00</span>     <span class="hl-key">SQUEEZE_RISK</span>  <span class="hl-dim">[runway:day_3]</span>\n' +
        '   SPLIT_50_50  Trough <span class="hl-key">+$293.80</span> (D3)   Lift <span class="hl-ok">+$467.20</span>   <span class="hl-key">TIGHT</span>\n' +
        '   NET15        Trough <span class="hl-ok">+$761.00</span> (D3)   Lift <span class="hl-ok">+$934.40</span>   <span class="hl-ok">COMFORTABLE</span>   <span class="hl-dim">(safe draw $261.00)</span>\n' +
        '   NET30        Trough <span class="hl-ok">+$761.00</span> (D3)   Lift <span class="hl-ok">+$934.40</span>   <span class="hl-ok">COMFORTABLE</span>\n' +
        '<span class="hl-ok">✓</span> Trajectory: <span class="hl-dim">▁▁▁▁▁▁▂▂▂▃▃▃▃▄▃▄▄▄▅▅▅▆▆▆▆▇▇▇██</span> · <span class="hl-key">4 ranked alerts</span>'
    },
    cohorts: {
      cmd: "omni-one cohorts --demo",
      output:
        '<span class="hl-dim"># Privacy-Safe Customer Cohort Retention &amp; RFM/LTV Engine (cohort-ltv-1.0 · PII REDACTED)</span>\n' +
        '<span class="hl-ok">OMNI-ONE COHORTS &amp; RFM/LTV</span> · <span class="hl-ok">PII REDACTED (SHA-256 cust_&lt;12-hex&gt;)</span> · 4 monthly cohorts\n' +
        '  Orders: <span class="hl-ok">75</span> · Customers: <span class="hl-ok">36</span> · Repeat: <span class="hl-ok">21 (58.33%)</span> · Total GMV: <span class="hl-ok">$5,036.00</span> (53.77% repeat)\n' +
        '  Avg LTV (GP): <span class="hl-ok">$80.59</span> · CAC: <span class="hl-dim">$18.00</span> · LTV:CAC: <span class="hl-ok">4.48x</span> · Payback: <span class="hl-ok">0.47 orders</span>\n' +
        '  Segments: <span class="hl-ok">CHAMPIONS 11 ($2,564)</span> · <span class="hl-key">AT_RISK_WHALE 5 ($1,354)</span> · <span class="hl-dim">LOYAL 5 · NEW 5 · HIBERNATING 6 · ONE_TIME 4</span>\n' +
        '  Win-Back #1: <span class="hl-key">cust_d67f1185ce7d</span> (AT_RISK_WHALE · $334 · 60d idle) → Est. <span class="hl-ok">$111.33</span> <span class="hl-dim">[shopify_orders.csv:19]</span>\n' +
        '  Win-Back #2: <span class="hl-key">cust_b124f1a0dc88</span> (AT_RISK_WHALE · $302 · 52d idle) → Est. <span class="hl-ok">$100.67</span> <span class="hl-dim">[etsy_orders.csv:14]</span>\n' +
        '<span class="hl-ok">✓</span> Win-Back Queue: <span class="hl-ok">11 pseudonymized targets · $787.00 est. recovery</span> (0 raw emails/names)'
    },
    "tax-season": {
      cmd: "omni-one tax-season --demo",
      output:
        '<span class="hl-dim"># IRS Form 1099-K ↔ Schedule C Reconciliation &amp; Quarterly 1040-ES Engine (tax-season-1.0)</span>\n' +
        '<span class="hl-ok">OMNI-ONE TAX-SEASON</span> · TY 2026 · 12 VCP closes · <span class="hl-ok">VERIFIED (residual $0.00 · MATCHED)</span>\n' +
        '  1099-K Box 1a:    <span class="hl-ok">$104,832.97</span>  <span class="hl-dim">(GMV $95,043.49 + Sales Tax $7,128.26 + Returns $2,661.22)</span>\n' +
        '  Schedule C L1→31: Gross <span class="hl-ok">$72,233.05</span> · Exp <span class="hl-key">$27,847.05</span> · Home <span class="hl-key">$1,500.00</span> → Net <span class="hl-ok">$42,886.00</span>\n' +
        '  Tax Liability:    SE <span class="hl-key">$6,059.60</span> + Fed <span class="hl-key">$8,768.36</span> + State <span class="hl-key">$1,992.81</span> = <span class="hl-ok">$16,820.77</span>\n' +
        '  1099-K Savings:   <span class="hl-ok">$24,296.89 saved</span> vs naive raw 1099-K tax ($41,117.66)\n' +
        '  Form 1040-ES:     Q1 <span class="hl-key">$4,205.20</span> · Q2–Q4 <span class="hl-key">$4,205.19</span> · Vault Gap <span class="hl-key">$5,382.65</span> (68.0% funded)\n' +
        '<span class="hl-ok">✓</span> CPA Export: <span class="hl-key">schedule_c_to_csv()</span> · Anchored <span class="hl-dim">12 VCP digests · [tax:schedule_c:line_31]</span>'
    },
    pricing: {
      cmd: "omni-one pricing --demo",
      output:
        '<span class="hl-dim"># Unit-Economics SKU Pricing &amp; Shipping-Amortized Bundle Optimizer (pricing-1.0 · Decimal exact)</span>\n' +
        '<span class="hl-ok">OMNI-ONE PRICING OPTIMIZER</span> · 4 SKUs · <span class="hl-ok">+$0.71/day · +$21.30/30d · +$259.15/yr</span>\n' +
        '  Ceramic Mug        <span class="hl-key">RAISE_PRICE</span>   $14.67 → <span class="hl-ok">$17.60</span> (B/E $7.56)  <span class="hl-ok">+$0.29/d</span> <span class="hl-dim">[etsy_settlement.csv:4]</span>\n' +
        '  Print - Botanical  <span class="hl-key">RAISE_PRICE</span>   $15.00 → <span class="hl-ok">$18.00</span> (B/E $6.71)  <span class="hl-ok">+$0.22/d</span> <span class="hl-dim">[shopify_orders.csv:5]</span>\n' +
        '  Knitted Scarf      <span class="hl-key">RAISE_PRICE</span>   $45.00 → <span class="hl-ok">$54.00</span> (B/E $19.66) <span class="hl-ok">+$0.20/d</span> <span class="hl-dim">[etsy_settlement.csv:2]</span>\n' +
        '  Tote Bag Handmade  <span class="hl-ok">HOLD_OPTIMAL</span>  $23.33 → <span class="hl-ok">$23.03</span> (B/E $5.97)  <span class="hl-dim">+$0.00/d [etsy_settlement.csv:3]</span>\n' +
        '  Top 3-Pack Bundle: <span class="hl-ok">Knitted Scarf 3-pk @ $142.56</span> (saves <span class="hl-ok">$9.60</span> ship+fee · 61.3% mgn · <span class="hl-ok">+$55.42</span> lift)\n' +
        '<span class="hl-ok">✓</span> 2-Pack (-8%) &amp; 3-Pack (-12%) shipping-amortized bundles ready across all 4 SKUs'
    },
    "landed-cost": {
      cmd: "omni-one landed-cost --demo",
      output:
        '<span class="hl-dim"># Landed-Cost &amp; Customs/Tariff Margin Shield (landed-cost-1.0 · ADR-0010 Hamilton 0c residual)</span>\n' +
        '<span class="hl-ok">OMNI-ONE LANDED-COST</span> · <span class="hl-key">SHIP-DEMO-042</span> (basis=value · 4 SKUs · 280u) · <span class="hl-ok">apportionment_verified: TRUE (0c)</span>\n' +
        '  Totals: Factory <span class="hl-dim">$1,375.00</span> + Shared <span class="hl-key">$830.00</span> + Duty <span class="hl-key">$139.25</span> = Landed <span class="hl-ok">$2,344.25 (+70.49%)</span>\n' +
        '  Margin Illusion: <span class="hl-dim">71.46% naive</span> → <span class="hl-key">57.33% true landed</span> (<span class="hl-key">1,413 bps illusion</span>)\n' +
        '  KS004 Knitted Scarf  $12.50 → <span class="hl-key">$21.55</span> (+72.4% · <span class="hl-key">2010bp illus</span>) Defend <span class="hl-ok">$51.92</span> <span class="hl-dim">[landed:SHIP-DEMO-042:KS004]</span>\n' +
        '  CM002 Ceramic Mug     $5.50 →  <span class="hl-key">$9.29</span> (+68.9% · <span class="hl-key">1722bp illus</span>) Defend <span class="hl-ok">$22.38</span> <span class="hl-dim">[landed:SHIP-DEMO-042:CM002]</span>\n' +
        '  Tariff Stress: +10% <span class="hl-dim">55.32%</span> · +25% <span class="hl-key">52.32% (-501bp)</span> · +50% <span class="hl-key">47.31% (-1002bp · Duty $826.75)</span>\n' +
        '<span class="hl-ok">✓</span> CloseMemory <span class="hl-key">cost_catalog_patch</span> ready (4 SKUs · 8 HTS categories · value|weight|units|volume)'
    },
    "dead-stock": {
      cmd: "omni-one dead-stock --demo",
      output:
        '<span class="hl-dim"># Dead-Stock, Carrying-Cost &amp; Liquidation Markdown Planner (dead-stock-1.0 · exact integer cents)</span>\n' +
        '<span class="hl-key">OMNI-ONE DEAD-STOCK</span> · 6 SKUs (658 units) · <span class="hl-ok">capital_conservation_verified: TRUE</span>\n' +
        '  Trapped Capital: <span class="hl-key">$7,204.00</span> (Dead+Slow <span class="hl-key">$5,660.00</span> · Overstock $1,050.00) · Bleed <span class="hl-key">$144.08/mo</span>\n' +
        '  Candle (2025 Ed.)  <span class="hl-key">DEAD_STOCK</span>  180u · DOS inf    · $1,710 · Md <span class="hl-ok">40% ($17.40)</span> → <span class="hl-ok">$1,644.62</span> <span class="hl-dim">[inventory.csv:6]</span>\n' +
        '  Fluted Floor Vase  <span class="hl-key">DEAD_STOCK</span>   95u · DOS 633.3d · $1,710 · Md <span class="hl-ok">40% ($32.40)</span> → <span class="hl-ok">$1,911.10</span> <span class="hl-dim">[inventory.csv:7]</span>\n' +
        '  Merino Knit Scarf  <span class="hl-key">SLOW_MOVER</span>  160u · DOS 320.0d · $2,240 · Md <span class="hl-ok">25% ($33.00)</span> → <span class="hl-ok">$3,751.47</span> <span class="hl-dim">[inventory.csv:5]</span>\n' +
        '  Botanical Print    <span class="hl-dim">OVERSTOCK</span>   140u · DOS 140.0d · $1,050 · Md <span class="hl-ok">15% ($23.80)</span> → <span class="hl-ok">$2,418.78</span> <span class="hl-dim">[inventory.csv:4]</span>\n' +
        '<span class="hl-ok">✓</span> Liquidation Plan: Frees <span class="hl-ok">$9,725.97 cash</span> + <span class="hl-ok">$699.60 carry avoided</span> (Cash+ Floor <span class="hl-key">$4.92</span>)'
    },
    "ad-roas": {
      cmd: "omni-one ad-roas --demo",
      output:
        '<span class="hl-dim"># Multi-Channel Ad-Spend POAS, Break-Even ROAS &amp; Stop-Loss Engine (ad-roas-1.0 · Hamilton 0c drift)</span>\n' +
        '<span class="hl-ok">OMNI-ONE AD-ROAS</span> · 6 campaigns (7d) · B/E <span class="hl-key">1.82x</span> · Target <span class="hl-ok">2.50x</span> · <span class="hl-ok">budget_conservation_verified: TRUE</span>\n' +
        '  Spend: <span class="hl-dim">$2,400.00</span> → Rev: <span class="hl-ok">$5,206.00</span> (2.17x ROAS · <span class="hl-ok">1.193x POAS</span> · Net <span class="hl-ok">+$463.30</span>) · Wasted: <span class="hl-key">$1,450.00</span>\n' +
        '  CMP-KLAV-01  email_klaviyo  $120 → $960   8.00x ROAS · 4.400x POAS  <span class="hl-ok">SCALE</span>   <span class="hl-ok">+$762.54</span> <span class="hl-dim">[ads_export.csv:2]</span>\n' +
        '  CMP-GOOG-02  google         $480 → $1,680 3.50x ROAS · 1.925x POAS  <span class="hl-ok">SCALE</span>   <span class="hl-ok">+$207.46</span> <span class="hl-dim">[ads_export.csv:3]</span>\n' +
        '  CMP-META-04  meta           $640 → $1,024 1.60x ROAS · 0.880x POAS  <span class="hl-key">CAP_BUDGET</span> -$160 <span class="hl-dim">[ads_export.csv:5]</span>\n' +
        '  CMP-TIKT-06  tiktok_ads     $550 → $495   0.90x ROAS · 0.495x POAS  <span class="hl-key">PAUSE</span>      -$550 <span class="hl-dim">[ads_export.csv:7]</span>\n' +
        '<span class="hl-ok">✓</span> Zero-Sum Shift: <span class="hl-ok">$970.00 reallocated</span> (2 pause + 1 cap → 2 scale) → <span class="hl-ok">+$3,169.89/7d (+$13,585.24/30d)</span> lift'
    },
    cfo: {
      cmd: "omni-one cfo --demo --verify --html-out ./cfo_brief.html",
      output:
        '<span class="hl-dim"># Unified Autonomous CFO Decision Brief Orchestrator (cfo-brief-1.0 · ADR-0011 · 10 Engines)</span>\n' +
        '<span class="hl-ok">OMNI-ONE CFO BRIEF</span> · Grade <span class="hl-key">D (48/100)</span> · 10 engines sealed · <span class="hl-ok">impact_conservation_verified: TRUE</span>\n' +
        '  Pillars (5×20): Cash <span class="hl-key">3/20</span> · Margin <span class="hl-key">10/20</span> · Fees <span class="hl-key">8/20</span> · Ledger/Proof <span class="hl-ok">20/20</span> · Velocity <span class="hl-key">7/20</span>\n' +
        '  #1 [P0] <span class="hl-key">margin_sentinel</span>   $1,050.33/30d  Halt -6.81pt margin drift <span class="hl-dim">[sentinel:close_14]</span>\n' +
        '  #2 [P0] <span class="hl-key">cash_runway</span>         $934.40/30d  Negotiate NET0 → NET15 (+$761 trough) <span class="hl-dim">[runway:day_3]</span>\n' +
        '  #3 [P0] <span class="hl-key">fee_auditor</span>         $684.00/30d  File Etsy offsite-ads dispute <span class="hl-dim">[etsy_settlement.csv:4]</span>\n' +
        '  #5 [P1] <span class="hl-ok">dead_stock</span>        $1,737.60/30d  Liquidate 4 dead/slow SKUs (40%/25%) <span class="hl-dim">[inventory.csv:6]</span>\n' +
        '  Total 30d Ranked Plan: <span class="hl-ok">$6,526.90/30d</span> (10 actions · 4 P0 today) · HTML: <span class="hl-key">cfo_brief.html</span> (19.8 KB)\n' +
        '<span class="hl-ok">✓ VERIFIED (8/8 checks)</span> cfo_brief_merkle_root <span class="hl-ok">b5df286994730065…cf256da8</span> (10 O(log M) proofs)'
    },
    subscriptions: {
      cmd: "omni-one subscriptions --demo",
      output:
        '<span class="hl-dim"># Subscription &amp; Recurring Revenue Engine (subscriptions-1.0 · ADR-0012 · exact integer cents)</span>\n' +
        '<span class="hl-ok">OMNI-ONE SUBSCRIPTIONS</span> · 2026-11 · <span class="hl-ok">HYPERGROWTH</span> · <span class="hl-ok">mrr_conservation_verified: TRUE (0c drift)</span>\n' +
        '  MRR Bridge: Start <span class="hl-dim">$858.00</span> + New <span class="hl-ok">$88.00</span> + Exp <span class="hl-ok">$120.00</span> + React <span class="hl-ok">$59.00</span> - Contr <span class="hl-key">$30.00</span> - Churn <span class="hl-key">$29.00</span> = <span class="hl-ok">$1,066.00</span>\n' +
        '  Net New MRR: <span class="hl-ok">+$208.00</span> · ARR: <span class="hl-ok">$12,792.00</span> · NRR: <span class="hl-ok">113.99%</span> · GRR: <span class="hl-ok">93.12%</span> · Quick Ratio: <span class="hl-ok">4.53x</span>\n' +
        '  Unit Econ:   14 active (15 accts · 3 plans) · ARPU <span class="hl-ok">$76.14</span> · Implied LTV <span class="hl-ok">$719.35</span> (@ 65.0% GM)\n' +
        '  Dunning #1:  <span class="hl-key">SUB-1013</span>  Studio Wholesale  <span class="hl-key">$149.00/mo</span> ($1,788/yr · 11d past due · 3 tries) <span class="hl-dim">[subs:14]</span>\n' +
        '  Dunning #2:  <span class="hl-key">SUB-1014</span>  Roaster Reserve    <span class="hl-key">$59.00/mo</span>   ($708/yr ·  6d past due · 2 tries) <span class="hl-dim">[subs:15]</span>\n' +
        '<span class="hl-ok">✓</span> Dunning Queue: <span class="hl-key">$237.00/mo ($2,844.00/yr)</span> at risk across 3 failed-payment accounts (+ SUB-1015 $29/mo)'
    },
    nexus: {
      cmd: "omni-one nexus --demo",
      output:
        '<span class="hl-dim"># US 50-State (+DC) Economic Sales-Tax Nexus Monitor — Wayfair Shield (nexus-1.0 · ADR-0012)</span>\n' +
        '<span class="hl-key">OMNI-ONE NEXUS MONITOR</span> · <span class="hl-key">ACTION_REQUIRED</span> · 51 jurisdictions (9 active · 2,126 orders) · <span class="hl-ok">sales_conservation_verified: TRUE</span>\n' +
        '  Registry: 5 NOMAD · 1 NY (SALES_AND_TXNS $500k&amp;100) · 19 SALES_OR_TXNS · 26 SALES_ONLY · Gross <span class="hl-ok">$945,400.00</span>\n' +
        '  [TRIGGERED]   <span class="hl-key">FL Florida</span>       $118,450.00 (118.45% · 264 txns) · Est. Exposure <span class="hl-key">$8,016.84</span> <span class="hl-dim">[nexus:FL]</span>\n' +
        '  [TRIGGERED]   <span class="hl-key">GA Georgia</span>        $94,620.00 (236 txns · 118.00%) · Est. Exposure <span class="hl-key">$6,774.84</span> <span class="hl-dim">[nexus:GA]</span>\n' +
        '  [APPROACHING] <span class="hl-dim">WA Washington</span>     $86,420.00 (86.42% · $13,580 headroom) · PA $82,150.00 (82.15%)\n' +
        '  [SAFE/EXEMPT] NY $185,200 (37.0%) · CA $142,800 (28.6%) · TX $124,500 (24.9%) · OR $48,920 (NOMAD)\n' +
        '<span class="hl-ok">✓</span> Total Est. Back-Tax Exposure: <span class="hl-key">$14,791.68</span> (2 TRIGGERED · 2 APPROACHING · 0c sales residual)'
    },
    payouts: {
      cmd: "omni-one payouts --demo",
      output:
        '<span class="hl-dim"># Multi-Processor Payout &amp; Bank Settlement Reconciler (payouts-1.0 · ADR-0013 · exact integer cents)</span>\n' +
        '<span class="hl-key">OMNI-ONE PAYOUT RECONCILER</span> · <span class="hl-key">DISCREPANCY_FOUND</span> · 5 batches / 4 processors · <span class="hl-ok">reconciliation_conservation_verified: TRUE (0c)</span>\n' +
        '  Cash Bridge: Gross <span class="hl-dim">$22,770.00</span> → Expected <span class="hl-ok">$19,595.56</span> → Bank <span class="hl-ok">$16,551.91</span> · Net Variance <span class="hl-key">-$3,043.65</span>\n' +
        '  [MATCHED 3/5] <span class="hl-ok">PAY-SHP-001</span> ($5,716.02) · <span class="hl-ok">PAY-STR-002</span> ($4,614.99) · <span class="hl-ok">PAY-AMZ-005</span> ($3,650.50 · $410.00 net reserve)\n' +
        '  [SHORT_PAID]  <span class="hl-key">PAY-PPL-003</span>  PayPal            Variance <span class="hl-key">-$47.50</span>  ($2,617.90 exp vs $2,570.40 bank) <span class="hl-dim">[payout:4]</span>\n' +
        '  [IN_TRANSIT]  <span class="hl-dim">PAY-SHP-004</span>  Shopify Payments  Pending  <span class="hl-key">$3,180.40</span>  · Unmatched <span class="hl-key">DEP-UNK-901 +$184.25</span> <span class="hl-dim">[bank:6]</span>\n' +
        '<span class="hl-ok">✓</span> CPA Clearing Journal: <span class="hl-ok">clearing_journal_balanced: TRUE</span> (Debits <span class="hl-ok">$23,164.25</span> == Credits <span class="hl-ok">$23,164.25</span> · 10 lines)'
    },
    chargebacks: {
      cmd: "omni-one chargebacks --demo",
      output:
        '<span class="hl-dim"># Visa VAMP / Mastercard ECP Chargeback &amp; Return-Fraud Shield (chargeback-1.0 · ADR-0013 · SHA-256 PII redacted)</span>\n' +
        '<span class="hl-key">OMNI-ONE CHARGEBACK SHIELD</span> · <span class="hl-key">NETWORK_BREACH</span> · 350 orders ($36,110.00) · <span class="hl-ok">loss_conservation_verified: TRUE (0c)</span>\n' +
        '  Compliance:  4 disputes (<span class="hl-key">1.14% / 114 bps</span>) → <span class="hl-key">Visa VAMP BREACH</span> (90 bps) &amp; <span class="hl-key">MC ECP BREACH</span> (100 bps) · 0 headroom\n' +
        '  Loss Bridge: 9 returns <span class="hl-dim">$965.00</span> (2.57%) + $559.00 principal + $60.00 fees = <span class="hl-key">$1,584.00 total loss</span>\n' +
        '  Recovery:    <span class="hl-ok">$540.00 open recoverable</span> across 3 disputes: <span class="hl-ok">CB-3001</span> ($271) · <span class="hl-ok">CB-3002</span> ($160) · <span class="hl-ok">CB-3003</span> ($109)\n' +
        '  Fraud / SKU: Serial returner <span class="hl-key">cust_8dcb96ac487d</span> (5 ord / 4 ret · 80.00% · $461) · Defect <span class="hl-key">SKU-CERAMIC-LAMP</span> (20.00% · $673)\n' +
        '<span class="hl-ok">✓</span> Zero-PII Guarantee: <span class="hl-ok">pii_redacted: TRUE</span> (SHA-256 pseudonymized · zero raw emails anywhere)'
    },
    statements: {
      cmd: "omni-one statements --demo --html-out ./omni-financial-statements.html",
      output:
        '<span class="hl-dim"># GAAP 3-Statement Financial Package &amp; SBA Lender Pack (statements-1.0 · ADR-0014 · 4-way exact-cent tie-out)</span>\n' +
        '<span class="hl-ok">OMNI-ONE GAAP STATEMENTS</span> · 2026-Q3 (as of 2026-09-30) · <span class="hl-ok">three_statement_tied_out: TRUE (0c drift)</span>\n' +
        '  Income Stmt: Net Rev <span class="hl-ok">$460,750.00</span> <span class="hl-dim">($485k - $24.25k)</span> · GP <span class="hl-ok">$294,880.00 (64.00%)</span> · EBITDA <span class="hl-ok">$83,270.00 (18.07%)</span> · NI <span class="hl-ok">$56,627.60 (12.29%)</span>\n' +
        '  Cash Flow:   OCF <span class="hl-ok">$59,860.00</span> (<span class="hl-ok">FCF $41,360.00</span> · 105.71% conv) · End Cash <span class="hl-ok">$168,360.00</span> · <span class="hl-ok">cash_flow_reconciled: TRUE</span>\n' +
        '  Balance Sht: Assets <span class="hl-ok">$467,360.00</span> == Liab <span class="hl-key">$202,732.40</span> + Equity <span class="hl-ok">$264,627.60</span> (<span class="hl-ok">0c</span> · <span class="hl-ok">balance_sheet_balanced: TRUE</span> · <span class="hl-ok">retained_earnings_reconciled: TRUE</span>)\n' +
        '  Lender KPIs: Current <span class="hl-ok">3.81x</span> · Quick <span class="hl-ok">2.21x</span> · D/E <span class="hl-ok">0.77x</span> · Working Cap <span class="hl-ok">$265,027.60</span> · ROE <span class="hl-ok">21.40%</span>\n' +
        '<span class="hl-ok">✓</span> Wrote strict-CSP <span class="hl-key">omni-financial-statements.html</span> · Live in Accountant PWA <span class="hl-key">/accountant/#statementsStudio</span>'
    },
    rebalance: {
      cmd: "omni-one rebalance --demo",
      output:
        '<span class="hl-dim"># Multi-Warehouse Inventory Rebalancer &amp; Safety-Stock Engine (rebalance-1.0 · ADR-0014 · 0-unit &amp; 0c conservation)</span>\n' +
        '<span class="hl-ok">OMNI-ONE REBALANCER</span> · 4 nodes (US-WEST-LA · US-EAST-NJ · US-CENTRAL-TX · FBA-ONT8) × 4 SKUs = 16 cells\n' +
        '  Stockouts:  Critical (DOC &lt; 5d) <span class="hl-key">4</span> → <span class="hl-ok">0 post-plan</span> · <span class="hl-ok">unit_conservation_verified: TRUE</span> (0u) · <span class="hl-ok">financial_conservation_verified: TRUE</span> (0c)\n' +
        '  XFER-001  <span class="hl-key">SKU-TOTE-BLK</span>     US-WEST-LA → FBA-ONT8     440u @ $0.95  Cost $418.00 → Net ROI <span class="hl-ok">$10,362.00</span> (25.79x) <span class="hl-dim">[inv:1]→[inv:4]</span>\n' +
        '  XFER-002  <span class="hl-key">SKU-HOODIE-M</span>     US-CENTRAL-TX → US-EAST-NJ 180u @ $1.65  Cost $297.00 → Net ROI  <span class="hl-ok">$8,163.00</span> (28.48x) <span class="hl-dim">[inv:15]→[inv:14]</span>\n' +
        '  XFER-004  <span class="hl-key">SKU-TOTE-BLK</span>     US-CENTRAL-TX → US-EAST-NJ 324u @ $1.65  Cost $534.60 → Net ROI  <span class="hl-ok">$7,403.40</span> (14.85x) <span class="hl-dim">[inv:3]→[inv:2]</span>\n' +
        '<span class="hl-ok">✓</span> 5 transfers (1,350u · +XFER-003 38u · +XFER-005 368u): Cost <span class="hl-key">$1,698.00</span> → Avoided <span class="hl-ok">$34,300.00</span> → Net ROI <span class="hl-ok">$32,602.00 (20.20x)</span>'
    },
    "ar-aging": {
      cmd: "omni-one ar-aging --demo",
      output:
        '<span class="hl-dim"># B2B Wholesale AR Aging &amp; ASC 326 CECL Credit Shield (ar_aging-1.0 · ADR-0015 · exact integer cents)</span>\n' +
        '<span class="hl-key">OMNI-ONE B2B AR AGING</span> · as of 2026-11-15 · 6 accounts / 10 open invoices · <span class="hl-ok">ar_conservation_verified: TRUE</span> · <span class="hl-ok">allowance_conservation_verified: TRUE</span> (0c)\n' +
        '  Open AR:      <span class="hl-ok">$51,800.00</span> (<span class="hl-dim">$29,350.00 current + $22,450.00 past due · 43.34%</span>) · DSO <span class="hl-ok">32.4d</span> · 2/10 NET 30 APR <span class="hl-key">36.73%</span>\n' +
        '  ASC 326 CECL: Allowance <span class="hl-key">$4,852.75</span> (<span class="hl-key">9.37%</span> reserve across 5 buckets: 0.5%/2%/8%/25%/65%) → Net Realizable AR <span class="hl-ok">$46,947.25</span>\n' +
        '  [CREDIT_HOLD]   <span class="hl-key">ACC-METRO</span>   Metro Market Collective  $4,600.00 / $10k · <span class="hl-key">108d past due</span> <span class="hl-dim">[ar:11]</span>\n' +
        '  [OVER_LIMIT]    <span class="hl-key">ACC-HARBOR</span>  Harbor &amp; Pine Goods     $13,800.00 / $12k (<span class="hl-key">115%</span>) · $5,200 18d <span class="hl-dim">[ar:6]</span>\n' +
        '  [PAST_DUE_STOP] <span class="hl-key">ACC-SUMMIT</span>  Summit Outdoor Supply    $8,400.00 / $14k · <span class="hl-key">75d past due</span> <span class="hl-dim">[ar:10]</span>\n' +
        '<span class="hl-ok">✓</span> Credit Shield: <span class="hl-key">3 blocked accounts</span> · <span class="hl-ok">5 prioritized collections actions</span> (#1 INV-2026-110 FINAL_DEMAND_HOLD)'
    },
    "promo-audit": {
      cmd: "omni-one promo-audit --demo",
      output:
        '<span class="hl-dim"># Promo, Coupon &amp; Discount-Stacking Margin Auditor (promo-1.0 · ADR-0015 · signed Hamilton 0c drift)</span>\n' +
        '<span class="hl-key">OMNI-ONE PROMO AUDITOR</span> · 7d · 19 orders (15 promo · 4 full · 3 stacked · 9 neg-margin) · <span class="hl-ok">discount_conservation_verified: TRUE</span> · <span class="hl-ok">profit_conservation_verified: TRUE</span>\n' +
        '  Promo P&amp;L:   Gross <span class="hl-dim">$2,405.00</span> → Disc <span class="hl-key">$600.75 (30.73%)</span> → Net Rev <span class="hl-ok">$1,804.25</span> → Net Profit <span class="hl-ok">+$302.74 (16.78%)</span>\n' +
        '  Margin Leak: Neg-Margin Bleed <span class="hl-key">$113.75</span> + Excess &gt;25% Cap <span class="hl-key">$178.25</span> → Projected 30d Margin Saved <span class="hl-ok">$763.93</span>\n' +
        '  #1 [REVOKE_LEAKED_CODE] <span class="hl-key">VIP40</span>               6 ord · 40.0% disc · -$88.23 P/L → saves <span class="hl-ok">$607.50/30d</span> <span class="hl-dim">[orders:15]</span>\n' +
        '  #2 [DISABLE_STACKING]   <span class="hl-key">BUNDLE20+WELCOME15</span>  3 stacked · 35.0% · -$25.52 P/L → saves <span class="hl-ok">$156.43/30d</span> <span class="hl-dim">[orders:12]</span>\n' +
        '  #3 [CAP_DISCOUNT]       <span class="hl-key">SAVE20</span>              3 ord · 20.0% · 10.9% mgn (&lt;15%) → saves <span class="hl-ok">$50.91/30d</span> <span class="hl-dim">[orders:9]</span>\n' +
        '<span class="hl-ok">✓</span> Healthy Benchmark: <span class="hl-ok">FALL10</span> (3 ord · 10.0% disc · +$146.23 · 47.8% margin · HEALTHY_GROWTH)'
    },
    "budget-variance": {
      cmd: "omni-one budget-variance --demo",
      output:
        '<span class="hl-dim"># FP&amp;A Budget-vs-Actuals, Price/Volume Decomposition &amp; Full-Year Reforecast (budget-1.0 · ADR-0016 · 0c drift)</span>\n' +
        '<span class="hl-key">OMNI-ONE FP&amp;A BUDGET VARIANCE</span> · FY2026 2026-YTD-Q3 (9m) · <span class="hl-key">BUDGET_OVERRUN_ALERT</span>\n' +
        '  3-Way Proof: <span class="hl-ok">variance_conservation_verified: TRUE</span> · <span class="hl-ok">pv_conservation_verified: TRUE</span> · <span class="hl-ok">reforecast_conservation_verified: TRUE</span>\n' +
        '  YTD Revenue: Budget <span class="hl-dim">$1,200,000.00</span> vs Actual <span class="hl-ok">$1,264,850.00</span> (<span class="hl-ok">+$64,850.00 / +5.40% FAVORABLE</span>)\n' +
        '  Price/Vol:   Volume <span class="hl-ok">+$123,000.00</span> + Price <span class="hl-key">-$58,150.00</span> = <span class="hl-ok">+$64,850.00</span> (0c drift · 4 SKUs)\n' +
        '  YTD Net Inc: Budget <span class="hl-dim">$116,280.00</span> vs Actual <span class="hl-key">$100,859.60</span> (<span class="hl-key">-$15,420.40 / -13.26%</span> · 6 material drivers)\n' +
        '  Top Drivers: Paid Marketing <span class="hl-key">-$44,460.00</span> <span class="hl-dim">[bva:5]</span> · COGS <span class="hl-key">-$36,000.00</span> <span class="hl-dim">[bva:3]</span> · Fulfillment <span class="hl-key">-$12,420.00</span> <span class="hl-dim">[bva:4]</span>\n' +
        '<span class="hl-ok">✓</span> Full-Year Reforecast: FY Budget NI <span class="hl-dim">$170,392.00</span> → FY Reforecast NI <span class="hl-ok">$154,971.60</span> ($100,859.60 + $54,112.00)'
    },
    suppliers: {
      cmd: "omni-one suppliers --demo",
      output:
        '<span class="hl-dim"># Supplier OTIF Scorecard &amp; Cost-Creep Auditor (supplier-1.0 · ADR-0016 · 14 POs across 4 vendors · 0c drift)</span>\n' +
        '<span class="hl-key">OMNI-ONE SUPPLIER SCORECARD</span> · <span class="hl-key">SUPPLY_RISK_ALERT</span> · <span class="hl-ok">creep_conservation_verified: TRUE</span> · <span class="hl-ok">score_conservation_verified: TRUE</span>\n' +
        '  Portfolio:   OTIF <span class="hl-key">78.57% (11/14)</span> · Fill Rate <span class="hl-ok">89.30%</span> · Defect Rate <span class="hl-key">1.70%</span>\n' +
        '  Spend Audit: Contract <span class="hl-dim">$47,882.00</span> → Actual <span class="hl-key">$49,038.50</span> → Overcharge <span class="hl-key">$1,156.50 (+242bps)</span> + Defects <span class="hl-key">$988.90</span> = <span class="hl-ok">$2,145.40 Recoverable</span>\n' +
        '  [A · 100] <span class="hl-ok">SUP-PACIFIC-TEXTILES</span>  PREFERRED_PARTNER   100.0% OTIF ·   0bps creep  <span class="hl-dim">[po:1]..[po:4]</span>\n' +
        '  [B ·  83] <span class="hl-key">SUP-NOVA-ROAST</span>        AUDIT_QUALITY       100.0% OTIF · 6.65% defect ($825.80 recov) <span class="hl-dim">[po:12]..[po:14]</span>\n' +
        '  [B ·  82] <span class="hl-key">SUP-APEX-CERAMICS</span>     NEGOTIATE_REBATE    100.0% OTIF · +856bps creep ($1,164.30 recov) <span class="hl-dim">[po:5]..[po:8]</span>\n' +
        '  [F ·  57] <span class="hl-key">SUP-VALLEY-PACK</span>       DUAL_SOURCE_URGENT    0.0% OTIF · 81.0% fill ($138.60 recov) <span class="hl-dim">[po:9]..[po:11]</span>'
    },
    payroll: {
      cmd: "omni-one payroll --demo",
      output:
        '<span class="hl-dim"># Employer Payroll Burden, Wage Caps ($168.6k SS / $7k FUTA), Marginal Commissions &amp; LER (payroll-1.0 · ADR-0017 · 0c drift)</span>\n' +
        '<span class="hl-key">OMNI-ONE PAYROLL BURDEN</span> · 2026-11 · 6 emp (5.5 FTE) · <span class="hl-key">LABOR_RATIO_ALERT</span> · <span class="hl-ok">payroll_conservation_verified: TRUE</span> · <span class="hl-ok">journal_balanced: TRUE</span>\n' +
        '  Gross Pay:   Base <span class="hl-dim">$29,900.00</span> + OT <span class="hl-dim">$1,152.00</span> + Net Comm <span class="hl-ok">$5,500.00</span> (<span class="hl-ok">$440.00 clawback saved</span>) = <span class="hl-ok">$36,552.00</span>\n' +
        '  Burden:      Employer Burden <span class="hl-key">$5,991.86 (16.39%)</span> <span class="hl-dim">[FICA SS $168.6k &amp; FUTA $7k caps · EMP-001, EMP-006]</span> → Fully Loaded <span class="hl-ok">$42,543.86</span>\n' +
        '  Efficiency:  Payroll % Rev <span class="hl-key">28.75%</span> ($148k rev) · <span class="hl-ok">LER 9.33</span> · Rev/FTE <span class="hl-ok">$26,909.09</span> · Direct $9,911.15 + Indirect $32,632.71\n' +
        '  Commissions: <span class="hl-ok">EMP-002 Marcus Chen</span> $3,850.00 net ($360.00 saved) <span class="hl-dim">[payroll:3]</span> · <span class="hl-ok">EMP-003 Priya Nair</span> $1,650.00 ($80.00 saved) <span class="hl-dim">[payroll:4]</span>\n' +
        '<span class="hl-ok">✓</span> Accrual Journal: <span class="hl-ok">BALANCED</span> · Debits <span class="hl-ok">$42,543.86</span> == Credits <span class="hl-ok">$42,543.86</span> (6100/6110/6120 → 2100/2110 · 0c imbalance)'
    },
    "shipping-audit": {
      cmd: "omni-one shipping-audit --demo",
      output:
        '<span class="hl-dim"># Parcel Shipping Carrier DIM-Weight (ROUND_CEILING) &amp; GSR Invoice Auditor (shipping-1.0 · ADR-0017 · 0c drift)</span>\n' +
        '<span class="hl-key">OMNI-ONE SHIPPING AUDITOR</span> · 16 shipments (UPS · FedEx · USPS · DHL · DIM 139) · <span class="hl-key">RECOVERY_ALERT</span> · <span class="hl-ok">shipping_conservation_verified: TRUE</span>\n' +
        '  Recovery:    Billed <span class="hl-dim">$537.00</span> → Refunds <span class="hl-ok">$149.60 (5 tickets)</span> + Opt <span class="hl-ok">$55.50 (5 actions)</span> = <span class="hl-ok">$205.10 Recoverable (38.19%)</span> · Net $331.90\n' +
        '  Claimable:   2 GSR Late <span class="hl-key">$102.70</span> (FedEx <span class="hl-key">SHP-1002 $54.20</span> · UPS <span class="hl-key">SHP-1001 $48.50</span>) · 1 Dup <span class="hl-key">$18.75</span> (SHP-1003) · 2 Surcharge <span class="hl-key">$28.15</span>\n' +
        '  DIM Traps:   3 traps <span class="hl-key">$42.00 (+33 lb billed air)</span> — DHL <span class="hl-key">SHP-1008 $23.50</span> (+14lb) · FedEx <span class="hl-key">SHP-1007 $10.25</span> (+10lb) · UPS <span class="hl-key">SHP-1006 $8.25</span> (+9lb)\n' +
        '  Rate-Shop:   2 switches <span class="hl-ok">$13.50</span> — FedEx→USPS <span class="hl-dim">SHP-1010 $7.10 [ship:10]</span> · UPS→USPS <span class="hl-dim">SHP-1009 $6.40 [ship:9]</span>\n' +
        '<span class="hl-ok">✓</span> Non-Overlapping Bound: <span class="hl-ok">recoverable ($205.10) &lt;= billed ($537.00)</span> · 5 claim tickets ready before 15d GSR deadlines'
    },
    "cap-table": {
      cmd: "omni-one cap-table --demo",
      output:
        '<span class="hl-dim"># Startup Cap Table, SAFE/Note Dilution &amp; Exit Waterfall Simulator (captable-1.0 · ADR-0018 · exact rational &amp; 10,000 bps Hamilton)</span>\n' +
        '<span class="hl-key">OMNI-ONE CAP TABLE</span> · Series A · <span class="hl-key">CONTROL_ALERT</span> · <span class="hl-ok">share_conservation_verified: TRUE</span> · <span class="hl-ok">ownership_conservation_verified: TRUE</span> · <span class="hl-ok">exit_conservation_verified: TRUE</span>\n' +
        '  Round Math:  Pre <span class="hl-dim">$12,000,000.00</span> + New <span class="hl-ok">$3,000,000.00</span> = Post <span class="hl-ok">$15,000,000.00</span> · Round PPS <span class="hl-ok">$0.8816</span> · FD <span class="hl-ok">17,014,513 sh</span> (10,000 bps)\n' +
        '  Issuances:   +901,451 Pool Top-Up (10.00%) · +2,334,423 SAFEs (<span class="hl-key">SAFE-001</span> 1,271,016 7.47% CAP · <span class="hl-key">SAFE-002</span> 1,063,407 6.25% DISC) · +375,737 Note · +3,402,902 Ser A (20.00%)\n' +
        '  Founders:    <span class="hl-dim">85.00% pre</span> → <span class="hl-key">49.96% post</span> (<span class="hl-key">-35.04 pp</span>; CEO 30.56% · CTO 19.40%) · Liq Pref Stack <span class="hl-key">$4,515,000.00</span> (1.0x Non-Part)\n' +
        '  Exits (0c):  <span class="hl-key">$8M TAKE_PREFERENCE</span> (Pref $4,515,000 · Founders <span class="hl-key">$3,219,836.96</span> 40.25%) · <span class="hl-ok">$20M CONVERT_TO_COMMON</span> (Founders <span class="hl-ok">$11,101,633.37</span> 55.51% · SAFE-001 <span class="hl-ok">3.32x</span>)\n' +
        '<span class="hl-ok">✓</span> RFC-6962 Sealed: <span class="hl-dim">$50M Founders $27,754,083.41 (8.30x) · $100M $55,508,166.82 (16.60x) · root f24b01404bcfd940…8540d289</span>'
    },
    intercompany: {
      cmd: "omni-one intercompany --demo",
      output:
        '<span class="hl-dim"># Multi-Entity Intercompany Elimination &amp; ASC 830 FX Consolidation (interco-1.0 · ADR-0018 · 5-way 0c conservation)</span>\n' +
        '<span class="hl-key">OMNI-ONE INTERCOMPANY</span> · 3 entities (<span class="hl-dim">US-OPCO USD · UK-SUBCO GBP 1.27/1.30/1.22 · IP-HOLDCO USD</span>) · <span class="hl-key">RECONCILIATION_ACTION_NEEDED</span>\n' +
        '  5-Way Proof: <span class="hl-ok">all_entities_balanced</span> · <span class="hl-ok">eliminations_balanced</span> · <span class="hl-ok">consolidated_balanced</span> · <span class="hl-ok">consolidation_conservation_verified</span> · <span class="hl-ok">cta_conservation_verified</span>\n' +
        '  P&amp;L Roll-Up: Combined Rev <span class="hl-dim">$566,800.00</span> → Consol Rev <span class="hl-ok">$503,800.00</span> (<span class="hl-key">-$63,000.00</span> elim) · Combined NI <span class="hl-dim">$133,560.00</span> → Consol NI <span class="hl-ok">$129,360.00</span> (<span class="hl-key">-$4,200.00 UIP</span> · GM 68.21% · NM 25.68%)\n' +
        '  Elims &amp; CTA: Total Eliminations <span class="hl-ok">$129,550.00</span> (6 balanced DR == CR entries) · ASC 830 FX CTA <span class="hl-ok">+$7,400.00</span>\n' +
        '  Consol BS:   Assets <span class="hl-ok">$762,800.00</span> == Liabilities <span class="hl-key">$166,000.00</span> + Equity <span class="hl-ok">$596,800.00</span> (0c drift) · <span class="hl-key">IC-03 $350.00 mismatch</span> ($12,350 AR vs $12,000 AP → <span class="hl-key">1190 Suspense</span>)\n' +
        '<span class="hl-ok">✓</span> RFC-6962 Sealed: <span class="hl-dim">merkle_root 8410adb7c5b910fb59dd2ec357a3889a…da388c8 · live in #captable-studio &amp; omni://shop/intercompany</span>'
    },
    "debt-covenants": {
      cmd: "omni-one debt-covenants --demo",
      output:
        '<span class="hl-dim"># Debt Schedule, Bank Covenants &amp; SOFR Rate-Shock Stress Engine (debt-1.0 · seed=42 · ADR-0019 · 0c drift)</span>\n' +
        '<span class="hl-ok">✓</span> Total Debt <span class="hl-ok">$1,180,000.00</span> (4 facilities) · Wtd Avg Effective APR <span class="hl-key">12.28%</span> · Status: <span class="hl-key">COVENANT_BREACH</span>\n' +
        '  TERM-01 <span class="hl-ok">$600,000</span> @ 8.50%/36m · REV-01 <span class="hl-ok">$310,000</span> @ SOFR+325bps (<span class="hl-ok">$110,000.00</span> avail) · LEASE-01 <span class="hl-ok">$120,000</span> @ 6.00%/24m\n' +
        '  RBF-01  <span class="hl-key">$150,000 @ 1.13x/7m</span> → True Effective APR <span class="hl-key">40.62%</span> (<span class="hl-key">49.10% EAR</span> · NTM $169,500.00)\n' +
        '<span class="hl-ok">✓</span> NTM Annual Debt Service <span class="hl-ok">$486,357.88</span> ($391,523.80 P + $74,384.08 I + $20,450.00 F)\n' +
        '<span class="hl-key">!</span> Covenants (EBITDA $480k · Cash $245k): DSCR <span class="hl-key">0.99x BREACH</span> (&gt;=1.25x · Cushion <span class="hl-key">-$127,947.35</span>) · FCCR <span class="hl-key">0.83x BREACH</span>\n' +
        '  PASS Gates: Leverage <span class="hl-ok">2.46x</span> (&lt;=3.50x) · Min Liquidity <span class="hl-ok">$245,000.00</span> (&gt;=$200k) · Current Ratio <span class="hl-ok">1.45x</span> (&gt;=1.20x)\n' +
        '<span class="hl-ok">✓</span> SOFR Shock Ladder: +0bps <span class="hl-ok">$74,384.08</span> (0.99x) · +100bps <span class="hl-key">+$3,100</span> (0.98x) · +200bps <span class="hl-key">+$6,200</span> (0.97x) · +300bps <span class="hl-key">+$9,300</span> (0.97x)\n' +
        '<span class="hl-ok">✓</span> Balanced Monthly CPA Journal <span class="hl-ok">$52,804.83</span> DR == CR · <span class="hl-ok">amortization_conservation_verified: TRUE</span> · <span class="hl-ok">debt_service_conservation_verified: TRUE</span>\n' +
        '<span class="hl-ok">✓</span> RFC-6962 Sealed: <span class="hl-dim">merkle_root 4acea8676a3bd99afeda44c27bafbc8b…2ed3a1a05 · live in #debt-studio &amp; omni://shop/debt-covenants</span>'
    },
    "rev-rec": {
      cmd: "omni-one rev-rec --demo",
      output:
        '<span class="hl-dim"># ASC 606 Revenue Recognition &amp; Deferred Revenue Waterfall (revrec-1.0 · seed=42 · ADR-0019 · 0c drift)</span>\n' +
        '<span class="hl-ok">✓</span> Portfolio: <span class="hl-ok">4 contracts</span> across <span class="hl-ok">2026-10 → 2028-10</span> (25 mo) · Status: <span class="hl-ok">AUDIT_READY</span> · Book-to-Bill <span class="hl-ok">1.49x</span>\n' +
        '<span class="hl-ok">✓</span> Gross TCV <span class="hl-ok">$112,500.00</span> − Credit Memos <span class="hl-key">$500.00</span> = Net TCV <span class="hl-ok">$112,000.00</span> (CTR-001 SSP Bundle Disc <span class="hl-ok">$4,000.00 / 10.00%</span>)\n' +
        '<span class="hl-ok">✓</span> 2026-12 Rollforward: Beg <span class="hl-ok">$74,500.00</span> + Billings <span class="hl-ok">$18,500.00</span> − CM <span class="hl-key">$500.00</span> − Recog <span class="hl-ok">$12,100.00</span> = End Def <span class="hl-ok">$80,400.00</span>\n' +
        '<span class="hl-ok">✓</span> Liability Split: Short-Term (&lt;=12m) <span class="hl-ok">$60,400.00</span> (75.12%) + Long-Term (&gt;12m) <span class="hl-ok">$20,000.00</span> (24.88%) == <span class="hl-ok">$80,400.00</span>\n' +
        '<span class="hl-ok">✓</span> Gift Card Breakage (CTR-004 · 8.0%): 2026-12 <span class="hl-ok">$400.00</span> (Cumulative <span class="hl-ok">$600.00</span>)\n' +
        '<span class="hl-ok">✓</span> 4-Way Proof: <span class="hl-ok">ssp_conservation_verified</span> · <span class="hl-ok">recognition_conservation_verified</span> · <span class="hl-ok">rollforward_conservation_verified</span> · <span class="hl-ok">liability_split_verified</span>\n' +
        '<span class="hl-ok">✓</span> Balanced CPA Journal (2026-12) <span class="hl-ok">$31,100.00</span> DR == CR · <span class="hl-dim">merkle_root 2c167e28de6f3895d32b3c82e018d9ef…7f24969 · omni://shop/rev-rec</span>'
    },
    "treasury-sweep": {
      cmd: "omni-one treasury-sweep --demo",
      output:
        '<span class="hl-dim"># Corporate Treasury FDIC Sweep &amp; US T-Bill Yield Ladder Optimizer (treasury-1.0 · seed=42 · ADR-0020 · 0c drift)</span>\n' +
        '<span class="hl-key">!</span> Status: <span class="hl-key">FDIC_RISK_CRITICAL</span> · Total Cash <span class="hl-ok">$1,450,000.00</span> (CHK-01 $920k · SAV-01 $380k · CHK-02 $150k)\n' +
        '<span class="hl-ok">✓</span> FDIC Exposure: Pre-Sweep Uninsured <span class="hl-key">$800,000.00 (55.17%)</span> → Post-Sweep Uninsured <span class="hl-ok">$0.00 (0.00%)</span>\n' +
        '<span class="hl-ok">✓</span> Post-Sweep Ladder (0c): Checking <span class="hl-ok">$200,000</span> ($50k+$150k) · MMF-GOV <span class="hl-ok">$250,000</span> (4.45%/4.91% TEY · T+0 $450,000 / 31.03%)\n' +
        '  US T-Bills: TBILL-4W <span class="hl-ok">$328,621.91</span> (4.65%) · TBILL-13W <span class="hl-ok">$339,222.61</span> (4.80%) · TBILL-26W <span class="hl-ok">$332,155.48</span> (4.70%)\n' +
        '<span class="hl-ok">✓</span> Yield Lift: Blended APY <span class="hl-dim">0.37%</span> → <span class="hl-ok">4.03% (+366 bps)</span> · CA State-Tax-Equivalent APY (9.30%): <span class="hl-ok">4.45%</span>\n' +
        '<span class="hl-ok">✓</span> Annual Income: Gross <span class="hl-ok">+$53,114.92/yr</span> ($5,360 → $58,474.92) · After-Tax <span class="hl-ok">+$40,849.54/yr</span> · CA State Tax Saved <span class="hl-ok">$5,421.90/yr</span>\n' +
        '<span class="hl-ok">✓</span> 5-Way Proof: <span class="hl-ok">sweep_conservation_verified</span> · <span class="hl-ok">transfer_conservation_verified</span> · <span class="hl-ok">fdic_compliance_verified</span> · <span class="hl-ok">liquidity_floor_verified</span> · <span class="hl-ok">journal_balanced</span>\n' +
        '<span class="hl-ok">✓</span> 5 Transfers == Balanced CPA GL <span class="hl-ok">$1,250,000.00</span> DR == CR · <span class="hl-dim">merkle_root 4ea8830cb358fda66333eb1a379336a5…ead26e287 · #treasury-studio</span>'
    },
    "inventory-costing": {
      cmd: "omni-one inventory-costing --demo",
      output:
        '<span class="hl-dim"># ASC 330 Perpetual Inventory Costing (FIFO / LIFO / WAVG) &amp; LCNRV Auditor (invcost-1.0 · seed=42 · ADR-0020 · 0c drift)</span>\n' +
        '<span class="hl-key">!</span> Status: <span class="hl-key">WRITEDOWN_ACTION_REQUIRED</span> · 3 SKUs (<span class="hl-ok">940 GAFS u</span> → 540 sold → 400 ending) · GAFS <span class="hl-ok">$40,060.00</span> ($11,040 open + $29,020 purch)\n' +
        '<span class="hl-ok">✓</span> FIFO (default): COGS <span class="hl-ok">$23,700.00</span> · Gross End <span class="hl-ok">$16,360.00</span> · LCNRV Write-Down <span class="hl-key">$1,200.00</span> (SKU-CERAMIC-MUG) · Net End <span class="hl-ok">$15,160.00</span>\n' +
        '  LIFO:           COGS <span class="hl-ok">$25,595.00</span> · Gross End <span class="hl-dim">$14,465.00</span> · LCNRV Write-Down <span class="hl-key">$800.00</span> · Net End <span class="hl-ok">$13,665.00</span>\n' +
        '  WEIGHTED_AVG:   COGS <span class="hl-ok">$24,607.37</span> · Gross End <span class="hl-dim">$15,452.63</span> · LCNRV Write-Down <span class="hl-key">$1,008.00</span> · Net End <span class="hl-ok">$14,444.63</span>\n' +
        '<span class="hl-ok">✓</span> Exact LIFO Reserve Duality: <span class="hl-ok">$1,895.00</span> (FIFO_End − LIFO_End == LIFO_COGS − FIFO_COGS) · LIFO Tax Shield (25%): <span class="hl-ok">$473.75</span>\n' +
        '<span class="hl-ok">✓</span> 5-Way Proof: <span class="hl-ok">gafs_conservation_verified</span> · <span class="hl-ok">unit_conservation_verified</span> · <span class="hl-ok">lifo_reserve_verified</span> · <span class="hl-ok">lcnrv_conservation_verified</span> · <span class="hl-ok">journal_balanced</span>\n' +
        '<span class="hl-ok">✓</span> Balanced FIFO CPA GL <span class="hl-ok">$24,900.00</span> DR == CR (0c) · <span class="hl-dim">merkle_root 4c6bbbdd3352dba4ef108dea2e764b61…b2fe7c32 · omni://shop/inventory-costing</span>'
    },
    "tax-provision": {
      cmd: "omni-one tax-provision --demo",
      output:
        '<span class="hl-dim"># ASC 740 Corporate Income Tax Provision, Schedule M-1 Bridge &amp; IRC §41 R&amp;D Credit (taxprov-1.0 · seed=42 · ADR-0021 · 0c drift)</span>\n' +
        '<span class="hl-key">!</span> Status: <span class="hl-key">ESTIMATED_PAYMENT_DUE</span> · Tax Year <span class="hl-ok">2026</span> · Enacted Rates: Fed <span class="hl-ok">21.00%</span> · State <span class="hl-ok">6.50%</span> (net 5.135%) · Combined <span class="hl-ok">26.135%</span>\n' +
        '<span class="hl-ok">✓</span> Schedule M-1 Bridge: Pre-Tax Book <span class="hl-ok">$850,000.00</span> + Perm <span class="hl-key">+$15,000.00</span> + Temp <span class="hl-ok">-$25,000.00</span> = <span class="hl-ok">$840,000.00</span> M-1 Taxable\n' +
        '  IRC §164 State Deduction: <span class="hl-ok">-$54,600.00</span> → Federal Taxable Income <span class="hl-ok">$785,400.00</span>\n' +
        '<span class="hl-ok">✓</span> Current Tax: Gross <span class="hl-ok">$219,534.00</span> − IRC §41 ASC 14% R&amp;D Credit <span class="hl-ok">$37,800.00</span> = Net Current <span class="hl-ok">$181,734.00</span>\n' +
        '<span class="hl-ok">✓</span> ASC 740 Deferred: DTA <span class="hl-ok">$24,828.25</span> vs DTL <span class="hl-key">$31,362.00</span> → Net Deferred Expense <span class="hl-key">+$6,533.75</span>\n' +
        '<span class="hl-ok">✓</span> Total Tax Provision: <span class="hl-ok">$188,267.75</span> (<span class="hl-ok">ETR 22.15%</span> · -399 bps vs statutory · 0c bridge residual) · Net Income After Tax <span class="hl-ok">$661,732.25</span>\n' +
        '<span class="hl-key">!</span> IRC §6655 Safe Harbor: <span class="hl-ok">$160,000.00</span> (4 × $40,000) · Paid YTD $120,000.00 → <span class="hl-key">Q4 Cash Due $40,000.00</span> (2026-12-15)\n' +
        '<span class="hl-ok">✓</span> 5-Way Proof: <span class="hl-ok">m1_bridge_verified</span> · <span class="hl-ok">provision_conservation_verified</span> · <span class="hl-ok">etr_reconciliation_verified</span> · <span class="hl-ok">quarterly_schedule_verified</span> · <span class="hl-ok">journal_balanced</span>\n' +
        '<span class="hl-ok">✓</span> Balanced 7-line CPA GL <span class="hl-ok">$213,096.00</span> DR == CR (0c) · <span class="hl-dim">merkle_root dac3f7d730d7fffe59a6c5f1ddea4ab7…74d4cc1 · omni://shop/tax-provision</span>'
    },
    "board-pack": {
      cmd: "omni-one board-pack --demo --html-out ./omni-board-pack.html",
      output:
        '<span class="hl-dim"># 8-Engine Boardroom Governance &amp; Merkle-of-Merkles Orchestrator (boardpack-1.0 · seed=42 · ADR-0021 · 40 CLI Tabs Milestone!)</span>\n' +
        '<span class="hl-key">!</span> Status: <span class="hl-key">CRITICAL_GOVERNANCE_ALERT</span> · Board Readiness Score: <span class="hl-key">63 / 100 (Grade D)</span> · 8/8 Live Engines Composed\n' +
        '  Pillars: GAAP 3-Stmt <span class="hl-ok">15/15</span> · SaaS ARR <span class="hl-ok">10/12</span> · Cash Runway <span class="hl-key">4/13</span> · Cap Table <span class="hl-key">8/12</span>\n' +
        '           Debt Cov <span class="hl-key">4/15</span> · Treasury FDIC <span class="hl-key">4/11</span> · ASC 606 Rev-Rec <span class="hl-ok">10/11</span> · Interco Consol <span class="hl-key">8/11</span>\n' +
        '<span class="hl-key">!</span> 9 Ranked Board Resolutions: <span class="hl-key">#1</span> Cure DSCR 0.99x/FCCR 0.83x breach ($1.18M) · <span class="hl-key">#2</span> Eliminate $800k FDIC exposure (+$53.1k/yr)\n' +
        '  <span class="hl-key">#3</span> Prevent Day-3 cash squeeze via NET15 · <span class="hl-key">#4</span> Review Founder 49.96% control governance\n' +
        '<span class="hl-ok">✓</span> 4 Master Invariants: <span class="hl-ok">all_subengines_verified</span> · <span class="hl-ok">governance_score_valid</span> · <span class="hl-ok">merkle_chain_verified</span> · <span class="hl-ok">strict_csp_html_verified</span>\n' +
        '<span class="hl-ok">✓</span> Strict-CSP Zero-CDN HTML Packet: <span class="hl-ok">28,093 bytes</span> (default-src \'none\') → <span class="hl-key">./omni-board-pack.html</span>\n' +
        '<span class="hl-ok">✓</span> Merkle-of-Merkles Master Root (8 leaves, depth 3): <span class="hl-dim">88a5c4d13a600255bf5d1b409c7701db…bf1351d5c · live in #board-studio</span>'
    },
    "lease-accounting": {
      cmd: "omni-one lease-accounting --demo",
      output:
        '<span class="hl-dim"># FASB ASC 842 / IFRS 16 Lease Accounting, ROU Asset &amp; Footnote Maturity Engine (lease842-1.0 · ADR-0022 · 0c drift)</span>\n' +
        '<span class="hl-ok">✓</span> Status: <span class="hl-ok">ASC842_COMPLIANT</span> · 3 Leases (2 Operating: <span class="hl-key">LSE-WH-01</span> Dallas Warehouse 36m w/ 2m free-rent + 3% esc, <span class="hl-key">LSE-HQ-02</span> HQ Studio 24m; 1 Finance: <span class="hl-key">LSE-EQ-03</span> Packaging 36m)\n' +
        '<span class="hl-ok">✓</span> Initial ROU Asset: <span class="hl-ok">$677,584.19</span> · Initial Lease Liability: <span class="hl-ok">$673,584.19</span> (ST <span class="hl-ok">$222,291.41</span> + LT <span class="hl-ok">$451,292.78</span> · 0c drift)\n' +
        '<span class="hl-ok">✓</span> ASC 842 Footnote Maturity Tie-Out: Undiscounted <span class="hl-ok">$740,289.60</span> − Imputed Interest <span class="hl-key">$66,705.41</span> == <span class="hl-ok">$673,584.19</span> (0c drift)\n' +
        '  Weighted-Avg Remaining Term: <span class="hl-ok">32.58 mo</span> (2.72 yr) · Weighted-Avg IBR: <span class="hl-ok">6.52%</span>\n' +
        '<span class="hl-ok">✓</span> Period-1 Expense: <span class="hl-ok">$23,826.10</span> vs Cash <span class="hl-dim">$11,700.00</span> (LSE-WH-01 free-rent liability accretion <span class="hl-key">+$2,081.58</span> M1 / <span class="hl-key">+$2,093.03</span> M2)\n' +
        '<span class="hl-ok">✓</span> 6-Way Proof: <span class="hl-ok">liability_conservation_verified</span> · <span class="hl-ok">rou_conservation_verified</span> · <span class="hl-ok">straight_line_verified</span> · <span class="hl-ok">maturity_tieout_verified</span> · <span class="hl-ok">liability_split_verified</span> · <span class="hl-ok">journal_balanced</span>\n' +
        '<span class="hl-ok">✓</span> Balanced 14-line CPA GL <span class="hl-ok">$709,449.81</span> DR == CR (0c) · <span class="hl-dim">merkle_root 2cc5a181ee60dab60ad7f891263abd07…f59bb31 · omni://shop/lease-accounting</span>'
    },
    valuation: {
      cmd: "omni-one valuation --demo",
      output:
        '<span class="hl-dim"># 5-Year CAPM/WACC DCF, EV-to-Equity Bridge &amp; Comps Football Field Valuation Engine (valuation-1.0 · ADR-0022 · 0c drift)</span>\n' +
        '<span class="hl-key">!</span> Status: <span class="hl-key">TERMINAL_VALUE_HEAVY</span> · CAPM WACC <span class="hl-ok">12.48125%</span> (Ke <span class="hl-ok">13.625%</span> · After-Tax Kd <span class="hl-ok">6.00%</span> · 85/15 capital weights)\n' +
        '<span class="hl-ok">✓</span> PV Explicit 5-Yr UFCF: <span class="hl-ok">$5,824,426.34</span> · Gordon EV (3.00% g): <span class="hl-ok">$22,239,234.44</span> ($1.3229/sh) · Exit Mult EV (9.0x): <span class="hl-ok">$26,915,641.18</span> ($1.5978/sh)\n' +
        '<span class="hl-ok">✓</span> Blended DCF EV: <span class="hl-ok">$24,577,437.81</span> (TV Share 76.30%) · EV Bridge: −Debt $1,180,000 +Cash $1,450,000 (Net Cash <span class="hl-ok">+$270,000.00</span>)\n' +
        '<span class="hl-ok">✓</span> Blended Equity Value: <span class="hl-ok">$24,847,437.81</span> · Implied Share Price: <span class="hl-ok">$1.4604/sh</span> (17,014,513 FD) · Rule-of-40: <span class="hl-ok">50.00%</span> (RULE_OF_40_OUTPERFORMER)\n' +
        '<span class="hl-ok">✓</span> Composite 60/40 Football Field EV: <span class="hl-ok">$16.58M – $19.68M – $23.50M</span> (5-Method Span $5.40M – $30.51M)\n' +
        '<span class="hl-ok">✓</span> 4-Way Proof: <span class="hl-ok">ufcf_conservation_verified</span> · <span class="hl-ok">dcf_conservation_verified</span> · <span class="hl-ok">ev_bridge_verified</span> · <span class="hl-ok">sensitivity_monotonicity_verified</span>\n' +
        '<span class="hl-ok">✓</span> Merkle Root (13 leaves): <span class="hl-dim">a8bdace96e4ef0c3961a35cdf46a4112…60cd200 · live in #valuation-studio · omni://shop/valuation</span>'
    }
  };

  const tools = window.OmniDocsData.MCP_TOOLS;
  const byId = id => document.getElementById(id);
  const picker = byId("topic");
  const commands = Object.keys(SESSIONS).sort();
  const purposes = {
    onboard: "Create a workspace and try a sample report",
    mcp: "Update the Claude Desktop configuration to connect Omni-One",
    prove: "Save proof of the profit figure from a report folder",
    watch: "Watch the inbox and build reports as new files arrive"
  };
  for (const tool of tools) {
    if (tool.command) purposes[tool.command] = tool.desc;
  }
  try {
    if (localStorage.getItem("omni_showcase_theme") === "dark") document.documentElement.dataset.theme = "dark";
  } catch (_) {}

  function showSelection() {
    const [section, key] = location.hash.slice(1).split("/");
    const isTool = section === "tools";
    const mode = isTool ? "tools" : "commands";
    if (picker.dataset.mode !== mode) {
      picker.dataset.mode = mode;
      byId("topicLabel").textContent = isTool ? "Choose a tool" : "Choose a command";
      const names = isTool ? tools.map(tool => tool.name).sort() : commands;
      picker.replaceChildren(...names.map(name => new Option(name, name)));
      document.querySelectorAll(".reader-tabs a").forEach(link => {
        if (link.hash === "#" + mode) link.setAttribute("aria-current", "page");
        else link.removeAttribute("aria-current");
      });
    }
    const tool = tools.find(t => t.name === key) || tools[0];
    const command = commands.includes(key) ? key : "onboard";
    picker.value = isTool ? tool.name : command;
    byId("purpose").textContent = isTool ? tool.desc : purposes[command];
    byId("snippet").textContent = isTool ? tool.name : SESSIONS[command].cmd;
    byId("copy").textContent = isTool ? "Copy tool name" : "Copy command";
    byId("copyStatus").textContent = "";
    byId("related").hidden = !isTool || !tool.command;
    if (tool.command) byId("related").href = "#commands/" + tool.command;
    byId("sample").open = false;
    byId("sample").hidden = isTool;
    byId("output").innerHTML = isTool ? "" : SESSIONS[command].output;
    document.title = picker.value + " · Omni-One developer tools";
  }

  picker.addEventListener("change", () => {
    location.hash = picker.dataset.mode + "/" + picker.value;
  });
  byId("copy").addEventListener("click", async () => {
    try {
      await navigator.clipboard.writeText(byId("snippet").textContent);
      byId("copyStatus").textContent = "Copied to clipboard.";
    } catch (_) {
      window.getSelection().selectAllChildren(byId("snippet"));
      byId("copyStatus").textContent = "Use Copy on the selected text.";
    }
  });
  window.addEventListener("hashchange", showSelection);
  showSelection();
})();
