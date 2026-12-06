"""People over HTTP for the account tests (Phase 2 steps 4 to 6): a browser-like client from an IP of its own,
registration, sign-in and a shop of one's own made through the API."""

import os
from itertools import count
from uuid import uuid4

import psycopg
from fastapi.testclient import TestClient
from psycopg.rows import dict_row

from qwiklog.main import app

PASSWORD = "a long enough password"
PAGE = "http://127.0.0.1:3000"
_ips = count(1)


def settings(monkeypatch):
    monkeypatch.setenv("QWIKLOG_TRUST_FORWARDED", "1")
    monkeypatch.setenv("QWIKLOG_COOKIE_SECURE", "0")
    monkeypatch.delenv("QWIKLOG_ALLOWED_ORIGINS", raising=False)


def client(ip=None):
    """TestClient talks http, so the cookie is not Secure. Each client has its own forwarded IP, so the per-IP
    limits stay apart, unless `ip` is given."""
    n = next(_ips)
    return TestClient(app, headers={"X-Forwarded-For": ip or f"10.2.{n // 250}.{n % 250 + 1}", "Origin": PAGE})


def migrator():
    return psycopg.connect(os.environ["QWIKLOG_MIGRATOR_DSN"], row_factory=dict_row)


def new_identifier():
    return f"{uuid4().hex[:10]}@example.test"


def signed_in(browser, identifier=None):
    """Register and sign in. Returns (identifier, session body)."""
    identifier = identifier or new_identifier()
    assert browser.post("/api/auth/register", json={"identifier": identifier, "password": PASSWORD}
                        ).status_code == 202
    reply = browser.post("/api/auth/login", json={"identifier": identifier, "password": PASSWORD})
    assert reply.status_code == 200, reply.text
    return identifier, reply.json()


def csrf(browser) -> dict:
    return {"X-CSRF-Token": browser.get("/api/session").json()["csrf_token"]}


def send(browser, method, path, json=None):
    """A request with the session's CSRF token, as the page sends it."""
    return browser.request(method, path, json=json, headers=csrf(browser))


def owner(name="Aslam General Store"):
    """A signed-in owner of a new shop made through the API. Returns (browser, identifier, session body)."""
    browser = client()
    identifier, _ = signed_in(browser)
    reply = send(browser, "POST", "/api/shops", {"name": name})
    assert reply.status_code == 201, reply.text
    return browser, identifier, reply.json()


def user_id(identifier):
    with migrator() as conn:
        return str(conn.execute("SELECT id FROM users WHERE identifier = %s", (identifier,)).fetchone()["id"])
