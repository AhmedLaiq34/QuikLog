// Helpers for the browser tests of the books: reading and posting through the real API with a shop's token.
import { randomUUID } from "node:crypto";
import { expect } from "./fixtures.mjs";

export async function call(page, token, method, path, body) {
  const response = await page.request.fetch(path, {
    method,
    headers: { Authorization: `Bearer ${token}` },
    ...(body && { data: body }),
  });
  return { status: response.status(), json: await response.json() };
}

export async function get(page, token, path) {
  const { status, json } = await call(page, token, "GET", path);
  expect(status, path).toBe(200);
  return json;
}

// A new kind of entry, drafted and approved through the API, so that a test can start from a known state.
export async function postEntry(page, token, entry) {
  const created = await call(page, token, "POST", "/api/entries", entry);
  expect(created.status, JSON.stringify(created.json)).toBe(201);
  expect(created.json.issues).toEqual([]);
  const posted = await call(page, token, "POST", `/api/drafts/${created.json.id}/confirm`, {
    version: created.json.version,
    key: randomUUID(),
  });
  expect(posted.status, JSON.stringify(posted.json)).toBe(200);
  return posted.json.event_id;
}

export async function milk(page, token) {
  const catalog = await get(page, token, "/api/catalog");
  return catalog.products.find((product) => product.name.startsWith("Full Cream Milk")).id;
}

// Ten bottles at PKR 100 each, as the opening stock of a seeded shop (which has PKR 1,000 in cash).
export async function openStock(page, token, quantity = "10", cost_paisa = 100000) {
  const product_id = await milk(page, token);
  return postEntry(page, token, { kind: "opening", stock: [{ product_id, quantity, cost_paisa }] });
}

export async function recent(page, token) {
  return (await get(page, token, "/api/summary")).recent;
}

// Open a posted entry's receipt from the Balances page, newest entry of that kind first.
export async function openReceipt(page, kind) {
  await page.getByRole("navigation").getByRole("button", { name: "Balances", exact: true }).click();
  const row = page.getByRole("row").filter({ has: page.getByRole("cell", { name: kind, exact: true }) }).first();
  await row.getByRole("button", { name: /^View receipt for event/ }).click();
  const dialog = page.getByRole("dialog", { name: "Posted receipt" });
  await expect(dialog).toBeVisible();
  return dialog;
}

export async function postPayment(page, token, body) {
  const created = await call(page, token, "POST", "/api/settlements", body);
  expect(created.status, JSON.stringify(created.json)).toBe(201);
  const posted = await call(page, token, "POST", `/api/drafts/${created.json.id}/confirm`, {
    version: created.json.version,
    key: randomUUID(),
  });
  expect(posted.status, JSON.stringify(posted.json)).toBe(200);
  return posted.json.event_id;
}
