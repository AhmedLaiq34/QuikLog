"""A price said in words reaches the card as a suggestion, and posts only once the owner sets it."""
import os
from uuid import uuid4

import psycopg
import pytest

pytestmark = pytest.mark.anyio
PACHPAN = "Aslam ko ek doodh pachpan mein becha"


async def stock_milk(client):
    """Post a purchase so there is milk to sell."""
    supplier = next(p for p in (await client.get("/api/catalog")).json()["parties"] if p["role"] == "supplier")
    draft = (await client.post("/api/drafts", json={"text": PACHPAN})).json()
    line = {"product_id": draft["payload"]["lines"][0]["product_id"], "quantity": "5", "unit_price_paisa": 4000}
    payload = {"kind": "purchase", "party_id": supplier["id"], "paid_paisa": 0, "discount_paisa": 0, "issues": [],
               "lines": [line]}
    url = f"/api/drafts/{draft['id']}"
    revised = (await client.put(url, json={"version": draft["version"], "payload": payload})).json()
    posted = await client.post(url + "/confirm", json={"key": uuid4().hex, "version": revised["version"]})
    assert posted.is_success, posted.text


async def test_pachpan_is_offered_as_55_and_posts_only_after_the_owner_sets_it(client, recorded):
    await stock_milk(client)
    recorded.clear()
    response = await client.post("/api/drafts", json={"text": PACHPAN})
    assert response.status_code == 201, response.text
    draft = response.json()
    line, = draft["payload"]["lines"]
    # The entry reading said 50 (as measured live). Neither 50 nor the catalogue price reaches the card.
    assert line["unit_price_paisa"] is None and "price_source" not in line
    assert line["spoken_price"] == {"words": "pachpan mein", "paisa": 5500}
    read, numbers, review = [call["messages"][-1]["content"] for call in recorded]
    assert (read, numbers) == (PACHPAN, "1: ek\n2: pachpan mein") and PACHPAN in review
    url = f"/api/drafts/{draft['id']}"
    assert (await client.post(url + "/confirm", json={"key": uuid4().hex, "version": draft["version"]})).is_client_error

    payload = {**draft["payload"], "issues": [], "paid_paisa": 0,
               "lines": [{**line, "unit_price_paisa": line["spoken_price"]["paisa"]}]}  # the owner taps "Use"
    revised = (await client.put(url, json={"version": draft["version"], "payload": payload})).json()
    assert revised["issues"] == [] and revised["total_paisa"] == 5500
    assert revised["payload"]["lines"][0]["spoken_price"]["paisa"] == 5500
    posted = await client.post(url + "/confirm", json={"key": uuid4().hex, "version": revised["version"]})
    assert posted.is_success, posted.text


async def test_the_audit_row_keeps_the_entry_reading_not_the_number_readers(client, recorded):
    draft = (await client.post("/api/drafts", json={"text": PACHPAN})).json()
    with psycopg.connect(os.environ["QWIKLOG_MIGRATOR_DSN"]) as conn:
        raw, parsed = conn.execute("SELECT raw_output, parsed FROM interpretations WHERE draft_id = %s",
                                   (draft["id"],)).fetchone()
    assert '"kind"' in raw and "amounts" not in raw
    assert parsed["lines"][0]["spoken_price"] == {"words": "pachpan mein", "paisa": 5500}


@pytest.mark.parametrize("spoken", [
    {"words": "pachpan"}, {"words": "", "paisa": 5500}, {"words": "pachpan", "paisa": 0},
    {"words": "pachpan", "paisa": "55"}, {"words": "pachpan", "paisa": 5500, "other_paisa": None},
    {"words": "pachpan", "paisa": 5500, "reason": "x" * 301}, {"words": "pachpan", "paisa": 5500, "other": 1}])
async def test_a_malformed_spoken_amount_is_refused(client, recorded, spoken):
    draft = (await client.post("/api/drafts", json={"text": PACHPAN})).json()
    payload = {**draft["payload"], "spoken_paid": spoken}
    response = await client.put(f"/api/drafts/{draft['id']}", json={"version": draft["version"], "payload": payload})
    assert response.status_code == 422 and "said in words" in response.json()["detail"]


RECORD = "00000000-0000-4000-8000-000000000001"
SHOWN = {"party_choices": [RECORD] * 8}
SHOWN_LINE = {"choices": [RECORD], "role_note": "500 may be the total for this line",
              "spoken_quantity": {"words": "do", "value": "2", "other": "0.5", "reason": "heard half"},
              "spoken_price": {"words": "sau", "paisa": None, "other_paisa": 10000, "reason": "heard sau"}}


async def revise(client, change, line_change):
    draft = (await client.post("/api/drafts", json={"text": PACHPAN})).json()
    line = {**draft["payload"]["lines"][0], **line_change}
    payload = {**draft["payload"], **change, "lines": [line]}
    return draft, await client.put(f"/api/drafts/{draft['id']}", json={"version": draft["version"], "payload": payload})


@pytest.mark.parametrize("line_change", [SHOWN_LINE, {"spoken_quantity": {"words": "do", "value": None}}])
async def test_what_the_card_only_shows_is_accepted_and_kept(client, recorded, line_change):
    draft, response = await revise(client, SHOWN, line_change)
    assert response.status_code == 200, response.text
    payload = response.json()["payload"]
    assert payload["party_choices"] == SHOWN["party_choices"]
    assert payload["lines"][0] == {**draft["payload"]["lines"][0], **line_change}
    # Shown, never posted: the owner has still chosen no price.
    assert any("unit price" in issue for issue in response.json()["issues"])


@pytest.mark.parametrize(("change", "line_change"), [
    ({"party_choices": [RECORD] * 9}, {}),
    ({"party_choices": ["not-an-id"]}, {}),
    ({"party_choices": RECORD}, {}),
    ({}, {"choices": [1]}),
    ({}, {"role_note": "x" * 301}),
    ({}, {"role_note": ""}),
    ({}, {"spoken_quantity": {"words": "do"}}),
    ({}, {"spoken_quantity": {"words": "do", "value": 2}}),
    ({}, {"spoken_quantity": {"words": "do", "value": "0"}}),
    ({}, {"spoken_quantity": {"words": "do", "value": "2", "other": None}}),
    ({}, {"spoken_quantity": {"words": "do", "value": "2", "paisa": 1}}),
])
async def test_a_malformed_shown_field_is_refused(client, recorded, change, line_change):
    _, response = await revise(client, change, line_change)
    assert response.status_code == 422, response.text
