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
    assert [call["messages"][-1]["content"] for call in recorded] == [PACHPAN, "1: pachpan mein"]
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


@pytest.mark.parametrize("spoken", [{"words": "pachpan"}, {"words": "", "paisa": 5500},
                                    {"words": "pachpan", "paisa": 0}, {"words": "pachpan", "paisa": "55"}])
async def test_a_malformed_spoken_amount_is_refused(client, recorded, spoken):
    draft = (await client.post("/api/drafts", json={"text": PACHPAN})).json()
    payload = {**draft["payload"], "spoken_paid": spoken}
    response = await client.put(f"/api/drafts/{draft['id']}", json={"version": draft["version"], "payload": payload})
    assert response.status_code == 422 and "said in words" in response.json()["detail"]
