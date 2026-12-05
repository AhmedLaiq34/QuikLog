"""provision makes the two Ask roles before migration 010 needs them, and stays safe to run again (Phase 4 step 5)."""

import os
from uuid import uuid4

import psycopg
import pytest
from psycopg import sql
from psycopg.conninfo import make_conninfo

from qwiklog.platform.manage import ASK_OWNER, ASK_READER, MIGRATIONS, migrate, provision


def migrator():
    return psycopg.connect(os.environ["QWIKLOG_MIGRATOR_DSN"])


def memberships(conn, role):
    return {row[0] for row in conn.execute(
        "SELECT g.rolname FROM pg_auth_members m JOIN pg_roles r ON r.oid = m.member "
        "JOIN pg_roles g ON g.oid = m.roleid WHERE r.rolname = %s", (role,))}


def guard():
    """The first statement of migration 010: the check that its roles exist."""
    source = (MIGRATIONS / "010_ask_views.sql").read_text()
    start = source.index("DO $$")
    return source[start:source.index("$$;", start) + 3]


def test_provision_runs_twice_after_migration_010(disposable_database):
    with migrator() as conn:
        provision(conn)
        assert migrate(conn) == []
        provision(conn)
        roles = {row[0]: row[1:] for row in conn.execute(
            "SELECT rolname, rolcanlogin, rolsuper, rolinherit, rolbypassrls FROM pg_roles "
            "WHERE rolname = ANY(%s)", ([ASK_OWNER, ASK_READER],))}
        assert roles == {ASK_OWNER: (False, False, False, False), ASK_READER: (False, False, False, False)}
        assert memberships(conn, "qwiklog_reader") == {ASK_READER}
        assert memberships(conn, "qwiklog_writer") == set()
        # The reader may switch to the Ask role but inherits nothing from it.
        option = conn.execute(
            "SELECT m.inherit_option, m.set_option FROM pg_auth_members m "
            "JOIN pg_roles r ON r.oid = m.member JOIN pg_roles g ON g.oid = m.roleid "
            "WHERE r.rolname = 'qwiklog_reader' AND g.rolname = %s", (ASK_READER,)).fetchone()
        assert option == (False, True)
        assert conn.execute("SELECT to_regnamespace('ask') IS NOT NULL").fetchone()[0]


def test_a_reader_with_another_membership_still_fails_provision(disposable_database):
    extra = "qwiklog_test_extra_" + uuid4().hex[:12]
    with psycopg.connect(os.environ["QWIKLOG_MIGRATOR_DSN"], autocommit=True) as admin:
        admin.execute(sql.SQL("CREATE ROLE {} NOLOGIN").format(sql.Identifier(extra)))
        try:
            admin.execute(sql.SQL("GRANT {} TO qwiklog_reader").format(sql.Identifier(extra)))
            with migrator() as conn, pytest.raises(ValueError, match="belongs to other roles"):
                provision(conn)
        finally:
            admin.execute(sql.SQL("DROP ROLE {}").format(sql.Identifier(extra)))


def test_migrate_without_the_roles_stops_with_the_clear_message(disposable_database):
    """Roles belong to the whole cluster and own views in other databases, so the test renames one inside a
    transaction it rolls back, then runs the migration's own guard."""
    with migrator() as conn:
        conn.execute(sql.SQL("ALTER ROLE {} RENAME TO {}").format(
            sql.Identifier(ASK_READER), sql.Identifier("qwiklog_test_gone_" + uuid4().hex[:12])))
        with pytest.raises(psycopg.errors.RaiseException) as stopped:
            conn.execute(guard())
        conn.rollback()
        assert 'Run "python -m qwiklog.platform.manage provision" first' in str(stopped.value)
        assert conn.execute("SELECT 1 FROM pg_roles WHERE rolname = %s", (ASK_READER,)).fetchone()


def test_the_migration_is_idempotent_across_databases(disposable_database):
    database = "qwiklog_test_" + uuid4().hex
    with psycopg.connect(os.environ["QWIKLOG_MIGRATOR_DSN"], autocommit=True) as admin:
        admin.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(database)))
        try:
            with psycopg.connect(make_conninfo(os.environ["QWIKLOG_MIGRATOR_DSN"], dbname=database)) as conn:
                assert "010_ask_views.sql" in migrate(conn)
                owners = {row[0] for row in conn.execute(
                    "SELECT viewowner FROM pg_views WHERE schemaname = 'ask'")}
                assert owners == {ASK_OWNER}
                assert migrate(conn) == []
        finally:
            admin.execute(sql.SQL("DROP DATABASE {}").format(sql.Identifier(database)))
