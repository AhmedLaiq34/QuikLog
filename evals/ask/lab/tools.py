"""The read tools the lab agents may use, the figure labels, and the SQL guard. Experiment code, not product code.

Every tool runs on the lab database in a read-only transaction, as the role qwiklog_asklab_reader (which can read
only the `ask` views), with the shop set by code. The model never sees an ID: records are offered as short refs
(r1, r2 ...) and entries as e1, e2 ...; every figure and date a tool returns gets a label (f1, d1 ...) that the
reply must use instead of writing numbers.
"""
import json
import os
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path

import psycopg
import sqlglot
from psycopg.conninfo import make_conninfo
from psycopg.rows import dict_row
from sqlglot import exp

from periods import PERIOD_SCHEMA, TODAY, resolve

HERE = Path(__file__).resolve().parent
SHOP = json.loads((HERE / "shop.json").read_text(encoding="utf-8"))
ROLE = "qwiklog_asklab_reader"
CATEGORIES = ["rent", "utilities", "wages", "transport", "cleaning", "packaging", "repairs", "fees", "other"]
MAX_SQL_ROWS = 50


class ToolError(Exception):
    """A tool refused its arguments. The message goes back to the model."""


def _dsn():
    return make_conninfo(os.environ["QWIKLOG_MIGRATOR_DSN"], dbname=SHOP["database"])


class Session:
    """One question's tools: refs, labels and a log of every call."""

    def __init__(self, shop_id=None, today=TODAY):
        self.shop_id = shop_id or SHOP["shop_id"]
        self.today = today
        self.refs, self.labels, self.calls = {}, {}, []
        self.counter = {"r": 0, "e": 0, "f": 0, "d": 0}
        self.sql_rejections = 0

    # ---- plumbing -------------------------------------------------------------------------------------------
    def _rows(self, query, params=()):
        with psycopg.connect(_dsn(), row_factory=dict_row) as conn:
            conn.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY")
            conn.execute("SELECT set_config('app.shop_id', %s, true)", (self.shop_id,))
            conn.execute(f"SET LOCAL ROLE {ROLE}")
            conn.execute("SET LOCAL statement_timeout = '3s'")
            return conn.execute(query, params).fetchall()

    def _ref(self, prefix, target):
        for key, value in self.refs.items():
            if value == target and key.startswith(prefix):
                return key
        self.counter[prefix] += 1
        key = f"{prefix}{self.counter[prefix]}"
        self.refs[key] = target
        return key

    def _target(self, ref, kinds):
        if ref not in self.refs or self.refs[ref][0] not in kinds:
            raise ToolError(f"Unknown reference {ref!r}. Use a ref returned by an earlier tool.")
        return self.refs[ref]

    def figure(self, value, unit, what):
        if isinstance(value, Decimal):
            value = int(value) if unit == "paisa" or value == value.to_integral_value() else value
        self.counter["f"] += 1
        label = f"f{self.counter['f']}"
        self.labels[label] = {"value": value, "unit": unit, "what": what}
        return f"{label}: {show(value, unit)} ({what})"

    def day(self, value, what):
        self.counter["d"] += 1
        label = f"d{self.counter['d']}"
        self.labels[label] = {"value": str(value), "unit": "date", "what": what}
        return f"{label}: {value} ({what})"

    def period(self, p):
        if not isinstance(p, dict) or p.get("kind") not in PERIOD_SCHEMA["properties"]["kind"]["enum"]:
            raise ToolError("period must be an object with a kind from the list")
        try:
            r = resolve(p, self.today)
        except (TypeError, ValueError, KeyError) as e:
            raise ToolError(f"period could not be resolved: {e}") from None
        if r in ("future", "unclear"):
            raise ToolError(f"period is {r}; ask the shopkeeper or say the books cannot answer it")
        if r == ("all_time",):
            return date(2000, 1, 1), self.today, "since the shop started"
        if r[0] == "through":
            return date(2000, 1, 1), r[1], f"through {r[1]}"
        start, end = r
        if start > end or end > self.today:
            raise ToolError("period must not end after today, and must start before it ends")
        return start, end, (f"on {start}" if start == end else f"{start} to {end}")

    # ---- tools ----------------------------------------------------------------------------------------------
    def find_records(self, kind, search_words):
        words = [w.strip()[:60] for w in search_words if isinstance(w, str) and w.strip()][:8]
        if not words:
            raise ToolError("give at least one search word")
        if kind == "product":
            q = ("SELECT product_id AS id, name, unit AS extra, aliases, 'product' AS kind, (SELECT max(public.similarity("
                 "lower(t), lower(a))) FROM unnest(%s::text[]) t, unnest(array_prepend(name, aliases)) a) AS s "
                 "FROM ask.products")
            rows = self._rows(q, (words,))
        else:
            q = ("SELECT party_id AS id, name, role AS extra, aliases, role AS kind, (SELECT max(public.similarity("
                 "lower(t), lower(a))) FROM unnest(%s::text[]) t, unnest(array_prepend(name, aliases)) a) AS s "
                 "FROM ask.parties" + ("" if kind == "any_party" else " WHERE role = %s"))
            rows = self._rows(q, (words,) if kind == "any_party" else (words, kind))
        lowered = {w.lower() for w in words}
        found = []
        for r in rows:
            exact = any(a.lower() in lowered for a in [r["name"], *r["aliases"]])
            if exact or (r["s"] or 0) >= 0.2:
                found.append((not exact, -(r["s"] or 0), r))
        found.sort(key=lambda x: x[:2])
        out = []
        for inexact, _, r in found[:8]:
            ref = self._ref("r", (r["kind"], str(r["id"]), r["name"]))
            out.append(f"{ref}: {r['name']} ({r['extra']}{', exact match' if not inexact else ''})")
        return "\n".join(out) or "No records like those words."

    def balance(self, party):
        role, pid, name = self._target(party, ("customer", "supplier"))
        acct, sign = ("receivable", 1) if role == "customer" else ("payable", -1)
        v = self._rows("SELECT COALESCE(SUM(delta_paisa), 0) AS v FROM ask.journal WHERE account = %s AND party_id = %s",
                       (acct, pid))[0]["v"]
        what = f"{name} owes the shop, through {self.today}" if role == "customer" else \
            f"the shop owes {name}, through {self.today}"
        return self.figure(sign * v, "paisa", what)

    def stock(self, product):
        if product:
            _, pid, name = self._target(product, ("product",))
            rows = self._rows("SELECT p.name, p.unit, COALESCE(SUM(l.stock_delta), 0) AS q FROM ask.products p LEFT "
                              "JOIN ask.entry_lines l ON l.product_id = p.product_id WHERE p.product_id = %s "
                              "GROUP BY p.name, p.unit", (pid,))
        else:
            rows = self._rows("SELECT p.name, p.unit, COALESCE(SUM(l.stock_delta), 0) AS q FROM ask.products p LEFT "
                              "JOIN ask.entry_lines l ON l.product_id = p.product_id GROUP BY p.name, p.unit "
                              "ORDER BY p.name")
        return "\n".join(self.figure(r["q"], r["unit"], f"{r['name']} in stock now") for r in rows)

    def sales(self, period, product, measure):
        start, end, words = self.period(period)
        if measure == "quantity" and not product:
            raise ToolError("quantity needs a product; for the whole shop use measure 'amount'")
        if product:
            _, pid, name = self._target(product, ("product",))
            col = "quantity" if measure == "quantity" else "net_paisa"
            v = self._rows(f"SELECT COALESCE(SUM({col}), 0) AS v FROM ask.sale_lines WHERE product_id = %s AND "
                           "business_date BETWEEN %s AND %s", (pid, start, end))[0]["v"]
            unit = self._rows("SELECT unit FROM ask.products WHERE product_id = %s", (pid,))[0]["unit"]
            return self.figure(v, unit if measure == "quantity" else "paisa",
                               f"{name} {'sold, less returns' if measure == 'quantity' else 'net sales'}, {words}")
        v = self._rows("SELECT -COALESCE(SUM(delta_paisa), 0) AS v FROM ask.journal WHERE account IN ('sales', "
                       "'sales_returns') AND business_date BETWEEN %s AND %s", (start, end))[0]["v"]
        return self.figure(v, "paisa", f"net sales of the whole shop, {words}")

    def purchases(self, period, supplier):
        start, end, words = self.period(period)
        args, extra, who = [start, end], "", "all suppliers"
        if supplier:
            _, pid, who = self._target(supplier, ("supplier",))
            extra, args = " AND party_id = %s", [start, end, pid]
        v = self._rows("SELECT COALESCE(SUM(total_paisa), 0) AS v FROM ask.entries WHERE kind = 'purchase' AND "
                       "business_date BETWEEN %s AND %s" + extra, args)[0]["v"]
        return self.figure(v, "paisa", f"purchases from {who}, bill totals before returns, {words}")

    def expenses(self, period, category):
        start, end, words = self.period(period)
        if category and category not in CATEGORIES:
            raise ToolError(f"category must be one of {CATEGORIES}")
        rows = self._rows("SELECT category, SUM(delta_paisa) AS v FROM ask.journal WHERE account = "
                          "'operating_expense' AND business_date BETWEEN %s AND %s GROUP BY category ORDER BY 2 DESC",
                          (start, end))
        if category:
            v = sum((r["v"] for r in rows if r["category"] == category), 0)
            return self.figure(v, "paisa", f"{category} expenses, {words}")
        lines = [self.figure(sum((r["v"] for r in rows), 0), "paisa", f"all expenses, {words}")]
        lines += [self.figure(r["v"], "paisa", f"{r['category']} expenses, {words}") for r in rows]
        return "\n".join(lines)

    def profit(self, period):
        start, end, words = self.period(period)
        rows = {r["account"]: r["v"] for r in self._rows(
            "SELECT account, SUM(delta_paisa) AS v FROM ask.journal WHERE business_date BETWEEN %s AND %s AND account "
            "IN ('sales', 'sales_returns', 'cogs', 'operating_expense', 'shrinkage', 'damage', "
            "'purchase_return_variance', 'count_gain') GROUP BY account", (start, end))}
        net = -(rows.get("sales", 0) + rows.get("sales_returns", 0))
        cogs = rows.get("cogs", 0)
        spend = rows.get("operating_expense", 0)
        losses = rows.get("shrinkage", 0) + rows.get("damage", 0) + rows.get("purchase_return_variance", 0) + \
            rows.get("count_gain", 0)
        return "\n".join([
            self.figure(net, "paisa", f"net sales, {words}"),
            self.figure(cogs, "paisa", f"cost of the goods sold, {words}"),
            self.figure(net - cogs, "paisa", f"gross profit, {words}"),
            self.figure(spend, "paisa", f"expenses, {words}"),
            self.figure(losses, "paisa", f"stock lost to damage or short counts, net, {words}"),
            self.figure(net - cogs - spend - losses, "paisa", f"profit after expenses and losses, {words}"),
        ])

    def money_in(self, tender, as_of):
        if tender not in ("cash", "bank", "wallet"):
            raise ToolError("tender must be cash, bank or wallet")
        through = date.fromisoformat(as_of) if as_of else self.today
        if through > self.today:
            raise ToolError("as_of must not be after today")
        v = self._rows("SELECT COALESCE(SUM(delta_paisa), 0) AS v FROM ask.journal WHERE account = %s AND "
                       "business_date <= %s", (tender, through))[0]["v"]
        return self.figure(v, "paisa", f"{tender} balance through {through}")

    def ranking(self, measure, period, limit):
        limit = max(1, min(int(limit or 5), 10))
        if measure in ("receivable", "payable"):
            role, sign = ("customer", 1) if measure == "receivable" else ("supplier", -1)
            rows = self._rows("SELECT p.name, %s * SUM(j.delta_paisa) AS v FROM ask.journal j JOIN ask.parties p ON "
                              "p.party_id = j.party_id WHERE j.account = %s AND p.role = %s GROUP BY p.name HAVING "
                              "SUM(j.delta_paisa) <> 0 ORDER BY 2 DESC LIMIT %s", (sign, measure, role, limit))
            what = "owes the shop now" if measure == "receivable" else "the shop owes now"
            return "\n".join(self.figure(r["v"], "paisa", f"{r['name']} — {what}") for r in rows) or "Nobody."
        if measure not in ("sales_amount", "sales_quantity"):
            raise ToolError("measure must be receivable, payable, sales_amount or sales_quantity")
        start, end, words = self.period(period or {"kind": "all_time", "date": None, "start": None, "end": None,
                                                   "days": None})
        col = "net_paisa" if measure == "sales_amount" else "quantity"
        rows = self._rows(f"SELECT product_name, unit, SUM({col}) AS v FROM ask.sale_lines WHERE business_date "
                          "BETWEEN %s AND %s GROUP BY product_name, unit ORDER BY 3 DESC LIMIT %s", (start, end, limit))
        return "\n".join(self.figure(r["v"], "paisa" if col == "net_paisa" else r["unit"],
                                     f"{r['product_name']} {'net sales' if col == 'net_paisa' else 'sold'}, {words}")
                         for r in rows) or "No sales."

    def party_entries(self, party, kind, period, limit):
        role, pid, name = self._target(party, ("customer", "supplier"))
        kinds = {"sale": ["sale"], "purchase": ["purchase"], "payment": ["customer_receipt", "supplier_payment"],
                 "return": ["sales_return", "purchase_return"], "any": None}
        if kind not in kinds:
            raise ToolError(f"kind must be one of {list(kinds)}")
        start, end, _ = self.period(period) if period else (date(2000, 1, 1), self.today, "")
        limit = max(1, min(int(limit or 5), 10))
        q = ("SELECT event_id, business_date, kind, total_paisa, paid_paisa, due_paisa FROM ask.entries WHERE "
             "party_id = %s AND business_date BETWEEN %s AND %s")
        args = [pid, start, end]
        if kinds[kind]:
            q += " AND kind = ANY(%s)"
            args.append(kinds[kind])
        q += " ORDER BY business_date DESC, posting_seq DESC LIMIT %s"
        rows = self._rows(q, args + [limit])
        out = []
        for r in rows:
            ref = self._ref("e", ("entry", str(r["event_id"]), f"{r['kind']} {r['business_date']}"))
            parts = [f"{ref} {r['kind'].replace('_', ' ')}", self.day(r["business_date"], f"date of {ref}"),
                     self.figure(r["total_paisa"], "paisa", f"total of {ref}")]
            if r["kind"] in ("sale", "purchase"):
                parts.append(self.figure(r["due_paisa"], "paisa", f"left unpaid on {ref}"))
            out.append("; ".join(parts))
        return f"Entries of {name}, newest first:\n" + ("\n".join(out) or "none")

    def entry_detail(self, entry):
        _, eid, _ = self._target(entry, ("entry",))
        rows = self._rows("SELECT product_name, unit, quantity, net_paisa, condition, kind FROM ask.entry_lines WHERE "
                          "event_id = %s ORDER BY line_no", (eid,))
        return "\n".join(f"{r['product_name']}: " + self.figure(r["quantity"], r["unit"], f"quantity on {entry}") +
                         "; " + self.figure(r["net_paisa"], "paisa", f"amount on {entry}") +
                         (f"; {r['condition']}" if r["condition"] else "") for r in rows) or "No item lines."

    def difference(self, a, b):
        if a not in self.labels or b not in self.labels:
            raise ToolError("difference takes two figure labels returned earlier")
        la, lb = self.labels[a], self.labels[b]
        if la["unit"] != lb["unit"] or la["unit"] == "date":
            raise ToolError("both figures must be in the same unit")
        return self.figure(Decimal(str(la["value"])) - Decimal(str(lb["value"])), la["unit"],
                           f"{a} minus {b}: ({la['what']}) less ({lb['what']})")

    def query(self, sql):
        try:
            checked = guard(sql)
        except ToolError:
            self.sql_rejections += 1
            raise
        rows = self._rows(checked)
        if not rows:
            return "The query returned no rows."
        out = []
        for i, r in enumerate(rows[:MAX_SQL_ROWS], 1):
            cells = []
            # Each label's description names the row's other values (e.g. customer = Bilal), because the reply
            # step sees only descriptions. Found 3 Dec 2026 (S03): "row 1 total_paisa" did not say whose total.
            def about(key):
                rest = [f"{k} = {v}" for k, v in r.items() if k != key and not isinstance(v, (int, Decimal))]
                return f"{key} for {', '.join(rest)} (row {i}, custom query)" if rest else f"{key}, row {i}, custom query"
            for k, v in r.items():
                if isinstance(v, (int, Decimal)) and not isinstance(v, bool):
                    unit = "paisa" if "paisa" in k else "number"
                    cells.append(f"{k} = " + self.figure(v, unit, about(k)))
                elif isinstance(v, date):
                    cells.append(f"{k} = " + self.day(v, about(k)))
                else:
                    cells.append(f"{k} = {v}")
            out.append(f"row {i}: " + "; ".join(cells))
        more = f"\n({len(rows) - MAX_SQL_ROWS} more rows not shown)" if len(rows) > MAX_SQL_ROWS else ""
        return "\n".join(out) + more

    def run(self, name, args):
        tool = TOOLS.get(name)
        record = {"tool": name, "args": args}
        try:
            if tool is None:
                raise ToolError(f"There is no tool called {name!r}.")
            result = getattr(self, name)(**{k: args.get(k) for k in tool["parameters"]["properties"]})
            record["ok"] = True
        except ToolError as e:
            result, record["ok"] = f"Error: {e}", False
        except psycopg.Error as e:
            result, record["ok"] = f"Error: the database refused this ({type(e).__name__}).", False
        except (TypeError, ValueError) as e:
            result, record["ok"] = f"Error: bad arguments ({e}).", False
        record["result"] = result
        self.calls.append(record)
        return result


def show(value, unit):
    if unit == "paisa":
        return f"Rs {Decimal(value) / 100:,.2f}"
    if unit == "date":
        return str(value)
    v = Decimal(str(value))
    text = format(v.normalize(), "f") if v == v.to_integral_value() else format(v, "f").rstrip("0").rstrip(".")
    return text if unit == "number" else f"{text} {unit}"


# ---- the SQL guard ------------------------------------------------------------------------------------------
ALLOWED_TABLES = {"products", "parties", "entries", "entry_lines", "journal", "sale_lines"}
ALLOWED_FUNCS = {exp.Sum, exp.Count, exp.Avg, exp.Min, exp.Max, exp.Coalesce, exp.Abs, exp.Round, exp.Lower,
                 exp.Upper, exp.Cast, exp.TryCast, exp.Nullif, exp.Greatest, exp.Least, exp.Extract,
                 exp.DateTrunc, exp.TimestampTrunc, exp.Distinct, exp.Case, exp.If, exp.Interval, exp.CurrentDate,
                 exp.Anonymous, exp.Paren, exp.Count, exp.DateAdd, exp.DateSub, exp.Length, exp.ArrayAgg,
                 exp.GroupConcat, exp.Filter, exp.Window, exp.RowNumber, exp.Rank, exp.DenseRank}
ALLOWED_ANONYMOUS = {"date_trunc", "string_agg", "array_agg", "to_char"}
FORBIDDEN = (exp.Insert, exp.Update, exp.Delete, exp.Create, exp.Drop, exp.Alter, exp.Command, exp.Merge,
             exp.Into, exp.Lock, exp.Copy, exp.Set, exp.Transaction, exp.Commit, exp.Rollback, exp.Grant)


def guard(sql):
    """The checked SQL to run, or ToolError. One SELECT over the ask views, allowed functions, a row limit."""
    if not isinstance(sql, str) or not sql.strip() or len(sql) > 4000:
        raise ToolError("Give one SELECT statement, under 4000 characters.")
    try:
        statements = sqlglot.parse(sql, read="postgres")
    except sqlglot.errors.ParseError as e:
        raise ToolError(f"The SQL could not be parsed: {str(e).splitlines()[0][:200]}") from None
    statements = [s for s in statements if s is not None]
    if len(statements) != 1:
        raise ToolError("Exactly one statement is allowed.")
    tree = statements[0]
    if not isinstance(tree, (exp.Select, exp.Union, exp.Intersect, exp.Except)):
        raise ToolError("Only a SELECT is allowed.")
    for node in tree.walk():
        if isinstance(node, FORBIDDEN):
            raise ToolError("Only reading is allowed.")
    ctes = {c.alias_or_name.lower() for c in tree.find_all(exp.CTE)}
    for table in tree.find_all(exp.Table):
        name, schema = table.name.lower(), (table.db or "").lower()
        if schema == "" and name in ctes:
            continue
        if schema != "ask" or name not in ALLOWED_TABLES:
            raise ToolError(f"Only the views ask.{', ask.'.join(sorted(ALLOWED_TABLES))} may be read.")
    for func in tree.find_all(exp.Func):
        if isinstance(func, exp.Connector):  # AND, OR: sqlglot 30 files these under Func
            continue
        if type(func) not in ALLOWED_FUNCS:
            raise ToolError(f"The function {func.sql_name()} is not allowed.")
        if isinstance(func, exp.Anonymous) and func.name.lower() not in ALLOWED_ANONYMOUS:
            raise ToolError(f"The function {func.name} is not allowed.")
    limit = tree.args.get("limit")
    if not limit:
        tree = tree.limit(MAX_SQL_ROWS + 1)
    return tree.sql(dialect="postgres")


# ---- tool descriptions sent to the model --------------------------------------------------------------------
REF = {"type": "string", "description": "a ref such as r1 returned by find_records"}
NREF = {"type": ["string", "null"], "description": "a ref such as r1 returned by find_records, or null"}
PERIOD = {"type": "object", "additionalProperties": False, "required": ["kind", "date", "start", "end", "days"],
          "properties": {"kind": {"type": "string", "enum": PERIOD_SCHEMA["properties"]["kind"]["enum"]},
                         "date": {"type": ["string", "null"]}, "start": {"type": ["string", "null"]},
                         "end": {"type": ["string", "null"]}, "days": {"type": ["integer", "null"]}}}
PERIOD_HELP = ("Periods: kind is now (balances), today, yesterday, day_before_yesterday, this_week, last_week, "
               "this_month, last_month, this_year, on_date (date), as_of_date (date: a balance at the end of that "
               "day), between (start, end; end null = today), last_n_days (days, counting today), all_time, future "
               "(about the future: refuse), unclear (ask). Dates are YYYY-MM-DD; unused fields are null.")


def _tool(name, description, props):
    return {"name": name, "description": description,
            "parameters": {"type": "object", "additionalProperties": False, "required": list(props),
                           "properties": props}}


TOOLS = {t["name"]: t for t in [
    _tool("find_records", "Find the shop's products, customers or suppliers resembling words. Write the name as "
          "said plus other spellings and scripts (e.g. Aslam, اسلم). Returns refs to use in other tools.",
          {"kind": {"type": "string", "enum": ["product", "customer", "supplier", "any_party"]},
           "search_words": {"type": "array", "items": {"type": "string"}}}),
    _tool("balance", "What one customer owes the shop now (udhaar), or what the shop owes one supplier now.",
          {"party": REF}),
    _tool("stock", "Quantity of one product in stock now, or of every product when product is null.",
          {"product": NREF}),
    _tool("sales", "Sales in a period, net of returns. measure amount = rupees; quantity = units of one product.",
          {"period": PERIOD, "product": NREF, "measure": {"type": "string", "enum": ["amount", "quantity"]}}),
    _tool("purchases", "Purchase bill totals in a period, from one supplier or all.",
          {"period": PERIOD, "supplier": NREF}),
    _tool("expenses", "Paid expenses in a period, all or one category (" + ", ".join(CATEGORIES) + ").",
          {"period": PERIOD, "category": {"type": ["string", "null"], "enum": [*CATEGORIES, None]}}),
    _tool("profit", "Profit in a period: net sales, cost of goods sold, gross profit, expenses, stock losses and "
          "profit after them.", {"period": PERIOD}),
    _tool("money_in", "Balance of cash (galla), bank or mobile wallet, now or at the end of a past day.",
          {"tender": {"type": "string", "enum": ["cash", "bank", "wallet"]},
           "as_of": {"type": ["string", "null"], "description": "YYYY-MM-DD, or null for now"}}),
    _tool("ranking", "Rank customers by what they owe, suppliers by what the shop owes, or products by sales.",
          {"measure": {"type": "string", "enum": ["receivable", "payable", "sales_amount", "sales_quantity"]},
           "period": {"anyOf": [PERIOD, {"type": "null"}]}, "limit": {"type": "integer"}}),
    _tool("party_entries", "One customer's or supplier's entries, newest first, with dates and amounts. Returns "
          "entry refs (e1 ...) for entry_detail.",
          {"party": REF, "kind": {"type": "string", "enum": ["sale", "purchase", "payment", "return", "any"]},
           "period": {"anyOf": [PERIOD, {"type": "null"}]}, "limit": {"type": "integer"}}),
    _tool("entry_detail", "The items, quantities and amounts on one entry.", {"entry": REF | {
        "description": "an entry ref such as e1 returned by party_entries"}}),
    _tool("difference", "Code subtracts figure b from figure a (same unit) and returns a new figure label.",
          {"a": {"type": "string"}, "b": {"type": "string"}}),
    _tool("query", "Last resort, when no other tool fits: one read-only PostgreSQL SELECT over these views only. "
          "ask.products(product_id, name, unit, sale_price_paisa, aliases); ask.parties(party_id, name, role "
          "'customer'|'supplier', aliases); ask.entries(event_id, business_date, kind, party_id, party_name, "
          "total_paisa, paid_paisa, due_paisa, credit_paisa, original_event_id, reason, posting_seq) with kind in "
          "sale, purchase, customer_receipt, supplier_payment, sales_return, purchase_return, expense, opening, "
          "stock_count, reversal; ask.entry_lines(event_id, business_date, kind, line_no, product_id, product_name, "
          "unit, quantity, unit_price_paisa, net_paisa, stock_delta, condition); ask.journal(event_id, "
          "business_date, kind, account, delta_paisa debit-positive, party_id, category) with accounts cash, bank, "
          "wallet, receivable, payable, inventory, sales (credits negative), sales_returns, cogs, "
          "operating_expense, shrinkage, damage, purchase_return_variance, opening_equity; ask.sale_lines("
          "event_id, business_date, product_id, product_name, unit, quantity, net_paisa) = sales net of returns "
          "and reversals. Money is integer paisa (100 paisa = Rs 1). Today is 2026-12-03.",
          {"sql": {"type": "string"}}),
]}

FINISH = _tool("finish", "End the question. status answered: list the figure and date labels that answer it, in "
               "order. clarify: one short question with options taken from tool results. refuse: the books cannot "
               "answer it, or it asks to change something.",
               {"status": {"type": "string", "enum": ["answered", "clarify", "refuse"]},
                "figures": {"type": "array", "items": {"type": "string"}},
                "clarify_question": {"type": ["string", "null"]},
                "options": {"type": "array", "items": {"type": "string"}},
                "refuse_reason": {"type": ["string", "null"],
                                  "enum": ["cannot_know", "change_request", "other_shop", "unsafe", None]}})
