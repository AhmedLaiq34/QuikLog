"""The books: purchases, expenses, profit and money_in (Phase 4 step 9).

Most tests read the hand-worked book of `tests/ledger/test_reports.py` (its docstring gives every figure), so the
tools are checked against the reports the product already shows. Profit is also checked on the six random books
of `tests/ledger/test_invariants.py`. The step 3 fixture shop adds the dev-set questions (Q10 to Q15, S07).
"""

from datetime import timedelta

import pytest

from helpers import shop_today
from qwiklog.ask.reader import AskReader
from qwiklog.ask.tools import CATEGORIES, PROFIT_LINES, Tools
from qwiklog.ledger import reports
from qwiklog.platform.db import session
from test_invariants import SEEDS, Run
from test_posting import invoice, line, post
import test_reports
from test_reports import DAY1, DAY2, DAY3, read
from test_returns import reverse

ALL = {"kind": "all_time"}
hand_book = test_reports.book      # the reports book fixture, under a name of its own here


def on(day):
    return {"kind": "on_date", "date": day.isoformat()}


def between(start, end):
    return {"kind": "between", "start": start.isoformat(), "end": end.isoformat()}


def tools_for(token, today=None):
    return Tools(AskReader(token), today or shop_today())


def figures(tools, name, args):
    """Run one tool and return the values of the figures it made, in order."""
    before = len(tools.session.figures)
    text = tools.run(name, args)
    assert not text.startswith("Error"), text
    return [figure.value for figure in list(tools.session.figures.values())[before:]]


def refs(tools, kind, words):
    tools.run("find_records", {"kind": kind, "search_words": words})
    return {ref.id: label for label, ref in tools.session.refs.items()}


# ---- purchases ----------------------------------------------------------------------------------------------

def test_purchases_bill_totals_and_returns_to_suppliers(hand_book):
    tools = tools_for(hand_book.shop.token, hand_book.today)
    refs(tools, "party", ["Noor"])
    named = refs(tools, "product", ["milk"])
    noor, milk = named[str(hand_book.shop.supplier_id)], named[str(hand_book.milk)]
    # 100,000 paid and 120,000 on credit from Noor; 24,000 and 10,000 went back.
    assert figures(tools, "purchases", {"period": ALL}) == [220000, 34000]
    assert figures(tools, "purchases", {"period": ALL, "party": noor}) == [220000, 34000]
    assert figures(tools, "purchases", {"period": ALL, "product": milk}) == [220000, 34000]
    assert figures(tools, "purchases", {"period": ALL, "product": milk, "party": noor}) == [220000, 34000]
    assert figures(tools, "purchases", {"period": on(DAY1)}) == [0, 0]
    with session(hand_book.shop.token, capability="shop.read") as (conn, _, _):
        gold = conn.execute(
            "SELECT COALESCE(SUM(total_paisa) FILTER (WHERE kind = 'purchase'), 0) AS bought, "
            "COALESCE(SUM(total_paisa) FILTER (WHERE kind = 'purchase_return'), 0) AS returned "
            "FROM ledger_events").fetchone()
    assert [gold["bought"], gold["returned"]] == [220000, 34000]


def test_a_reversed_purchase_is_not_counted(shop):
    post(shop, invoice("purchase", [line(shop.product_id, 5, 10000)], 0, party=shop.supplier_id))
    later = post(shop, invoice("purchase", [line(shop.product_id, 2, 12000)], 0, party=shop.supplier_id))
    reverse(shop, later["event_id"])
    tools = tools_for(shop.token)
    milk = refs(tools, "product", ["milk"])[str(shop.product_id)]
    assert figures(tools, "purchases", {"period": ALL}) == [50000, 0]
    assert figures(tools, "purchases", {"period": {"kind": "today"}, "product": milk}) == [50000, 0]
    customer = refs(tools, "party", ["Aslam"])[str(shop.customer_id)]
    assert tools.run("purchases", {"period": ALL, "party": customer}).startswith("Error: r")


# ---- expenses -----------------------------------------------------------------------------------------------

def test_expenses_gold(hand_book):
    tools = tools_for(hand_book.shop.token, hand_book.today)
    # Rent 15,000 and 3,000; transport 5,000 reversed on DAY3.
    assert figures(tools, "expenses", {"period": ALL}) == [18000, 18000]
    assert figures(tools, "expenses", {"period": ALL, "category": "rent"}) == [18000]
    assert figures(tools, "expenses", {"period": ALL, "category": "utilities"}) == [0]
    assert figures(tools, "expenses", {"period": on(DAY2)}) == [8000, 3000, 5000]
    assert figures(tools, "expenses", {"period": on(DAY3), "category": "transport"}) == [-5000]
    report = read(hand_book.shop, reports.profit, DAY1, DAY2)["lines"]["expenses"]
    assert figures(tools, "expenses", {"period": between(DAY1, DAY2)})[0] == report["paisa"] == 23000
    text = tools.run("expenses", {"period": ALL})
    assert "= Rs 180.00 | all expenses" in text and "rent expenses" in text and "transport" not in text


def test_an_unknown_category_is_an_error_text(hand_book):
    tools = tools_for(hand_book.shop.token, hand_book.today)
    text = tools.run("expenses", {"period": ALL, "category": "bijli"})
    assert text.startswith('Error: unknown category "bijli"')
    assert all(category in text for category in CATEGORIES)
    assert not tools.session.figures


# ---- profit -------------------------------------------------------------------------------------------------

def profit_of(tools, period):
    values = figures(tools, "profit", {"period": period})
    assert len(values) == len(PROFIT_LINES)
    return dict(zip(PROFIT_LINES, values))


def report_of(token, start, end):
    with session(token, capability="shop.read") as (conn, shop_id, _):
        lines = reports.profit(conn, shop_id, start, end)["lines"]
    return {name: lines[name]["paisa"] for name in PROFIT_LINES}


def test_profit_equals_reports_profit_on_the_hand_worked_book(hand_book):
    token, today = hand_book.shop.token, hand_book.today
    tools = tools_for(token, today)
    shapes = [(ALL, None, today), (on(DAY2), DAY2, DAY2), (on(DAY3), DAY3, DAY3), (between(DAY1, DAY2), DAY1, DAY2),
              ({"kind": "today"}, today, today), (between(DAY1, today), DAY1, today)]
    for period, start, end in shapes:
        assert profit_of(tools, period) == report_of(token, start, end), period
    assert profit_of(tools, ALL)["operating_profit"] == report_of(token, None, None)["operating_profit"]


@pytest.mark.parametrize("seed", SEEDS)
def test_profit_equals_reports_profit_on_the_invariant_seeds(disposable_database, seed):
    run = Run(seed).go()
    today = shop_today()
    tools = tools_for(run.token, today)
    for period, start, end in ((ALL, None, today), ({"kind": "today"}, today, today),
                               (between(today - timedelta(days=7), today), today - timedelta(days=7), today)):
        assert profit_of(tools, period) == report_of(run.token, start, end), (seed, period)


def test_profit_text_names_every_line_and_the_note(hand_book):
    tools = tools_for(hand_book.shop.token, hand_book.today)
    text = tools.run("profit", {"period": ALL})
    assert len(text.splitlines()) == 11 and text.splitlines()[0].startswith("f1 = ")
    assert "depends on the costs and expenses that have been entered" in text.splitlines()[-1]
    assert tools.run("profit", {"period": {"kind": "now"}}).startswith("Error: this needs a period of days")


# ---- money_in -----------------------------------------------------------------------------------------------

def test_money_in_gold(hand_book):
    token, today = hand_book.shop.token, hand_book.today
    tools = tools_for(token, today)
    for tender in ("cash", "bank", "wallet"):
        closing = read(hand_book.shop, reports.tender_book, tender)["closing_paisa"]
        assert figures(tools, "money_in", {"tender": tender}) == [closing]
    assert figures(tools, "money_in", {"tender": "cash"}) == [27000]
    assert figures(tools, "money_in", {"tender": "wallet"}) == [10000]
    as_of = {"kind": "as_of_date", "date": DAY2.isoformat()}
    assert figures(tools, "money_in", {"tender": "cash", "period": as_of}) == [-18000]
    assert figures(tools, "money_in", {"tender": "wallet", "period": as_of}) == [-5000]
    text = tools.run("money_in", {"tender": "cash"})
    assert "cash balance" in text and "Rs 270.00" in text


def test_money_in_refuses_a_flow_period(hand_book):
    tools = tools_for(hand_book.shop.token, hand_book.today)
    assert tools.run("money_in", {"tender": "cash", "period": ALL}).startswith("Error: this gives a balance")
    assert tools.run("money_in", {"tender": "cheque"}).startswith("Error: invalid arguments")


def test_a_future_period_is_refused(hand_book):
    tools = tools_for(hand_book.shop.token, hand_book.today)
    tomorrow = on(hand_book.today + timedelta(days=1))
    for name, args in (("purchases", {}), ("expenses", {}), ("profit", {})):
        assert tools.run(name, {"period": tomorrow, **args}).startswith("Error"), name
