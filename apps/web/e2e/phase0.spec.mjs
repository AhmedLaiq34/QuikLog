// Browser behaviour Phase 0 must add. Each test is marked "expected to fail" until its task is
// built: when it starts passing, Playwright reports it and the marker is removed.
import { createDraft, expect, open, PURCHASE, resolveIssues, signIn, summary, test } from "./fixtures.mjs";

const soon = { timeout: 3_000 };

test("0.2: a product named without a unit keeps its quantity", async ({ page, shop }) => {
  await signIn(page, shop.owner);
  await createDraft(page, "Aslam ko 2 doodh becha 150 ka");
  await expect(page.getByLabel("Quantity (bottle)")).toHaveValue("2");
  await expect(page.getByLabel("Unit price (PKR) per bottle")).toHaveValue("");
  await expect(page.getByRole("checkbox", { name: /one unit or the whole bill/ })).toBeVisible();
});

test("0.9: an unpriced udhaar sale shows the catalogue price and zero cash", async ({ page, shop }) => {
  await signIn(page, shop.owner);
  await createDraft(page, "Aslam ko do botal doodh udhaar diye.");
  await expect(page.getByLabel("Unit price (PKR) per bottle")).toHaveValue("150.00");
  await expect(page.getByText("Catalogue price. The words gave none.")).toBeVisible();
  await expect(page.getByLabel("Cash received (PKR)")).toHaveValue("0.00");
  await page.getByLabel("Unit price (PKR) per bottle").fill("160");
  await expect(page.getByText("Catalogue price. The words gave none.")).toBeHidden();
});

test("0.9: a cash sale shows the total filled in as cash", async ({ page, shop }) => {
  await signIn(page, shop.owner);
  await createDraft(page, "2 doodh cash mein becha 150 rupay each");
  await expect(page.getByLabel("Cash received (PKR)")).toHaveValue("300.00");
  await expect(page.getByText("filled in because your words say cash")).toBeVisible();
  await resolveIssues(page);
  await expect(page.getByText("filled in because your words say cash")).toBeVisible(); // survives a saved revision
});

test("0.3: a lost approval is recovered after a reload and posts once", async ({ page, shop }) => {
  test.fail();
  await signIn(page, shop.owner);
  await createDraft(page, PURCHASE);
  await resolveIssues(page);
  let dropped = false;
  await page.route("**/api/drafts/*/confirm", async (route) => {
    if (dropped) return route.continue();
    dropped = true;
    await route.fetch(); // the purchase is posted
    await route.abort("connectionreset"); // and the answer is lost
  });
  await page.getByRole("button", { name: /^Approve revision/ }).click();
  await expect(page.getByRole("button", { name: "Retry confirmation" })).toBeVisible();

  await page.reload();
  await open(page, "New entry");
  await page.getByRole("button", { name: /check this approval/i }).click(soon);
  await expect(page.getByRole("region", { name: "Posted receipt" })).toBeVisible();
  expect((await summary(page, shop.owner)).recent).toHaveLength(1);
});

test("0.10: a model failure does not suggest a manual entry", async ({ page, shop }) => {
  test.fail();
  await signIn(page, shop.owner);
  await createDraft(page, "a sentence with no recorded reply");
  const alert = page.getByRole("alert").filter({ hasText: "Groq" });
  await expect(alert).toContainText("could not complete"); // the provider failure, not another error
  await expect(alert).not.toContainText("manual entry", soon);
});
