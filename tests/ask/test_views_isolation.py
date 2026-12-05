"""The Ask role sees one shop, even with the SQL guard bypassed (Phase 4 step 6).

Each statement that is expected to fail runs in its own session, because a failed statement ends the transaction.
The bearer token is the only credential form until Phase 2 step 1 adds the session form."""

import os
from hashlib import sha256

import psycopg
import pytest

from helpers import VIEWS, as_ask_reader
from qwiklog.platform.catalog import add_party
from qwiklog.ledger import confirm
from test_posting import draft, invoice, line, post

RS_99000 = 9_900_000


def other_shop(new_shop):
    """Other Shop: its own Aslam, who owes Rs 99,000."""
    shop = new_shop()
    with shop.session() as (conn, shop_id, _):
        aslam = str(add_party(conn, shop_id, {"name": "Aslam Other", "role": "customer", "aliases": []})["id"])
    post(shop, invoice("purchase", [line(shop.product_id, 100, 99000)], 0, party=shop.supplier_id))
    post(shop, invoice("sale", [line(shop.product_id, 99, 100000)], 0, party=aslam))
    return shop, aslam


def shop_id_of(shop):
    with shop.session() as (_, shop_id, _):
        return shop_id


def own_ids(shop):
    """Every id of a shop that a view could show, read as the writer."""
    with shop.session() as (conn, _, _):
        return {str(row[key]) for query, key in (
            ("SELECT id FROM products", "id"), ("SELECT id FROM parties", "id"),
            ("SELECT id FROM ledger_events", "id")) for row in conn.execute(query)}


def view_ids(token, extra=()):
    """Every id and amount the shop's Ask session sees in the six views and in queries that join them."""
    queries = [f"SELECT * FROM ask.{view}" for view in VIEWS] + list(extra)
    seen, amounts = set(), set()
    with as_ask_reader(token) as conn:
        for query in queries:
            for row in conn.execute(query):
                for key, value in row.items():
                    if key.endswith("_id") and value is not None:
                        seen.add(str(value))
                    if key.endswith("_paisa") and value is not None:
                        amounts.add(value)
    return seen, amounts


JOINS = (
    "SELECT e.event_id, e.party_id, p.party_id AS joined_party_id, e.total_paisa FROM ask.entries e "
    "FULL JOIN ask.parties p ON p.party_id = e.party_id",
    "SELECT s.event_id, s.product_id, j.party_id, j.delta_paisa FROM ask.sale_lines s "
    "JOIN ask.journal j ON j.event_id = s.event_id",
    "SELECT l.event_id, l.product_id, pr.product_id AS joined_product_id, l.net_paisa FROM ask.entry_lines l "
    "RIGHT JOIN ask.products pr ON pr.product_id = l.product_id",
)


def test_two_shops_every_view(shop, new_shop):
    other, aslam = other_shop(new_shop)
    post(shop, invoice("purchase", [line(shop.product_id, 5, 10000)], 0, party=shop.supplier_id))
    post(shop, invoice("sale", [line(shop.product_id, 2, 15000)], 0, party=shop.customer_id))
    mine, theirs = own_ids(shop), own_ids(other)
    assert aslam in theirs

    seen, amounts = view_ids(shop.token, JOINS)
    assert seen and seen <= mine
    assert not seen & theirs
    assert RS_99000 not in amounts

    seen, amounts = view_ids(other.token, JOINS)
    assert aslam in seen and RS_99000 in amounts
    assert not seen & mine


def clear(conn, shop_id="", token_hash=""):
    conn.execute("SELECT set_config('app.shop_id', %s, true), set_config('app.token_hash', %s, true)",
                 (shop_id, token_hash))


def test_unset_shop_gives_no_rows(shop, new_shop):
    other_shop(new_shop)
    for view in VIEWS:
        with as_ask_reader(shop.token) as conn:
            clear(conn)
            assert conn.execute(f"SELECT * FROM ask.{view}").fetchall() == [], view
    # A plain reader connection that never authenticated: nothing set at all.
    with psycopg.connect(os.environ["QWIKLOG_READER_DSN"]) as conn:
        conn.execute("SET LOCAL ROLE qwiklog_ask_reader")
        for view in VIEWS:
            assert conn.execute(f"SELECT * FROM ask.{view}").fetchall() == [], view


def test_a_wrong_shop_setting_gives_no_rows(shop, new_shop):
    other, _ = other_shop(new_shop)
    other_id = shop_id_of(other)
    mine = sha256(shop.token.encode()).hexdigest()
    for view in VIEWS:
        with as_ask_reader(shop.token) as conn:
            clear(conn, other_id, mine)
            assert conn.execute(f"SELECT * FROM ask.{view}").fetchall() == [], view


def refused(token, statement, *errors):
    """Run one statement in its own Ask session and return the database's refusal."""
    with pytest.raises(errors or psycopg.Error) as caught, as_ask_reader(token) as conn:
        conn.execute(statement)
    return caught.value


def test_bypassed_guard_cannot_cross_shops(shop, new_shop):
    other, aslam = other_shop(new_shop)
    theirs = own_ids(other)
    other_id = shop_id_of(other)

    # Setting another shop's id with this credential's hash, then reading: nothing.
    with as_ask_reader(shop.token) as conn:
        conn.execute("SELECT set_config('app.shop_id', %s, true)", (other_id,))
        for view in VIEWS:
            assert conn.execute(f"SELECT * FROM ask.{view}").fetchall() == []

    # The 3-second timeout stops a long query.
    refused(shop.token, "SELECT pg_sleep(10)", psycopg.errors.QueryCanceled)
    # No extension, file, large object or program access.
    for statement in ("SELECT * FROM dblink('dbname=postgres', 'SELECT 1') AS t(x int)",
                      "SELECT pg_read_file('/etc/passwd')",
                      "SELECT lo_import('/etc/passwd')",
                      "SELECT lo_export(1, '/tmp/qwiklog_ask_test')",
                      "COPY (SELECT 1) TO PROGRAM 'true'",
                      "COPY (SELECT 1) TO '/tmp/qwiklog_ask_test'"):
        error = refused(shop.token, statement)
        assert other_id not in str(error) and aslam not in str(error)

    # RESET ROLE gives back qwiklog_reader: still one shop, and no credentials or drafts.
    with as_ask_reader(shop.token) as conn:
        conn.execute("RESET ROLE")
        assert conn.execute("SELECT current_user AS u").fetchone()["u"] == "qwiklog_reader"
        events = {str(row["id"]) for row in conn.execute("SELECT id FROM ledger_events")}
        assert events and not events & theirs
    with as_ask_reader(shop.token) as conn:
        conn.execute("RESET ROLE")
        conn.execute("SELECT set_config('app.shop_id', %s, true)", (other_id,))
        assert conn.execute("SELECT id FROM ledger_events").fetchall() == []
    for table in ("shop_credentials", "ledger_drafts"):
        with pytest.raises(psycopg.errors.InsufficientPrivilege), as_ask_reader(shop.token) as conn:
            conn.execute("RESET ROLE")
            conn.execute(f"SELECT * FROM public.{table}")


class Undo(Exception):
    pass


def test_an_unposted_draft_is_not_visible(shop):
    """A draft approved inside a transaction that then rolls back leaves no row; nor does an unapproved one."""
    post(shop, invoice("purchase", [line(shop.product_id, 5, 10000)], 0, party=shop.supplier_id))
    with as_ask_reader(shop.token) as conn:
        before = conn.execute("SELECT count(*) AS n FROM ask.entries").fetchone()["n"]
    review = draft(shop, invoice("sale", [line(shop.product_id, "0.5", 15000)], 7500))
    with pytest.raises(Undo), shop.session() as (conn, shop_id, actor_id):
        receipt = confirm(conn, shop_id, actor_id, review["id"], review["version"], "unposted-draft")
        assert conn.execute("SELECT 1 FROM ledger_events WHERE id = %s", (receipt["event_id"],)).fetchone()
        raise Undo
    with as_ask_reader(shop.token) as conn:
        assert conn.execute("SELECT count(*) AS n FROM ask.entries").fetchone()["n"] == before
