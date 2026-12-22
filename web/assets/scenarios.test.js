// Run the shipped renderers and their input handlers offline, without a browser dependency.
const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const vm = require("node:vm");

function loadScenarios() {
  const html = fs.readFileSync(__dirname + "/../index.html", "utf8");
  const deck = html.slice(html.indexOf('<section id="studio-deck"'), html.indexOf('<section id="launch-doors"'));
  const elements = new Map();
  function element(key) {
    if (!elements.has(key)) {
      elements.set(key, {
        dataset: {}, children: [], classList: {toggle() {}},
        addEventListener(name, handler) { this[name] = handler; },
        getAttribute(name) { return this[name]; },
        setAttribute(name, value) { this[name] = value; },
        querySelector(sel) { return element(key + " " + sel); },
        querySelectorAll() { return []; }
      });
    }
    return elements.get(key);
  }
  for (const [, id, attrs] of deck.matchAll(/\bid="([^"]+)"([^>]*)>/g)) {
    const el = element(id);
    if (id.startsWith("summary-")) el.parentElement = {hidden: true};
    for (const [, attr, value] of attrs.matchAll(/(value|min|max|step)="([^"]+)"/g)) el[attr] = value;
  }
  for (const id of ["spPlateCaption","adjustExample","spUrgentNote","exampleFigures"]) element(id);
  const document = {
    documentElement: element("html"), addEventListener() {}, querySelectorAll() { return []; },
    getElementById(id) { return elements.get(id) || null; },
    querySelector: element
  };
  const page = vm.createContext({
    window: {location: {hash: ""}, addEventListener() {}}, location: {hash: ""}, document, TextEncoder
  });
  for (const file of ["docs-data.js", "crypto-vcp.js", "showcase.js"]) {
    vm.runInContext(fs.readFileSync(__dirname + "/" + file, "utf8"), page, {filename: file});
  }
  return {
    element,
    answer: key => element(key + "-studio .scenario-answer").textContent,
    numbers: key => ["visual", "facts"].map(part => element(key + "-studio .scenario-" + part).innerHTML).join(" ")
  };
}

test("all nine scenarios show results computed from the sample inputs", () => {
  const {answer, numbers, element} = loadScenarios();
  assert.match(answer("runway"), /\$173\.40 short on day 3/);
  assert.match(answer("poas"), /\$463\.30/);
  assert.match(numbers("nexus"), /\$14,791\.68/);
  assert.match(numbers("debt"), /\$1,180,000/);
  assert.match(element("debt-svg").innerHTML, /40\.62% APR/);
  assert.match(numbers("treasury"), /\$800,000.*4\.03%/);
  assert.doesNotMatch(element("treasury-svg").innerHTML, /0\.0% Risk|100% PROTECTED/i);
  assert.match(numbers("captable"), /17,014,513.*\$11,101,633\.37/);
  assert.match(answer("captable"), /49\.96%/);
  assert.match(element("captable-svg").innerHTML, />49\.96%<\/text>/);
  assert.match(numbers("valuation"), /\$24\.58M.*\$24\.85M.*\$1\.4604/);
  assert.match(answer("board"), /3 urgent/);
  assert.match(answer("vcp"), /match/);
});

test("changes update only their own scenario and an empty amount cannot pass a report check", () => {
  const {element, answer} = loadScenarios();
  for (const id of ["poas-rev", "val-wacc", "val-net-cash"]) {
    const {value, min, step} = element(id);
    const steps = (Number(value) - Number(min)) / Number(step);
    assert.ok(Math.abs(steps - Math.round(steps)) < 1e-8, id);
  }
  const ads = element("poas-spend");
  ads.value = "5000";
  ads.input();
  assert.match(answer("poas"), /\$2,136\.70 short/);
  assert.match(answer("runway"), /\$173\.40/);
  const amount = element("vcp-claim-input");
  amount.value = "169.10";
  amount.input();
  assert.match(answer("vcp"), /\$0\.01 higher/);
  amount.value = "";
  amount.input();
  assert.equal(amount["aria-invalid"], "true");
  assert.equal(element("#vcp-studio .scenario-details").hidden, true);
});

test("all seven diagrams have readable summaries without a topic click", () => {
  const {element} = loadScenarios();
  for (const amount of ["$104.91", "$42.27", "$40.00", "$86.82"]) {
    assert.ok(element("exampleFigures").innerHTML.includes(amount));
    assert.ok(element("summary-04").innerHTML.includes(amount));
  }
  for (const id of ["04", "01", "06", "05", "02", "03", "07"]) {
    const summary = element("summary-" + id);
    assert.equal(summary.parentElement.hidden, false);
    assert.match(summary.innerHTML, /money-flow|diagram-steps|diagram-chart/);
  }
});

test("the Guide calculator matches the Portal shops and keeps shortfalls signed", () => {
  const data = require("./docs-data.js");
  const guide = vm.createContext({});
  vm.runInContext(fs.readFileSync(__dirname + "/../guide/guide.js", "utf8"), guide);
  const examples = vm.runInContext("planExamples", guide);
  for (const shop of Object.values(data.PERSONAS)) {
    const plan = guide.planAmounts(examples[shop.id].map(n => Math.round(n * 100)));
    assert.equal(plan.sales, Math.round(shop.gmv * 100));
    assert.equal(plan.profit, Math.round(shop.trueProfit * 100));
    assert.equal(plan.stock, Math.round(shop.restock * 100));
    assert.equal(plan.left, plan.profit - Math.round(plan.profit / 4) - plan.stock);
  }
  assert.equal(guide.planAmounts([27400, 1671, 2400, 6420, 2500, 4000, 10000]).left, -1318);
  assert.equal(guide.planAmounts([2, 0, 0, 0, 2500, 0, 0]).tax, 1);
  const loss = guide.planAmounts([0, 0, 0, 100, 2500, 0, 0]);
  assert.equal(loss.tax, 0);
  assert.equal(loss.left, -100);
});
