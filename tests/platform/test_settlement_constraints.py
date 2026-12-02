"""Post directly as the authenticated writer to exercise the payment constraints at commit."""
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
import os
from queue import Queue
from time import monotonic, sleep
from uuid import UUID, uuid4

import psycopg
from psycopg import errors
import pytest

from qwiklog.platform.db import session
from qwiklog.platform.manage import seed


@dataclass(frozen=True)
class Shop:
    token: str
    id: UUID
    actor: UUID
    customer: UUID
    supplier: UUID
    product: UUID


@pytest.fixture
def new_shop(disposable_database, monkeypatch):
    def create():
        token, shop_id, actor = uuid4().hex, uuid4(), uuid4()
        monkeypatch.setenv("QWIKLOG_DEMO_TOKEN", token)
        with psycopg.connect(os.environ["QWIKLOG_MIGRATOR_DSN"]) as conn:
            seed(conn, shop_id, actor, "Settlement constraint test")
        with session(token) as (conn, _, _):
            parties = {p["role"]: p["id"] for p in conn.execute("SELECT id, role FROM parties")}
            product = conn.execute("SELECT id FROM products").fetchone()["id"]
        shop = Shop(token, shop_id, actor, parties["customer"], parties["supplier"], product)
        # A sale needs stock: the database refuses to take more than the shop holds.
        with session(token) as (conn, _, _):
            opening_stock(conn, shop)
        return shop
    return create


@pytest.fixture
def shop(new_shop):
    return new_shop()


def open_event(conn, shop, kind, party, total, paid, due=None):
    draft, event = uuid4(), uuid4()
    conn.execute("INSERT INTO ledger_drafts (shop_id,id,text,actor_id) VALUES (%s,%s,'Entry',%s)",
                 (shop.id, draft, shop.actor))
    conn.execute("""INSERT INTO ledger_revisions (shop_id,draft_id,version,payload,actor_id)
                    VALUES (%s,%s,1,'{}',%s)""", (shop.id, draft, shop.actor))
    conn.execute("""INSERT INTO ledger_events
                    (shop_id,id,draft_id,draft_version,idempotency_key,payload_hash,actor_id,
                     kind,party_id,total_paisa,paid_paisa,due_paisa)
                    VALUES (%s,%s,%s,1,%s,'test',%s,%s,%s,%s,%s,%s)""",
                 (shop.id, event, draft, str(uuid4()), shop.actor, kind, party, total, paid,
                  total - paid if due is None else due))
    return event


def opening_stock(conn, shop, quantity=50, cost=5000):
    event = open_event(conn, shop, "opening", None, cost, 0, due=0)
    conn.execute("""INSERT INTO ledger_lines
                    (shop_id,event_id,line_no,product_id,quantity,unit_price_paisa,gross_paisa,
                     discount_paisa,net_paisa,stock_delta,stock_value_delta_paisa)
                    VALUES (%s,%s,1,%s,%s,%s,%s,0,%s,%s,%s)""",
                 (shop.id, event, shop.product, quantity, cost // quantity, cost, cost, quantity, cost))
    conn.execute("""INSERT INTO ledger_journal (shop_id,event_id,line_no,account,delta_paisa)
                    VALUES (%s,%s,1,'inventory',%s), (%s,%s,2,'opening_equity',%s)""",
                 (shop.id, event, cost, shop.id, event, -cost))
    seal(conn, event)
    return event


def seal(conn, event):
    conn.execute("""UPDATE ledger_drafts SET status = 'posted'
                    WHERE id = (SELECT draft_id FROM ledger_events WHERE id = %s)""", (event,))


def journal(conn, shop, event, lines):
    with conn.cursor() as cur:
        cur.executemany("""INSERT INTO ledger_journal
                           (shop_id,event_id,line_no,account,delta_paisa,party_id)
                           VALUES (%s,%s,%s,%s,%s,%s)""",
                        [(shop.id, event, n, *line) for n, line in enumerate(lines, start=1)])


def item(conn, shop, event, amount, stock_delta):
    conn.execute("""INSERT INTO ledger_lines
                    (shop_id,event_id,line_no,product_id,quantity,unit_price_paisa,gross_paisa,
                     discount_paisa,net_paisa,stock_delta,stock_value_delta_paisa)
                    VALUES (%s,%s,1,%s,1,%s,%s,0,%s,%s,%s)""",
                 (shop.id, event, shop.product, amount, amount, amount, stock_delta,
                  amount * stock_delta))


def invoice(conn, shop, kind="sale", *, party=None, amount=100, allocation=None):
    sale = kind == "sale"
    party = party or (shop.customer if sale else shop.supplier)
    event = open_event(conn, shop, kind, party, amount, 0)
    item(conn, shop, event, amount, -1 if sale else 1)
    lines = ([("sales", -amount, None), ("receivable", amount, party), ("cogs", amount, None),
              ("inventory", -amount, None)] if sale else
             [("inventory", amount, None), ("payable", -amount, party)])
    journal(conn, shop, event, lines)
    if allocation:
        allocate(conn, shop, event, allocation, amount)
    seal(conn, event)
    return event


def allocate(conn, shop, event, original, amount):
    conn.execute("""INSERT INTO ledger_allocations (shop_id,event_id,invoice_id,amount_paisa)
                    VALUES (%s,%s,%s,%s)""", (shop.id, event, original, amount))


def payment(conn, shop, allocations, *, amount=60, kind="customer_receipt", party=None,
            lines=None, paid=None, add_item=False, consume=True):
    receipt = kind == "customer_receipt"
    party = party or (shop.customer if receipt else shop.supplier)
    event = open_event(conn, shop, kind, party, amount, amount if paid is None else paid)
    if lines is None:
        lines = ([("cash", amount, None), ("receivable", -amount, party)] if receipt else
                 [("cash", -amount, None), ("payable", amount, party)])
    journal(conn, shop, event, lines)
    if add_item:
        item(conn, shop, event, 0, 1)
    for original, allocated in allocations:
        allocate(conn, shop, event, original, allocated)
    if consume:
        seal(conn, event)
    return event


def snapshot(shop):
    with session(shop.token) as (conn, _, _):
        return [conn.execute(f"SELECT * FROM {table} ORDER BY 1,2,3").fetchall()
                for table in ("ledger_events", "ledger_journal", "ledger_lines", "ledger_allocations")]


@pytest.mark.parametrize(("document", "kind"), [
    ("sale", "customer_receipt"), ("purchase", "supplier_payment")
])
def test_valid_settlements_split_and_finish_invoices(shop, document, kind):
    with session(shop.token) as (conn, _, _):
        first = invoice(conn, shop, document)
        second = invoice(conn, shop, document)
    with session(shop.token) as (conn, _, _):
        payment(conn, shop, [(first, 60)], kind=kind)
    with session(shop.token) as (conn, _, _):
        payment(conn, shop, [(first, 40), (second, 20)], kind=kind)
    with session(shop.token) as (conn, _, _):
        rows = conn.execute("""SELECT invoice_id, sum(amount_paisa) AS applied
                               FROM ledger_allocations GROUP BY invoice_id""")
        assert {r["invoice_id"]: r["applied"] for r in rows} == {first: 100, second: 20}
        rows = conn.execute("""SELECT account, sum(delta_paisa) AS balance FROM ledger_journal
                               WHERE account IN ('cash','receivable','payable') GROUP BY account""")
        # The demo shop's PKR 1,000 opening cash is a journal entry now.
        assert {r["account"]: r["balance"] for r in rows} == (
            {"cash": 100120, "receivable": 80} if document == "sale" else
            {"cash": 99880, "payable": -80}
        )


@pytest.mark.parametrize("invalid", [
    "wrong_role", "other_customer", "wrong_document", "settlement_as_invoice", "no_allocation",
    "short_allocation", "zero_allocation", "negative_allocation", "overpayment", "wrong_sign",
    "wrong_account", "journal_party", "extra_journal", "one_journal", "item", "header_due",
    "zero_settlement", "insufficient_cash", "open_draft", "merchandise_allocation",
])
def test_invalid_settlement_has_no_financial_effect(shop, invalid):
    with session(shop.token) as (conn, _, _):
        # Migration 002 allowed direct merchandise postings for parties of either role.
        # Such an original isolates the role check from the document and party-ID checks.
        if invalid == "wrong_role":
            original = invoice(conn, shop, party=shop.supplier)
        elif invalid == "wrong_document":
            original = invoice(conn, shop, "purchase", party=shop.customer)
        elif invalid == "insufficient_cash":
            original = invoice(conn, shop, "purchase", amount=100001)
        else:
            original = invoice(conn, shop)
        second = invoice(conn, shop)
        other = conn.execute("""INSERT INTO parties (shop_id,name,role) VALUES (%s,'Ali','customer')
                                RETURNING id""", (shop.id,)).fetchone()["id"]
    if invalid in ("overpayment", "settlement_as_invoice"):
        with session(shop.token) as (conn, _, _):
            prior = payment(conn, shop, [(original, 60)])
        if invalid == "settlement_as_invoice":
            original = prior

    allocations = {
        "no_allocation": [], "short_allocation": [(original, 59)],
        "zero_allocation": [(original, 60), (second, 0)],
        "negative_allocation": [(original, 61), (second, -1)],
        "zero_settlement": [], "insufficient_cash": [(original, 100001)],
    }.get(invalid, [(original, 60)])
    cash = ("cash", 60, None)
    receivable = ("receivable", -60, shop.customer)
    overrides = {
        "wrong_role": {"party": shop.supplier}, "other_customer": {"party": other},
        "insufficient_cash": {"kind": "supplier_payment", "amount": 100001},
        "wrong_sign": {"lines": [("cash", -60, None), ("receivable", 60, shop.customer)]},
        "wrong_account": {"lines": [cash, ("payable", -60, shop.customer)]},
        "journal_party": {"lines": [cash, ("receivable", -60, other)]},
        "extra_journal": {"lines": [cash, receivable, ("sales", 0, None)]},
        "one_journal": {"lines": [cash]}, "item": {"add_item": True},
        "header_due": {"paid": 59}, "zero_settlement": {"amount": 0},
        "open_draft": {"consume": False},
    }
    before = snapshot(shop)
    with pytest.raises(errors.CheckViolation):
        with session(shop.token) as (conn, _, _):
            if invalid == "merchandise_allocation":
                invoice(conn, shop, allocation=original)
            else:
                payment(conn, shop, allocations, **overrides.get(invalid, {}))
    assert snapshot(shop) == before


def test_sealed_allocation_cannot_be_extended_edited_or_deleted(shop):
    with session(shop.token) as (conn, _, _):
        original = invoice(conn, shop)
        other = invoice(conn, shop)
    with session(shop.token) as (conn, _, _):
        settled = payment(conn, shop, [(original, 60)])
    before = snapshot(shop)
    with pytest.raises(errors.CheckViolation):
        with session(shop.token) as (conn, _, _):
            allocate(conn, shop, settled, other, 1)
    for sql in ("UPDATE ledger_allocations SET amount_paisa = 1 WHERE event_id = %s",
                "DELETE FROM ledger_allocations WHERE event_id = %s"):
        with pytest.raises(errors.InsufficientPrivilege):
            with session(shop.token) as (conn, _, _):
                conn.execute(sql, (settled,))
    assert snapshot(shop) == before


def test_cannot_read_or_allocate_another_shops_documents(shop, new_shop):
    other = new_shop()
    with session(other.token) as (conn, _, _):
        foreign = invoice(conn, other)
    with session(other.token) as (conn, _, _):
        settled = payment(conn, other, [(foreign, 60)])
    before = snapshot(shop), snapshot(other)
    with session(shop.token) as (conn, _, _):
        assert conn.execute("SELECT * FROM ledger_allocations").fetchall() == []
    with pytest.raises((errors.CheckViolation, errors.ForeignKeyViolation)):
        with session(shop.token) as (conn, _, _):
            payment(conn, shop, [(foreign, 60)])
    with pytest.raises((errors.CheckViolation, errors.InsufficientPrivilege)):
        with session(shop.token) as (conn, _, _):
            allocate(conn, other, settled, foreign, 1)
    assert (snapshot(shop), snapshot(other)) == before


def test_competing_writer_allocations_cannot_exceed_original_debt(shop):
    with session(shop.token) as (conn, _, _):
        original = invoice(conn, shop)
    started = Queue()

    def competing_payment():
        try:
            with session(shop.token) as (conn, _, _):
                assert conn.execute("SHOW transaction_isolation").fetchone()["transaction_isolation"] == "read committed"
                conn.execute("SET LOCAL statement_timeout = '10s'")
                started.put(conn.info.backend_pid)
                payment(conn, shop, [(original, 60)])
        except errors.CheckViolation:
            return "rejected"
        return "committed"

    with ThreadPoolExecutor(max_workers=1) as pool:
        with session(shop.token) as (conn, _, _):
            payment(conn, shop, [(original, 60)])
            conn.execute("SET CONSTRAINTS ALL IMMEDIATE")
            contender = pool.submit(competing_payment)
            pid = started.get(timeout=10)
            # Hold the first transaction open until the second either blocks on its lock
            # or finishes. Without serialization, both would validate against a debt of 100.
            deadline = monotonic() + 8
            while not contender.done():
                if conn.execute("SELECT pg_backend_pid() = ANY(pg_blocking_pids(%s)) AS waiting",
                                (pid,)).fetchone()["waiting"]:
                    break
                assert monotonic() < deadline, "competing writer neither finished nor blocked"
                sleep(0.01)
        assert contender.result(timeout=10) == "rejected"

    with session(shop.token) as (conn, _, _):
        row = conn.execute("""SELECT count(*) AS n, sum(amount_paisa) AS applied
                              FROM ledger_allocations WHERE invoice_id = %s""", (original,)).fetchone()
        assert row == {"n": 1, "applied": 60}
        assert conn.execute("""SELECT sum(delta_paisa) AS debt FROM ledger_journal
                               WHERE account = 'receivable'""").fetchone()["debt"] == 40


def test_immediate_cash_constraint_cannot_authorize_an_unfunded_payment(shop):
    with session(shop.token) as (conn, _, _):
        bill = invoice(conn, shop, "purchase", amount=100001)
    before = snapshot(shop)
    with pytest.raises(errors.CheckViolation):
        with session(shop.token) as (conn, _, _):
            conn.execute("SET CONSTRAINTS ledger_tender_available IMMEDIATE")
            payment(conn, shop, [(bill, 100001)], kind="supplier_payment", amount=100001)
    assert snapshot(shop) == before


def test_later_cash_receipt_cannot_fund_earlier_spending_in_the_same_transaction(shop):
    with session(shop.token) as (conn, _, _):
        bill = invoice(conn, shop, "purchase", amount=100001)
        sale = invoice(conn, shop, amount=100)
    before = snapshot(shop)
    with pytest.raises(errors.CheckViolation):
        with session(shop.token) as (conn, _, _):
            payment(conn, shop, [(bill, 100001)], kind="supplier_payment", amount=100001)
            payment(conn, shop, [(sale, 60)], amount=60)
    assert snapshot(shop) == before
