"""The HTTP side of accounts (Phase 2 step 3): the cookie, the session body and the rate-limited flows.

`accounts` holds the database calls; this module adds the rate limits (D8), the cookie (D4) and the body that
`GET /api/session` returns for a session or a bearer credential.
"""

from __future__ import annotations

import os

import psycopg
from psycopg.rows import dict_row

from qwiklog.errors import Problem
from qwiklog.platform import accounts, ratelimit
from qwiklog.platform.db import Credential, capabilities, session

COOKIE = "qwiklog_session"
REGISTERED = "If that identifier is free, the account is made. Sign in to continue."


def cookie_secure() -> bool:
    return os.getenv("QWIKLOG_COOKIE_SECURE", "1") != "0"


def set_cookie(response, made: accounts.NewSession) -> None:
    response.set_cookie(COOKIE, made.secret, max_age=accounts.session_hours() * 3600, path="/", httponly=True,
                        samesite="lax", secure=cookie_secure())


def clear_cookie(response) -> None:
    response.delete_cookie(COOKIE, path="/", httponly=True, samesite="lax", secure=cookie_secure())


def register(identifier, password, display_name, *, ip) -> None:
    """The same answer whether or not the identifier is taken (the caller returns REGISTERED)."""
    with accounts.writer() as conn:
        ratelimit.check(conn, "register", ip=ip)
    accounts.register(identifier, password, display_name, ip=ip)


def login(identifier, password, *, ip) -> accounts.NewSession:
    try:
        _, value = accounts.normalise_identifier(identifier)
    except Problem:
        value = None
    with accounts.writer() as conn:
        ratelimit.check(conn, "sign_in", identifier=value, ip=ip)   # a correct password is refused too
    return accounts.login(identifier, password, ip=ip)


def reset(code, new_password, *, ip) -> None:
    with accounts.writer() as conn:
        ratelimit.check(conn, "password_reset", ip=ip)
    accounts.redeem_reset(code, new_password, ip=ip)


def _shop_names(secret: str) -> dict[str, str]:
    """The names of the person's shops, read through the member policy of migration 012."""
    with psycopg.connect(os.environ["QWIKLOG_READER_DSN"], row_factory=dict_row) as conn:
        conn.execute("SET TRANSACTION READ ONLY")
        conn.execute("SELECT set_config('app.session_hash', %s, true)", (accounts.digest(secret),))
        return {str(row["id"]): row["name"] for row in conn.execute("SELECT id, name FROM public.shops")}


def body(cred: Credential) -> dict:
    """Who the credential is, the shop it acts in, its role there and what it may do (Phase 1 issue 6)."""
    if cred.kind == "bearer":
        with session(cred, readonly=True) as (conn, shop_id, _):
            name = conn.execute("SELECT name FROM public.shops WHERE id = %s", (shop_id,)).fetchone()["name"]
            role = conn.execute("SELECT actor_role FROM public.qwiklog_authenticate(%s)", (cred.digest,)
                                ).fetchone()["actor_role"]
        shop = {"id": shop_id, "name": name, "role": role}
        return {"user": None, "shop": shop, "shops": [shop], "capabilities": capabilities(role, "bearer"),
                "csrf_token": None, "expires_at": None}
    with accounts.writer() as conn:
        live = accounts.session_for(cred.secret, conn=conn)
        if live is None:
            raise Problem(401, "Sign in again.")
        me = conn.execute("SELECT * FROM public.qwiklog_session_user(%s)", (cred.digest,)).fetchone()
        roles = {str(row["shop_id"]): row["role"] for row in conn.execute(
            "SELECT * FROM public.qwiklog_session_memberships(%s)", (cred.digest,))}
    names = _shop_names(cred.secret)
    shops = sorted(({"id": shop_id, "name": names.get(shop_id, ""), "role": role} for shop_id, role in roles.items()),
                   key=lambda item: (item["name"].lower(), item["id"]))
    current = str(live["shop_id"]) if live["shop_id"] else None
    shop = next((item for item in shops if item["id"] == current), None)
    return {"user": {"id": str(me["user_id"]), "identifier": me["identifier"], "kind": me["kind"],
                     "display_name": me["display_name"]},
            "shop": shop, "shops": shops, "capabilities": capabilities(shop["role"] if shop else None, "session"),
            "csrf_token": live["csrf_token"], "expires_at": live["expires_at"].isoformat()}
