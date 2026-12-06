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
  replacement?: Receipt; // a correction's reversal receipt carries the replacement's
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
  next: number | null; // pass as `before` for the entries before these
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
    }
  | {
      kind: "sales_return";
      original_event_id: string;
      lines: { original_line_no: number; quantity: string; condition: "resalable" | "damaged" }[];
      payments?: Payment[];
    }
  | {
      kind: "purchase_return";
      original_event_id: string;
      lines: { original_line_no: number; quantity: string; credit_paisa: number }[];
      payments?: Payment[];
      reason?: string;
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
// The reply of POST /api/events/{id}/correction. The replacement is shown by the card of its own kind:
// a merchandise draft, a settlement preview or an entry preview.
export interface CorrectionPreview {
  reversal: EntryPreview;
  replacement: Draft | SettlementPreview | EntryPreview | null;
}
// Which draft's approval posts the correction: the reversal, with the replacement named in the request.
export interface Bundle {
  reversalId: string;
  reversalVersion: number;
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
export interface JournalRow {
  account: string;
  delta_paisa: number;
  party_id: string | null;
  category: string | null;
}
export interface Returnable {
  line_no: number;
  name: string;
  unit: string;
  quantity: string;
  remaining: string;
}
// GET /api/events/{id}.
export interface ReceiptRecord {
  event_id: string;
  kind: EventKind;
  business_date: string;
  total_paisa: number;
  due_paisa: number;
  paid_paisa: number;
  discount_paisa: number;
  text: string;
  original_transcript: string | null;
  party_name: string | null;
  reason: string | null;
  reference_date: string | null;
  category: ExpenseCategory | null;
  original_event_id: string | null;
  replaces_event_id: string | null;
  reversed_by: string | null;
  replaced_by: string | null;
  payments: Payment[];
  journal: JournalRow[];
  lines: {
    name: string;
    quantity: string;
    unit: string;
    unit_price_paisa: number;
    discount_paisa: number;
    net_paisa: number;
  }[];
  allocations?: Allocation[];
  returnable: Returnable[];
}
// The query of GET /api/events that lists the events behind a figure.
export type EventFilter = Record<string, string>;
export interface EventRow {
  event_id: string;
  kind: EventKind;
  business_date: string;
  total_paisa: number;
  party_name: string | null;
  text: string;
  delta_paisa: number | null; // what the event did to the filter's account, when it has one
}
export interface EventPage {
  events: EventRow[];
  next: number | null; // pass as `before` for the events after these
}
export interface ProfitLine {
  paisa: number;
  filter: EventFilter | null;
  categories?: { category: ExpenseCategory; paisa: number; filter: EventFilter }[];
}
export const profitLines = [
  ["gross_sales", "Gross sales"],
  ["sales_returns", "Sales returns"],
  ["net_sales", "Net sales"],
  ["cogs", "Cost of goods sold"],
  ["gross_profit", "Gross profit"],
  ["expenses", "Expenses"],
  ["shrinkage", "Shrinkage"],
  ["damage", "Damage"],
  ["purchase_return_variance", "Supplier return variance"],
  ["count_gains", "Count gains"],
  ["operating_profit", "Operating profit"],
] as const;
export interface Profit {
  start: string | null;
  end: string | null;
  lines: Record<(typeof profitLines)[number][0], ProfitLine>;
  note: string;
}
export interface TenderBook {
  tender: Tender;
  opening_paisa: number;
  closing_paisa: number;
  entries: {
    event_id: string;
    kind: EventKind;
    business_date: string;
    delta_paisa: number;
    balance_paisa: number;
  }[];
  next: number | null; // pass as `before` for the entries before these
}
export interface StockReport {
  products: {
    product_id: string;
    name: string;
    unit: string;
    quantity: string;
    value_paisa: number;
    average_cost_paisa: number | null;
  }[];
  total_paisa: number;
}
export interface TrialBalance {
  through: string | null;
  accounts: { account: string; balance_paisa: number }[];
  total_paisa: number;
}
const accountLabels: Record<string, string> = {
  cash: "Cash",
  bank: "Bank",
  wallet: "Wallet",
  inventory: "Inventory",
  receivable: "Customer receivables",
  payable: "Supplier payables",
  opening_equity: "Opening equity",
  sales: "Sales",
  sales_returns: "Sales returns",
  cogs: "Cost of goods sold",
  operating_expense: "Operating expense",
  shrinkage: "Shrinkage",
  count_gain: "Count gains",
  damage: "Damage",
  purchase_return_variance: "Supplier return variance",
};
export function accountLabel(account: string): string {
  return accountLabels[account] ?? account;
}
// One figure as Ask's cards show it (Phase 4 plan, section 2.4); the measure endpoint returns the same shape.
export interface FigureCard {
  label: string;
  kind: "figure" | "unchecked" | "date" | "record";
  description: string;
  value: string; // written by code, ready to show
  raw: number | string;
  unit: string | null;
  start: string | null;
  end: string | null;
  record: { id: string; name: string; kind: string } | null;
  alternatives: { id: string; name: string; kind: string }[];
  entries: Record<string, string | null> | null;
  unchecked: boolean;
  search: { purpose: string; sql: string } | null;
  marker: string | null;
}
export interface Measure {
  figures: FigureCard[];
  as_of: string;
}
// The card's entries filter without its empty fields, as the events list takes it.
export function entriesFilter(entries: FigureCard["entries"]): EventFilter | null {
  if (!entries) return null;
  const filter: EventFilter = {};
  for (const [key, value] of Object.entries(entries)) if (value !== null && value !== "") filter[key] = value;
  return filter;
}
// The new Ask's answer (Phase 4 plan, section 2.4): code writes every figure; the reply is the model's words.
export type AskStatus = "answered" | "answered_unverified" | "clarify" | "refused";
export type RefuseReason = "change_request" | "future" | "another_shop" | "cannot_know" | "unsupported";
export interface AskOption {
  label: string;
  name: string;
  kind: string;
}
export type AskFigure = FigureCard;
export interface AskAnswer {
  status: AskStatus;
  reply: string | null;
  reply_error: string | null;
  marker: string | null;
  figures: AskFigure[];
  options: AskOption[];
  passages: { id: string; title: string }[];
  refuse_reason: RefuseReason | null;
  continuation: string;
  as_of: string;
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
