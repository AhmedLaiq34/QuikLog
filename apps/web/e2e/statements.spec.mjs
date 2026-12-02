// Statement cutoff and paging, and the bank and wallet balances. The API here is synthetic: a real statement
// would need more than fifty entries to page.
import assert from "node:assert/strict";
import { expect, open, signIn, test } from "./fixtures.mjs";

test.use({ serviceWorkers: "block" });

const aslam = { id: "aslam", name: "Aslam", role: "customer", aliases: [] };
const summary = {
  cash_paisa: 100000, bank_paisa: 50000, wallet_paisa: 20000, net_sales_paisa: 0, inventory_paisa: 0, cogs_paisa: 0,
  receivable_paisa: 0, payable_paisa: 0, stock: [], recent: [],
};
const entry = (id, date, balance) => ({
  event_id: id, kind: "sale", business_date: date, delta_paisa: 100, balance_paisa: balance, outstanding_paisa: 100,
});

test("the statement is read through a cutoff date and earlier entries are added with next", async ({ page }) => {
  const requests = [];
  await page.route("**/api/**", (route) => {
    const url = new URL(route.request().url());
    const reply = (json) => route.fulfill({ json });
    if (url.pathname === "/api/catalog") return reply({ products: [], parties: [aslam] });
    if (url.pathname === "/api/summary") return reply(summary);
    if (url.pathname === "/api/parties/aslam/statement") {
      requests.push(url.search);
      const through = url.searchParams.get("through");
      if (url.searchParams.get("before") === "7")
        return reply({ party_id: "aslam", name: "Aslam", role: "customer", balance_paisa: 200, next: null, entries: [entry("old", "2026-01-01", 100)] });
      return reply({
        party_id: "aslam", name: "Aslam", role: "customer", balance_paisa: through ? 100 : 200, next: through ? null : 7,
        entries: [entry("new", through ?? "2026-02-01", through ? 100 : 200)],
      });
    }
    return reply({ detail: "Unexpected fixture request " + url.pathname }, 404);
  });
  await signIn(page, "fixture");
  await open(page, "Balances");
  await expect(page.getByText("Bank balance")).toBeVisible();
  await expect(page.getByText("PKR 500.00", { exact: true })).toBeVisible();
  await expect(page.getByText("Wallet balance")).toBeVisible();
  await expect(page.getByText("PKR 200.00", { exact: true })).toBeVisible();

  await open(page, "Statements");
  await page.getByLabel("Customer or supplier").selectOption("aslam");
  const rows = page.getByRole("region", { name: "Statement entries" }).getByRole("row");
  await expect(rows).toHaveCount(2);
  await page.getByRole("button", { name: "Show earlier entries" }).click();
  await expect(rows).toHaveCount(3);
  await expect(page.getByRole("button", { name: "Show earlier entries" })).toHaveCount(0);
  assert.deepEqual(requests, ["", "?before=7"]);

  await page.getByLabel("Statement through (business date)").fill("2026-01-15");
  await expect(rows).toHaveCount(2);
  assert.equal(requests.at(-1), "?through=2026-01-15");
  await expect(page.getByRole("button", { name: "Show earlier entries" })).toHaveCount(0);
});
