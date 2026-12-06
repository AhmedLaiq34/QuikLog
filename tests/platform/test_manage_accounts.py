"""The operator's account commands: adopt-shop and reset-password (ADR 003, D6, D12; Phase 2 step 5)."""

import base64
import os
import sys
from hashlib import sha256
from uuid import uuid4

import psycopg
import pytest

from qwiklog.platform import manage
from tests.people import PASSWORD, client, migrator, send, settings, signed_in


@pytest.fixture(autouse=True)
def _settings(monkeypatch, disposable_database):
    settings(monkeypatch)


def run(monkeypatch, capsys, *argv):
    monkeypatch.setattr(sys, "argv", ["manage.py", *argv])
    status = manage.main()
    out = capsys.readouterr()
    return status, out.out, out.err


def test_adopt_shop_makes_a_person_a_second_owner_and_the_old_token_keeps_working(monkeypatch, capsys):
    with psycopg.connect(os.environ["QWIKLOG_MIGRATOR_DSN"]) as conn:
        shop_id, token = manage.create_shop(conn, "Old Shop")
    browser = client()
    identifier, _ = signed_in(browser)
    status, out, _ = run(monkeypatch, capsys, "adopt-shop", "--shop-id", str(shop_id), "--identifier",
                         identifier.upper())
    assert status == 0 and out.strip() == f"{identifier} is now an owner of shop {shop_id}."
    body = send(browser, "POST", "/api/session/shop", {"shop_id": str(shop_id)}).json()
    assert body["shop"]["role"] == "owner" and body["shop"]["name"] == "Old Shop"
    assert len(browser.get("/api/members").json()) == 2
    api = client()
    assert api.get("/api/catalog", headers={"Authorization": f"Bearer {token}"}).status_code == 200


def test_adopt_shop_refuses_an_unknown_person_or_shop(monkeypatch, capsys):
    with psycopg.connect(os.environ["QWIKLOG_MIGRATOR_DSN"]) as conn:
        shop_id, _ = manage.create_shop(conn, "Old Shop")
    status, _, err = run(monkeypatch, capsys, "adopt-shop", "--shop-id", str(shop_id), "--identifier",
                         "nobody@example.test")
    assert status == 1 and "No person has that identifier" in err
    identifier, _ = signed_in(client())
    status, _, err = run(monkeypatch, capsys, "adopt-shop", "--shop-id", str(uuid4()), "--identifier", identifier)
    assert status == 1 and "No shop has that ID" in err


def test_reset_password_prints_a_long_code_that_works_once(monkeypatch, capsys):
    browser = client()
    identifier, _ = signed_in(browser)
    status, out, _ = run(monkeypatch, capsys, "reset-password", "--identifier", identifier)
    assert status == 0 and "shown once, valid 24 hours" in out
    code = out.strip().splitlines()[-1]
    assert len(base64.urlsafe_b64decode(code + "==")) * 8 >= 128
    with migrator() as conn:
        stored = conn.execute("SELECT code_hash FROM password_resets ORDER BY created_at DESC LIMIT 1").fetchone()
    assert stored["code_hash"] == sha256(code.encode()).hexdigest()
    new_password = "a different long password"
    reset = client()
    assert reset.post("/api/auth/reset", json={"code": code, "new_password": new_password}).status_code == 204
    assert reset.post("/api/auth/reset", json={"code": code, "new_password": new_password}).status_code == 404
    assert browser.get("/api/session").status_code == 401             # every session ended
    login = client().post("/api/auth/login", json={"identifier": identifier, "password": new_password})
    assert login.status_code == 200
    old = client().post("/api/auth/login", json={"identifier": identifier, "password": PASSWORD})
    assert old.status_code == 401


def test_reset_hours_come_from_the_setting(monkeypatch, capsys):
    identifier, _ = signed_in(client())
    monkeypatch.setenv("QWIKLOG_RESET_HOURS", "2")
    status, out, _ = run(monkeypatch, capsys, "reset-password", "--identifier", identifier)
    assert status == 0 and "valid 2 hours" in out
    monkeypatch.setenv("QWIKLOG_RESET_HOURS", "0")
    status, _, err = run(monkeypatch, capsys, "reset-password", "--identifier", identifier)
    assert status == 1 and "QWIKLOG_RESET_HOURS" in err
