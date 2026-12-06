"""Invitations, members and the viewer rule (ADR 003, D6, D8, D10; Phase 2 step 6)."""

import base64
from datetime import datetime, timedelta, timezone
from hashlib import sha256

import pytest

from tests.people import client, migrator, owner, send, settings, signed_in, user_id


@pytest.fixture(autouse=True)
def _settings(monkeypatch, disposable_database):
    settings(monkeypatch)


def invite(browser, label=None):
    reply = send(browser, "POST", "/api/invitations", {"label": label} if label else {})
    assert reply.status_code == 201, reply.text
    return reply.json()


def viewer_of(owner_browser):
    """Bilal: signed in, joined the owner's shop with a code. Returns (browser, identifier, session body)."""
    code = invite(owner_browser)["code"]
    browser = client()
    identifier, _ = signed_in(browser)
    reply = send(browser, "POST", "/api/invitations/accept", {"code": code})
    assert reply.status_code == 200, reply.text
    return browser, identifier, reply.json()


def test_bilal_accepts_the_code_and_reads_but_cannot_post():
    aslam, _, shop = owner()
    bilal, _, body = viewer_of(aslam)
    assert body["shop"]["id"] == shop["shop"]["id"] and body["shop"]["role"] == "viewer"
    assert body["capabilities"] == ["shop.read"]
    assert bilal.get("/api/summary").status_code == 200
    assert bilal.get("/api/catalog").status_code == 200
    reply = send(bilal, "POST", "/api/products", {"name": "Chai", "unit": "packet", "sale_price_paisa": 100})
    assert reply.status_code == 403


def test_a_viewer_is_refused_everything_but_reading():
    aslam, _, _ = owner()
    bilal, _, _ = viewer_of(aslam)
    some_id = "00000000-0000-0000-0000-000000000001"
    expense = {"kind": "expense", "category": "rent", "amount_paisa": 500,
               "payments": [{"tender": "cash", "amount_paisa": 500}], "note": "June"}
    refused = [("POST", "/api/ask", {"question": "How much did I sell today?"}),
               ("POST", "/api/drafts", {"text": "sold two chai"}),
               ("POST", "/api/entries", expense),
               ("POST", "/api/products", {"name": "Chai", "unit": "packet", "sale_price_paisa": 100}),
               ("POST", f"/api/events/{some_id}/correction", {"reason": "Wrong amount", "replace": False}),
               ("POST", "/api/tokens", {}), ("GET", "/api/tokens", None),
               ("POST", "/api/invitations", {}), ("GET", "/api/invitations", None),
               ("GET", "/api/members", None), ("DELETE", f"/api/members/{some_id}", None)]
    for method, path, body in refused:
        reply = send(bilal, method, path, body)
        assert reply.status_code == 403, (method, path, reply.status_code, reply.text)
        assert reply.json()["detail"] == "Your shop role does not permit this operation.", (method, path)
    for path in ("/api/summary", "/api/catalog", "/api/events", "/api/reports/stock", "/api/reports/profit",
                 "/api/reports/trial-balance", "/api/session"):
        assert bilal.get(path).status_code == 200, path


def test_ask_drafts_and_entries_are_refused_to_a_viewer_by_role():
    aslam, _, _ = owner()
    bilal, _, _ = viewer_of(aslam)
    for path, body in (("/api/ask", {"question": "How much did I sell today?"}),
                       ("/api/drafts", {"text": "sold two chai for 200"})):
        reply = send(bilal, "POST", path, body)
        assert reply.status_code == 403, (path, reply.text)


def test_a_code_works_once_is_long_and_is_stored_only_as_a_digest():
    aslam, _, _ = owner()
    made = invite(aslam, "For Bilal")
    assert len(base64.urlsafe_b64decode(made["code"] + "==")) * 8 >= 128
    with migrator() as conn:
        stored = conn.execute("SELECT code_hash, label, role FROM invitations WHERE id = %s", (made["id"],)).fetchone()
    assert stored["code_hash"] == sha256(made["code"].encode()).hexdigest()
    assert stored["label"] == "For Bilal" and stored["role"] == "viewer"
    first, second = client(), client()
    signed_in(first)
    signed_in(second)
    assert send(first, "POST", "/api/invitations/accept", {"code": made["code"]}).status_code == 200
    reply = send(second, "POST", "/api/invitations/accept", {"code": made["code"]})
    assert reply.status_code == 404
    assert reply.json()["detail"] == "That invitation code is not valid. Ask the shop owner for a new one."
    listed = aslam.get("/api/invitations").json()
    assert listed[0]["used_at"] is not None and "code" not in listed[0]


def test_expired_revoked_and_unknown_codes_give_the_same_404():
    aslam, _, _ = owner()
    expired, revoked = invite(aslam), invite(aslam)
    with migrator() as conn:
        past = datetime.now(timezone.utc) - timedelta(days=1)
        conn.execute("UPDATE invitations SET created_at = %s - interval '8 days', expires_at = %s WHERE id = %s",
                     (past, past, expired["id"]))
    assert send(aslam, "DELETE", f"/api/invitations/{revoked['id']}").status_code == 204
    bilal = client()
    signed_in(bilal)
    answers = {send(bilal, "POST", "/api/invitations/accept", {"code": code}).json()["detail"]
               for code in (expired["code"], revoked["code"], "not a code at all")}
    assert answers == {"That invitation code is not valid. Ask the shop owner for a new one."}
    assert bilal.get("/api/session").json()["shops"] == []


def test_another_shops_invitation_cannot_be_revoked_here():
    aslam, _, _ = owner("Aslam General Store")
    other, _, _ = owner("Bilal Traders")
    made = invite(aslam)
    assert send(other, "DELETE", f"/api/invitations/{made['id']}").status_code == 404
    assert other.get("/api/invitations").json() == []


def test_the_eleventh_failure_from_one_ip_is_429():
    aslam, _, _ = owner()
    code = invite(aslam)["code"]
    bilal = client(ip="10.9.9.9")
    signed_in(bilal)
    for _ in range(10):
        assert send(bilal, "POST", "/api/invitations/accept", {"code": "wrong code"}).status_code == 404
    reply = send(bilal, "POST", "/api/invitations/accept", {"code": code})
    assert reply.status_code == 429 and int(reply.headers["retry-after"]) > 0


def test_removing_bilal_ends_his_session_and_his_tokens():
    aslam, _, shop = owner()
    bilal, bilal_identifier, _ = viewer_of(aslam)
    bilal_id = user_id(bilal_identifier)
    members = {item["actor_id"]: item for item in aslam.get("/api/members").json()}
    assert members[bilal_id]["role"] == "viewer" and members[bilal_id]["identifier"] == bilal_identifier
    with migrator() as conn:      # a token made for Bilal by the operator, before he was removed
        conn.execute("INSERT INTO shop_credentials (token_hash, shop_id, actor_id) VALUES (%s, %s, %s)",
                     ("d" * 64, shop["shop"]["id"], bilal_id))
    assert send(aslam, "DELETE", f"/api/members/{bilal_id}").status_code == 204
    assert bilal.get("/api/summary").status_code == 401
    assert bilal_id not in {item["actor_id"] for item in aslam.get("/api/members").json()}
    with migrator() as conn:
        assert conn.execute("SELECT * FROM qwiklog_authenticate(%s)", ("d" * 64,)).fetchall() == []
        events = [row["kind"] for row in conn.execute("SELECT kind FROM auth_events WHERE ok ORDER BY id")]
    assert "member_removed" in events and "invitation_accept" in events
    assert send(aslam, "DELETE", f"/api/members/{bilal_id}").status_code == 404


def test_a_removed_viewer_can_be_invited_again_and_returns_as_a_viewer():
    aslam, _, _ = owner()
    bilal, identifier, _ = viewer_of(aslam)
    assert send(aslam, "DELETE", f"/api/members/{user_id(identifier)}").status_code == 204
    again = client()
    again.post("/api/auth/login", json={"identifier": identifier, "password": "a long enough password"})
    reply = send(again, "POST", "/api/invitations/accept", {"code": invite(aslam)["code"]})
    assert reply.status_code == 200 and reply.json()["shop"]["role"] == "viewer"


def test_an_owner_cannot_remove_themself_or_the_last_owner():
    aslam, identifier, _ = owner()
    reply = send(aslam, "DELETE", f"/api/members/{user_id(identifier)}")
    assert reply.status_code == 409 and reply.json()["detail"] == "You cannot remove your own membership."


def test_one_of_two_owners_removes_the_other_and_then_stays():
    aslam, aslam_identifier, shop = owner()
    second = client()
    second_identifier, _ = signed_in(second)
    with migrator() as conn:
        conn.execute("INSERT INTO shop_actors (shop_id, actor_id, role) VALUES (%s, %s, 'owner')",
                     (shop["shop"]["id"], user_id(second_identifier)))
    assert send(second, "POST", "/api/session/shop", {"shop_id": shop["shop"]["id"]}).status_code == 200
    assert send(second, "DELETE", f"/api/members/{user_id(aslam_identifier)}").status_code == 204
    assert aslam.get("/api/summary").status_code == 401
    assert [item["role"] for item in second.get("/api/members").json()] == ["owner"]
    assert send(second, "DELETE", f"/api/members/{user_id(second_identifier)}").status_code == 409


def test_the_database_refuses_removing_the_last_owner():
    """Through the API an owner always remains (they cannot remove themself); the function checks anyway."""
    import os

    import psycopg

    aslam, identifier, shop = owner()
    digest = sha256(aslam.cookies["qwiklog_session"].encode()).hexdigest()
    with psycopg.connect(os.environ["QWIKLOG_WRITER_DSN"]) as conn:
        with pytest.raises(psycopg.Error) as err:
            conn.execute("SELECT public.qwiklog_remove_member(%s, %s)", (digest, user_id(identifier)))
    assert err.value.sqlstate == "QW409"
    with migrator() as conn:      # a second, token-only owner removed earlier does not count
        conn.execute("INSERT INTO shop_actors (shop_id, actor_id, role, removed_at) "
                     "VALUES (%s, gen_random_uuid(), 'owner', now())", (shop["shop"]["id"],))
        count = conn.execute("SELECT count(*) AS n FROM shop_actors WHERE shop_id = %s AND role = 'owner' "
                             "AND removed_at IS NULL", (shop["shop"]["id"],)).fetchone()["n"]
    assert count == 1
