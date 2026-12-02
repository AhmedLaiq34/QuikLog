"use client";

import type { Catalog } from "../lib/api";
import Correction, { readPendingCorrection } from "./Correction";
import type { Task } from "./Receipt";
import ReturnItems, { readPendingReturn } from "./ReturnItems";

// An approval that was sent before the page was reloaded: its card is shown again, with its card's own check.
export function pendingTask(): Task | null {
  const sale = readPendingReturn();
  if (sale) return { type: "return", eventId: sale.eventId };
  const reversal = readPendingCorrection();
  return reversal && { type: "correction", eventId: reversal.eventId };
}

export default function Adjust({
  token,
  catalog,
  task,
  onPosted,
  onDone,
}: {
  token: string;
  catalog: Catalog;
  task: Task | null;
  onPosted: () => void;
  onDone: () => void;
}) {
  if (!task)
    return (
      <section className="card">
        <p className="empty">
          Open a posted entry from Balances, Statements or Reports and choose Return items or Correct this entry.
        </p>
      </section>
    );
  return task.type === "return" ? (
    <ReturnItems token={token} eventId={task.eventId} onPosted={onPosted} onDone={onDone} />
  ) : (
    <Correction token={token} catalog={catalog} eventId={task.eventId} onPosted={onPosted} onDone={onDone} />
  );
}
