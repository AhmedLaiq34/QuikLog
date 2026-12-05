"""Read the ask views the way the product's Ask reader will (Phase 4 plan, step 6).

The reader session of a shop's credential, inside a read-only transaction, then SET LOCAL ROLE to
qwiklog_ask_reader with a 3-second statement timeout. Phase 2 step 1 replaces the bare token by a Credential."""

from contextlib import contextmanager

from qwiklog.platform.db import session

ASK_READER = "qwiklog_ask_reader"
VIEWS = ("products", "parties", "entries", "entry_lines", "journal", "sale_lines")


@contextmanager
def as_ask_reader(token: str):
    with session(token, readonly=True) as (conn, shop_id, actor_id):
        conn.execute(f"SET LOCAL ROLE {ASK_READER}")
        conn.execute("SET LOCAL statement_timeout = '3s'")
        yield conn


def ask_rows(token: str, query: str, params=()):
    with as_ask_reader(token) as conn:
        return conn.execute(query, params).fetchall()
