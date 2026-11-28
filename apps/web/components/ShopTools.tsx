"use client";

import {
  useCallback,
  useEffect,
  useId,
  useRef,
  useState,
  type FormEvent,
} from "react";
import { createPortal } from "react-dom";
import {
  ArrowRight,
  BookOpen,
  Boxes,
  CheckCircle2,
  ListChecks,
  MessageCircleQuestion,
  Package,
  Plus,
  Users,
  ExternalLink,
  X,
} from "lucide-react";
import {
  api,
  eventLabel,
  fromPkr,
  money,
  sendJson,
  type Allocation,
  type AskResult,
  type Catalog,
  type EventKind,
  type PaymentKind,
  type Summary,
} from "../lib/api";

type CatalogueKind = "product" | "party";

function errorMessage(error: unknown) {
  return error instanceof Error
    ? error.message
    : "Something went wrong. Please try again.";
}

function CataloguePanel({
  kind,
  token,
  catalog,
  onChanged,
}: {
  kind: CatalogueKind;
  token: string;
  catalog: Catalog;
  onChanged: () => Promise<void>;
}) {
  const isProduct = kind === "product";
  const [busy, setBusy] = useState(false);
  const [success, setSuccess] = useState("");
  const [error, setError] = useState("");
  const count = isProduct ? catalog.products.length : catalog.parties.length;
  const label = isProduct ? "product" : "party";

  async function create(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (busy) return;
    const form = event.currentTarget;
    const fields = new FormData(form);
    const value = (name: string) => String(fields.get(name) ?? "").trim();
    const name = value("name");
    const aliases = value("aliases")
      .split(",")
      .map((alias) => alias.trim())
      .filter(Boolean);
    setSuccess("");
    setError("");
    if (!name || (isProduct && !value("unit"))) {
      setError(
        isProduct ? "Enter a product name and a unit." : "Enter a party name.",
      );
      return;
    }
    const price = isProduct ? fromPkr(value("price")) : null;
    if (isProduct && price === null) {
      setError(
        "Enter a nonnegative sale price in PKR with up to two decimal places.",
      );
      return;
    }
    setBusy(true);
    try {
      const body = isProduct
        ? { name, aliases, unit: value("unit"), sale_price_paisa: price }
        : { name, aliases, role: value("role") };
      await api(
        token,
        isProduct ? "/api/products" : "/api/parties",
        sendJson("POST", body),
      );
      form.reset();
      setSuccess(`Added ${name} to the catalogue.`);
      try {
        await onChanged();
      } catch (refreshError) {
        setError(
          `The catalogue could not refresh. ${errorMessage(refreshError)}`,
        );
      }
    } catch (createError) {
      setError(errorMessage(createError));
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="tool-grid">
      <section className="card">
        <div className="card-head">
          <div>
            <p className="eyebrow">Shop setup</p>
            <h2 className="section-title">Add a {label}</h2>
          </div>
          {isProduct ? (
            <Package size={22} aria-hidden="true" />
          ) : (
            <Users size={22} aria-hidden="true" />
          )}
        </div>
        <form className="stack" onSubmit={create}>
          <label className="field">
            {isProduct ? "Product name" : "Party name"}
            <input
              name="name"
              placeholder={
                isProduct ? "e.g. Full Cream Milk 1 L" : "e.g. Aslam"
              }
              required
              disabled={busy}
            />
          </label>
          {isProduct ? (
            <div className="fields">
              <label className="field">
                Base unit
                <input
                  name="unit"
                  placeholder="e.g. bottle"
                  required
                  disabled={busy}
                />
              </label>
              <label className="field">
                Sale price (PKR)
                <input
                  name="price"
                  type="number"
                  min="0"
                  step="0.01"
                  placeholder="0.00"
                  required
                  disabled={busy}
                />
              </label>
            </div>
          ) : (
            <label className="field">
              Party role
              <select name="role" disabled={busy}>
                <option value="customer">Customer</option>
                <option value="supplier">Supplier</option>
              </select>
            </label>
          )}
          <label className="field">
            Aliases (optional)
            <input
              name="aliases"
              placeholder={
                isProduct ? "e.g. milk, doodh" : "Other names used in the shop"
              }
              disabled={busy}
            />
            <small>Separate multiple names with commas.</small>
          </label>
          {error && (
            <p className="error" role="alert">
              {error}
            </p>
          )}
          {success && (
            <p className="notice" role="status">
              {success}
            </p>
          )}
          <div>
            <button className="btn primary" type="submit" disabled={busy}>
              <Plus size={16} aria-hidden="true" />
              {busy ? "Adding…" : `Add ${label}`}
            </button>
          </div>
        </form>
      </section>
      <section className="card">
        <div className="card-head">
          <h2 className="section-title">
            {isProduct ? "Product list" : "Party list"}
          </h2>
          <span className="badge">{count}</span>
        </div>
        {count === 0 ? (
          <p className="empty">
            {isProduct
              ? "Your products will appear here."
              : "Your customers and suppliers will appear here."}
          </p>
        ) : (
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th scope="col">Name</th>
                  {isProduct ? (
                    <>
                      <th scope="col">Unit</th>
                      <th scope="col">Sale price</th>
                    </>
                  ) : (
                    <th scope="col">Role</th>
                  )}
                  <th scope="col">Aliases</th>
                </tr>
              </thead>
              <tbody>
                {isProduct
                  ? catalog.products.map((product) => (
                      <tr key={product.id}>
                        <th scope="row">{product.name}</th>
                        <td>{product.unit}</td>
                        <td>{money(product.sale_price_paisa)}</td>
                        <td>{product.aliases.join(", ") || "—"}</td>
                      </tr>
                    ))
                  : catalog.parties.map((party) => (
                      <tr key={party.id}>
                        <th scope="row">{party.name}</th>
                        <td>
                          {party.role === "supplier" ? "Supplier" : "Customer"}
                        </td>
                        <td>{party.aliases.join(", ") || "—"}</td>
                      </tr>
                    ))}
              </tbody>
            </table>
          </div>
        )}
      </section>
    </div>
  );
}

export function Catalogue({
  kind,
  setKind,
  token,
  catalog,
  onChanged,
}: {
  kind: CatalogueKind;
  setKind: (kind: CatalogueKind) => void;
  token: string;
  catalog: Catalog;
  onChanged: () => Promise<void>;
}) {
  return (
    <div className="stack">
      <div
        className="toolbar catalog-tabs"
        role="group"
        aria-label="Catalogue section"
      >
        <button
          className={`btn ${kind === "product" ? "primary" : "secondary"}`}
          aria-pressed={kind === "product"}
          onClick={() => setKind("product")}
        >
          <Package size={16} aria-hidden="true" />
          Products
        </button>
        <button
          className={`btn ${kind === "party" ? "primary" : "secondary"}`}
          aria-pressed={kind === "party"}
          onClick={() => setKind("party")}
        >
          <Users size={16} aria-hidden="true" />
          Customers &amp; suppliers
        </button>
      </div>
      {(["product", "party"] as const).map((section) => (
        <div hidden={kind !== section} key={section}>
          <CataloguePanel
            kind={section}
            token={token}
            catalog={catalog}
            onChanged={onChanged}
          />
        </div>
      ))}
    </div>
  );
}

const metrics = [
  ["cash_paisa", "Cash on hand"],
  ["net_sales_paisa", "Net sales"],
  ["cogs_paisa", "Cost of goods sold"],
  ["inventory_paisa", "Inventory value"],
  ["receivable_paisa", "Customer receivables"],
  ["payable_paisa", "Supplier payables"],
] as const;

export function postedAmount(kind: EventKind, amount: number) {
  if (kind === "customer_receipt") return `Cash received · ${money(amount)}`;
  if (kind === "supplier_payment") return `Cash paid · ${money(amount)}`;
  return money(amount);
}

interface ReceiptFields {
  event_id: string;
  business_date: string;
  total_paisa: number;
  due_paisa: number;
  paid_paisa: number;
  discount_paisa: number;
  text: string;
  original_transcript: string | null;
  party_name: string | null;
}

interface PaymentReceipt extends ReceiptFields {
  kind: PaymentKind;
  allocations: Allocation[];
}

interface MerchandiseReceipt extends ReceiptFields {
  kind: "sale" | "purchase";
  lines: {
    name: string;
    quantity: string;
    unit: string;
    unit_price_paisa: number;
    discount_paisa: number;
    net_paisa: number;
  }[];
}

type PostedReceipt = MerchandiseReceipt | PaymentReceipt;

function isPayment(receipt: PostedReceipt): receipt is PaymentReceipt {
  return receipt.kind === "customer_receipt" || receipt.kind === "supplier_payment";
}

function PaymentDetails({
  receipt,
  openInvoice,
}: {
  receipt: PaymentReceipt;
  openInvoice: (id: string) => void;
}) {
  return (
    <>
      <dl className="receipt-totals">
        <div>
          <dt>{receipt.kind === "customer_receipt" ? "Cash received" : "Cash paid"}</dt>
          <dd>{money(receipt.paid_paisa)}</dd>
        </div>
      </dl>
      <section>
        <h3>Payment allocations</h3>
        <div className="table-wrap">
          <table aria-label="Payment allocations">
            <thead>
              <tr>
                <th scope="col">Invoice date</th>
                <th scope="col">Original invoice ID</th>
                <th scope="col">Amount applied</th>
              </tr>
            </thead>
            <tbody>
              {receipt.allocations.map((allocation) => (
                <tr key={allocation.invoice_id}>
                  <td>
                    <time dateTime={allocation.business_date}>
                      {allocation.business_date}
                    </time>
                  </td>
                  <td>
                    <button
                      type="button"
                      className="text-btn receipt-trigger"
                      aria-label={`View original invoice ${allocation.invoice_id}`}
                      onClick={() => openInvoice(allocation.invoice_id)}
                    >
                      <code className="mono">{allocation.invoice_id}</code>
                      <ArrowRight size={14} aria-hidden="true" />
                    </button>
                  </td>
                  <td>{money(allocation.amount_paisa)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>
    </>
  );
}

function MerchandiseDetails({ receipt }: { receipt: MerchandiseReceipt }) {
  return (
    <>
      <div>
        <h3>
          {receipt.original_transcript
            ? "Original transcript"
            : "Original entry"}
        </h3>
        <p className="receipt-transcript" dir="auto">
          {receipt.original_transcript || receipt.text}
        </p>
      </div>
      {receipt.original_transcript &&
        receipt.original_transcript !== receipt.text && (
          <div>
            <h3>Reviewed entry text</h3>
            <p className="receipt-transcript" dir="auto">
              {receipt.text}
            </p>
          </div>
        )}
      <div className="table-wrap">
        <table>
          <thead>
            <tr>
              <th scope="col">Product</th>
              <th scope="col">Quantity</th>
              <th scope="col">Unit price</th>
              <th scope="col">Discount</th>
              <th scope="col">Net amount</th>
            </tr>
          </thead>
          <tbody>
            {receipt.lines.map((line, index) => (
              <tr key={index}>
                <th scope="row">{line.name}</th>
                <td>
                  {line.quantity} {line.unit}
                </td>
                <td>{money(line.unit_price_paisa)}</td>
                <td>{money(line.discount_paisa)}</td>
                <td>{money(line.net_paisa)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <dl className="receipt-totals">
        <div>
          <dt>Discount</dt>
          <dd>{money(receipt.discount_paisa)}</dd>
        </div>
        <div>
          <dt>Entry total</dt>
          <dd>{money(receipt.total_paisa)}</dd>
        </div>
        <div>
          <dt>{receipt.kind === "sale" ? "Cash received" : "Cash paid"}</dt>
          <dd>{money(receipt.paid_paisa)}</dd>
        </div>
        <div>
          <dt>Amount due</dt>
          <dd>{money(receipt.due_paisa)}</dd>
        </div>
      </dl>
    </>
  );
}

function ReceiptContent({
  eventId,
  token,
  openInvoice,
}: {
  eventId: string;
  token: string;
  openInvoice: (id: string) => void;
}) {
  const [receipt, setReceipt] = useState<PostedReceipt | null>(null);
  const [error, setError] = useState("");
  const [attempt, setAttempt] = useState(0);
  const isCustomer =
    receipt?.kind === "sale" || receipt?.kind === "customer_receipt";

  useEffect(() => {
    const controller = new AbortController();
    api<PostedReceipt>(token, `/api/events/${encodeURIComponent(eventId)}`, {
      signal: controller.signal,
    })
      .then((data) => {
        if (!controller.signal.aborted) setReceipt(data);
      })
      .catch((cause) => {
        if (!controller.signal.aborted) setError(errorMessage(cause));
      });
    return () => controller.abort();
  }, [eventId, token, attempt]);

  return (
    <>
      <p>
        <code className="mono">{eventId}</code>
      </p>
      {error ? (
        <div className="stack">
          <p role="alert" className="error">
            {error}
          </p>
          <div>
            <button
              className="btn secondary"
              type="button"
              onClick={() => {
                setError("");
                setAttempt((value) => value + 1);
              }}
            >
              Retry receipt
            </button>
          </div>
        </div>
      ) : receipt ? (
        <div className="stack">
          <div className="toolbar">
            <span className="badge">
              {eventLabel(receipt.kind)}
            </span>
            <time dateTime={receipt.business_date}>
              {receipt.business_date}
            </time>
          </div>
          {receipt.party_name && (
            <p>
              {isCustomer ? "Customer" : "Supplier"} ·{" "}
              {receipt.party_name}
            </p>
          )}
          {isPayment(receipt) ? (
            <PaymentDetails receipt={receipt} openInvoice={openInvoice} />
          ) : (
            <MerchandiseDetails receipt={receipt} />
          )}
        </div>
      ) : (
        <p role="status">Loading receipt…</p>
      )}
    </>
  );
}

function ReceiptDialog({
  token,
  eventId,
  onClose,
}: {
  token: string;
  eventId: string;
  onClose: () => void;
}) {
  const titleId = useId();
  const title = useRef<HTMLHeadingElement>(null);
  const [activeId, setActiveId] = useState(eventId);
  const openDialog = useCallback((dialog: HTMLDialogElement | null) => {
    if (dialog && !dialog.open) dialog.showModal();
  }, []);

  function openReceipt(id: string) {
    setActiveId(id);
    title.current?.focus();
  }

  return createPortal(
    <dialog
      ref={openDialog}
      className="card receipt-dialog"
      aria-labelledby={titleId}
      onClose={onClose}
    >
      <div className="card-head">
        <h2 id={titleId} ref={title} tabIndex={-1} className="section-title">
          Posted receipt
        </h2>
        <form method="dialog">
          <button type="submit" className="btn quiet" aria-label="Close receipt">
            <X size={18} aria-hidden="true" />
          </button>
        </form>
      </div>
      {activeId !== eventId && (
        <button
          className="text-btn"
          type="button"
          onClick={() => openReceipt(eventId)}
        >
          Back to payment receipt
        </button>
      )}
      <ReceiptContent
        key={activeId}
        token={token}
        eventId={activeId}
        openInvoice={openReceipt}
      />
    </dialog>,
    document.body,
  );
}

export function ReceiptButton({
  token,
  eventId,
}: {
  token: string;
  eventId: string;
}) {
  const [open, setOpen] = useState(false);
  return (
    <>
      <button
        type="button"
        className="text-btn receipt-trigger"
        aria-haspopup="dialog"
        aria-label={`View receipt for event ${eventId}`}
        onClick={() => setOpen(true)}
      >
        <code className="mono">{eventId}</code>
        <ExternalLink size={14} aria-hidden="true" />
      </button>
      {open && (
        <ReceiptDialog
          key={`${token}/${eventId}`}
          eventId={eventId}
          token={token}
          onClose={() => setOpen(false)}
        />
      )}
    </>
  );
}

export function Balances({
  token,
  summary,
}: {
  token: string;
  summary: Summary;
}) {
  return (
    <div className="stack">
      <div className="metric-grid">
        {metrics.map(([key, label]) => (
          <article className="card metric-card" key={key}>
            <h3>{label}</h3>
            <strong>{money(summary[key])}</strong>
          </article>
        ))}
      </div>
      <section className="card">
        <div className="card-head">
          <h2 className="section-title">Stock on hand</h2>
          <Boxes size={22} aria-hidden="true" />
        </div>
        {summary.stock.length === 0 ? (
          <p className="empty">
            Stock quantities will appear here as products are recorded.
          </p>
        ) : (
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th scope="col">Product</th>
                  <th scope="col">Quantity</th>
                  <th scope="col">Base unit</th>
                </tr>
              </thead>
              <tbody>
                {summary.stock.map((item) => (
                  <tr key={item.product_id}>
                    <th scope="row">{item.name}</th>
                    <td>{item.quantity}</td>
                    <td>{item.unit}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>
      <section className="card">
        <div className="card-head">
          <h2 className="section-title">Recent posted entries</h2>
          <BookOpen size={22} aria-hidden="true" />
        </div>
        {summary.recent.length === 0 ? (
          <p className="empty">
            Posted entries will appear here with links to their receipts.
          </p>
        ) : (
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th scope="col">Business date</th>
                  <th scope="col">Entry</th>
                  <th scope="col">Total</th>
                  <th scope="col">Event ID</th>
                </tr>
              </thead>
              <tbody>
                {summary.recent.map((entry) => (
                  <tr key={entry.event_id}>
                    <td>
                      <time dateTime={entry.business_date}>
                        {entry.business_date}
                      </time>
                    </td>
                    <td>{eventLabel(entry.kind)}</td>
                    <td>{postedAmount(entry.kind, entry.total_paisa)}</td>
                    <td>
                      <ReceiptButton token={token} eventId={entry.event_id} />
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>
    </div>
  );
}

const examples = [
  "Aslam ka kitna udhaar baqi hai?",
  "Doodh ka stock kitna hai?",
  "How many bottles of milk were sold today?",
];
const statuses = {
  answered: "Answered",
  clarify: "Clarification needed",
  partial: "Partial answer",
  unsupported: "Unsupported question",
};

function periodLabel(start?: string | null, end?: string | null) {
  if (!end) return start ? `From ${start}` : "";
  // Reporting intervals end at the start of the following business date.
  const lastDay = new Date(`${end}T00:00:00Z`);
  lastDay.setUTCDate(lastDay.getUTCDate() - 1);
  const through = lastDay.toISOString().slice(0, 10);
  if (!start) return `Through ${through}`;
  return start === through ? `On ${start}` : `From ${start} through ${through}`;
}

export function Questions({ token }: { token: string }) {
  const [question, setQuestion] = useState("");
  const [reply, setReply] = useState("");
  const [result, setResult] = useState<{
    question: string;
    data: AskResult;
    clarification?: string;
  } | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  const pending = useRef(false);
  function editQuestion(words: string) {
    setQuestion(words);
    setReply("");
    setError("");
    setResult(null);
  }

  async function ask(
    submitted: string,
    followup?: { selection?: string; reply?: string; continuation?: string },
  ) {
    if (pending.current || !submitted) return;
    pending.current = true;
    setBusy(true);
    setError("");
    if (!followup) setResult(null);
    try {
      const data = await api<AskResult>(
        token,
        "/api/ask",
        sendJson("POST", { question: submitted, ...followup }),
      );
      const clarification = followup?.reply || result?.data.choices?.find(
        (choice) => choice.id === followup?.selection,
      )?.name;
      setReply("");
      setResult({ question: submitted, data, clarification });
    } catch (askError) {
      setError(errorMessage(askError));
    } finally {
      pending.current = false;
      setBusy(false);
    }
  }

  return (
    <div className="stack">
      <section className="card">
        <div className="card-head">
          <h2 className="section-title">Ask about your books</h2>
          <MessageCircleQuestion size={22} aria-hidden="true" />
        </div>
        <form className="stack" onSubmit={(event) => {
          event.preventDefault();
          void ask(question.trim());
        }}>
          <label className="field">
            Your question
            <textarea
              rows={3}
              dir="auto"
              value={question}
              disabled={busy}
              placeholder="Ask about stock, item sales or a customer’s balance…"
              onChange={(event) => editQuestion(event.target.value)}
              required
            />
          </label>
          <div
            className="question-examples"
            role="group"
            aria-label="Example questions"
          >
            {examples.map((example) => (
              <button
                className="btn quiet"
                type="button"
                key={example}
                disabled={busy}
                onClick={() => editQuestion(example)}
              >
                {example}
              </button>
            ))}
          </div>
          {error && (
            <p className="error" role="alert">
              {error}
            </p>
          )}
          <div>
            <button
              className="btn primary"
              type="submit"
              disabled={busy || !question.trim()}
            >
              {busy ? "Checking entries…" : "Ask question"}
              <ArrowRight size={16} aria-hidden="true" />
            </button>
          </div>
        </form>
      </section>
      {result && (
        <section className="card stack" aria-live="polite">
          <div className="card-head">
            <h2 className="section-title">{statuses[result.data.status]}</h2>
            {result.data.status === "answered" ? (
              <CheckCircle2 size={22} aria-hidden="true" />
            ) : (
              <ListChecks size={22} aria-hidden="true" />
            )}
          </div>
          <p className="eyebrow" dir="auto">{result.question}</p>
          {result.clarification && (
            <p dir="auto">Your clarification: {result.clarification}</p>
          )}
          <p dir="auto">{result.data.answer}</p>
          {result.data.status === "clarify" && !!result.data.choices?.length && (
            <div className="toolbar" role="group" aria-label="Clarification choices">
              {result.data.choices.map((choice) => (
                <button
                  className="btn secondary"
                  type="button"
                  key={choice.id}
                  disabled={busy}
                  onClick={() => void ask(result.question, {
                    selection: choice.id,
                    continuation: result.data.continuation,
                  })}
                >
                  {choice.name}
                </button>
              ))}
            </div>
          )}
          {result.data.status === "clarify" && result.data.continuation && result.data.followup_prompt && (
            <form className="stack" onSubmit={(event) => {
              event.preventDefault();
              const words = reply.trim();
              if (!words) return;
              const choice = result.data.choices?.find((item) => item.name === words);
              void ask(result.question, {
                ...(choice ? { selection: choice.id } : { reply: words }),
                continuation: result.data.continuation,
              });
            }}>
              <label className="field">
                {result.data.followup_prompt === result.data.answer
                  ? "Your clarification"
                  : result.data.followup_prompt}
                <input
                  value={reply}
                  dir="auto"
                  aria-label="Your clarification"
                  maxLength={240}
                  disabled={busy}
                  required
                  onChange={(event) => setReply(event.target.value)}
                />
              </label>
              <div>
                <button type="submit" className="btn secondary" disabled={busy || !reply.trim()}>
                  Send clarification
                </button>
              </div>
            </form>
          )}
          <div className="toolbar">
            {result.data.mode && (
              <span className="badge">
                {result.data.mode === "offline"
                  ? "Offline · deterministic"
                  : result.data.mode === "groq"
                    ? "Groq · interpreted question"
                    : "Model generation"}
              </span>
            )}
            {result.data.as_of && (
              <span className="badge">
                Shop date{" "}
                <time dateTime={result.data.as_of}>{result.data.as_of}</time>
              </span>
            )}
          </div>
          {(result.data.start || result.data.end) && (
            <p>{periodLabel(result.data.start, result.data.end)}</p>
          )}
          {result.data.evidence.length > 0 && (
            <div>
              <h3>Supporting event IDs</h3>
              {result.data.evidence_truncated && (
                <p className="notice">
                  The total includes all matching receipts. The list shows the
                  eight most recent.
                </p>
              )}
              <ul className="evidence-list">
                {result.data.evidence.map((item) => (
                  <li key={item}>
                    <ReceiptButton token={token} eventId={item} />
                  </li>
                ))}
              </ul>
            </div>
          )}
        </section>
      )}
    </div>
  );
}
