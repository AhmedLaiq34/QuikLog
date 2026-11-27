"""A migrated, ephemeral database for suites which post ledger entries."""
import os
from uuid import uuid4

import psycopg
import pytest
from psycopg import sql
from psycopg.conninfo import make_conninfo

from qwiklog.platform.manage import migrate


DSN_NAMES = ("QWIKLOG_MIGRATOR_DSN", "QWIKLOG_WRITER_DSN", "QWIKLOG_READER_DSN")


@pytest.fixture(scope="module")
def disposable_database():
    missing = [key for key in DSN_NAMES if not os.environ.get(key)]
    if missing:
        pytest.skip("PostgreSQL integration tests require " + ", ".join(missing))
    database = "qwiklog_test_" + uuid4().hex
    with psycopg.connect(os.environ[DSN_NAMES[0]], autocommit=True) as admin:
        admin.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(database)))
        try:
            with pytest.MonkeyPatch.context() as env:
                for key in DSN_NAMES:
                    env.setenv(key, make_conninfo(os.environ[key], dbname=database))
                with psycopg.connect(os.environ["QWIKLOG_MIGRATOR_DSN"]) as conn:
                    migrate(conn)
                yield
        finally:
            admin.execute(sql.SQL("DROP DATABASE {}").format(sql.Identifier(database)))
