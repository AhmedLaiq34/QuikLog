// The shop's main workflows in a real browser, against the real API and PostgreSQL.
import { createDraft, expect, open, PURCHASE, resolveIssues, SALE, signIn, summary, test } from "./fixtures.mjs";

async function post(page, words) {
  await createDraft(page, words);
  await resolveIssues(page);
  await page.getByRole("button", { name: /^Approve revision/ }).click();
  await expect(page.getByRole("region", { name: "Posted receipt" })).toBeVisible();
  await page.getByRole("button", { name: "Start new entry" }).click();
}

test("a wrong token is refused", async ({ page }) => {
  await signIn(page, "not-a-shop-token");
  await expect(page.getByRole("alert").filter({ hasText: "valid shop token" })).toBeVisible();
});

test("buy on credit, sell on credit, take a payment and ask the balance", async ({ page, shop }) => {
  await signIn(page, shop.owner);
  await post(page, PURCHASE);
  await post(page, SALE);

  await open(page, "Statements");
  await page.getByLabel("Customer or supplier").selectOption({ label: "Aslam" });
  const statement = page.getByRole("region", { name: "Party statement" });
  await expect(statement.getByRole("definition")).toHaveText("PKR 300.00");
  await page.getByLabel("Cash amount (PKR)").fill("100");
  await page.getByRole("button", { name: /preview payment/i }).click();
  await page.getByRole("button", { name: /confirm payment/i }).click();
  await expect(page.getByRole("region", { name: "Payment receipt" })).toBeVisible();
  await expect(statement.getByRole("definition")).toHaveText("PKR 200.00");

  await open(page, "Ask Enterlogue");
  await page.getByLabel("Your question").fill("Aslam se abhi kitne paise lene hain?");
  await page.getByRole("button", { name: "Ask", exact: true }).click();
  const answer = page.getByRole("region", { name: "Answer" });
  await expect(answer.getByRole("heading", { name: "Answer" })).toBeVisible();
  await expect(answer.locator("strong").filter({ hasText: "Rs 200.00" })).toBeVisible();

  const books = await summary(page, shop.owner);
  expect(books).toMatchObject({ receivable_paisa: 20000, payable_paisa: 100000, net_sales_paisa: 30000 });
});

test("an unfinished draft cannot be approved until it is filled", async ({ page, shop }) => {
  await signIn(page, shop.owner);
  await createDraft(page, "Noor se 10 bottles khareedi 100 rupay each ki");
  const approve = page.getByRole("button", { name: /^Approve revision/ });
  await expect(page.getByLabel("Quantity (bottle)")).toHaveValue("10");
  await expect(approve).toBeDisabled();

  await page.getByLabel("Product", { exact: true }).selectOption({ label: "Full Cream Milk 1 L (bottle)" });
  await page.getByLabel("Cash paid (PKR)").fill("1000");
  await resolveIssues(page);
  await approve.click();
  await expect(page.getByRole("region", { name: "Posted receipt" })).toBeVisible();
  expect((await summary(page, shop.owner)).cash_paisa).toBe(0);
});

test("a model failure keeps the typed words and posts nothing", async ({ page, shop }) => {
  await signIn(page, shop.owner);
  const words = "a sentence with no recorded reply";
  await createDraft(page, words);
  await expect(page.getByRole("alert").filter({ hasText: "Groq" })).toBeVisible();
  await expect(page.getByLabel("Entry text")).toHaveValue(words);
  expect((await summary(page, shop.owner)).recent.filter((entry) => entry.kind !== "opening")).toEqual([]);
});

test("a viewer reads the books but cannot draft an entry or ask", async ({ page, shop }) => {
  await signIn(page, shop.viewer);
  await expect(page.getByRole("heading", { name: "Shop overview" })).toBeVisible();
  await createDraft(page, PURCHASE);
  await expect(page.getByRole("alert").filter({ hasText: "does not permit" })).toBeVisible();
  await open(page, "Ask Enterlogue");
  await page.getByLabel("Your question").fill("Aslam se abhi kitne paise lene hain?");
  await page.getByRole("button", { name: "Ask", exact: true }).click();
  await expect(page.getByRole("alert").filter({ hasText: "does not permit" }).filter({ visible: true })).toBeVisible();
});
