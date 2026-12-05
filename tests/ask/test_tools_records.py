"""find_records, balance and stock against the books (Phase 4 step 7).

The gold figures are hand-written SQL on the base tables as the writer, never the views or the tool under test.
The step 3 fixture shop (Track E E7) replaces these small books with the dev-set questions Q01 to Q16."""

from datetime import timedelta
from decimal import Decimal

from qwiklog.ask.reader import AskReader
from qwiklog.ask.tools import Tools
from qwiklog.ledger import reports
from qwiklog.platform.catalog import add_party
from helpers import shop_today
from test_corrections import settle
from test_posting import invoice, line, post


def tools_for(shop):
    return Tools(AskReader(shop.token), shop_today())


def party(shop, name, role, aliases=()):
    with shop.session() as (conn, shop_id, _):
        return str(add_party(conn, shop_id, {"name": name, "role": role, "aliases": list(aliases)})["id"])


def gold_balance(shop, party_id, account, through=None):
    with shop.session() as (conn, _, _):
        total = conn.execute(
            "SELECT COALESCE(SUM(j.delta_paisa), 0) AS t FROM ledger_journal j JOIN ledger_events e "
            "ON (e.shop_id, e.id) = (j.shop_id, j.event_id) WHERE j.account = %s AND j.party_id = %s "
            "AND (%s::date IS NULL OR e.business_date <= %s::date)",
            (account, party_id, through, through)).fetchone()["t"]
    return int(total) if account == "receivable" else -int(total)


def refs_by_name(tools):
    return {ref.name: label for label, ref in tools.session.refs.items()}


def test_find_records_exact_first_and_alternatives(shop):
    party(shop, "Islam", "customer")
    tools = tools_for(shop)
    text = tools.run("find_records", {"kind": "party", "search_words": ["Aslam", "اسلم"]})
    lines = text.splitlines()
    assert lines[0] == "r1: Aslam (customer, exact match)"
    assert "r2: Islam (customer)" in lines
    # Urdu script alone finds Aslam by his alias, exactly.
    assert tools.run("find_records", {"kind": "party", "search_words": ["اسلم"]}).splitlines()[0] == (
        "r1: Aslam (customer, exact match)")


def test_find_records_searches_every_party_role(shop):
    party(shop, "Noor Traders", "supplier")
    tools = tools_for(shop)
    text = tools.run("find_records", {"kind": "party", "search_words": ["Noor"]})
    assert text.splitlines()[0] == "r1: Noor (supplier, exact match)"
    assert "Noor Traders (supplier)" in text
    product = tools.run("find_records", {"kind": "product", "search_words": ["doodh"]})
    assert product == "r3: Full Cream Milk 1 L (product, bottle, exact match)"


def test_near_twins(shop):
    party(shop, "Islam", "customer")
    party(shop, "Ali Raza", "customer")
    party(shop, "Ali Wholesale", "supplier")
    tools = tools_for(shop)
    alis = tools.run("find_records", {"kind": "party", "search_words": ["Ali"]}).splitlines()
    assert {line.split(": ", 1)[1] for line in alis} >= {"Ali Raza (customer)", "Ali Wholesale (supplier)"}
    assert not any("exact match" in line for line in alis)
    assert tools.run("find_records", {"kind": "party", "search_words": ["zzqx"]}) == "No records like those words."


def test_other_shop_never_found(shop, new_shop):
    other = new_shop()
    party(other, "Aslam Other Shop", "customer")
    tools = tools_for(shop)
    text = tools.run("find_records", {"kind": "party", "search_words": ["Aslam", "Aslam Other Shop"]})
    assert "Other Shop" not in text
    ids = {ref.id for ref in tools.session.refs.values()}
    with other.session() as (conn, _, _):
        theirs = {str(row["id"]) for row in conn.execute("SELECT id FROM parties")}
    assert not ids & theirs


def test_balance_gold(shop):
    milk = shop.product_id
    islam = party(shop, "Islam", "customer")
    post(shop, invoice("purchase", [line(milk, 40, 10000)], 100000, party=shop.supplier_id))
    post(shop, invoice("sale", [line(milk, 6, 15000)], 40000, party=shop.customer_id))
    post(shop, invoice("sale", [line(milk, 10, 15000)], 0, party=islam))
    settle(shop, islam, 2000)
    tools = tools_for(shop)
    tools.run("find_records", {"kind": "party", "search_words": ["Aslam", "Islam", "Noor"]})
    names = refs_by_name(tools)

    aslam = tools.run("balance", {"party": names["Aslam"]})
    assert aslam == f"f1 = Rs 500.00 | what {{{names['Aslam']}}} owes the shop | through " + \
        tools.session.figures["f1"].end.strftime("%a %-d %b %Y")
    assert tools.session.figures["f1"].value == gold_balance(shop, shop.customer_id, "receivable") == 50000
    tools.run("balance", {"party": names["Islam"]})
    assert tools.session.figures["f2"].value == gold_balance(shop, islam, "receivable") == 148000
    noor = tools.run("balance", {"party": names["Noor"]})
    assert "what the shop owes {" in noor
    assert tools.session.figures["f3"].value == gold_balance(shop, shop.supplier_id, "payable") == 300000
    assert tools.session.figures["f3"].entries == {"account": "payable", "party_id": shop.supplier_id,
                                                   "end": shop_today().isoformat()}

    # As of a day: yesterday nothing was posted yet; a date label from a tool works the same as a day.
    yesterday = (shop_today() - timedelta(days=1)).isoformat()
    tools.run("balance", {"party": names["Aslam"], "period": {"kind": "as_of_date", "date": yesterday}})
    assert tools.session.figures["f4"].value == gold_balance(shop, shop.customer_id, "receivable", yesterday) == 0
    tools.session.date(shop_today(), "the day asked")
    tools.run("balance", {"party": names["Aslam"], "period": {"kind": "as_of_date", "date": "d1"}})
    assert tools.session.figures["f5"].value == 50000


def test_stock_gold(shop):
    milk = shop.product_id
    post(shop, invoice("purchase", [line(milk, 40, 10000)], 0, party=shop.supplier_id))
    post(shop, invoice("purchase", [line(milk, 10, 12000)], 0, party=shop.supplier_id))
    post(shop, invoice("sale", [line(milk, 20, 15000)], 300000))
    tools = tools_for(shop)
    tools.run("find_records", {"kind": "product", "search_words": ["milk"]})
    text = tools.run("stock", {"product": "r1"})
    assert text.splitlines()[0].startswith("f1 = 30 bottle | {r1} in stock now | through ")
    with shop.session() as (conn, shop_id, _):
        report = reports.stock(conn, shop_id)
    (row,) = [p for p in report["products"] if p["product_id"] == milk]
    assert tools.session.figures["f1"].value == Decimal(row["quantity"]) == 30
    assert tools.session.figures["f2"].value == row["value_paisa"]
    assert f"f2 = Rs {row['value_paisa'] // 100:,}.{row['value_paisa'] % 100:02d} | value of {{r1}}" in text

    every = tools.run("stock", {})
    assert every.splitlines()[0] == "r1: Full Cream Milk 1 L (product, bottle)"
    assert tools.session.figures["f3"].value == 30
