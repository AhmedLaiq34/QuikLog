"use client";

import { useEffect, useState, type FormEvent } from "react";
import { Eye, Undo2 } from "lucide-react";
import {
  api,
  ApiError,
  sendJson,
  type Bundle,
  type Catalog,
  type CorrectionPreview,
  type Draft,
  type EntryPreview,
  type SettlementPreview,
  type Statement,
} from "../lib/api";
import { errorMessage } from "../lib/errorMessage";
import { clearCheckpoint, readCheckpoint } from "../lib/useApproval";
import { Review } from "./Capture";
import EntryReview, { EntryEffectsView } from "./EntryReview";
import OtherEntries from "./OtherEntries";
import PaymentReview from "./PaymentReview";
import { ReceiptButton } from "./Receipt";
import ReturnItems from "./ReturnItems";

// Saved before a reversal alone is approved. A reversal approved with its replacement is saved by the card
// of the replacement, with the reversal it goes with.
export const correctionCheckpoint = "enterlogue.pending-correction";
type Saved = { eventId: string; preview: EntryPreview };

export function readPendingCorrection(): Saved | null {
  const found = readCheckpoint<Saved>(correctionCheckpoint)?.saved;
  return found?.eventId && found.preview?.id ? found : null;
}

function isDraft(item: NonNullable<CorrectionPreview["replacement"]>): item is Draft {
  return "payload" in item;
}

function Payment({
  token,
  preview,
  bundle,
  onPosted,
  onDone,
}: {
  token: string;
  preview: SettlementPreview;
  bundle: Bundle;
  onPosted: () => Promise<void>;
  onDone: () => void;
}) {
  const [statement, setStatement] = useState<Statement | null>(null);
  const [error, setError] = useState("");
  useEffect(() => {
    const controller = new AbortController();
    api<Statement>(token, `/api/parties/${encodeURIComponent(preview.party_id)}/statement`, {
      signal: controller.signal,
    })
      .then((data) => {
        if (!controller.signal.aborted) setStatement(data);
      })
      .catch((cause) => {
        if (!controller.signal.aborted) setError(errorMessage(cause));
      });
    return () => controller.abort();
  }, [token, preview.party_id]);
  if (error)
    return (
      <p className="error" role="alert">
        {error}
      </p>
    );
  if (!statement) return <p role="status">Loading the replacement payment…</p>;
  return (
    <PaymentReview
      token={token}
      statement={statement}
      onPosted={onPosted}
      onLocked={() => {}}
      replacement={{ preview, bundle, onDone }}
    />
  );
}

export default function Correction({
  token,
  catalog,
  eventId,
  onPosted,
  onDone,
}: {
  token: string;
  catalog: Catalog;
  eventId: string; // the entry to correct
  onPosted: () => void;
  onDone: () => void;
}) {
  const [restored] = useState<Saved | null>(() => {
    const found = readPendingCorrection();
    return found?.eventId === eventId ? found : null;
  });
  const [reason, setReason] = useState("");
  const [replace, setReplace] = useState(false);
  const [created, setCreated] = useState<CorrectionPreview | null>(
    restored && { reversal: restored.preview, replacement: null },
  );
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  // The shop's role does not allow drafting. Nothing tells the page this until the service refuses.
  const [denied, setDenied] = useState(false);

  async function start(e: FormEvent) {
    e.preventDefault();
    if (busy || denied || created) return;
    if (reason.trim() === "") {
      setError("Give the reason for the correction.");
      return;
    }
    setBusy(true);
    setError("");
    try {
      setCreated(
        await api<CorrectionPreview>(
          token,
          `/api/events/${encodeURIComponent(eventId)}/correction`,
          sendJson("POST", { reason: reason.trim(), replace }),
        ),
      );
    } catch (cause) {
      if (cause instanceof ApiError && cause.status === 403) setDenied(true);
      setError(errorMessage(cause));
    } finally {
      setBusy(false);
    }
  }

  function done() {
    clearCheckpoint(correctionCheckpoint);
    onDone();
  }

  const reversal = created?.reversal;
  const replacement = created?.replacement ?? null;
  const bundle: Bundle | undefined = reversal && { reversalId: reversal.id, reversalVersion: reversal.version };
  const refresh = async () => onPosted();

  return (
    <div className="stack">
      <section className="card stack" aria-label="Correct this entry">
        <div className="card-head">
          <div>
            <p className="eyebrow">Correction</p>
            <h2 className="section-title">Correct this entry</h2>
          </div>
          <Undo2 size={23} aria-hidden />
        </div>
        <p>
          Entry <ReceiptButton token={token} eventId={eventId} />
        </p>
        <p className="notice">
          A correction counts in reports on the day it is posted, not on the day of the entry it corrects.
        </p>
        <form className="stack" onSubmit={start}>
          <fieldset className="stack" disabled={busy || denied || !!created} style={{ border: 0, padding: 0, margin: 0 }}>
            <label className="field">
              Reason for the correction
              <input dir="auto" value={reason} onChange={(e) => setReason(e.target.value)} />
            </label>
            <fieldset className="stack" style={{ border: 0, padding: 0, margin: 0 }}>
              <legend>What to do</legend>
              <label>
                <input type="radio" name="correction-mode" checked={!replace} onChange={() => setReplace(false)} /> Reverse
                only
              </label>
              <label>
                <input type="radio" name="correction-mode" checked={replace} onChange={() => setReplace(true)} /> Reverse and
                replace
              </label>
            </fieldset>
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
          {!created && (
            <div className="toolbar">
              <button type="submit" className="btn primary" disabled={busy || denied}>
                <Eye size={16} aria-hidden />
                {busy ? "Checking…" : "Preview correction"}
              </button>
              <button type="button" className="btn quiet" disabled={busy} onClick={done}>
                Close
              </button>
            </div>
          )}
        </form>
      </section>
      {reversal && !replacement && (
        <>
          {replace && !restored && (
            <p className="notice" role="status">
              No replacement was drafted, because this entry cannot be reversed yet. Resolve what is listed below first.
            </p>
          )}
          <EntryReview
            token={token}
            preview={reversal}
            saved={{ eventId, preview: reversal }}
            checkpoint={correctionCheckpoint}
            recovered={!!restored}
            changed={false}
            onPosted={refresh}
            onStatus={() => {}}
            onNew={done}
          />
        </>
      )}
      {reversal && replacement && bundle && (
        <>
          <section className="card stack" aria-label="Reversal">
            <div className="card-head">
              <div>
                <p className="eyebrow">Approved together with the replacement</p>
                <h2 className="section-title">Reversal of the entry</h2>
              </div>
            </div>
            <EntryEffectsView token={token} preview={reversal} />
          </section>
          {isDraft(replacement) ? (
            <Review
              token={token}
              catalog={catalog}
              onPosted={onPosted}
              initial={replacement}
              transcript=""
              onNew={done}
              recovered={false}
              bundle={bundle}
            />
          ) : "party_id" in replacement ? (
            <Payment token={token} preview={replacement} bundle={bundle} onPosted={refresh} onDone={done} />
          ) : replacement.kind === "sales_return" || replacement.kind === "purchase_return" ? (
            <ReturnItems
              token={token}
              eventId={String(replacement.input.original_event_id)}
              onPosted={onPosted}
              onDone={done}
              replacement={{ preview: replacement, bundle }}
            />
          ) : (
            <OtherEntries
              token={token}
              catalog={catalog}
              onPosted={onPosted}
              replacement={{ preview: replacement, bundle, onDone: done }}
            />
          )}
        </>
      )}
    </div>
  );
}
