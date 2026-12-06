"""People, sign-in and sessions (ADR 003; Phase 2 step 2).

Every read and write goes through the definer functions of migration 012: the application roles cannot read
`users`, `user_sessions`, `password_resets` or `auth_events`. A session secret is a 256-bit random value; only
its SHA-256 digest is stored. Identifiers are checked for shape only and stored normalised: nothing is sent to
them, so they are never verified (D6).
"""

from __future__ import annotations

import os
import re
import secrets
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from hashlib import sha256

import psycopg
from psycopg.rows import dict_row

from qwiklog.errors import Problem
from qwiklog.platform import passwords

_EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
_PHONE = re.compile(r"^\+?[0-9]{7,15}$")
_PHONE_PUNCTUATION = re.compile(r"[\s().-]")
SIGN_IN_FAILED = "The identifier or password is wrong."
RESET_FAILED = "That reset code is not valid. Ask the operator for a new one."


def digest(secret: str) -> str:
    return sha256(secret.encode("utf-8")).hexdigest()


def session_hours() -> int:
    try:
        hours = int(os.getenv("QWIKLOG_SESSION_HOURS", "168"))
    except ValueError:
        raise Problem(503, "Set QWIKLOG_SESSION_HOURS to a whole number of hours.") from None
    if not 1 <= hours <= 24 * 90:
        raise Problem(503, "Set QWIKLOG_SESSION_HOURS between 1 and 2160.")
    return hours


def normalise_identifier(raw: object) -> tuple[str, str]:
    """('email', lowercased) or ('phone', digits only). Shape only: 422 for anything else."""
    if isinstance(raw, str):
        text = raw.strip()
        if "@" in text:
            if len(text) <= 254 and _EMAIL.match(text):
                return "email", text.lower()
        else:
            compact = _PHONE_PUNCTUATION.sub("", text)
            if _PHONE.match(compact):
                return "phone", compact.lstrip("+")
    raise Problem(422, "Enter an email address, or a phone number of 7 to 15 digits.")


@contextmanager
def writer() -> Iterator[psycopg.Connection]:
    """A writer connection with no shop: only the account functions are reachable through it."""
    dsn = os.environ.get("QWIKLOG_WRITER_DSN")
    if not dsn:
        raise RuntimeError("QWIKLOG_WRITER_DSN is required")
    with psycopg.connect(dsn, row_factory=dict_row) as conn:
        conn.execute("SET LOCAL search_path = pg_catalog, public")
        yield conn


def record_event(conn, kind: str, ok: bool, *, user_id=None, identifier: str | None = None,
                 ip: str | None = None) -> None:
    conn.execute("SELECT public.qwiklog_record_auth_event(%s, %s, %s, %s, %s)",
                 (kind, ok, user_id, digest(identifier) if identifier else None, digest(ip) if ip else None))


def register(identifier: str, password: str, display_name: str | None = None, *, ip: str | None = None):
    """The new user's ID, or None when the identifier is taken. The caller answers the same either way."""
    kind, value = normalise_identifier(identifier)
    hashed = passwords.hash(password)          # hashed first, so a taken identifier takes as long
    name = display_name.strip() if isinstance(display_name, str) and display_name.strip() else None
    if name is not None and len(name) > 80:
        raise Problem(422, "Use a name of at most 80 characters.")
    with writer() as conn:
        user_id = conn.execute("SELECT public.qwiklog_register_user(%s, %s, %s, %s) AS id",
                               (kind, value, hashed, name)).fetchone()["id"]
        record_event(conn, "register", user_id is not None, user_id=user_id, identifier=value, ip=ip)
    return user_id


@dataclass(frozen=True)
class NewSession:
    secret: str            # goes in the cookie; never stored
    csrf_token: str        # returned to the page, held in memory
    user_id: str
    expires_at: datetime

    def __repr__(self):
        return f"NewSession(user_id={self.user_id!r}, expires_at={self.expires_at!r})"


def start_session(conn, user_id, shop_id=None) -> NewSession:
    secret, csrf = secrets.token_urlsafe(32), secrets.token_urlsafe(32)
    expires = datetime.now(timezone.utc) + timedelta(hours=session_hours())
    conn.execute("SELECT public.qwiklog_create_session(%s, %s, %s, %s, %s)",
                 (user_id, digest(secret), csrf, expires, shop_id))
    return NewSession(secret, csrf, str(user_id), expires)


def login(identifier: str, password: str, *, ip: str | None = None) -> NewSession:
    """A new session, or 401 with one message whether the identifier or the password was wrong."""
    try:
        _, value = normalise_identifier(identifier)
    except Problem:
        passwords.verify(None, password)
        raise Problem(401, SIGN_IN_FAILED) from None
    with writer() as conn:
        record = conn.execute("SELECT * FROM public.qwiklog_login_record(%s)", (value,)).fetchone()
        ok, new_hash = passwords.verify(record["password_hash"] if record else None, password)
        if not ok:
            record_event(conn, "sign_in", False, user_id=record["user_id"] if record else None,
                         identifier=value, ip=ip)
            conn.commit()
            raise Problem(401, SIGN_IN_FAILED)
        if new_hash:
            conn.execute("SELECT public.qwiklog_rehash_password(%s, %s, %s)",
                         (record["user_id"], record["password_hash"], new_hash))
        made = start_session(conn, record["user_id"])
        record_event(conn, "sign_in", True, user_id=record["user_id"], identifier=value, ip=ip)
    return made


def logout(secret: str) -> None:
    with writer() as conn:
        found = session_for(secret, conn=conn)
        conn.execute("SELECT public.qwiklog_revoke_session(%s)", (digest(secret),))
        if found:
            record_event(conn, "sign_out", True, user_id=found["user_id"])


def session_for(secret: str, *, conn=None) -> dict | None:
    """The live session for a secret: user, chosen shop, role there, CSRF token, expiry. None if not live."""
    if not isinstance(secret, str) or not secret:
        return None
    if conn is None:
        with writer() as own:
            return session_for(secret, conn=own)
    return conn.execute("SELECT * FROM public.qwiklog_authenticate_session(%s)", (digest(secret),)).fetchone()


def redeem_reset(code: str, password: str, *, ip: str | None = None) -> str:
    """Set a new password with an operator's one-time code; every session of the user ends. A wrong, used or
    expired code is one 404 (recorded, for the rate limit)."""
    hashed = passwords.hash(password)
    with writer() as conn:
        try:
            with conn.transaction():
                user_id = conn.execute("SELECT public.qwiklog_redeem_reset(%s, %s) AS id",
                                       (digest(code or ""), hashed)).fetchone()["id"]
        except psycopg.errors.InsufficientPrivilege:
            record_event(conn, "password_reset", False, ip=ip)
            conn.commit()
            raise Problem(404, RESET_FAILED) from None
        record_event(conn, "password_reset", True, user_id=user_id, ip=ip)
    return str(user_id)


def change_password(secret: str, current: str, new: str) -> None:
    """Check the current password, set the new one, and end the user's other sessions."""
    hashed = passwords.hash(new)
    with writer() as conn:
        me = conn.execute("SELECT * FROM public.qwiklog_session_user(%s)", (digest(secret),)).fetchone()
        if me is None:
            raise Problem(401, "Sign in again.")
        record = conn.execute("SELECT * FROM public.qwiklog_login_record(%s)", (me["identifier"],)).fetchone()
        ok, _ = passwords.verify(record["password_hash"] if record else None, current)
        if not ok:
            record_event(conn, "password_change", False, user_id=me["user_id"])
            conn.commit()
            raise Problem(403, "The current password is wrong.")
        changed = conn.execute("SELECT public.qwiklog_rehash_password(%s, %s, %s) AS ok",
                               (me["user_id"], record["password_hash"], hashed)).fetchone()["ok"]
        if not changed:
            raise Problem(409, "The password changed meanwhile. Sign in again.")
        conn.execute("SELECT public.qwiklog_revoke_user_sessions(%s, %s)", (me["user_id"], digest(secret)))
        record_event(conn, "password_change", True, user_id=me["user_id"])


def revoke_all(secret: str) -> None:
    """Sign out everywhere: every session of this session's user."""
    with writer() as conn:
        found = session_for(secret, conn=conn)
        if found:
            conn.execute("SELECT public.qwiklog_revoke_user_sessions(%s, NULL)", (found["user_id"],))
            record_event(conn, "sign_out", True, user_id=found["user_id"])
