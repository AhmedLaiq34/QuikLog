"""A credential is a bearer token or a person's session; a plain string is still a bearer token (Phase 2 step 1)."""

from hashlib import sha256

import pytest
from fastapi.testclient import TestClient

from qwiklog.errors import Problem
from qwiklog.main import app
from qwiklog.platform.db import Credential, as_credential, session


def settings(conn):
    return conn.execute(
        "SELECT current_setting('app.shop_id', true) AS shop, current_setting('app.token_hash', true) AS token, "
        "current_setting('app.session_hash', true) AS session, current_setting('app.actor_id', true) AS actor"
    ).fetchone()


def test_a_string_and_a_bearer_credential_open_the_same_session(tenants):
    tenant = tenants[0]
    digest = sha256(tenant.token.encode()).hexdigest()
    seen = []
    for credential in (tenant.token, Credential("bearer", tenant.token)):
        for readonly in (False, True):
            with session(credential, readonly=readonly) as (conn, shop_id, actor_id):
                seen.append((shop_id, actor_id, dict(settings(conn))))
    assert seen == [(tenant.shop, tenant.actor,
                     {"shop": tenant.shop, "token": digest, "session": "", "actor": tenant.actor})] * 4
    assert Credential("bearer", tenant.token).digest == digest
    assert as_credential(tenant.token) == Credential("bearer", tenant.token)


def test_the_secret_never_prints():
    assert "secret-value" not in repr(Credential("bearer", "secret-value"))
    assert "secret-value" not in str(Credential("session", "secret-value"))


def test_only_the_two_kinds_exist():
    with pytest.raises(ValueError):
        Credential("cookie", "x")


@pytest.mark.parametrize("credential", ["", "   ", Credential("bearer", ""), None, 42])
def test_an_empty_or_malformed_credential_is_refused(credential):
    with pytest.raises(Problem) as refused, session(credential):
        pass
    assert refused.value.status == 401


def test_a_bearer_secret_is_not_a_session(disposable_database):
    """A session is checked against user_sessions (Phase 2 step 2), so a valid bearer token sent as a session
    proves nothing."""
    import os
    from uuid import uuid4

    import psycopg

    token, shop = uuid4().hex, uuid4()
    with psycopg.connect(os.environ["QWIKLOG_MIGRATOR_DSN"]) as conn:
        conn.execute("INSERT INTO shops (id, name) VALUES (%s, 'Credential')", (shop,))
        conn.execute("INSERT INTO shop_credentials (token_hash, shop_id, actor_id) VALUES (%s, %s, %s)",
                     (sha256(token.encode()).hexdigest(), shop, uuid4()))
    with session(token, readonly=True):
        pass
    with pytest.raises(Problem) as refused, session(Credential("session", token)):
        pass
    assert refused.value.status == 401


def test_the_api_still_takes_a_bearer_header(tenants):
    client = TestClient(app)
    assert client.get("/api/catalog", headers={"Authorization": f"Bearer {tenants[0].token}"}).status_code == 200
    assert client.get("/api/catalog").status_code == 401
    assert client.get("/api/catalog", headers={"Authorization": "Basic abc"}).status_code == 401
