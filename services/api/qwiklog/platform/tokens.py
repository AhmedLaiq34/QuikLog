"""API tokens an owner makes for API clients (ADR 003, D1, D14; Phase 2 step 4).

A token is a 256-bit random value shown once; only its SHA-256 digest is stored. Its actor is the owner who
made it, so removing that person from the shop stops the token. Only a person's session with
`members.manage` reaches these functions: a bearer token cannot mint another (D1).
"""

from __future__ import annotations

import secrets

import psycopg

from qwiklog.errors import Problem
from qwiklog.platform import accounts
from qwiklog.platform.db import Credential
from qwiklog.platform.members import as_person, translate

NO_TOKEN = "No such token."


def _issue(conn, cred: Credential, label: str | None) -> dict:
    token = secrets.token_urlsafe(32)
    made = conn.execute("SELECT public.qwiklog_issue_token(%s, %s, %s) AS id",
                        (cred.digest, label, accounts.digest(token))).fetchone()["id"]
    return {"id": str(made), "label": label, "token": token}


def issue(cred: Credential, label: str | None) -> dict:
    with as_person(cred) as (conn, live):
        made = _issue(conn, cred, label)
        accounts.record_event(conn, "token_issued", True, user_id=live["user_id"])
    return made


def listed(cred: Credential) -> list[dict]:
    with as_person(cred) as (conn, _):
        rows = conn.execute("SELECT * FROM public.qwiklog_tokens(%s)", (cred.digest,)).fetchall()
    return [{"id": str(row["id"]), "label": row["label"], "created_at": row["created_at"].isoformat(),
             "revoked_at": row["revoked_at"].isoformat() if row["revoked_at"] else None} for row in rows]


def _revoke(conn, cred: Credential, token_id) -> str | None:
    try:
        with conn.transaction():
            return conn.execute("SELECT public.qwiklog_revoke_token(%s, %s) AS label",
                                (cred.digest, token_id)).fetchone()["label"]
    except psycopg.Error as exc:
        raise translate(exc, NO_TOKEN) from None


def revoke(cred: Credential, token_id) -> None:
    with as_person(cred) as (conn, live):
        _revoke(conn, cred, token_id)
        accounts.record_event(conn, "token_revoked", True, user_id=live["user_id"])


def rotate(cred: Credential, token_id) -> dict:
    """A new token with the same label; the old one is revoked in the same transaction. A token already
    revoked is not rotated (404)."""
    with as_person(cred) as (conn, live):
        found = next((row for row in conn.execute("SELECT * FROM public.qwiklog_tokens(%s)", (cred.digest,))
                      if str(row["id"]) == str(token_id)), None)
        if found is None or found["revoked_at"] is not None:
            raise Problem(404, NO_TOKEN)
        label = _revoke(conn, cred, token_id)
        made = _issue(conn, cred, label)
        accounts.record_event(conn, "token_revoked", True, user_id=live["user_id"])
        accounts.record_event(conn, "token_issued", True, user_id=live["user_id"])
    return made

