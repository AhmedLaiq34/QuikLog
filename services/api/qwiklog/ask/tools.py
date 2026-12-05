"""The Ask agent's read tools: fixed, parameterised SQL over the `ask` views (Phase 4 plan, section 9).

Step 7 builds the core (`Tools.run`) and `find_records`, `balance` and `stock`; steps 8 to 10 add the rest.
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

__all__ = ["Tools", "ToolError", "compute_balance", "compute_stock", "find"]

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
