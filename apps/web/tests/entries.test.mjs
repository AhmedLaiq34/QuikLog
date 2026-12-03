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
  emptyReturn,
  entryFields,
  returnFields,
  returnInput,
} from "../lib/entries.ts";
import { confirmRequest, ownReceipt } from "../lib/correction.ts";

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
  assert.throws(() => expenseInput({ ...emptyExpense, amount: "120.50" }), /category/);
  assert.deepEqual(expenseInput({ ...emptyExpense, category: "rent", amount: "120.50" }), {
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
  assert.throws(() => expenseInput({ ...emptyExpense, category: "rent", amount: "" }), /expense amount/);
  assert.throws(
    () => expenseInput({ ...emptyExpense, category: "rent", amount: "5", payments: { ...noTenders, bank: "1.234" } }),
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

test("a sales return is typed per original line, resalable and damaged apart, and sends only what is filled", () => {
  const form = emptyReturn([1, 2]);
  form.lines[0] = { lineNo: 1, quantity: "1", damaged: "0.5", credit: "" };
  form.payments = { ...noTenders, cash: "100" };
  assert.deepEqual(returnInput("sales_return", "sale1", form), {
    kind: "sales_return",
    original_event_id: "sale1",
    lines: [
      { original_line_no: 1, quantity: "1", condition: "resalable" },
      { original_line_no: 1, quantity: "0.5", condition: "damaged" },
    ],
    payments: [{ tender: "cash", amount_paisa: 10000 }],
  });
  assert.deepEqual(returnInput("sales_return", "sale1", emptyReturn([1])).lines, []);
});

test("a supplier return needs the credit of each line, in paisa", () => {
  const form = emptyReturn([1]);
  form.lines[0] = { lineNo: 1, quantity: "2", damaged: "", credit: "150.50" };
  assert.deepEqual(returnInput("purchase_return", "bill1", form), {
    kind: "purchase_return",
    original_event_id: "bill1",
    lines: [{ original_line_no: 1, quantity: "2", credit_paisa: 15050 }],
  });
  form.reason = " Supplier will not pay ";
  assert.equal(returnInput("purchase_return", "bill1", form).reason, "Supplier will not pay");
  assert.equal(returnFields(returnInput("purchase_return", "bill1", form), [1]).reason, "Supplier will not pay");
  form.lines[0].credit = "";
  assert.throws(() => returnInput("purchase_return", "bill1", form), /supplier's credit for line 1/);
});

test("the stored input of a draft fills its form again, as a replacement opens in its card", () => {
  const input = {
    kind: "expense", category: "rent", amount_paisa: 4000, note: "May",
    payments: [{ tender: "cash", amount_paisa: 2500 }, { tender: "bank", amount_paisa: 1500 }],
  };
  const fields = entryFields(input);
  assert.deepEqual(fields.form, {
    category: "rent", amount: "40.00", payments: { cash: "25.00", bank: "15.00", wallet: "" }, note: "May",
  });
  assert.deepEqual(expenseInput(fields.form), input);
  const opening = entryFields({ kind: "opening", party_id: "aslam", amount_paisa: 7500 });
  assert.equal(opening.form.mode, "debt");
  assert.equal(opening.form.amount, "75.00");
  assert.equal(entryFields({ kind: "sales_return", original_event_id: "x", lines: [] }), null);
  const back = returnFields(
    { kind: "sales_return", original_event_id: "x", lines: [
      { original_line_no: 2, quantity: "1", condition: "resalable" },
      { original_line_no: 2, quantity: "1", condition: "damaged" },
    ], payments: [{ tender: "wallet", amount_paisa: 500 }] },
    [1, 2],
  );
  assert.deepEqual(back.lines, [
    { lineNo: 1, quantity: "", damaged: "", credit: "" },
    { lineNo: 2, quantity: "1", damaged: "1", credit: "" },
  ]);
  assert.equal(back.payments.wallet, "5.00");
});

test("a replacement is approved through the reversal, with the replacement's own key", () => {
  assert.deepEqual(confirmRequest({ id: "d1", version: 2 }), {
    path: "/api/drafts/d1/confirm",
    body: { version: 2, key: "d1:2" },
  });
  const bundle = { reversalId: "r1", reversalVersion: 1 };
  assert.deepEqual(confirmRequest({ id: "d1", version: 2 }, bundle), {
    path: "/api/drafts/r1/confirm",
    body: { version: 1, key: "d1:2", replacement: { draft_id: "d1", version: 2 } },
  });
  const reply = {
    event_id: "e1", draft_id: "r1", total_paisa: 4000, due_paisa: 0,
    replacement: { event_id: "e2", draft_id: "d1", total_paisa: 3000, due_paisa: 0 },
  };
  assert.equal(ownReceipt(reply), reply);
  assert.deepEqual(ownReceipt(reply, bundle), { ...reply.replacement, reversal_event_id: "e1" });
  assert.throws(() => ownReceipt({ ...reply, replacement: undefined }, bundle), /Unexpected receipt/);
});
