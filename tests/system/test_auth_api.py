"""Sign-in over HTTP: register, login, the cookie, CSRF, rate limits, reset, logout and the session body
(ADR 003; Phase 2 step 3). Each test sends its own forwarded IP, so the per-IP limits stay apart."""

import os
from datetime import datetime, timedelta, timezone
from hashlib import sha256
from itertools import count
from uuid import uuid4

import psycopg
import pytest
from fastapi.testclient import TestClient
from psycopg.rows import dict_row

from qwiklog.main import app
from qwiklog.platform import accounts

PASSWORD = "a long enough password"
PAGE = "http://127.0.0.1:3000"
_ips = count(1)


@pytest.fixture(autouse=True)
def settings(monkeypatch, disposable_database):
    monkeypatch.setenv("QWIKLOG_TRUST_FORWARDED", "1")
    monkeypatch.setenv("QWIKLOG_COOKIE_SECURE", "0")
    monkeypatch.delenv("QWIKLOG_ALLOWED_ORIGINS", raising=False)


def client():
    """A browser-like client from one IP of its own. TestClient talks http, so the cookie is not Secure."""
    ip = f"10.1.{next(_ips) // 250}.{next(_ips) % 250 + 1}"
    return TestClient(app, headers={"X-Forwarded-For": ip, "Origin": PAGE})


def migrator():
    return psycopg.connect(os.environ["QWIKLOG_MIGRATOR_DSN"], row_factory=dict_row)


def new_identifier():
    return f"{uuid4().hex[:10]}@example.test"


def registered(browser, identifier=None):
    identifier = identifier or new_identifier()
    reply = browser.post("/api/auth/register", json={"identifier": identifier, "password": PASSWORD})
    assert reply.status_code == 202
    return identifier


def signed_in(browser, identifier=None):
    identifier = registered(browser, identifier)
    reply = browser.post("/api/auth/login", json={"identifier": identifier, "password": PASSWORD})
    assert reply.status_code == 200, reply.text
    return identifier, reply.json()


def member(identifier, role="owner", name="Aslam General Store"):
    shop = uuid4()
    with migrator() as conn:
        user = conn.execute("SELECT id FROM users WHERE identifier = %s", (identifier,)).fetchone()["id"]
        conn.execute("INSERT INTO shops (id, name) VALUES (%s, %s)", (shop, name))
        conn.execute("INSERT INTO shop_actors (shop_id, actor_id, role) VALUES (%s, %s, %s)", (shop, user, role))
    return str(shop), str(user)


def choose(browser, shop):
    """Point the browser's session at a shop (step 5 adds the endpoint; here the row is set directly)."""
    digest = sha256(browser.cookies["qwiklog_session"].encode()).hexdigest()
    with migrator() as conn:
        conn.execute("UPDATE user_sessions SET shop_id = %s WHERE token_hash = %s", (shop, digest))


def test_register_twice_gives_the_same_answer_and_one_account():
    browser = client()
    identifier = new_identifier()
    first = browser.post("/api/auth/register", json={"identifier": identifier, "password": PASSWORD})
    second = browser.post("/api/auth/register", json={"identifier": identifier.upper(), "password": "other password"})
    assert first.status_code == second.status_code == 202
    assert first.json() == second.json() == {"detail": "If that identifier is free, the account is made. "
                                                       "Sign in to continue."}
    assert "set-cookie" not in first.headers and "set-cookie" not in second.headers
    with migrator() as conn:
        assert conn.execute("SELECT count(*) AS n FROM users WHERE identifier = %s", (identifier,)
                            ).fetchone()["n"] == 1


def test_sign_in_sets_the_cookie_and_the_session_answers():
    browser = client()
    identifier, body = signed_in(browser)
    cookie = browser.cookies.get("qwiklog_session")
    assert cookie and body["user"]["identifier"] == identifier and body["shop"] is None and body["shops"] == []
    assert body["capabilities"] == [] and body["csrf_token"]
    header = next(value for key, value in browser.post("/api/auth/login", json={
        "identifier": identifier, "password": PASSWORD}).headers.multi_items() if key == "set-cookie")
    parts = {part.strip().split("=")[0].lower() for part in header.split(";")}
    assert {"httponly", "path", "max-age"} <= parts and "secure" not in parts
    assert "samesite=lax" in header.lower()
    session = browser.get("/api/session")
    assert session.status_code == 200 and session.json()["user"]["identifier"] == identifier
    assert TestClient(app).get("/api/session").status_code == 401


def test_the_cookie_is_secure_unless_the_setting_is_zero(monkeypatch):
    monkeypatch.setenv("QWIKLOG_COOKIE_SECURE", "1")
    browser = client()
    identifier = registered(browser)
    reply = browser.post("/api/auth/login", json={"identifier": identifier, "password": PASSWORD})
    assert "secure" in reply.headers["set-cookie"].lower()


def test_a_wrong_password_and_an_unknown_identifier_get_the_same_401():
    browser = client()
    identifier = registered(browser)
    wrong = browser.post("/api/auth/login", json={"identifier": identifier, "password": "not the password"})
    unknown = browser.post("/api/auth/login", json={"identifier": new_identifier(), "password": PASSWORD})
    assert wrong.status_code == unknown.status_code == 401
    assert wrong.json() == unknown.json() == {"detail": "The identifier or password is wrong."}


def test_the_sixth_failure_is_429_and_locks_the_right_password_too():
    browser = client()
    identifier = registered(browser)
    for _ in range(5):
        assert browser.post("/api/auth/login", json={"identifier": identifier, "password": "wrong password"}
                            ).status_code == 401
    locked = browser.post("/api/auth/login", json={"identifier": identifier, "password": "wrong password"})
    assert locked.status_code == 429 and int(locked.headers["Retry-After"]) > 0
    assert client().post("/api/auth/login", json={"identifier": identifier, "password": PASSWORD}
                         ).status_code == 429                      # by identifier, from any IP


def test_register_is_limited_per_ip():
    browser = client()
    for _ in range(5):
        registered(browser)
    assert browser.post("/api/auth/register", json={"identifier": new_identifier(), "password": PASSWORD}
                        ).status_code == 429


def test_a_cookie_post_needs_the_csrf_token_and_the_page_origin():
    browser = client()
    identifier, body = signed_in(browser)
    shop, _ = member(identifier)
    choose(browser, shop)
    product = {"name": f"Milk {uuid4().hex[:6]}", "unit": "litre", "sale_price_paisa": 22000}
    assert browser.post("/api/products", json=product).status_code == 403
    assert browser.post("/api/products", json=product, headers={"X-CSRF-Token": "wrong"}).status_code == 403
    foreign = browser.post("/api/products", json=product,
                           headers={"X-CSRF-Token": body["csrf_token"], "Origin": "https://evil.example"})
    assert foreign.status_code == 403
    assert foreign.json()["detail"] == "The request did not come from the Enterlogue page. Reload and try again."
    made = browser.post("/api/products", json=product, headers={"X-CSRF-Token": body["csrf_token"]})
    assert made.status_code == 201, made.text
    assert browser.get("/api/catalog").status_code == 200          # a GET needs no token


def test_a_bearer_post_needs_no_csrf_token():
    token, shop = uuid4().hex, uuid4()
    with migrator() as conn:
        conn.execute("INSERT INTO shops (id, name) VALUES (%s, 'Bearer shop')", (shop,))
        conn.execute("INSERT INTO shop_credentials (token_hash, shop_id, actor_id) VALUES (%s, %s, %s)",
                     (sha256(token.encode()).hexdigest(), shop, uuid4()))
    api = TestClient(app, headers={"Authorization": f"Bearer {token}", "Origin": "https://elsewhere.example"})
    assert api.post("/api/products", json={"name": "Tea", "unit": "packet", "sale_price_paisa": 35000}
                    ).status_code == 201
    body = api.get("/api/session").json()
    assert body["user"] is None and body["csrf_token"] is None and body["shop"]["role"] == "owner"
    assert "members.manage" not in body["capabilities"] and "ledger.post" in body["capabilities"]


def test_logout_ends_the_cookie_and_all_ends_every_session():
    first = client()
    identifier, body = signed_in(first)
    second = client()
    second_body = second.post("/api/auth/login", json={"identifier": identifier, "password": PASSWORD}).json()
    assert first.post("/api/auth/logout", json={}, headers={"X-CSRF-Token": body["csrf_token"]}).status_code == 204
    assert first.get("/api/session").status_code == 401
    assert second.get("/api/session").status_code == 200
    third = client()
    third.post("/api/auth/login", json={"identifier": identifier, "password": PASSWORD})
    assert second.post("/api/auth/logout", json={"all": True},
                       headers={"X-CSRF-Token": second_body["csrf_token"]}).status_code == 204
    assert second.get("/api/session").status_code == 401 and third.get("/api/session").status_code == 401


def test_a_password_change_ends_the_other_sessions():
    browser = client()
    identifier, body = signed_in(browser)
    other = client()
    other.post("/api/auth/login", json={"identifier": identifier, "password": PASSWORD})
    wrong = browser.post("/api/account/password", json={"current": "not it at all", "new": "the next password"},
                         headers={"X-CSRF-Token": body["csrf_token"]})
    assert wrong.status_code == 403
    changed = browser.post("/api/account/password", json={"current": PASSWORD, "new": "the next password"},
                           headers={"X-CSRF-Token": body["csrf_token"]})
    assert changed.status_code == 204
    assert browser.get("/api/session").status_code == 200 and other.get("/api/session").status_code == 401
    assert client().post("/api/auth/login", json={"identifier": identifier, "password": "the next password"}
                         ).status_code == 200


def test_a_reset_code_works_once_and_wrong_codes_are_limited():
    browser = client()
    identifier, _ = signed_in(browser)
    code = uuid4().hex + uuid4().hex
    with migrator() as conn:
        conn.execute("SELECT qwiklog_issue_reset(%s, %s, %s)",
                     (identifier, accounts.digest(code), datetime.now(timezone.utc) + timedelta(hours=1)))
    redeemer = client()
    assert redeemer.post("/api/auth/reset", json={"code": code, "new_password": "reset password one"}
                         ).status_code == 204
    assert browser.get("/api/session").status_code == 401
    used = redeemer.post("/api/auth/reset", json={"code": code, "new_password": "reset password two"})
    assert used.status_code == 404
    for _ in range(9):
        assert redeemer.post("/api/auth/reset", json={"code": "nope", "new_password": "reset password two"}
                             ).json() == used.json()
    assert redeemer.post("/api/auth/reset", json={"code": "nope", "new_password": "reset password two"}
                         ).status_code == 429


def test_the_session_body_gives_each_role_its_capabilities():
    owner_browser, viewer_browser = client(), client()
    owner_id, _ = signed_in(owner_browser)
    viewer_id, _ = signed_in(viewer_browser)
    shop, _ = member(owner_id)
    with migrator() as conn:
        viewer = conn.execute("SELECT id FROM users WHERE identifier = %s", (viewer_id,)).fetchone()["id"]
        conn.execute("INSERT INTO shop_actors (shop_id, actor_id, role) VALUES (%s, %s, 'viewer')", (shop, viewer))
    for browser in (owner_browser, viewer_browser):
        choose(browser, shop)
    owner, viewer_body = owner_browser.get("/api/session").json(), viewer_browser.get("/api/session").json()
    assert owner["shop"] == {"id": shop, "name": "Aslam General Store", "role": "owner"}
    assert "members.manage" in owner["capabilities"] and "model.use" in owner["capabilities"]
    assert viewer_body["shop"]["role"] == "viewer" and viewer_body["capabilities"] == ["shop.read"]
    assert viewer_browser.get("/api/catalog").status_code == 200
