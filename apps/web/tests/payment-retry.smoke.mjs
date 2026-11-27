// Start apps/web first. For a separately installed playwright-core, point
// PLAYWRIGHT_CORE at its index.mjs. CHROME_BIN selects a system Chromium.
// PLAYWRIGHT_CORE=/path/to/playwright-core/index.mjs CHROME_BIN=/usr/bin/google-chrome node tests/payment-retry.smoke.mjs http://127.0.0.1:3000
import assert from "node:assert/strict";

const { chromium } = await import(process.env.PLAYWRIGHT_CORE || "playwright-core");
const baseUrl = process.argv[2] || "http://127.0.0.1:3000";
const party = { id: "00000000-0000-4000-8000-000000000001", name: "Aslam", role: "customer", aliases: [] };
const invoice = "00000000-0000-4000-8000-000000000002";
const draftId = "00000000-0000-4000-8000-000000000003";
const payment = "00000000-0000-4000-8000-000000000004";
const businessDate = "2026-01-10";
const amount = 5030;
const initialDebt = 10000;
const previews = [];
const confirmations = [];
const postedKeys = new Set();

async function serveShop(route) {
  const request = route.request();
  const url = new URL(request.url());
  const key = request.method() + " " + url.pathname;
  const reply = (json, status = 200) => route.fulfill({ json, status });
  const balance = initialDebt - amount * postedKeys.size;
  switch (key) {
    case "GET /api/catalog":
      return reply({ products: [], parties: [party] });
    case "GET /api/summary":
      return reply({
        cash_paisa: initialDebt - balance, receivable_paisa: balance,
        net_sales_paisa: initialDebt, inventory_paisa: 0, cogs_paisa: 0,
        payable_paisa: 0, stock: [], recent: [],
      });
    case "GET /api/parties/" + party.id + "/statement": {
      const entries = [{
        event_id: invoice, kind: "sale", business_date: businessDate,
        delta_paisa: initialDebt, balance_paisa: initialDebt, outstanding_paisa: balance,
      }];
      if (postedKeys.size) entries.push({
        event_id: payment, kind: "customer_receipt", business_date: businessDate,
        delta_paisa: -amount, balance_paisa: balance, outstanding_paisa: null,
      });
      return reply({ party_id: party.id, name: party.name, role: party.role, balance_paisa: balance, entries });
    }
    case "POST /api/settlements":
      previews.push(request.postDataJSON());
      return reply({
        id: draftId, version: 1, kind: "customer_receipt", status: "draft",
        party_id: party.id, invoice_id: null, amount_paisa: amount,
        balance_before_paisa: initialDebt, balance_after_paisa: initialDebt - amount,
        allocations: [{ invoice_id: invoice, business_date: businessDate, amount_paisa: amount }],
        issues: [],
      }, 201);
    case "POST /api/drafts/" + draftId + "/confirm": {
      const body = request.postDataJSON();
      confirmations.push(body);
      postedKeys.add(body.key);
      // Cash is recorded before the first response disappears.
      if (confirmations.length === 1) return route.abort("connectionreset");
      return reply({ event_id: payment, draft_id: draftId, total_paisa: amount, due_paisa: 0 });
    }
    default:
      return reply({ detail: "Unexpected fixture request " + key }, 404);
  }
}

const browser = await chromium.launch({ executablePath: process.env.CHROME_BIN });
try {
  const page = await browser.newPage({ serviceWorkers: "block" });
  const errors = [];
  page.on("pageerror", (error) => errors.push(error.message));
  await page.route("**/api/**", serveShop);
  await page.goto(baseUrl, { waitUntil: "networkidle" });
  await page.getByLabel("Shop token").fill("replay-fixture");
  await page.getByRole("button", { name: "Open workspace" }).click();
  const statements = page.getByRole("button", { name: "Statements", exact: true });
  await statements.click();
  await page.getByLabel("Customer or supplier").selectOption(party.id);
  await page.getByLabel(/cash amount/i).fill("50.30");
  await page.getByRole("button", { name: /preview payment/i }).click();
  await page.getByRole("button", { name: /confirm payment/i }).click();
  const retry = page.getByRole("button", { name: /retry confirmation/i });
  await retry.waitFor();
  await page.reload();
  await statements.click();
  assert.equal(await page.getByLabel("Cash amount (PKR)").isDisabled(), true);
  await retry.click();
  await page.getByRole("region", { name: "Payment receipt", exact: true })
    .getByText("PKR 50.30 from Aslam", { exact: true }).waitFor();
  await page.getByRole("region", { name: "Party statement", exact: true })
    .getByText("−PKR 50.30", { exact: true }).waitFor();
  assert.equal(previews.length, 1);
  assert.equal(previews[0].amount_paisa, amount);
  assert.equal(previews[0].party_id, party.id);
  assert.equal(confirmations.length, 2);
  assert.equal(confirmations[0].version, 1);
  assert.ok(confirmations[0].key);
  assert.deepEqual(confirmations[1], confirmations[0]);
  assert.equal(postedKeys.size, 1);
  assert.deepEqual(errors, []);
  console.log("Passed payment confirmation replay after response loss and reload.");
} finally {
  await browser.close();
}
