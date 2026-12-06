"use client";

import { entriesFilter, type AskFigure } from "../lib/api";
import { cardDates, needsMarker } from "../lib/ask";
import type { Drill } from "./Reports";

// One figure of an answer (Phase 4 plan, step 19): the value code wrote, what it is, its days, its record, similar
// names, and the entries behind it. Every name is shown as text, never as HTML.
export function FigureCard({ card, onDrill }: { card: AskFigure; onDrill: (drill: Drill) => void }) {
  const filter = entriesFilter(card.entries);
  const dates = cardDates(card);
  return (
    <article className="card stack" aria-label={card.description}>
      {needsMarker(card) && card.marker && (
        <p className="notice" role="note">
          {card.marker}
        </p>
      )}
      <p className="figure-value" dir="auto">
        <strong>{card.value}</strong>
      </p>
      <p dir="auto">{card.description}</p>
      {dates && <p className="eyebrow">{dates}</p>}
      {card.record && card.kind !== "record" && <p dir="auto">For {card.record.name}</p>}
      {card.alternatives.length > 0 && (
        <p className="eyebrow" dir="auto">
          Similar names: {card.alternatives.map((item) => item.name).join(", ")}
        </p>
      )}
      {card.search && (
        <details>
          <summary>Show search</summary>
          <p dir="auto">{card.search.purpose}</p>
          <pre>{card.search.sql}</pre>
        </details>
      )}
      {filter && (
        <div>
          <button
            type="button"
            className="btn quiet"
            aria-label={`Show entries behind ${card.description}`}
            onClick={() => onDrill({ label: card.description, filter })}
          >
            Show entries
          </button>
        </div>
      )}
    </article>
  );
}
