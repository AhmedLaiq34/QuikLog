// The books in a real browser, against the real API and PostgreSQL: opening balances, split tenders, expenses,
// counts, returns and corrections. Each test asserts the API's figures as well as the page.
import { call, get, openReceipt, openStock, postEntry, postPayment, recent } from "./books.mjs";
import { createDraft, expect, open, PURCHASE, resolveIssues, SALE, signIn, test } from "./fixtures.mjs";

async function approve(page) {
  await page.getByRole("button", { name: /^Approve revision/ }).click();
}

async function postSale(page, words = SALE, edit) {
  await createDraft(page, words);
  await edit?.();
  await resolveIssues(page);
  await approve(page);
  await expect(page.getByRole("region", { name: "Posted receipt" })).toBeVisible();
  await page.getByRole("button", { name: "Start new entry" }).click();
}

async function previewOther(page, kind) {
  await open(page, "Other entries");
  await page.getByLabel("Entry type").selectOption(kind);
}

test("opening stock, bank and wallet, then the first sale", async ({ page, shop }) => {
  await signIn(page, shop.owner);
  await previewOther(page, "opening");
  await page.getByLabel("Stock product").selectOption({ label: "Full Cream Milk 1 L (bottle)" });
  await page.getByLabel(/^Stock quantity/).fill("10");
  await page.getByLabel("Total cost (PKR)").fill("1000");
  await page.getByLabel("Opening bank (PKR)").fill("500");
  await page.getByLabel("Opening wallet (PKR)").fill("200");
  await page.getByRole("button", { name: "Preview entry" }).click();

  const review = page.getByRole("region", { name: "Entry review" });
  await expect(review.getByText("PKR 1,700.00", { exact: true })).toBeVisible();
  await expect(review.getByRole("row", { name: /Full Cream Milk 1 L 0 bottle \+10 bottle 10 bottle/ })).toBeVisible();
  const money = review.getByRole("table", { name: "Money before and after" });
  await expect(money.getByRole("row", { name: "Bank PKR 0.00 +PKR 500.00 PKR 500.00" })).toBeVisible();
  await expect(money.getByRole("row", { name: "Wallet PKR 0.00 +PKR 200.00 PKR 200.00" })).toBeVisible();
  await approve(page);

  // The posted card is the receipt of the entry, read from the API.
  const posted = page.getByRole("region", { name: "Posted entry" });
  await expect(posted.getByRole("heading", { name: "Opening balances recorded" })).toBeVisible();
  await expect(posted.getByRole("table", { name: "Entry lines" }).getByRole("row", { name: /Full Cream Milk 1 L 10 bottle/ })).toBeVisible();
  await expect(posted.getByText("Bank opening balance", { exact: true })).toBeVisible();
  await expect(posted.getByText("Wallet opening balance", { exact: true })).toBeVisible();

  let books = await get(page, shop.owner, "/api/summary");
  expect(books).toMatchObject({ cash_paisa: 100000, bank_paisa: 50000, wallet_paisa: 20000, inventory_paisa: 100000 });
  const opening = (await recent(page, shop.owner)).find((entry) => entry.total_paisa === 170000);
  expect(opening.kind).toBe("opening");
  const detail = await get(page, shop.owner, `/api/events/${opening.event_id}`);
  expect(detail.payments).toEqual([{ tender: "bank", amount_paisa: 50000 }, { tender: "wallet", amount_paisa: 20000 }]);

  await postSale(page);
  books = await get(page, shop.owner, "/api/summary");
  expect(books).toMatchObject({ net_sales_paisa: 30000, cogs_paisa: 20000, inventory_paisa: 80000, receivable_paisa: 30000 });
  const stock = await get(page, shop.owner, "/api/reports/stock");
  expect(stock.products).toMatchObject([{ quantity: "8", value_paisa: 80000, average_cost_paisa: 10000 }]);
  expect((await get(page, shop.owner, "/api/reports/trial-balance")).total_paisa).toBe(0);
});

test("a sale paid in cash, bank and wallet", async ({ page, shop }) => {
  await openStock(page, shop.owner);
  await signIn(page, shop.owner);
  await postSale(page, SALE, async () => {
    await page.getByLabel("Cash received (PKR)").fill("100");
    await page.getByLabel("Bank received (PKR)").fill("120");
    await page.getByLabel("Wallet received (PKR)").fill("80");
  });
  const books = await get(page, shop.owner, "/api/summary");
  expect(books).toMatchObject({ cash_paisa: 110000, bank_paisa: 12000, wallet_paisa: 8000, receivable_paisa: 0 });
  const sale = (await recent(page, shop.owner)).find((entry) => entry.kind === "sale");
  const detail = await get(page, shop.owner, `/api/events/${sale.event_id}`);
  expect(detail.payments).toEqual([
    { tender: "cash", amount_paisa: 10000 },
    { tender: "bank", amount_paisa: 12000 },
    { tender: "wallet", amount_paisa: 8000 },
  ]);

  const dialog = await openReceipt(page, "Sale");
  await expect(dialog.getByText("Bank received", { exact: true })).toBeVisible();
  await expect(dialog.getByText("PKR 120.00", { exact: true })).toBeVisible();
  await expect(dialog.getByText("Wallet received", { exact: true })).toBeVisible();
  await expect(dialog.getByRole("button", { name: "Return items" })).toBeVisible();
  await expect(dialog.getByRole("button", { name: "Correct this entry" })).toBeVisible();
});

test("an expense paid from cash and bank", async ({ page, shop }) => {
  await postEntry(page, shop.owner, { kind: "opening", tenders: [{ tender: "bank", amount_paisa: 50000 }] });
  await signIn(page, shop.owner);
  await previewOther(page, "expense");
  await expect(page.getByLabel("Category")).toHaveValue("");
  await page.getByLabel("Expense amount (PKR)").fill("40");
  await page.getByRole("button", { name: "Preview entry" }).click();
  await expect(page.getByText("Choose the expense category.")).toBeVisible();
  await page.getByLabel("Category").selectOption("rent");
  await page.getByLabel("Paid in cash (PKR)").fill("25");
  await page.getByLabel("Paid from bank (PKR)").fill("15");
  await page.getByRole("button", { name: "Preview entry" }).click();
  await approve(page);

  const posted = page.getByRole("region", { name: "Posted entry" });
  await expect(posted.getByRole("heading", { name: "Expense recorded" })).toBeVisible();
  await expect(posted.getByText("Rent", { exact: true })).toBeVisible();
  await expect(posted.getByText("Bank paid", { exact: true })).toBeVisible();
  const books = await get(page, shop.owner, "/api/summary");
  expect(books).toMatchObject({ cash_paisa: 97500, bank_paisa: 48500 });
  const profit = await get(page, shop.owner, "/api/reports/profit");
  expect(profit.lines.expenses.paisa).toBe(4000);
  expect(profit.lines.expenses.categories).toMatchObject([{ category: "rent", paisa: 4000 }]);
  expect(profit.lines.operating_profit.paisa).toBe(-4000);
});

test("a stock count that finds a shortage", async ({ page, shop }) => {
  await openStock(page, shop.owner);
  await signIn(page, shop.owner);
  await previewOther(page, "stock_count");
  await page.getByLabel("Reason for the count").fill("Shelf check");
  await page.getByLabel("Counted product").selectOption({ label: "Full Cream Milk 1 L (bottle)" });
  await page.getByLabel(/^Counted quantity/).fill("8");
  await page.getByRole("button", { name: "Preview entry" }).click();
  const review = page.getByRole("region", { name: "Entry review" });
  await expect(review.getByRole("row", { name: /Full Cream Milk 1 L 10 bottle -2 bottle 8 bottle/ })).toBeVisible();
  await approve(page);

  const posted = page.getByRole("region", { name: "Posted entry" });
  await expect(posted.getByRole("heading", { name: "Stock count recorded" })).toBeVisible();
  await expect(posted.getByText("Shelf check", { exact: true })).toBeVisible();
  const stock = await get(page, shop.owner, "/api/reports/stock");
  expect(stock.products).toMatchObject([{ quantity: "8", value_paisa: 80000 }]);
  const profit = await get(page, shop.owner, "/api/reports/profit");
  expect(profit.lines.shrinkage.paisa).toBe(20000);
  expect(profit.lines.operating_profit.paisa).toBe(-20000);
});

test("a return shows what is applied to the invoice and what is refunded, then posts both", async ({ page, shop }) => {
  await openStock(page, shop.owner);
  await signIn(page, shop.owner);
  // Two bottles for PKR 300, PKR 100 paid in cash: PKR 200 stays owed.
  await postSale(page, SALE, () => page.getByLabel("Cash received (PKR)").fill("100"));
  const sale = (await recent(page, shop.owner)).find((entry) => entry.kind === "sale");

  let dialog = await openReceipt(page, "Sale");
  await dialog.getByRole("button", { name: "Return items" }).click();
  await expect(page.getByRole("heading", { name: "Returns and corrections" })).toBeVisible();
  await page.getByLabel(/^Resalable quantity returned/).fill("1");
  await page.getByLabel(/^Damaged quantity returned/).fill("1");
  await page.getByRole("button", { name: "Preview return" }).click();

  const review = page.getByRole("region", { name: "Entry review" });
  const totals = review.getByRole("definition");
  await expect(review.getByText("Choose how the 10000 paisa refund is paid.")).toBeVisible();
  await expect(review.getByText("Applied to the original").locator("xpath=following-sibling::dd")).toHaveText("PKR 200.00");
  await expect(review.getByText("Refund", { exact: true }).locator("xpath=following-sibling::dd")).toHaveText("PKR 100.00");
  await expect(totals.first()).toHaveText("PKR 300.00");
  await expect(review.getByRole("button", { name: "Approve revision 1" })).toBeDisabled();

  await page.getByLabel("Refund in cash (PKR)").fill("100");
  await page.getByRole("button", { name: "Refresh preview" }).click();
  await expect(review.getByText("Choose how")).toHaveCount(0);
  const cash = review.getByRole("table", { name: "Money before and after" });
  await expect(cash.getByRole("row", { name: "Cash PKR 1,100.00 −PKR 100.00 PKR 1,000.00" })).toBeVisible();
  await review.getByRole("button", { name: "Approve revision 2" }).click();

  const posted = page.getByRole("region", { name: "Posted entry" });
  await expect(posted.getByRole("heading", { name: "Sales return recorded" })).toBeVisible();
  await expect(posted.getByText("Cash refunded", { exact: true })).toBeVisible();
  await expect(posted.getByText("Returned against", { exact: true })).toBeVisible();

  const books = await get(page, shop.owner, "/api/summary");
  expect(books).toMatchObject({ cash_paisa: 100000, receivable_paisa: 0, net_sales_paisa: 0, inventory_paisa: 90000 });
  const profit = await get(page, shop.owner, "/api/reports/profit");
  expect(profit.lines).toMatchObject({
    gross_sales: { paisa: 30000 }, sales_returns: { paisa: 30000 }, net_sales: { paisa: 0 },
    cogs: { paisa: 0 }, damage: { paisa: 10000 }, operating_profit: { paisa: -10000 },
  });
  const original = await get(page, shop.owner, `/api/events/${sale.event_id}`);
  expect(original.returnable).toMatchObject([{ remaining: "0" }]);
  const ret = (await recent(page, shop.owner)).find((entry) => entry.kind === "sales_return");
  const detail = await get(page, shop.owner, `/api/events/${ret.event_id}`);
  expect(detail).toMatchObject({ original_event_id: sale.event_id, total_paisa: 30000, payments: [{ tender: "cash", amount_paisa: 10000 }] });

  // Nothing is left to return, so the sale's receipt no longer offers it.
  dialog = await openReceipt(page, "Sale");
  await expect(dialog.getByRole("button", { name: "Return items" })).toHaveCount(0);
});

test("a correction with a replacement posts the reversal and the new sale together", async ({ page, shop }) => {
  await openStock(page, shop.owner);
  await signIn(page, shop.owner);
  await postSale(page, "2 doodh cash mein becha 150 rupay each");
  const sale = (await recent(page, shop.owner)).find((entry) => entry.kind === "sale");

  const dialog = await openReceipt(page, "Sale");
  await dialog.getByRole("button", { name: "Correct this entry" }).click();
  await page.getByLabel("Reason for the correction").fill("Wrong price");
  await page.getByLabel("Reverse and replace").check();
  await page.getByRole("button", { name: "Preview correction" }).click();

  // The replacement opens in the sale card, filled in from the entry; the reversal is shown beside it.
  await expect(page.getByRole("region", { name: "Reversal" })).toBeVisible();
  await expect(page.getByRole("heading", { name: "Review draft" })).toBeVisible();
  const stock = page.getByRole("table", { name: "Stock will change by" }).last();
  await expect(stock.getByRole("row", { name: /Full Cream Milk 1 L 10 bottle -2 bottle 8 bottle/ })).toBeVisible();
  await page.getByLabel("Unit price (PKR) per bottle").fill("140");
  await page.getByLabel("Cash received (PKR)").fill("280");
  await page.getByRole("button", { name: "Save revision" }).click();
  await expect(page.getByText("Revision 2 saved.")).toBeVisible();
  await approve(page);

  const posted = page.getByRole("region", { name: "Posted receipt" });
  await expect(posted.getByText("PKR 280.00", { exact: true }).first()).toBeVisible();
  await expect(posted.getByRole("button", { name: /^View receipt for event/ })).toBeVisible();

  const original = await get(page, shop.owner, `/api/events/${sale.event_id}`);
  expect(original.reversed_by).toBeTruthy();
  expect(original.replaced_by).toBeTruthy();
  const books = await get(page, shop.owner, "/api/summary");
  expect(books).toMatchObject({ net_sales_paisa: 28000, cogs_paisa: 20000, cash_paisa: 128000, inventory_paisa: 80000 });
  const replacement = await get(page, shop.owner, `/api/events/${original.replaced_by}`);
  expect(replacement).toMatchObject({ total_paisa: 28000, replaces_event_id: sale.event_id });

  // Both ways of the link are on the receipts.
  await openReceipt(page, "Sale");
  const links = page.getByRole("dialog", { name: "Posted receipt" });
  await expect(links.getByText("Replaces entry")).toBeVisible();
  await links.getByRole("button", { name: `View receipt ${sale.event_id}` }).click();
  await expect(links.getByText("Reversed by")).toBeVisible();
  await expect(links.getByText("Replaced by")).toBeVisible();
  await expect(links.getByRole("button", { name: "Correct this entry" })).toHaveCount(0);
});

test("an expense is corrected, reversed only, and a reversal with a dependent lists it", async ({ page, shop }) => {
  const expense = await postEntry(page, shop.owner, {
    kind: "expense", category: "rent", amount_paisa: 4000, payments: [{ tender: "cash", amount_paisa: 4000 }],
  });
  await signIn(page, shop.owner);
  const dialog = await openReceipt(page, "Expense");
  await dialog.getByRole("button", { name: "Correct this entry" }).click();
  await page.getByLabel("Reason for the correction").fill("It cost 30");
  await page.getByLabel("Reverse and replace").check();
  await page.getByRole("button", { name: "Preview correction" }).click();

  // The replacement opens in the card of other entries.
  await expect(page.getByLabel("Expense amount (PKR)")).toHaveValue("40.00");
  await page.getByLabel("Expense amount (PKR)").fill("30");
  await page.getByLabel("Paid in cash (PKR)").fill("30");
  await page.getByRole("button", { name: "Refresh preview" }).click();
  await expect(page.getByRole("button", { name: "Discard preview" })).toHaveCount(0);
  await page.getByRole("button", { name: "Approve revision 2" }).click();
  await expect(page.getByRole("region", { name: "Posted entry" }).getByRole("heading", { name: "Expense recorded" })).toBeVisible();

  const books = await get(page, shop.owner, "/api/summary");
  expect(books.cash_paisa).toBe(97000);
  const profit = await get(page, shop.owner, "/api/reports/profit");
  expect(profit.lines.expenses.paisa).toBe(3000);
  const original = await get(page, shop.owner, `/api/events/${expense}`);
  expect(original.reversed_by && original.replaced_by).toBeTruthy();
});

test("a correction blocked by a later entry lists it as a receipt link", async ({ page, shop }) => {
  await openStock(page, shop.owner);
  await signIn(page, shop.owner);
  await postSale(page, "2 doodh cash mein becha 150 rupay each");
  const sale = (await recent(page, shop.owner)).find((entry) => entry.kind === "sale");
  await postEntry(page, shop.owner, {
    kind: "sales_return", original_event_id: sale.event_id,
    lines: [{ original_line_no: 1, quantity: "1", condition: "resalable" }],
    payments: [{ tender: "cash", amount_paisa: 15000 }],
  });
  const later = (await recent(page, shop.owner)).find((entry) => entry.kind === "sales_return");

  const dialog = await openReceipt(page, "Sale");
  await dialog.getByRole("button", { name: "Correct this entry" }).click();
  await page.getByLabel("Reason for the correction").fill("Wrong customer");
  await page.getByRole("button", { name: "Preview correction" }).click();

  const review = page.getByRole("region", { name: "Entry review" });
  await expect(review.getByText(/Later entries depend on this one/)).toBeVisible();
  await expect(review.getByRole("button", { name: "Approve revision 1" })).toBeDisabled();
  await review.getByRole("button", { name: `View receipt for event ${later.event_id}` }).click();
  await expect(page.getByRole("dialog", { name: "Posted receipt" }).getByText("Sales return", { exact: true })).toBeVisible();
  expect((await get(page, shop.owner, `/api/events/${sale.event_id}`)).reversed_by).toBeNull();
});

test("an approval of a new kind whose reply was lost is checked after a reload and posts once", async ({ page, shop }) => {
  await signIn(page, shop.owner);
  await previewOther(page, "expense");
  await page.getByLabel("Category").selectOption("rent");
  await page.getByLabel("Expense amount (PKR)").fill("40");
  await page.getByLabel("Paid in cash (PKR)").fill("40");
  await page.getByRole("button", { name: "Preview entry" }).click();
  let lost = false;
  await page.route("**/api/drafts/*/confirm", async (route) => {
    if (lost) return route.continue();
    lost = true;
    await route.fetch(); // posted
    await route.abort("connectionreset"); // and the reply is lost
  });
  await approve(page);
  await expect(page.getByRole("alert").filter({ hasText: "The approval is unresolved" })).toBeVisible();
  await expect(page.getByLabel("Expense amount (PKR)")).toBeDisabled();

  await page.reload();
  await open(page, "Other entries");
  await expect(page.getByText("may not have finished")).toBeVisible();
  await page.getByRole("button", { name: "Check this approval" }).click();
  await expect(page.getByRole("region", { name: "Posted entry" }).getByRole("heading", { name: "Expense recorded" })).toBeVisible();
  const expenses = (await recent(page, shop.owner)).filter((entry) => entry.kind === "expense");
  expect(expenses).toHaveLength(1);
  expect((await get(page, shop.owner, "/api/summary")).cash_paisa).toBe(96000);
});

test("a correction whose reply was lost is checked after a reload and posts the reversal and replacement once", async ({ page, shop }) => {
  const expense = await postEntry(page, shop.owner, {
    kind: "expense", category: "rent", amount_paisa: 4000, payments: [{ tender: "cash", amount_paisa: 4000 }],
  });
  await signIn(page, shop.owner);
  const dialog = await openReceipt(page, "Expense");
  await dialog.getByRole("button", { name: "Correct this entry" }).click();
  await page.getByLabel("Reason for the correction").fill("It cost 30");
  await page.getByLabel("Reverse and replace").check();
  await page.getByRole("button", { name: "Preview correction" }).click();
  await page.getByLabel("Expense amount (PKR)").fill("30");
  await page.getByLabel("Paid in cash (PKR)").fill("30");
  await page.getByRole("button", { name: "Refresh preview" }).click();
  let lost = false;
  await page.route("**/api/drafts/*/confirm", async (route) => {
    if (lost) return route.continue();
    lost = true;
    await route.fetch();
    await route.abort("connectionreset");
  });
  await page.getByRole("button", { name: "Approve revision 2" }).click();
  await expect(page.getByRole("alert").filter({ hasText: "The approval is unresolved" })).toBeVisible();

  await page.reload();
  await open(page, "Other entries");
  await expect(page.getByText("may not have finished")).toBeVisible();
  await page.getByRole("button", { name: "Check this approval" }).click();
  await expect(page.getByRole("region", { name: "Posted entry" }).getByRole("heading", { name: "Expense recorded" })).toBeVisible();

  const original = await get(page, shop.owner, `/api/events/${expense}`);
  expect(original.reversed_by && original.replaced_by).toBeTruthy();
  const entries = await get(page, shop.owner, "/api/events?kind=expense");
  expect(entries.events).toHaveLength(2);
  expect((await get(page, shop.owner, "/api/summary")).cash_paisa).toBe(97000);
  expect((await get(page, shop.owner, "/api/reports/profit")).lines.expenses.paisa).toBe(3000);
});

test("a viewer reads the reports but cannot draft, return or correct", async ({ page, shop }) => {
  await openStock(page, shop.owner);
  await signIn(page, shop.viewer);
  await open(page, "Reports");
  const profit = page.getByRole("region", { name: "Profit report" });
  await expect(profit.getByText("Profit depends on the costs and expenses that have been entered.")).toBeVisible();
  const trial = page.getByRole("table", { name: "Trial balance" });
  await expect(trial.getByRole("row", { name: /^Total PKR 0\.00/ })).toBeVisible();
  await expect(page.locator(".error")).toHaveCount(0);

  await previewOther(page, "expense");
  await page.getByLabel("Category").selectOption("rent");
  await page.getByLabel("Expense amount (PKR)").fill("50");
  await page.getByRole("button", { name: "Preview entry" }).click();
  await expect(page.getByRole("alert").filter({ hasText: "does not permit" })).toBeVisible();

  const dialog = await openReceipt(page, "Opening balances");
  await dialog.getByRole("button", { name: "Correct this entry" }).click();
  await page.getByLabel("Reason for the correction").fill("Test");
  await page.getByRole("button", { name: "Preview correction" }).click();
  await expect(page.getByRole("alert").filter({ hasText: "does not permit" }).filter({ visible: true })).toBeVisible();
  await expect(page.getByLabel("Reason for the correction")).toBeDisabled();
  expect((await recent(page, shop.owner)).filter((entry) => entry.kind === "reversal")).toEqual([]);
});

test("every report figure opens its entries, and all entries are paged", async ({ page, shop }) => {
  await openStock(page, shop.owner);
  const rent = await postEntry(page, shop.owner, {
    kind: "expense", category: "rent", amount_paisa: 4000, payments: [{ tender: "cash", amount_paisa: 4000 }],
  });
  await postEntry(page, shop.owner, {
    kind: "expense", category: "wages", amount_paisa: 1000, payments: [{ tender: "cash", amount_paisa: 1000 }],
  });
  await signIn(page, shop.owner);
  await open(page, "Reports");

  const profit = page.getByRole("table", { name: "Profit" });
  const expenses = (await get(page, shop.owner, "/api/reports/profit")).lines.expenses;
  await expect(profit.getByRole("row", { name: /^Expenses PKR 50\.00/ })).toBeVisible();
  await profit.getByRole("button", { name: "Show entries behind Expenses Rent" }).click();
  const list = page.getByRole("table", { name: "Entries list" });
  const rentFilter = new URLSearchParams(expenses.categories[0].filter);
  const behind = await get(page, shop.owner, "/api/events?" + rentFilter);
  expect(behind.events.map((row) => row.event_id)).toEqual([rent]);
  await expect(list.getByRole("button", { name: /^View receipt for event/ })).toHaveCount(1);
  await expect(list.getByRole("button", { name: `View receipt for event ${rent}` })).toBeVisible();
  await expect(list.getByRole("row", { name: /Expense PKR 40\.00 \+PKR 40\.00/ })).toBeVisible();

  await profit.getByRole("button", { name: "Show entries behind Expenses", exact: true }).click();
  await expect(list.getByRole("button", { name: /^View receipt for event/ })).toHaveCount(2);

  // Stock and the trial balance open theirs too.
  const stock = await get(page, shop.owner, "/api/reports/stock");
  await page.getByRole("table", { name: "Stock valuation" }).getByRole("button", { name: "Show entries behind Full Cream Milk 1 L" }).click();
  const forProduct = await get(page, shop.owner, "/api/events?product_id=" + stock.products[0].product_id);
  await expect(list.getByRole("button", { name: /^View receipt for event/ })).toHaveCount(forProduct.events.length);
  await page.getByRole("table", { name: "Trial balance" }).getByRole("button", { name: "Show entries behind Cash" }).click();
  const forCash = await get(page, shop.owner, "/api/events?account=cash");
  await expect(list.getByRole("button", { name: /^View receipt for event/ })).toHaveCount(forCash.events.length);

  // The tender book lists cash with its balances.
  const book = await get(page, shop.owner, "/api/reports/tenders/cash");
  const bookTable = page.getByRole("table", { name: "Tender book entries" });
  await expect(bookTable.getByRole("button", { name: /^View receipt for event/ })).toHaveCount(book.entries.length);
  await expect(page.getByRole("region", { name: "Tender book" }).getByText("PKR 950.00", { exact: true }).first()).toBeVisible();
});

test("all entries are paged with next", async ({ page, shop }) => {
  for (let n = 0; n < 51; n++)
    await postEntry(page, shop.owner, {
      kind: "expense", category: "other", note: `Small ${n}`, amount_paisa: 1, payments: [{ tender: "cash", amount_paisa: 1 }],
    });
  const first = await get(page, shop.owner, "/api/events");
  expect(first.events).toHaveLength(50);
  expect(first.next).not.toBeNull();
  await signIn(page, shop.owner);
  await open(page, "Reports");
  const list = page.getByRole("table", { name: "Entries list" });
  await expect(list.getByRole("button", { name: /^View receipt for event/ })).toHaveCount(50);
  await page.getByRole("button", { name: "Show older entries" }).click();
  const second = await get(page, shop.owner, "/api/events?before=" + first.next);
  await expect(list.getByRole("button", { name: /^View receipt for event/ })).toHaveCount(50 + second.events.length);
  await expect(page.getByRole("button", { name: "Show older entries" })).toHaveCount(second.next === null ? 0 : 1);
  expect(second.events.at(-1).kind).toBe("opening");
});

test("a customer receipt is replaced in the payment card, and a sales return in the return card", async ({ page, shop }) => {
  await openStock(page, shop.owner);
  await signIn(page, shop.owner);
  await postSale(page); // Aslam owes PKR 300
  const sale = (await recent(page, shop.owner)).find((entry) => entry.kind === "sale");
  const catalog = await get(page, shop.owner, "/api/catalog");
  const aslam = catalog.parties.find((party) => party.name === "Aslam").id;
  const receipt = await postPayment(page, shop.owner, { party_id: aslam, amount_paisa: 10000, tender: "cash" });

  await page.reload(); // the page has not seen what the API posted
  let dialog = await openReceipt(page, "Customer receipt");
  await dialog.getByRole("button", { name: "Correct this entry" }).click();
  await page.getByLabel("Reason for the correction").fill("It was bank");
  await page.getByLabel("Reverse and replace").check();
  await page.getByRole("button", { name: "Preview correction" }).click();
  await expect(page.getByLabel("Cash amount (PKR)")).toHaveValue("100.00");
  await page.getByLabel("Received into").selectOption("bank");
  await page.getByLabel("Bank amount (PKR)").fill("100");
  await page.getByRole("button", { name: "Refresh preview" }).click();
  await page.getByRole("button", { name: /confirm payment/i }).click();
  await expect(page.getByRole("region", { name: "Payment receipt" }).getByRole("heading", { name: "Bank received" })).toBeVisible();
  const paid = await get(page, shop.owner, `/api/events/${receipt}`);
  expect(paid.reversed_by && paid.replaced_by).toBeTruthy();
  expect(await get(page, shop.owner, "/api/summary")).toMatchObject({ cash_paisa: 100000, bank_paisa: 10000, receivable_paisa: 20000 });

  // A return of one bottle against the sale, then corrected to both bottles.
  const back = await postEntry(page, shop.owner, {
    kind: "sales_return", original_event_id: sale.event_id,
    lines: [{ original_line_no: 1, quantity: "1", condition: "resalable" }],
  });
  await page.reload();
  dialog = await openReceipt(page, "Sales return");
  await dialog.getByRole("button", { name: "Correct this entry" }).click();
  await page.getByLabel("Reason for the correction").fill("Both came back");
  await page.getByLabel("Reverse and replace").check();
  await page.getByRole("button", { name: "Preview correction" }).click();
  await expect(page.getByLabel(/^Resalable quantity returned/)).toHaveValue("1");
  await page.getByLabel(/^Resalable quantity returned/).fill("2");
  await page.getByLabel("Refund in cash (PKR)").fill("100");
  await page.getByRole("button", { name: "Refresh preview" }).click();
  const review = page.getByRole("region", { name: "Entry review" });
  await expect(review.getByText("Applied to the original").locator("xpath=following-sibling::dd")).toHaveText("PKR 200.00");
  await expect(review.getByText("Refund", { exact: true }).locator("xpath=following-sibling::dd")).toHaveText("PKR 100.00");
  await review.getByRole("button", { name: "Approve revision 2" }).click();
  await expect(page.getByRole("region", { name: "Posted entry" }).getByRole("heading", { name: "Sales return recorded" })).toBeVisible();
  const before = await get(page, shop.owner, `/api/events/${back}`);
  expect(before.reversed_by && before.replaced_by).toBeTruthy();
  const books = await get(page, shop.owner, "/api/summary");
  expect(books).toMatchObject({ cash_paisa: 90000, bank_paisa: 10000, receivable_paisa: 0, net_sales_paisa: 0, inventory_paisa: 100000 });
  expect((await get(page, shop.owner, `/api/events/${sale.event_id}`)).returnable).toMatchObject([{ remaining: "0" }]);
});

test("a supplier return takes the credit per line, applied to the bill", async ({ page, shop }) => {
  await signIn(page, shop.owner);
  await postSale(page, PURCHASE); // ten bottles from Noor on credit: PKR 1,000 payable
  const bill = (await recent(page, shop.owner)).find((entry) => entry.kind === "purchase");
  const dialog = await openReceipt(page, "Purchase");
  await dialog.getByRole("button", { name: "Return items" }).click();
  await page.getByLabel(/^Quantity returned from line 1/).fill("2");
  await page.getByLabel("Supplier credit for line 1 (PKR)").fill("200");
  await page.getByRole("button", { name: "Preview return" }).click();
  const review = page.getByRole("region", { name: "Entry review" });
  await expect(review.getByText("Applied to the original").locator("xpath=following-sibling::dd")).toHaveText("PKR 200.00");
  await expect(review.getByText("Money received", { exact: true }).locator("xpath=following-sibling::dd")).toHaveText("PKR 0.00");
  await expect(review.getByRole("row", { name: /Full Cream Milk 1 L 10 bottle -2 bottle 8 bottle/ })).toBeVisible();
  await review.getByRole("button", { name: "Approve revision 1" }).click();
  await expect(page.getByRole("region", { name: "Posted entry" }).getByRole("heading", { name: "Supplier return recorded" })).toBeVisible();
  expect(await get(page, shop.owner, "/api/summary")).toMatchObject({ payable_paisa: 80000, inventory_paisa: 80000 });
  const returned = (await recent(page, shop.owner)).find((entry) => entry.kind === "purchase_return");
  expect(await get(page, shop.owner, `/api/events/${returned.event_id}`)).toMatchObject({ original_event_id: bill.event_id, total_paisa: 20000 });
});

test("a supplier line with no credit warns and needs a reason", async ({ page, shop }) => {
  await signIn(page, shop.owner);
  await postSale(page, PURCHASE);
  const dialog = await openReceipt(page, "Purchase");
  await dialog.getByRole("button", { name: "Return items" }).click();
  await page.getByLabel(/^Quantity returned from line 1/).fill("1");
  await page.getByLabel("Supplier credit for line 1 (PKR)").fill("0");
  await expect(page.getByText(/is booked as a loss/)).toBeVisible();
  await page.getByRole("button", { name: "Preview return" }).click();
  const review = page.getByRole("region", { name: "Entry review" });
  await expect(review.getByText(/Give the reason/)).toBeVisible();
  await page.getByLabel(/^Reason/).fill("Supplier will not pay for a broken bottle");
  await page.getByRole("button", { name: "Refresh preview" }).click();
  await review.getByRole("button", { name: "Approve revision 2" }).click();
  await expect(page.getByRole("region", { name: "Posted entry" }).getByRole("heading", { name: "Supplier return recorded" })).toBeVisible();
  expect(await get(page, shop.owner, "/api/reports/profit")).toMatchObject({ lines: { purchase_return_variance: { paisa: 10000 } } });
});
