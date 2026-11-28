"""Actor permissions for two shops sharing one database."""
from hashlib import sha256
import os
from uuid import uuid4

import psycopg
import pytest

from qwiklog.errors import Problem
from qwiklog.platform.catalog import add_party, catalog
from qwiklog.platform.db import session


def test_viewer_scoped_reads_and_owner_only_writes(disposable_database):
    owner, viewer, rotated_viewer, other_owner = (uuid4().hex for _ in range(4))
    first, second, manager, viewer_id = (uuid4() for _ in range(4))
    with psycopg.connect(os.environ["QWIKLOG_MIGRATOR_DSN"]) as conn:
        for shop in (first, second):
            conn.execute("INSERT INTO shops (id, name) VALUES (%s, 'Demo')", (shop,))
        conn.execute("INSERT INTO shop_actors VALUES (%s, %s, 'viewer')", (first, viewer_id))
        for token, shop, actor in (
            (owner, first, manager), (viewer, first, viewer_id),
            (rotated_viewer, first, viewer_id), (other_owner, second, viewer_id),
        ):
            conn.execute("INSERT INTO shop_credentials (token_hash, shop_id, actor_id) VALUES (%s, %s, %s)",
                         (sha256(token.encode()).hexdigest(), shop, actor))
    for token, name in ((owner, "Aslam"), (other_owner, "Other shop's Aslam")):
        with session(token, capability="catalogue.write") as (conn, shop, _):
            add_party(conn, shop, {"name": name, "role": "customer"})

    for token in (viewer, rotated_viewer):
        for readonly in (False, True):
            with session(token, readonly=readonly, capability="shop.read") as (conn, shop, _):
                assert conn.execute("SHOW transaction_read_only").fetchone()["transaction_read_only"] == "on"
                assert [p["name"] for p in catalog(conn, shop)["parties"]] == ["Aslam"]
                assert conn.execute("SELECT id FROM parties WHERE shop_id = %s", (second,)).fetchall() == []
        for capability in (None, "entry.draft", "catalogue.write", "ledger.post", "unknown"):
            with pytest.raises(Problem) as err, session(token, capability=capability):
                pytest.fail("Viewer obtained a privileged session")
            assert err.value.status == 403

    # Exercise PostgreSQL's additional enforcement even if a writer connection
    # reaches an insert without using the API's capability check.
    with pytest.raises(psycopg.errors.InsufficientPrivilege):
        with psycopg.connect(os.environ["QWIKLOG_WRITER_DSN"]) as conn:
            conn.execute("SELECT set_config('app.shop_id', %s, true), set_config('app.token_hash', %s, true)",
                         (str(first), sha256(viewer.encode()).hexdigest()))
            conn.execute("INSERT INTO parties (shop_id, name, role) VALUES (%s, 'Viewer write', 'customer')",
                         (first,))
