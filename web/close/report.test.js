// Run with node --test web/close/report.test.js. No browser or network required.
const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const vm = require("node:vm");
const accountant = require("../accountant/app.js");
const proofs = require("../assets/crypto-vcp.js");

function load() {
  const page = vm.createContext({window: {}, document: {readyState:"loading", addEventListener() {}, getElementById() {return null;}}});
  for (const file of ["sample.js", "practice.js", "app.js"]) {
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
  assert.equal(await request("index.html?practice=mugs"), scope + "index.html");
  assert.equal(await request("practice.js", "GET", "cors"), scope + "practice.js");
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
  for (const key of ["inputs_root", "evidence_root", "close_digest", "chain_hash"]) {
    assert.match(proof[key], /^[0-9a-f]{64}$/, key);
  }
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

test("a one-cent change in the Portal fails in Accountant and leaves the sample intact", async () => {
  const key = "kpi:true_profit";
  const copy = proofs.buildDownloadableCertificate(key, 169.10);
  assert.equal(copy.verified, false);
  assert.equal((await accountant.verifyClaimDisclosureOffline(copy)).verified, false);
  assert.equal(proofs.GOLDEN_PROOFS[key].claim.value, 169.09);
  const original = proofs.buildDownloadableCertificate(key, 169.09);
  assert.equal(original.verified, true);
  assert.equal((await accountant.verifyClaimDisclosureOffline(original)).verified, true);
});

test("fee examples show the correct direction, including the fixed fee per order", () => {
  const fees = accountant.benchmarkFees(274,16.71,8);
  assert.equal(fees.find(f => f.id === "shopify").delta,-6.36);
  assert.equal(fees.find(f => f.id === "etsy").delta,12.92);
});

test("practice files use the downloadable headers and pass the normal upload checks", async () => {
  const page = load();
  const html = fs.readFileSync(__dirname + "/index.html", "utf8");
  const accept = html.match(/id="fileInput"[^>]*accept="([^"]+)"/)[1];
  page.document.getElementById = () => ({accept});
  const files = page.window.OMNI_PRACTICE;
  assert.deepEqual(Array.from(files, f => f.name), ["orders.csv", "supplier_costs.csv", "inventory.csv"]);
  for (const {name, csv} of files) {
    const template = fs.readFileSync(__dirname + "/templates/" + name, "utf8").trim();
    assert.equal(csv.split("\r\n")[0], template);
    assert.equal(await page.inspectFile({name, size:csv.length, slice:() => ({text:async () => csv})}), "");
  }
});

test("quote drafts include only the selected supplier’s items and separate missing suppliers", () => {
  const page = load();
  const report = {locale:"en", shop:"Ceramics", reorder_sheet:[
    {supplier:"A", product:"Mug", reorder_qty:3},
    {supplier:"B", product:"Tea pot", reorder_qty:4},
    {supplier:" A ", product:"Plate", reorder_qty:1},
    {supplier:"B", product:"Bowl", reorder_qty:0},
    {supplier:"see inventory.csv supplier column", product:"Spoon", reorder_qty:2},
    {supplier:"", product:"Fork", reorder_qty:2}
  ]};
  const original = JSON.stringify(report);
  const quotes = page.supplierQuotes(report);
  assert.deepEqual(Array.from(quotes, q => q.name), ["A", "B", "", ""]);
  assert.match(quotes[0].draft, /Mug × 3\n• Plate × 1\n\nCeramics$/);
  assert.doesNotMatch(quotes[0].draft, /Tea pot|Bowl|Spoon|Fork/);
  assert.match(quotes[1].draft, /Tea pot × 4/);
  assert.doesNotMatch(quotes[1].draft, /Bowl/);
  assert.doesNotMatch(quotes[2].draft, /Fork|inventory.csv/);
  assert.equal(JSON.stringify(report), original);
});

test("a single supplier needs no picker, switching preserves edits and reset affects only one draft", () => {
  const page = load();
  const fields = {};
  function element() {
    return {
      children: [], setAttribute(key, val) { this[key] = val; }, removeAttribute(key) { delete this[key]; },
      replaceChildren() { this.children = []; }, appendChild(el) { this.children.push(el); },
      add(el) { this.children.push(el); }, focus() {}
    };
  }
  page.document.createElement = element;
  page.document.getElementById = id => fields[id] ||= element();
  page.Option = function (label, value) { this.label = label; this.value = value; };
  const report = page.window.OMNI_SAMPLE;
  page.renderSupplierQuotes(report);
  assert.equal(fields.supplierName.textContent, "Acme Textiles");
  assert.ok(fields.supplierChoices.hidden && fields.supplierSelect.hidden && !fields.supplierName.hidden);
  assert.doesNotMatch(fields.poPre.value, /our shop/);
  const many = Array.from({length:6}, (_, n) => ({product:"Cup " + n, supplier:"Shop " + n, reorder_qty:n + 1}));
  page.renderSupplierQuotes({reorder_sheet:many.slice(0, 2)});
  assert.ok(!fields.supplierChoices.hidden && fields.supplierSelect.hidden);
  fields.poPre.value = "My edited request";
  fields.poPre.oninput();
  fields.supplierChoices.children[1].onclick();
  fields.poPre.value = " ";
  fields.poPre.oninput();
  assert.ok(fields.btnCopyPO2.disabled && fields.btnDownloadPO.disabled);
  fields.resetQuote.onclick();
  assert.match(fields.poPre.value, /Cup 1 × 2/);
  fields.supplierChoices.children[0].onclick();
  assert.equal(fields.poPre.value, "My edited request");
  assert.equal(fields.quotePrint.textContent, fields.poPre.value);
  page.renderSupplierQuotes({reorder_sheet:many});
  assert.ok(fields.supplierChoices.hidden && !fields.supplierSelect.hidden);
  fields.supplierSelect.selectedIndex = 5;
  fields.supplierSelect.onchange();
  assert.match(fields.poPre.value, /Cup 5 × 6/);
  page.renderSupplierQuotes({reorder_sheet:[]});
  assert.ok(fields.quoteBox.hidden && !fields.poPre.value && !fields.quotePrint.textContent);
});
