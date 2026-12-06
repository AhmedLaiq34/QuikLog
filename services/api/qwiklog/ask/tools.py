"""The Ask agent's read tools: fixed, parameterised SQL over the `ask` views (Phase 4 plan, section 9).

Step 7 builds the core (`Tools.run`) and `find_records`, `balance` and `stock`; step 8 the sales family
(`sales`, `sales_by_day`, `sales_by_customer`, `credit_bills`); step 9 the books (`purchases`, `expenses`,
`profit`, `money_in`); step 10 the lists (`ranking`, `party_entries`, `entry_detail`), `difference` and
`finish`; step 11 the guarded SQL search `query` (its figures are u labels, never authoritative).
Step 17 adds `search_help` (help passages as h labels), present only when a help index is set.
Every tool validates its arguments with a strict pydantic model, resolves the refs it was given, reads through
`AskReader` (the Ask role, read-only, one shop) and answers with one line per label (section 2.2). The
`compute_*` functions are the same reads by id, with no refs and no text, for code such as the dashboard.
"""

from __future__ import annotations

import os
from dataclasses import replace
from datetime import date, datetime
from decimal import ROUND_HALF_UP, Decimal
from typing import Annotated, Literal

import psycopg
from pydantic import BaseModel, ConfigDict, Field, StringConstraints, ValidationError

from qwiklog.ask import format as fmt
from qwiklog.ask import help_index
from qwiklog.ask.errors import InvalidStep, SearchUnusable, ToolError
from qwiklog.ask.labels import Ref, Session
from qwiklog.ask.periods import Period, resolve
from qwiklog.ask.reader import AskReader
from qwiklog.ask.sqlguard import exp, guard
from qwiklog.ledger.reports import CATEGORIES, NOTE
from qwiklog.text import normalize

__all__ = ["CATEGORIES", "PROFIT_LINES", "Finish", "InvalidStep", "SearchUnusable", "Tools", "ToolError", "compute_balance",
           "compute_credit_bills", "compute_entry_lines", "compute_expenses", "compute_money_in", "compute_party_entries",
           "compute_profit", "compute_purchases", "compute_ranking", "compute_sales", "compute_stock", "find"]

MAX_TEXT = 3000
MAX_STOCK_ROWS = 30
MAX_SEARCH_ROWS = 20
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


class PurchasesArgs(_Args):
    period: Period
    product: RefLabel | None = None
    party: RefLabel | None = None


class ExpensesArgs(_Args):
    period: Period
    category: Annotated[str, StringConstraints(min_length=1, max_length=40)] | None = None


class ProfitArgs(_Args):
    period: Period


class MoneyInArgs(_Args):
    tender: Literal["cash", "bank", "wallet"]
    period: Period | None = None


RankMeasure = Literal["receivable", "payable", "sales_amount", "sales_quantity", "purchases_amount"]


class RankingArgs(_Args):
    measure: RankMeasure
    period: Period | None = None
    top: Top = 5


EntryKind = Literal["sale", "purchase", "payment", "return", "any"]


class PartyEntriesArgs(_Args):
    party: RefLabel
    kind: EntryKind = "any"
    period: Period | None = None
    last: Top = 5


class EntryDetailArgs(_Args):
    entry: RefLabel


class DifferenceArgs(_Args):
    a: RefLabel
    b: RefLabel


ClarifyText = Annotated[str, StringConstraints(min_length=1, max_length=300)]


class SearchHelpArgs(_Args):
    words: Annotated[str, StringConstraints(min_length=1, max_length=200)]


class QueryArgs(_Args):
    sql: Annotated[str, StringConstraints(min_length=1, max_length=4000)]
    purpose: Annotated[str, StringConstraints(min_length=1, max_length=200)]


class Finish(_Args):
    """The arguments of the tool "finish" (Phase 4 plan, section 2.5). Code turns answered into
    answered_unverified when a figure came from a search."""

    status: Literal["answered", "clarify", "refuse"]
    figures: list[RefLabel] = Field(default_factory=list, max_length=20)
    passages: list[RefLabel] = Field(default_factory=list, max_length=3)
    clarify_question: ClarifyText | None = None
    options: list[RefLabel] = Field(default_factory=list, max_length=10)
    refuse_reason: Literal["change_request", "future", "another_shop", "cannot_know", "unsupported"] | None = None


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


def compute_purchases(reader: AskReader, start: date | None, end: date, product_id: str | None = None,
                      party_id: str | None = None) -> dict:
    """Purchase bill totals before returns, net of reversals, and what went back to suppliers, in paisa.

    A reversal counts against its bill on the day of the reversal, with the bill's own party. With a product,
    the product's purchase lines and its lines returned to suppliers."""
    span = {"start": start, "end": end, "product": product_id, "party": party_id}
    within = _RANGE.replace("business_date", "e.business_date")
    if product_id is None:
        (row,) = reader.rows(
            f"""SELECT COALESCE(SUM(e.bill_sign * b.total_paisa) FILTER (WHERE e.bill_kind = 'purchase'), 0)::bigint
                       AS bought,
                   COALESCE(SUM(CASE WHEN e.kind = 'reversal' THEN -b.total_paisa ELSE b.total_paisa END)
                            FILTER (WHERE b.kind = 'purchase_return'), 0)::bigint AS returned
                FROM ask.entries e
                JOIN ask.entries b ON b.event_id = COALESCE(CASE WHEN e.kind = 'reversal' THEN e.original_event_id END,
                                                            e.event_id)
                WHERE b.kind IN ('purchase', 'purchase_return')
                  AND (%(party)s::uuid IS NULL OR b.party_id = %(party)s::uuid) AND {within}""", span)
    else:
        (row,) = reader.rows(
            f"""SELECT COALESCE(SUM(CASE WHEN l.kind = 'reversal' THEN -l.net_paisa ELSE l.net_paisa END)
                                FILTER (WHERE b.kind = 'purchase'), 0)::bigint AS bought,
                       COALESCE(SUM(CASE WHEN l.kind = 'reversal' THEN -l.net_paisa ELSE l.net_paisa END)
                                FILTER (WHERE b.kind = 'purchase_return'), 0)::bigint AS returned
                FROM ask.entry_lines l
                JOIN ask.entries e ON e.event_id = l.event_id
                JOIN ask.entries b ON b.event_id = COALESCE(CASE WHEN e.kind = 'reversal' THEN e.original_event_id END,
                                                            e.event_id)
                WHERE b.kind IN ('purchase', 'purchase_return') AND l.product_id = %(product)s::uuid
                  AND (%(party)s::uuid IS NULL OR b.party_id = %(party)s::uuid) AND {within}""", span)
    return {key: int(value) for key, value in row.items()}


def compute_expenses(reader: AskReader, start: date | None, end: date) -> dict[str, int]:
    """Paid expenses per category with any spend over the days (net of reversals), in the report's order."""
    rows = reader.rows(
        f"""SELECT category, SUM(delta_paisa)::bigint AS amount FROM ask.journal
            WHERE account = 'operating_expense' AND {_RANGE}
            GROUP BY category HAVING SUM(delta_paisa) <> 0
            ORDER BY array_position(%(order)s::text[], category)""",
        {"start": start, "end": end, "order": list(CATEGORIES)})
    return {row["category"]: int(row["amount"]) for row in rows}


PROFIT_LINES = ("gross_sales", "sales_returns", "net_sales", "cogs", "gross_profit", "expenses", "shrinkage",
                "damage", "purchase_return_variance", "count_gains", "operating_profit")


def compute_profit(reader: AskReader, start: date | None, end: date) -> dict[str, int]:
    """The eleven lines of `ledger.reports.profit`, with the same formulas, from ask.journal."""
    (row,) = reader.rows(
        f"""WITH t AS (
                SELECT -COALESCE(SUM(delta_paisa) FILTER (WHERE account = 'sales'), 0) AS gross_sales,
                       COALESCE(SUM(delta_paisa) FILTER (WHERE account = 'sales_returns'), 0) AS sales_returns,
                       COALESCE(SUM(delta_paisa) FILTER (WHERE account = 'cogs'), 0) AS cogs,
                       COALESCE(SUM(delta_paisa) FILTER (WHERE account = 'operating_expense'), 0) AS expenses,
                       COALESCE(SUM(delta_paisa) FILTER (WHERE account = 'shrinkage'), 0) AS shrinkage,
                       COALESCE(SUM(delta_paisa) FILTER (WHERE account = 'damage'), 0) AS damage,
                       COALESCE(SUM(delta_paisa) FILTER (WHERE account = 'purchase_return_variance'), 0)
                           AS purchase_return_variance,
                       -COALESCE(SUM(delta_paisa) FILTER (WHERE account = 'count_gain'), 0) AS count_gains
                FROM ask.journal WHERE {_RANGE})
            SELECT gross_sales, sales_returns, gross_sales - sales_returns AS net_sales, cogs,
                   gross_sales - sales_returns - cogs AS gross_profit, expenses, shrinkage, damage,
                   purchase_return_variance, count_gains,
                   gross_sales - sales_returns - cogs - expenses - shrinkage - damage - purchase_return_variance
                       + count_gains AS operating_profit
            FROM t""", {"start": start, "end": end})
    return {name: int(row[name]) for name in PROFIT_LINES}


def compute_money_in(reader: AskReader, tender: str, end: date) -> int:
    """The balance of cash, bank or wallet through `end`, in paisa."""
    (row,) = reader.rows(
        "SELECT COALESCE(SUM(delta_paisa), 0)::bigint AS total FROM ask.journal "
        "WHERE account = %s AND business_date <= %s", (tender, end))
    return int(row["total"])


def compute_ranking(reader: AskReader, measure: str, start: date | None, end: date, top: int) -> list[dict]:
    """The top customers, suppliers or products by a measure, best first; zero rows are left out.

    receivable and payable are balances through `end`; the others are flows over the days."""
    span = {"start": start, "end": end, "top": top}
    if measure in ("receivable", "payable"):
        account, sign, role = (("receivable", 1, "customer") if measure == "receivable"
                               else ("payable", -1, "supplier"))
        return reader.rows(
            f"""SELECT p.party_id::text AS id, p.name, p.role, NULL::text AS unit,
                       ({sign} * SUM(j.delta_paisa))::bigint AS value
                FROM ask.journal j JOIN ask.parties p ON p.party_id = j.party_id
                WHERE j.account = '{account}' AND p.role = '{role}' AND j.business_date <= %(end)s::date
                GROUP BY p.party_id, p.name, p.role HAVING SUM(j.delta_paisa) <> 0
                ORDER BY value DESC, p.name, p.party_id LIMIT %(top)s""", span)
    within = _RANGE.replace("business_date", "s.business_date")
    if measure in ("sales_amount", "sales_quantity"):
        column = "net_paisa" if measure == "sales_amount" else "quantity"
        return reader.rows(
            f"""SELECT s.product_id::text AS id, s.product_name AS name, 'product' AS role, s.unit,
                       SUM(s.{column}) AS value
                FROM ask.sale_lines s WHERE {within}
                GROUP BY s.product_id, s.product_name, s.unit HAVING SUM(s.{column}) <> 0
                ORDER BY value DESC, s.product_name, s.product_id LIMIT %(top)s""", span)
    return reader.rows(
        f"""SELECT p.party_id::text AS id, p.name, p.role, NULL::text AS unit,
                   SUM(s.bill_sign * b.total_paisa)::bigint AS value
            FROM ask.entries s
            JOIN ask.entries b ON b.event_id = COALESCE(CASE WHEN s.kind = 'reversal' THEN s.original_event_id END,
                                                        s.event_id)
            JOIN ask.parties p ON p.party_id = b.party_id
            WHERE s.bill_kind = 'purchase' AND {within}
            GROUP BY p.party_id, p.name, p.role HAVING SUM(s.bill_sign * b.total_paisa) <> 0
            ORDER BY value DESC, p.name, p.party_id LIMIT %(top)s""", span)


_ENTRY_KINDS = {
    "sale": ["sale"], "purchase": ["purchase"], "payment": ["customer_receipt", "supplier_payment"],
    "return": ["sales_return", "purchase_return"],
    "any": ["sale", "purchase", "customer_receipt", "supplier_payment", "sales_return", "purchase_return",
            "opening"],
}


def compute_party_entries(reader: AskReader, party_id: str, kind: str, start: date | None, end: date,
                          last: int) -> dict:
    """A party's entries, newest first, leaving out reversed entries and reversals; and every kind it has."""
    span = {"party": party_id, "kinds": _ENTRY_KINDS[kind], "start": start, "end": end, "last": last}
    rows = reader.rows(
        f"""SELECT event_id::text AS id, kind, business_date, total_paisa, paid_paisa, due_paisa, credit_paisa
            FROM ask.entries
            WHERE party_id = %(party)s::uuid AND kind = ANY(%(kinds)s::text[]) AND NOT reversed AND {_RANGE}
            ORDER BY business_date DESC, posting_seq DESC LIMIT %(last)s""", span)
    kinds = reader.rows(
        "SELECT kind FROM ask.entries WHERE party_id = %(party)s::uuid AND kind <> 'reversal' AND NOT reversed "
        "GROUP BY kind ORDER BY min(posting_seq)", span)
    return {"rows": rows, "kinds": [row["kind"] for row in kinds]}


def compute_entry_lines(reader: AskReader, event_id: str) -> list[dict]:
    """One entry's item lines, in order."""
    return reader.rows(
        """SELECT line_no, product_id::text AS product_id, product_name, unit, quantity, net_paisa, condition
           FROM ask.entry_lines WHERE event_id = %s::uuid ORDER BY line_no""", (event_id,))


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


def sql_enabled() -> bool:
    """QWIKLOG_ASK_SQL=0 removes the query tool (Phase 4 plan, section 2.6)."""
    return os.getenv("QWIKLOG_ASK_SQL", "1") != "0"


class Tools:
    """One question's tools. `run` never raises for a refusal: it returns the text the model reads. Only a second
    rejected search raises (SearchUnusable), which ends the question."""

    def __init__(self, reader: AskReader, today: date, session: Session | None = None, *, sql: bool | None = None,
                 help: help_index.HelpIndex | None | bool = None):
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
            "purchases": (PurchasesArgs, self.purchases),
            "expenses": (ExpensesArgs, self.expenses),
            "profit": (ProfitArgs, self.profit),
            "money_in": (MoneyInArgs, self.money_in),
            "ranking": (RankingArgs, self.ranking),
            "party_entries": (PartyEntriesArgs, self.party_entries),
            "entry_detail": (EntryDetailArgs, self.entry_detail),
            "difference": (DifferenceArgs, self.difference),
            "finish": (Finish, self.finish),
        }
        if sql_enabled() if sql is None else sql:
            self._tools["query"] = (QueryArgs, self.query)
        # The help index: the one QWIKLOG_ASK_HELP_INDEX names when not given (False: none). No index, no tool.
        self.help = help_index.current() if help is None else (help or None)
        if self.help is not None:
            self._tools["search_help"] = (SearchHelpArgs, self.search_help)

    @property
    def names(self) -> list[str]:
        return list(self._tools)

    def run(self, name: str, args: dict) -> str:
        ok, ended, invalid = False, None, False
        figures, dates = len(self.session.figures), len(self.session.dates)
        try:
            if name not in self._tools:
                raise InvalidStep(f'unknown tool "{str(name)[:40]}". Use one of: {", ".join(self._tools)}')
            model, method = self._tools[name]
            try:
                parsed = model.model_validate(args)
            except ValidationError as error:
                raise InvalidStep(_invalid(error)) from None
            sources = self._search_labels(parsed.model_dump()) if name not in ("query", "finish") else []
            text, ok = method(parsed), True
            if sources:
                self._from_search(figures, dates, sources)
        except ToolError as error:
            text, invalid = f"Error: {error}", isinstance(error, InvalidStep)
        except SearchUnusable as error:
            text, ended = f"Error: {error}", error
        except psycopg.Error:
            text = f"Error: {DATABASE_REFUSED}"     # never the SQL or the database's own words
        text = _cut(text)
        self.session.calls.append({"tool": name, "args": args, "ok": ok, "invalid": invalid, "result": text})
        if ended is not None:
            raise ended
        return text

    def _search_labels(self, value) -> list[str]:
        """The search refs and dates an argument points at, so that what a fixed tool computes from them is
        marked from_search (Phase 4 plan, section 10.4)."""
        found = []
        if isinstance(value, dict):
            for item in value.values():
                found += self._search_labels(item)
        elif isinstance(value, list):
            for item in value:
                found += self._search_labels(item)
        elif isinstance(value, str):
            label = self.session.refs.get(value) or self.session.dates.get(value)
            if label is not None and label.from_search:
                found.append(value)
        return found

    def _from_search(self, figures: int, dates: int, sources: list[str]) -> None:
        for label in list(self.session.figures)[figures:]:
            figure = self.session.figures[label]
            self.session.figures[label] = replace(figure, from_search=True,
                                                  sources=tuple(dict.fromkeys(figure.sources + tuple(sources))))
        for label in list(self.session.dates)[dates:]:
            self.session.dates[label] = replace(self.session.dates[label], from_search=True)

    def _ref(self, label: str, kinds: tuple[str, ...], what: str) -> Ref:
        ref = self.session.refs.get(label)
        if ref is None:
            raise InvalidStep(f'unknown reference "{label}". Pass the r label a tool returned (such as r1), never a name.')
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

    def _dates(self, span) -> dict:
        return {"start": span.start.isoformat() if span.start else None, "end": span.end.isoformat()}

    def purchases(self, args: PurchasesArgs) -> str:
        span = self._days(args.period)
        item = self._ref(args.product, ("product",), "product") if args.product else None
        party = self._ref(args.party, ("supplier",), "supplier") if args.party else None
        found = compute_purchases(self.reader, span.start, span.end, item.id if item else None,
                                  party.id if party else None)
        what = (f" of {{{item.label}}}" if item else "") + (f" from {{{party.label}}}" if party else "")
        back = (f" of {{{item.label}}}" if item else "") + (f" to {{{party.label}}}" if party else " to suppliers")
        entries = {"kind": "purchase", "product_id": item.id if item else None,
                   "party_id": party.id if party else None, **self._dates(span)}
        common = {"start": span.start, "end": span.end, "tool": "purchases", "args": args.model_dump(mode="json")}
        bought = self.session.figure(found["bought"], "paisa", f"purchases{what}, bill totals before returns",
                                     entries=entries, **common)
        returned = self.session.figure(found["returned"], "paisa", f"goods returned{back}",
                                       entries={**entries, "kind": "purchase_return"}, **common)
        return "\n".join([self._line(bought, fmt.money(bought.value)), self._line(returned, fmt.money(returned.value))])

    def expenses(self, args: ExpensesArgs) -> str:
        span = self._days(args.period)
        if args.category is not None and args.category not in CATEGORIES:
            raise ToolError(f'unknown category "{args.category[:40]}". The shop\'s categories: {", ".join(CATEGORIES)}')
        found = compute_expenses(self.reader, span.start, span.end)
        common = {"start": span.start, "end": span.end, "tool": "expenses", "args": args.model_dump(mode="json")}
        account = {"account": "operating_expense", **self._dates(span)}
        if args.category is not None:
            figure = self.session.figure(found.get(args.category, 0), "paisa", f"{args.category} expenses",
                                         entries={**account, "category": args.category}, **common)
            return self._line(figure, fmt.money(figure.value))
        total = self.session.figure(sum(found.values()), "paisa", "all expenses", entries=account, **common)
        lines = [self._line(total, fmt.money(total.value))]
        for category, amount in found.items():
            figure = self.session.figure(amount, "paisa", f"{category} expenses",
                                         entries={**account, "category": category}, **common)
            lines.append(self._line(figure, fmt.money(figure.value)))
        return "\n".join(lines)

    def profit(self, args: ProfitArgs) -> str:
        span = self._days(args.period)
        found = compute_profit(self.reader, span.start, span.end)
        lines = []
        for name in PROFIT_LINES:
            account = _PROFIT_ACCOUNTS[name]
            entries = {"account": account, **self._dates(span)} if account else None
            figure = self.session.figure(found[name], "paisa", _PROFIT_WORDS[name], start=span.start, end=span.end,
                                         tool="profit", args=args.model_dump(mode="json"), entries=entries)
            lines.append(self._line(figure, fmt.money(figure.value)))
        return "\n".join(lines)

    def money_in(self, args: MoneyInArgs) -> str:
        span = resolve(args.period or Period(kind="now"), self.today, self.session.date_values())
        if span.flow:
            raise ToolError('this gives a balance at a day: use the period "now" or "as_of_date"')
        value = compute_money_in(self.reader, args.tender, span.end)
        figure = self.session.figure(value, "paisa", f"{args.tender} balance", start=None, end=span.end,
                                     tool="money_in", args=args.model_dump(mode="json"),
                                     entries={"account": args.tender, "end": span.end.isoformat()})
        return self._line(figure, fmt.money(value))


    def ranking(self, args: RankingArgs) -> str:
        balance = args.measure in ("receivable", "payable")
        if balance:
            span = resolve(args.period or Period(kind="now"), self.today, self.session.date_values())
            if span.flow:
                raise ToolError('a ranking by balance is at a day: use the period "now" or "as_of_date"')
            start = None
        else:
            span = self._days(args.period or Period(kind="all_time"))
            start = span.start
        rows = compute_ranking(self.reader, args.measure, start, span.end, args.top)
        if not rows:
            return "Nothing to rank on those days."
        lines = []
        for row in rows:
            ref = self.session.ref(row["role"], row["id"], row["name"], unit=row["unit"])
            words, unit, entries = _RANK_WORDS[args.measure], "paisa", None
            if args.measure == "receivable":
                entries = {"account": "receivable", "party_id": ref.id, "end": span.end.isoformat()}
            elif args.measure == "payable":
                entries = {"account": "payable", "party_id": ref.id, "end": span.end.isoformat()}
            elif args.measure == "purchases_amount":
                entries = {"kind": "purchase", "party_id": ref.id, **self._dates(span)}
            else:
                entries = {"product_id": ref.id, **self._dates(span)}
            if args.measure == "sales_quantity":
                value, unit = Decimal(row["value"]), row["unit"] or ""
                text = fmt.quantity(value, unit)
            else:
                value = int(row["value"])
                text = fmt.money(value)
            figure = self.session.figure(value, unit, words.format(ref="{" + ref.label + "}"), start=start,
                                         end=span.end, tool="ranking", args=args.model_dump(mode="json"),
                                         entries=entries)
            detail = row["role"] + (f", {row['unit']}" if row["unit"] else "")
            lines.append(f"{ref.label}: {row['name']} ({detail})")
            lines.append(self._line(figure, text))
        return "\n".join(lines)

    def party_entries(self, args: PartyEntriesArgs) -> str:
        party = self._ref(args.party, ("customer", "supplier"), "customer or supplier")
        span = self._days(args.period or Period(kind="all_time"))
        found = compute_party_entries(self.reader, party.id, args.kind, span.start, span.end, args.last)
        lines = []
        for row in found["rows"]:
            day = row["business_date"]
            entry = self.session.ref("entry", row["id"], f"{row['kind']} of {day.isoformat()}")
            when = self.session.date(day, f"date of {{{entry.label}}}")
            common = {"start": day, "end": day, "tool": "party_entries", "args": args.model_dump(mode="json"),
                      "entries": None}
            total = self.session.figure(int(row["total_paisa"]), "paisa", f"total of {{{entry.label}}}", **common)
            text = f"{entry.label}: {row['kind']} on {{{when.label}}}; total {total.label} = {fmt.money(total.value)}"
            if row["kind"] in ("sale", "purchase"):
                due = self.session.figure(int(row["due_paisa"]), "paisa", f"left unpaid on {{{entry.label}}}",
                                          **common)
                text += f"; left unpaid {due.label} = {fmt.money(due.value)}"
            lines.append(f"{when.label} = {day.isoformat()} | {when.description}")
            lines.append(text)
        if not lines:
            lines.append(f"No {args.kind if args.kind != 'any' else ''} entries for {{{party.label}}} on those days."
                         .replace("No  entries", "No entries"))
        lines.append("Kinds for this party: " + (", ".join(found["kinds"]) or "none"))
        return "\n".join(lines)

    def entry_detail(self, args: EntryDetailArgs) -> str:
        entry = self._ref(args.entry, ("entry",), "entry")
        rows = compute_entry_lines(self.reader, entry.id)
        if not rows:
            return f"{{{entry.label}}} has no item lines."
        lines = []
        for row in rows:
            product = self.session.ref("product", row["product_id"], row["product_name"], unit=row["unit"])
            common = {"start": None, "end": None, "tool": "entry_detail", "args": args.model_dump(mode="json"),
                      "entries": {"product_id": product.id}}
            quantity = self.session.figure(Decimal(row["quantity"]), row["unit"],
                                           f"quantity of {{{product.label}}} on {{{entry.label}}}", **common)
            amount = self.session.figure(int(row["net_paisa"]), "paisa",
                                         f"amount for {{{product.label}}} on {{{entry.label}}}", **common)
            text = (f"{product.label}: {row['product_name']} ({row['unit']}); quantity {quantity.label} = "
                    f"{fmt.quantity(quantity.value, row['unit'])}; amount {amount.label} = {fmt.money(amount.value)}")
            if row["condition"]:
                text += f"; {row['condition']}"
            lines.append(text)
        return "\n".join(lines)

    def rerun(self, label: str):
        """Work out a figure carried from an earlier turn again, with today's date, under its old label. The
        thread carries how a figure was made, never its value (Phase 4 plan, step 13)."""
        carried = self.session.carried.pop(label)
        figures, dates = len(self.session.figures), len(self.session.dates)
        model, method = self._tools[carried.tool]
        try:
            parsed = model.model_validate(carried.args)
        except ValidationError:
            raise ToolError(f"{label} could not be worked out again.") from None
        sources = self._search_labels(parsed.model_dump()) if carried.tool != "query" else []
        method(parsed)
        if sources:
            self._from_search(figures, dates, sources)
        made = list(self.session.figures)[figures:]
        match = next((self.session.figures[made_label] for made_label in made
                      if self.session.figures[made_label].description == carried.description
                      and self.session.figures[made_label].unit == carried.unit), None)
        for made_label in made:
            del self.session.figures[made_label]
        for made_label in list(self.session.dates)[dates:]:
            del self.session.dates[made_label]
        if match is None:
            raise ToolError(f"{label} could not be worked out again.")
        self.session.figures[label] = replace(match, label=label)
        return self.session.figures[label]

    def _figure(self, label: str):
        if label in self.session.carried:
            return self.rerun(label)
        figure = self.session.figures.get(label)
        if figure is None:
            if label in self.session.dates:
                raise ToolError(f"{label} is a date, not a figure.")
            raise InvalidStep(f'unknown figure "{label}". Use an f or u label a tool returned.')
        return figure

    def difference(self, args: DifferenceArgs) -> str:
        a, b = self._figure(args.a), self._figure(args.b)
        if a.unit != b.unit:
            raise ToolError(f"{a.label} and {b.label} are in different units ({a.unit}, {b.unit}).")
        (row,) = self.reader.rows("SELECT %s::numeric - %s::numeric AS value", (str(a.value), str(b.value)))
        value = int(row["value"]) if a.unit in ("paisa", "count") else Decimal(row["value"])
        unchecked = a.unchecked or b.unchecked
        figure = self.session.figure(
            value, a.unit, f"{{{a.label}}} minus {{{b.label}}}", start=None, end=None, tool="difference",
            args=args.model_dump(mode="json"), from_search=a.from_search or b.from_search, unchecked=unchecked)
        if a.unit == "paisa":
            text = fmt.money(value)
        elif a.unit == "count":
            text = fmt.count(value)
        else:
            text = fmt.quantity(value, a.unit)
        return f"{figure.label} = {text} | {figure.description} | " + ("unchecked, from a search" if unchecked else "")

    def finish(self, args: Finish) -> str:
        """Checks the finish against the labels made; the agent loop (step 12) acts on it."""
        known = set(self.session.labels())
        for label in [*args.figures, *args.options]:
            if label not in known:
                raise InvalidStep(f'unknown label "{label}". Use labels the tools returned.')
            if label in self.session.passages:
                raise ToolError(f"{label} is a help passage: name it in passages, not figures or options.")
        for label in args.options:
            if label[0] not in "rf":
                raise ToolError(f"options are record or figure labels, not {label}.")
        for label in args.passages:
            if not label.startswith("h"):
                raise ToolError(f"passages are h labels, not {label}.")
            if label not in self.session.passages:
                raise InvalidStep(f'unknown passage "{label}". Use h labels search_help returned.')
        if args.status == "answered" and not (args.figures or args.passages):
            raise ToolError("an answer names the figures or passages it uses.")
        if args.status != "clarify" and (args.clarify_question or args.options):
            raise ToolError("clarify_question and options are only for a clarification.")
        if args.status != "refuse" and args.refuse_reason is not None:
            raise ToolError("refuse_reason is only for a refusal.")
        if args.status == "clarify":
            if not args.clarify_question:
                raise ToolError("a clarification needs clarify_question.")
            if any(ch.isdigit() for ch in args.clarify_question):
                raise ToolError("clarify_question may not hold a digit: point at labels in options instead.")
        if args.status == "refuse" and args.refuse_reason is None:
            raise ToolError("a refusal needs refuse_reason.")
        for label in [*args.figures, *args.options]:
            if label in self.session.carried:      # an earlier turn's figure: its value is worked out afresh
                self.rerun(label)
        self.session.finish = args.model_dump(mode="json")
        return "Finished."


    def search_help(self, args: SearchHelpArgs) -> str:
        """Up to three help passages (step 17). A passage explains the app; it never gives a figure."""
        found = self.help.search(args.words, k=3)
        if not found:
            return "No help passage matches."
        return "\n\n".join(f"{self.session.passage(passage)}: {passage.title}\n{passage.text}" for passage in found)

    # --- the SQL search (step 11) ---------------------------------------------------------------------------

    def query(self, args: QueryArgs) -> str:
        if any(ch.isdigit() for ch in args.purpose):
            raise ToolError("purpose may not hold a digit.")
        try:
            checked, tree = guard(args.sql)
        except ToolError:
            self.session.sql_rejections += 1
            if self.session.sql_rejections >= 2:
                raise SearchUnusable() from None
            raise
        columns, rows = self.reader.table(checked)
        if not rows:
            return "The search found no rows."
        units = _units(tree, len(columns))
        shown = rows[:MAX_SEARCH_ROWS]
        names = self._search_names(columns, shown)
        event_ids = [str(row[i]) for row in shown for i, column in enumerate(columns)
                     if column == "event_id" and row[i] is not None][:MAX_SEARCH_ROWS]
        search = {"purpose": args.purpose, "sql": checked, "event_ids": event_ids}
        lines = []
        for number, row in enumerate(shown, 1):
            lines += self._search_row(number, columns, units, row, names, search, args)
        if len(rows) > MAX_SEARCH_ROWS:
            lines.append(f"(more rows exist: only the first {MAX_SEARCH_ROWS} are shown)")
        return "\n".join(lines)

    def _search_names(self, columns: list[str], rows: list[tuple]) -> dict[str, dict]:
        """Names for the ids a search returned, by a fixed lookup over the views."""
        wanted = {kind: sorted({str(row[i]) for row in rows for i, column in enumerate(columns)
                                if column == kind and row[i] is not None})
                  for kind in ("party_id", "product_id", "event_id")}
        found = {}
        if wanted["party_id"]:
            for item in self.reader.rows("SELECT party_id::text AS id, name, role FROM ask.parties "
                                         "WHERE party_id = ANY(%s::uuid[])", (wanted["party_id"],)):
                found[item["id"]] = {"kind": item["role"], "name": item["name"], "unit": None}
        if wanted["product_id"]:
            for item in self.reader.rows("SELECT product_id::text AS id, name, unit FROM ask.products "
                                         "WHERE product_id = ANY(%s::uuid[])", (wanted["product_id"],)):
                found[item["id"]] = {"kind": "product", "name": item["name"], "unit": item["unit"]}
        if wanted["event_id"]:
            for item in self.reader.rows("SELECT event_id::text AS id, kind, business_date FROM ask.entries "
                                         "WHERE event_id = ANY(%s::uuid[])", (wanted["event_id"],)):
                found[item["id"]] = {"kind": "entry", "name": f"{item['kind']} of {item['business_date']}",
                                     "unit": None}
        return found

    def _search_row(self, number, columns, units, row, names, search, args) -> list[str]:
        where = _ORDINALS[number - 1] + " row of the search"
        texts, context, labels = [], [], []
        for column, value in zip(columns, row):
            if value is None or isinstance(value, (bool, int, float, Decimal)) and not isinstance(value, bool):
                continue
            if column in ("party_id", "product_id", "event_id") and str(value) in names:
                item = names[str(value)]
                ref = self.session.ref(item["kind"], str(value), item["name"], unit=item["unit"], from_search=True)
                context.append(f"{_hide(column)} {{{ref.label}}}")
                suffix = ", from a search" if ref.from_search else ""
                labels.append(f"{ref.label}: {item['name']} ({item['kind']}{suffix})")
            elif isinstance(value, (date, datetime)):
                day = value.date() if isinstance(value, datetime) else value
                label = self.session.date(day, f"{_hide(column)}, {where}", from_search=True)
                context.append(f"{_hide(column)} {{{label.label}}}")
                labels.append(f"{label.label} = {day.isoformat()} | {label.description}")
            else:
                text = str(value)[:80]
                texts.append(f"{column} = {text}")
                context.append(f"{_hide(column)} {_hide(text)}")
        about = f" ({', '.join(context)})" if context else ""
        for index, (column, value) in enumerate(zip(columns, row)):
            if value is None or isinstance(value, bool) or not isinstance(value, (int, float, Decimal)):
                continue
            unit = units[index]
            number_value, shown = _search_value(value, unit)
            description = f"{_hide(column)}, {where}{about}" + ("; unit unknown" if unit == "unknown" else "")
            figure = self.session.figure(number_value, unit, description, start=None, end=None, tool="query",
                                         args=args.model_dump(mode="json"), from_search=True, unchecked=True,
                                         search=search)
            labels.append(f"{figure.label} = {shown} | {description} | unchecked, from a search")
        head = f"row {number}:" + (" " + "; ".join(texts) if texts else "")
        return [head, *labels]


_RANK_WORDS = {
    "receivable": "what {ref} owes the shop",
    "payable": "what the shop owes {ref}",
    "sales_amount": "net sales of {ref}, less returns",
    "sales_quantity": "{ref} sold, less returns",
    "purchases_amount": "purchases from {ref}, bill totals before returns",
}


_PROFIT_ACCOUNTS = {"gross_sales": "sales", "sales_returns": "sales_returns", "net_sales": None, "cogs": "cogs",
                    "gross_profit": None, "expenses": "operating_expense", "shrinkage": "shrinkage",
                    "damage": "damage", "purchase_return_variance": "purchase_return_variance",
                    "count_gains": "count_gain", "operating_profit": None}
_PROFIT_WORDS = {
    "gross_sales": "sales before returns",
    "sales_returns": "goods returned by customers",
    "net_sales": "net sales, less returns",
    "cogs": "cost of the goods sold",
    "gross_profit": "gross profit: net sales less the cost of the goods sold",
    "expenses": "expenses paid",
    "shrinkage": "stock found missing at counts",
    "damage": "damaged goods written off",
    "purchase_return_variance": "cost less the credit on goods returned to suppliers",
    "count_gains": "stock found extra at counts",
    "operating_profit": "operating profit. " + NOTE,
}


_ORDINALS = ("first", "second", "third", "fourth", "fifth", "sixth", "seventh", "eighth", "ninth", "tenth",
             "eleventh", "twelfth", "thirteenth", "fourteenth", "fifteenth", "sixteenth", "seventeenth",
             "eighteenth", "nineteenth", "twentieth")


def _hide(text: str) -> str:
    """A search's own words in a description: every digit becomes #, so no figure reaches the reply model."""
    return "".join("#" if ch.isdigit() else ch for ch in str(text))


def _units(tree, width: int) -> list[str]:
    """The unit of each output column. Only a plain aggregate of one column has one: COUNT is count; SUM, AVG,
    MIN or MAX of a *_paisa column is paisa, of quantity or stock_delta a plain number. Anything else, and every
    column of a SELECT *, is unknown (never shown as money)."""
    selects = list(tree.selects)
    if len(selects) != width or any(isinstance(item, exp.Star) or isinstance(item, exp.Column)
                                    and isinstance(item.this, exp.Star) for item in selects):
        return ["unknown"] * width
    units = []
    for item in selects:
        node = item.this if isinstance(item, exp.Alias) else item
        if isinstance(node, exp.Filter):
            node = node.this
        unit = "unknown"
        if isinstance(node, exp.Count):
            unit = "count"
        elif isinstance(node, (exp.Sum, exp.Avg, exp.Min, exp.Max)) and isinstance(node.this, exp.Column):
            column = node.this.name.lower()
            if column.endswith("_paisa"):
                unit = "paisa"
            elif column in ("quantity", "stock_delta"):
                unit = "number"
        units.append(unit)
    return units


def _search_value(value, unit: str):
    """The figure's value and its text: money only for paisa, a whole count, else a plain number."""
    number = Decimal(str(value))
    if unit == "paisa":
        paisa = int(number.quantize(Decimal(1), rounding=ROUND_HALF_UP))
        return paisa, fmt.money(paisa)
    if unit == "count":
        return int(number), fmt.count(int(number))
    return number, fmt.quantity(number, "").strip()
