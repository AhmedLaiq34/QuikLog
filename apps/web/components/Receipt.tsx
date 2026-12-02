"use client";

import { useCallback, useEffect, useId, useRef, useState } from "react";
import { createPortal } from "react-dom";
import {
  ArrowRight,
  ExternalLink,
  X,
} from "lucide-react";
import {
  api,
  eventLabel,
  money,
  type Allocation,
  type EventKind,
  type PaymentKind,
} from "../lib/api";
import { errorMessage } from "../lib/errorMessage";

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
