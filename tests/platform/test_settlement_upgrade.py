"""An unposted merchandise draft can cross the schema upgrades."""

from hashlib import sha256
import os
from shutil import copyfile
from uuid import uuid4

import psycopg
from psycopg.rows import dict_row

from qwiklog.ledger import confirm
from qwiklog.ledger.drafts import insert_draft, save_revision
from qwiklog.platform import manage
from qwiklog.platform.catalog import catalog
from qwiklog.platform.db import session


def test_upgrade_preserves_in_flight_merchandise_review(request, tmp_path, monkeypatch):
    source = manage.MIGRATIONS
    for version in (1, 2, 3):
        migration = next(source.glob(f"{version:03d}_*.sql"))
        copyfile(migration, tmp_path / migration.name)
    monkeypatch.setattr(manage, "MIGRATIONS", tmp_path)
    # Create the normal disposable database after selecting the historical migrations.
    request.getfixturevalue("disposable_database")
    dsn = os.environ["QWIKLOG_MIGRATOR_DSN"]
    token = uuid4().hex
    monkeypatch.setenv("QWIKLOG_DEMO_TOKEN", token)
    shop_id = uuid4()
    with psycopg.connect(dsn) as conn:
        # The old shop is built with SQL: seeding now posts an opening event that schema 3 lacks.
        conn.execute("INSERT INTO shops (id, name, opening_cash_paisa) VALUES (%s, 'Upgrade shop', 100000)",
                     (shop_id,))
        conn.execute("INSERT INTO shop_credentials (token_hash, shop_id, actor_id) VALUES (%s, %s, %s)",
                     (sha256(token.encode()).hexdigest(), shop_id, uuid4()))
        conn.execute("""INSERT INTO products (shop_id, name, unit, sale_price_paisa)
                        VALUES (%s, 'Full Cream Milk 1 L', 'bottle', 15000)""", (shop_id,))
        history = conn.execute("SELECT * FROM qwiklog_migrations ORDER BY version").fetchall()
        assert [row[0] for row in history] == [1, 2, 3]
    # Exercise the legacy writer while only the original two-column authentication
    # function exists. The current application requires the actor-role migration.
    with psycopg.connect(os.environ["QWIKLOG_WRITER_DSN"], row_factory=dict_row) as conn:
        digest = sha256(token.encode()).hexdigest()
        identity = conn.execute("SELECT * FROM public.qwiklog_authenticate(%s)", (digest,)).fetchone()
        shop, actor = str(identity["shop_id"]), str(identity["actor_id"])
        conn.execute("SELECT set_config('app.shop_id', %s, true), set_config('app.token_hash', %s, true)",
                     (shop, digest))
        product = catalog(conn, shop)["products"][0]
        # Saved as the old code saved it. The preview that create_draft now makes reads the journal, which
        # schema 3 does not keep: the shop's cash was a column then.
        draft_id = insert_draft(conn, shop, actor, "Bought one bottle")
        save_revision(conn, shop, actor, draft_id, 1, {
            "kind": "purchase", "party_id": None, "paid_paisa": 10000, "discount_paisa": 0,
            "issues": [], "lines": [{"product_id": str(product["id"]), "quantity": "1",
                                     "unit_price_paisa": 10000}],
        })
    draft = {"id": draft_id, "version": 1}

    upgrades = [path for path in sorted(source.glob("*.sql")) if int(path.name[:3]) > 3]
    for upgrade in upgrades:
        copyfile(upgrade, tmp_path / upgrade.name)
    with psycopg.connect(dsn) as conn:
        assert manage.migrate(conn) == [upgrade.name for upgrade in upgrades]
        assert manage.migrate(conn) == []
        assert conn.execute(
            "SELECT * FROM qwiklog_migrations WHERE version <= 3 ORDER BY version"
        ).fetchall() == history
    with session(token) as (conn, shop, actor):
        receipt = confirm(conn, shop, actor, draft["id"], draft["version"], "after-upgrade")
        assert receipt["total_paisa"] == 10000
    with session(token) as (conn, shop, actor):
        assert confirm(conn, shop, actor, draft["id"], draft["version"], "after-upgrade") == receipt
        assert conn.execute("SELECT count(*) AS n FROM ledger_allocations").fetchone()["n"] == 0
        # The shop's PKR 1,000 became an opening event that funded the purchase.
        assert conn.execute("SELECT sum(delta_paisa) AS cash FROM ledger_journal WHERE account = 'cash'"
                            ).fetchone()["cash"] == 90000
