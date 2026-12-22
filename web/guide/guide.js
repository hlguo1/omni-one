"use strict";

// Use cents and basis points. The input limits keep the intermediate products safe.
function planAmounts([sales, fees, shipping, goods, bps, stock, bills]) {
  const costs = fees + shipping + goods;
  const profit = sales - costs;
  const tax = Math.round(Math.max(0, profit) * bps / 10000);
  const left = profit - tax - stock - bills;
  return { sales, costs, profit, tax, stock, bills, left };
}

const planExamples = {
  maya: [274, 16.71, 24, 64.20, 25, 40, 0],
  carlos: [4280, 210.40, 385, 1470, 25, 540, 0],
  priya: [47615.33, 2800.01, 3600, 27000, 25, 1273.60, 0],
  weekend: [1850, 118.40, 162, 495, 25, 320, 0],
  tight: [920, 138, 145, 410, 25, 210, 0]
};

function initGuide() {
  const el = id => document.getElementById(id);
  const topics = Array.from(document.querySelectorAll(".topics a"));
  const menu = el("topicSelect");
  for (const link of topics) menu.add(new Option(link.textContent, link.dataset.role));
  menu.onchange = () => { location.hash = menu.value; };
  function navigate(event) {
    const current = topics.find(link => link.hash === location.hash) || topics[0];
    for (const link of topics) {
      el("rp-" + link.dataset.role).hidden = link !== current;
      if (link === current) link.setAttribute("aria-current", "page");
      else link.removeAttribute("aria-current");
    }
    menu.value = current.dataset.role;
    document.title = current.textContent + " · Omni-One Guide";
    if (event) {
      const title = el("rp-" + menu.value).querySelector("h1");
      title.tabIndex = -1;
      title.focus({preventScroll: true});
      window.scrollTo(0, 0);
    }
  }
  addEventListener("hashchange", navigate);
  navigate();

  function choices(key, update) {
    const buttons = document.querySelectorAll("[data-" + key + "]");
    buttons.forEach(button => {
      button.onclick = () => {
        buttons.forEach(b => b.setAttribute("aria-pressed", String(b === button)));
        update(button.dataset[key]);
      };
    });
  }
  choices("review", key => {
    for (const panel of document.querySelectorAll(".review > div")) {
      panel.hidden = panel.id !== "review-" + key;
    }
  });

  const explanations = {
    date: "Sale date in YYYY-MM-DD format.",
    order_id: "Order number from your shop.",
    product: "Use the same name in all three files.",
    quantity: "Number of units sold.",
    sales: "Total for all units before fees and shipping.",
    fees: "Enter 0 for no fee. A blank fee triggers an estimate.",
    shipping: "Total shipping cost for this order.",
    unit_cost: "What you paid for one unit.",
    supplier: "Who you buy this product from.",
    on_hand: "Units you have in stock now."
  };
  const purposes = {
    "orders.csv": "Start here. Each row records a sale.",
    "supplier_costs.csv": "Add a cost per item to work out profit.",
    "inventory.csv": "Keep “inventory” in the filename so Daily Close can find your stock counts."
  };
  function showFile(index) {
    const file = window.OMNI_PRACTICE[index];
    el("fileName").textContent = file.name;
    el("filePurpose").textContent = purposes[file.name];
    el("templateLink").href = "../close/templates/" + file.name;
    // These three built-in examples contain only unquoted, single-line fields.
    const [names, values] = file.csv.trim().split(/\r?\n/).map(line => line.split(","));
    el("columns").replaceChildren(...names.map((name, i) => {
      const row = document.createElement("tr");
      const column = document.createElement("th");
      column.scope = "row";
      column.textContent = name;
      row.append(column);
      row.insertCell().textContent = values[i];
      row.insertCell().textContent = explanations[name];
      return row;
    }));
    el("exampleDownload").onclick = () => {
      const link = document.createElement("a");
      link.href = URL.createObjectURL(new Blob([file.csv], {type: "text/csv;charset=utf-8"}));
      link.download = file.name;
      link.click();
      setTimeout(() => URL.revokeObjectURL(link.href), 1000);
    };
  }
  choices("file", showFile);
  showFile(0);

  const fields = Array.from(document.querySelectorAll(".inputs input"));
  const money = new Intl.NumberFormat("en-US", {style: "currency", currency: "USD"});
  const fmt = cents => money.format(cents / 100);
  const amounts = () => planAmounts(fields.map(f => Math.round(f.valueAsNumber * 100)));
  let baseline = null;

  function recalc() {
    const invalid = fields.find(f => !f.validity.valid);
    const answer = document.querySelector(".answer");
    const meter = el("meter");
    el("setBaseline").disabled = !!invalid;
    el("difference").textContent = "";
    if (invalid) {
      answer.dataset.state = "error";
      el("resultLabel").textContent = "Check your numbers";
      el("oSafe").textContent = "—";
      document.querySelectorAll(".results dd").forEach(dd => { dd.textContent = "—"; });
      meter.hidden = true;
      el("calcNote").textContent = invalid.labels[0].textContent + " — " + invalid.validationMessage;
      return;
    }
    const {sales, costs, profit, tax, stock, bills, left} = amounts();
    el("lCosts").textContent = fmt(costs);
    el("oProfit").textContent = fmt(profit) + (sales ? " (" + (profit * 100 / sales).toFixed(1) + "%)" : "");
    el("oTax").textContent = fmt(tax);
    el("oRestock").textContent = fmt(stock);
    el("oBills").textContent = fmt(bills);
    answer.dataset.state = left < 0 ? "negative" : "positive";
    el("resultLabel").textContent = left < 0 ? "Shortfall" : "Amount left";
    el("oSafe").textContent = fmt(Math.abs(left));
    el("calcNote").textContent = left < 0
      ? "Sales won’t cover all costs and planned spending."
      : "After selling costs, tax reserve, restocking and bills.";
    meter.hidden = !sales || left < 0;
    if (!meter.hidden) {
      [costs, tax, stock, bills, left].forEach((n, i) => {
        meter.children[i].style.width = (100 * n / sales) + "%";
      });
    }
    if (baseline) {
      const delta = left - baseline.left;
      const start = fmt(Math.abs(baseline.left)) + (baseline.left < 0 ? " short." : " left.");
      const change = delta === 0 ? "No change." : (delta > 0 ? "Up " : "Down ") + fmt(Math.abs(delta)) + ".";
      el("difference").textContent = "Starting plan · " + start + " " + change;
    }
  }

  const presets = document.querySelectorAll("[data-preset]");
  function fill(values) {
    fields.forEach((field, i) => { field.value = values[i]; });
    recalc();
  }
  choices("preset", key => fill(planExamples[key]));
  fields.forEach(field => {
    field.oninput = () => {
      presets.forEach(b => b.setAttribute("aria-pressed", "false"));
      recalc();
    };
  });
  function compare(base) {
    baseline = base;
    el("setBaseline").hidden = el("compareHint").hidden = !!base;
    el("baseline").hidden = !base;
    recalc();
    el(base ? "restoreBase" : "setBaseline").focus({preventScroll: true});
  }
  el("setBaseline").onclick = () => compare({
    left: amounts().left,
    fields: fields.map(field => field.value),
    preset: document.querySelector('[data-preset][aria-pressed="true"]')
  });
  el("restoreBase").onclick = () => {
    presets.forEach(b => b.setAttribute("aria-pressed", String(b === baseline.preset)));
    fill(baseline.fields);
  };
  el("endCompare").onclick = () => compare(null);
  const initial = new URLSearchParams(location.search).get("example");
  (Array.from(presets).find(b => b.dataset.preset === initial) || presets[0]).click();

  const commands = Array.from(document.querySelectorAll("#rp-dev code[id]"), code => [code, code.textContent]);
  choices("os", os => {
    for (const [code, unix] of commands) {
      code.textContent = os === "windows" ? unix.replace("python3 ", "python ")
        .replaceAll(".venv/bin/python", ".\\.venv\\Scripts\\python.exe")
        .replaceAll(".venv/bin/omni-one", ".\\.venv\\Scripts\\omni-one.exe") : unix;
    }
  });
  for (const code of document.querySelectorAll("pre code")) {
    const button = document.createElement("button");
    button.type = "button";
    button.textContent = "Copy";
    button.setAttribute("aria-live", "polite");
    let reset;
    button.onclick = async () => {
      try {
        await navigator.clipboard.writeText(code.textContent);
        button.textContent = "Copied";
      } catch {
        const range = document.createRange();
        range.selectNodeContents(code);
        window.getSelection().removeAllRanges();
        window.getSelection().addRange(range);
        button.textContent = "Selected · copy manually";
      }
      clearTimeout(reset);
      reset = setTimeout(() => { button.textContent = "Copy"; }, 2500);
    };
    code.parentElement.classList.add("command");
    code.after(button);
  }
}
if (typeof document !== "undefined") initGuide();
