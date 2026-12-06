import test from "node:test";
import assert from "node:assert/strict";
import { api, ApiError, sendJson, money, fromPkr, toPkr, entriesFilter } from "../lib/api.ts";

test("PKR entry preserves paisa and distinguishes unknown from cash zero", () => {
  assert.equal(fromPkr("1000.09"), 100009);
  assert.equal(fromPkr("0"), 0);
  for (const value of ["", " ", "2.111", "-1", "1e3", "90071992547410"])
    assert.equal(fromPkr(value), null);
  assert.equal(money(null), "—");
  assert.equal(money(100009), "PKR 1,000.09");
  assert.equal(toPkr(null), "");
  assert.equal(toPkr(100009), "1000.09");
});

test("requests send the shop credential and surface API validation details", async (t) => {
  t.mock.method(globalThis, "fetch", async (path, options) => {
    assert.equal(path, "/api/drafts");
    assert.equal(options.headers.get("authorization"), "Bearer test-token");
    assert.equal(options.headers.get("content-type"), "application/json");
    assert.equal(options.cache, "no-store");
    return Response.json(
      { detail: [{ msg: "Unknown unit" }] },
      { status: 422 },
    );
  });
  await assert.rejects(
    api("test-token", "/api/drafts", sendJson("POST", { text: "purchase" })),
    (error) =>
      error instanceof ApiError &&
      error.status === 422 &&
      error.message === "Unknown unit",
  );
});

test("payments retain a gateway failure status even without a JSON body", async (t) => {
  t.mock.method(
    globalThis,
    "fetch",
    async () => new Response("Gateway timeout", { status: 504 }),
  );
  await assert.rejects(
    api("test-token", "/api/drafts/example/confirm", sendJson("POST", {})),
    (error) => error instanceof ApiError && error.status === 504,
  );
});

test("a figure card's entries become an events filter without its empty fields", () => {
  assert.equal(entriesFilter(null), null);
  assert.deepEqual(entriesFilter({ kind: "sale", party_id: null, start: "2026-11-01", end: "2026-11-30", category: "" }), {
    kind: "sale",
    start: "2026-11-01",
    end: "2026-11-30",
  });
});
