"""Whether the service can do its work: the database, the model budget store and the follow-up key.

The model key is not checked. A shop can still read its books without one.
"""
import os

import psycopg

from . import continuation
from .ai import gateway
from .errors import Problem


def _database():
    # The writer reads the newest table, so a database that was not migrated is not ready.
    for name, query in (("QWIKLOG_WRITER_DSN", "SELECT 1 FROM public.interpretation_steps LIMIT 0"),
                        ("QWIKLOG_READER_DSN", "SELECT 1")):
        with psycopg.connect(os.environ[name], connect_timeout=3) as conn:
            conn.execute(query)


def _gateway_store():
    with gateway._store() as db:
        db.execute("BEGIN IMMEDIATE")  # a read-only or locked store fails here
        db.rollback()


def failures() -> list[str]:
    failed = []
    for name, check in (("database", _database), ("model budget store", _gateway_store),
                        ("question follow-up key", continuation._key)):
        try:
            check()
        except (Problem, psycopg.Error, KeyError, OSError):
            failed.append(name)
    return failed
