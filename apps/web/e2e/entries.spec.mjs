// The new entry forms and the tender choices. The API here is synthetic: the handlers for the new kinds
// are checked against the real service by the browser tests of the reports task.
import assert from "node:assert/strict";
import { expect, open, signIn, test } from "./fixtures.mjs";

test.use({ serviceWorkers: "block" });

const milk = { id: "milk", name: "Full Cream Milk", unit: "bottle", sale_price_paisa: 15000, aliases: [] };
const aslam = { id: "aslam", name: "Aslam", role: "customer", aliases: [] };
const emptySummary = {
  cash_paisa: 0, bank_paisa: 0, wallet_paisa: 0, net_sales_paisa: 0, inventory_paisa: 0, cogs_paisa: 0,
  receivable_paisa: 0, payable_paisa: 0, stock: [], recent: [],
};
const noEffects = { stock: [], tenders: [], party: null, credit_paisa: 0, refund_paisa: 0, dependents: [] };

// Serve the shop reads and let each test add its own routes. Anything else is a failure.
async function serve(page, routes) {
  await page.route("**/api/**", (route) => {
    const request = route.request();
    const reply = (json, status = 200) => route.fulfill({ json, status });
    const key = request.method() + " " + new URL(request.url()).pathname;
    if (key === "GET /api/catalog") return reply({ products: [milk], parties: [aslam] });
    if (key === "GET /api/summary") return reply(emptySummary);
    const handler = routes[key];
    return handler ? handler({ request, reply, route }) : reply({ detail: "Unexpected fixture request " + key }, 404);
  });
}

async function enter(page) {
  await signIn(page, "fixture");
  await expect(page.getByRole("heading", { name: "Shop overview" })).toBeVisible();
}

test("a purchase paid by cash and bank sends payments, clears the filled-in total and shows the stock change", async ({ page }) => {
  const saved = [];
  const confirmations = [];
  const draft = {
    id: "purchase1", version: 1, text: "milk khareed", status: "draft", total_paisa: 100000, due_paisa: 0, issues: [],
    payload: {
      kind: "purchase", party_id: null, paid_paisa: 100000, paid_source: "total", discount_paisa: 0, issues: [],
      spoken_paid: { words: "teen sau", paisa: 30000 },
      lines: [{ product_id: "milk", quantity: "10", unit_price_paisa: 10000 }],
    },
  };
  const stock = [{ product_id: "milk", name: "Full Cream Milk", unit: "bottle", before: "2", change: "10", after: "12" }];
  await serve(page, {
    "POST /api/drafts": ({ reply }) => reply({ ...draft, effects: { stock } }, 201),
    "PUT /api/drafts/purchase1": ({ request, reply }) => {
      saved.push(request.postDataJSON());
      return reply({ ...draft, version: 2, payload: saved.at(-1).payload, effects: { stock } });
    },
    "POST /api/drafts/purchase1/confirm": ({ request, reply }) => {
      confirmations.push(request.postDataJSON());
      return reply({ event_id: "event1", draft_id: "purchase1", total_paisa: 100000, due_paisa: 0 });
    },
  });
  await enter(page);
  await open(page, "New entry");
  await page.getByLabel("Entry text").fill("milk khareed");
  await page.getByRole("button", { name: "Create draft" }).click();

  // The first draft already says what the stock will do.
  const change = page.getByRole("table", { name: "Stock will change by" });
  await expect(change.getByRole("row", { name: /Full Cream Milk 2 bottle \+10 bottle 12 bottle/ })).toBeVisible();

  await expect(page.getByLabel("Cash paid (PKR)")).toHaveValue("1000.00");
  await expect(page.getByText("The invoice total, filled in because your words say cash.")).toBeVisible();
  // Part paid another way: the filled-in cash is wrong now, and so is its note.
  await page.getByLabel("Bank paid (PKR)").fill("700");
  await expect(page.getByLabel("Cash paid (PKR)")).toHaveValue("");
  await expect(page.getByText("The invoice total, filled in because your words say cash.")).toHaveCount(0);
  // A spoken amount belongs to the cash field.
  await page.getByRole("button", { name: "Use PKR 300.00" }).click();
  await expect(page.getByLabel("Cash paid (PKR)")).toHaveValue("300.00");
  await expect(page.getByLabel("Bank paid (PKR)")).toHaveValue("700");
  await expect(page.getByLabel("Wallet paid (PKR)")).toHaveValue("");

  await page.getByRole("button", { name: "Save revision" }).click();
  await page.getByText("Revision 2 saved.").waitFor();
  assert.equal(saved.length, 1);
  const payload = saved[0].payload;
  assert.deepEqual(payload.payments, [
    { tender: "cash", amount_paisa: 30000 },
    { tender: "bank", amount_paisa: 70000 },
  ]);
  assert.equal(payload.paid_paisa, 100000);
  assert.equal("paid_source" in payload, false);
  assert.deepEqual(payload.spoken_paid, draft.payload.spoken_paid);
  // What the API returned comes back into the rows.
  await expect(page.getByLabel("Bank paid (PKR)")).toHaveValue("700.00");

  await page.getByRole("button", { name: "Approve revision 2" }).click();
  const receipt = page.getByRole("region", { name: "Posted receipt" });
  await expect(receipt.getByText("Cash", { exact: true })).toBeVisible();
  await expect(receipt.getByText("PKR 300.00", { exact: true })).toBeVisible();
  await expect(receipt.getByText("Bank", { exact: true })).toBeVisible();
  await expect(receipt.getByText("PKR 700.00", { exact: true })).toBeVisible();
  assert.deepEqual(confirmations, [{ version: 2, key: "purchase1:2" }]);
});

test("a stock count shows its issue, stock change and offer, and an approval lost in transit is recovered", async ({ page }) => {
  const created = [];
  const edited = [];
  const confirmations = [];
  const posted = new Set();
  const stock = [{
    product_id: "milk", name: "Full Cream Milk", unit: "bottle", before: "8", change: "2", after: "10",
    average_value_paisa: 12000,
  }];
  const preview = (version, input, issues) => ({
    id: "count1", version, kind: "stock_count", status: "draft", input, issues,
    total_paisa: issues.length ? null : 12000, effects: { ...noEffects, stock },
  });
  await serve(page, {
    "POST /api/entries": ({ request, reply }) => {
      created.push(request.postDataJSON());
      return reply(preview(1, created[0], ["Enter the value of the surplus for Full Cream Milk."]), 201);
    },
    "PUT /api/entries/count1": ({ request, reply }) => {
      edited.push(request.postDataJSON());
      return reply(preview(2, edited[0].entry, []));
    },
    // The posted card now shows the receipt, read from the API.
    "GET /api/events/event-count": ({ reply }) => reply({
      event_id: "event-count", kind: "stock_count", business_date: "2026-12-02", total_paisa: 12000, due_paisa: 0,
      paid_paisa: 0, discount_paisa: 0, text: "Stock count", original_transcript: null, party_name: null,
      reason: "Shelf check", reference_date: null, category: null, original_event_id: null, replaces_event_id: null,
      reversed_by: null, replaced_by: null, payments: [], journal: [], lines: [], returnable: [],
    }),
    "POST /api/drafts/count1/confirm": ({ request, reply, route }) => {
      const body = request.postDataJSON();
      confirmations.push(body);
      posted.add(body.key);
      // The count is recorded before the first reply disappears.
      if (confirmations.length === 1) return route.abort("connectionreset");
      return reply({ event_id: "event-count", draft_id: "count1", total_paisa: 12000, due_paisa: 0 });
    },
  });
  await enter(page);
  await open(page, "Other entries");
  await page.getByLabel("Entry type").selectOption("stock_count");
  await page.getByLabel("Reason for the count").fill("Shelf check");
  await page.getByLabel("Counted product").selectOption("milk");
  await page.getByLabel(/^Counted quantity/).fill("10");
  await page.getByRole("button", { name: "Preview entry" }).click();

  assert.deepEqual(created, [{ kind: "stock_count", reason: "Shelf check", lines: [{ product_id: "milk", counted_quantity: "10" }] }]);
  const review = page.getByRole("region", { name: "Entry review" });
  await expect(review.getByText("Enter the value of the surplus for Full Cream Milk.")).toBeVisible();
  await expect(review.getByRole("button", { name: "Approve revision 1" })).toBeDisabled();
  await expect(review.getByRole("heading", { name: "Stock will change by" })).toBeVisible();
  await expect(review.getByRole("row", { name: /Full Cream Milk 8 bottle \+2 bottle 10 bottle/ })).toBeVisible();

  // The average value is offered, never filled in.
  const value = page.getByLabel("Value of the surplus (PKR)");
  await expect(value).toHaveValue("");
  await page.getByRole("button", { name: "Use average value PKR 120.00" }).click();
  await expect(value).toHaveValue("120.00");
  await expect(review.getByText("Refresh the preview to review your changes.")).toBeVisible();
  await expect(review.getByRole("button", { name: "Approve revision 1" })).toBeDisabled();
  await page.getByRole("button", { name: "Refresh preview" }).click();
  assert.equal(edited[0].version, 1);
  assert.deepEqual(edited[0].entry.lines, [{ product_id: "milk", counted_quantity: "10", value_paisa: 12000 }]);

  await review.getByRole("button", { name: "Approve revision 2" }).click();
  await expect(page.getByRole("alert").filter({ hasText: "The approval is unresolved" })).toBeVisible();
  await page.reload();
  await open(page, "Other entries");
  await expect(page.getByLabel("Reason for the count")).toBeDisabled();
  await expect(page.getByLabel("Reason for the count")).toHaveValue("Shelf check");
  await page.getByRole("button", { name: "Check this approval" }).click();
  const done = page.getByRole("region", { name: "Posted entry" });
  await expect(done.getByRole("heading", { name: "Stock count recorded" })).toBeVisible();
  await expect(done.getByText("event-count")).toBeVisible();
  assert.equal(confirmations.length, 2);
  assert.deepEqual(confirmations[0], { version: 2, key: "count1:2" });
  assert.deepEqual(confirmations[1], confirmations[0]);
  assert.equal(posted.size, 1);
  await done.getByRole("button", { name: "New entry" }).click();
  await expect(page.getByLabel("Reason for the count")).toHaveValue("");
});

test("an opening debt shows the balance before and after, and an expense shows each tender", async ({ page }) => {
  const created = [];
  await serve(page, {
    "POST /api/entries": ({ request, reply }) => {
      const input = request.postDataJSON();
      created.push(input);
      return reply({
        id: "entry-" + created.length, version: 1, kind: input.kind, status: "draft", input,
        issues: input.kind === "expense" ? ["Say what the other expense was for."] : [],
        total_paisa: input.amount_paisa,
        effects: input.kind === "opening"
          ? { ...noEffects, party: { id: "aslam", name: "Aslam", before: 0, change: 7500, after: 7500 } }
          : { ...noEffects, tenders: [
              { tender: "cash", before: 100000, change: -4000, after: 96000 },
              { tender: "bank", before: 50000, change: -6000, after: 44000 },
            ] },
      }, 201);
    },
  });
  await enter(page);
  await open(page, "Other entries");
  await page.getByLabel("What the shop opens with").selectOption("debt");
  await page.getByLabel("Account with the debt").selectOption("aslam");
  await page.getByLabel("Amount owed (PKR)").fill("75");
  await page.getByRole("button", { name: "Preview entry" }).click();
  assert.deepEqual(created[0], { kind: "opening", party_id: "aslam", amount_paisa: 7500 });
  const party = page.getByRole("group", { name: "Balance with Aslam" });
  await expect(party.getByText("PKR 0.00", { exact: true })).toBeVisible();
  await expect(party.getByText("+PKR 75.00", { exact: true })).toBeVisible();
  await expect(party.getByText("PKR 75.00", { exact: true })).toBeVisible();
  await expect(page.getByRole("button", { name: "Approve revision 1" })).toBeEnabled();

  await page.getByRole("button", { name: "Discard preview" }).click();
  await page.getByLabel("Entry type").selectOption("expense");
  await page.getByLabel("Category").selectOption("other");
  await expect(page.getByText("Note (required for other)")).toBeVisible();
  await page.getByLabel("Expense amount (PKR)").fill("100");
  await page.getByLabel("Paid in cash (PKR)").fill("40");
  await page.getByLabel("Paid from bank (PKR)").fill("60");
  await page.getByRole("button", { name: "Preview entry" }).click();
  assert.deepEqual(created[1], {
    kind: "expense", category: "other", amount_paisa: 10000,
    payments: [{ tender: "cash", amount_paisa: 4000 }, { tender: "bank", amount_paisa: 6000 }],
  });
  const money = page.getByRole("table", { name: "Money before and after" });
  await expect(money.getByRole("row", { name: "Cash PKR 1,000.00 −PKR 40.00 PKR 960.00" })).toBeVisible();
  await expect(money.getByRole("row", { name: "Bank PKR 500.00 −PKR 60.00 PKR 440.00" })).toBeVisible();
  await expect(page.getByText("Say what the other expense was for.")).toBeVisible();
  await expect(page.getByRole("button", { name: "Approve revision 1" })).toBeDisabled();
});

test("a receipt can be taken into the bank", async ({ page }) => {
  const previews = [];
  const invoice = "invoice1";
  const statement = {
    party_id: "aslam", name: "Aslam", role: "customer", balance_paisa: 10000,
    entries: [{
      event_id: invoice, kind: "sale", business_date: "2026-01-10", delta_paisa: 10000,
      balance_paisa: 10000, outstanding_paisa: 10000,
    }],
  };
  await serve(page, {
    "GET /api/parties/aslam/statement": ({ reply }) => reply(statement),
    "POST /api/settlements": ({ request, reply }) => {
      previews.push(request.postDataJSON());
      return reply({
        id: "receipt1", version: 1, kind: "customer_receipt", status: "draft", party_id: "aslam", invoice_id: null,
        amount_paisa: 5030, tender: previews[0].tender, balance_before_paisa: 10000, balance_after_paisa: 4970,
        allocations: [{ invoice_id: invoice, business_date: "2026-01-10", amount_paisa: 5030 }], issues: [],
      }, 201);
    },
    "POST /api/drafts/receipt1/confirm": ({ reply }) =>
      reply({ event_id: "event-receipt", draft_id: "receipt1", total_paisa: 5030, due_paisa: 0 }),
  });
  await enter(page);
  await open(page, "Statements");
  await page.getByLabel("Customer or supplier").selectOption("aslam");
  await expect(page.getByLabel("Cash amount (PKR)")).toBeVisible();
  await page.getByLabel("Received into").selectOption("bank");
  await page.getByLabel("Bank amount (PKR)").fill("50.30");
  await page.getByRole("button", { name: /preview payment/i }).click();
  assert.deepEqual(previews, [{ party_id: "aslam", amount_paisa: 5030, invoice_id: null, tender: "bank" }]);
  await expect(page.getByText("Bank received", { exact: true })).toBeVisible();
  // Changing the tender after the preview needs a new preview.
  await page.getByLabel("Received into").selectOption("wallet");
  await expect(page.getByRole("button", { name: /confirm payment/i })).toBeDisabled();
  await page.getByLabel("Received into").selectOption("bank");
  await page.getByRole("button", { name: /confirm payment/i }).click();
  const receipt = page.getByRole("region", { name: "Payment receipt", exact: true });
  await expect(receipt.getByRole("heading", { name: "Bank received" })).toBeVisible();
  await expect(receipt.getByText("PKR 50.30 from Aslam", { exact: true })).toBeVisible();
});

test("a viewer cannot draft: the service refuses and the forms are disabled", async ({ page }) => {
  await serve(page, {
    "POST /api/entries": ({ reply }) => reply({ detail: "Your shop role does not permit this operation." }, 403),
  });
  await enter(page);
  await open(page, "Other entries");
  await page.getByLabel("Entry type").selectOption("expense");
  await page.getByLabel("Category").selectOption("rent");
  await page.getByLabel("Expense amount (PKR)").fill("50");
  await page.getByRole("button", { name: "Preview entry" }).click();
  await expect(page.getByRole("alert").filter({ hasText: "does not permit" })).toBeVisible();
  await expect(page.getByLabel("Expense amount (PKR)")).toBeDisabled();
  await expect(page.getByRole("button", { name: "Preview entry" })).toBeDisabled();
  await expect(page.getByRole("region", { name: "Entry review" })).toHaveCount(0);
});

test("a viewer refused by the real service sees the same", async ({ page, shop }) => {
  await signIn(page, shop.viewer);
  await expect(page.getByRole("heading", { name: "Shop overview" })).toBeVisible();
  await open(page, "Other entries");
  await page.getByLabel("Entry type").selectOption("expense");
  await page.getByLabel("Category").selectOption("rent");
  await page.getByLabel("Expense amount (PKR)").fill("50");
  await page.getByRole("button", { name: "Preview entry" }).click();
  await expect(page.getByRole("alert").filter({ hasText: "does not permit" })).toBeVisible();
  await expect(page.getByLabel("Expense amount (PKR)")).toBeDisabled();
});
