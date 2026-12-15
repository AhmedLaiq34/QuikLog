// A fresh shop for each test, from the test API server (tests/e2e/serve.py).
import { expect, test as base } from "@playwright/test";

export const test = base.extend({
  shop: async ({ request }, use) => {
    const response = await request.post("/api/e2e/shop");
    expect(response.ok()).toBeTruthy();
    await use(await response.json());
  },
  // Page errors fail the test that caused them.
  page: async ({ page }, use) => {
    const errors = [];
    page.on("pageerror", (error) => errors.push(error.message));
    await use(page);
    expect(errors).toEqual([]);
  },
});

export { expect };

export async function signIn(page, token) {
  await page.goto("/app");
  await page.getByLabel("Shop token", { exact: true }).fill(token);
  await page.getByRole("button", { name: "Open workspace" }).click();
}

export async function open(page, view) {
  await page.getByRole("navigation").getByRole("button", { name: view, exact: true }).click();
}

export async function createDraft(page, words) {
  await open(page, "New entry");
  await page.getByLabel("Entry text").fill(words);
  await page.getByRole("button", { name: "Create draft" }).click();
}

// Tick every issue after reading it, as the owner does before approving.
export async function resolveIssues(page) {
  await expect(page.getByRole("heading", { name: "Review draft" })).toBeVisible();
  for (const box of await page.getByRole("checkbox").all()) await box.check();
  await page.getByRole("button", { name: "Save revision" }).click();
  await expect(page.getByText(/Revision \d+ saved\./)).toBeVisible();
}

export async function summary(page, token) {
  const response = await page.request.get("/api/summary", { headers: { Authorization: `Bearer ${token}` } });
  return response.json();
}

export const PURCHASE = "Bought 10 bottles of milk from Noor at PKR 100 each on credit";
export const SALE = "Aslam ko 2 bottle doodh becha 150 rupay each, sab udhaar";
