"""API tokens an owner makes, rotates and revokes (ADR 003, D1; Phase 2 step 4)."""

import os
from hashlib import sha256

import psycopg
import pytest
from fastapi.testclient import TestClient

from qwiklog.main import app
from qwiklog.platform.db import session
from tests.people import migrator, owner, send, settings


@pytest.fixture(autouse=True)
def _settings(monkeypatch, disposable_database):
    settings(monkeypatch)


def bearer(token):
    return TestClient(app, headers={"Authorization": f"Bearer {token}"})


def test_an_owner_makes_a_token_that_works_and_is_stored_only_as_a_digest():
    browser, _, body = owner()
    reply = send(browser, "POST", "/api/tokens", {"label": "Shop laptop"})
    assert reply.status_code == 201
    made = reply.json()
    assert made["label"] == "Shop laptop" and len(made["token"]) >= 43
    api = bearer(made["token"])
    assert api.get("/api/catalog").status_code == 200
    assert api.get("/api/session").json()["shop"]["id"] == body["shop"]["id"]
    with migrator() as conn:
        stored = conn.execute("SELECT token_hash, label, created_by FROM shop_credentials WHERE id = %s",
                              (made["id"],)).fetchone()
    assert stored["token_hash"] == sha256(made["token"].encode()).hexdigest() != made["token"]
    assert stored["label"] == "Shop laptop" and stored["created_by"] is not None
    listed = browser.get("/api/tokens").json()
    assert [(item["id"], item["label"], item["revoked_at"]) for item in listed] == [(made["id"], "Shop laptop", None)]
    assert "token" not in listed[0]


def test_rotating_stops_the_old_token_and_starts_a_new_one():
    browser, _, _ = owner()
    old = send(browser, "POST", "/api/tokens", {"label": "Till"}).json()
    new = send(browser, "POST", f"/api/tokens/{old['id']}/rotate")
    assert new.status_code == 201
    new = new.json()
    assert new["label"] == "Till" and new["token"] != old["token"] and new["id"] != old["id"]
    assert bearer(old["token"]).get("/api/catalog").status_code == 401
    assert bearer(new["token"]).get("/api/catalog").status_code == 200
    assert send(browser, "POST", f"/api/tokens/{old['id']}/rotate").status_code == 404
    states = {item["id"]: item["revoked_at"] for item in browser.get("/api/tokens").json()}
    assert states[old["id"]] is not None and states[new["id"]] is None


def test_revoking_stops_the_token_at_once_also_on_a_reader_connection():
    browser, _, _ = owner()
    made = send(browser, "POST", "/api/tokens", {}).json()
    assert made["label"] is None
    with session(made["token"], readonly=True) as (_, shop, _actor):
        assert shop
    assert send(browser, "DELETE", f"/api/tokens/{made['id']}").status_code == 204
    assert bearer(made["token"]).get("/api/catalog").status_code == 401
    with psycopg.connect(os.environ["QWIKLOG_READER_DSN"]) as conn:
        rows = conn.execute("SELECT * FROM public.qwiklog_authenticate(%s)",
                            (sha256(made["token"].encode()).hexdigest(),)).fetchall()
    assert rows == []
    assert send(browser, "DELETE", f"/api/tokens/{made['id']}").status_code == 204    # already revoked: same


def test_a_bearer_token_cannot_make_list_or_revoke_tokens():
    browser, _, _ = owner()
    made = send(browser, "POST", "/api/tokens", {"label": "API"}).json()
    api = bearer(made["token"])
    for method, path in (("POST", "/api/tokens"), ("GET", "/api/tokens"), ("DELETE", f"/api/tokens/{made['id']}"),
                         ("POST", f"/api/tokens/{made['id']}/rotate")):
        reply = api.request(method, path, json={} if method == "POST" else None)
        assert reply.status_code == 403, (method, path)
        assert reply.json()["detail"] == "Sign in on the Enterlogue page to manage members and tokens."
    assert api.get("/api/session").json()["capabilities"].count("members.manage") == 0


def test_a_viewer_cannot_make_tokens():
    browser, _, _ = owner()
    code = send(browser, "POST", "/api/invitations", {}).json()["code"]
    from tests.people import client, signed_in

    viewer = client()
    signed_in(viewer)
    assert send(viewer, "POST", "/api/invitations/accept", {"code": code}).status_code == 200
    reply = send(viewer, "POST", "/api/tokens", {"label": "Mine"})
    assert reply.status_code == 403 and reply.json()["detail"] == "Your shop role does not permit this operation."
    assert viewer.get("/api/tokens").status_code == 403


def test_one_shop_cannot_revoke_or_rotate_another_shops_token():
    aslam, _, _ = owner("Aslam General Store")
    bilal, _, _ = owner("Bilal Traders")
    made = send(aslam, "POST", "/api/tokens", {"label": "Aslam's"}).json()
    assert send(bilal, "DELETE", f"/api/tokens/{made['id']}").status_code == 404
    assert send(bilal, "POST", f"/api/tokens/{made['id']}/rotate").status_code == 404
    assert bilal.get("/api/tokens").json() == []
    assert bearer(made["token"]).get("/api/catalog").status_code == 200


def test_the_operators_create_shop_token_is_not_listed_or_revocable_here():
    browser, _, body = owner()
    with migrator() as conn:
        conn.execute("INSERT INTO shop_credentials (token_hash, shop_id, actor_id) "
                     "SELECT %s, %s, actor_id FROM shop_actors WHERE shop_id = %s LIMIT 1",
                     ("c" * 64, body["shop"]["id"], body["shop"]["id"]))
        legacy = conn.execute("SELECT id FROM shop_credentials WHERE token_hash = %s", ("c" * 64,)).fetchone()["id"]
    assert browser.get("/api/tokens").json() == []
    assert send(browser, "DELETE", f"/api/tokens/{legacy}").status_code == 404
