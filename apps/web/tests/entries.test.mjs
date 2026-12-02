import test from "node:test";
import assert from "node:assert/strict";
import { categoryLabel, eventLabel, expenseCategories, tenderLabel, tenders } from "../lib/api.ts";
import {
  countInput,
  emptyCount,
  emptyExpense,
  emptyOpening,
  expenseInput,
  noTenders,
  openingInput,
} from "../lib/entries.ts";

const milk = "00000000-0000-4000-8000-0000000000a1";

test("every kind of entry and every tender has a label", () => {
  const kinds = [
    "sale", "purchase", "customer_receipt", "supplier_payment", "opening", "expense",
    "sales_return", "purchase_return", "stock_count", "reversal",
  ];
  for (const kind of kinds) assert.match(eventLabel(kind), /^[A-Z]/);
  assert.equal(new Set(kinds.map(eventLabel)).size, kinds.length);
  assert.deepEqual(tenders.map(tenderLabel), ["Cash", "Bank", "Wallet"]);
});

test("expense categories are the fixed list", () => {
  assert.deepEqual(
    [...expenseCategories],
    ["rent", "utilities", "wages", "transport", "cleaning", "packaging", "repairs", "fees", "other"],
  );
  assert.equal(categoryLabel("utilities"), "Utilities");
});

test("an expense sends only the payment rows that were filled in", () => {
  assert.deepEqual(expenseInput({ ...emptyExpense, amount: "120.50" }), {
    kind: "expense", category: "rent", amount_paisa: 12050,
  });
  assert.deepEqual(
    expenseInput({
      category: "other", amount: "100", note: " Tea ",
      payments: { ...noTenders, cash: "40", wallet: "60.5" },
    }),
    {
      kind: "expense", category: "other", amount_paisa: 10000, note: "Tea",
      payments: [{ tender: "cash", amount_paisa: 4000 }, { tender: "wallet", amount_paisa: 6050 }],
    },
  );
  assert.throws(() => expenseInput({ ...emptyExpense, amount: "" }), /expense amount/);
  assert.throws(
    () => expenseInput({ ...emptyExpense, amount: "5", payments: { ...noTenders, bank: "1.234" } }),
    /bank amount/,
  );
});

test("an opening is stock with tenders, or one debt", () => {
  assert.deepEqual(
    openingInput({
      ...emptyOpening,
      stock: [
        { product: milk, quantity: " 10 ", cost: "1000" },
        { product: milk, quantity: "2", cost: "" }, // no cost: the card reports it
        { product: "", quantity: "", cost: "" }, // untouched rows are skipped
      ],
      tenders: { ...noTenders, bank: "500" },
    }),
    {
      kind: "opening",
      stock: [
        { product_id: milk, quantity: "10", cost_paisa: 100000 },
        { product_id: milk, quantity: "2" },
      ],
      tenders: [{ tender: "bank", amount_paisa: 50000 }],
    },
  );
  assert.deepEqual(openingInput({ ...emptyOpening, mode: "debt", party: milk, amount: "75" }), {
    kind: "opening", party_id: milk, amount_paisa: 7500,
  });
  assert.throws(() => openingInput({ ...emptyOpening, mode: "debt", amount: "75" }), /Choose the customer/);
  assert.throws(
    () => openingInput({ ...emptyOpening, stock: [{ product: "", quantity: "3", cost: "" }] }),
    /Choose a product for stock line 1/,
  );
});

test("a count needs a reason, a product and a counted quantity per line", () => {
  assert.throws(() => countInput(emptyCount), /reason/);
  assert.throws(() => countInput({ reason: "Shelf check", lines: [{ product: milk, counted: "", value: "" }] }), /counted quantity/);
  assert.deepEqual(
    countInput({
      reason: " Shelf check ",
      lines: [
        { product: milk, counted: "12", value: "250.00" },
        { product: "", counted: "", value: "" },
      ],
    }),
    { kind: "stock_count", reason: "Shelf check", lines: [{ product_id: milk, counted_quantity: "12", value_paisa: 25000 }] },
  );
});
