"""A party's statement from the journal: the cutoff, paging and the running balance."""

import os
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import psycopg
import pytest

from qwiklog.ledger import create_settlement, party_statement
from test_posting import approve, balances, invoice, line, post


def today():
    return datetime.now(ZoneInfo("Asia/Karachi")).date()


def backdate(shop, event_id, days):
    """Move a posted event to an earlier business day, as the owner of the tables."""
    with shop.session() as (_, shop_id, _):
        pass
    with psycopg.connect(os.environ["QWIKLOG_MIGRATOR_DSN"]) as conn:
        conn.execute("SELECT set_config('app.shop_id', %s, true)", (shop_id,))
        conn.execute("UPDATE ledger_events SET business_date = business_date - %s WHERE id = %s", (days, event_id))


def statement(shop, party, **window):
    with shop.session() as (conn, shop_id, _):
        return party_statement(conn, shop_id, party, **window)


def pay(shop, party, amount, tender="cash", invoice_id=None):
    body = {"party_id": party, "amount_paisa": amount, "tender": tender}
    if invoice_id:
        body["invoice_id"] = invoice_id
    with shop.session() as (conn, shop_id, actor):
        review = create_settlement(conn, shop_id, actor, body)
    return approve(shop, review)["event_id"]


@pytest.fixture
def history(shop):
    """Aslam buys 30000 on credit three days ago, pays 10000 two days ago, buys 20000 more yesterday
    and pays 5000 today, which settles the oldest sale first."""
    post(shop, invoice("purchase", [line(shop.product_id, 10, 10000)], 100000))
    first = post(shop, invoice("sale", [line(shop.product_id, 2, 15000)], 0, party=shop.customer_id))["event_id"]
    first_payment = pay(shop, shop.customer_id, 10000, invoice_id=first)
    second = post(shop, invoice("sale", [line(shop.product_id, 1, 20000)], 0, party=shop.customer_id))["event_id"]
    last_payment = pay(shop, shop.customer_id, 5000, tender="bank")
    for event, days in ((first, 3), (first_payment, 2), (second, 1)):
        backdate(shop, event, days)
    return first, first_payment, second, last_payment


def rows(result):
    return [(e["event_id"], e["kind"], e["delta_paisa"], e["balance_paisa"], e["outstanding_paisa"])
            for e in result["entries"]]


def test_running_balance_and_outstanding_with_no_cutoff(shop, history):
    first, first_payment, second, last_payment = history
    result = statement(shop, shop.customer_id)
    assert rows(result) == [
        (first, "sale", 30000, 30000, 15000),
        (first_payment, "customer_receipt", -10000, 20000, None),
        (second, "sale", 20000, 40000, 20000),
        (last_payment, "customer_receipt", -5000, 35000, None),
    ]
    assert result["balance_paisa"] == 35000 and result["next"] is None
    assert [e["business_date"] for e in result["entries"]][:3] == [
        str(today() - timedelta(days=days)) for days in (3, 2, 1)]


def test_cutoff_shows_balances_and_outstanding_as_they_were(shop, history):
    first, first_payment, second, _ = history
    # Before the first sale there is nothing.
    empty = statement(shop, shop.customer_id, through=today() - timedelta(days=4))
    assert empty["entries"] == [] and empty["balance_paisa"] == 0
    day_3 = statement(shop, shop.customer_id, through=today() - timedelta(days=3))
    assert rows(day_3) == [(first, "sale", 30000, 30000, 30000)]
    day_2 = statement(shop, shop.customer_id, through=today() - timedelta(days=2))
    assert rows(day_2) == [(first, "sale", 30000, 30000, 20000),
                           (first_payment, "customer_receipt", -10000, 20000, None)]
    assert day_2["balance_paisa"] == 20000
    # Today's receipt is not yet in yesterday's picture of the first sale.
    day_1 = statement(shop, shop.customer_id, through=today() - timedelta(days=1))
    assert [(e["event_id"], e["outstanding_paisa"]) for e in day_1["entries"]] == [
        (first, 20000), (first_payment, None), (second, 20000)]
    assert day_1["balance_paisa"] == 40000


def test_paging_keeps_the_running_balance_of_the_whole_statement(shop, history):
    first, first_payment, second, last_payment = history
    newest = statement(shop, shop.customer_id, limit=2)
    assert rows(newest) == [(second, "sale", 20000, 40000, 20000),
                            (last_payment, "customer_receipt", -5000, 35000, None)]
    assert newest["balance_paisa"] == 35000 and newest["next"] is not None
    older = statement(shop, shop.customer_id, limit=2, before=newest["next"])
    assert rows(older) == [(first, "sale", 30000, 30000, 15000),
                           (first_payment, "customer_receipt", -10000, 20000, None)]
    assert older["balance_paisa"] == 35000 and older["next"] is None
    odd = statement(shop, shop.customer_id, limit=3)
    assert len(odd["entries"]) == 3 and odd["next"] is not None
    last = statement(shop, shop.customer_id, limit=3, before=odd["next"])
    assert [e["event_id"] for e in last["entries"]] == [first] and last["next"] is None


def test_a_bank_receipt_moves_the_bank_and_leaves_the_cash(shop, history):
    stats = balances(shop)
    assert (stats["bank_paisa"], stats["cash_paisa"]) == (5000, 10000)


def test_a_supplier_statement_counts_what_is_owed_as_positive(shop):
    post(shop, invoice("purchase", [line(shop.product_id, 10, 10000)], 40000, party=shop.supplier_id))
    pay(shop, shop.supplier_id, 15000)
    result = statement(shop, shop.supplier_id)
    assert [(e["kind"], e["delta_paisa"], e["balance_paisa"], e["outstanding_paisa"]) for e in result["entries"]] == [
        ("purchase", 60000, 60000, 45000), ("supplier_payment", -15000, 45000, None)]
