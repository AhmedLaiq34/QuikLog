"""An unposted merchandise draft can cross the settlement schema upgrade."""

import os
from shutil import copyfile
from uuid import uuid4

import psycopg

from qwiklog.ledger import confirm, create_draft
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
    with psycopg.connect(dsn) as conn:
        manage.seed(conn, uuid4(), uuid4(), "Upgrade shop")
        history = conn.execute("SELECT * FROM qwiklog_migrations ORDER BY version").fetchall()
        assert [row[0] for row in history] == [1, 2, 3]
    with session(token) as (conn, shop, actor):
        product = catalog(conn, shop)["products"][0]
        draft = create_draft(conn, shop, actor, "Bought one bottle", {
            "kind": "purchase", "party_id": None, "paid_paisa": 10000, "discount_paisa": 0,
            "issues": [], "lines": [{"product_id": product["id"], "quantity": "1",
                                     "unit_price_paisa": 10000}],
        })
    assert draft["issues"] == []

    settlement = next(source.glob("004_*.sql"))
    copyfile(settlement, tmp_path / settlement.name)
    with psycopg.connect(dsn) as conn:
        assert manage.migrate(conn) == [settlement.name]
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
