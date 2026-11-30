"""Authenticate an operation and run it in one tenant-scoped transaction."""

from collections.abc import Iterator
from contextlib import contextmanager
from hashlib import sha256
import os

import psycopg
from psycopg.rows import dict_row

from qwiklog.errors import Problem


ROLE_PERMISSIONS = {
    # model.use and audit.write: anything that calls the model, and its record, is the owner's.
    "owner": frozenset({"shop.read", "entry.draft", "ledger.post", "catalogue.write", "model.use", "audit.write"}),
    "viewer": frozenset({"shop.read"}),
}


@contextmanager
def session(token: str, *, readonly: bool = False, capability: str | None = None) -> Iterator[tuple[psycopg.Connection, str, str]]:
    if not isinstance(token, str) or not token.strip():
        raise Problem(401, "A valid shop token is required.")
    required = capability if capability is not None else ("shop.read" if readonly else "ledger.post")
    digest = sha256(token.encode("utf-8")).hexdigest()
    target = "READER" if readonly else "WRITER"
    dsn = os.environ.get(f"QWIKLOG_{target}_DSN")
    if not dsn:
        raise RuntimeError(f"QWIKLOG_{target}_DSN is required")
    with psycopg.connect(dsn, row_factory=dict_row) as conn:
        if readonly or required == "shop.read":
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
        if required not in ROLE_PERMISSIONS.get(identity["actor_role"], ()):
            raise Problem(403, "Your shop role does not permit this operation.")
        shop_id = str(identity["shop_id"])
        conn.execute(
            "SELECT set_config('app.shop_id', %s, true), set_config('app.token_hash', %s, true)",
            (shop_id, digest),
        )
        yield conn, shop_id, str(identity["actor_id"])
