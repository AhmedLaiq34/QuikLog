"use client";

import {
  BookOpen,
  Boxes,
} from "lucide-react";
import {
  eventLabel,
  money,
  type Summary,
} from "../lib/api";
import { postedAmount, ReceiptButton } from "./Receipt";

const metrics = [
  ["cash_paisa", "Cash on hand"],
  ["bank_paisa", "Bank balance"],
  ["wallet_paisa", "Wallet balance"],
  ["net_sales_paisa", "Net sales"],
  ["cogs_paisa", "Cost of goods sold"],
  ["inventory_paisa", "Inventory value"],
  ["receivable_paisa", "Customer receivables"],
  ["payable_paisa", "Supplier payables"],
] as const;

export function Balances({
  token,
  summary,
}: {
  token: string;
  summary: Summary;
}) {
  return (
    <div className="stack">
      <div className="metric-grid">
        {metrics.map(([key, label]) => (
          <article className="card metric-card" key={key}>
            <h3>{label}</h3>
            <strong>{money(summary[key])}</strong>
          </article>
        ))}
      </div>
      <section className="card">
        <div className="card-head">
          <h2 className="section-title">Stock on hand</h2>
          <Boxes size={22} aria-hidden="true" />
        </div>
        {summary.stock.length === 0 ? (
          <p className="empty">
            Stock quantities will appear here as products are recorded.
          </p>
        ) : (
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th scope="col">Product</th>
                  <th scope="col">Quantity</th>
                  <th scope="col">Base unit</th>
                </tr>
              </thead>
              <tbody>
                {summary.stock.map((item) => (
                  <tr key={item.product_id}>
                    <th scope="row">{item.name}</th>
                    <td>{item.quantity}</td>
                    <td>{item.unit}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>
      <section className="card">
        <div className="card-head">
          <h2 className="section-title">Recent posted entries</h2>
          <BookOpen size={22} aria-hidden="true" />
        </div>
        {summary.recent.length === 0 ? (
          <p className="empty">
            Posted entries will appear here with links to their receipts.
          </p>
        ) : (
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th scope="col">Business date</th>
                  <th scope="col">Entry</th>
                  <th scope="col">Total</th>
                  <th scope="col">Event ID</th>
                </tr>
              </thead>
              <tbody>
                {summary.recent.map((entry) => (
                  <tr key={entry.event_id}>
                    <td>
                      <time dateTime={entry.business_date}>
                        {entry.business_date}
                      </time>
                    </td>
                    <td>{eventLabel(entry.kind)}</td>
                    <td>{postedAmount(entry.kind, entry.total_paisa)}</td>
                    <td>
                      <ReceiptButton token={token} eventId={entry.event_id} />
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>
    </div>
  );
}
