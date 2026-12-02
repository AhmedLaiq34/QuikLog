"use client";

import { useState, type FormEvent } from "react";
import {
  Package,
  Plus,
  Users,
} from "lucide-react";
import {
  api,
  fromPkr,
  money,
  sendJson,
  type Catalog,
} from "../lib/api";
import { errorMessage } from "../lib/errorMessage";

type CatalogueKind = "product" | "party";

function CataloguePanel({
  kind,
  token,
  catalog,
  onChanged,
}: {
  kind: CatalogueKind;
  token: string;
  catalog: Catalog;
  onChanged: () => Promise<void>;
}) {
  const isProduct = kind === "product";
  const [busy, setBusy] = useState(false);
  const [success, setSuccess] = useState("");
  const [error, setError] = useState("");
  const count = isProduct ? catalog.products.length : catalog.parties.length;
  const label = isProduct ? "product" : "party";

  async function create(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (busy) return;
    const form = event.currentTarget;
    const fields = new FormData(form);
    const value = (name: string) => String(fields.get(name) ?? "").trim();
    const name = value("name");
    const aliases = value("aliases")
      .split(",")
      .map((alias) => alias.trim())
      .filter(Boolean);
    setSuccess("");
    setError("");
    if (!name || (isProduct && !value("unit"))) {
      setError(
        isProduct ? "Enter a product name and a unit." : "Enter a party name.",
      );
      return;
    }
    const price = isProduct ? fromPkr(value("price")) : null;
    if (isProduct && price === null) {
      setError(
        "Enter a nonnegative sale price in PKR with up to two decimal places.",
      );
      return;
    }
    setBusy(true);
    try {
      const body = isProduct
        ? { name, aliases, unit: value("unit"), sale_price_paisa: price }
        : { name, aliases, role: value("role") };
      await api(
        token,
        isProduct ? "/api/products" : "/api/parties",
        sendJson("POST", body),
      );
      form.reset();
      setSuccess(`Added ${name} to the catalogue.`);
      try {
        await onChanged();
      } catch (refreshError) {
        setError(
          `The catalogue could not refresh. ${errorMessage(refreshError)}`,
        );
      }
    } catch (createError) {
      setError(errorMessage(createError));
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="tool-grid">
      <section className="card">
        <div className="card-head">
          <div>
            <p className="eyebrow">Shop setup</p>
            <h2 className="section-title">Add a {label}</h2>
          </div>
          {isProduct ? (
            <Package size={22} aria-hidden="true" />
          ) : (
            <Users size={22} aria-hidden="true" />
          )}
        </div>
        <form className="stack" onSubmit={create}>
          <label className="field">
            {isProduct ? "Product name" : "Party name"}
            <input
              name="name"
              placeholder={
                isProduct ? "e.g. Full Cream Milk 1 L" : "e.g. Aslam"
              }
              required
              disabled={busy}
            />
          </label>
          {isProduct ? (
            <div className="fields">
              <label className="field">
                Base unit
                <input
                  name="unit"
                  placeholder="e.g. bottle"
                  required
                  disabled={busy}
                />
              </label>
              <label className="field">
                Sale price (PKR)
                <input
                  name="price"
                  type="number"
                  min="0"
                  step="0.01"
                  placeholder="0.00"
                  required
                  disabled={busy}
                />
              </label>
            </div>
          ) : (
            <label className="field">
              Party role
              <select name="role" disabled={busy}>
                <option value="customer">Customer</option>
                <option value="supplier">Supplier</option>
              </select>
            </label>
          )}
          <label className="field">
            Aliases (optional)
            <input
              name="aliases"
              placeholder={
                isProduct ? "e.g. milk, doodh" : "Other names used in the shop"
              }
              disabled={busy}
            />
            <small>Separate multiple names with commas.</small>
          </label>
          {error && (
            <p className="error" role="alert">
              {error}
            </p>
          )}
          {success && (
            <p className="notice" role="status">
              {success}
            </p>
          )}
          <div>
            <button className="btn primary" type="submit" disabled={busy}>
              <Plus size={16} aria-hidden="true" />
              {busy ? "Adding…" : `Add ${label}`}
            </button>
          </div>
        </form>
      </section>
      <section className="card">
        <div className="card-head">
          <h2 className="section-title">
            {isProduct ? "Product list" : "Party list"}
          </h2>
          <span className="badge">{count}</span>
        </div>
        {count === 0 ? (
          <p className="empty">
            {isProduct
              ? "Your products will appear here."
              : "Your customers and suppliers will appear here."}
          </p>
        ) : (
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th scope="col">Name</th>
                  {isProduct ? (
                    <>
                      <th scope="col">Unit</th>
                      <th scope="col">Sale price</th>
                    </>
                  ) : (
                    <th scope="col">Role</th>
                  )}
                  <th scope="col">Aliases</th>
                </tr>
              </thead>
              <tbody>
                {isProduct
                  ? catalog.products.map((product) => (
                      <tr key={product.id}>
                        <th scope="row">{product.name}</th>
                        <td>{product.unit}</td>
                        <td>{money(product.sale_price_paisa)}</td>
                        <td>{product.aliases.join(", ") || "—"}</td>
                      </tr>
                    ))
                  : catalog.parties.map((party) => (
                      <tr key={party.id}>
                        <th scope="row">{party.name}</th>
                        <td>
                          {party.role === "supplier" ? "Supplier" : "Customer"}
                        </td>
                        <td>{party.aliases.join(", ") || "—"}</td>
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

export function Catalogue({
  kind,
  setKind,
  token,
  catalog,
  onChanged,
}: {
  kind: CatalogueKind;
  setKind: (kind: CatalogueKind) => void;
  token: string;
  catalog: Catalog;
  onChanged: () => Promise<void>;
}) {
  return (
    <div className="stack">
      <div
        className="toolbar catalog-tabs"
        role="group"
        aria-label="Catalogue section"
      >
        <button
          className={`btn ${kind === "product" ? "primary" : "secondary"}`}
          aria-pressed={kind === "product"}
          onClick={() => setKind("product")}
        >
          <Package size={16} aria-hidden="true" />
          Products
        </button>
        <button
          className={`btn ${kind === "party" ? "primary" : "secondary"}`}
          aria-pressed={kind === "party"}
          onClick={() => setKind("party")}
        >
          <Users size={16} aria-hidden="true" />
          Customers &amp; suppliers
        </button>
      </div>
      {(["product", "party"] as const).map((section) => (
        <div hidden={kind !== section} key={section}>
          <CataloguePanel
            kind={section}
            token={token}
            catalog={catalog}
            onChanged={onChanged}
          />
        </div>
      ))}
    </div>
  );
}
