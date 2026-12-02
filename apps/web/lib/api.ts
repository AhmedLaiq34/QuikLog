export interface Product {
  id: string;
  name: string;
  unit: string;
  base_unit?: string;
  sale_price_paisa: number;
  aliases: string[];
}
export interface Party {
  id: string;
  name: string;
  role: "customer" | "supplier";
  aliases: string[];
}
export interface Catalog {
  products: Product[];
  parties: Party[];
}
// An amount said in words: the number reader's suggestion, confirmed by the owner, never posted.
export interface Spoken {
  words: string;
  paisa: number | null;
  other_paisa?: number; // the review's value, only when it differs
  reason?: string;
}
// The same for a quantity said in words, as decimal strings.
export interface SpokenQuantity {
  words: string;
  value: string | null;
  other?: string;
  reason?: string;
}
export interface Line {
  quoted_unit?: string;
  price_source?: "catalogue";
  spoken_price?: Spoken;
  spoken_quantity?: SpokenQuantity;
  choices?: string[]; // product IDs offered when the model could not choose
  role_note?: string;
  product_id: string | null;
  quantity: string | null;
  unit_price_paisa: number | null;
}
export type Tender = "cash" | "bank" | "wallet";
export const tenders: readonly Tender[] = ["cash", "bank", "wallet"];
const tenderLabels: Record<Tender, string> = { cash: "Cash", bank: "Bank", wallet: "Wallet" };
export function tenderLabel(tender: Tender): string {
  return tenderLabels[tender];
}
export interface Payment {
  tender: Tender;
  amount_paisa: number;
}
export interface Payload {
  kind: "sale" | "purchase" | null;
  lines: Line[];
  party_id: string | null;
  party_choices?: string[];
  paid_paisa: number | null;
  discount_paisa: number | null;
  issues: string[];
  paid_source?: "total";
  payments?: Payment[]; // how the paid amount was paid; absent means all cash
  spoken_paid?: Spoken;
  spoken_discount?: Spoken;
}
export interface StockEffect {
  product_id: string;
  name: string;
  unit: string;
  before: string;
  change: string;
  after: string;
  average_value_paisa?: number | null; // a count's surplus line: offered, never filled in
}
export interface Draft {
  id: string;
  version: number;
  text: string;
  payload: Payload;
  total_paisa: number | null;
  due_paisa: number | null;
  issues: string[];
  status: string;
  effects?: { stock: StockEffect[] };
}
export interface Receipt {
  event_id: string;
  draft_id: string;
  total_paisa: number;
  due_paisa: number;
}
export type PaymentKind = "customer_receipt" | "supplier_payment";
export type EntryKind =
  | "opening"
  | "expense"
  | "sales_return"
  | "purchase_return"
  | "stock_count";
export type EventKind =
  | "sale"
  | "purchase"
  | PaymentKind
  | EntryKind
  | "reversal";
const eventLabels: Record<EventKind, string> = {
  sale: "Sale",
  purchase: "Purchase",
  customer_receipt: "Customer receipt",
  supplier_payment: "Supplier payment",
  opening: "Opening balances",
  expense: "Expense",
  sales_return: "Sales return",
  purchase_return: "Supplier return",
  stock_count: "Stock count",
  reversal: "Reversal",
};
export function eventLabel(kind: EventKind): string {
  return eventLabels[kind];
}
export interface Statement {
  party_id: string;
  name: string;
  role: Party["role"];
  balance_paisa: number;
  entries: {
    event_id: string;
    kind: EventKind;
    business_date: string;
    delta_paisa: number;
    balance_paisa: number;
    outstanding_paisa: number | null;
  }[];
}
export const expenseCategories = [
  "rent",
  "utilities",
  "wages",
  "transport",
  "cleaning",
  "packaging",
  "repairs",
  "fees",
  "other",
] as const;
export type ExpenseCategory = (typeof expenseCategories)[number];
export function categoryLabel(category: ExpenseCategory): string {
  return category.charAt(0).toUpperCase() + category.slice(1);
}
// The bodies of POST /api/entries, as the API defines them.
export type EntryInput =
  | {
      kind: "opening";
      stock?: { product_id: string; quantity: string; cost_paisa?: number }[];
      tenders?: Payment[];
      party_id?: string;
      amount_paisa?: number;
    }
  | {
      kind: "expense";
      category: ExpenseCategory;
      amount_paisa: number;
      payments?: Payment[];
      note?: string;
    }
  | {
      kind: "stock_count";
      reason: string;
      lines: { product_id: string; counted_quantity: string; value_paisa?: number }[];
    };
export interface EntryEffects {
  stock: StockEffect[];
  tenders: { tender: Tender; before: number; change: number; after: number }[];
  party: { id: string; name: string; before: number; change: number; after: number } | null;
  credit_paisa: number;
  refund_paisa: number;
  dependents: { event_id: string; kind: EventKind; business_date: string }[];
}
export interface EntryPreview {
  id: string;
  version: number;
  kind: EntryKind | "reversal";
  status: "draft";
  input: Record<string, unknown>;
  issues: string[];
  total_paisa: number | null;
  effects: EntryEffects;
}
export interface Allocation {
  invoice_id: string;
  business_date: string;
  amount_paisa: number;
}
export interface SettlementPreview {
  id: string;
  version: number;
  kind: PaymentKind;
  party_id: string;
  amount_paisa: number;
  tender?: Tender; // absent in a preview saved before tenders existed: cash
  invoice_id: string | null;
  balance_before_paisa: number;
  balance_after_paisa: number;
  allocations: Allocation[];
  issues: string[];
  status: string;
}
export interface Summary {
  cash_paisa: number;
  bank_paisa: number;
  wallet_paisa: number;
  net_sales_paisa: number;
  cogs_paisa: number;
  inventory_paisa: number;
  receivable_paisa: number;
  payable_paisa: number;
  stock: { product_id: string; name: string; quantity: string; unit: string }[];
  recent: {
    event_id: string;
    kind: EventKind;
    total_paisa: number;
    business_date: string;
  }[];
}
export interface AskResult {
  status: "answered" | "clarify" | "partial" | "unsupported";
  answer: string;
  evidence: string[];
  evidence_truncated?: boolean;
  mode?: "groq";
  continuation?: string;
  followup_prompt?: string;
  choices?: { id: string; name: string }[];
  arm?: string;
  as_of?: string;
  start?: string | null;
  end?: string | null;
}

export function sendJson(method: string, body: unknown): RequestInit {
  return {
    method,
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  };
}

export class ApiError extends Error {
  readonly status: number;

  constructor(status: number, message: string) {
    super(message);
    this.name = "ApiError";
    this.status = status;
  }
}

export async function api<T>(
  token: string,
  path: string,
  options: RequestInit = {},
): Promise<T> {
  const headers = new Headers(options.headers);
  headers.set("Authorization", `Bearer ${token}`);
  headers.set("Accept", "application/json");
  const response = await fetch(path, {
    ...options,
    headers,
    cache: "no-store",
  });
  let data;
  try {
    data = await response.json();
  } catch {
    throw new ApiError(
      response.status,
      `Shop service unavailable (HTTP ${response.status}). Check the API connection and try again.`,
    );
  }
  if (!response.ok) {
    const detail = data.detail ?? data.message;
    const message = Array.isArray(detail)
      ? detail.map((item) => item.msg).join(". ")
      : detail;
    throw new ApiError(
      response.status,
      typeof message === "string"
        ? message
        : `The request failed (HTTP ${response.status}).`,
    );
  }
  return data as T;
}

const currency = new Intl.NumberFormat("en-PK", {
  minimumFractionDigits: 2,
  maximumFractionDigits: 2,
});
export function money(paisa: number | null): string {
  return paisa === null ? "—" : `PKR ${currency.format(paisa / 100)}`;
}
export function fromPkr(value: string): number | null {
  const match = /^(\d+)(?:\.(\d{0,2}))?$/.exec(value.trim());
  if (!match) return null;
  const paisa = Number(match[1] + (match[2] ?? "").padEnd(2, "0"));
  return Number.isSafeInteger(paisa) ? paisa : null;
}
export function toPkr(paisa: number | null): string {
  return paisa === null ? "" : (paisa / 100).toFixed(2);
}
