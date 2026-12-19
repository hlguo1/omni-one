// Run with node --test web/close/report.test.js. No browser or network required.
const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const vm = require("node:vm");
const accountant = require("../accountant/app.js");
const proofs = require("../assets/crypto-vcp.js");

function load() {
  const page = vm.createContext({window: {}, document: {readyState:"loading", addEventListener() {}, getElementById() {return null;}}});
  for (const file of ["sample.js", "app.js"]) {
    vm.runInContext(fs.readFileSync(__dirname + "/" + file, "utf8"), page);
  }
  return page;
}

test("offline demo links use the current shell and leave server requests alone", async () => {
  const scope = "https://example.test/omni-one/close/";
  const handlers = {};
  const worker = {
    URL,
    self: {
      registration: {scope}, location: new URL(scope),
      addEventListener(name, callback) { handlers[name] = callback; }
    },
    caches: {open: async () => ({match: async key => key.url || key})}
  };
  vm.runInNewContext(fs.readFileSync(__dirname + "/sw.js", "utf8"), worker);
  function request(path, method = "GET", mode = "navigate") {
    let result;
    handlers.fetch({
      request: {url: new URL(path, scope).href, method, mode},
      respondWith(response) { result = response; }
    });
    return result;
  }
  assert.equal(await request("?demo=1"), scope + "index.html");
  assert.equal(await request("index.html?demo=1&tab=replies"), scope + "index.html");
  assert.equal(await request("templates/orders.csv", "GET", "cors"), scope + "templates/orders.csv");
  assert.equal(request("/api/v1/seller/close", "POST"), undefined);
  assert.equal(request("/api/v1/seller/close.csv"), undefined);
  assert.equal(request("https://other.test/omni-one/close/"), undefined);
});

test("export the open report including zero amounts and read it back in Accountant", () => {
  const page = load();
  page.state.source = "upload";
  page.state.close = {
    date: "2026-11-05", shop: "A, B", headline: "Two orders",
    kpis: {orders:2, gmv:41, fees:0, shipping:1, cogs:40, true_profit:0, margin_pct:0},
    do_today:["Check stock"]
  };
  let saved;
  page.saveTextFile = (name, csv) => { saved = {name, csv}; };
  page.downloadCSV();
  assert.equal(saved.name,"close.csv");
  const report = accountant.parseCloseCSV(saved.csv);
  assert.equal(report.shop,"A, B");
  for (const [key, value] of Object.entries(page.state.close.kpis)) assert.equal(report.kpis[key],value,key);
  assert.equal(accountant.buildPL(report).profit,0);
  assert.equal(saved.csv.split("Check stock").length,2);
});

test("planning handles zero, shortfalls and fractional reserves without changing the report", () => {
  const page = load();
  const sample = page.window.OMNI_SAMPLE;
  const before = JSON.stringify(sample);
  assert.equal(page.computeSafeToSpend(sample, 25, "86.82").safe_to_spend, 0);
  assert.equal(page.computeSafeToSpend(sample, 25, "100").safe_to_spend, -13.18);
  assert.equal(page.computeSafeToSpend(sample, 12.5, 0).tax_vault, 21.14);
  assert.equal(page.computeSafeToSpend({kpis:{true_profit:-0.01}}, 25, 1).safe_to_spend, -1.01);
  assert.equal(JSON.stringify(sample), before);
});

test("the cost worksheet contains only uncertain products and leaves prices blank", () => {
  const page = load();
  const rows = page.uncertainCosts({sku_pnl:[
    {product:"Blue Mug", unit_cogs:7},
    {product:"Cup, small", unit_cogs:5, supplier:"A", cogs_fuzzy_matched:true},
    {product:"=formula", unit_cogs:4, cogs_unmatched:true}
  ]});
  assert.equal(page.costWorksheet(rows), "product,unit_cost,supplier\r\n\"Cup, small\",,A\r\n'=formula,,\r\n");
});

test("local file checks flag blank templates and reports while allowing sales rows", async () => {
  const page = load();
  page.document.getElementById = () => ({accept:".csv,.json"});
  const check = text => page.inspectFile({name:"orders.csv",size:text.length,slice:()=>({text:async()=>text})});
  assert.match(await check("product,sales\r\n"), /No data rows/);
  assert.match(await check("\uFEFFDAILY CLOSE,2026-11-05\nmetric,value"), /Accountant/);
  assert.equal(await check("product,sales\nMug,10"), "");
});

test("reply filters and bulk copy respect handled status and private evidence", () => {
  const page = load();
  const sample = page.window.OMNI_SAMPLE;
  const before = JSON.stringify(sample);
  page.state.close = sample;
  const [first, second] = sample.reply_queue;
  page.draftEdits.set(first, "already sent");
  page.draftEdits.set(second, "Please send your order number.");
  page.handledReplies.add(first);
  page.state.filters.channel = "dm";
  let copied;
  page.copyText = text => { copied = text; };
  page.copyAllReplies();
  assert.equal(copied, "Please send your order number.");
  page.state.filters.handled = "handled";
  assert.equal(page.filteredReplies(sample.reply_queue)[0], first);
  page.handledReplies.delete(first);
  assert.equal(page.filteredReplies(sample.reply_queue).length, 0);
  assert.equal(JSON.stringify(sample), before);
});

test("Accountant distinguishes missing costs from zero and never compares an orders export", () => {
  const report = accountant.readReview(accountant.DEMO_CSV);
  assert.equal(report.shop, "our shop");
  assert.ok(accountant.buildPL(report).warnings.some(w => w.code === "ESTIMATED_FEES"));
  assert.throws(() => accountant.readReview("product,sales\nMug,30"), /Daily Close/);
  assert.throws(() => accountant.readReview(accountant.DEMO_CSV.replace("fees,16.71", "fees,")), /Fees/);
  const other = accountant.readReview(JSON.stringify({kpis:{gmv:200,fees:0,shipping:10,cogs:60,true_profit:999}}));
  const diff = accountant.compareReports(report, other);
  assert.equal(diff[1].change, 1671);
  assert.equal(diff.at(-1).change, 3909);
  assert.equal(accountant.compareReports(other, report).at(-1).change, -3909);
  assert.equal(accountant.compareReports(report, report).at(-1).change, 0);
});

test("checklist identity distinguishes same-day shops and corrected reports", () => {
  const read = (shop,fees) => accountant.readReview(JSON.stringify({
    date:"2026-11-05", shop, kpis:{gmv:10, fees, shipping:0, cogs:2}
  })).reviewId;
  assert.equal(read("A",1),read("A",1));
  assert.notEqual(read("A",1),read("B",1));
  assert.notEqual(read("A",1),read("A",2));
  assert.match(read("A",1), /^[a-f0-9]{64}$/);
});

test("sample, proof lab certificates and accountant agree", async () => {
  const page = load();
  const sample = page.window.OMNI_SAMPLE;
  const proof = sample.full_proof;
  assert.equal(page.computeSafeToSpend(sample,25).safe_to_spend,86.82);
  assert.equal(page.computeSafeToSpend({kpis:{true_profit:1.02}},25).tax_vault,0.26);
  assert.equal((await accountant.verifyVcpOffline(proof,sample,proof.chain_hash)).verified,true);
  assert.equal((await accountant.verifyVcpOffline(proof,sample,"0".repeat(64))).verified,false);
  for (const key of Object.keys(proofs.GOLDEN_PROOFS)) {
    const claim = proof.claims.find(c => c.claim_id === key);
    const cert = proofs.buildDownloadableCertificate(key,claim.value);
    assert.equal(cert.close_digest,proof.close_digest);
    assert.equal(cert.evidence_root,proof.evidence_root);
    assert.equal((await accountant.verifyClaimDisclosureOffline(cert)).verified,true);
    cert.claim.value += 1;
    assert.equal((await accountant.verifyClaimDisclosureOffline(cert)).verified,false);
  }
});

test("fee examples show the correct direction, including the fixed fee per order", () => {
  const fees = accountant.benchmarkFees(274,16.71,8);
  assert.equal(fees.find(f => f.id === "shopify").delta,-6.36);
  assert.equal(fees.find(f => f.id === "etsy").delta,12.92);
});
