"""qwiklog_ask_reader can read the six ask views and nothing else, and its session is read-only (Phase 4 step 6).

The writer and reader suites that run in the same `T` show that REVOKE TEMPORARY took nothing they need
(test_the_writer_and_reader_still_work_without_temp in the plan is that run, not a test here)."""

import os

import psycopg
import pytest

from helpers import ASK_READER, VIEWS, as_ask_reader


def catalogue(query, params=()):
    with psycopg.connect(os.environ["QWIKLOG_MIGRATOR_DSN"]) as conn:
        return conn.execute(query, params).fetchall()


def test_the_role_can_read_nothing_but_ask_views(disposable_database):
    privileges = "SELECT, INSERT, UPDATE, DELETE, TRUNCATE, REFERENCES, TRIGGER"
    readable = catalogue(
        "SELECT n.nspname || '.' || c.relname FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace "
        "WHERE c.relkind IN ('r', 'v', 'm', 'p', 'f', 'S') AND n.nspname NOT IN ('pg_catalog', 'information_schema') "
        "AND has_table_privilege(%s, c.oid, %s) ORDER BY 1", (ASK_READER, privileges))
    assert [row[0] for row in readable] == sorted(f"ask.{view}" for view in VIEWS)
    # Only SELECT on the views.
    for view in VIEWS:
        for privilege in ("INSERT", "UPDATE", "DELETE", "TRUNCATE", "REFERENCES", "TRIGGER"):
            assert not catalogue("SELECT has_table_privilege(%s, %s, %s)",
                                 (ASK_READER, f"ask.{view}", privilege))[0][0], (view, privilege)
    for table in ("public.shop_credentials", "pg_catalog.pg_authid", "pg_catalog.pg_shadow",
                  "pg_catalog.pg_user_mapping"):
        assert not catalogue("SELECT has_table_privilege(%s, %s, 'SELECT')", (ASK_READER, table))[0][0], table
    for schema in ("public", "ask"):
        assert not catalogue("SELECT has_schema_privilege(%s, %s, 'CREATE')", (ASK_READER, schema))[0][0]
    for privilege in ("CREATE", "TEMPORARY"):
        assert not catalogue("SELECT has_database_privilege(%s, current_database(), %s)",
                             (ASK_READER, privilege))[0][0], privilege
    owned = catalogue(
        "SELECT relname FROM pg_class WHERE relowner = %s::regrole "
        "UNION ALL SELECT proname FROM pg_proc WHERE proowner = %s::regrole "
        "UNION ALL SELECT nspname FROM pg_namespace WHERE nspowner = %s::regrole "
        "UNION ALL SELECT typname FROM pg_type WHERE typowner = %s::regrole", (ASK_READER,) * 4)
    assert owned == []
    definers = catalogue(
        "SELECT p.oid::regprocedure::text FROM pg_proc p JOIN pg_namespace n ON n.oid = p.pronamespace "
        "WHERE p.prosecdef AND n.nspname NOT IN ('pg_catalog', 'information_schema') "
        "AND has_function_privilege(%s, p.oid, 'EXECUTE') ORDER BY 1", (ASK_READER,))
    assert [row[0] for row in definers] == ["qwiklog_current_shop()"]


@pytest.mark.parametrize("statement", [
    "INSERT INTO ask.products (product_id, name, unit, sale_price_paisa, aliases) "
    "VALUES (gen_random_uuid(), 'x', 'kg', 1, '{}')",
    "UPDATE ask.products SET name = 'x'",
    "DELETE FROM ask.entries",
    "CREATE TABLE ask.scratch (x int)",
    "CREATE TEMPORARY TABLE scratch (x int)",
    "CREATE TABLE public.scratch (x int)",
    "INSERT INTO public.ledger_events DEFAULT VALUES",
    "TRUNCATE ask.journal",
    "SET TRANSACTION READ WRITE",
])
def test_the_session_is_read_only(shop, statement):
    with pytest.raises(psycopg.Error), as_ask_reader(shop.token) as conn:
        conn.execute(statement)
