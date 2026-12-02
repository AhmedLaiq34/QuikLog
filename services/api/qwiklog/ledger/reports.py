"""The books as reports, every figure summed by SQL from the journal. Python only shapes the rows.

Dates are business dates, both ends included, and either may be left out. A reversal is dated the day
it was posted, so it counts there and the entry it reverses keeps its own day. Debits are positive: an
event's `delta_paisa` in a drill-down is its debit-positive amount for the account, so a line for sales
or count gains (credit accounts) is the negative of the events' sum."""

from qwiklog.errors import Problem
from .balances import TENDERS

ACCOUNTS = ("cash", "bank", "wallet", "inventory", "receivable", "payable", "opening_equity", "sales",
            "sales_returns", "cogs", "operating_expense", "shrinkage", "count_gain", "damage",
            "purchase_return_variance")
KINDS = ("sale", "purchase", "customer_receipt", "supplier_payment", "opening", "expense", "sales_return",
         "purchase_return", "stock_count", "reversal")
CATEGORIES = ("rent", "utilities", "wages", "transport", "cleaning", "packaging", "repairs", "fees", "other")
NOTE = "Profit depends on the costs and expenses that have been entered."
WITHIN = """(%(start)s::date IS NULL OR e.business_date >= %(start)s)
            AND (%(end)s::date IS NULL OR e.business_date <= %(end)s)"""


def _choice(value, allowed, what):
    if value is not None and value not in allowed:
        raise Problem(422, f"Choose {what} from the list.")


def _range(start, end):
    if start and end and start > end:
        raise Problem(422, "The start date cannot be after the end date.")


def _filter(account, start, end, **more):
    """The query for GET /api/events that lists the events behind a figure."""
    return {key: value for key, value in {"account": account, **more, "start": start and str(start),
                                          "end": end and str(end)}.items() if value}


def events(conn, shop_id, *, kind=None, account=None, category=None, product_id=None, party_id=None,
           start=None, end=None, limit=50, before=None):
    """The newest `limit` events before posting sequence `before`, newest first. `next` is the sequence
    number to pass as `before` for the events after these, or None. With an account (or a category) each
    event carries `delta_paisa`, what it did to that account."""
    _choice(kind, KINDS, "a kind of entry")
    _choice(account, ACCOUNTS, "an account")
    _choice(category, CATEGORIES, "a category")
    _range(start, end)
    rows = conn.execute(
        f"""
        WITH matched AS (
            SELECT e.id, e.kind, e.business_date, e.total_paisa, e.posting_seq, e.party_id, e.draft_id,
                   (SELECT sum(j.delta_paisa) FROM ledger_journal j
                    WHERE (j.shop_id, j.event_id) = (e.shop_id, e.id)
                      AND (%(account)s::text IS NULL OR j.account = %(account)s)
                      AND (%(category)s::text IS NULL OR j.category = %(category)s)) AS delta
            FROM ledger_events e
            WHERE e.shop_id = %(shop)s AND {WITHIN}
              AND (%(kind)s::text IS NULL OR e.kind = %(kind)s)
              AND (%(party)s::uuid IS NULL OR e.party_id = %(party)s)
              AND (%(product)s::uuid IS NULL OR EXISTS (
                       SELECT 1 FROM ledger_lines l WHERE (l.shop_id, l.event_id) = (e.shop_id, e.id)
                         AND l.product_id = %(product)s))
              AND (%(account)s::text IS NULL AND %(category)s::text IS NULL OR EXISTS (
                       SELECT 1 FROM ledger_journal j WHERE (j.shop_id, j.event_id) = (e.shop_id, e.id)
                         AND (%(account)s::text IS NULL OR j.account = %(account)s)
                         AND (%(category)s::text IS NULL OR j.category = %(category)s)))
              AND (%(before)s::bigint IS NULL OR e.posting_seq < %(before)s)
            ORDER BY e.posting_seq DESC LIMIT %(limit)s + 1
        )
        SELECT m.id::text AS event_id, m.kind, m.business_date::text AS business_date, m.total_paisa,
               party.name AS party_name, d.text,
               CASE WHEN %(account)s::text IS NULL AND %(category)s::text IS NULL THEN NULL
                    ELSE m.delta END AS delta_paisa, m.posting_seq
        FROM matched m
        JOIN ledger_drafts d ON (d.shop_id, d.id) = (%(shop)s, m.draft_id)
        LEFT JOIN parties party ON (party.shop_id, party.id) = (%(shop)s, m.party_id)
        ORDER BY m.posting_seq DESC
        """,
        {"shop": shop_id, "kind": kind, "account": account, "category": category, "product": product_id,
         "party": party_id, "start": start, "end": end, "limit": limit, "before": before},
    ).fetchall()
    page = rows[:limit]
    return {"events": [{key: int(value) if key == "delta_paisa" and value is not None else value
                        for key, value in row.items() if key != "posting_seq"} for row in page],
            "next": page[-1]["posting_seq"] if len(rows) > limit else None}


def profit(conn, shop_id, start=None, end=None):
    """Sales, returns, cost, expenses and the rest for the days, each with the filter of its events."""
    _range(start, end)
    params = {"shop": shop_id, "start": start, "end": end}
    row = conn.execute(
        f"""
        WITH t AS (
            SELECT -coalesce(sum(j.delta_paisa) FILTER (WHERE j.account = 'sales'), 0) AS gross_sales,
                   coalesce(sum(j.delta_paisa) FILTER (WHERE j.account = 'sales_returns'), 0) AS sales_returns,
                   coalesce(sum(j.delta_paisa) FILTER (WHERE j.account = 'cogs'), 0) AS cogs,
                   coalesce(sum(j.delta_paisa) FILTER (WHERE j.account = 'operating_expense'), 0) AS expenses,
                   coalesce(sum(j.delta_paisa) FILTER (WHERE j.account = 'shrinkage'), 0) AS shrinkage,
                   coalesce(sum(j.delta_paisa) FILTER (WHERE j.account = 'damage'), 0) AS damage,
                   coalesce(sum(j.delta_paisa) FILTER (WHERE j.account = 'purchase_return_variance'), 0)
                       AS purchase_return_variance,
                   -coalesce(sum(j.delta_paisa) FILTER (WHERE j.account = 'count_gain'), 0) AS count_gains
            FROM ledger_journal j JOIN ledger_events e ON (e.shop_id, e.id) = (j.shop_id, j.event_id)
            WHERE j.shop_id = %(shop)s AND {WITHIN}
        )
        SELECT gross_sales, sales_returns, gross_sales - sales_returns AS net_sales, cogs,
               gross_sales - sales_returns - cogs AS gross_profit, expenses, shrinkage, damage,
               purchase_return_variance, count_gains,
               gross_sales - sales_returns - cogs - expenses - shrinkage - damage - purchase_return_variance
                   + count_gains AS operating_profit
        FROM t
        """, params).fetchone()
    categories = conn.execute(
        f"""
        SELECT j.category, sum(j.delta_paisa) AS paisa
        FROM ledger_journal j JOIN ledger_events e ON (e.shop_id, e.id) = (j.shop_id, j.event_id)
        WHERE j.shop_id = %(shop)s AND j.account = 'operating_expense' AND {WITHIN}
        GROUP BY j.category ORDER BY array_position(%(order)s::text[], j.category)
        """, {**params, "order": list(CATEGORIES)}).fetchall()
    figure = {name: int(value) for name, value in row.items()}
    lines = {name: {"paisa": figure[name], "filter": _filter(account, start, end) if account else None}
             for name, account in (
                 ("gross_sales", "sales"), ("sales_returns", "sales_returns"), ("net_sales", None),
                 ("cogs", "cogs"), ("gross_profit", None), ("expenses", "operating_expense"),
                 ("shrinkage", "shrinkage"), ("damage", "damage"),
                 ("purchase_return_variance", "purchase_return_variance"), ("count_gains", "count_gain"),
                 ("operating_profit", None))}
    lines["expenses"]["categories"] = [
        {"category": item["category"], "paisa": int(item["paisa"]),
         "filter": _filter("operating_expense", start, end, category=item["category"])} for item in categories]
    return {"start": start and str(start), "end": end and str(end), "lines": lines, "note": NOTE}


def tender_book(conn, shop_id, tender, *, start=None, end=None, limit=50, before=None):
    """One tender's book for the days: the balance the days open with, the newest `limit` entries before
    posting sequence `before` (oldest first, each with the running balance), and the balance they close
    with. `next` is the sequence number for the entries before these, or None."""
    if tender not in TENDERS:
        raise Problem(422, "Choose cash, bank or wallet.")
    _range(start, end)
    params = {"shop": shop_id, "tender": tender, "start": start, "end": end}
    totals = conn.execute(
        f"""
        SELECT coalesce(sum(j.delta_paisa) FILTER (WHERE %(start)s::date IS NOT NULL
                                                    AND e.business_date < %(start)s), 0) AS opening,
               coalesce(sum(j.delta_paisa) FILTER (WHERE {WITHIN}), 0) AS within
        FROM ledger_journal j JOIN ledger_events e ON (e.shop_id, e.id) = (j.shop_id, j.event_id)
        WHERE j.shop_id = %(shop)s AND j.account = %(tender)s
        """, params).fetchone()
    opening = int(totals["opening"])
    rows = conn.execute(
        f"""
        WITH moved AS (
            SELECT e.id, e.kind, e.business_date, e.posting_seq, sum(j.delta_paisa) AS delta,
                   %(opening)s + sum(sum(j.delta_paisa)) OVER (ORDER BY e.posting_seq) AS balance
            FROM ledger_journal j JOIN ledger_events e ON (e.shop_id, e.id) = (j.shop_id, j.event_id)
            WHERE j.shop_id = %(shop)s AND j.account = %(tender)s AND {WITHIN}
            GROUP BY e.id, e.kind, e.business_date, e.posting_seq
        )
        SELECT id::text AS event_id, kind, business_date::text AS business_date, delta AS delta_paisa,
               balance AS balance_paisa, posting_seq
        FROM moved WHERE %(before)s::bigint IS NULL OR posting_seq < %(before)s
        ORDER BY posting_seq DESC LIMIT %(limit)s + 1
        """, {**params, "opening": opening, "limit": limit, "before": before}).fetchall()
    page = rows[:limit]
    return {"tender": tender, "start": start and str(start), "end": end and str(end), "opening_paisa": opening,
            "closing_paisa": opening + int(totals["within"]),
            "entries": [{key: int(value) if key.endswith("_paisa") else value
                         for key, value in row.items() if key != "posting_seq"} for row in reversed(page)],
            "next": page[-1]["posting_seq"] if len(rows) > limit else None}


def stock(conn, shop_id):
    """Each product still held: quantity, value and the average cost, and the value of it all."""
    products = conn.execute(
        """
        SELECT p.id::text AS product_id, p.name, p.unit, trim_scale(sum(l.stock_delta))::text AS quantity,
               sum(l.stock_value_delta_paisa) AS value_paisa,
               CASE WHEN sum(l.stock_delta) <> 0
                    THEN round(sum(l.stock_value_delta_paisa) / sum(l.stock_delta)) END AS average_cost_paisa
        FROM ledger_lines l JOIN products p ON (p.shop_id, p.id) = (l.shop_id, l.product_id)
        WHERE l.shop_id = %s GROUP BY p.id, p.name, p.unit
        HAVING sum(l.stock_delta) <> 0 OR sum(l.stock_value_delta_paisa) <> 0
        ORDER BY p.name, p.id
        """, (shop_id,)).fetchall()
    total = conn.execute("SELECT coalesce(sum(stock_value_delta_paisa), 0) AS total FROM ledger_lines "
                         "WHERE shop_id = %s", (shop_id,)).fetchone()["total"]
    return {"products": [{key: int(value) if key.endswith("_paisa") and value is not None else value
                          for key, value in row.items()} for row in products], "total_paisa": int(total)}


def trial_balance(conn, shop_id, through=None):
    """Every account's balance through a business date (debits positive). The total is zero."""
    rows = conn.execute(
        """
        SELECT a.account, coalesce(sum(x.delta_paisa), 0) AS balance_paisa
        FROM unnest(%(accounts)s::text[]) WITH ORDINALITY AS a(account, position)
        LEFT JOIN (SELECT j.account, j.delta_paisa FROM ledger_journal j
                   JOIN ledger_events e ON (e.shop_id, e.id) = (j.shop_id, j.event_id)
                   WHERE j.shop_id = %(shop)s AND (%(through)s::date IS NULL OR e.business_date <= %(through)s)
                  ) x ON x.account = a.account
        GROUP BY a.account, a.position ORDER BY a.position
        """, {"shop": shop_id, "through": through, "accounts": list(ACCOUNTS)}).fetchall()
    accounts = [{"account": row["account"], "balance_paisa": int(row["balance_paisa"])} for row in rows]
    return {"through": through and str(through), "accounts": accounts,
            "total_paisa": int(conn.execute(
                """SELECT coalesce(sum(j.delta_paisa), 0) AS total FROM ledger_journal j
                   JOIN ledger_events e ON (e.shop_id, e.id) = (j.shop_id, j.event_id)
                   WHERE j.shop_id = %(shop)s AND (%(through)s::date IS NULL OR e.business_date <= %(through)s)""",
                {"shop": shop_id, "through": through}).fetchone()["total"])}
