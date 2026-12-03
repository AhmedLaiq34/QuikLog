// What the owner typed on the "Other entries" forms, and the entry bodies it becomes.
// Amounts are read as whole paisa from PKR text; nothing is added up or worked out here.
import {
  fromPkr,
  tenders,
  toPkr,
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
  category: ExpenseCategory | ""; // nothing is preselected: the owner chooses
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

// A return is typed per line of the original: what comes back resalable and, for a sale, what is damaged.
// A supplier's credit is typed per line.
export interface ReturnFields {
  lines: { lineNo: number; quantity: string; damaged: string; credit: string }[];
  payments: TenderFields;
  reason: string; // shown for a supplier return, and required when a line has no credit
}

export const emptyOpening: OpeningFields = {
  mode: "stock",
  stock: [{ product: "", quantity: "", cost: "" }],
  tenders: noTenders,
  party: "",
  amount: "",
};
export const emptyExpense: ExpenseFields = {
  category: "",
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
  if (!form.category) throw new Error("Choose the expense category.");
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

export function emptyReturn(lineNos: number[]): ReturnFields {
  return {
    lines: lineNos.map((lineNo) => ({ lineNo, quantity: "", damaged: "", credit: "" })),
    payments: noTenders,
    reason: "",
  };
}

export function returnInput(
  kind: "sales_return" | "purchase_return",
  originalEventId: string,
  form: ReturnFields,
): EntryInput {
  const paid = payments(form.payments, kind === "sales_return" ? "refund" : "amount received");
  const given = form.lines.filter((line) => !blank(line.quantity, line.damaged, line.credit));
  if (kind === "sales_return")
    return {
      kind,
      original_event_id: originalEventId,
      lines: given.flatMap((line) => [
        ...(line.quantity.trim() !== ""
          ? [{ original_line_no: line.lineNo, quantity: line.quantity.trim(), condition: "resalable" as const }]
          : []),
        ...(line.damaged.trim() !== ""
          ? [{ original_line_no: line.lineNo, quantity: line.damaged.trim(), condition: "damaged" as const }]
          : []),
      ]),
      ...(paid.length && { payments: paid }),
    };
  return {
    kind,
    original_event_id: originalEventId,
    lines: given.map((line) => {
      if (line.quantity.trim() === "")
        throw new Error(`Enter the quantity returned from line ${line.lineNo}.`);
      return {
        original_line_no: line.lineNo,
        quantity: line.quantity.trim(),
        credit_paisa: paisa(line.credit, `the supplier's credit for line ${line.lineNo}`),
      };
    }),
    ...(paid.length && { payments: paid }),
    ...(form.reason.trim() !== "" && { reason: form.reason.trim() }),
  };
}

// The form fields of a draft's stored input, to open a replacement in its usual card.
// Anything the forms do not show (a reason or reference date on an opening, say) is not carried over.
function tenderFields(list: Payment[] | undefined): TenderFields {
  const fields = { ...noTenders };
  for (const payment of list ?? []) fields[payment.tender] = toPkr(payment.amount_paisa);
  return fields;
}

export function entryFields(input: EntryInput): EntryFields | null {
  if (input.kind === "opening")
    return {
      kind: "opening",
      form: {
        mode: input.party_id ? "debt" : "stock",
        stock: input.stock?.length
          ? input.stock.map((line) => ({
              product: line.product_id,
              quantity: line.quantity,
              cost: toPkr(line.cost_paisa ?? null),
            }))
          : emptyOpening.stock,
        tenders: tenderFields(input.tenders),
        party: input.party_id ?? "",
        amount: toPkr(input.amount_paisa ?? null),
      },
    };
  if (input.kind === "expense")
    return {
      kind: "expense",
      form: {
        category: input.category,
        amount: toPkr(input.amount_paisa),
        payments: tenderFields(input.payments),
        note: input.note ?? "",
      },
    };
  if (input.kind === "stock_count")
    return {
      kind: "stock_count",
      form: {
        reason: input.reason,
        lines: input.lines.map((line) => ({
          product: line.product_id,
          counted: line.counted_quantity,
          value: toPkr(line.value_paisa ?? null),
        })),
      },
    };
  return null;
}

// Two lines of one original line with the same condition cannot be shown in one row: the last one is shown.
export function returnFields(input: EntryInput, lineNos: number[]): ReturnFields | null {
  if (input.kind !== "sales_return" && input.kind !== "purchase_return") return null;
  const form = emptyReturn(lineNos);
  for (const line of input.lines) {
    const row = form.lines.find((item) => item.lineNo === line.original_line_no);
    if (!row) continue;
    if ("condition" in line) row[line.condition === "damaged" ? "damaged" : "quantity"] = line.quantity;
    else {
      row.quantity = line.quantity;
      row.credit = toPkr(line.credit_paisa);
    }
  }
  form.payments = tenderFields(input.payments);
  if (input.kind === "purchase_return") form.reason = input.reason ?? "";
  return form;
}
