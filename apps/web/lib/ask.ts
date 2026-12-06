// Display helpers for the Ask panel (Phase 4 plan, step 19). Pure functions, so they are unit tested.
import type { AskAnswer, AskFigure, RefuseReason } from "./api.ts";

// The fixed line under a refusal: code's words, never the model's.
export const refusalLines: Record<RefuseReason, string> = {
  change_request: "Ask only reads your books. It cannot change them.",
  future: "Ask reads what is in your books. It cannot tell what will happen.",
  another_shop: "Ask reads only this shop's books.",
  cannot_know: "Your books do not record this.",
  unsupported: "Ask cannot answer this kind of question yet.",
};

export const statusTitles: Record<AskAnswer["status"], string> = {
  answered: "Answer",
  answered_unverified: "Answer from a search",
  clarify: "Which one do you mean?",
  refused: "Ask cannot answer this",
};

// The days a figure covers: a period, one day, or a balance through a day.
export function cardDates(card: Pick<AskFigure, "start" | "end">): string {
  const { start, end } = card;
  if (!end) return start ? `From ${start}` : "";
  if (!start) return `Through ${end}`;
  return start === end ? `On ${start}` : `${start} to ${end}`;
}

// The marker is shown above every card a search produced, whatever the model wrote.
export function needsMarker(card: Pick<AskFigure, "unchecked" | "marker">): boolean {
  return card.unchecked || card.marker !== null;
}

// The request body: a new question, a tapped option, or a typed reply in the same thread.
export function askBody(question: string, thread?: { continuation: string; selection?: string }) {
  if (!thread) return { question };
  return thread.selection
    ? { question, selection: thread.selection, continuation: thread.continuation }
    : { question, continuation: thread.continuation };
}
