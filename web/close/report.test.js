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
  for (const [key, value] of Object.entries(page.state.close.kpis)) assert.equal(report.kpis[key],value,key);
  assert.equal(accountant.buildPL(report).profit,0);
  assert.equal(saved.csv.split("Check stock").length,2);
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
