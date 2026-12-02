"""Figures that must net out returns and reversals, before any handler can post one.

The rows are written raw, as the table owner with the checks switched off inside a transaction that
is rolled back: only what summary() and receipt_detail() make of them is tested here."""

import os
from contextlib import contextmanager
from uuid import uuid4

import psycopg
from psycopg.rows import dict_row

from qwiklog.ledger import receipt_detail, summary
from test_posting import invoice, line, post

TABLES = ("ledger_drafts", "ledger_revisions", "ledger_events", "ledger_lines", "ledger_journal")


@contextmanager
def raw_books(shop):
    with shop.session() as (_, shop_id, actor):
        pass
    with psycopg.connect(os.environ["QWIKLOG_MIGRATOR_DSN"], row_factory=dict_row) as conn:
        conn.execute("SELECT set_config('app.shop_id', %s, true)", (shop_id,))
        for table in TABLES:
            conn.execute(f"ALTER TABLE {table} DISABLE TRIGGER USER")
        try:
            yield conn, shop_id, actor
        finally:
            conn.rollback()


def raw_event(conn, shop_id, actor, kind, original=None):
    draft, event = uuid4(), uuid4()
    conn.execute("INSERT INTO ledger_drafts (shop_id, id, text, version, status, actor_id) "
                 "VALUES (%s, %s, 'raw', 1, 'posted', %s)", (shop_id, draft, actor))
    conn.execute("INSERT INTO ledger_revisions (shop_id, draft_id, version, payload, actor_id) "
                 "VALUES (%s, %s, 1, '{}', %s)", (shop_id, draft, actor))
    conn.execute("""INSERT INTO ledger_events (shop_id, id, draft_id, draft_version, idempotency_key, payload_hash,
                    actor_id, kind, total_paisa, due_paisa, paid_paisa, original_event_id)
                    VALUES (%s, %s, %s, 1, %s, 'raw', %s, %s, 0, 0, 0, %s)""",
                 (shop_id, event, draft, str(event), actor, kind, original))
    return event


def raw_line(conn, shop_id, event, number, quantity, stock_delta, original_line_no):
    conn.execute("""INSERT INTO ledger_lines (shop_id, event_id, line_no, product_id, quantity, unit_price_paisa,
                    gross_paisa, discount_paisa, net_paisa, stock_delta, stock_value_delta_paisa, original_line_no)
                    VALUES (%s, %s, %s, (SELECT id FROM products WHERE shop_id = %s), %s, 0, 0, 0, 0, %s, 0, %s)""",
                 (shop_id, event, number, shop_id, quantity, stock_delta, original_line_no))


def test_net_sales_and_cost_subtract_returns(shop):
    post(shop, invoice("purchase", [line(shop.product_id, 10, 10000)], 100000))
    sale = post(shop, invoice("sale", [line(shop.product_id, 4, 15000)], 60000))["event_id"]
    with shop.session() as (conn, shop_id, _):
        before = summary(conn, shop_id)
    assert (before["net_sales_paisa"], before["cogs_paisa"]) == (60000, 40000)
    with raw_books(shop) as (conn, shop_id, actor):
        returned = raw_event(conn, shop_id, actor, "sales_return", sale)
        conn.execute("""INSERT INTO ledger_journal (shop_id, event_id, line_no, account, delta_paisa) VALUES
                        (%s, %s, 1, 'sales_returns', 15000), (%s, %s, 2, 'cogs', -10000)""",
                     (shop_id, returned, shop_id, returned))
        after = summary(conn, shop_id)
    assert (after["net_sales_paisa"], after["cogs_paisa"]) == (45000, 30000)


def test_returnable_leaves_out_write_offs_and_reversed_returns(shop):
    post(shop, invoice("purchase", [line(shop.product_id, 10, 10000)], 100000))
    sale = post(shop, invoice("sale", [line(shop.product_id, 6, 15000)], 90000))["event_id"]
    with shop.session() as (conn, shop_id, _):
        assert receipt_detail(conn, shop_id, sale)["returnable"] == [
            {"line_no": 1, "name": "Full Cream Milk 1 L", "unit": "bottle", "quantity": "6", "remaining": "6"}]
    with raw_books(shop) as (conn, shop_id, actor):
        damaged = raw_event(conn, shop_id, actor, "sales_return", sale)
        raw_line(conn, shop_id, damaged, 1, 2, 2, 1)          # two came back
        raw_line(conn, shop_id, damaged, 2, 2, -2, 1)         # and were written off: the same two, not two more
        undone = raw_event(conn, shop_id, actor, "sales_return", sale)
        raw_line(conn, shop_id, undone, 1, 1, 1, 1)
        raw_event(conn, shop_id, actor, "reversal", undone)   # the second return was reversed
        assert receipt_detail(conn, shop_id, sale)["returnable"][0]["remaining"] == "4"
        assert receipt_detail(conn, shop_id, undone)["reversed_by"] is not None
        raw_event(conn, shop_id, actor, "reversal", sale)
        assert receipt_detail(conn, shop_id, sale)["returnable"] == []   # a reversed sale has nothing to return
