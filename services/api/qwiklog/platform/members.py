"""Shops, members and invitations (ADR 003, D1, D6, D10, D12; Phase 2 steps 5 and 6).

Every change runs a definer function of migration 013 that takes the session's digest and checks the person
again inside the database. This module checks first only to give the right message: a bearer token cannot
manage anything (D1), a session needs a chosen shop, and members, invitations and tokens need an owner.
"""

from __future__ import annotations

import os
import secrets
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone

import psycopg

from qwiklog.errors import Problem
from qwiklog.platform import accounts, ratelimit
from qwiklog.platform.db import Credential

SESSION_ONLY = "Sign in on the Enterlogue page to manage members and tokens."
NO_SHOP = "Create a shop or choose one first."
NOT_OWNER = "Your shop role does not permit this operation."
NOT_MEMBER = "You are not a member of that shop."
INVITATION_FAILED = "That invitation code is not valid. Ask the shop owner for a new one."
_CONFLICTS = {
    "an owner cannot remove their own membership": "You cannot remove your own membership.",
    "the shop needs an owner": "The shop needs at least one owner.",
}


def invite_days() -> int:
    try:
        days = int(os.getenv("QWIKLOG_INVITE_DAYS", "7"))
    except ValueError:
        raise Problem(503, "Set QWIKLOG_INVITE_DAYS to a whole number of days.") from None
    if not 1 <= days <= 30:
        raise Problem(503, "Set QWIKLOG_INVITE_DAYS between 1 and 30.")
    return days


def translate(exc: psycopg.Error, not_found: str = "Not found.") -> Problem:
    """The API status for a definer function's QW403, QW404 or QW409."""
    code = getattr(exc, "sqlstate", None)
    text = exc.diag.message_primary if getattr(exc, "diag", None) else ""
    if code == "QW404":
        return Problem(404, not_found)
    if code == "QW409":
        return Problem(409, _CONFLICTS.get(text or "", "That change is not allowed."))
    if code == "QW403":
        return Problem(403, NOT_OWNER)
    raise exc


@contextmanager
def as_person(cred: Credential, *, owner: bool = True) -> Iterator[tuple[psycopg.Connection, dict | None]]:
    """A writer connection for a live session; with `owner`, the session's chosen shop must be the person's
    as an owner. Yields the connection and the live session (None only when it is not live, which is 401)."""
    if cred.kind != "session":
        raise Problem(403, SESSION_ONLY)
    with accounts.writer() as conn:
        live = accounts.session_for(cred.secret, conn=conn)
        if live is None:
            raise Problem(401, "Sign in again.")
        if owner:
            if live["shop_id"] is None:
                raise Problem(403, NO_SHOP)
            if live["actor_role"] != "owner":
                raise Problem(403, NOT_OWNER)
        yield conn, live


def create_shop(cred: Credential, name: str) -> str:
    if cred.kind != "session":
        raise Problem(403, "Sign in on the Enterlogue page to make a shop.")
    with as_person(cred, owner=False) as (conn, _):
        return str(conn.execute("SELECT public.qwiklog_create_shop(%s, %s) AS id",
                                (cred.digest, name.strip())).fetchone()["id"])


def choose_shop(cred: Credential, shop_id) -> None:
    if cred.kind != "session":
        raise Problem(403, "An API token always acts in its own shop.")
    with as_person(cred, owner=False) as (conn, _):
        try:
            conn.execute("SELECT public.qwiklog_choose_shop(%s, %s)", (cred.digest, shop_id))
        except psycopg.Error as exc:
            if getattr(exc, "sqlstate", None) == "QW403":
                raise Problem(403, NOT_MEMBER) from None
            raise


def members(cred: Credential) -> list[dict]:
    with as_person(cred) as (conn, _):
        rows = conn.execute("SELECT * FROM public.qwiklog_members(%s)", (cred.digest,)).fetchall()
    return [{"actor_id": str(row["actor_id"]), "identifier": row["identifier"], "role": row["role"],
             "since": row["since"].isoformat()} for row in rows]


def remove_member(cred: Credential, actor_id) -> None:
    """Ends the member's sessions in this shop; their tokens stop through qwiklog_authenticate."""
    with as_person(cred) as (conn, live):
        try:
            with conn.transaction():
                conn.execute("SELECT public.qwiklog_remove_member(%s, %s)", (cred.digest, actor_id))
        except psycopg.Error as exc:
            raise translate(exc, "No such member.") from None
        accounts.record_event(conn, "member_removed", True, user_id=live["user_id"])


def create_invitation(cred: Credential, label: str | None) -> dict:
    """A viewer invitation. The code (192 bits) is shown once; only its digest is stored (D6)."""
    code = secrets.token_urlsafe(24)
    expires = datetime.now(timezone.utc) + timedelta(days=invite_days())
    with as_person(cred) as (conn, _):
        made = conn.execute("SELECT public.qwiklog_create_invitation(%s, %s, %s, %s) AS id",
                            (cred.digest, accounts.digest(code), label, expires)).fetchone()["id"]
    return {"id": str(made), "code": code, "label": label, "expires_at": expires.isoformat()}


def invitations(cred: Credential) -> list[dict]:
    with as_person(cred) as (conn, _):
        rows = conn.execute("SELECT * FROM public.qwiklog_invitations(%s)", (cred.digest,)).fetchall()
    return [{"id": str(row["id"]), "label": row["label"], "created_at": row["created_at"].isoformat(),
             "expires_at": row["expires_at"].isoformat(),
             "revoked_at": row["revoked_at"].isoformat() if row["revoked_at"] else None,
             "used_at": row["used_at"].isoformat() if row["used_at"] else None} for row in rows]


def revoke_invitation(cred: Credential, invitation_id) -> None:
    with as_person(cred) as (conn, _):
        try:
            conn.execute("SELECT public.qwiklog_revoke_invitation(%s, %s)", (cred.digest, invitation_id))
        except psycopg.Error as exc:
            raise translate(exc, "No such invitation.") from None


def accept_invitation(cred: Credential, code: str, *, ip: str | None) -> None:
    """Join the code's shop as a viewer, and choose it. Any bad code is the same 404, and counts for D8."""
    if cred.kind != "session":
        raise Problem(403, SESSION_ONLY)
    with as_person(cred, owner=False) as (conn, live):
        ratelimit.check(conn, "invitation_accept", ip=ip)
        try:
            with conn.transaction():
                conn.execute("SELECT public.qwiklog_accept_invitation(%s, %s)",
                             (cred.digest, accounts.digest(code or "")))
        except psycopg.Error as exc:
            if getattr(exc, "sqlstate", None) != "QW404":
                raise
            accounts.record_event(conn, "invitation_accept", False, user_id=live["user_id"], ip=ip)
            conn.commit()
            raise Problem(404, INVITATION_FAILED) from None
        accounts.record_event(conn, "invitation_accept", True, user_id=live["user_id"], ip=ip)
