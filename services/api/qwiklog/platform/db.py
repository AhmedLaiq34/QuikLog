"""Authenticate an operation and run it in one tenant-scoped transaction."""

from collections.abc import Iterator
from contextlib import contextmanager
from hashlib import sha256
import os

import psycopg
from psycopg.rows import dict_row

from qwiklog.errors import Problem


@contextmanager
def session(token: str, *, readonly: bool = False) -> Iterator[tuple[psycopg.Connection, str, str]]:
    if not isinstance(token, str) or not token.strip():
        raise Problem(401, "A valid shop token is required.")
    digest = sha256(token.encode("utf-8")).hexdigest()
    target = "READER" if readonly else "WRITER"
    dsn = os.environ.get(f"QWIKLOG_{target}_DSN")
    if not dsn:
        raise RuntimeError(f"QWIKLOG_{target}_DSN is required")
    with psycopg.connect(dsn, row_factory=dict_row) as conn:
        if readonly:
            conn.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY")
            conn.execute("SET LOCAL statement_timeout = '5s'")
        else:
            # After the posting lock is acquired, a new statement sees the last writer's commit.
            conn.execute("SET TRANSACTION ISOLATION LEVEL READ COMMITTED, READ WRITE")
        conn.execute("SET LOCAL TIME ZONE 'Asia/Karachi'")
        conn.execute("SET LOCAL search_path = pg_catalog, public")
        # Refuse an accidentally configured administrator or the wrong runtime role.
        role = conn.execute(
            "SELECT rolname, rolsuper, rolbypassrls FROM pg_roles WHERE rolname = current_user"
        ).fetchone()
        if role["rolname"] != f"qwiklog_{target.lower()}" or role["rolsuper"] or role["rolbypassrls"]:
            raise RuntimeError(f"QWIKLOG_{target}_DSN uses an unexpected or privileged role")
        identity = conn.execute(
            "SELECT * FROM public.qwiklog_authenticate(%s)", (digest,)
        ).fetchone()
        if identity is None:
            raise Problem(401, "A valid shop token is required.")
        shop_id = str(identity["shop_id"])
        conn.execute(
            "SELECT set_config('app.shop_id', %s, true), set_config('app.token_hash', %s, true)",
            (shop_id, digest),
        )
        yield conn, shop_id, str(identity["actor_id"])
