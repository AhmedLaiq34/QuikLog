// Run against a local dashboard. Browser setup matches payment-retry.smoke.mjs.
import assert from "node:assert/strict";
const { chromium } = await import(process.env.PLAYWRIGHT_CORE || "playwright-core");
const url = process.argv[2] || "http://127.0.0.1:3000";

const words = "Noor se 10 bottles khareedi 100 rupay each ki";
const question = "Aslam se abhi kitne paise lene hain?";
const noor = { id: "noor", name: "Noor", role: "supplier", aliases: [] };
const products = [{ id: "bulk", name: "Milk crate", unit: "case", sale_price_paisa: 100000, aliases: [] }];
const choices = [{ id: "khan", name: "Aslam Khan" }, { id: "baig", name: "Aslam Baig" }];
const draft = {
  id: "review", version: 1, text: words, status: "draft", total_paisa: 100000,
  due_paisa: null, issues: ["Which product did you buy?"],
  payload: {
    kind: "purchase", party_id: noor.id, paid_paisa: null, discount_paisa: 0, issues: [],
    lines: [{ product_id: null, quoted_unit: "bottle", quantity: "10", unit_price_paisa: 10000 }],
  },
};
let attempts = 0;
let choiceAttempts = 0;
let saved;
const questions = [];

async function shop(route) {
  const request = route.request();
  const reply = (json, status = 200) => route.fulfill({ json, status });
  switch (request.method() + " " + new URL(request.url()).pathname) {
    case "GET /api/catalog":
      return reply({ products, parties: [noor] });
    case "GET /api/summary":
      return reply({
        cash_paisa: 0, net_sales_paisa: 0, inventory_paisa: 0, cogs_paisa: 0,
        receivable_paisa: 0, payable_paisa: 0, stock: [], recent: [],
      });
    case "POST /api/drafts":
      if (++attempts === 1) return reply({ detail: "Free quota exhausted." }, 429);
      return reply(draft, 201);
    case "POST /api/products": {
      const newProduct = { id: "small-milk", ...request.postDataJSON(), base_unit: "bottle" };
      products.push(newProduct);
      return reply(newProduct, 201);
    }
    case "PUT /api/drafts/review":
      saved = request.postDataJSON();
      return reply({ ...draft, payload: saved.payload, version: 2, issues: [], due_paisa: 0 });
    case "POST /api/ask": {
      const body = request.postDataJSON();
      questions.push(body);
      if (body.question === "Milk sales?") {
        return body.reply
          ? reply({ status: "answered", answer: "Two bottles sold.", evidence: [] })
          : reply({ status: "clarify", answer: "Sales total or quantity?", followup_prompt: "What would you like to count?", continuation: "signed-metric", evidence: [] });
      }
      if (!body.selection) return reply({ status: "clarify", answer: "Which Aslam?", choices, continuation: "signed-fixture", evidence: [] });
      if (++choiceAttempts === 1) return reply({ detail: "Please retry." }, 503);
      return reply({ status: "answered", answer: "Aslam Khan owes PKR 200.", mode: "groq", arm: "product", evidence: [] });
    }
    default:
      return reply({ detail: "Unexpected fixture request" }, 404);
  }
}
const browser = await chromium.launch({ executablePath: process.env.CHROME_BIN });
try {
  const page = await browser.newPage({ serviceWorkers: "block" });
  const errors = [];
  page.on("pageerror", (e) => errors.push(e.message));
  await page.route("**/api/**", shop);
  await page.goto(url);
  await page.getByLabel("Shop token").fill("fictional");
  const button = (name) => page.getByRole("button", { name, exact: true });
  await button("Open workspace").click();
  await page.getByRole("navigation").getByRole("button", { name: "New entry" }).click();
  await page.getByLabel("Entry text").fill(words);
  await button("Create draft").click();
  await page.getByRole("alert").filter({ hasText: "Free quota exhausted" }).waitFor();
  assert.equal(await page.getByLabel("Entry text").inputValue(), words);
  await button("Create draft").click();
  assert.equal(await page.getByLabel("Quantity (bottle)").inputValue(), "10");
  assert.equal(await page.getByLabel("Unit price (PKR) per bottle").inputValue(), "100.00");
  await button("Add a missing product to catalogue").click();
  await page.getByLabel("Product name").fill("Small milk bottle");
  await page.getByLabel("Base unit").fill("bottle");
  await page.getByLabel("Sale price (PKR)").fill("150");
  await button("Add product").click();
  await page.getByText("Added Small milk bottle to the catalogue.").waitFor();
  await button("Return to draft").click();
  const picker = page.getByLabel("Product", { exact: true });
  await picker.selectOption("small-milk");
  await page.getByLabel("Cash paid (PKR)").fill("1000");
  await page.getByRole("checkbox", { name: "Which product did you buy?" }).check();
  await button("Save revision").click();
  await page.getByText("Revision 2 saved.").waitFor();
  assert.equal(saved.version, 1);
  assert.deepEqual(saved.payload.lines, [{ product_id: "small-milk", quoted_unit: "bottle", quantity: "10", unit_price_paisa: 10000 }]);
  await picker.selectOption("bulk");
  assert.equal(await page.getByLabel("Quantity (case)").inputValue(), "");
  assert.equal(await page.getByLabel("Unit price (PKR) per case").inputValue(), "");
  await button("Ask Qwiklog").click();
  const field = page.getByLabel("Your question");
  await field.fill(question);
  await button("Ask question").click();
  await button("Aslam Khan").click();
  await page.getByRole("alert").filter({ hasText: "Please retry." }).waitFor();
  await button("Aslam Khan").click();
  await page.getByText("Aslam Khan owes PKR 200.").waitFor();
  assert.deepEqual(questions[1], { question, selection: "khan", continuation: "signed-fixture" });
  assert.deepEqual(questions[1], questions[2]);
  await field.fill("Milk sales?");
  assert.equal(await page.getByText("Aslam Khan owes PKR 200.").count(), 0);
  await button("Ask question").click();
  await page.getByLabel("Your clarification").fill("How many bottles?");
  await button("Send clarification").click();
  await page.getByText("Two bottles sold.").waitFor();
  assert.deepEqual(questions.at(-1), { question: "Milk sales?", reply: "How many bottles?", continuation: "signed-metric" });
  assert.deepEqual(errors, []);
  console.log("Passed capture and question clarification, signed continuation, quota retry and catalogue return.");
} finally {
  await browser.close();
}
