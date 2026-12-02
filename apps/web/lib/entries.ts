// What the owner typed on the "Other entries" forms, and the entry bodies it becomes.
// Amounts are read as whole paisa from PKR text; nothing is added up or worked out here.
import {
  fromPkr,
  tenders,
  type EntryInput,
  type ExpenseCategory,
  type Payment,
  type Tender,
} from "./api.ts";

export type TenderFields = Record<Tender, string>;
export const noTenders: TenderFields = { cash: "", bank: "", wallet: "" };

export interface OpeningFields {
  mode: "stock" | "debt";
  stock: { product: string; quantity: string; cost: string }[];
  tenders: TenderFields;
  party: string;
  amount: string;
}
export interface ExpenseFields {
  category: ExpenseCategory;
  amount: string;
  payments: TenderFields;
  note: string;
}
export interface CountFields {
  reason: string;
  lines: { product: string; counted: string; value: string }[];
}
export type EntryFields =
  | { kind: "opening"; form: OpeningFields }
  | { kind: "expense"; form: ExpenseFields }
  | { kind: "stock_count"; form: CountFields };

export const emptyOpening: OpeningFields = {
  mode: "stock",
  stock: [{ product: "", quantity: "", cost: "" }],
  tenders: noTenders,
  party: "",
  amount: "",
};
export const emptyExpense: ExpenseFields = {
  category: "rent",
  amount: "",
  payments: noTenders,
  note: "",
};
export const emptyCount: CountFields = {
  reason: "",
  lines: [{ product: "", counted: "", value: "" }],
};

function paisa(value: string, label: string): number {
  const parsed = fromPkr(value);
  if (parsed === null)
    throw new Error(`Enter ${label} in PKR with up to two decimal places.`);
  return parsed;
}

// Only the rows with something typed in them are sent. The API decides what an empty list means.
function payments(fields: TenderFields, label: string): Payment[] {
  return tenders
    .filter((tender) => fields[tender].trim() !== "")
    .map((tender) => ({
      tender,
      amount_paisa: paisa(fields[tender], `the ${tender} ${label}`),
    }));
}

const blank = (...values: string[]) => values.every((value) => value.trim() === "");

export function openingInput(form: OpeningFields): EntryInput {
  if (form.mode === "debt") {
    if (!form.party) throw new Error("Choose the customer or supplier.");
    return {
      kind: "opening",
      party_id: form.party,
      amount_paisa: paisa(form.amount, "the amount owed"),
    };
  }
  const stock = form.stock
    .filter((line) => !blank(line.product, line.quantity, line.cost))
    .map((line, i) => {
      if (!line.product) throw new Error(`Choose a product for stock line ${i + 1}.`);
      // A line with no cost goes to the card as an issue; it is not refused here.
      return {
        product_id: line.product,
        quantity: line.quantity.trim(),
        ...(line.cost.trim() !== "" && {
          cost_paisa: paisa(line.cost, `the cost for stock line ${i + 1}`),
        }),
      };
    });
  return { kind: "opening", stock, tenders: payments(form.tenders, "amount") };
}

export function expenseInput(form: ExpenseFields): EntryInput {
  const paid = payments(form.payments, "amount");
  return {
    kind: "expense",
    category: form.category,
    amount_paisa: paisa(form.amount, "the expense amount"),
    ...(paid.length && { payments: paid }),
    ...(form.note.trim() !== "" && { note: form.note.trim() }),
  };
}

export function countInput(form: CountFields): EntryInput {
  if (form.reason.trim() === "") throw new Error("Enter the reason for this count.");
  const lines = form.lines
    .filter((line) => !blank(line.product, line.counted, line.value))
    .map((line, i) => {
      if (!line.product) throw new Error(`Choose a product for count line ${i + 1}.`);
      if (line.counted.trim() === "")
        throw new Error(`Enter the counted quantity for count line ${i + 1}.`);
      return {
        product_id: line.product,
        counted_quantity: line.counted.trim(),
        ...(line.value.trim() !== "" && {
          value_paisa: paisa(line.value, `the value for count line ${i + 1}`),
        }),
      };
    });
  return { kind: "stock_count", reason: form.reason.trim(), lines };
}

export function entryInput(entry: EntryFields): EntryInput {
  return entry.kind === "opening"
    ? openingInput(entry.form)
    : entry.kind === "expense"
      ? expenseInput(entry.form)
      : countInput(entry.form);
}
