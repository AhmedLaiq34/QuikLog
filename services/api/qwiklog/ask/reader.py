"""Ask reads the books as qwiklog_ask_reader, one read-only transaction per query (Phase 4 plan, section 9.1).

The reader session of the credential (bearer or session), then SET LOCAL ROLE to the Ask role, which can read the
six `ask` views and nothing else, with a 3-second statement timeout. The tests use the same `ask_session`.
"""

from collections.abc import Iterator
from contextlib import contextmanager

import psycopg
import psycopg.rows

from qwiklog.platform.db import Credential, session

ASK_READER = "qwiklog_ask_reader"


@contextmanager
def ask_session(cred: str | Credential, *, capability: str = "model.use") -> Iterator[psycopg.Connection]:
    with session(cred, readonly=True, capability=capability) as (conn, _, _):
        conn.execute(f"SET LOCAL ROLE {ASK_READER}")
        conn.execute("SET LOCAL statement_timeout = '3s'")
        yield conn


class AskReader:
    """What every Ask tool reads through. Rows are dicts; a database error propagates for the tool layer."""

    def __init__(self, cred: str | Credential, *, capability: str = "model.use"):
        self.cred = cred
        self.capability = capability

    def rows(self, sql: str, params: dict | tuple = ()) -> list[dict]:
        with ask_session(self.cred, capability=self.capability) as conn:
            return conn.execute(sql, params).fetchall()

    def table(self, sql: str) -> tuple[list[str], list[tuple]]:
        """Column names and rows as tuples, in order: two columns of one name both survive (the SQL tool)."""
        with ask_session(self.cred, capability=self.capability) as conn:
            with conn.cursor(row_factory=psycopg.rows.tuple_row) as cursor:
                cursor.execute(sql)
                return [column.name for column in cursor.description or []], cursor.fetchall()
