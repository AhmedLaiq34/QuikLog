"""The books as reports: profit, tender books, stock valuation, trial balance and the event list.

One book is worked out by hand below (every figure in paisa). The kinds that exist in this branch post
the sales, purchases, receipts and returns through the handlers. Expenses, stock counts and a reversal
have no handler here yet, so those rows are written raw, as the writer, with the database's own checks
switched on and a business date of their own. The lines they alone feed (expenses, shrinkage, count gains,
and the reversal's effect on an expense) are therefore tested with raw rows only.

The book, with today's rows first (the shop opens with 100,000 in cash and today's date on its opening):

   purchase 10 milk at 10,000, paid cash        inventory +100,000, cash -100,000
   purchase 10 milk at 12,000 from Noor, credit inventory +120,000, payable 120,000   (20 on hand, 220,000)
   sale 6 at 16,000, discount 6,000 to Aslam     sales 90,000, cash +30,000, receivable 60,000, cogs 66,000
   return 2 resalable                            sales_returns 30,000, receivable -30,000, cogs -22,000
   receipt 25,000 cash from Aslam                cash +25,000, receivable -25,000
   return 1 damaged: net 15,000 (credit 5,000, refund 10,000 cash), restored 11,000 and written off as damage
   supplier return 2 to Noor, credit 24,000      payable -24,000, inventory -22,000 (176,000 * 2/16), variance -2,000
   supplier return 1 on the paid bill, 10,000 to the wallet: inventory -11,000 (154,000 / 14), variance +1,000

   raw, on earlier dates:
   2026-01-10  rent 15,000 in cash
   2026-01-11  rent 3,000 in cash; transport 5,000 from the wallet; count: milk 12 of 13 (shrinkage 11,000);
               count: tea 3 of 0 worth 300 (count gain)
   2026-01-12  the transport expense is reversed
"""

from datetime import date
from types import SimpleNamespace
from uuid import uuid4

import pytest

from qwiklog.errors import Problem
from qwiklog.ledger import create_settlement, reports
from qwiklog.platform.db import session
from qwiklog.reporting import run_prepared
from qwiklog.reporting.sql import build_query
from test_posting import approve, balances, invoice, line, post
from test_returns import product, reverse, sales_return, supplier_return, take

DAY1, DAY2, DAY3 = date(2026, 1, 10), date(2026, 1, 11), date(2026, 1, 12)
LINES = ("gross_sales", "sales_returns", "net_sales", "cogs", "gross_profit", "expenses", "shrinkage", "damage",
         "purchase_return_variance", "count_gains", "operating_profit")


def raw(shop, kind, day, *, total, paid=0, lines=(), journal, reason=None):
    """One event written raw as the writer, on the given business date. The database validates it."""
    draft, event = uuid4(), uuid4()
    with shop.session() as (conn, shop_id, actor):
        conn.execute("INSERT INTO ledger_drafts (shop_id,id,text,actor_id) VALUES (%s,%s,'Raw entry',%s)",
                     (shop_id, draft, actor))
        conn.execute("INSERT INTO ledger_revisions (shop_id,draft_id,version,payload,actor_id) "
                     "VALUES (%s,%s,1,'{}',%s)", (shop_id, draft, actor))
        conn.execute("""INSERT INTO ledger_events (shop_id,id,draft_id,draft_version,idempotency_key,payload_hash,
                            actor_id,kind,total_paisa,paid_paisa,due_paisa,business_date,reason)
                        VALUES (%s,%s,%s,1,%s,'test',%s,%s,%s,%s,0,%s,%s)""",
                     (shop_id, event, draft, str(event), actor, kind, total, paid, day, reason))
        for n, item in enumerate(lines, 1):
            conn.execute("""INSERT INTO ledger_lines (shop_id,event_id,line_no,product_id,quantity,unit_price_paisa,
                                gross_paisa,discount_paisa,net_paisa,stock_delta,stock_value_delta_paisa,
                                counted_quantity,expected_quantity)
                            VALUES (%s,%s,%s,%s,%s,0,0,0,0,%s,%s,%s,%s)""",
                         (shop_id, event, n, item[0], item[1], item[2], item[3], item[4], item[5]))
        for n, entry in enumerate(journal, 1):
            conn.execute("INSERT INTO ledger_journal (shop_id,event_id,line_no,account,delta_paisa,category) "
                         "VALUES (%s,%s,%s,%s,%s,%s)", (shop_id, event, n, *(entry + (None,))[:3]))
        conn.execute("UPDATE ledger_drafts SET status = 'posted' WHERE (shop_id,id) = (%s,%s)", (shop_id, draft))
    return str(event)


def expense(shop, day, category, tender, amount):
    return raw(shop, "expense", day, total=amount, paid=amount,
               journal=[("operating_expense", amount, category), (tender, -amount)])


@pytest.fixture
def book(shop):
    milk = shop.product_id
    purchases = [post(shop, invoice("purchase", [line(milk, 10, 10000)], 100000, party=shop.supplier_id)),
                 post(shop, invoice("purchase", [line(milk, 10, 12000)], 0, party=shop.supplier_id))]
    sale = post(shop, invoice("sale", [line(milk, 6, 16000)], 30000, party=shop.customer_id, discount=6000))
    take(shop, sales_return(sale["event_id"], (1, 2, "resalable")))
    with shop.session() as (conn, shop_id, actor):
        receipt = create_settlement(conn, shop_id, actor, {"party_id": shop.customer_id, "amount_paisa": 25000,
                                                            "invoice_id": sale["event_id"]})
    approve(shop, receipt)
    take(shop, sales_return(sale["event_id"], (1, 1, "damaged"), payments=[("cash", 10000)]))
    take(shop, supplier_return(purchases[1]["event_id"], (1, 2, 24000)))
    take(shop, supplier_return(purchases[0]["event_id"], (1, 1, 10000), payments=[("wallet", 10000)]))
    tea = product(shop, "Tea", "packet")
    expense(shop, DAY1, "rent", "cash", 15000)
    expense(shop, DAY2, "rent", "cash", 3000)
    transport = expense(shop, DAY2, "transport", "wallet", 5000)
    raw(shop, "stock_count", DAY2, total=11000, reason="Shelf count",
        lines=[(milk, 1, -1, -11000, 12, 13)], journal=[("shrinkage", 11000), ("inventory", -11000)])
    raw(shop, "stock_count", DAY2, total=300, reason="Found tea",
        lines=[(tea, 3, 3, 300, 3, 0)], journal=[("inventory", 300), ("count_gain", -300)])
    reverse(shop, transport, DAY3)
    with shop.session() as (conn, _, _):
        today = conn.execute("SELECT business_date FROM ledger_events WHERE kind = 'sale'").fetchone()["business_date"]
    return SimpleNamespace(shop=shop, today=today, milk=milk, tea=tea, sale=sale["event_id"])


def read(shop, report, *args, **kwargs):
    """Run a report as the routes do: read only, as a role with the shop.read capability."""
    with session(shop.token, capability="shop.read") as (conn, shop_id, _):
        return report(conn, shop_id, *args, **kwargs)


def figures(shop, start=None, end=None):
    result = read(shop, reports.profit, start, end)["lines"]
    return {name: result[name]["paisa"] for name in LINES}


# ---- profit ------------------------------------------------------------------------------------------------

def test_profit_every_figure_over_the_whole_book(book):
    report = read(book.shop, reports.profit)
    assert (report["start"], report["end"]) == (None, None)
    assert report["note"] == "Profit depends on the costs and expenses that have been entered."
    assert figures(book.shop) == {
        "gross_sales": 90000, "sales_returns": 45000, "net_sales": 45000, "cogs": 33000, "gross_profit": 12000,
        "expenses": 18000, "shrinkage": 11000, "damage": 11000, "purchase_return_variance": -1000,
        "count_gains": 300, "operating_profit": -26700}
    # Expenses by category: rent 15,000 + 3,000, transport 5,000 less its reversal.
    assert [(c["category"], c["paisa"]) for c in report["lines"]["expenses"]["categories"]] == [
        ("rent", 18000), ("transport", 0)]
    # The summary agrees on the lines it also shows.
    stats = balances(book.shop)
    assert (stats["net_sales_paisa"], stats["cogs_paisa"]) == (45000, 33000)


def test_profit_by_business_date_including_both_edges_and_the_reversal_on_the_day_it_was_posted(book):
    day = book.today
    assert figures(book.shop, DAY1, DAY1)["expenses"] == 15000
    assert figures(book.shop, DAY1, DAY1)["operating_profit"] == -15000
    second = figures(book.shop, DAY2, DAY2)
    assert (second["expenses"], second["shrinkage"], second["count_gains"], second["operating_profit"]) == (
        8000, 11000, 300, -18700)
    third = figures(book.shop, DAY3, DAY3)             # the reversal counts here, not on the day of the expense
    assert (third["expenses"], third["operating_profit"]) == (-5000, 5000)
    assert read(book.shop, reports.profit, DAY3, DAY3)["lines"]["expenses"]["categories"] == [
        {"category": "transport", "paisa": -5000,
         "filter": {"account": "operating_expense", "category": "transport", "start": "2026-01-12",
                    "end": "2026-01-12"}}]
    today = figures(book.shop, day, day)
    assert today == {
        "gross_sales": 90000, "sales_returns": 45000, "net_sales": 45000, "cogs": 33000, "gross_profit": 12000,
        "expenses": 0, "shrinkage": 0, "damage": 11000, "purchase_return_variance": -1000, "count_gains": 0,
        "operating_profit": 2000}
    assert figures(book.shop, DAY1, DAY2)["operating_profit"] == -15000 - 18700
    assert figures(book.shop, DAY2, None)["operating_profit"] == -18700 + 5000 + 2000       # from a day on
    assert figures(book.shop, None, DAY1)["operating_profit"] == -15000                     # up to a day
    assert figures(book.shop, date(2026, 1, 13), date(2026, 1, 13))["operating_profit"] == 0   # an empty day
    assert figures(book.shop, DAY1, day)["operating_profit"] == -26700                      # the windows add up
    with pytest.raises(Problem) as backwards:
        read(book.shop, reports.profit, DAY2, DAY1)
    assert backwards.value.status == 422


def test_every_profit_line_opens_the_events_that_make_it(book):
    for start, end in ((None, None), (DAY2, DAY3), (book.today, book.today)):
        report = read(book.shop, reports.profit, start, end)["lines"]
        drilled = [(name, report[name]) for name in report if report[name]["filter"]]
        drilled += [(c["category"], c) for c in report["expenses"]["categories"]]
        assert {name for name, _ in drilled} >= {"gross_sales", "sales_returns", "cogs", "expenses", "shrinkage",
                                                 "damage", "purchase_return_variance", "count_gains", "rent",
                                                 "transport"} - ({"rent", "transport"} if start == book.today else set())
        for name, item in drilled:
            events, before = [], None
            while True:
                page = read(book.shop, reports.events, limit=3, before=before,
                            **{key: date.fromisoformat(value) if key in ("start", "end") else value
                               for key, value in item["filter"].items()})
                events += page["events"]
                before = page["next"]
                if before is None:
                    break
            total = sum(event["delta_paisa"] for event in events)
            credit_account = item["filter"]["account"] in ("sales", "count_gain")
            assert (-total if credit_account else total) == item["paisa"], (name, start, end)
            assert len({event["event_id"] for event in events}) == len(events)
    # Derived lines have no events of their own.
    report = read(book.shop, reports.profit)["lines"]
    assert [report[name]["filter"] for name in ("net_sales", "gross_profit", "operating_profit")] == [None] * 3


# ---- the event list ---------------------------------------------------------------------------------------

def every_event(shop, **filters):
    events, before, pages = [], None, 0
    while True:
        page = read(shop, reports.events, before=before, **filters)
        events += page["events"]
        pages += 1
        before = page["next"]
        if before is None:
            return events, pages


def test_paging_visits_every_event_once_newest_first_also_while_new_ones_post(book):
    shop = book.shop
    everything = read(shop, reports.events, limit=100)
    assert everything["next"] is None and len(everything["events"]) == 15
    ids = [event["event_id"] for event in everything["events"]]
    assert len(set(ids)) == 15
    assert everything["events"][0]["kind"] == "reversal" and everything["events"][-1]["text"] == "Opening cash"
    assert everything["events"][-1]["kind"] == "opening"

    first = read(shop, reports.events, limit=5)
    assert [e["event_id"] for e in first["events"]] == ids[:5] and first["next"] is not None
    new = post(shop, invoice("purchase", [line(book.milk, 1, 100)], 100))["event_id"]      # posted between pages
    second = read(shop, reports.events, limit=5, before=first["next"])
    assert [e["event_id"] for e in second["events"]] == ids[5:10]
    seen, before = [e["event_id"] for e in first["events"]], first["next"]
    while before is not None:
        page = read(shop, reports.events, limit=5, before=before)
        seen += [e["event_id"] for e in page["events"]]
        before = page["next"]
    assert seen == ids and new not in seen                      # none twice, none missed, the new one not slipped in
    assert read(shop, reports.events, limit=1)["events"][0]["event_id"] == new
    for limit in (1, 2, 7, 15, 16):
        events, pages = every_event(shop, limit=limit)
        assert len(events) == 16 and len({e["event_id"] for e in events}) == 16
        assert pages == -(-16 // limit)


def test_event_filters(book):
    shop = book.shop
    kinds = lambda **filters: sorted(e["kind"] for e in every_event(shop, **filters)[0])      # noqa: E731
    assert kinds(kind="sales_return") == ["sales_return"] * 2
    assert kinds(kind="stock_count") == ["stock_count"] * 2
    assert kinds(account="wallet") == ["expense", "purchase_return", "reversal"]
    assert kinds(party_id=book.shop.customer_id) == ["customer_receipt", "sale", "sales_return", "sales_return"]
    assert kinds(party_id=book.shop.supplier_id) == ["purchase"] * 2 + ["purchase_return"] * 2
    assert kinds(product_id=book.tea) == ["stock_count"]
    assert kinds(category="rent") == ["expense"] * 2
    assert kinds(account="operating_expense", category="transport") == ["expense", "reversal"]
    assert kinds(start=DAY2, end=DAY2) == ["expense", "expense", "stock_count", "stock_count"]
    assert kinds(end=DAY1) == ["expense"] and kinds(start=DAY3, end=DAY3) == ["reversal"]
    assert kinds(start=book.today) == ["customer_receipt", "opening", "purchase", "purchase", "purchase_return",
                                       "purchase_return", "sale", "sales_return", "sales_return"]
    assert kinds(kind="sale", account="cash") == ["sale"] and kinds(kind="sale", account="bank") == []
    # With an account filter every event carries that account's amount.
    assert sorted(e["delta_paisa"] for e in every_event(shop, account="sales_returns")[0]) == [15000, 30000]
    assert all(e["delta_paisa"] is None for e in every_event(shop, kind="sale")[0])
    for bad in ({"kind": "gift"}, {"account": "tips"}, {"category": "tea"}):
        with pytest.raises(Problem) as refused:
            read(shop, reports.events, **bad)
        assert refused.value.status == 422
    event = read(shop, reports.events, kind="sale")["events"][0]
    assert event == {"event_id": book.sale, "kind": "sale", "business_date": str(book.today), "total_paisa": 90000,
                     "party_name": "Aslam", "text": "Original owner entry", "delta_paisa": None}


# ---- tender books ---------------------------------------------------------------------------------------

def test_tender_book_opening_entries_and_closing(book):
    shop = book.shop
    cash = read(shop, reports.tender_book, "cash")
    assert (cash["opening_paisa"], cash["closing_paisa"], cash["next"]) == (0, 27000, None)
    assert [(e["kind"], e["delta_paisa"], e["balance_paisa"]) for e in cash["entries"]] == [
        ("opening", 100000, 100000), ("purchase", -100000, 0), ("sale", 30000, 30000),
        ("customer_receipt", 25000, 55000), ("sales_return", -10000, 45000), ("expense", -15000, 30000),
        ("expense", -3000, 27000)]
    assert cash["closing_paisa"] == balances(shop)["cash_paisa"]
    # A window: what stood before it opens it.
    window = read(shop, reports.tender_book, "cash", start=DAY2, end=DAY2)
    assert (window["opening_paisa"], window["closing_paisa"]) == (-15000, -18000)
    assert [(e["delta_paisa"], e["balance_paisa"]) for e in window["entries"]] == [(-3000, -18000)]
    today = read(shop, reports.tender_book, "cash", start=book.today)
    assert (today["opening_paisa"], today["closing_paisa"]) == (-18000, 27000)
    assert [e["balance_paisa"] for e in today["entries"]] == [82000, -18000, 12000, 37000, 27000]
    wallet = read(shop, reports.tender_book, "wallet")
    assert [(e["kind"], e["delta_paisa"], e["balance_paisa"]) for e in wallet["entries"]] == [
        ("purchase_return", 10000, 10000), ("expense", -5000, 5000), ("reversal", 5000, 10000)]
    assert (wallet["opening_paisa"], wallet["closing_paisa"]) == (0, 10000) == (0, balances(shop)["wallet_paisa"])
    assert read(shop, reports.tender_book, "bank") == {
        "tender": "bank", "start": None, "end": None, "opening_paisa": 0, "closing_paisa": 0, "entries": [],
        "next": None}
    for odd in ("cheque", "inventory"):
        with pytest.raises(Problem) as refused:
            read(shop, reports.tender_book, odd)
        assert refused.value.status == 422


def test_tender_book_pages_oldest_first_within_a_page_with_balances_that_follow_on(book):
    shop = book.shop
    pages, before = [], None
    while True:
        page = read(shop, reports.tender_book, "cash", limit=3, before=before)
        pages.append(page)
        before = page["next"]
        if before is None:
            break
    assert [len(p["entries"]) for p in pages] == [3, 3, 1]          # the newest three, then the three before, then one
    assert all((p["opening_paisa"], p["closing_paisa"]) == (0, 27000) for p in pages)
    flat = [e for p in reversed(pages) for e in p["entries"]]
    assert [e["balance_paisa"] for e in flat] == [100000, 0, 30000, 55000, 45000, 30000, 27000]
    assert len({e["event_id"] for e in flat}) == 7


# ---- stock valuation ---------------------------------------------------------------------------------------

def test_stock_valuation_per_product_and_total_equal_the_inventory_account(book):
    report = read(book.shop, reports.stock)
    assert report["products"] == [
        {"product_id": book.milk, "name": "Full Cream Milk 1 L", "unit": "bottle", "quantity": "12",
         "value_paisa": 132000, "average_cost_paisa": 11000},
        {"product_id": book.tea, "name": "Tea", "unit": "packet", "quantity": "3", "value_paisa": 300,
         "average_cost_paisa": 100}]
    assert report["total_paisa"] == 132300
    assert report["total_paisa"] == next(r["balance_paisa"] for r in read(
        book.shop, reports.trial_balance)["accounts"] if r["account"] == "inventory") == balances(
        book.shop)["inventory_paisa"]
    # A product with no stock left is not listed, and an awkward average is rounded half up.
    third = product(book.shop, "Flour")
    post(book.shop, invoice("purchase", [line(third, 3, 100)], 300))
    post(book.shop, invoice("sale", [line(third, 1, 150)], 150))
    flour = next(p for p in read(book.shop, reports.stock)["products"] if p["name"] == "Flour")
    assert (flour["quantity"], flour["value_paisa"], flour["average_cost_paisa"]) == ("2", 200, 100)
    post(book.shop, invoice("purchase", [line(third, 1, 101)], 101))                 # 3 on hand worth 301: 100.33
    post(book.shop, invoice("purchase", [line(third, 3, 17)], 51))                   # 6 worth 352: 58.67 -> 59
    flour = next(p for p in read(book.shop, reports.stock)["products"] if p["name"] == "Flour")
    assert (flour["quantity"], flour["value_paisa"], flour["average_cost_paisa"]) == ("6", 352, 59)
    post(book.shop, invoice("sale", [line(third, 6, 150)], 900))
    assert [p["name"] for p in read(book.shop, reports.stock)["products"]] == ["Full Cream Milk 1 L", "Tea"]


# ---- trial balance ----------------------------------------------------------------------------------------

def test_trial_balance_per_account_and_zero_at_any_through(book):
    report = read(book.shop, reports.trial_balance)
    assert report["through"] is None and report["total_paisa"] == 0
    assert {row["account"]: row["balance_paisa"] for row in report["accounts"]} == {
        "cash": 27000, "bank": 0, "wallet": 10000, "inventory": 132300, "receivable": 0, "payable": -96000,
        "opening_equity": -100000, "sales": -90000, "sales_returns": 45000, "cogs": 33000,
        "operating_expense": 18000, "shrinkage": 11000, "count_gain": -300, "damage": 11000,
        "purchase_return_variance": -1000}
    assert [row["account"] for row in report["accounts"]][:4] == ["cash", "bank", "wallet", "inventory"]
    early = read(book.shop, reports.trial_balance, DAY1)
    assert {row["account"]: row["balance_paisa"] for row in early["accounts"] if row["balance_paisa"]} == {
        "cash": -15000, "operating_expense": 15000}
    for through in (None, date(2025, 12, 31), DAY1, DAY2, DAY3, date(2026, 1, 13), book.today, date(2030, 1, 1)):
        result = read(book.shop, reports.trial_balance, through)
        assert result["total_paisa"] == 0 and sum(r["balance_paisa"] for r in result["accounts"]) == 0, through
    assert all(row["balance_paisa"] == 0 for row in read(book.shop, reports.trial_balance, date(2025, 12, 31))["accounts"])


# ---- Ask and the profit report agree -----------------------------------------------------------------------

def asked(shop, metric, start, end, entity=None):
    """Ask's answer for the metric, as run_prepared computes it from the reporting views."""
    spec = {"metric": metric, "entity": entity, "start": start, "end": end, "status": "ready"}
    params = {"end": end, **({"start": start} if start else {}), **({"entity": str(entity["id"])} if entity else {})}
    prepared = {"spec": spec, "disposition": "ready", "mode": "test", "arm": "test", "as_of": end, "message": "",
                "trace": [], "sql": build_query(spec, "entity" if entity else None), "params": params}
    with shop.session(readonly=True) as (conn, shop_id, _):
        return run_prepared(conn, shop_id, prepared)


def test_ask_net_sales_and_quantity_sold_agree_with_the_profit_report(book):
    shop = book.shop
    for start, last in ((None, None), (book.today, book.today), (DAY1, DAY3)):
        stop = str(date.fromordinal((last or date(2099, 12, 30)).toordinal() + 1))
        answer = asked(shop, "net_sales", str(start) if start else None, stop)
        assert answer["status"] == "answered" and answer["unit"] == "paisa"
        assert answer["value"] == figures(shop, start, last)["net_sales"], (start, last)
    whole = asked(shop, "net_sales", None, "2100-01-01")
    assert whole["value"] == 45000 and whole["answer"].startswith("Net sales for the shop")
    milk = {"id": book.milk, "name": "Full Cream Milk 1 L", "unit": "bottle"}
    sold = asked(shop, "sold_quantity", None, "2100-01-01", milk)
    assert sold["value"] == "3" and sold["answer"].startswith("Quantity sold, less returns for Full Cream Milk 1 L")


def test_a_reversed_sale_leaves_neither_ask_nor_the_report_with_its_sales(shop):
    milk = shop.product_id
    post(shop, invoice("purchase", [line(milk, 5, 10000)], 50000))
    post(shop, invoice("sale", [line(milk, 1, 15000)], 15000))
    gone = post(shop, invoice("sale", [line(milk, 2, 15000)], 30000))["event_id"]
    assert figures(shop)["net_sales"] == 45000
    reverse(shop, gone)
    now = figures(shop)           # the reversal gives back the sale's sales and its cost on the day it was posted
    assert (now["gross_sales"], now["net_sales"], now["cogs"]) == (15000, 15000, 10000)
    assert asked(shop, "net_sales", None, "2100-01-01")["value"] == 15000


def test_a_reversed_return_counts_again_in_both(shop):
    milk = shop.product_id
    post(shop, invoice("purchase", [line(milk, 5, 10000)], 50000))
    sale = post(shop, invoice("sale", [line(milk, 2, 15000)], 30000))["event_id"]
    returned = take(shop, sales_return(sale, (1, 1, "resalable"), payments=[("cash", 15000)]))
    assert figures(shop)["net_sales"] == 15000 == asked(shop, "net_sales", None, "2100-01-01")["value"]
    reverse(shop, returned["event_id"])
    assert figures(shop)["net_sales"] == 30000 == asked(shop, "net_sales", None, "2100-01-01")["value"]


# ---- another shop's data never appears --------------------------------------------------------------------

def test_another_shops_data_never_appears(book, new_shop):
    other = new_shop()
    mine = {
        "profit": read(book.shop, reports.profit), "events": read(book.shop, reports.events, limit=100),
        "stock": read(book.shop, reports.stock), "trial": read(book.shop, reports.trial_balance),
        "cash": read(book.shop, reports.tender_book, "cash"), "wallet": read(book.shop, reports.tender_book, "wallet")}
    post(other, invoice("purchase", [line(other.product_id, 4, 7000)], 28000, party=other.supplier_id))
    sale = post(other, invoice("sale", [line(other.product_id, 3, 9000)], 9000, party=other.customer_id))["event_id"]
    take(other, sales_return(sale, (1, 1, "resalable")))       # 9,000 of the 18,000 still owed
    expense(other, DAY2, "rent", "cash", 1234)
    raw(other, "stock_count", DAY2, total=7000, reason="Count",
        lines=[(other.product_id, 1, -1, -7000, 1, 2)], journal=[("shrinkage", 7000), ("inventory", -7000)])
    after = {
        "profit": read(book.shop, reports.profit), "events": read(book.shop, reports.events, limit=100),
        "stock": read(book.shop, reports.stock), "trial": read(book.shop, reports.trial_balance),
        "cash": read(book.shop, reports.tender_book, "cash"), "wallet": read(book.shop, reports.tender_book, "wallet")}
    assert after == mine                                            # nothing of the other shop leaked in
    others = {name: read(other, getattr(reports, name)) for name in ("profit", "stock", "trial_balance")}
    assert figures(other)["net_sales"] == 18000 and figures(other)["shrinkage"] == 7000
    assert figures(other)["expenses"] == 1234 and others["trial_balance"]["total_paisa"] == 0
    assert [p["quantity"] for p in others["stock"]["products"]] == ["1"]
    # Filtering by the other shop's product, party or event finds nothing here.
    assert read(book.shop, reports.events, product_id=other.product_id)["events"] == []
    assert read(book.shop, reports.events, party_id=other.customer_id)["events"] == []
    assert len(read(other, reports.events, limit=100)["events"]) == 1 + 5
    assert all(e["event_id"] not in {x["event_id"] for x in read(other, reports.events, limit=100)["events"]}
               for e in mine["events"]["events"])
