"use client";

import Image from "next/image";
import {
  ArrowRight,
  Banknote,
  BookOpen,
  CircleDollarSign,
  Plus,
  Users,
} from "lucide-react";
import { eventLabel, money, type Summary } from "../lib/api";
import { postedAmount } from "./ShopTools";

const metrics = [
  { key: "cash_paisa", label: "Cash on hand", icon: Banknote, color: "mint" },
  {
    key: "net_sales_paisa",
    label: "Net sales",
    icon: CircleDollarSign,
    color: "gold",
  },
  {
    key: "receivable_paisa",
    label: "Customer receivables",
    icon: Users,
    color: "peach",
  },
] as const;

export default function Overview({
  summary,
  navigate,
}: {
  summary: Summary;
  navigate: (view: "balances" | "capture") => void;
}) {
  return (
    <div className="stack">
      <section className="entry-banner">
        <div className="banner-copy">
          <p className="eyebrow">Quick entry</p>
          <h2>Record a sale or purchase</h2>
          <p>Type or speak your entry, then review it before posting.</p>
          <button
            type="button"
            className="btn banner-btn"
            onClick={() => navigate("capture")}
          >
            <Plus size={17} aria-hidden="true" />
            New entry
          </button>
        </div>
        <Image
          src="/shopfront.webp"
          alt=""
          width={1080}
          height={1080}
          sizes="(max-width: 640px) 30vw, 260px"
          priority
        />
      </section>

      <section aria-labelledby="overview-balances">
        <div className="section-line">
          <h2 id="overview-balances" className="section-title">
            Shop balances
          </h2>
          <button
            type="button"
            className="text-btn"
            onClick={() => navigate("balances")}
          >
            View balances <ArrowRight size={15} aria-hidden="true" />
          </button>
        </div>
        <div className="overview-metrics">
          {metrics.map(({ key, label, icon: Icon, color }) => (
            <article key={key} className="card overview-metric">
              <span className={`tile-icon ${color}`}>
                <Icon size={20} aria-hidden="true" />
              </span>
              <div>
                <h3>{label}</h3>
                <strong>{money(summary[key])}</strong>
              </div>
            </article>
          ))}
        </div>
      </section>

      <section className="card recent-card" aria-labelledby="overview-recent">
        <div className="section-line">
          <h2 id="overview-recent" className="section-title">
            Recent entries
          </h2>
          {summary.recent.length > 0 && (
            <button
              type="button"
              className="text-btn"
              onClick={() => navigate("balances")}
            >
              View posted entries <ArrowRight size={15} aria-hidden="true" />
            </button>
          )}
        </div>
        {summary.recent.length === 0 ? (
          <div className="overview-empty">
            <span className="tile-icon mint">
              <BookOpen size={22} aria-hidden="true" />
            </span>
            <div>
              <h3>No posted entries yet</h3>
              <p>Your five most recent posted entries will appear here.</p>
            </div>
            <button
              type="button"
              className="text-btn"
              onClick={() => navigate("capture")}
            >
              Record your first entry{" "}
              <ArrowRight size={15} aria-hidden="true" />
            </button>
          </div>
        ) : (
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th scope="col">Entry</th>
                  <th scope="col">Business date</th>
                  <th scope="col">Total</th>
                </tr>
              </thead>
              <tbody>
                {summary.recent.slice(0, 5).map((entry) => (
                  <tr key={entry.event_id}>
                    <th scope="row">
                      {eventLabel(entry.kind)}
                    </th>
                    <td>
                      <time dateTime={entry.business_date}>
                        {entry.business_date}
                      </time>
                    </td>
                    <td>{postedAmount(entry.kind, entry.total_paisa)}</td>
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
