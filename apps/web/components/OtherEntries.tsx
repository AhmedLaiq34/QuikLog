"use client";

import { useState, type FormEvent } from "react";
import { ClipboardList, Eye, Plus, Trash2 } from "lucide-react";
import {
  api,
  ApiError,
  categoryLabel,
  expenseCategories,
  money,
  sendJson,
  tenderLabel,
  tenders,
  toPkr,
  type Bundle,
  type Catalog,
  type EntryInput,
  type EntryKind,
  type EntryPreview,
  type Tender,
} from "../lib/api";
import {
  emptyCount,
  emptyExpense,
  emptyOpening,
  entryFields,
  entryInput,
  type CountFields,
  type EntryFields,
  type ExpenseFields,
  type OpeningFields,
  type TenderFields,
} from "../lib/entries";
import { clearCheckpoint, readCheckpoint } from "../lib/useApproval";
import EntryReview, { type ReviewStatus } from "./EntryReview";

type Kind = Extract<EntryKind, "opening" | "expense" | "stock_count">;
const kinds: { id: Kind; name: string }[] = [
  { id: "opening", name: "Opening balances" },
  { id: "expense", name: "Expense" },
  { id: "stock_count", name: "Stock count" },
];

// Saved before an approval is sent, as the sale and purchase card does: a reply lost in transit is not a lost entry.
const checkpoint = "enterlogue.pending-other-entry";
type Saved = { preview: EntryPreview; entry: EntryFields; bundle?: Bundle };

function readSaved(catalog: Catalog): Saved | null {
  const found = readCheckpoint<Saved>(checkpoint)?.saved;
  if (!found?.preview?.id || !found.entry) return null;
  // Product and party IDs are unique to a shop, so another shop's pending entry is never shown here.
  const { entry } = found;
  const products =
    entry.kind === "opening"
      ? entry.form.stock.map((line) => line.product)
      : entry.kind === "stock_count"
        ? entry.form.lines.map((line) => line.product)
        : [];
  const parties = entry.kind === "opening" ? [entry.form.party] : [];
  return products.every((id) => !id || catalog.products.some((p) => p.id === id)) &&
    parties.every((id) => !id || catalog.parties.some((p) => p.id === id))
    ? found
    : null;
}

function errorText(cause: unknown) {
  return cause instanceof Error ? cause.message : "The request failed. Try again.";
}

export function TenderRows({
  labels,
  fields,
  onChange,
}: {
  labels: Record<Tender, string>;
  fields: TenderFields;
  onChange: (fields: TenderFields) => void;
}) {
  return (
    <div className="fields">
      {tenders.map((tender) => (
        <label className="field" key={tender}>
          {labels[tender]} (PKR)
          <input
            inputMode="decimal"
            value={fields[tender]}
            onChange={(e) => onChange({ ...fields, [tender]: e.target.value })}
          />
        </label>
      ))}
    </div>
  );
}

function ProductSelect({
  label,
  catalog,
  value,
  onChange,
}: {
  label: string;
  catalog: Catalog;
  value: string;
  onChange: (id: string) => void;
}) {
  return (
    <label className="field">
      {label}
      <select aria-label={label} value={value} onChange={(e) => onChange(e.target.value)}>
        <option value="">Choose a product</option>
        {catalog.products.map((p) => (
          <option key={p.id} value={p.id}>
            {p.name} ({p.unit})
          </option>
        ))}
      </select>
    </label>
  );
}

function OpeningForm({
  catalog,
  form,
  onChange,
}: {
  catalog: Catalog;
  form: OpeningFields;
  onChange: (form: OpeningFields) => void;
}) {
  const setLine = (index: number, patch: Partial<OpeningFields["stock"][number]>) =>
    onChange({
      ...form,
      stock: form.stock.map((line, i) => (i === index ? { ...line, ...patch } : line)),
    });
  return (
    <>
      <label className="field">
        What the shop opens with
        <select
          value={form.mode}
          onChange={(e) => onChange({ ...form, mode: e.target.value === "debt" ? "debt" : "stock" })}
        >
          <option value="stock">Stock and money</option>
          <option value="debt">A customer's or supplier's debt</option>
        </select>
      </label>
      {form.mode === "debt" ? (
        <div className="fields">
          <label className="field">
            Account with the debt
            <select value={form.party} onChange={(e) => onChange({ ...form, party: e.target.value })}>
              <option value="">Choose an account</option>
              {catalog.parties.map((p) => (
                <option key={p.id} value={p.id}>
                  {p.name} ({p.role})
                </option>
              ))}
            </select>
          </label>
          <label className="field">
            Amount owed (PKR)
            <input
              inputMode="decimal"
              value={form.amount}
              onChange={(e) => onChange({ ...form, amount: e.target.value })}
            />
          </label>
        </div>
      ) : (
        <>
          {form.stock.map((line, i) => {
            const unit = catalog.products.find((p) => p.id === line.product)?.unit;
            return (
              <fieldset className="capture-line" key={i}>
                <legend>Stock line {i + 1}</legend>
                <ProductSelect label="Stock product" catalog={catalog} value={line.product} onChange={(product) => setLine(i, { product })} />
                <div className="fields">
                  <label className="field">
                    Stock quantity{unit && ` (${unit})`}
                    <input
                      inputMode="decimal"
                      value={line.quantity}
                      onChange={(e) => setLine(i, { quantity: e.target.value })}
                    />
                  </label>
                  <label className="field">
                    Total cost (PKR)
                    <input
                      inputMode="decimal"
                      value={line.cost}
                      onChange={(e) => setLine(i, { cost: e.target.value })}
                    />
                  </label>
                </div>
                <div className="toolbar">
                  <button
                    type="button"
                    className="btn quiet"
                    aria-label={`Remove stock line ${i + 1}`}
                    onClick={() => onChange({ ...form, stock: form.stock.filter((_, index) => index !== i) })}
                  >
                    <Trash2 size={15} aria-hidden /> Remove
                  </button>
                </div>
              </fieldset>
            );
          })}
          <div className="toolbar">
            <button
              type="button"
              className="btn secondary"
              disabled={form.stock.length >= 100}
              onClick={() => onChange({ ...form, stock: [...form.stock, { product: "", quantity: "", cost: "" }] })}
            >
              <Plus size={15} aria-hidden /> Add stock line
            </button>
          </div>
          <TenderRows
            labels={{ cash: "Opening cash", bank: "Opening bank", wallet: "Opening wallet" }}
            fields={form.tenders}
            onChange={(next) => onChange({ ...form, tenders: next })}
          />
        </>
      )}
    </>
  );
}

function ExpenseForm({ form, onChange }: { form: ExpenseFields; onChange: (form: ExpenseFields) => void }) {
  return (
    <>
      <div className="fields">
        <label className="field">
          Category
          <select
            value={form.category}
            onChange={(e) =>
              onChange({ ...form, category: expenseCategories.find((c) => c === e.target.value) ?? "" })
            }
          >
            <option value="">Choose a category</option>
            {expenseCategories.map((category) => (
              <option key={category} value={category}>
                {categoryLabel(category)}
              </option>
            ))}
          </select>
        </label>
        <label className="field">
          Expense amount (PKR)
          <input
            inputMode="decimal"
            value={form.amount}
            onChange={(e) => onChange({ ...form, amount: e.target.value })}
          />
        </label>
      </div>
      <label className="field">
        Note{form.category === "other" ? " (required for other)" : " (optional)"}
        <input dir="auto" value={form.note} onChange={(e) => onChange({ ...form, note: e.target.value })} />
      </label>
      <TenderRows
        labels={{ cash: "Paid in cash", bank: "Paid from bank", wallet: "Paid from wallet" }}
        fields={form.payments}
        onChange={(payments) => onChange({ ...form, payments })}
      />
    </>
  );
}

function CountForm({
  catalog,
  form,
  offers,
  onChange,
}: {
  catalog: Catalog;
  form: CountFields;
  offers: Record<string, number>; // product ID to the average value the review offered
  onChange: (form: CountFields) => void;
}) {
  const setLine = (index: number, patch: Partial<CountFields["lines"][number]>) =>
    onChange({ ...form, lines: form.lines.map((line, i) => (i === index ? { ...line, ...patch } : line)) });
  return (
    <>
      <label className="field">
        Reason for the count
        <input dir="auto" value={form.reason} onChange={(e) => onChange({ ...form, reason: e.target.value })} />
      </label>
      {form.lines.map((line, i) => {
        const unit = catalog.products.find((p) => p.id === line.product)?.unit;
        const offer = offers[line.product];
        return (
          <fieldset className="capture-line" key={i}>
            <legend>Count line {i + 1}</legend>
            <ProductSelect label="Counted product" catalog={catalog} value={line.product} onChange={(product) => setLine(i, { product })} />
            <div className="fields">
              <label className="field">
                Counted quantity{unit && ` (${unit})`}
                <input
                  inputMode="decimal"
                  value={line.counted}
                  onChange={(e) => setLine(i, { counted: e.target.value })}
                />
              </label>
              <div>
                <label className="field">
                  Value of the surplus (PKR)
                  <input
                    inputMode="decimal"
                    value={line.value}
                    onChange={(e) => setLine(i, { value: e.target.value })}
                  />
                </label>
                {offer !== undefined && (
                  <small>
                    <button
                      type="button"
                      className="btn quiet"
                      aria-pressed={line.value === toPkr(offer)}
                      onClick={() => setLine(i, { value: toPkr(offer) })}
                    >
                      Use average value {money(offer)}
                    </button>
                  </small>
                )}
              </div>
            </div>
            <div className="toolbar">
              <button
                type="button"
                className="btn quiet"
                aria-label={`Remove count line ${i + 1}`}
                onClick={() => onChange({ ...form, lines: form.lines.filter((_, index) => index !== i) })}
              >
                <Trash2 size={15} aria-hidden /> Remove
              </button>
            </div>
          </fieldset>
        );
      })}
      <div className="toolbar">
        <button
          type="button"
          className="btn secondary"
          disabled={form.lines.length >= 100}
          onClick={() => onChange({ ...form, lines: [...form.lines, { product: "", counted: "", value: "" }] })}
        >
          <Plus size={15} aria-hidden /> Add count line
        </button>
      </div>
    </>
  );
}

export default function OtherEntries({
  token,
  catalog,
  onPosted,
  replacement,
}: {
  token: string;
  catalog: Catalog;
  onPosted: () => void;
  // An entry that replaces a corrected one: approving it posts the reversal too, and it cannot be discarded.
  replacement?: { preview: EntryPreview; bundle: Bundle; onDone: () => void };
}) {
  const [restored] = useState<Saved | null>(() => {
    if (!replacement) return readSaved(catalog);
    const entry = entryFields(replacement.preview.input as unknown as EntryInput);
    return entry && { preview: replacement.preview, entry, bundle: replacement.bundle };
  });
  const [kind, setKind] = useState<Kind>(restored ? (restored.entry.kind as Kind) : "opening");
  const [opening, setOpening] = useState<OpeningFields>(
    restored?.entry.kind === "opening" ? restored.entry.form : emptyOpening,
  );
  const [expense, setExpense] = useState<ExpenseFields>(
    restored?.entry.kind === "expense" ? restored.entry.form : emptyExpense,
  );
  const [count, setCount] = useState<CountFields>(
    restored?.entry.kind === "stock_count" ? restored.entry.form : emptyCount,
  );
  const [preview, setPreview] = useState<EntryPreview | null>(restored?.preview ?? null);
  const [previewed, setPreviewed] = useState<EntryFields | null>(restored?.entry ?? null);
  const [status, setStatus] = useState<ReviewStatus>("open");
  const [recovered, setRecovered] = useState(!!restored && !replacement);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  // The shop's role does not allow drafting. Nothing tells the page this until the service refuses.
  const [denied, setDenied] = useState(false);

  const entry: EntryFields =
    kind === "opening"
      ? { kind, form: opening }
      : kind === "expense"
        ? { kind, form: expense }
        : { kind, form: count };
  const changed = !!previewed && JSON.stringify(previewed) !== JSON.stringify(entry);
  const locked = busy || denied || status !== "open";
  const offers: Record<string, number> = {};
  if (preview?.kind === "stock_count")
    for (const line of preview.effects.stock)
      if (typeof line.average_value_paisa === "number") offers[line.product_id] = line.average_value_paisa;

  async function review(e: FormEvent) {
    e.preventDefault();
    if (locked) return;
    setBusy(true);
    setError("");
    try {
      const input = entryInput(entry);
      const next = await api<EntryPreview>(
        token,
        preview ? `/api/entries/${preview.id}` : "/api/entries",
        preview
          ? sendJson("PUT", { version: preview.version, entry: input })
          : sendJson("POST", input),
      );
      setPreview(next);
      setPreviewed(entry);
      setRecovered(false);
    } catch (cause) {
      if (cause instanceof ApiError && cause.status === 403) setDenied(true);
      setError(errorText(cause));
    } finally {
      setBusy(false);
    }
  }

  function discard() {
    setPreview(null);
    setPreviewed(null);
    setRecovered(false);
    setStatus("open");
    setError("");
  }

  function newEntry() {
    if (replacement) return replacement.onDone();
    clearCheckpoint(checkpoint);
    discard();
    setOpening(emptyOpening);
    setExpense(emptyExpense);
    setCount(emptyCount);
  }

  const heading = kinds.find((k) => k.id === kind)!.name;
  return (
    <div className="stack">
      {status !== "posted" && (
        <section className="card stack" aria-label="Other entry form">
          <div className="card-head">
            <div>
              <p className="eyebrow">Other entries</p>
              <h2 className="section-title">{heading}</h2>
            </div>
            <ClipboardList size={23} aria-hidden />
          </div>
          <form className="stack" onSubmit={review}>
            <fieldset className="stack" disabled={locked} style={{ border: 0, padding: 0, margin: 0 }}>
              <label className="field">
                Entry type
                <select
                  value={kind}
                  disabled={!!preview}
                  onChange={(e) => setKind(kinds.find((k) => k.id === e.target.value)?.id ?? "opening")}
                >
                  {kinds.map((k) => (
                    <option key={k.id} value={k.id}>
                      {k.name}
                    </option>
                  ))}
                </select>
              </label>
              {kind === "opening" && <OpeningForm catalog={catalog} form={opening} onChange={setOpening} />}
              {kind === "expense" && <ExpenseForm form={expense} onChange={setExpense} />}
              {kind === "stock_count" && (
                <CountForm catalog={catalog} form={count} offers={offers} onChange={setCount} />
              )}
            </fieldset>
            {denied && (
              <p className="notice" role="status">
                Your shop role does not allow entering these. You can still read the books.
              </p>
            )}
            {error && (
              <p className="error" role="alert">
                {error}
              </p>
            )}
            <div className="toolbar">
              <button type="submit" className="btn primary" disabled={locked}>
                <Eye size={16} aria-hidden />
                {busy ? "Checking…" : preview ? "Refresh preview" : "Preview entry"}
              </button>
              {preview && !replacement && (
                <button type="button" className="btn secondary" disabled={locked} onClick={discard}>
                  Discard preview
                </button>
              )}
            </div>
          </form>
        </section>
      )}
      {preview && (
        <EntryReview
          key={`${preview.id}:${preview.version}`}
          token={token}
          preview={preview}
          saved={{ preview, entry: previewed, bundle: restored?.bundle }}
          checkpoint={checkpoint}
          recovered={recovered}
          bundle={restored?.bundle}
          changed={changed}
          onPosted={async () => onPosted()}
          onStatus={setStatus}
          onNew={newEntry}
        />
      )}
    </div>
  );
}
