"use client";
import { useState, useEffect, useRef, type FormEvent } from "react";
import {
  api,
  sendJson,
  ApiError,
  money,
  fromPkr,
  tenderLabel,
  tenders,
  toPkr,
  type Bundle,
  type Statement,
  type SettlementPreview,
  type Receipt,
  type Tender,
} from "../lib/api";
import { confirmRequest, ownReceipt } from "../lib/correction";
import { ReceiptButton } from "./Receipt";

type Props = {
  token: string;
  statement: Statement;
  onPosted: () => Promise<void>;
  onLocked: (locked: boolean) => void;
  // A payment that replaces a corrected one: approving it posts the reversal too, and it cannot be discarded.
  replacement?: { preview: SettlementPreview; bundle: Bundle; onDone: () => void };
};
type Pending = { preview: SettlementPreview; key: string; bundle?: Bundle };
function describe(error: unknown) {
  return error instanceof Error ? error.message : "The request failed.";
}
export default function PaymentReview({
  token,
  statement,
  onPosted,
  onLocked,
  replacement,
}: Props) {
  const checkpoint = "enterlogue.pending-payment." + statement.party_id;
  const [pending, setPending] = useState<Pending | null>(() => {
    if (replacement) return null; // a new correction, not a recovered approval
    try {
      const data = JSON.parse(sessionStorage.getItem(checkpoint) || "null");
      return data?.preview?.party_id === statement.party_id &&
        typeof data.key === "string"
        ? data
        : null;
    } catch {
      return null;
    }
  });
  const first = pending?.preview ?? replacement?.preview ?? null;
  const bundle = pending?.bundle ?? replacement?.bundle;
  const [preview, setPreview] = useState<SettlementPreview | null>(first);
  const [amount, setAmount] = useState(toPkr(first?.amount_paisa ?? null));
  const [invoice, setInvoice] = useState(first?.invoice_id ?? "");
  // A preview saved before tenders existed has none, and was cash.
  const [tender, setTender] = useState<Tender>(first?.tender ?? "cash");
  const [receipt, setReceipt] = useState<Receipt | null>(null);
  const [stale, setStale] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const lock = useRef(false);
  const customer = statement.role === "customer";
  const changed =
    preview &&
    (preview.amount_paisa !== fromPkr(amount) ||
      (preview.invoice_id || "") !== invoice ||
      (preview.tender ?? "cash") !== tender);
  const posted = tenderLabel(preview?.tender ?? "cash");
  const documents = statement.entries.filter(
    (e) =>
      e.outstanding_paisa !== null &&
      (e.outstanding_paisa > 0 || e.event_id === invoice),
  );
  useEffect(() => {
    onLocked((!!preview && !receipt) || busy);
  }, [preview, receipt, busy, onLocked]);
  function begin() {
    if (lock.current) return false;
    lock.current = true;
    setBusy(true);
    setError("");
    return true;
  }
  function end() {
    lock.current = false;
    setBusy(false);
  }
  async function review(e: FormEvent) {
    e.preventDefault();
    if (pending || receipt || !begin()) return;
    try {
      const parsed = fromPkr(amount);
      if (parsed === null || parsed <= 0)
        throw Error(
          `Enter a positive ${tender} amount in PKR with up to two decimal places.`,
        );
      const body = {
        party_id: statement.party_id,
        amount_paisa: parsed,
        invoice_id: invoice || null,
        tender,
      };
      const next = await api<SettlementPreview>(
        token,
        preview ? "/api/settlements/" + preview.id : "/api/settlements",
        preview
          ? sendJson("PUT", { ...body, version: preview.version })
          : sendJson("POST", body),
      );
      setPreview(next);
      setStale(false);
    } catch (cause) {
      setStale(true);
      setError(describe(cause));
    } finally {
      end();
    }
  }
  function reset() {
    if (replacement) return replacement.onDone();
    setPreview(null);
    setAmount("");
    setInvoice("");
    setTender("cash");
    setReceipt(null);
    setError("");
    setStale(false);
  }
  function clearPending() {
    setPending(null);
    try {
      sessionStorage.removeItem(checkpoint);
    } catch {
      // The current receipt or rejection remains available in memory.
    }
  }
  async function confirm() {
    if (!preview || changed || stale || preview.issues.length || !begin())
      return;
    const { path, body } = confirmRequest(preview, bundle);
    const retry: Pending = pending || { preview, key: body.key, bundle };
    let savedForReload = true;
    if (!receipt) {
      setPending(retry);
      try {
        sessionStorage.setItem(checkpoint, JSON.stringify(retry));
      } catch {
        savedForReload = false;
      }
    }
    try {
      const posted = ownReceipt(await api<Receipt>(token, path, sendJson("POST", body)), bundle);
      if (
        !posted?.event_id ||
        posted.draft_id !== preview.id ||
        posted.total_paisa !== preview.amount_paisa ||
        (receipt && posted.event_id !== receipt.event_id)
      )
        throw Error("Unexpected payment receipt.");
      setReceipt(posted);
      clearPending();
      try {
        await onPosted();
      } catch (cause) {
        setError(
          "Payment posted. Could not refresh balances. " + describe(cause),
        );
      }
    } catch (cause) {
      if (receipt) {
        setError(
          "This payment was already posted. Could not recheck its receipt. " +
            describe(cause),
        );
      } else if (
        cause instanceof ApiError &&
        [409, 422].includes(cause.status)
      ) {
        clearPending();
        setStale(true);
        setError(describe(cause));
      } else {
        setError(
          "Confirmation is unresolved. Retry the same payment to obtain its receipt. " +
            (savedForReload
              ? ""
              : "Keep this tab open. Browser storage is unavailable for reload recovery. ") +
            describe(cause),
        );
      }
    } finally {
      end();
    }
  }
  if (receipt)
    return (
      <section className="card stack" aria-label="Payment receipt">
        <h2 className="section-title">
          {posted} {customer ? "received" : "paid"}
        </h2>
        <p>
          {money(receipt.total_paisa)} {customer ? "from" : "to"}{" "}
          {statement.name}
        </p>
        <div>
          <ReceiptButton token={token} eventId={receipt.event_id} />
        </div>
        <div className="toolbar">
          <button disabled={busy} className="btn primary" onClick={reset}>
            New payment
          </button>
          <button disabled={busy} className="btn secondary" onClick={confirm}>
            Retry confirmation
          </button>
        </div>
        {error && (
          <p className="error" role="alert">
            {error}
          </p>
        )}
      </section>
    );
  return (
    <section className="card stack" aria-label="Cash payment">
      <h2 className="section-title">
        {customer ? "Receive a customer payment" : "Pay a supplier"}
      </h2>
      <form className="stack" onSubmit={review}>
        <div className="fields">
          <label className="field">
            {tenderLabel(tender)} amount (PKR)
            <input
              required
              inputMode="decimal"
              value={amount}
              disabled={busy || !!pending}
              onChange={(e) => setAmount(e.target.value)}
            />
          </label>
          <label className="field">
            {customer ? "Received into" : "Paid from"}
            <select
              value={tender}
              disabled={busy || !!pending}
              onChange={(e) => setTender(tenders.find((t) => t === e.target.value) ?? "cash")}
            >
              {tenders.map((t) => (
                <option key={t} value={t}>
                  {tenderLabel(t)}
                </option>
              ))}
            </select>
          </label>
          <label className="field">
            Apply payment to
            <select
              value={invoice}
              disabled={busy || !!pending}
              onChange={(e) => setInvoice(e.target.value)}
            >
              <option value="">Oldest open invoices first</option>
              {documents.map((entry) => (
                <option key={entry.event_id} value={entry.event_id}>
                  {entry.business_date} · {money(entry.outstanding_paisa)} ·{" "}
                  {entry.event_id}
                </option>
              ))}
            </select>
          </label>
        </div>
        {!pending && (
          <div className="toolbar">
            <button type="submit" className="btn primary" disabled={busy}>
              {preview ? "Refresh preview" : "Preview payment"}
            </button>
            {preview && !replacement && (
              <button
                type="button"
                className="btn secondary"
                onClick={reset}
                disabled={busy}
              >
                Discard preview
              </button>
            )}
          </div>
        )}
      </form>
      {pending && (
        <p className="notice" role="status">
          Confirmation is awaiting a receipt. You can safely retry this exact
          payment.
        </p>
      )}
      {error && (
        <p className="error" role="alert">
          {error}
        </p>
      )}
      {preview && (
        <>
          <h3>Payment preview · revision {preview.version}</h3>
          <dl className="receipt-totals">
            <div>
              <dt>Balance before</dt>
              <dd>{money(preview.balance_before_paisa)}</dd>
            </div>
            <div>
              <dt>
                {posted} {customer ? "received" : "paid"}
              </dt>
              <dd>{money(preview.amount_paisa)}</dd>
            </div>
            <div>
              <dt>Balance after</dt>
              <dd>{money(preview.balance_after_paisa)}</dd>
            </div>
          </dl>
          {preview.issues.map((issue) => (
            <p className="notice" key={issue}>
              {issue}
            </p>
          ))}
          {changed && (
            <p className="notice">
              Refresh the preview to review your changes.
            </p>
          )}
          <div className="table-wrap">
            <table aria-label="Proposed allocations">
              <thead>
                <tr>
                  <th>Invoice date</th>
                  <th>Original invoice</th>
                  <th>Amount applied</th>
                </tr>
              </thead>
              <tbody>
                {preview.allocations.map((a) => (
                  <tr key={a.invoice_id}>
                    <td>{a.business_date}</td>
                    <td>
                      <ReceiptButton token={token} eventId={a.invoice_id} />
                    </td>
                    <td>{money(a.amount_paisa)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <div>
            <button
              type="button"
              className="btn primary"
              disabled={busy || !!changed || stale || !!preview.issues.length}
              onClick={confirm}
            >
              {pending
                ? "Retry confirmation"
                : "Confirm payment · revision " + preview.version}
            </button>
          </div>
        </>
      )}
    </section>
  );
}
