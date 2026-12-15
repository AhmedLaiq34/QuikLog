"use client";

import { useRef, useState } from "react";
import {
  ArrowRight,
  Check,
  CircleCheck,
  FilePenLine,
  ListChecks,
  Plus,
  ReceiptText,
  RotateCcw,
  Save,
  Trash2,
} from "lucide-react";
import {
  api,
  ApiError,
  fromPkr,
  money,
  sendJson,
  tenderLabel,
  toPkr,
  type Bundle,
  type Catalog,
  type Draft,
  type Payload,
  type Receipt,
  type Spoken,
  type SpokenQuantity,
} from "../lib/api";
import AudioCapture from "./AudioCapture";
import { confirmRequest, ownReceipt } from "../lib/correction";
import { StockChange } from "./EntryReview";
import { ReceiptButton } from "./Receipt";

interface Props {
  token: string;
  catalog: Catalog;
  onPosted: () => void;
  onOpenCatalogue?: () => void; // absent where leaving the draft is not possible, as in a correction
}

type EditableLine = {
  product: string;
  quantity: string;
  price: string;
  quotedUnit?: string;
  priceSource?: "catalogue";
  spokenPrice?: Spoken;
  spokenQuantity?: SpokenQuantity;
  choices?: string[];
  roleNote?: string;
};
type EditableFields = {
  kind: Payload["kind"];
  party: string;
  partyChoices?: string[];
  cash: string;
  bank: string;
  wallet: string;
  discount: string;
  lines: EditableLine[];
  paidSource?: "total"; // the cash was filled in from the total, because the words say cash
  spokenPaid?: Spoken;
  spokenDiscount?: Spoken;
};

// A number said in words is never filled in by itself: what was read from it is offered.
// Two offers mean the number reader and the review differ.
function SaidInWords({
  said,
  readings,
  money,
  value,
  disabled,
  onUse,
}: {
  said: { words: string; reason?: string };
  readings: string[];
  money?: boolean;
  value: string;
  disabled?: boolean;
  onUse: (reading: string) => void;
}) {
  const offers = Array.from(new Set(readings.filter(Boolean)));
  const unit = money ? "PKR " : "";
  return (
    <small>
      You said “{said.words}”.{" "}
      {offers.length === 0 ? (
        `Type the ${money ? "amount" : "quantity"}.`
      ) : offers.length === 1 && value === offers[0] ? (
        `Read as ${unit}${value}.`
      ) : (
        offers.map((offer, i) => (
          <button
            key={offer}
            type="button"
            className={`btn ${value === offer ? "primary" : "quiet"}`}
            aria-pressed={offers.length > 1 ? value === offer : undefined}
            disabled={disabled}
            onClick={() => onUse(offer)}
          >
            {i ? "or" : "Use"} {unit}{offer}
          </button>
        ))
      )}
      {said.reason && <span className="reason" dir="auto">{said.reason}</span>}
    </small>
  );
}

const amounts = (said: Spoken) => [toPkr(said.paisa), toPkr(said.other_paisa ?? null)];

// The records offered when the model could not choose. The dropdown still lists every record.
function Offered({
  label,
  ids,
  records,
  selected,
  disabled,
  onChoose,
}: {
  label: string;
  ids?: string[];
  records: { id: string; name: string }[];
  selected: string;
  disabled?: boolean;
  onChoose: (id: string) => void;
}) {
  const offered = records.filter((record) => ids?.includes(record.id));
  if (!offered.length) return null;
  return (
    <div className="offered" role="group" aria-label={label}>
      <small>Which one?</small>
      {offered.map((record) => (
        <button
          key={record.id}
          type="button"
          className={`btn ${selected === record.id ? "primary" : "secondary"}`}
          aria-pressed={selected === record.id}
          disabled={disabled}
          // Choosing the chosen record again must not clear its price, as the dropdown would not.
          onClick={() => selected === record.id || onChoose(record.id)}
        >
          {record.name}
        </button>
      ))}
    </div>
  );
}

function toFields(payload: Payload): EditableFields {
  const paid = (tender: string) => payload.payments?.find((p) => p.tender === tender)?.amount_paisa ?? null;
  return {
    kind: payload.kind,
    party: payload.party_id ?? "",
    partyChoices: payload.party_choices,
    cash: toPkr(payload.payments ? paid("cash") : payload.paid_paisa),
    bank: toPkr(paid("bank")),
    wallet: toPkr(paid("wallet")),
    discount: toPkr(payload.discount_paisa),
    lines: payload.lines.map((line) => ({
      product: line.product_id ?? "",
      quantity: line.quantity ?? "",
      price: toPkr(line.unit_price_paisa),
      quotedUnit: line.quoted_unit,
      priceSource: line.price_source,
      spokenPrice: line.spoken_price,
      spokenQuantity: line.spoken_quantity,
      choices: line.choices,
      roleNote: line.role_note,
    })),
    paidSource: payload.paid_source,
    spokenPaid: payload.spoken_paid,
    spokenDiscount: payload.spoken_discount,
  };
}

function readPkr(value: string, label: string) {
  if (value.trim() === "") return null;
  const paisa = fromPkr(value);
  if (paisa === null || !Number.isSafeInteger(paisa) || paisa < 0) {
    throw new Error(`Enter ${label} in PKR with up to two decimal places.`);
  }
  return paisa;
}

function lineAmount({ quantity, price }: EditableLine) {
  const paisa = fromPkr(price);
  if (
    paisa === null ||
    !Number.isSafeInteger(paisa) ||
    paisa < 0 ||
    !/^(?:\d{1,12}(?:\.\d{1,6})?|\.\d{1,6})$/.test(quantity)
  )
    return null;
  const [whole, fraction = ""] = quantity.split(".");
  const scale = BigInt(10) ** BigInt(fraction.length);
  const exact = BigInt((whole || "0") + fraction) * BigInt(paisa);
  const rounded = Number((BigInt(2) * exact + scale) / (BigInt(2) * scale));
  return Number.isSafeInteger(rounded) ? rounded : null;
}

function errorText(cause: unknown) {
  return cause instanceof Error
    ? cause.message
    : "The request failed. Try again.";
}

// Saved before an approval is sent, as payments do, so a reply lost in transit is not a lost draft.
// One approval can be unresolved at a time: the card is locked until it is settled.
const checkpoint = "enterlogue.pending-entry";
type Pending = { draft: Draft; transcript: string; bundle?: Bundle };

function readPending(catalog: Catalog): Pending | null {
  try {
    const data: Pending | null = JSON.parse(sessionStorage.getItem(checkpoint) || "null");
    // Product IDs are unique to a shop, so another shop's pending entry is never shown here.
    const ours = data?.draft?.payload?.lines?.every((line) =>
      catalog.products.some((product) => product.id === line.product_id),
    );
    return ours ? data : null;
  } catch {
    return null;
  }
}

function clearPending() {
  try {
    sessionStorage.removeItem(checkpoint);
  } catch {
    // Storage is unavailable, so nothing was saved.
  }
}

function Source({ title, value }: { title: string; value: string }) {
  return (
    <div className="source-text">
      <strong>{title}</strong>
      <p
        dir="auto"
        style={{ whiteSpace: "pre-wrap", overflowWrap: "anywhere" }}
      >
        {value}
      </p>
    </div>
  );
}

export function Review({
  token,
  catalog,
  onPosted,
  onOpenCatalogue,
  initial,
  transcript,
  onNew,
  recovered,
  bundle,
}: Props & {
  initial: Draft;
  transcript: string;
  onNew: () => void;
  recovered: boolean;
  bundle?: Bundle; // the draft replaces an entry: approving it posts that entry's reversal too
}) {
  const [draft, setDraft] = useState(initial);
  const [fields, setFields] = useState(() => toFields(initial.payload));
  const [resolved, setResolved] = useState<string[]>([]);
  const [receipt, setReceipt] = useState<(Receipt & { reversal_event_id?: string }) | null>(null);
  const [busy, setBusy] = useState<"save" | "post" | null>(null);
  const [error, setError] = useState("");
  const [info, setInfo] = useState("");
  // An approval was sent and its outcome is unknown, so the draft must not change.
  const [unresolved, setUnresolved] = useState(recovered);
  const [reloaded, setReloaded] = useState(recovered);
  const lock = useRef(false);
  const frozen = !!busy || unresolved;
  const issues = Array.from(
    new Set([...draft.payload.issues, ...draft.issues]),
  );
  const changed =
    JSON.stringify(fields) !== JSON.stringify(toFields(draft.payload));
  const dirty = changed || resolved.length > 0;
  const role =
    fields.kind === "sale"
      ? "customer"
      : fields.kind === "purchase"
        ? "supplier"
        : null;
  const eligibleParties = catalog.parties.filter(
    (p) => !role || p.role === role || p.id === fields.party,
  );

  function edit(patch: Partial<EditableFields>) {
    // A total filled in as cash no longer holds once the cash, discount or items change.
    setFields((current) => {
      const retotal = "discount" in patch || "lines" in patch;
      const split = "bank" in patch || "wallet" in patch;
      return {
        ...current,
        // The filled-in amount itself is wrong once the total changes or part is paid another way, so it is cleared.
        ...(current.paidSource && (retotal || split) && { cash: "" }),
        ...((retotal || split || "cash" in patch) && { paidSource: undefined }),
        ...patch,
      };
    });
    setInfo("");
    setError("");
  }

  function editLine(index: number, patch: Partial<EditableLine>) {
    edit({
      lines: fields.lines.map((line, i) =>
        i === index ? { ...line, ...patch } : line,
      ),
    });
  }

  function chooseProduct(index: number, id: string) {
    const next = catalog.products.find((p) => p.id === id);
    const current = fields.lines[index];
    // Another product's catalogue price must not carry over.
    const line = current.priceSource ? { ...current, price: "", priceSource: undefined } : current;
    const previous = catalog.products.find((p) => p.id === line.product);
    const basis = line.quotedUnit || previous?.base_unit || previous?.unit;
    const unit = next?.base_unit || next?.unit;
    if (unit && basis && unit.trim().toLowerCase() !== basis.trim().toLowerCase()) {
      editLine(index, { product: id, quantity: "", price: "", quotedUnit: undefined, priceSource: undefined, spokenPrice: undefined, spokenQuantity: undefined });
      setInfo(`This item is stocked by ${next?.unit}. Enter its quantity and price in that unit.`);
      return;
    }
    if (!next && previous && !line.quotedUnit) {
      editLine(index, { product: "", quantity: "", price: "", priceSource: undefined });
      return;
    }
    editLine(index, { product: id, price: line.price, priceSource: line.priceSource });
  }

  async function save() {
    if (lock.current || !dirty) return;
    lock.current = true;
    setBusy("save");
    setError("");
    setInfo("");
    try {
      const discount = readPkr(fields.discount, "the invoice discount");
      if (discount === null)
        throw new Error(
          "Enter an invoice discount in PKR, or zero for no discount.",
        );
      const cash = readPkr(fields.cash, "the cash amount");
      const bank = readPkr(fields.bank, "the bank amount");
      const wallet = readPkr(fields.wallet, "the wallet amount");
      // A bank or wallet row means the payments are sent, and the paid amount is what they add up to.
      const split = bank !== null || wallet !== null;
      const payments = split
        ? ([["cash", cash], ["bank", bank], ["wallet", wallet]] as const).flatMap(([tender, amount_paisa]) =>
            amount_paisa === null ? [] : [{ tender, amount_paisa }],
          )
        : undefined;
      const payload: Payload = {
        kind: fields.kind,
        party_id: fields.party || null,
        party_choices: fields.partyChoices,
        paid_paisa: payments ? payments.reduce((sum, p) => sum + p.amount_paisa, 0) : cash,
        payments,
        discount_paisa: discount,
        issues: issues.filter((issue) => !resolved.includes(issue)),
        paid_source: split ? undefined : fields.paidSource,
        spoken_paid: fields.spokenPaid,
        spoken_discount: fields.spokenDiscount,
        lines: fields.lines.map((line, i) => ({
          quoted_unit: line.quotedUnit,
          price_source: line.priceSource,
          spoken_price: line.spokenPrice,
          spoken_quantity: line.spokenQuantity,
          choices: line.choices,
          role_note: line.roleNote,
          product_id: line.product || null,
          quantity: line.quantity.trim() || null,
          unit_price_paisa: readPkr(
            line.price,
            `the unit price for line ${i + 1}`,
          ),
        })),
      };
      const next = await api<Draft>(
        token,
        `/api/drafts/${draft.id}`,
        sendJson("PUT", { version: draft.version, payload }),
      );
      setDraft(next);
      setFields(toFields(next.payload));
      setResolved([]);
      setInfo(`Revision ${next.version} saved.`);
    } catch (cause) {
      setError(errorText(cause));
    } finally {
      lock.current = false;
      setBusy(null);
    }
  }

  async function post() {
    if (
      lock.current ||
      dirty ||
      issues.length ||
      draft.total_paisa === null ||
      draft.due_paisa === null
    )
      return;
    lock.current = true;
    setBusy("post");
    setError("");
    setInfo("");
    let savedForReload = true;
    if (!receipt) {
      try {
        sessionStorage.setItem(checkpoint, JSON.stringify({ draft, transcript, bundle }));
      } catch {
        savedForReload = false;
      }
    }
    try {
      const { path, body } = confirmRequest(draft, bundle);
      const result = ownReceipt(await api<Receipt>(token, path, sendJson("POST", body)), bundle);
      if (receipt && receipt.event_id !== result.event_id)
        throw new Error(
          "The receipt has a different event ID. Check the ledger before continuing.",
        );
      setReceipt(result);
      setUnresolved(false);
      clearPending();
      if (receipt) setInfo("Confirmed the same posted receipt.");
      else onPosted();
    } catch (cause) {
      if (receipt) {
        setError("This entry was already posted. Could not recheck its receipt. " + errorText(cause));
      } else if (cause instanceof ApiError && [404, 409, 422].includes(cause.status)) {
        // The service refused it, so nothing was posted and the draft can be changed again.
        setUnresolved(false);
        setReloaded(false);
        clearPending();
        setError(errorText(cause));
      } else {
        setUnresolved(true);
        setError(
          "The approval is unresolved. Retry it to get the receipt; it cannot post twice. " +
            (savedForReload ? "" : "Keep this tab open. Browser storage is unavailable for reload recovery. ") +
            errorText(cause),
        );
      }
    } finally {
      lock.current = false;
      setBusy(null);
    }
  }

  if (receipt)
    return (
      <section className="card stack" aria-label="Posted receipt">
        <div className="card-head">
          <div>
            <p className="eyebrow">Posted receipt</p>
            <h2 className="section-title">
              {draft.payload.kind === "purchase" ? "Purchase" : "Sale"} recorded
            </h2>
          </div>
          <CircleCheck size={25} aria-hidden />
        </div>
        <dl className="capture-totals">
          <div>
            <dt>Total</dt>
            <dd>{money(receipt.total_paisa)}</dd>
          </div>
          {(draft.payload.payments ?? [{ tender: "cash" as const, amount_paisa: draft.payload.paid_paisa ?? 0 }]).map(
            (p) => (
              <div key={p.tender}>
                <dt>{tenderLabel(p.tender)}</dt>
                <dd>{money(p.amount_paisa)}</dd>
              </div>
            ),
          )}
          <div>
            <dt>Amount due</dt>
            <dd>{money(receipt.due_paisa)}</dd>
          </div>
        </dl>
        <div className="source-text">
          <strong>Ledger event ID</strong>
          <p className="receipt-id">{receipt.event_id}</p>
        </div>
        {receipt.reversal_event_id && (
          <p>
            Reversal of the entry it replaces: <ReceiptButton token={token} eventId={receipt.reversal_event_id} />
          </p>
        )}
        <Source
          title={transcript ? "Original transcript" : "Original entry"}
          value={transcript || draft.text}
        />
        {transcript && transcript !== draft.text && (
          <Source title="Reviewed entry text" value={draft.text} />
        )}
        {info && (
          <p className="notice" role="status">
            {info}
          </p>
        )}
        {error && (
          <p className="error" role="alert">
            {error}
          </p>
        )}
        <div className="toolbar">
          <button className="btn primary" disabled={!!busy} onClick={onNew}>
            <Plus size={16} aria-hidden /> Start new entry
          </button>
          <button className="btn secondary" disabled={!!busy} onClick={post}>
            <RotateCcw size={15} aria-hidden />
            {busy ? "Checking…" : "Retry confirmation"}
          </button>
        </div>
      </section>
    );

  return (
    <section className="card stack">
      <div className="card-head">
        <div>
          <p className="eyebrow">Entry review</p>
          <h2 className="section-title">Review draft</h2>
        </div>
        <span className="badge">Revision {draft.version}</span>
      </div>
      {reloaded && (
        <p className="notice" role="status">
          An approval of this entry may not have finished. Check it before entering it again.
        </p>
      )}
      <Source
        title={transcript ? "Original transcript" : "Original entry"}
        value={transcript || draft.text}
      />
      {transcript && transcript !== draft.text && (
        <Source title="Reviewed entry text" value={draft.text} />
      )}
      <div className="fields">
        <label className="field">
          Transaction type
          <select
            aria-label="Transaction type"
            disabled={frozen}
            value={fields.kind ?? ""}
            onChange={(e) =>
              edit({
                kind:
                  e.target.value === "sale" || e.target.value === "purchase"
                    ? e.target.value
                    : null,
                // A catalogue sale price does not belong to another kind of entry.
                ...(fields.lines.some((line) => line.priceSource) && {
                  lines: fields.lines.map((line) =>
                    line.priceSource ? { ...line, price: "", priceSource: undefined } : line,
                  ),
                }),
              })
            }
          >
            <option value="">Choose type</option>
            <option value="sale">Sale</option>
            <option value="purchase">Purchase</option>
          </select>
        </label>
        <div>
          <label className="field">
            {role === "customer"
              ? "Customer"
              : role === "supplier"
                ? "Supplier"
                : "Party"}
            <select
              aria-label={
                role === "customer"
                  ? "Customer"
                  : role === "supplier"
                    ? "Supplier"
                    : "Party"
              }
              disabled={frozen}
              value={fields.party}
              onChange={(e) => edit({ party: e.target.value })}
            >
              <option value="">Choose an account (optional for cash)</option>
              {eligibleParties.map((p) => (
                <option key={p.id} value={p.id}>
                  {p.name}
                  {role && p.role !== role ? ` (${p.role})` : ""}
                </option>
              ))}
            </select>
          </label>
          <Offered
            label="Offered accounts"
            ids={fields.partyChoices}
            records={eligibleParties}
            selected={fields.party}
            disabled={frozen}
            onChoose={(party) => edit({ party })}
          />
        </div>
      </div>
      <div className="capture-lines stack">
        {fields.lines.map((line, i) => {
          const product = catalog.products.find((p) => p.id === line.product);
          const unit = product?.unit || line.quotedUnit;
          return (
            <fieldset className="capture-line" key={i} disabled={frozen}>
              <legend>Item {i + 1}</legend>
              <div>
                <label className="field">
                  Product
                  <select
                    aria-label="Product"
                    value={line.product}
                    onChange={(e) => chooseProduct(i, e.target.value)}
                  >
                    <option value="">Choose a product</option>
                    {catalog.products.map((p) => (
                      <option key={p.id} value={p.id}>
                        {p.name} ({p.unit})
                      </option>
                    ))}
                  </select>
                </label>
                <Offered
                  label="Offered products"
                  ids={line.choices}
                  records={catalog.products}
                  selected={line.product}
                  onChoose={(id) => chooseProduct(i, id)}
                />
              </div>
              <div className="fields">
                <div>
                  <label className="field">
                    Quantity{unit && ` (${unit})`}
                    <input
                      inputMode="decimal"
                      value={line.quantity}
                      onChange={(e) => editLine(i, { quantity: e.target.value })}
                    />
                  </label>
                  {line.spokenQuantity && (
                    <SaidInWords
                      said={line.spokenQuantity}
                      readings={[line.spokenQuantity.value ?? "", line.spokenQuantity.other ?? ""]}
                      value={line.quantity}
                      onUse={(quantity) => editLine(i, { quantity })}
                    />
                  )}
                </div>
                <div>
                  <label className="field">
                    Unit price (PKR){unit && ` per ${unit}`}
                    <input
                      inputMode="decimal"
                      value={line.price}
                      onChange={(e) => editLine(i, { price: e.target.value, priceSource: undefined })}
                    />
                  </label>
                  {line.priceSource && <small>Catalogue price. The words gave none.</small>}
                  {line.spokenPrice && (
                    <SaidInWords
                      money
                      said={line.spokenPrice}
                      readings={amounts(line.spokenPrice)}
                      value={line.price}
                      onUse={(price) => editLine(i, { price, priceSource: undefined })}
                    />
                  )}
                  {line.roleNote && <small dir="auto">{line.roleNote}</small>}
                </div>
              </div>
              <div className="toolbar">
                <span>
                  Line amount <strong>{money(lineAmount(line))}</strong>
                </span>
                <button
                  className="btn quiet"
                  aria-label={`Remove item ${i + 1}`}
                  onClick={() =>
                    edit({
                      lines: fields.lines.filter((_, index) => index !== i),
                    })
                  }
                >
                  <Trash2 size={15} aria-hidden /> Remove
                </button>
              </div>
            </fieldset>
          );
        })}
        <div className="toolbar">
          {onOpenCatalogue && fields.lines.some((line) => !line.product) && (
            <button type="button" className="btn secondary" disabled={frozen} onClick={onOpenCatalogue}>
              Add a missing product to catalogue
            </button>
          )}
          <button
            className="btn secondary"
            disabled={frozen || fields.lines.length >= 100}
            onClick={() =>
              edit({
                lines: [
                  ...fields.lines,
                  { product: "", quantity: "", price: "" },
                ],
              })
            }
          >
            <Plus size={15} aria-hidden /> Add item
          </button>
        </div>
      </div>
      <div className="fields">
        <label className="field">
          Invoice discount (PKR)
          <input
            inputMode="decimal"
            disabled={frozen}
            value={fields.discount}
            onChange={(e) => edit({ discount: e.target.value })}
          />
        </label>
        {fields.spokenDiscount && (
          <SaidInWords
            money
            said={fields.spokenDiscount}
            readings={amounts(fields.spokenDiscount)}
            value={fields.discount}
            disabled={frozen}
            onUse={(discount) => edit({ discount })}
          />
        )}
        <div>
          <label className="field">
            Cash {fields.kind === "sale" ? "received" : "paid"} (PKR)
            <input
              inputMode="decimal"
              disabled={frozen}
              value={fields.cash}
              onChange={(e) => edit({ cash: e.target.value })}
              placeholder="Enter 0 for credit"
            />
          </label>
          {fields.paidSource && <small>The invoice total, filled in because your words say cash.</small>}
          {fields.spokenPaid && (
            <SaidInWords
              money
              said={fields.spokenPaid}
              readings={amounts(fields.spokenPaid)}
              value={fields.cash}
              disabled={frozen}
              onUse={(cash) => edit({ cash })}
            />
          )}
        </div>
        {(["bank", "wallet"] as const).map((tender) => (
          <label className="field" key={tender}>
            {tenderLabel(tender)} {fields.kind === "sale" ? "received" : "paid"} (PKR)
            <input
              inputMode="decimal"
              disabled={frozen}
              value={fields[tender]}
              onChange={(e) => edit({ [tender]: e.target.value })}
            />
          </label>
        ))}
      </div>
      {issues.length > 0 && (
        <div className="capture-issues notice">
          <strong>
            <ListChecks size={16} aria-hidden /> Resolve before posting
          </strong>
          <p>Correct the fields, then check each issue you have resolved.</p>
          {issues.map((issue) => (
            <label key={issue}>
              <input
                type="checkbox"
                disabled={frozen}
                checked={resolved.includes(issue)}
                onChange={(e) => {
                  setResolved(
                    e.target.checked
                      ? [...resolved, issue]
                      : resolved.filter((item) => item !== issue),
                  );
                  setInfo("");
                }}
              />{" "}
              {issue}
            </label>
          ))}
        </div>
      )}
      {dirty ? (
        <p className="notice" role="status">
          Save your changes to review the revised total and amount due.
        </p>
      ) : (
        <>
          <dl className="capture-totals">
            <div>
              <dt>Invoice total</dt>
              <dd>{money(draft.total_paisa)}</dd>
            </div>
            <div>
              <dt>
                {fields.kind === "purchase"
                  ? "Owed to supplier"
                  : fields.kind === "sale"
                    ? "Due from customer"
                    : "Amount due"}
              </dt>
              <dd>{money(draft.due_paisa)}</dd>
            </div>
          </dl>
          <StockChange stock={draft.effects?.stock ?? []} />
        </>
      )}
      {info && (
        <p className="notice" role="status">
          {info}
        </p>
      )}
      {error && (
        <p className="error" role="alert">
          {error}
        </p>
      )}
      <div className="toolbar">
        <button
          className={`btn ${dirty ? "primary" : "secondary"}`}
          disabled={frozen || !dirty}
          onClick={save}
        >
          <Save size={16} aria-hidden />
          {busy === "save" ? "Saving…" : "Save revision"}
        </button>
        <button
          className={`btn ${dirty ? "secondary" : "primary"}`}
          disabled={
            !!busy ||
            dirty ||
            !!issues.length ||
            draft.total_paisa === null ||
            draft.due_paisa === null
          }
          onClick={post}
        >
          <Check size={16} aria-hidden />
          {busy === "post"
            ? "Posting…"
            : !unresolved
              ? `Approve revision ${draft.version}`
              : reloaded
                ? "Check this approval"
                : "Retry confirmation"}
        </button>
        <button className="btn quiet" onClick={onNew} disabled={frozen}>
          Leave draft
        </button>
      </div>
    </section>
  );
}

export default function Capture({
  token,
  catalog,
  onPosted,
  onOpenCatalogue,
  active = true,
}: Props & { active?: boolean }) {
  const [pending, setPending] = useState(() => readPending(catalog));
  const [mode, setMode] = useState<"text" | "audio">(pending?.transcript ? "audio" : "text");
  const [typed, setTyped] = useState("");
  const [transcript, setTranscript] = useState(pending?.transcript ?? "");
  const [voiceText, setVoiceText] = useState("");
  const [draft, setDraft] = useState<Draft | null>(pending?.draft ?? null);
  const [audioBusy, setAudioBusy] = useState(false);
  const [creating, setCreating] = useState(false);
  const [error, setError] = useState("");
  const creatingRef = useRef(false);
  const words = mode === "text" ? typed : voiceText;
  const textLabel = mode === "text" ? "Entry text" : "Edit transcript";

  async function create() {
    if (creatingRef.current || audioBusy || !words.trim()) return;
    creatingRef.current = true;
    setCreating(true);
    setError("");
    try {
      const source =
        mode === "audio"
          ? { text: words, original_transcript: transcript }
          : { text: words };
      const next = await api<Draft>(
        token,
        "/api/drafts",
        sendJson("POST", source),
      );
      setDraft(next);
    } catch (cause) {
      setError(errorText(cause));
    } finally {
      setCreating(false);
      creatingRef.current = false;
    }
  }

  function newEntry() {
    setPending(null);
    setDraft(null);
    setTyped("");
    setVoiceText("");
    setTranscript("");
    setError("");
    setMode("text");
  }

  if (draft)
    return (
      <Review
        token={token}
        catalog={catalog}
        onPosted={onPosted}
        onOpenCatalogue={onOpenCatalogue}
        initial={draft}
        transcript={mode === "audio" ? transcript : ""}
        onNew={newEntry}
        recovered={!!pending}
        bundle={pending?.bundle}
      />
    );

  return (
    <section className="card stack">
      <div className="card-head">
        <div>
          <p className="eyebrow">Sales &amp; purchases</p>
          <h2 className="section-title">Record an entry</h2>
        </div>
        <FilePenLine size={23} aria-hidden />
      </div>
      <div className="toolbar" role="group" aria-label="Entry method">
        {(["text", "audio"] as const).map((source) => (
          <button
            key={source}
            className={`btn ${mode === source ? "primary" : "secondary"}`}
            disabled={creating || audioBusy}
            aria-pressed={mode === source}
            onClick={() => {
              setMode(source);
              setError("");
            }}
          >
            {source === "text" ? "Type entry" : "Voice entry"}
          </button>
        ))}
      </div>
      <div hidden={mode !== "audio"}>
        <AudioCapture
          active={active && mode === "audio"}
          token={token}
          disabled={creating}
          onBusy={setAudioBusy}
          onTranscript={(text) => {
            setTranscript(text);
            setVoiceText(text);
            setError("");
          }}
        />
      </div>
      {mode === "audio" && transcript && (
        <Source title="Original transcript" value={transcript} />
      )}
      {(mode === "text" || transcript) && (
        <label className="field">
          {textLabel}
          <textarea
            aria-label={textLabel}
            rows={4}
            dir="auto"
            disabled={creating || audioBusy}
            value={words}
            placeholder="Bought 10 milk bottles at 100 rupees per bottle."
            onChange={(e) =>
              mode === "text"
                ? setTyped(e.target.value)
                : setVoiceText(e.target.value)
            }
          />
        </label>
      )}
      {error && (
        <p className="error" role="alert">
          {error}
        </p>
      )}
      <div>
        <button
          className="btn primary"
          onClick={create}
          disabled={creating || audioBusy || !words.trim()}
        >
          <ReceiptText size={16} aria-hidden />
          {creating ? "Creating draft…" : "Create draft"}
          <ArrowRight size={15} aria-hidden />
        </button>
      </div>
    </section>
  );
}
