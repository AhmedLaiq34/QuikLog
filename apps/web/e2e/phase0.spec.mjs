// Browser behaviour added in Phase 0.
import { createDraft, expect, open, PURCHASE, resolveIssues, signIn, summary, test } from "./fixtures.mjs";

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

test("a cash total filled in earlier is cleared when the quantity changes", async ({ page, shop }) => {
  await signIn(page, shop.owner);
  await createDraft(page, "2 doodh cash mein becha 150 rupay each");
  await page.getByLabel("Quantity (bottle)").fill("3");
  await expect(page.getByLabel("Cash received (PKR)")).toHaveValue("");
  await expect(page.getByText("filled in because your words say cash")).toBeHidden();
});

test("a catalogue sale price does not carry into a purchase", async ({ page, shop }) => {
  await signIn(page, shop.owner);
  await createDraft(page, "Aslam ko do botal doodh udhaar diye.");
  await expect(page.getByLabel("Unit price (PKR) per bottle")).toHaveValue("150.00");
  await page.getByLabel("Transaction type").selectOption("purchase");
  await expect(page.getByLabel("Unit price (PKR) per bottle")).toHaveValue("");
});

// Approve a purchase while the confirmation is intercepted by `intercept`, once.
async function approveWith(page, token, intercept) {
  await signIn(page, token);
  await createDraft(page, PURCHASE);
  await resolveIssues(page);
  let intercepted = false;
  await page.route("**/api/drafts/*/confirm", async (route) => {
    if (intercepted) return route.continue();
    intercepted = true;
    await intercept(route);
  });
  await page.getByRole("button", { name: /^Approve revision/ }).click();
}

const replyLost = async (route) => {
  await route.fetch(); // the purchase is posted
  await route.abort("connectionreset"); // and the answer is lost
};

async function reloadToEntry(page) {
  await page.reload();
  await open(page, "New entry");
}

for (const [name, intercept] of [
  ["whose reply was lost", replyLost],
  ["that never reached the service", (route) => route.abort("connectionreset")],
]) {
  test(`0.3: an approval ${name} is checked after a reload and posts once`, async ({ page, shop }) => {
    await approveWith(page, shop.owner, intercept);
    await expect(page.getByRole("button", { name: "Retry confirmation" })).toBeVisible();
    // Nothing can be changed or abandoned while the outcome is unknown.
    await expect(page.getByRole("button", { name: "Leave draft" })).toBeDisabled();
    await expect(page.getByLabel("Cash paid (PKR)")).toBeDisabled();

    await reloadToEntry(page);
    await expect(page.getByText("may not have finished")).toBeVisible();
    await expect(page.getByText(PURCHASE)).toBeVisible();
    await page.getByRole("button", { name: "Check this approval" }).click();
    await expect(page.getByRole("region", { name: "Posted receipt" })).toBeVisible();
    expect((await summary(page, shop.owner)).recent.filter((entry) => entry.kind !== "opening")).toHaveLength(1);

    await reloadToEntry(page); // settled: the next reload starts clean
    await expect(page.getByLabel("Entry text")).toBeVisible();
  });
}

test("0.3: a refused approval unlocks the draft and leaves nothing to recover", async ({ page, shop }) => {
  await approveWith(page, shop.owner, (route) =>
    route.fulfill({ status: 409, json: { detail: "The purchase payment exceeds the cash available." } }));
  await expect(page.getByRole("alert").filter({ hasText: "exceeds the cash" })).toBeVisible();
  await expect(page.getByRole("button", { name: "Leave draft" })).toBeEnabled();
  await reloadToEntry(page);
  await expect(page.getByLabel("Entry text")).toBeVisible();
  expect((await summary(page, shop.owner)).recent.filter((entry) => entry.kind !== "opening")).toEqual([]);
});

test("0.3: another shop in the same tab does not see the pending entry", async ({ page, shop, request }) => {
  const other = await (await request.post("/api/e2e/shop")).json();
  await approveWith(page, shop.owner, replyLost);
  await expect(page.getByRole("button", { name: "Retry confirmation" })).toBeVisible();
  await page.getByRole("button", { name: "Disconnect" }).click();
  await page.getByLabel("Shop token", { exact: true }).fill(other.owner);
  await page.getByRole("button", { name: "Open workspace" }).click();
  await open(page, "New entry");
  await expect(page.getByLabel("Entry text")).toBeVisible();
  await expect(page.getByText(PURCHASE)).toBeHidden();
});

test("0.10: a model failure does not suggest a manual entry", async ({ page, shop }) => {
  await signIn(page, shop.owner);
  await createDraft(page, "a sentence with no recorded reply");
  const alert = page.getByRole("alert").filter({ hasText: "Groq" });
  await expect(alert).toContainText("could not complete"); // the provider failure, not another error
  await expect(alert).not.toContainText("manual entry");
  await expect(alert).toContainText("Your words are kept");
});

test("a price said in words is offered, not filled in", async ({ page, shop }) => {
  await signIn(page, shop.owner);
  await createDraft(page, "Aslam ko ek doodh pachpan mein becha"); // the recorded entry reading says 50
  const price = page.getByLabel("Unit price (PKR) per bottle");
  await expect(price).toHaveValue("");
  await expect(page.getByText("You said “pachpan mein”.")).toBeVisible();
  await page.getByRole("button", { name: "Use PKR 55.00" }).click();
  await expect(price).toHaveValue("55.00");
  await expect(page.getByText("Read as PKR 55.00.")).toBeVisible();
  await page.getByLabel("Cash received (PKR)").fill("0");
  await resolveIssues(page);
  await expect(price).toHaveValue("55.00"); // survives a saved revision
});
