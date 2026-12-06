"use client";

import { useEffect, useRef, useState } from "react";
import { RefreshCw } from "lucide-react";
import {
  accountLabel,
  api,
  categoryLabel,
  entriesFilter,
  eventLabel,
  money,
  profitLines,
  tenderLabel,
  tenders,
  type EventFilter,
  type EventPage,
  type Measure,
  type Profit,
  type StockReport,
  type Tender,
  type TenderBook,
  type TrialBalance,
} from "../lib/api";
import { errorMessage } from "../lib/errorMessage";
import { ReceiptButton } from "./Receipt";

const signed = (paisa: number) => (paisa < 0 ? "−" : "+") + money(Math.abs(paisa));

function query(params: Record<string, string | number | null | undefined>) {
  const search = new URLSearchParams();
  for (const [key, value] of Object.entries(params))
    if (value !== null && value !== undefined && value !== "") search.set(key, String(value));
  const text = search.toString();
  return text ? "?" + text : "";
}

// Reads a report when the page is opened and whenever its path or the refresh count changes.
function useRead<T>(token: string, path: string, active: boolean, tick: number) {
  const [data, setData] = useState<T | null>(null);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);
  useEffect(() => {
    if (!active) return;
    const controller = new AbortController();
    setLoading(true);
    setError("");
    api<T>(token, path, { signal: controller.signal })
      .then((next) => {
        if (!controller.signal.aborted) setData(next);
      })
      .catch((cause) => {
        if (!controller.signal.aborted) setError(errorMessage(cause));
      })
      .finally(() => {
        if (!controller.signal.aborted) setLoading(false);
      });
    return () => controller.abort();
  }, [token, path, active, tick]);
  return { data, error, loading };
}

// A report that pages with `next`: the first page is read as above, and older ones are added on request.
function usePaged<P extends { next: number | null }>(token: string, path: string, active: boolean, tick: number) {
  const first = useRead<P>(token, path, active, tick);
  const [older, setOlder] = useState<P[]>([]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  useEffect(() => {
    setOlder([]);
    setError("");
  }, [path, tick, active]);
  const next = older.length ? older[older.length - 1].next : (first.data?.next ?? null);
  async function more() {
    if (next === null || busy) return;
    setBusy(true);
    setError("");
    try {
      const page = await api<P>(token, path + (path.includes("?") ? "&" : "?") + `before=${next}`);
      setOlder((pages) => [...pages, page]);
    } catch (cause) {
      setError(errorMessage(cause));
    } finally {
      setBusy(false);
    }
  }
  return {
    pages: first.data ? [first.data, ...older] : [],
    next,
    loading: first.loading || busy,
    error: first.error || error,
    more,
  };
}

function Failure({ error }: { error: string }) {
  return error ? (
    <p className="error" role="alert">
      {error}
    </p>
  ) : null;
}

export type Drill = { label: string; filter: EventFilter };

function ShowEvents({ label, filter, onDrill }: { label: string; filter: EventFilter; onDrill: (drill: Drill) => void }) {
  return (
    <button
      type="button"
      className="btn quiet"
      aria-label={`Show entries behind ${label}`}
      onClick={() => onDrill({ label, filter })}
    >
      Show entries
    </button>
  );
}

function ProfitReport({
  token,
  start,
  end,
  active,
  tick,
  onDrill,
}: {
  token: string;
  start: string;
  end: string;
  active: boolean;
  tick: number;
  onDrill: (drill: Drill) => void;
}) {
  const { data, error, loading } = useRead<Profit>(token, "/api/reports/profit" + query({ start, end }), active, tick);
  return (
    <section className="card stack" aria-label="Profit report">
      <h2 className="section-title">Profit</h2>
      {loading && <p role="status">Loading profit…</p>}
      <Failure error={error} />
      {data && (
        <>
          <p className="notice">{data.note}</p>
          <div className="table-wrap">
            <table aria-label="Profit">
              <thead>
                <tr>
                  <th scope="col">Figure</th>
                  <th scope="col">Amount</th>
                  <th scope="col">Entries</th>
                </tr>
              </thead>
              <tbody>
                {profitLines.flatMap(([key, label]) => {
                  const line = data.lines[key];
                  return [
                    <tr key={key}>
                      <th scope="row">{label}</th>
                      <td>{money(line.paisa)}</td>
                      <td>{line.filter && <ShowEvents label={label} filter={line.filter} onDrill={onDrill} />}</td>
                    </tr>,
                    ...(line.categories ?? []).map((item) => (
                      <tr key={key + item.category}>
                        <th scope="row">
                          <small>{label} · {categoryLabel(item.category)}</small>
                        </th>
                        <td>{money(item.paisa)}</td>
                        <td>
                          <ShowEvents
                            label={`${label} ${categoryLabel(item.category)}`}
                            filter={item.filter}
                            onDrill={onDrill}
                          />
                        </td>
                      </tr>
                    )),
                  ];
                })}
              </tbody>
            </table>
          </div>
        </>
      )}
    </section>
  );
}

// Sales and credit from the same functions as Ask's tools (Phase 4 step 18), so the two always agree.
const salesMeasures = [
  ["sales", { measure: "amount" }],
  ["sales", { measure: "gross_amount" }],
  ["sales", { measure: "returned_amount" }],
  ["credit_bills", {}],
  ["purchases", {}],
] as const;

function SalesCreditCard({
  token,
  start,
  end,
  active,
  tick,
  onDrill,
}: {
  token: string;
  start: string;
  end: string;
  active: boolean;
  tick: number;
  onDrill: (drill: Drill) => void;
}) {
  // A start alone is a range to today; an end alone is refused by the endpoint, so it reads every day instead.
  const days = start ? { start, end } : { start: "", end: "" };
  const reads = salesMeasures.map(([name, extra]) =>
    // salesMeasures is a fixed list, so the same hooks run in the same order on every render.
    useRead<Measure>(token, "/api/reports/measure" + query({ name, ...extra, ...days }), active, tick),
  );
  const loading = reads.some((read) => read.loading);
  const error = reads.find((read) => read.error)?.error ?? "";
  const figures = reads.flatMap((read) => read.data?.figures ?? []);
  return (
    <section className="card stack" aria-label="Sales and credit">
      <h2 className="section-title">Sales and credit</h2>
      {loading && <p role="status">Loading sales…</p>}
      <Failure error={error} />
      {figures.length > 0 && (
        <div className="table-wrap">
          <table aria-label="Sales and credit">
            <thead>
              <tr>
                <th scope="col">Figure</th>
                <th scope="col">Value</th>
                <th scope="col">Entries</th>
              </tr>
            </thead>
            <tbody>
              {figures.map((card, index) => {
                const filter = entriesFilter(card.entries);
                return (
                  <tr key={index + card.label}>
                    <th scope="row">{card.description}</th>
                    <td>{card.value}</td>
                    <td>{filter && <ShowEvents label={card.description} filter={filter} onDrill={onDrill} />}</td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      )}
    </section>
  );
}

function TenderReport({
  token,
  start,
  end,
  active,
  tick,
  onDrill,
}: {
  token: string;
  start: string;
  end: string;
  active: boolean;
  tick: number;
  onDrill: (drill: Drill) => void;
}) {
  const [tender, setTender] = useState<Tender>("cash");
  const { pages, next, loading, error, more } = usePaged<TenderBook>(
    token,
    `/api/reports/tenders/${tender}` + query({ start, end }),
    active,
    tick,
  );
  const book = pages[0];
  // Each page is oldest first, and later pages hold older entries.
  const entries = [...pages].reverse().flatMap((page) => page.entries);
  return (
    <section className="card stack" aria-label="Tender book">
      <h2 className="section-title">Tender book</h2>
      <label className="field">
        Book
        <select value={tender} onChange={(e) => setTender(tenders.find((t) => t === e.target.value) ?? "cash")}>
          {tenders.map((t) => (
            <option key={t} value={t}>
              {tenderLabel(t)}
            </option>
          ))}
        </select>
      </label>
      {loading && <p role="status">Loading the book…</p>}
      <Failure error={error} />
      {book && (
        <>
          <dl className="receipt-totals">
            <div>
              <dt>Opening balance</dt>
              <dd>{money(book.opening_paisa)}</dd>
            </div>
            <div>
              <dt>Closing balance</dt>
              <dd>{money(book.closing_paisa)}</dd>
            </div>
          </dl>
          <div className="toolbar">
            <ShowEvents
              label={`the ${tenderLabel(tender)} book`}
              filter={{ account: tender, ...(start && { start }), ...(end && { end }) }}
              onDrill={onDrill}
            />
          </div>
          {entries.length === 0 ? (
            <p className="empty">Nothing moved this book in these days.</p>
          ) : (
            <div className="table-wrap">
              <table aria-label="Tender book entries">
                <thead>
                  <tr>
                    <th scope="col">Business date</th>
                    <th scope="col">Entry</th>
                    <th scope="col">Change</th>
                    <th scope="col">Balance</th>
                    <th scope="col">Receipt</th>
                  </tr>
                </thead>
                <tbody>
                  {entries.map((entry) => (
                    <tr key={entry.event_id}>
                      <td>
                        <time dateTime={entry.business_date}>{entry.business_date}</time>
                      </td>
                      <th scope="row">{eventLabel(entry.kind)}</th>
                      <td>{signed(entry.delta_paisa)}</td>
                      <td>{money(entry.balance_paisa)}</td>
                      <td>
                        <ReceiptButton token={token} eventId={entry.event_id} />
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
          {next !== null && (
            <div>
              <button type="button" className="btn secondary" disabled={loading} onClick={() => void more()}>
                Show earlier book entries
              </button>
            </div>
          )}
        </>
      )}
    </section>
  );
}

function StockReportCard({
  token,
  active,
  tick,
  onDrill,
}: {
  token: string;
  active: boolean;
  tick: number;
  onDrill: (drill: Drill) => void;
}) {
  const { data, error, loading } = useRead<StockReport>(token, "/api/reports/stock", active, tick);
  return (
    <section className="card stack" aria-label="Stock valuation">
      <h2 className="section-title">Stock valuation</h2>
      {loading && <p role="status">Loading stock…</p>}
      <Failure error={error} />
      {data &&
        (data.products.length === 0 ? (
          <p className="empty">No stock is held.</p>
        ) : (
          <div className="table-wrap">
            <table aria-label="Stock valuation">
              <thead>
                <tr>
                  <th scope="col">Product</th>
                  <th scope="col">Quantity</th>
                  <th scope="col">Value</th>
                  <th scope="col">Average cost</th>
                  <th scope="col">Entries</th>
                </tr>
              </thead>
              <tbody>
                {data.products.map((item) => (
                  <tr key={item.product_id}>
                    <th scope="row">{item.name}</th>
                    <td>
                      {item.quantity} {item.unit}
                    </td>
                    <td>{money(item.value_paisa)}</td>
                    <td>{money(item.average_cost_paisa)}</td>
                    <td>
                      <ShowEvents label={item.name} filter={{ product_id: item.product_id }} onDrill={onDrill} />
                    </td>
                  </tr>
                ))}
                <tr>
                  <th scope="row">Total</th>
                  <td />
                  <td>{money(data.total_paisa)}</td>
                  <td />
                  <td>
                    <ShowEvents label="the stock total" filter={{ account: "inventory" }} onDrill={onDrill} />
                  </td>
                </tr>
              </tbody>
            </table>
          </div>
        ))}
    </section>
  );
}

function TrialBalanceCard({
  token,
  through,
  active,
  tick,
  onDrill,
}: {
  token: string;
  through: string;
  active: boolean;
  tick: number;
  onDrill: (drill: Drill) => void;
}) {
  const { data, error, loading } = useRead<TrialBalance>(
    token,
    "/api/reports/trial-balance" + query({ through }),
    active,
    tick,
  );
  return (
    <section className="card stack" aria-label="Trial balance">
      <h2 className="section-title">Trial balance</h2>
      {loading && <p role="status">Loading the trial balance…</p>}
      <Failure error={error} />
      {data && (
        <div className="table-wrap">
          <table aria-label="Trial balance">
            <thead>
              <tr>
                <th scope="col">Account</th>
                <th scope="col">Balance (debit positive)</th>
                <th scope="col">Entries</th>
              </tr>
            </thead>
            <tbody>
              {data.accounts.map((row) => (
                <tr key={row.account}>
                  <th scope="row">{accountLabel(row.account)}</th>
                  <td>{money(row.balance_paisa)}</td>
                  <td>
                    <ShowEvents
                      label={accountLabel(row.account)}
                      filter={{ account: row.account, ...(through && { end: through }) }}
                      onDrill={onDrill}
                    />
                  </td>
                </tr>
              ))}
              <tr>
                <th scope="row">Total</th>
                <td>{money(data.total_paisa)}</td>
                <td />
              </tr>
            </tbody>
          </table>
        </div>
      )}
    </section>
  );
}

function filterText(filter: EventFilter) {
  return Object.entries(filter)
    .map(([key, value]) => `${key.replace("_", " ")} ${key === "account" ? accountLabel(value) : value}`)
    .join(", ");
}

export function Entries({
  token,
  drill,
  active,
  tick,
  onClear,
}: {
  token: string;
  drill: Drill | null;
  active: boolean;
  tick: number;
  onClear: () => void;
}) {
  const heading = useRef<HTMLHeadingElement>(null);
  const { pages, next, loading, error, more } = usePaged<EventPage>(
    token,
    "/api/events" + query(drill?.filter ?? {}),
    active,
    tick,
  );
  useEffect(() => {
    if (drill) heading.current?.focus();
  }, [drill]);
  const rows = pages.flatMap((page) => page.events);
  const effect = drill?.filter.account || drill?.filter.category;
  return (
    <section className="card stack" aria-label="Entries">
      <div className="card-head">
        <div>
          {drill && <p className="eyebrow">Entries behind {drill.label}</p>}
          <h2 className="section-title" tabIndex={-1} ref={heading}>
            {drill ? "Entries" : "All entries"}
          </h2>
        </div>
        {drill && (
          <button type="button" className="btn secondary" onClick={onClear}>
            Show all entries
          </button>
        )}
      </div>
      {drill && <p>Filter: {filterText(drill.filter)}.</p>}
      {loading && <p role="status">Loading entries…</p>}
      <Failure error={error} />
      {pages.length > 0 &&
        (rows.length === 0 ? (
          <p className="empty">No entries match.</p>
        ) : (
          <div className="table-wrap">
            <table aria-label="Entries list">
              <thead>
                <tr>
                  <th scope="col">Business date</th>
                  <th scope="col">Entry</th>
                  <th scope="col">Party</th>
                  <th scope="col">Total</th>
                  {effect && <th scope="col">Effect on the figure</th>}
                  <th scope="col">Receipt</th>
                </tr>
              </thead>
              <tbody>
                {rows.map((row) => (
                  <tr key={row.event_id}>
                    <td>
                      <time dateTime={row.business_date}>{row.business_date}</time>
                    </td>
                    <th scope="row">{eventLabel(row.kind)}</th>
                    <td>{row.party_name ?? ""}</td>
                    <td>{money(row.total_paisa)}</td>
                    {effect && <td>{row.delta_paisa === null ? "" : signed(row.delta_paisa)}</td>}
                    <td>
                      <ReceiptButton token={token} eventId={row.event_id} />
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ))}
      {next !== null && (
        <div>
          <button type="button" className="btn secondary" disabled={loading} onClick={() => void more()}>
            Show older entries
          </button>
        </div>
      )}
    </section>
  );
}

export default function Reports({ token, active }: { token: string; active: boolean }) {
  const [start, setStart] = useState("");
  const [end, setEnd] = useState("");
  const [tick, setTick] = useState(0);
  const [drill, setDrill] = useState<Drill | null>(null);
  const bad = start !== "" && end !== "" && start > end;
  // The dates are sent only when they make a range; the service would refuse the other.
  const range = bad ? { start: "", end: "" } : { start, end };
  return (
    <div className="stack">
      <section className="card stack" aria-label="Report days">
        <div className="fields">
          <label className="field">
            From (business date)
            <input type="date" value={start} onChange={(e) => setStart(e.target.value)} />
          </label>
          <label className="field">
            To (business date, also the trial balance cutoff)
            <input type="date" value={end} onChange={(e) => setEnd(e.target.value)} />
          </label>
        </div>
        {bad && (
          <p className="error" role="alert">
            The start date cannot be after the end date.
          </p>
        )}
        <div>
          <button type="button" className="btn secondary" onClick={() => setTick((value) => value + 1)}>
            <RefreshCw size={16} aria-hidden="true" />
            Refresh reports
          </button>
        </div>
      </section>
      <ProfitReport token={token} {...range} active={active} tick={tick} onDrill={setDrill} />
      <SalesCreditCard token={token} {...range} active={active} tick={tick} onDrill={setDrill} />
      <TenderReport token={token} {...range} active={active} tick={tick} onDrill={setDrill} />
      <StockReportCard token={token} active={active} tick={tick} onDrill={setDrill} />
      <TrialBalanceCard token={token} through={range.end} active={active} tick={tick} onDrill={setDrill} />
      <Entries token={token} drill={drill} active={active} tick={tick} onClear={() => setDrill(null)} />
    </div>
  );
}
