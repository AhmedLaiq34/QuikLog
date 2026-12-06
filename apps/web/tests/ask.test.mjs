import test from "node:test";
import assert from "node:assert/strict";
import { askBody, cardDates, needsMarker, refusalLines } from "../lib/ask.ts";

test("a figure's days read as a period, a day or a balance through a day", () => {
  assert.equal(cardDates({ start: "2026-11-01", end: "2026-11-30" }), "2026-11-01 to 2026-11-30");
  assert.equal(cardDates({ start: "2026-11-10", end: "2026-11-10" }), "On 2026-11-10");
  assert.equal(cardDates({ start: null, end: "2026-12-03" }), "Through 2026-12-03");
  assert.equal(cardDates({ start: null, end: null }), "");
});

test("the marker is shown whenever a card is unchecked", () => {
  assert.equal(needsMarker({ unchecked: true, marker: "m" }), true);
  assert.equal(needsMarker({ unchecked: true, marker: null }), true);
  assert.equal(needsMarker({ unchecked: false, marker: null }), false);
});

test("a tapped option sends its label with the thread; a typed reply only the thread", () => {
  assert.deepEqual(askBody("Ali Raza", { continuation: "t", selection: "r2" }), {
    question: "Ali Raza",
    selection: "r2",
    continuation: "t",
  });
  assert.deepEqual(askBody("Ali Hassan wala", { continuation: "t" }), { question: "Ali Hassan wala", continuation: "t" });
  assert.deepEqual(askBody("doodh?"), { question: "doodh?" });
});

test("every refusal reason has a fixed line with no digit", () => {
  for (const reason of ["change_request", "future", "another_shop", "cannot_know", "unsupported"]) {
    assert.ok(refusalLines[reason] && !/[0-9]/.test(refusalLines[reason]), reason);
  }
});
