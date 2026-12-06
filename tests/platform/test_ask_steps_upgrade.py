"""Migration 011 upgrades a database that already holds readings and questions (Task G, G4b).

In its own module: the disposable database is made once per module, and this test must make it from the
migrations up to 010 only.
"""

import os
from shutil import copyfile
from uuid import uuid4

import psycopg
from psycopg.types.json import Jsonb

from qwiklog.platform import manage
from qwiklog.platform.db import session
from tests.platform.test_ask_steps_migration import stored

OLD = "SELECT step_no, node, input, raw_output, parsed FROM interpretation_steps ORDER BY step_no"


def write_old_rows(token):
    """What the code before migration 011 wrote: a finished question, its reading and two entry steps."""
    question, reading = uuid4(), uuid4()
    with session(token, capability="audit.write") as (conn, shop, actor):
        conn.execute("INSERT INTO public.questions (shop_id, id, actor_id, text, mode, as_of)"
                     " VALUES (%s, %s, %s, 'Aslam?', 'groq', '2026-12-06')", (shop, question, actor))
        conn.execute("UPDATE public.questions SET disposition = 'answered' WHERE shop_id = %s AND id = %s",
                     (shop, question))
        conn.execute("INSERT INTO public.interpretations (shop_id, id, actor_id, workflow, question_id, mode,"
                     " input_text, code_version) VALUES (%s, %s, %s, 'question', %s, 'groq', 'Aslam?', 'v')",
                     (shop, reading, actor, question))
        for number, (node, parsed) in enumerate((("read", {"kind": "sale"}), ("review", None)), 1):
            conn.execute("INSERT INTO public.interpretation_steps (shop_id, interpretation_id, step_no, node,"
                         " input, raw_output, parsed, status) VALUES (%s, %s, %s, %s, 'words', '{}', %s, 'ok')",
                         (shop, reading, number, node, Jsonb(parsed) if parsed else None))


def test_the_upgrade_keeps_old_rows(request, tmp_path, monkeypatch):
    source = manage.MIGRATIONS
    for migration in source.glob("*.sql"):
        if int(migration.name[:3]) <= 10:
            copyfile(migration, tmp_path / migration.name)
    monkeypatch.setattr(manage, "MIGRATIONS", tmp_path)
    request.getfixturevalue("disposable_database")
    tenant = request.getfixturevalue("tenants")[0]
    write_old_rows(tenant.token)
    with session(tenant.token, capability="shop.read") as (conn, _, _):
        before = conn.execute(OLD).fetchall()
    assert len(before) == 2
    copyfile(source / "011_ask_steps.sql", tmp_path / "011_ask_steps.sql")
    with psycopg.connect(os.environ["QWIKLOG_MIGRATOR_DSN"]) as conn:
        assert manage.migrate(conn) == ["011_ask_steps.sql"]
        assert manage.migrate(conn) == []
    after = stored(tenant.token)
    assert [{key: r[key] for key in before[0]} for r in after] == before
    assert all(r["tool"] is None and r["args_hash"] is None for r in after)
    with session(tenant.token, capability="shop.read") as (conn, _, _):
        assert [r["disposition"] for r in conn.execute("SELECT disposition FROM questions")] == ["answered"]
