"""A shop at schema 8, with opening cash and posted entries, crosses migration 009 with every figure unchanged."""

from datetime import date
from hashlib import sha256
import os
from shutil import copyfile
from uuid import UUID, uuid4

import psycopg

from qwiklog.ledger import confirm, party_statement
from qwiklog.ledger.drafts import insert_draft, save_revision
from qwiklog.platform import manage
from qwiklog.platform.db import session

ZERO_ACTOR = UUID("00000000-0000-0000-0000-000000000000")


def old_post(conn, shop, actor, kind, day, party, total, paid, lines, journal, allocations=()):
    """What migrations 002 to 008 accept: no new columns, cash as the only tender."""
    draft, event = uuid4(), uuid4()
    conn.execute("INSERT INTO ledger_drafts (shop_id,id,text,actor_id) VALUES (%s,%s,'Entry',%s)",
                 (shop, draft, actor))
    conn.execute("INSERT INTO ledger_revisions (shop_id,draft_id,version,payload,actor_id) VALUES (%s,%s,1,'{}',%s)",
                 (shop, draft, actor))
    conn.execute("""INSERT INTO ledger_events
                    (shop_id,id,draft_id,draft_version,idempotency_key,payload_hash,actor_id,kind,party_id,
                     total_paisa,paid_paisa,due_paisa,business_date)
                    VALUES (%s,%s,%s,1,%s,'old',%s,%s,%s,%s,%s,%s,%s)""",
                 (shop, event, draft, str(uuid4()), actor, kind, party, total, paid, total - paid, day))
    for n, (product, quantity, price, net, delta, value) in enumerate(lines, start=1):
        conn.execute("""INSERT INTO ledger_lines
                        (shop_id,event_id,line_no,product_id,quantity,unit_price_paisa,gross_paisa,discount_paisa,
                         net_paisa,stock_delta,stock_value_delta_paisa)
                        VALUES (%s,%s,%s,%s,%s,%s,%s,0,%s,%s,%s)""",
                     (shop, event, n, product, quantity, price, net, net, delta, value))
    for n, (account, delta, who) in enumerate(journal, start=1):
        conn.execute("INSERT INTO ledger_journal (shop_id,event_id,line_no,account,delta_paisa,party_id) "
                     "VALUES (%s,%s,%s,%s,%s,%s)", (shop, event, n, account, delta, who))
    for invoice, amount in allocations:
        conn.execute("INSERT INTO ledger_allocations (shop_id,event_id,invoice_id,amount_paisa) VALUES (%s,%s,%s,%s)",
                     (shop, event, invoice, amount))
    conn.execute("UPDATE ledger_drafts SET status = 'posted' WHERE (shop_id,id) = (%s,%s)", (shop, draft))
    return event


def figures(conn, shop, opening_cash):
    """Cash, stock, the customer's statement and the journal's totals, from the ledger tables."""
    cash = opening_cash + conn.execute(
        "SELECT coalesce(sum(delta_paisa), 0) AS n FROM ledger_journal WHERE account = 'cash'").fetchone()["n"]
    stock = [(r["product_id"], r["quantity"], r["value"]) for r in conn.execute(
        """SELECT product_id, sum(stock_delta) AS quantity, sum(stock_value_delta_paisa) AS value
           FROM ledger_lines GROUP BY product_id ORDER BY product_id""")]
    accounts = {r["account"]: r["total"] for r in conn.execute(
        "SELECT account, sum(delta_paisa) AS total FROM ledger_journal GROUP BY account")}
    return cash, stock, accounts


def test_upgrade_from_schema_8_keeps_every_balance_and_opens_each_shop(request, tmp_path, monkeypatch):
    source = manage.MIGRATIONS
    for migration in source.glob("*.sql"):
        if int(migration.name[:3]) <= 8:
            copyfile(migration, tmp_path / migration.name)
    monkeypatch.setattr(manage, "MIGRATIONS", tmp_path)
    request.getfixturevalue("disposable_database")
    dsn = os.environ["QWIKLOG_MIGRATOR_DSN"]
    token, shop, actor = uuid4().hex, uuid4(), uuid4()
    funded, neither = uuid4(), uuid4()
    with psycopg.connect(dsn) as conn:
        # The database fixture has applied the copied migrations, 001 to 008.
        assert [r[0] for r in conn.execute("SELECT version FROM qwiklog_migrations ORDER BY 1")] == list(range(1, 9))
        for shop_id, name, cash in ((shop, "Upgrade shop", 100000), (funded, "Cash only", 70000),
                                    (neither, "Nothing", 0)):
            conn.execute("INSERT INTO shops (id, name, opening_cash_paisa) VALUES (%s, %s, %s)", (shop_id, name, cash))
        conn.execute("INSERT INTO shop_credentials (token_hash, shop_id, actor_id) VALUES (%s, %s, %s)",
                     (sha256(token.encode()).hexdigest(), shop, actor))
        conn.execute("INSERT INTO products (shop_id, name, unit, sale_price_paisa) VALUES (%s, 'Milk', 'bottle', 15000)",
                     (shop,))
        customer = conn.execute("INSERT INTO parties (shop_id, name, role) VALUES (%s, 'Aslam', 'customer') RETURNING id",
                                (shop,)).fetchone()[0]
        conn.execute("INSERT INTO parties (shop_id, name, role) VALUES (%s, 'Noor', 'supplier')", (shop,))
    with session(token) as (conn, shop_id, actor_id):
        milk = conn.execute("SELECT id FROM products").fetchone()["id"]
        old_post(conn, shop_id, actor_id, "purchase", date(2026, 11, 20), None, 1000, 1000,
                 [(milk, 10, 100, 1000, 10, 1000)], [("inventory", 1000, None), ("cash", -1000, None)])
        sale = old_post(conn, shop_id, actor_id, "sale", date(2026, 11, 25), customer, 600, 400,
                        [(milk, 4, 150, 600, -4, -400)],
                        [("cash", 400, None), ("receivable", 200, customer), ("sales", -600, None),
                         ("cogs", 400, None), ("inventory", -400, None)])
        old_post(conn, shop_id, actor_id, "customer_receipt", date(2026, 11, 26), customer, 150, 150, [],
                 [("cash", 150, None), ("receivable", -150, customer)], [(sale, 150)])
    # A draft that nobody has approved yet, saved as the old code saved it. create_draft now previews the
    # purchase against the journal, which does not hold this shop's cash until 009 opens it.
    with session(token) as (conn, shop_id, actor_id):
        draft_id = insert_draft(conn, shop_id, actor_id, "Bought one bottle")
        save_revision(conn, shop_id, actor_id, draft_id, 1, {
            "kind": "purchase", "party_id": None, "paid_paisa": 10000, "discount_paisa": 0, "issues": [],
            "lines": [{"product_id": str(milk), "quantity": "1", "unit_price_paisa": 10000}]})
    draft = {"id": draft_id, "version": 1}

    with session(token) as (conn, shop_id, _):
        cash, stock, accounts = figures(conn, shop_id, 100000)
        statement = party_statement(conn, shop_id, str(customer))
    assert cash == 99550 and statement["balance_paisa"] == 50
    assert sum(accounts.values()) == 0

    copyfile(source / "009_ledger_completion.sql", tmp_path / "009_ledger_completion.sql")
    with psycopg.connect(dsn) as conn:
        assert manage.migrate(conn) == ["009_ledger_completion.sql"]
        assert manage.migrate(conn) == []
        assert conn.execute("""SELECT count(*) FROM information_schema.columns
                               WHERE table_name = 'shops' AND column_name = 'opening_cash_paisa'""").fetchone()[0] == 0
        opened = conn.execute(
            """SELECT shop_id, kind, total_paisa, posting_seq, business_date, actor_id, payload_hash
               FROM ledger_events WHERE kind = 'opening' ORDER BY shop_id""").fetchall()
        today = conn.execute("SELECT (statement_timestamp() AT TIME ZONE 'Asia/Karachi')::date").fetchone()[0]
    # The shop with entries opens on its earliest day, the shop without any opens today, the shop with
    # no cash is not opened. Every opening comes before everything else, under the all-zero actor.
    assert sorted(opened) == sorted([
        (shop, "opening", 100000, 0, date(2026, 11, 20), ZERO_ACTOR, "migration-009"),
        (funded, "opening", 70000, 0, today, ZERO_ACTOR, "migration-009"),
    ])

    with session(token) as (conn, shop_id, _):
        assert figures(conn, shop_id, 0)[:2] == (cash, stock)
        after = figures(conn, shop_id, 0)[2]
        assert party_statement(conn, shop_id, str(customer)) == statement
    # The trial balance is still zero; the only change is the opening entry's two sides.
    assert sum(after.values()) == 0
    assert {k: v for k, v in after.items() if k not in ("cash", "opening_equity")} == {
        k: v for k, v in accounts.items() if k not in ("cash", "opening_equity")}
    assert after["cash"] == accounts["cash"] + 100000 and after["opening_equity"] == -100000
    with session(token) as (conn, shop_id, actor_id):
        first = conn.execute("SELECT min(posting_seq) AS n FROM ledger_events").fetchone()["n"]
        assert first == 0
        # The draft saved before the upgrade can still be approved, and uses the migrated cash.
        receipt = confirm(conn, shop_id, actor_id, draft["id"], draft["version"], "after-upgrade")
        assert receipt["total_paisa"] == 10000
    with session(token) as (conn, shop_id, _):
        assert figures(conn, shop_id, 0)[0] == cash - 10000
    funded_token = uuid4().hex
    with psycopg.connect(dsn) as conn:
        conn.execute("INSERT INTO shop_credentials (token_hash, shop_id, actor_id) VALUES (%s, %s, %s)",
                     (sha256(funded_token.encode()).hexdigest(), funded, uuid4()))
    with session(funded_token) as (conn, _, _):
        assert figures(conn, funded, 0)[0] == 70000
    with psycopg.connect(dsn) as conn:
        assert conn.execute("SELECT count(*) FROM ledger_events WHERE shop_id = %s", (neither,)).fetchone()[0] == 0
