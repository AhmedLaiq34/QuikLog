// A replacement is never approved alone: the approval is the reversal's, with the replacement named in it.
// The key is the replacement's, as for any draft, so a retry of the same revision sends the same key.
import type { Bundle, Receipt } from "./api.ts";

export function confirmRequest(draft: { id: string; version: number }, bundle?: Bundle) {
  const key = `${draft.id}:${draft.version}`;
  return bundle
    ? {
        path: `/api/drafts/${bundle.reversalId}/confirm`,
        body: {
          version: bundle.reversalVersion,
          key,
          replacement: { draft_id: draft.id, version: draft.version },
        },
      }
    : { path: `/api/drafts/${draft.id}/confirm`, body: { version: draft.version, key } };
}

// The receipt of the card's own entry. A correction's reply is the reversal's, with the replacement's inside it;
// the card shows the replacement's and keeps the reversal's event ID beside it.
export function ownReceipt(posted: Receipt, bundle?: Bundle): Receipt & { reversal_event_id?: string } {
  if (!bundle) return posted;
  if (!posted?.replacement) throw new Error("Unexpected receipt. Check the ledger before continuing.");
  return { ...posted.replacement, reversal_event_id: posted.event_id };
}
