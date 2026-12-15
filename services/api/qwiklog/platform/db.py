"""Authenticate an operation and run it in one tenant-scoped transaction."""

from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from hashlib import sha256
import os
from typing import Literal

import psycopg
from psycopg.rows import dict_row

from qwiklog.errors import Problem


ROLE_PERMISSIONS = {
    # model.use and audit.write: anything that calls the model, and its record, is the owner's.
    # members.manage: members, invitations and API tokens; only with a person's session (ADR 003, D1).
    "owner": frozenset({"shop.read", "entry.draft", "ledger.post", "catalogue.write", "model.use", "audit.write",
                        "members.manage"}),
    "viewer": frozenset({"shop.read"}),
}


@dataclass(frozen=True)
class Credential:
    """What a request proves itself with: a bearer token (API clients, and every caller until Phase 2 step 2)
    or a person's session (ADR 003). Only the digest of the secret is ever stored or sent to the database."""

    kind: Literal["bearer", "session"]
    secret: str = ""

    def __post_init__(self):
        if self.kind not in ("bearer", "session"):
            raise ValueError("A credential is a bearer token or a session")

    def __repr__(self):                                     # never print the secret
        return f"Credential(kind={self.kind!r})"

    @property
    def digest(self) -> str:
        return sha256(self.secret.encode("utf-8")).hexdigest()


def capabilities(role: str | None, kind: str) -> list[str]:
    """What a role may do with this kind of credential, for the session body."""
    allowed = ROLE_PERMISSIONS.get(role or "", frozenset())
    return sorted(allowed - ({"members.manage"} if kind == "bearer" else set()))


def as_credential(credential: "str | Credential") -> Credential:
    """A plain string is a bearer token, so older callers and the tests keep working."""
    return credential if isinstance(credential, Credential) else Credential("bearer", credential)


@contextmanager
def session(credential: str | Credential, *, readonly: bool = False,
            capability: str | None = None) -> Iterator[tuple[psycopg.Connection, str, str]]:
    if not isinstance(credential, (str, Credential)):
        raise Problem(401, "A valid shop token is required.")
    cred = as_credential(credential)
    if not isinstance(cred.secret, str) or not cred.secret.strip():
        raise Problem(401, "A valid shop token is required.")
    required = capability if capability is not None else ("shop.read" if readonly else "ledger.post")
    digest = cred.digest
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
        if cred.kind == "bearer":
            identity = conn.execute(
                "SELECT * FROM public.qwiklog_authenticate(%s)", (digest,)
            ).fetchone()
            if identity is None:
                raise Problem(401, "A valid shop token is required.")
        else:
            # A person's session (ADR 003): live, the user enabled, and still a member of the chosen shop.
            identity = conn.execute(
                "SELECT * FROM public.qwiklog_authenticate_session(%s)", (digest,)
            ).fetchone()
            if identity is None:
                raise Problem(401, "Sign in again.")
            if identity["shop_id"] is None:
                raise Problem(403, "Create a shop or choose one first.")
        if required == "members.manage" and cred.kind == "bearer":
            # A leaked API token must not mint more access (D1).
            raise Problem(403, "Sign in on the Enterlogue page to manage members and tokens.")
        if required not in ROLE_PERMISSIONS.get(identity["actor_role"], ()):
            raise Problem(403, "Your shop role does not permit this operation.")
        shop_id, actor_id = str(identity["shop_id"]), str(identity["actor_id"])
        # One of the two hashes is set; the other is the empty string, which matches no credential.
        conn.execute(
            "SELECT set_config('app.shop_id', %s, true), set_config('app.token_hash', %s, true), "
            "set_config('app.session_hash', %s, true), set_config('app.actor_id', %s, true)",
            (shop_id, digest if cred.kind == "bearer" else "", digest if cred.kind == "session" else "", actor_id),
        )
        yield conn, shop_id, actor_id
