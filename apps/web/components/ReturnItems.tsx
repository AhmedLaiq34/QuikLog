"use client";

import { useEffect, useState, type FormEvent } from "react";
import { Eye, Undo2 } from "lucide-react";
import {
  api,
  ApiError,
  eventLabel,
  fromPkr,
  sendJson,
  type Bundle,
  type EntryInput,
  type EntryPreview,
  type ReceiptRecord,
} from "../lib/api";
import { errorMessage } from "../lib/errorMessage";
import {
  emptyReturn,
  returnFields,
  returnInput,
  type ReturnFields,
} from "../lib/entries";
import { clearCheckpoint, readCheckpoint } from "../lib/useApproval";
import EntryReview, { type ReviewStatus } from "./EntryReview";
import { TenderRows } from "./OtherEntries";

// Saved before an approval is sent, as the other entries are: a reply lost in transit is not a lost return.
export const returnCheckpoint = "enterlogue.pending-return";
type Saved = { eventId: string; preview: EntryPreview; form: ReturnFields; bundle?: Bundle };

export function readPendingReturn(): Saved | null {
  const found = readCheckpoint<Saved>(returnCheckpoint)?.saved;
  return found?.eventId && found.preview?.id && found.form ? found : null;
}

export default function ReturnItems({
  token,
  eventId,
  onPosted,
  onDone,
  replacement,
}: {
  token: string;
  eventId: string; // the sale or purchase the items come back against
  onPosted: () => void;
  onDone: () => void;
  // A return that replaces a corrected one: approving it posts the reversal too, and it cannot be discarded.
  replacement?: { preview: EntryPreview; bundle: Bundle };
}) {
  const [original, setOriginal] = useState<ReceiptRecord | null>(null);
  const [loadError, setLoadError] = useState("");
  const [attempt, setAttempt] = useState(0);
  const [restored] = useState<Saved | null>(() => {
    if (replacement) return null;
    const found = readPendingReturn();
    return found?.eventId === eventId ? found : null;
  });
  const [form, setForm] = useState<ReturnFields | null>(restored?.form ?? null);
  const [preview, setPreview] = useState<EntryPreview | null>(restored?.preview ?? replacement?.preview ?? null);
  const [previewed, setPreviewed] = useState<ReturnFields | null>(restored?.form ?? null);
  const [status, setStatus] = useState<ReviewStatus>("open");
  const [recovered, setRecovered] = useState(!!restored);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  // The shop's role does not allow drafting. Nothing tells the page this until the service refuses.
  const [denied, setDenied] = useState(false);
  const bundle = restored?.bundle ?? replacement?.bundle;

  useEffect(() => {
    const controller = new AbortController();
    api<ReceiptRecord>(token, `/api/events/${encodeURIComponent(eventId)}`, { signal: controller.signal })
      .then((data) => {
        if (controller.signal.aborted) return;
        setOriginal(data);
        const lineNos = data.returnable.map((line) => line.line_no);
        setForm(
          (current) =>
            current ??
            (replacement && returnFields(replacement.preview.input as unknown as EntryInput, lineNos)) ??
            emptyReturn(lineNos),
        );
      })
      .catch((cause) => {
        if (!controller.signal.aborted) setLoadError(errorMessage(cause));
      });
    return () => controller.abort();
  }, [token, eventId, attempt, replacement?.preview.id]); // eslint-disable-line react-hooks/exhaustive-deps

  if (loadError)
    return (
      <section className="card stack" aria-label="Return items">
        <p className="error" role="alert">
          {loadError}
        </p>
        <div className="toolbar">
          <button
            type="button"
            className="btn secondary"
            onClick={() => {
              setLoadError("");
              setAttempt((value) => value + 1);
            }}
          >
            Retry
          </button>
          <button
            type="button"
            className="btn quiet"
            onClick={() => {
              clearCheckpoint(returnCheckpoint);
              onDone();
            }}
          >
            Close
          </button>
        </div>
      </section>
    );
  if (!original || !form) return <p role="status">Loading the entry to return against…</p>;

  const kind = original.kind === "purchase" ? "purchase_return" : "sales_return";
  const sale = kind === "sales_return";
  const changed = !!previewed && JSON.stringify(previewed) !== JSON.stringify(form);
  const locked = busy || denied || status !== "open";
  const noCredit = !sale && form.lines.some((line) => line.quantity.trim() !== "" && fromPkr(line.credit) === 0);

  async function review(e: FormEvent) {
    e.preventDefault();
    if (locked || !form) return;
    setBusy(true);
    setError("");
    try {
      const input = returnInput(kind, eventId, form);
      const next = await api<EntryPreview>(
        token,
        preview ? `/api/entries/${preview.id}` : "/api/entries",
        preview ? sendJson("PUT", { version: preview.version, entry: input }) : sendJson("POST", input),
      );
      setPreview(next);
      setPreviewed(form);
      setRecovered(false);
    } catch (cause) {
      if (cause instanceof ApiError && cause.status === 403) setDenied(true);
      setError(errorMessage(cause));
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

  function leave() {
    clearCheckpoint(returnCheckpoint);
    onDone();
  }

  const setLine = (lineNo: number, patch: Partial<ReturnFields["lines"][number]>) =>
    setForm({ ...form, lines: form.lines.map((line) => (line.lineNo === lineNo ? { ...line, ...patch } : line)) });

  return (
    <div className="stack">
      {status !== "posted" && (
        <section className="card stack" aria-label="Return items">
          <div className="card-head">
            <div>
              <p className="eyebrow">{sale ? "Sales return" : "Supplier return"}</p>
              <h2 className="section-title">Return items</h2>
            </div>
            <Undo2 size={23} aria-hidden />
          </div>
          <p>
            {eventLabel(original.kind)} · {original.business_date}
            {original.party_name && ` · ${original.party_name}`} · <code className="mono">{eventId}</code>
          </p>
          <form className="stack" onSubmit={review}>
            <fieldset className="stack" disabled={locked} style={{ border: 0, padding: 0, margin: 0 }}>
              {original.returnable.map((line) => {
                const row = form.lines.find((item) => item.lineNo === line.line_no);
                if (!row) return null;
                return (
                  <fieldset className="capture-line" key={line.line_no}>
                    <legend>
                      Original line {line.line_no}: {line.name}
                    </legend>
                    <small>
                      Bought or sold {line.quantity} {line.unit}; {line.remaining} {line.unit} can still be returned.
                    </small>
                    <div className="fields">
                      <label className="field">
                        {sale ? "Resalable quantity returned" : "Quantity returned"} from line {line.line_no}
                        <input
                          inputMode="decimal"
                          value={row.quantity}
                          onChange={(e) => setLine(line.line_no, { quantity: e.target.value })}
                        />
                      </label>
                      {sale ? (
                        <label className="field">
                          Damaged quantity returned from line {line.line_no}
                          <input
                            inputMode="decimal"
                            value={row.damaged}
                            onChange={(e) => setLine(line.line_no, { damaged: e.target.value })}
                          />
                        </label>
                      ) : (
                        <label className="field">
                          Supplier credit for line {line.line_no} (PKR)
                          <input
                            inputMode="decimal"
                            value={row.credit}
                            onChange={(e) => setLine(line.line_no, { credit: e.target.value })}
                          />
                        </label>
                      )}
                    </div>
                  </fieldset>
                );
              })}
              <TenderRows
                labels={
                  sale
                    ? { cash: "Refund in cash", bank: "Refund in bank", wallet: "Refund in wallet" }
                    : { cash: "Credit received in cash", bank: "Credit received in bank", wallet: "Credit received in wallet" }
                }
                fields={form.payments}
                onChange={(payments) => setForm({ ...form, payments })}
              />
              {!sale && (
                <label className="field">
                  Reason (required when a line has no credit)
                  <input
                    dir="auto"
                    maxLength={500}
                    value={form.reason}
                    onChange={(e) => setForm({ ...form, reason: e.target.value })}
                  />
                </label>
              )}
              {noCredit && (
                <p className="notice" role="status">
                  A line with no supplier credit is booked as a loss: the goods leave stock and nothing is owed back.
                </p>
              )}
            </fieldset>
            <p>
              {sale
                ? "The value returned reduces what the customer still owes on the sale first. Only the rest is refunded, and the refund rows must add up to it. The preview shows both."
                : "The credit reduces what is still owed on the bill first. Only the rest is received, and the rows must add up to it. The preview shows both."}
            </p>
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
                {busy ? "Checking…" : preview ? "Refresh preview" : "Preview return"}
              </button>
              {preview && !replacement && (
                <button type="button" className="btn secondary" disabled={locked} onClick={discard}>
                  Discard preview
                </button>
              )}
              <button type="button" className="btn quiet" disabled={locked} onClick={leave}>
                Close
              </button>
            </div>
          </form>
        </section>
      )}
      {preview && (
        <EntryReview
          key={`${preview.id}:${preview.version}`}
          token={token}
          preview={preview}
          saved={{ eventId, preview, form: previewed, bundle }}
          checkpoint={returnCheckpoint}
          recovered={recovered}
          bundle={bundle}
          changed={changed}
          onPosted={async () => onPosted()}
          onStatus={setStatus}
          onNew={leave}
        />
      )}
    </div>
  );
}
