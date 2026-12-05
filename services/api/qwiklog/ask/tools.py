"""The Ask agent's read tools: fixed, parameterised SQL over the `ask` views (Phase 4 plan, section 9).

Step 7 builds the core (`Tools.run`) and `find_records`, `balance` and `stock`; step 8 the sales family
(`sales`, `sales_by_day`, `sales_by_customer`, `credit_bills`); steps 9 and 10 add the rest.
Every tool validates its arguments with a strict pydantic model, resolves the refs it was given, reads through
`AskReader` (the Ask role, read-only, one shop) and answers with one line per label (section 2.2). The
`compute_*` functions are the same reads by id, with no refs and no text, for code such as the dashboard.
"""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from typing import Annotated, Literal

import psycopg
from pydantic import BaseModel, ConfigDict, Field, StringConstraints, ValidationError

from qwiklog.ask import format as fmt
from qwiklog.ask.errors import ToolError
from qwiklog.ask.labels import Ref, Session
from qwiklog.ask.periods import Period, resolve
from qwiklog.ask.reader import AskReader
from qwiklog.text import normalize

__all__ = ["Tools", "ToolError", "compute_balance", "compute_credit_bills", "compute_sales", "compute_stock", "find"]

MAX_TEXT = 3000
MAX_STOCK_ROWS = 30
SIMILAR = 0.2
DATABASE_REFUSED = "the database refused this."


class _Args(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


Word = Annotated[str, StringConstraints(min_length=1, max_length=60)]
RefLabel = Annotated[str, StringConstraints(min_length=1, max_length=12)]


class FindRecordsArgs(_Args):
    kind: Literal["product", "party"]
    search_words: list[Word] = Field(min_length=1, max_length=8)


class BalanceArgs(_Args):
    party: RefLabel
    period: Period | None = None


class StockArgs(_Args):
    product: RefLabel | None = None


Measure = Literal["amount", "quantity", "gross_amount", "returned_amount", "returned_quantity"]
Top = Annotated[int, Field(ge=1, le=10)]


class SalesArgs(_Args):
    period: Period
    product: RefLabel | None = None
    measure: Measure = "amount"


class SalesByDayArgs(_Args):
    period: Period
    top: Top = 5


class SalesByCustomerArgs(_Args):
    period: Period
    top: Top = 5


class CreditBillsArgs(_Args):
    period: Period
    party: RefLabel | None = None


# --- reads by id (no refs, no text) ---------------------------------------------------------------------------

def find(reader: AskReader, kind: str, words: list[str]) -> list[dict]:
    """Products, or parties of every role, like the words: exact matches first, then by similarity, at most 8.

    Exact means a word equals the name or an alias after `qwiklog.text.normalize`; similar means
    `public.similarity` of at least 0.2 with the name or an alias."""
    terms = [normalize(word) for word in words if normalize(word)]
    if not terms:
        return []
    if kind == "product":
        source = "SELECT product_id::text AS id, name, unit, 'product' AS role, aliases FROM ask.products"
    else:
        source = "SELECT party_id::text AS id, name, NULL::text AS unit, role, aliases FROM ask.parties"
    rows = reader.rows(
        f"""SELECT * FROM (
                SELECT r.*, (SELECT max(public.similarity(t, lower(x)))
                             FROM unnest(%(terms)s::text[]) t, unnest(array_prepend(r.name, r.aliases)) x) AS score,
                       EXISTS (SELECT 1 FROM unnest(%(terms)s::text[]) t, unnest(array_prepend(r.name, r.aliases)) x
                               WHERE t = lower(x)) AS same
                FROM ({source}) r) s
            WHERE s.score >= %(similar)s OR s.same
            ORDER BY s.same DESC, s.score DESC, s.name, s.id LIMIT 40""",
        {"terms": terms, "similar": SIMILAR})
    wanted = set(terms)
    for row in rows:
        row["exact"] = any(normalize(text) in wanted for text in [row["name"], *(row["aliases"] or [])])
    rows.sort(key=lambda row: (not row["exact"], -float(row["score"] or 0), row["name"], row["id"]))
    return rows[:8]


def compute_balance(reader: AskReader, party_id: str, role: str, end: date) -> int:
    """What a customer owes the shop, or what the shop owes a supplier, through `end`, in paisa."""
    account, sign = ("receivable", 1) if role == "customer" else ("payable", -1)
    (row,) = reader.rows(
        "SELECT COALESCE(SUM(delta_paisa), 0) AS total FROM ask.journal "
        "WHERE account = %s AND party_id = %s::uuid AND business_date <= %s",
        (account, party_id, end))
    return sign * int(row["total"])


def compute_stock(reader: AskReader, product_id: str | None = None) -> list[dict]:
    """Quantity on hand and its value at average cost, per product. With no product, every product with stock or
    value, by name."""
    return reader.rows(
        """SELECT p.product_id::text AS id, p.name, p.unit,
                  COALESCE(SUM(l.stock_delta), 0) AS quantity,
                  COALESCE(SUM(l.stock_value_delta_paisa), 0)::bigint AS value_paisa
           FROM ask.products p LEFT JOIN ask.entry_lines l ON l.product_id = p.product_id
           WHERE %(product)s::uuid IS NULL OR p.product_id = %(product)s::uuid
           GROUP BY p.product_id, p.name, p.unit
           HAVING %(product)s::uuid IS NOT NULL OR COALESCE(SUM(l.stock_delta), 0) <> 0
               OR COALESCE(SUM(l.stock_value_delta_paisa), 0) <> 0
           ORDER BY p.name, p.product_id""",
        {"product": product_id})


_RANGE = "(%(start)s::date IS NULL OR business_date >= %(start)s::date) AND business_date <= %(end)s::date"


def compute_sales(reader: AskReader, start: date | None, end: date, product_id: str | None = None) -> dict:
    """Sales over the days, whole shop (from the journal) or one product (from ask.sale_lines).

    net = gross - returned. Returned goods count whether resalable or damaged. A reversal counts on its own day.
    Amounts are paisa; quantities (one product only) are in the product's unit."""
    span = {"start": start, "end": end, "product": product_id}
    if product_id is None:
        (row,) = reader.rows(
            "SELECT -COALESCE(SUM(delta_paisa) FILTER (WHERE account = 'sales'), 0) AS gross_amount, "
            "COALESCE(SUM(delta_paisa) FILTER (WHERE account = 'sales_returns'), 0) AS returned_amount "
            f"FROM ask.journal WHERE account IN ('sales', 'sales_returns') AND {_RANGE}", span)
        gross, returned = int(row["gross_amount"]), int(row["returned_amount"])
        return {"amount": gross - returned, "gross_amount": gross, "returned_amount": returned}
    (row,) = reader.rows(
        "SELECT COALESCE(SUM(net_paisa), 0) AS amount, "
        "COALESCE(SUM(net_paisa) FILTER (WHERE effect = 'sold'), 0) AS gross_amount, "
        "-COALESCE(SUM(net_paisa) FILTER (WHERE effect = 'returned'), 0) AS returned_amount, "
        "COALESCE(SUM(quantity), 0) AS quantity, "
        "-COALESCE(SUM(quantity) FILTER (WHERE effect = 'returned'), 0) AS returned_quantity "
        f"FROM ask.sale_lines WHERE product_id = %(product)s::uuid AND {_RANGE}", span)
    return {key: (int(value) if key.endswith("amount") else Decimal(value)) for key, value in row.items()}


def compute_sales_by_day(reader: AskReader, start: date | None, end: date, top: int) -> list[dict]:
    """Net sales per business date, best first (a tie goes to the later day)."""
    return reader.rows(
        "SELECT business_date, -SUM(delta_paisa)::bigint AS amount FROM ask.journal "
        f"WHERE account IN ('sales', 'sales_returns') AND {_RANGE} GROUP BY business_date "
        "HAVING SUM(delta_paisa) <> 0 ORDER BY amount DESC, business_date DESC LIMIT %(top)s",
        {"start": start, "end": end, "top": top})


def compute_sales_by_customer(reader: AskReader, start: date | None, end: date, top: int) -> dict:
    """Net sales per named customer, best first, and the net of sales to no named customer."""
    span = {"start": start, "end": end, "top": top}
    rows = reader.rows(
        "SELECT s.party_id::text AS id, p.name, p.role, SUM(s.net_paisa)::bigint AS amount "
        "FROM ask.sale_lines s JOIN ask.parties p ON p.party_id = s.party_id "
        f"WHERE {_RANGE.replace('business_date', 's.business_date')} "
        "GROUP BY s.party_id, p.name, p.role HAVING SUM(s.net_paisa) <> 0 "
        "ORDER BY amount DESC, p.name, s.party_id LIMIT %(top)s", span)
    (anonymous,) = reader.rows(
        f"SELECT COUNT(*) AS lines FROM ask.sale_lines WHERE party_id IS NULL AND {_RANGE}", span)
    return {"rows": rows, "anonymous": anonymous["lines"] > 0}


def compute_credit_bills(reader: AskReader, start: date | None, end: date, party_id: str | None = None) -> dict:
    """Credit sales bills (a sale with something left unpaid when it was made): their count, total and unpaid
    part. A reversal of one counts against it on the day of the reversal, with the bill's own figures."""
    (row,) = reader.rows(
        f"""SELECT COALESCE(SUM(e.bill_sign), 0) AS bills,
                   COALESCE(SUM(e.bill_sign * b.total_paisa), 0)::bigint AS total,
                   COALESCE(SUM(e.bill_sign * b.due_paisa), 0)::bigint AS unpaid
            FROM ask.entries e
            JOIN ask.entries b ON b.event_id = COALESCE(CASE WHEN e.kind = 'reversal' THEN e.original_event_id END,
                                                        e.event_id)
            WHERE e.bill_kind = 'sale' AND b.kind = 'sale' AND b.due_paisa > 0
              AND (%(party)s::uuid IS NULL OR b.party_id = %(party)s::uuid)
              AND {_RANGE.replace('business_date', 'e.business_date')}""",
        {"start": start, "end": end, "party": party_id})
    return {key: int(value) for key, value in row.items()}


_SHOP_SALES = {
    "amount": ("net sales of the whole shop, less returns", "sales"),
    "gross_amount": ("sales of the whole shop before returns", "sales"),
    "returned_amount": ("goods returned to the whole shop by customers, resalable or damaged", "sales_returns"),
}
_PRODUCT_SALES = {
    "amount": "net sales of {ref}, less returns",
    "quantity": "{ref} sold, less returns",
    "gross_amount": "sales of {ref} before returns",
    "returned_amount": "value of {ref} returned by customers, resalable or damaged",
    "returned_quantity": "{ref} returned by customers, resalable or damaged",
}


# --- the model-facing tools -----------------------------------------------------------------------------------

def _cut(text: str) -> str:
    """At most 3,000 characters, whole lines, and the count of the lines left out."""
    if len(text) <= MAX_TEXT:
        return text
    lines, kept, size = text.split("\n"), [], 0
    for line in lines:
        if size + len(line) + 1 > MAX_TEXT - 30:
            break
        kept.append(line)
        size += len(line) + 1
    return "\n".join(kept + [f"({len(lines) - len(kept)} more not shown)"])


def _invalid(error: ValidationError) -> str:
    problems = []
    for item in error.errors()[:5]:
        where = ".".join(str(part) for part in item["loc"]) or "arguments"
        problems.append(f"{where}: {item['msg']}")
    return "invalid arguments (" + "; ".join(problems) + ")"


class Tools:
    """One question's tools. `run` never raises for a refusal: it returns the text the model reads."""

    def __init__(self, reader: AskReader, today: date, session: Session | None = None):
        self.reader = reader
        self.today = today
        self.session = session or Session(today)
        self._tools = {
            "find_records": (FindRecordsArgs, self.find_records),
            "balance": (BalanceArgs, self.balance),
            "stock": (StockArgs, self.stock),
            "sales": (SalesArgs, self.sales),
            "sales_by_day": (SalesByDayArgs, self.sales_by_day),
            "sales_by_customer": (SalesByCustomerArgs, self.sales_by_customer),
            "credit_bills": (CreditBillsArgs, self.credit_bills),
        }

    @property
    def names(self) -> list[str]:
        return list(self._tools)

    def run(self, name: str, args: dict) -> str:
        ok = False
        try:
            if name not in self._tools:
                raise ToolError(f'unknown tool "{str(name)[:40]}". Use one of: {", ".join(self._tools)}')
            model, method = self._tools[name]
            try:
                parsed = model.model_validate(args)
            except ValidationError as error:
                raise ToolError(_invalid(error)) from None
            text, ok = method(parsed), True
        except ToolError as error:
            text = f"Error: {error}"
        except psycopg.Error:
            text = f"Error: {DATABASE_REFUSED}"     # never the SQL or the database's own words
        text = _cut(text)
        self.session.calls.append({"tool": name, "args": args, "ok": ok, "result": text})
        return text

    def _ref(self, label: str, kinds: tuple[str, ...], what: str) -> Ref:
        ref = self.session.refs.get(label)
        if ref is None:
            raise ToolError(f'unknown reference "{label}". Use a ref a tool returned.')
        if ref.kind not in kinds:
            raise ToolError(f"{label} is a {ref.kind}, not a {what}.")
        return ref

    def _days(self, period: Period):
        span = resolve(period, self.today, self.session.date_values())
        if not span.flow:
            raise ToolError('this needs a period of days, such as "this_week", "on_date" or "all_time"')
        return span

    def _line(self, figure, value_text: str) -> str:
        return f"{figure.label} = {value_text} | {figure.description} | {fmt.span(figure.start, figure.end)}"

    def find_records(self, args: FindRecordsArgs) -> str:
        rows = find(self.reader, args.kind, args.search_words)
        if not rows:
            return "No records like those words."
        lines = []
        for row in rows:
            ref = self.session.ref(row["role"], row["id"], row["name"], unit=row["unit"], exact=row["exact"])
            detail = [row["role"]] + ([row["unit"]] if row["unit"] else []) + (["exact match"] if row["exact"] else [])
            lines.append(f"{ref.label}: {row['name']} ({', '.join(detail)})")
        return "\n".join(lines)

    def balance(self, args: BalanceArgs) -> str:
        ref = self._ref(args.party, ("customer", "supplier"), "customer or supplier")
        span = resolve(args.period or Period(kind="now"), self.today, self.session.date_values())
        if span.flow:
            raise ToolError('a balance is at a day: use the period "now" or "as_of_date"')
        value = compute_balance(self.reader, ref.id, ref.kind, span.end)
        if ref.kind == "customer":
            account, description = "receivable", f"what {{{ref.label}}} owes the shop"
        else:
            account, description = "payable", f"what the shop owes {{{ref.label}}}"
        figure = self.session.figure(
            value, "paisa", description, start=None, end=span.end, tool="balance",
            args=args.model_dump(mode="json"),
            entries={"account": account, "party_id": ref.id, "end": span.end.isoformat()})
        return f"{figure.label} = {fmt.money(value)} | {description} | {fmt.span(None, span.end)}"

    def stock(self, args: StockArgs) -> str:
        ref = self._ref(args.product, ("product",), "product") if args.product else None
        rows = compute_stock(self.reader, ref.id if ref else None)
        if not rows:
            return "No product has stock."
        lines = []
        through = fmt.span(None, self.today)
        for row in rows[:MAX_STOCK_ROWS]:
            item = ref or self.session.ref("product", row["id"], row["name"], unit=row["unit"])
            if ref is None:
                lines.append(f"{item.label}: {row['name']} (product, {row['unit']})")
            quantity = Decimal(row["quantity"])
            amount = self.session.figure(
                quantity, row["unit"], f"{{{item.label}}} in stock now", start=None, end=self.today, tool="stock",
                args=args.model_dump(mode="json"), entries={"product_id": item.id})
            value = self.session.figure(
                int(row["value_paisa"]), "paisa", f"value of {{{item.label}}} in stock, at average cost",
                start=None, end=self.today, tool="stock", args=args.model_dump(mode="json"),
                entries={"product_id": item.id})
            lines.append(f"{amount.label} = {fmt.quantity(quantity, row['unit'])} | {amount.description} | {through}")
            lines.append(f"{value.label} = {fmt.money(value.value)} | {value.description} | {through}")
        if len(rows) > MAX_STOCK_ROWS:
            lines.append(f"({len(rows) - MAX_STOCK_ROWS} more not shown)")
        return "\n".join(lines)

    def sales(self, args: SalesArgs) -> str:
        span = self._days(args.period)
        ref = self._ref(args.product, ("product",), "product") if args.product else None
        if ref is None and args.measure in ("quantity", "returned_quantity"):
            raise ToolError("a quantity needs a product: pass a product ref from find_records")
        figures = compute_sales(self.reader, span.start, span.end, ref.id if ref else None)
        value = figures[args.measure]
        dates = {"start": span.start.isoformat() if span.start else None, "end": span.end.isoformat()}
        if ref is None:
            description, account = _SHOP_SALES[args.measure]
            unit, text, entries = "paisa", fmt.money(value), {"account": account, **dates}
        else:
            description = _PRODUCT_SALES[args.measure].format(ref="{" + ref.label + "}")
            entries = {"product_id": ref.id, **dates}
            if args.measure.endswith("quantity"):
                unit, text = ref.unit or "", fmt.quantity(value, ref.unit or "")
            else:
                unit, text = "paisa", fmt.money(value)
        figure = self.session.figure(value, unit, description, start=span.start, end=span.end, tool="sales",
                                     args=args.model_dump(mode="json"), entries=entries)
        return self._line(figure, text)

    def sales_by_day(self, args: SalesByDayArgs) -> str:
        span = self._days(args.period)
        rows = compute_sales_by_day(self.reader, span.start, span.end, args.top)
        if not rows:
            return "No sales on those days."
        lines = []
        for rank, row in enumerate(rows):
            words = "the day with the best sales" if rank == 0 else "the day with the next best sales"
            day = self.session.date(row["business_date"], words)
            figure = self.session.figure(
                int(row["amount"]), "paisa", f"net sales on {{{day.label}}}", start=day.value, end=day.value,
                tool="sales_by_day", args=args.model_dump(mode="json"),
                entries={"account": "sales", "start": day.value.isoformat(), "end": day.value.isoformat()})
            lines.append(f"{day.label} = {day.value.isoformat()} | {day.description}")
            lines.append(self._line(figure, fmt.money(figure.value)))
        return "\n".join(lines)

    def sales_by_customer(self, args: SalesByCustomerArgs) -> str:
        span = self._days(args.period)
        found = compute_sales_by_customer(self.reader, span.start, span.end, args.top)
        lines = []
        for row in found["rows"]:
            ref = self.session.ref(row["role"], row["id"], row["name"])
            figure = self.session.figure(
                int(row["amount"]), "paisa", f"net sales to {{{ref.label}}}, less returns", start=span.start,
                end=span.end, tool="sales_by_customer", args=args.model_dump(mode="json"),
                entries={"party_id": ref.id, "kind": "sale",
                         "start": span.start.isoformat() if span.start else None, "end": span.end.isoformat()})
            lines.append(f"{ref.label}: {row['name']} ({row['role']})")
            lines.append(self._line(figure, fmt.money(figure.value)))
        if not lines:
            lines.append("No sales to a named customer on those days.")
        if found["anonymous"]:
            lines.append("Sales with no named customer are not listed.")
        return "\n".join(lines)

    def credit_bills(self, args: CreditBillsArgs) -> str:
        span = self._days(args.period)
        ref = self._ref(args.party, ("customer",), "customer") if args.party else None
        bills = compute_credit_bills(self.reader, span.start, span.end, ref.id if ref else None)
        whose = f" to {{{ref.label}}}" if ref else ""
        common = {"start": span.start, "end": span.end, "tool": "credit_bills", "args": args.model_dump(mode="json"),
                  "entries": {"kind": "sale", "party_id": ref.id if ref else None,
                              "start": span.start.isoformat() if span.start else None, "end": span.end.isoformat()}}
        count = self.session.figure(bills["bills"], "count", f"credit sales bills{whose}", **common)
        total = self.session.figure(bills["total"], "paisa", f"total of those credit sales bills{whose}", **common)
        unpaid = self.session.figure(bills["unpaid"], "paisa",
                                     f"unpaid part (udhaar) of those bills{whose} when they were made", **common)
        return "\n".join([self._line(count, fmt.count(count.value)), self._line(total, fmt.money(total.value)),
                          self._line(unpaid, fmt.money(unpaid.value))])
