"use client";

import { useEffect, useRef, useState } from "react";
import { RefreshCw } from "lucide-react";
import { api, eventLabel, money, type Party, type Statement } from "../lib/api";
import PaymentReview from "./PaymentReview";
import { ReceiptButton } from "./Receipt";

const selectionKey = "enterlogue.statement-party";

function PartyStatement({
  token,
  partyId,
  through,
  active,
  onChanged,
  onLocked,
}: {
  token: string;
  partyId: string;
  through: string; // business date the statement is read through, or ""
  active: boolean;
  onChanged: () => Promise<void>;
  onLocked: (locked: boolean) => void;
}) {
  const [statement, setStatement] = useState<Statement | null>(null);
  // Entries before the newest page, added on request; each page the service sends is oldest first.
  const [older, setOlder] = useState<{ entries: Statement["entries"]; next: number | null } | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const refresh = useRef<(() => Promise<void>) | null>(null);

  useEffect(() => {
    if (!active) return;
    let pending: AbortController | undefined;
    async function load() {
      pending?.abort();
      const request = new AbortController();
      pending = request;
      setLoading(true);
      setError("");
      try {
        const next = await api<Statement>(
          token,
          `/api/parties/${encodeURIComponent(partyId)}/statement` +
            (through ? `?through=${encodeURIComponent(through)}` : ""),
          { signal: request.signal },
        );
        if (!request.signal.aborted) {
          setStatement(next);
          setOlder(null);
        }
      } catch (failure) {
        if (!request.signal.aborted) {
          setError(
            failure instanceof Error
              ? failure.message
              : "Could not load the statement.",
          );
        }
      } finally {
        if (!request.signal.aborted) setLoading(false);
      }
    }
    refresh.current = load;
    void load();
    return () => {
      pending?.abort();
      refresh.current = null;
    };
  }, [active, partyId, token, through]);

  const next = older ? older.next : (statement?.next ?? null);
  const entries = [...(older?.entries ?? []), ...(statement?.entries ?? [])];

  async function showEarlier() {
    if (typeof next !== "number") return;
    setLoading(true);
    setError("");
    try {
      const page = await api<Statement>(
        token,
        `/api/parties/${encodeURIComponent(partyId)}/statement?before=${next}` +
          (through ? `&through=${encodeURIComponent(through)}` : ""),
      );
      setOlder({ entries: [...page.entries, ...(older?.entries ?? [])], next: page.next });
    } catch (failure) {
      setError(failure instanceof Error ? failure.message : "Could not load earlier entries.");
    } finally {
      setLoading(false);
    }
  }

  async function afterPosting() {
    await Promise.all([refresh.current?.(), onChanged()]);
  }

  return (
    <>
      <section className="card stack" aria-label="Party statement">
        <div className="card-head">
          <div>
            {statement && (
              <p className="eyebrow">
                {statement.role === "customer" ? "Customer" : "Supplier"}
              </p>
            )}
            <h2 className="section-title">{statement?.name ?? "Statement"}</h2>
          </div>
          <button
            type="button"
            className="btn secondary"
            disabled={loading}
            onClick={() => void refresh.current?.()}
          >
            <RefreshCw size={16} aria-hidden="true" />
            Refresh statement
          </button>
        </div>
        {loading && <p role="status">Loading statement…</p>}
        {error && (
          <p className="error" role="alert">
            {statement &&
              "Could not refresh. Showing the last loaded statement. "}
            {error}
          </p>
        )}
        {statement && (
          <>
            <dl className="receipt-totals">
              <div>
                <dt>
                  {statement.role === "customer"
                    ? "Remaining receivable"
                    : "Remaining payable"}
                </dt>
                <dd>{money(statement.balance_paisa)}</dd>
              </div>
            </dl>
            {entries.length === 0 ? (
              <p className="empty">
                No credit{" "}
                {statement.role === "customer" ? "sales" : "purchases"} or
                payments have been posted for {statement.name}.
              </p>
            ) : (
              <div
                className="table-wrap"
                role="region"
                aria-label="Statement entries"
                tabIndex={0}
              >
                <table>
                  <thead>
                    <tr>
                      <th scope="col">Business date</th>
                      <th scope="col">Entry</th>
                      <th scope="col">Balance change</th>
                      <th scope="col">Running balance</th>
                      <th scope="col">Outstanding today</th>
                      <th scope="col">Receipt</th>
                    </tr>
                  </thead>
                  <tbody>
                    {entries.map((entry) => (
                      <tr key={entry.event_id}>
                        <td>
                          <time dateTime={entry.business_date}>
                            {entry.business_date}
                          </time>
                        </td>
                        <th scope="row">{eventLabel(entry.kind)}</th>
                        <td>
                          {entry.delta_paisa < 0 ? "−" : "+"}
                          {money(Math.abs(entry.delta_paisa))}
                        </td>
                        <td>{money(entry.balance_paisa)}</td>
                        <td>
                          {entry.outstanding_paisa === null
                            ? "Not applicable"
                            : entry.outstanding_paisa === 0
                              ? "Settled"
                              : money(entry.outstanding_paisa)}
                        </td>
                        <td>
                          <ReceiptButton
                            token={token}
                            eventId={entry.event_id}
                          />
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
            {typeof next === "number" && (
              <div>
                <button type="button" className="btn secondary" disabled={loading} onClick={() => void showEarlier()}>
                  Show earlier entries
                </button>
              </div>
            )}
          </>
        )}
      </section>
      {statement && (
        <PaymentReview
          token={token}
          statement={{ ...statement, entries }}
          onPosted={afterPosting}
          onLocked={onLocked}
        />
      )}
    </>
  );
}

export default function Statements({
  token,
  parties,
  onChanged,
  active,
}: {
  token: string;
  parties: Party[];
  onChanged: () => Promise<void>;
  active: boolean;
}) {
  const [partyId, setPartyId] = useState(() => {
    try {
      const saved = sessionStorage.getItem(selectionKey);
      return parties.find((party) => party.id === saved)?.id ?? "";
    } catch {
      return "";
    }
  });
  const [locked, setLocked] = useState(false);
  const [through, setThrough] = useState("");
  const party = parties.find((item) => item.id === partyId);

  function selectParty(id: string) {
    setPartyId(id);
    try {
      sessionStorage.setItem(selectionKey, id);
    } catch {
      // The selection is still available for this visit.
    }
  }

  return (
    <div className="stack">
      <div className="card">
        {parties.length ? (
          <label className="field">
            Customer or supplier
            <select
              value={party?.id ?? ""}
              onChange={(event) => selectParty(event.target.value)}
              disabled={locked}
            >
              <option value="">Choose a party</option>
              {(["customer", "supplier"] as const).map((role) => {
                const group = parties.filter((item) => item.role === role);
                return (
                  group.length > 0 && (
                    <optgroup
                      key={role}
                      label={role === "customer" ? "Customers" : "Suppliers"}
                    >
                      {group.map((item) => (
                        <option key={item.id} value={item.id}>
                          {item.name}
                        </option>
                      ))}
                    </optgroup>
                  )
                );
              })}
            </select>
          </label>
        ) : (
          <p className="empty">
            Add a customer or supplier in Catalogue to open their statement.
          </p>
        )}
        {party && (
          <label className="field">
            Statement through (business date)
            <input
              type="date"
              value={through}
              onChange={(event) => setThrough(event.target.value)}
              disabled={locked}
            />
          </label>
        )}
      </div>
      {party && (
        <PartyStatement
          key={party.id}
          partyId={party.id}
          through={through}
          token={token}
          active={active}
          onChanged={onChanged}
          onLocked={setLocked}
        />
      )}
    </div>
  );
}
