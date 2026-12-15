// What the card offers when the words do not settle a record or a number. The API here is synthetic.
import assert from "node:assert/strict";
import { expect, test } from "@playwright/test";

test.use({ serviceWorkers: "block" });

const parties = [
  { id: "khan", name: "Aslam Khan", role: "customer", aliases: [] },
  { id: "baig", name: "Aslam Baig", role: "customer", aliases: [] },
];
const product = (id, name, unit) => ({ id, name, unit, sale_price_paisa: 15000, aliases: [] });
const products = [
  product("milk", "Full Cream Milk", "bottle"),
  product("tea95", "Red Tea 95 g", "packet"),
  product("tea190", "Red Tea 190 g", "packet"),
  product("crate", "Tea crate", "carton"),
];

const payload = {
  kind: "sale", party_id: null, party_choices: ["khan", "baig"], paid_paisa: null, discount_paisa: 0,
  issues: ["Which Aslam?"],
  spoken_paid: { words: "do sau diye", paisa: 20000 },
  spoken_discount: { words: "kuch chhor diya", paisa: null },
  lines: [
    { product_id: "milk", quantity: "2", unit_price_paisa: 15000, price_source: "catalogue" },
    {
      product_id: null, choices: ["tea95", "tea190"], quantity: null, unit_price_paisa: null,
      spoken_quantity: { words: "ek darjan", value: "12", other: "1", reason: "A dozen, or one." },
      spoken_price: {
        words: "5 sau", paisa: 50000, other_paisa: 5000,
        reason: "<b>500</b> was said after both items; it may be the bill total.",
      },
      role_note: "500 may be the total for this line",
    },
  ],
};

// Serve one draft; every saved payload comes back as the next revision, and is kept for the test.
async function openDraft(page, draftPayload) {
  const saved = [];
  const errors = [];
  page.on("pageerror", (error) => errors.push(error.message));
  const draft = {
    id: "offers", version: 1, text: "synthetic words", status: "draft", total_paisa: null,
    due_paisa: null, issues: [], payload: draftPayload,
  };
  await page.route("**/api/**", (route) => {
    const request = route.request();
    const reply = (json, status = 200) => route.fulfill({ json, status });
    switch (request.method() + " " + new URL(request.url()).pathname) {
      case "GET /api/catalog":
        return reply({ products, parties });
      case "GET /api/summary":
        return reply({
          cash_paisa: 0, net_sales_paisa: 0, inventory_paisa: 0, cogs_paisa: 0,
          receivable_paisa: 0, payable_paisa: 0, stock: [], recent: [],
        });
      case "POST /api/drafts":
        return reply(draft, 201);
      case "PUT /api/drafts/offers":
        saved.push(request.postDataJSON().payload);
        return reply({ ...draft, payload: saved.at(-1), version: saved.length + 1 });
      default:
        return reply({ detail: "Unexpected fixture request" }, 404);
    }
  });
  await page.goto("/app");
  await page.getByLabel("Shop token").fill("fictional");
  await page.getByRole("button", { name: "Open workspace" }).click();
  await page.getByRole("navigation").getByRole("button", { name: "New entry" }).click();
  await page.getByLabel("Entry text").fill(draft.text);
  await page.getByRole("button", { name: "Create draft" }).click();
  const button = (name) => page.getByRole("button", { name, exact: true });
  const save = async () => {
    const revision = saved.length + 2;
    await button("Save revision").click();
    await page.getByText(`Revision ${revision} saved.`).waitFor();
    return saved.at(-1);
  };
  return { button, save, errors };
}

test("offered records and numbers are taken by a tap, and Save sends every field back", async ({ page }) => {
  const { button, save, errors } = await openDraft(page, payload);
  const first = page.getByRole("group", { name: "Item 1" });
  const second = page.getByRole("group", { name: "Item 2" });

  // Nothing is filled in from the words.
  await expect(second.getByLabel("Product", { exact: true })).toHaveValue("");
  await expect(second.getByLabel(/^Quantity/)).toHaveValue("");
  await expect(second.getByLabel(/^Unit price/)).toHaveValue("");
  await expect(page.getByLabel("Cash received (PKR)")).toHaveValue("");
  await expect(second.getByText("You said “5 sau”.")).toBeVisible();
  await expect(second.getByText("You said “ek darjan”.")).toBeVisible();
  await expect(second.getByText("A dozen, or one.")).toBeVisible();
  await expect(second.getByText("500 may be the total for this line")).toBeVisible();
  // Model text is shown as text.
  await expect(second.getByText("<b>500</b> was said after both items")).toBeVisible();
  await expect(page.getByText("You said “kuch chhor diya”. Type the amount.")).toBeVisible();
  await expect(first.getByRole("group", { name: "Offered products" })).toHaveCount(0);

  // An untouched draft goes back as it came.
  await page.getByRole("checkbox", { name: "Which Aslam?" }).check();
  assert.deepEqual(await save(), { ...payload, issues: [] });

  await button("Aslam Baig").click();
  await expect(page.getByLabel("Customer", { exact: true })).toHaveValue("baig");
  await expect(button("Aslam Baig")).toHaveAttribute("aria-pressed", "true");
  await button("Red Tea 190 g").click();
  await expect(second.getByLabel("Product", { exact: true })).toHaveValue("tea190");
  await button("Use 12").click();
  await button("or 1").click();
  await expect(second.getByLabel("Quantity (packet)")).toHaveValue("1");
  await button("or PKR 50.00").click();
  await expect(second.getByLabel(/^Unit price/)).toHaveValue("50.00");
  await button("Use PKR 500.00").click(); // the other offer stays within reach
  await expect(second.getByLabel(/^Unit price/)).toHaveValue("500.00");
  await expect(button("Use PKR 500.00")).toHaveAttribute("aria-pressed", "true");
  await button("Use PKR 200.00").click();
  await expect(page.getByText("Read as PKR 200.00.")).toBeVisible();

  const chosen = {
    ...payload, issues: [], party_id: "baig", paid_paisa: 20000,
    lines: [payload.lines[0], { ...payload.lines[1], product_id: "tea190", quantity: "1", unit_price_paisa: 50000 }],
  };
  assert.deepEqual(await save(), chosen);

  // Removing a line leaves the other line's offers with it.
  await button("Remove item 1").click();
  assert.deepEqual((await save()).lines, [chosen.lines[1]]);
  assert.deepEqual(errors, []);
});

test("an offered record follows the dropdown's clearing rules", async ({ page }) => {
  const { button, save, errors } = await openDraft(page, {
    kind: "sale", party_id: null, paid_paisa: 30000, paid_source: "total", discount_paisa: 0, issues: [],
    lines: [
      { product_id: "milk", choices: ["milk", "tea95"], quantity: "2", unit_price_paisa: 15000, price_source: "catalogue" },
      {
        product_id: null, choices: ["crate"], quoted_unit: "packet", quantity: null, unit_price_paisa: null,
        spoken_quantity: { words: "do", value: null, other: "2" },
        spoken_price: { words: "sau", paisa: null, other_paisa: 10000 },
      },
    ],
  });
  const first = page.getByRole("group", { name: "Item 1" });

  // Tapping the record already chosen changes nothing.
  await button("Full Cream Milk").click();
  await expect(first.getByLabel(/^Unit price/)).toHaveValue("150.00");
  await expect(page.getByLabel("Cash received (PKR)")).toHaveValue("300.00");

  // Another record drops the catalogue price and the cash filled in from the total.
  await button("Red Tea 95 g").click();
  await expect(first.getByLabel(/^Unit price/)).toHaveValue("");
  await expect(page.getByLabel("Cash received (PKR)")).toHaveValue("");

  // A single value from either reading is offered; a record in another unit withdraws both offers.
  await expect(button("Use 2")).toBeVisible();
  await expect(button("Use PKR 100.00")).toBeVisible();
  await button("Tea crate").click();
  await page.getByText("This item is stocked by carton.").waitFor();
  await expect(button("Use 2")).toHaveCount(0);
  await expect(button("Use PKR 100.00")).toHaveCount(0);
  const line = (await save()).lines[1];
  assert.deepEqual(line, { product_id: "crate", choices: ["crate"], quantity: null, unit_price_paisa: null });
  assert.deepEqual(errors, []);
});
