"""The six ask views: their exact columns, and that they say what the ledger says (Phase 4 step 5).

Phase 2 edits this exact-column list when migrations 017 and 022 (M6, M11) change the views. Until the
step 3 fixture shop exists, the books are a small one posted here through the product's own handlers."""

import os
from collections import Counter

import psycopg

from helpers import VIEWS, as_ask_reader
from test_corrections import reverse
from test_posting import invoice, line, post
from test_returns import sales_return, take

COLUMNS = {
    "products": ["product_id", "name", "unit", "sale_price_paisa", "aliases"],
    "parties": ["party_id", "name", "role", "aliases"],
    "entries": ["event_id", "posting_seq", "business_date", "reference_date", "kind", "party_id", "party_name",
                "total_paisa", "paid_paisa", "due_paisa", "credit_paisa", "reason", "original_event_id",
                "original_kind", "reversed", "bill_kind", "bill_sign", "tenders"],
    "entry_lines": ["event_id", "line_no", "business_date", "kind", "original_kind", "product_id", "product_name",
                    "unit", "quantity", "unit_price_paisa", "gross_paisa", "discount_paisa", "net_paisa",
                    "stock_delta", "stock_value_delta_paisa", "condition", "counted_quantity",
                    "expected_quantity"],
    "journal": ["event_id", "line_no", "business_date", "kind", "account", "delta_paisa", "party_id", "category"],
    "sale_lines": ["event_id", "line_no", "business_date", "party_id", "product_id", "product_name", "unit",
                   "effect", "quantity", "net_paisa"],
}


def books(shop):
    """A purchase, two sales, the second reversed, then a return of part of the first (two resalable, one
    damaged). Returns the event ids by name."""
    milk = shop.product_id
    bought = post(shop, invoice("purchase", [line(milk, 20, 10000)], 0, party=shop.supplier_id))["event_id"]
    credit = post(shop, invoice("sale", [line(milk, 6, 15000)], 40000, party=shop.customer_id))["event_id"]
    cash = post(shop, invoice("sale", [line(milk, 2, 15000)], 30000))["event_id"]
    undone = reverse(shop, cash)["event_id"]
    returned = take(shop, sales_return(credit, (1, 2, "resalable"), (1, 1, "damaged")))["event_id"]
    return {"bought": bought, "credit": credit, "cash": cash, "returned": returned, "undone": undone}


def test_every_view_has_its_columns(disposable_database):
    assert set(COLUMNS) == set(VIEWS)
    with psycopg.connect(os.environ["QWIKLOG_MIGRATOR_DSN"]) as conn:
        for view, columns in COLUMNS.items():
            found = [row[0] for row in conn.execute(
                "SELECT column_name FROM information_schema.columns WHERE table_schema = 'ask' "
                "AND table_name = %s ORDER BY ordinal_position", (view,))]
            assert found == columns, view


def test_the_views_follow_the_ledger(shop):
    ids = books(shop)
    with shop.session() as (conn, _, _):
        events = conn.execute("SELECT count(*) AS n FROM ledger_events").fetchone()["n"]
        accounts = {row["account"]: row["total"] for row in conn.execute(
            "SELECT account, sum(delta_paisa) AS total FROM ledger_journal GROUP BY account")}
    with shop.session(readonly=True) as (conn, _, _):
        reported = {str(row["product_id"]): (row["quantity"], row["net"]) for row in conn.execute(
            "SELECT product_id, sum(quantity) AS quantity, sum(net_paisa) AS net FROM report_sale_lines "
            "GROUP BY product_id")}
    with as_ask_reader(shop.token) as conn:
        entries = conn.execute("SELECT * FROM ask.entries").fetchall()
        asked = {str(row["product_id"]): (row["quantity"], row["net"]) for row in conn.execute(
            "SELECT product_id, sum(quantity) AS quantity, sum(net_paisa) AS net FROM ask.sale_lines "
            "GROUP BY product_id")}
        journal = {row["account"]: row["total"] for row in conn.execute(
            "SELECT account, sum(delta_paisa) AS total FROM ask.journal GROUP BY account")}
        effects = Counter(row["effect"] for row in conn.execute("SELECT effect FROM ask.sale_lines"))
        written_off = conn.execute(
            "SELECT count(*) AS n FROM ask.entry_lines WHERE event_id = %s AND condition = 'damaged' "
            "AND stock_delta < 0", (ids["returned"],)).fetchone()["n"]

    assert len(entries) == events
    by_id = {str(row["event_id"]): row for row in entries}
    # Two sales and a purchase, less the reversed sale.
    assert sum(row["bill_sign"] for row in entries) == 2
    assert by_id[ids["cash"]]["reversed"] and not by_id[ids["credit"]]["reversed"]
    assert (by_id[ids["undone"]]["bill_kind"], by_id[ids["undone"]]["bill_sign"]) == ("sale", -1)
    assert by_id[ids["undone"]]["original_kind"] == "sale"
    assert by_id[ids["returned"]]["bill_sign"] == 0
    assert by_id[ids["cash"]]["tenders"] == ["cash"]
    assert by_id[ids["credit"]]["party_name"] is not None
    # Sold 6 + 2, the 2 reversed, 3 returned (resalable or damaged): 3 net, as the profit report says.
    assert asked == reported
    assert asked[shop.product_id][0] == 3 and asked[shop.product_id][1] == 45000
    assert effects == {"sold": 3, "returned": 2}
    assert written_off == 1           # in entry_lines, but not counted again in sale_lines
    assert journal == accounts


def test_reader_role_reads_the_views_as_the_api_does(shop, new_shop):
    other = new_shop()
    with as_ask_reader(shop.token) as conn:
        assert conn.execute("SELECT current_user AS u").fetchone()["u"] == "qwiklog_ask_reader"
        products = {str(row["product_id"]) for row in conn.execute("SELECT product_id FROM ask.products")}
        parties = {str(row["party_id"]) for row in conn.execute("SELECT party_id FROM ask.parties")}
    assert shop.product_id in products and other.product_id not in products
    assert {shop.customer_id, shop.supplier_id} <= parties
    assert not {other.customer_id, other.supplier_id} & parties
