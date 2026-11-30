"""Suite-wide safety rules, and a migrated, ephemeral database for suites which post ledger entries."""
import os
from uuid import uuid4

import httpx
import psycopg
import pytest
from psycopg import sql
from psycopg.conninfo import make_conninfo

from qwiklog.platform.manage import migrate


DSN_NAMES = ("QWIKLOG_MIGRATOR_DSN", "QWIKLOG_WRITER_DSN", "QWIKLOG_READER_DSN")


def pytest_configure(config):
    # Locally the database tests skip without PostgreSQL. In CI a skip would hide them.
    if os.environ.get("CI") and not all(os.environ.get(name) for name in DSN_NAMES):
        raise pytest.UsageError("CI must run the PostgreSQL tests: set " + ", ".join(DSN_NAMES))


@pytest.fixture(autouse=True)
def no_real_model(monkeypatch, tmp_path):
    """No test may reach Groq, or inherit a developer's key and model settings from .env."""
    for name in list(os.environ):
        if name == "GROQ_API_KEY" or name.startswith("QWIKLOG_GROQ_") or (
                name.startswith("QWIKLOG_") and name.endswith("_MODE")):
            monkeypatch.delenv(name)
    monkeypatch.setenv("QWIKLOG_GATEWAY_DB", str(tmp_path / "gateway.sqlite3"))
    monkeypatch.setenv("QWIKLOG_CONTINUATION_KEY_FILE", str(tmp_path / "continuation.key"))
    send = httpx.HTTPTransport.handle_request

    def local_only(transport, request):
        assert request.url.host in ("127.0.0.1", "localhost"), f"A test tried to reach {request.url.host}"
        return send(transport, request)

    monkeypatch.setattr(httpx.HTTPTransport, "handle_request", local_only)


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
