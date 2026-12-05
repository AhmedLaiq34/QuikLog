"""The sales family: sales, sales_by_day, sales_by_customer and credit_bills (Phase 4 step 8).

Gold is hand-worked below and checked against hand-written SQL on the base tables as the writer. The step 3
fixture shop replaces this book with the dev-set questions (Q04, Q05, Q07, Q08, S02, S03, S04, S06, Q25).

The book (T is today; milk was bought at Rs 100 a bottle and sells at Rs 150):
    T    purchase 40 milk on credit from Noor; purchase 20 tea on credit
    T-2  cash sale, 3 milk                                   45,000   (written raw, on its own date)
    T-1  cash sale, 9 milk                                  135,000   (written raw)
    T    Aslam, 6 milk, paid 40,000 (due 50,000)              90,000
    T    Islam, 3 milk, on credit (due 45,000)                45,000
    T    cash sale, 4 tea at Rs 80, reversed the same day     32,000 - 32,000
    T    Islam, 1 milk on credit, reversed the same day       15,000 - 15,000
    T    Aslam returns 1 milk, damaged, off his debt         -15,000
Net sales: T-2 45,000; T-1 135,000; T 120,000; all 300,000. Milk sold net of returns: 20.
"""

from datetime import timedelta
from decimal import Decimal
from uuid import uuid4

import pytest

from helpers import shop_today
from qwiklog.ask.reader import AskReader
from qwiklog.ask.tools import Tools
from qwiklog.platform.catalog import add_party
from test_corrections import reverse
from test_posting import invoice, line, post
from test_returns import product, sales_return, take

T = shop_today()
COST, PRICE = 10000, 15000


def raw_sale(shop, day, product_id, quantity):
    """A cash sale written raw as the writer on an earlier business date. The database's checks still run."""
    draft, event = uuid4(), uuid4()
    total, cost = quantity * PRICE, quantity * COST
    with shop.session() as (conn, shop_id, actor):
        conn.execute("INSERT INTO ledger_drafts (shop_id,id,text,actor_id) VALUES (%s,%s,'Raw sale',%s)",
                     (shop_id, draft, actor))
        conn.execute("INSERT INTO ledger_revisions (shop_id,draft_id,version,payload,actor_id) "
                     "VALUES (%s,%s,1,'{}',%s)", (shop_id, draft, actor))
        conn.execute("""INSERT INTO ledger_events (shop_id,id,draft_id,draft_version,idempotency_key,payload_hash,
                            actor_id,kind,total_paisa,paid_paisa,due_paisa,business_date)
                        VALUES (%s,%s,%s,1,%s,'test',%s,'sale',%s,%s,0,%s)""",
                     (shop_id, event, draft, str(event), actor, total, total, day))
        conn.execute("""INSERT INTO ledger_lines (shop_id,event_id,line_no,product_id,quantity,unit_price_paisa,
                            gross_paisa,discount_paisa,net_paisa,stock_delta,stock_value_delta_paisa)
                        VALUES (%s,%s,1,%s,%s,%s,%s,0,%s,%s,%s)""",
                     (shop_id, event, product_id, quantity, PRICE, total, total, -quantity, -cost))
        for n, (account, delta) in enumerate((("cash", total), ("sales", -total), ("cogs", cost),
                                              ("inventory", -cost)), 1):
            conn.execute("INSERT INTO ledger_journal (shop_id,event_id,line_no,account,delta_paisa) "
                         "VALUES (%s,%s,%s,%s,%s)", (shop_id, event, n, account, delta))
        conn.execute("UPDATE ledger_drafts SET status = 'posted' WHERE (shop_id,id) = (%s,%s)", (shop_id, draft))
    return str(event)


@pytest.fixture
def book(shop):
    milk = shop.product_id
    tea = product(shop, "Tea", "packet")
    with shop.session() as (conn, shop_id, _):
        islam = str(add_party(conn, shop_id, {"name": "Islam", "role": "customer", "aliases": []})["id"])
    post(shop, invoice("purchase", [line(milk, 40, COST)], 0, party=shop.supplier_id))
    post(shop, invoice("purchase", [line(tea, 20, 5000)], 0, party=shop.supplier_id))
    raw_sale(shop, T - timedelta(days=2), milk, 3)
    raw_sale(shop, T - timedelta(days=1), milk, 9)
    aslam_sale = post(shop, invoice("sale", [line(milk, 6, PRICE)], 40000, party=shop.customer_id))["event_id"]
    post(shop, invoice("sale", [line(milk, 3, PRICE)], 0, party=islam))
    reverse(shop, post(shop, invoice("sale", [line(tea, 4, 8000)], 32000))["event_id"])
    reverse(shop, post(shop, invoice("sale", [line(milk, 1, PRICE)], 0, party=islam))["event_id"])
    take(shop, sales_return(aslam_sale, (1, 1, "damaged")))
    tools = Tools(AskReader(shop.token), T)
    tools.run("find_records", {"kind": "product", "search_words": ["milk", "tea"]})
    tools.run("find_records", {"kind": "party", "search_words": ["Aslam", "Islam"]})
    refs = {ref.name: label for label, ref in tools.session.refs.items()}
    return tools, refs, islam


def gold_net(shop, start, end):
    with shop.session() as (conn, _, _):
        return -int(conn.execute(
            "SELECT COALESCE(SUM(j.delta_paisa), 0) AS t FROM ledger_journal j JOIN ledger_events e "
            "ON (e.shop_id, e.id) = (j.shop_id, j.event_id) WHERE j.account IN ('sales', 'sales_returns') "
            "AND (%s::date IS NULL OR e.business_date >= %s::date) AND e.business_date <= %s::date",
            (start, start, end, )).fetchone()["t"])


def last(tools):
    return list(tools.session.figures.values())[-1]


def ask_sales(tools, period, **args):
    text = tools.run("sales", {"period": period, **args})
    assert not text.startswith("Error"), text
    return last(tools).value


def test_sales_gold(shop, book):
    tools, refs, _ = book
    today, yesterday, everything = {"kind": "today"}, {"kind": "yesterday"}, {"kind": "all_time"}
    assert ask_sales(tools, today) == gold_net(shop, T, T) == 120000
    assert ask_sales(tools, yesterday) == gold_net(shop, T - timedelta(days=1), T - timedelta(days=1)) == 135000
    assert ask_sales(tools, everything) == gold_net(shop, None, T) == 300000
    assert ask_sales(tools, {"kind": "last_n_days", "days": 2}) == 255000
    assert ask_sales(tools, {"kind": "between", "start": (T - timedelta(days=2)).isoformat(),
                             "end": (T - timedelta(days=1)).isoformat()}) == 180000
    assert ask_sales(tools, everything, product=refs["Full Cream Milk 1 L"], measure="quantity") == 20
    assert ask_sales(tools, today, product=refs["Tea"], measure="quantity") == 0      # the reversed tea sale
    assert ask_sales(tools, today, product=refs["Tea"]) == 0
    text = tools.run("sales", {"period": today})
    assert text.startswith("f") and "Rs 1,200.00 | net sales of the whole shop, less returns" in text
    quantity = tools.run("sales", {"period": everything, "product": refs["Full Cream Milk 1 L"], "measure": "quantity"})
    assert f"= 20 bottle | {{{refs['Full Cream Milk 1 L']}}} sold, less returns | through " in quantity


def test_sales_measures_agree(book):
    tools, refs, _ = book
    milk = refs["Full Cream Milk 1 L"]
    for period in ({"kind": "today"}, {"kind": "all_time"}):
        for which in ({}, {"product": milk}):
            net = ask_sales(tools, period, **which)
            gross = ask_sales(tools, period, measure="gross_amount", **which)
            returned = ask_sales(tools, period, measure="returned_amount", **which)
            assert gross - returned == net, (period, which)
    assert ask_sales(tools, {"kind": "today"}, measure="returned_amount") == 15000
    assert ask_sales(tools, {"kind": "today"}, product=milk, measure="returned_quantity") == Decimal(1)
    # On a day with one product sold, the product's net sales are the shop's.
    assert ask_sales(tools, {"kind": "yesterday"}, product=milk) == ask_sales(tools, {"kind": "yesterday"})
    assert ask_sales(tools, {"kind": "all_time"}, product=milk) == ask_sales(tools, {"kind": "all_time"})


def test_sales_by_day(book):
    tools, _, _ = book
    text = tools.run("sales_by_day", {"period": {"kind": "all_time"}})
    days = [(d.value, d.description) for d in tools.session.dates.values()]
    assert days == [(T - timedelta(days=1), "the day with the best sales"),
                    (T, "the day with the next best sales"),
                    (T - timedelta(days=2), "the day with the next best sales")]
    assert [f.value for f in tools.session.figures.values()] == [135000, 120000, 45000]
    assert text.splitlines()[0] == f"d1 = {(T - timedelta(days=1)).isoformat()} | the day with the best sales"
    assert text.splitlines()[1].startswith("f1 = Rs 1,350.00 | net sales on {d1} | ")
    tools.run("sales_by_day", {"period": {"kind": "all_time"}, "top": 1})
    assert len(tools.session.figures) == 4
    # A date label a tool returned can be used as a period.
    assert ask_sales(tools, {"kind": "on_date", "date": "d1"}) == 135000


def test_sales_by_customer(book):
    tools, refs, _ = book
    text = tools.run("sales_by_customer", {"period": {"kind": "all_time"}})
    lines = text.splitlines()
    assert lines[0] == f"{refs['Aslam']}: Aslam (customer)"
    assert f"net sales to {{{refs['Aslam']}}}, less returns" in lines[1] and "Rs 750.00" in lines[1]
    assert lines[2] == f"{refs['Islam']}: Islam (customer)" and "Rs 450.00" in lines[3]
    assert lines[-1] == "Sales with no named customer are not listed."
    assert tools.run("sales_by_customer", {"period": {"kind": "yesterday"}}).splitlines() == [
        "No sales to a named customer on those days.", "Sales with no named customer are not listed."]


def test_credit_bills(book):
    tools, refs, _ = book
    text = tools.run("credit_bills", {"period": {"kind": "today"}})
    count, total, unpaid = list(tools.session.figures.values())[-3:]
    # Aslam's (due 50,000) and Islam's (due 45,000); Islam's reversed credit sale counts once and back out.
    assert (count.value, total.value, unpaid.value) == (2, 135000, 95000)
    assert text.splitlines()[0].startswith("f1 = 2 | credit sales bills | ")
    assert "unpaid part (udhaar) of those bills when they were made" in text
    tools.run("credit_bills", {"period": {"kind": "today"}, "party": refs["Islam"]})
    count, total, unpaid = list(tools.session.figures.values())[-3:]
    assert (count.value, total.value, unpaid.value) == (1, 45000, 45000)
    assert f"credit sales bills to {{{refs['Islam']}}}" == count.description
    tools.run("credit_bills", {"period": {"kind": "yesterday"}})
    assert [f.value for f in list(tools.session.figures.values())[-3:]] == [0, 0, 0]
    assert tools.run("credit_bills", {"period": {"kind": "today"}, "party": refs["Tea"]}) == (
        f"Error: {refs['Tea']} is a product, not a customer.")


def test_a_future_or_balance_period_is_refused(book):
    tools, _, _ = book
    assert tools.run("sales", {"period": {"kind": "future"}}) == (
        "Error: the books cannot answer a question about the future")
    tomorrow = (T + timedelta(days=1)).isoformat()
    assert tools.run("sales", {"period": {"kind": "on_date", "date": tomorrow}}) == (
        "Error: the books cannot answer a question about the future")
    for name in ("sales", "sales_by_day", "sales_by_customer", "credit_bills"):
        assert tools.run(name, {"period": {"kind": "now"}}).startswith("Error: this needs a period of days")
    assert tools.run("sales", {"period": {"kind": "today"}, "top": 3}).startswith("Error: invalid arguments")
    assert tools.run("sales_by_day", {"period": {"kind": "today"}, "top": 11}).startswith("Error: invalid arguments")


def test_quantity_needs_a_product(book):
    tools, _, _ = book
    for measure in ("quantity", "returned_quantity"):
        assert tools.run("sales", {"period": {"kind": "today"}, "measure": measure}) == (
            "Error: a quantity needs a product: pass a product ref from find_records")
