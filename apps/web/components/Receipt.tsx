"use client";

import { createContext, useCallback, useContext, useEffect, useId, useRef, useState } from "react";
import { createPortal } from "react-dom";
import {
  ArrowRight,
  ExternalLink,
  X,
} from "lucide-react";
import {
  accountLabel,
  api,
  categoryLabel,
  eventLabel,
  money,
  tenderLabel,
  type EventKind,
  type ExpenseCategory,
  type ReceiptRecord,
} from "../lib/api";
import { errorMessage } from "../lib/errorMessage";

export function postedAmount(kind: EventKind, amount: number) {
  if (kind === "customer_receipt") return `Cash received · ${money(amount)}`;
  if (kind === "supplier_payment") return `Cash paid · ${money(amount)}`;
  return money(amount);
}

// What the page does when someone asks to return items from, or correct, a posted entry.
export type Task = { type: "return" | "correction"; eventId: string };
export const ReceiptActions = createContext<((task: Task) => void) | null>(null);

// The verb for each tender row of a receipt. A reversal and a count are shown by their journal alone,
// because the receipt's payments carry no direction.
const paymentVerbs: Partial<Record<EventKind, string>> = {
  sale: "received",
  customer_receipt: "received",
  purchase: "paid",
  supplier_payment: "paid",
  expense: "paid",
  sales_return: "refunded",
  purchase_return: "received",
  opening: "opening balance",
};

const customerKinds: EventKind[] = ["sale", "customer_receipt", "sales_return"];
const supplierKinds: EventKind[] = ["purchase", "supplier_payment", "purchase_return"];
function partyLabel(kind: EventKind) {
  return customerKinds.includes(kind) ? "Customer" : supplierKinds.includes(kind) ? "Supplier" : "Account";
}

const signed = (paisa: number) => (paisa < 0 ? "−" : "+") + money(Math.abs(paisa));

function EventLink({
  token,
  id,
  open,
}: {
  token: string;
  id: string;
  open?: (id: string) => void;
}) {
  return open ? (
    <button
      type="button"
      className="text-btn receipt-trigger"
      aria-label={`View receipt ${id}`}
      onClick={() => open(id)}
    >
      <code className="mono">{id}</code>
      <ArrowRight size={14} aria-hidden="true" />
    </button>
  ) : (
    <ReceiptButton token={token} eventId={id} />
  );
}

function Allocations({
  receipt,
  open,
  token,
}: {
  receipt: ReceiptRecord;
  open?: (id: string) => void;
  token: string;
}) {
  const settlement = receipt.kind === "customer_receipt" || receipt.kind === "supplier_payment";
  return (
    <section>
      <h3>{settlement ? "Payment allocations" : "Applied to"}</h3>
      <div className="table-wrap">
        <table aria-label={settlement ? "Payment allocations" : "Applied to"}>
          <thead>
            <tr>
              <th scope="col">Invoice date</th>
              <th scope="col">Original invoice ID</th>
              <th scope="col">Amount applied</th>
            </tr>
          </thead>
          <tbody>
            {(receipt.allocations ?? []).map((allocation) => (
              <tr key={allocation.invoice_id}>
                <td>
                  <time dateTime={allocation.business_date}>{allocation.business_date}</time>
                </td>
                <td>
                  {open ? (
                    <button
                      type="button"
                      className="text-btn receipt-trigger"
                      aria-label={`View original invoice ${allocation.invoice_id}`}
                      onClick={() => open(allocation.invoice_id)}
                    >
                      <code className="mono">{allocation.invoice_id}</code>
                      <ArrowRight size={14} aria-hidden="true" />
                    </button>
                  ) : (
                    <ReceiptButton token={token} eventId={allocation.invoice_id} />
                  )}
                </td>
                <td>{allocation.amount_paisa < 0 ? signed(allocation.amount_paisa) : money(allocation.amount_paisa)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  );
}

function Details({
  receipt,
  token,
  open,
  onStart,
}: {
  receipt: ReceiptRecord;
  token: string;
  open?: (id: string) => void;
  onStart: ((task: Task) => void) | null;
}) {
  const merchandise = receipt.kind === "sale" || receipt.kind === "purchase";
  const links: [string, string | null][] = [
    [receipt.kind === "reversal" ? "Reverses entry" : "Returned against", receipt.original_event_id],
    ["Replaces entry", receipt.replaces_event_id],
    ["Reversed by", receipt.reversed_by],
    ["Replaced by", receipt.replaced_by],
  ];
  const verb = paymentVerbs[receipt.kind];
  return (
    <>
      {merchandise && (
        <>
          <div>
            <h3>{receipt.original_transcript ? "Original transcript" : "Original entry"}</h3>
            <p className="receipt-transcript" dir="auto">
              {receipt.original_transcript || receipt.text}
            </p>
          </div>
          {receipt.original_transcript && receipt.original_transcript !== receipt.text && (
            <div>
              <h3>Reviewed entry text</h3>
              <p className="receipt-transcript" dir="auto">
                {receipt.text}
              </p>
            </div>
          )}
        </>
      )}
      {receipt.reason && (
        <div>
          <h3>Reason</h3>
          <p className="receipt-transcript" dir="auto">
            {receipt.reason}
          </p>
        </div>
      )}
      {receipt.lines.length > 0 && (
        <div className="table-wrap">
          <table aria-label="Entry lines">
            <thead>
              <tr>
                <th scope="col">Product</th>
                <th scope="col">{receipt.kind === "stock_count" ? "Quantity difference" : "Quantity"}</th>
                {receipt.kind !== "stock_count" && (
                  <>
                    <th scope="col">Unit price</th>
                    <th scope="col">Discount</th>
                    <th scope="col">Net amount</th>
                  </>
                )}
              </tr>
            </thead>
            <tbody>
              {receipt.lines.map((line, index) => (
                <tr key={index}>
                  <th scope="row">{line.name}</th>
                  <td>
                    {line.quantity} {line.unit}
                  </td>
                  {receipt.kind !== "stock_count" && (
                    <>
                      <td>{money(line.unit_price_paisa)}</td>
                      <td>{money(line.discount_paisa)}</td>
                      <td>{money(line.net_paisa)}</td>
                    </>
                  )}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      <dl className="receipt-totals">
        {merchandise && (
          <div>
            <dt>Discount</dt>
            <dd>{money(receipt.discount_paisa)}</dd>
          </div>
        )}
        <div>
          <dt>Entry total</dt>
          <dd>{money(receipt.total_paisa)}</dd>
        </div>
        {verb &&
          receipt.payments.map((payment) => (
            <div key={payment.tender}>
              <dt>
                {tenderLabel(payment.tender)} {verb}
              </dt>
              <dd>{money(payment.amount_paisa)}</dd>
            </div>
          ))}
        {merchandise && (
          <div>
            <dt>Amount due</dt>
            <dd>{money(receipt.due_paisa)}</dd>
          </div>
        )}
        {receipt.category && (
          <div>
            <dt>Category</dt>
            <dd>{categoryLabel(receipt.category)}</dd>
          </div>
        )}
        {receipt.reference_date && (
          <div>
            <dt>Reference date</dt>
            <dd>
              <time dateTime={receipt.reference_date}>{receipt.reference_date}</time>
            </dd>
          </div>
        )}
      </dl>
      {receipt.allocations && receipt.allocations.length > 0 && (
        <Allocations receipt={receipt} open={open} token={token} />
      )}
      {links.some(([, id]) => id) && (
        <section>
          <h3>Linked entries</h3>
          <dl className="receipt-totals">
            {links.map(
              ([label, id]) =>
                id && (
                  <div key={label}>
                    <dt>{label}</dt>
                    <dd>
                      <EventLink token={token} id={id} open={open} />
                    </dd>
                  </div>
                ),
            )}
          </dl>
        </section>
      )}
      <details>
        <summary>Journal</summary>
        <div className="table-wrap">
          <table aria-label="Journal">
            <thead>
              <tr>
                <th scope="col">Account</th>
                <th scope="col">Change (debit positive)</th>
              </tr>
            </thead>
            <tbody>
              {receipt.journal.map((row, index) => (
                <tr key={index}>
                  <th scope="row">
                    {accountLabel(row.account)}
                    {row.category && ` · ${categoryLabel(row.category as ExpenseCategory)}`}
                  </th>
                  <td>{signed(row.delta_paisa)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </details>
      {onStart && (
        <div className="toolbar">
          {merchandise &&
            !receipt.reversed_by &&
            receipt.returnable.some((line) => line.remaining !== "0") && (
              <button
                type="button"
                className="btn secondary"
                onClick={() => onStart({ type: "return", eventId: receipt.event_id })}
              >
                Return items
              </button>
            )}
          {receipt.kind !== "reversal" && !receipt.reversed_by && (
            <button
              type="button"
              className="btn secondary"
              onClick={() => onStart({ type: "correction", eventId: receipt.event_id })}
            >
              Correct this entry
            </button>
          )}
        </div>
      )}
    </>
  );
}

// A posted entry of any kind, read from the API. Linked entries open through `open` (inside the dialog) or
// in a dialog of their own. The actions are offered to everyone: only the service knows what the role may do,
// and it refuses with 403 when the person starts one.
export function ReceiptView({
  eventId,
  token,
  open,
  actions = false,
  onStart,
}: {
  eventId: string;
  token: string;
  open?: (id: string) => void;
  actions?: boolean;
  onStart?: () => void;
}) {
  const [receipt, setReceipt] = useState<ReceiptRecord | null>(null);
  const [error, setError] = useState("");
  const [attempt, setAttempt] = useState(0);
  const start = useContext(ReceiptActions);

  useEffect(() => {
    const controller = new AbortController();
    api<ReceiptRecord>(token, `/api/events/${encodeURIComponent(eventId)}`, {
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
            <span className="badge">{eventLabel(receipt.kind)}</span>
            <time dateTime={receipt.business_date}>{receipt.business_date}</time>
          </div>
          {receipt.party_name && (
            <p>
              {partyLabel(receipt.kind)} · {receipt.party_name}
            </p>
          )}
          <Details
            receipt={receipt}
            token={token}
            open={open}
            onStart={
              actions && start
                ? (task) => {
                    start(task);
                    onStart?.();
                  }
                : null
            }
          />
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
          Back to the first receipt
        </button>
      )}
      <ReceiptView
        key={activeId}
        token={token}
        eventId={activeId}
        open={openReceipt}
        actions
        onStart={onClose}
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
