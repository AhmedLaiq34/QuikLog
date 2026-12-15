"""Making and choosing shops (ADR 003; Phase 2 step 5)."""

from hashlib import sha256
from uuid import uuid4

import pytest

from tests.people import client, csrf, migrator, owner, send, settings, signed_in


@pytest.fixture(autouse=True)
def _settings(monkeypatch, disposable_database):
    settings(monkeypatch)


def test_aslam_makes_a_shop_and_sees_its_empty_books():
    browser, identifier, body = owner("Aslam General Store")
    assert body["user"]["identifier"] == identifier
    assert body["shop"]["name"] == "Aslam General Store" and body["shop"]["role"] == "owner"
    assert "members.manage" in body["capabilities"] and "model.use" in body["capabilities"]
    assert [shop["id"] for shop in body["shops"]] == [body["shop"]["id"]]
    catalog = browser.get("/api/catalog")
    assert catalog.status_code == 200 and catalog.json()["products"] == [] and catalog.json()["parties"] == []
    assert browser.get("/api/summary").status_code == 200
    with migrator() as conn:
        row = conn.execute("SELECT role FROM shop_actors a JOIN users u ON u.id = a.actor_id "
                           "WHERE a.shop_id = %s AND u.identifier = %s", (body["shop"]["id"], identifier)).fetchone()
    assert row["role"] == "owner"


def test_a_product_added_in_a_new_shop_stays_there():
    aslam, _, mine = owner("Aslam General Store")
    bilal, _, theirs = owner("Bilal Traders")
    product = {"name": "Chai patti", "unit": "packet", "sale_price_paisa": 25000}
    assert send(aslam, "POST", "/api/products", product).status_code == 201
    assert [p["name"] for p in aslam.get("/api/catalog").json()["products"]] == ["Chai patti"]
    assert bilal.get("/api/catalog").json()["products"] == []
    assert mine["shop"]["id"] != theirs["shop"]["id"]


def test_a_second_person_cannot_choose_or_see_the_shop():
    _, _, mine = owner()
    stranger = client()
    signed_in(stranger)
    reply = send(stranger, "POST", "/api/session/shop", {"shop_id": mine["shop"]["id"]})
    assert reply.status_code == 403 and reply.json()["detail"] == "You are not a member of that shop."
    reply = send(stranger, "POST", "/api/session/shop", {"shop_id": str(uuid4())})
    assert reply.status_code == 403
    assert stranger.get("/api/session").json()["shops"] == []


def test_a_person_with_no_shop_is_told_to_make_one():
    browser = client()
    signed_in(browser)
    for path in ("/api/catalog", "/api/summary"):
        reply = browser.get(path)
        assert reply.status_code == 403 and reply.json()["detail"] == "Create a shop or choose one first."
    assert browser.get("/api/members").json()["detail"] == "Create a shop or choose one first."


def test_switching_between_two_shops_of_ones_own():
    browser, _, first = owner("First Shop")
    second = send(browser, "POST", "/api/shops", {"name": "Second Shop"}).json()
    assert second["shop"]["name"] == "Second Shop"
    assert sorted(shop["name"] for shop in second["shops"]) == ["First Shop", "Second Shop"]
    back = send(browser, "POST", "/api/session/shop", {"shop_id": first["shop"]["id"]})
    assert back.status_code == 200 and back.json()["shop"]["name"] == "First Shop"
    assert browser.get("/api/session").json()["shop"]["id"] == first["shop"]["id"]


def test_making_a_shop_needs_a_session_a_name_and_the_csrf_token():
    browser = client()
    signed_in(browser)
    assert browser.post("/api/shops", json={"name": "No token"}).status_code == 403
    assert browser.post("/api/shops", json={"name": "   "}, headers=csrf(browser)).status_code == 422
    _, _, made = owner()
    token = uuid4().hex
    with migrator() as conn:
        conn.execute("INSERT INTO shop_credentials (token_hash, shop_id, actor_id) VALUES (%s, %s, %s)",
                     (sha256(token.encode()).hexdigest(), made["shop"]["id"], uuid4()))
    api = client()
    reply = api.post("/api/shops", json={"name": "From a token"}, headers={"Authorization": f"Bearer {token}"})
    assert reply.status_code == 403 and reply.json()["detail"] == "Sign in on the Enterlogue page to make a shop."
    assert api.get("/api/catalog", headers={"Authorization": f"Bearer {token}"}).status_code == 200


def test_the_writer_cannot_insert_a_shop_directly():
    import os

    import psycopg

    with psycopg.connect(os.environ["QWIKLOG_WRITER_DSN"]) as conn:
        with pytest.raises(psycopg.errors.InsufficientPrivilege):
            conn.execute("INSERT INTO public.shops (name) VALUES ('Direct')")
