"use client";
// Approving a draft whose reply may be lost, by the rules PaymentReview follows: what was approved is saved
// before the request is sent, only one request runs at a time, a retry sends the same key, and a refusal
// (404, 409, 422) clears the save because nothing was posted.
import { useRef, useState } from "react";
import { api, ApiError, sendJson, type Bundle, type Receipt } from "./api";
import { confirmRequest, ownReceipt } from "./correction";

type Saved<T> = { saved: T; key: string };

export function readCheckpoint<T>(checkpoint: string): Saved<T> | null {
  try {
    const data = JSON.parse(sessionStorage.getItem(checkpoint) || "null");
    return data && typeof data.key === "string" && data.saved ? data : null;
  } catch {
    return null;
  }
}

export function clearCheckpoint(checkpoint: string) {
  try {
    sessionStorage.removeItem(checkpoint);
  } catch {
    // Storage is unavailable, so nothing was saved.
  }
}

function describe(error: unknown) {
  return error instanceof Error ? error.message : "The request failed.";
}

export function useApproval<T>({
  token,
  draft,
  saved,
  checkpoint,
  recovered,
  bundle,
  onPosted,
}: {
  token: string;
  draft: { id: string; version: number; total_paisa: number | null };
  saved: T; // what to keep so a reload can show this draft again
  checkpoint: string;
  recovered: boolean; // an approval of this draft was sent before the page was reloaded
  bundle?: Bundle; // the draft replaces an entry: approving it posts the entry's reversal too
  onPosted: () => Promise<void> | void;
}) {
  const [receipt, setReceipt] = useState<(Receipt & { reversal_event_id?: string }) | null>(null);
  const [unresolved, setUnresolved] = useState(recovered);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const lock = useRef(false);

  async function approve() {
    if (lock.current) return;
    lock.current = true;
    setBusy(true);
    setError("");
    // The same draft and revision always send the same key, so a retry cannot post twice.
    const { path, body } = confirmRequest(draft, bundle);
    let savedForReload = true;
    if (!receipt) {
      try {
        sessionStorage.setItem(checkpoint, JSON.stringify({ saved, key: body.key }));
      } catch {
        savedForReload = false;
      }
    }
    try {
      const reply = await api<Receipt>(token, path, sendJson("POST", body));
      const posted = ownReceipt(reply, bundle);
      if (
        !posted?.event_id ||
        posted.draft_id !== draft.id ||
        posted.total_paisa !== draft.total_paisa ||
        (receipt && posted.event_id !== receipt.event_id)
      )
        throw new Error("Unexpected receipt. Check the ledger before continuing.");
      setReceipt(posted);
      setUnresolved(false);
      clearCheckpoint(checkpoint);
      if (!receipt) {
        try {
          await onPosted();
        } catch (cause) {
          setError("Entry posted. Could not refresh balances. " + describe(cause));
        }
      }
    } catch (cause) {
      if (receipt) {
        setError("This entry was already posted. Could not recheck its receipt. " + describe(cause));
      } else if (cause instanceof ApiError && [404, 409, 422].includes(cause.status)) {
        // The service refused it, so nothing was posted and the draft can be changed again.
        setUnresolved(false);
        clearCheckpoint(checkpoint);
        setError(describe(cause));
      } else {
        setUnresolved(true);
        setError(
          "The approval is unresolved. Retry it to get the receipt; it cannot post twice. " +
            (savedForReload ? "" : "Keep this tab open. Browser storage is unavailable for reload recovery. ") +
            describe(cause),
        );
      }
    } finally {
      lock.current = false;
      setBusy(false);
    }
  }

  return { receipt, unresolved, busy, error, approve };
}
