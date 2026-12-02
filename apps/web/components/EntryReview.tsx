"use client";
import { useEffect } from "react";
import { Check, CircleCheck, Plus, RotateCcw } from "lucide-react";
import {
  eventLabel,
  money,
  tenderLabel,
  type Bundle,
  type EntryPreview,
  type StockEffect,
} from "../lib/api";
import { useApproval } from "../lib/useApproval";
import { ReceiptButton, ReceiptView } from "./Receipt";

export type ReviewStatus = "open" | "locked" | "posted";

const signed = (paisa: number) => (paisa < 0 ? "−" : "+") + money(Math.abs(paisa));
const signedQuantity = (change: string) => (/^[-0]/.test(change) ? change : "+" + change);

// Shared with the sale and purchase card: what the entry will do to each product's stock.
export function StockChange({ stock }: { stock: StockEffect[] }) {
  if (!stock.length) return null;
  return (
    <section>
      <h3>Stock will change by</h3>
      <div className="table-wrap">
        <table aria-label="Stock will change by">
          <thead>
            <tr>
              <th scope="col">Product</th>
              <th scope="col">Before</th>
              <th scope="col">Change</th>
              <th scope="col">After</th>
            </tr>
          </thead>
          <tbody>
            {stock.map((item) => (
              <tr key={item.product_id}>
                <th scope="row">{item.name}</th>
                <td>
                  {item.before} {item.unit}
                </td>
                <td>
                  {signedQuantity(item.change)} {item.unit}
                </td>
                <td>
                  {item.after} {item.unit}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  );
}

// What the entry will do, before it is approved: the totals, the stock, each tender, the party and the later
// entries that stand in the way. A reversal's is shown on its own when its replacement is approved with it.
export function EntryEffectsView({ token, preview }: { token: string; preview: EntryPreview }) {
  const { effects } = preview;
  const returned = preview.kind === "sales_return" || preview.kind === "purchase_return";
  return (
    <>
      <dl className="receipt-totals">
        <div>
          <dt>Entry total</dt>
          <dd>{money(preview.total_paisa)}</dd>
        </div>
        {(returned || effects.credit_paisa > 0) && (
          <div>
            <dt>Applied to the original</dt>
            <dd>{money(effects.credit_paisa)}</dd>
          </div>
        )}
        {(returned || effects.refund_paisa > 0) && (
          <div>
            <dt>{preview.kind === "purchase_return" ? "Money received" : "Refund"}</dt>
            <dd>{money(effects.refund_paisa)}</dd>
          </div>
        )}
      </dl>
      <StockChange stock={effects.stock} />
      {effects.tenders.length > 0 && (
        <section>
          <h3>Money before and after</h3>
          <div className="table-wrap">
            <table aria-label="Money before and after">
              <thead>
                <tr>
                  <th scope="col">Account</th>
                  <th scope="col">Before</th>
                  <th scope="col">Change</th>
                  <th scope="col">After</th>
                </tr>
              </thead>
              <tbody>
                {effects.tenders.map((row) => (
                  <tr key={row.tender}>
                    <th scope="row">{tenderLabel(row.tender)}</th>
                    <td>{money(row.before)}</td>
                    <td>{signed(row.change)}</td>
                    <td>{money(row.after)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
      )}
      {effects.party && (
        <section>
          <h3>Balance with {effects.party.name}</h3>
          <dl className="receipt-totals" role="group" aria-label={`Balance with ${effects.party.name}`}>
            <div>
              <dt>Before</dt>
              <dd>{money(effects.party.before)}</dd>
            </div>
            <div>
              <dt>Change</dt>
              <dd>{signed(effects.party.change)}</dd>
            </div>
            <div>
              <dt>After</dt>
              <dd>{money(effects.party.after)}</dd>
            </div>
          </dl>
        </section>
      )}
      {effects.dependents.length > 0 && (
        <section>
          <h3>Later entries that depend on this one</h3>
          <ul>
            {effects.dependents.map((item) => (
              <li key={item.event_id}>
                {eventLabel(item.kind)} · {item.business_date} · <ReceiptButton token={token} eventId={item.event_id} />
              </li>
            ))}
          </ul>
        </section>
      )}
    </>
  );
}

export default function EntryReview({
  token,
  preview,
  saved,
  checkpoint,
  recovered,
  bundle,
  changed,
  onPosted,
  onStatus,
  onNew,
}: {
  token: string;
  preview: EntryPreview;
  saved: unknown;
  checkpoint: string;
  recovered: boolean;
  bundle?: Bundle; // the entry replaces another: approving it posts that entry's reversal too
  changed: boolean; // the form no longer matches this preview
  onPosted: () => Promise<void>;
  onStatus: (status: ReviewStatus) => void;
  onNew: () => void;
}) {
  const { receipt, unresolved, busy, error, approve } = useApproval({
    token,
    draft: preview,
    saved,
    checkpoint,
    recovered,
    bundle,
    onPosted,
  });
  const status: ReviewStatus = receipt ? "posted" : busy || unresolved ? "locked" : "open";
  useEffect(() => onStatus(status), [status, onStatus]);

  if (receipt)
    return (
      <section className="card stack" aria-label="Posted entry">
        <div className="card-head">
          <div>
            <p className="eyebrow">Posted entry</p>
            <h2 className="section-title">{eventLabel(preview.kind)} recorded</h2>
          </div>
          <CircleCheck size={25} aria-hidden />
        </div>
        <dl className="capture-totals">
          <div>
            <dt>Total</dt>
            <dd>{money(receipt.total_paisa)}</dd>
          </div>
        </dl>
        {receipt.reversal_event_id && (
          <p>
            Reversal of the entry it replaces: <ReceiptButton token={token} eventId={receipt.reversal_event_id} />
          </p>
        )}
        <section>
          <h3>Receipt</h3>
          <ReceiptView token={token} eventId={receipt.event_id} />
        </section>
        {error && (
          <p className="error" role="alert">
            {error}
          </p>
        )}
        <div className="toolbar">
          <button className="btn primary" disabled={busy} onClick={onNew}>
            <Plus size={16} aria-hidden /> New entry
          </button>
          <button className="btn secondary" disabled={busy} onClick={approve}>
            <RotateCcw size={15} aria-hidden />
            {busy ? "Checking…" : "Retry confirmation"}
          </button>
        </div>
      </section>
    );

  return (
    <section className="card stack" aria-label="Entry review">
      <div className="card-head">
        <div>
          <p className="eyebrow">Entry review</p>
          <h2 className="section-title">{eventLabel(preview.kind)}</h2>
        </div>
        <span className="badge">Revision {preview.version}</span>
      </div>
      {recovered && unresolved && (
        <p className="notice" role="status">
          An approval of this entry may not have finished. Check it before entering it again.
        </p>
      )}
      {preview.issues.length > 0 && (
        <div className="capture-issues notice">
          <strong>Resolve before approving</strong>
          {preview.issues.map((issue) => (
            <p key={issue}>{issue}</p>
          ))}
        </div>
      )}
      {changed && (
        <p className="notice" role="status">
          Refresh the preview to review your changes.
        </p>
      )}
      <EntryEffectsView token={token} preview={preview} />
      {error && (
        <p className="error" role="alert">
          {error}
        </p>
      )}
      <div className="toolbar">
        <button
          className="btn primary"
          disabled={busy || changed || preview.issues.length > 0 || preview.total_paisa === null}
          onClick={approve}
        >
          <Check size={16} aria-hidden />
          {busy
            ? "Posting…"
            : !unresolved
              ? `Approve revision ${preview.version}`
              : recovered && !error
                ? "Check this approval"
                : "Retry confirmation"}
        </button>
      </div>
    </section>
  );
}
