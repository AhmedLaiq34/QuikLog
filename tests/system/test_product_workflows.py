"""Public workflow contracts with real shop books and a simulated model boundary."""
import hashlib
import os
from uuid import uuid4

import psycopg
import pytest

from tests.groq_stub import stub_groq

pytestmark = pytest.mark.anyio

PURCHASE = "Noor se 10 bottles khareedi 100 rupay each ki."
BALANCE = "Aslam se abhi kitne paise lene hain?"


def schemas(calls):
    return [body["response_format"]["json_schema"]["name"] for body in calls]


def purchase_interpretation():
    return {
        "kind": {"value": "purchase", "source": "khareedi"},
        "lines": [{
            "product": None, "terms": [], "unit": "bottles",
            "quantity": {"value": "10", "source": "10", "written": "digits"},
            "unit_price_paisa": {"value": 10000, "source": "100 rupay each", "written": "digits"},
        }],
        "party": "Noor", "party_terms": ["Noor"], "paid_paisa": None, "discount_paisa": None, "issues": [],
    }


async def confirm(client, draft):
    url = f"/api/drafts/{draft['id']}/confirm"
    approval = {"version": draft["version"], "key": uuid4().hex}
    response = await client.post(url, json=approval)
    response.raise_for_status()
    receipt = response.json()
    assert (await client.post(url, json=approval)).json() == receipt
    return receipt["event_id"]


async def test_noor_draft_preserves_facts_until_product_and_tender_are_supplied(client, monkeypatch):
    calls = stub_groq(monkeypatch, purchase_interpretation(), expected_text=PURCHASE)

    catalog = (await client.get("/api/catalog")).json()
    supplier = next(p for p in catalog["parties"] if p["name"] == "Noor")
    before = (await client.get("/api/summary")).json()
    response = await client.post("/api/drafts", json={"text": PURCHASE})
    assert response.status_code == 201, response.text
    draft = response.json()
    assert draft["issues"] and draft["due_paisa"] is None
    payload = draft["payload"]
    assert (payload["kind"], payload["party_id"], payload["paid_paisa"]) == ("purchase", supplier["id"], None)
    line, = payload["lines"]
    assert line["product_id"] is None
    assert (line["quantity"], line["unit_price_paisa"], line["quoted_unit"]) == ("10", 10000, "bottle")
    path = f"/api/drafts/{draft['id']}"
    assert (await client.post(path + "/confirm", json={"key": "unfinished", "version": draft["version"]})).is_client_error
    assert (await client.get("/api/summary")).json() == before

    added = await client.post("/api/products", json={
        "name": "Rose water 250 ml", "unit": "bottle", "sale_price_paisa": 16000,
    })
    added.raise_for_status()
    updated = await client.put(path, json={
        "version": draft["version"], "payload": {
            **payload, "lines": [{**line, "product_id": added.json()["id"]}], "paid_paisa": 100000, "issues": [],
        },
    })
    updated.raise_for_status()
    reviewed = updated.json()
    assert reviewed["id"] == draft["id"] and reviewed["version"] > draft["version"]
    assert reviewed["issues"] == [] and reviewed["total_paisa"] == 100000 and reviewed["due_paisa"] == 0
    posted = await confirm(client, reviewed)
    receipt = (await client.get("/api/events/" + posted)).json()
    assert receipt["text"] == PURCHASE and receipt["lines"][0]["name"] == "Rose water 250 ml"
    assert schemas(calls) == ["entry", "review"]


async def test_aslam_clarification_uses_posted_receipts(client, monkeypatch, recorded):
    catalog = (await client.get("/api/catalog")).json()
    aslam = next(p for p in catalog["parties"] if p["name"] == "Aslam")

    async def merchandise(text):
        response = await client.post("/api/drafts", json={"text": text})
        response.raise_for_status()
        draft = response.json()
        response = await client.put(f"/api/drafts/{draft['id']}",  # the owner has checked the reading
                                    json={"version": draft["version"], "payload": {**draft["payload"], "issues": []}})
        response.raise_for_status()
        return await confirm(client, response.json())

    await merchandise("Bought 10 bottles of milk from Noor at PKR 100 each on credit")
    sale = await merchandise("Sold 2 bottles of milk to Aslam at PKR 150 each on credit")
    payment = await client.post("/api/settlements", json={"party_id": aslam["id"], "amount_paisa": 10000})
    payment.raise_for_status()
    receipt = await confirm(client, payment.json())

    # Another customer now uses the same name. The system must ask which account.
    other = await client.post("/api/parties", json={"name": "Aslam Ali", "role": "customer", "aliases": ["Aslam"]})
    other.raise_for_status()
    before = (await client.get("/api/summary")).json()
    calls = stub_groq(monkeypatch, {
        "operation": "receivable", "entity": "Aslam", "period": "abhi", "unit": None, "whole_shop": False,
    }, expected_text=BALANCE)

    ambiguity = await client.post("/api/ask", json={"question": BALANCE})
    ambiguity.raise_for_status()
    offered = ambiguity.json()
    assert offered["status"] == "clarify" and offered["value"] is None and offered["evidence"] == []
    assert {p["id"] for p in offered["choices"]} == {aslam["id"], other.json()["id"]}
    request = {"question": BALANCE, "selection": aslam["id"], "continuation": offered["continuation"]}
    assert (await client.post("/api/ask", json={"question": BALANCE, "selection": aslam["id"]})).status_code == 422
    assert (await client.post("/api/ask", json={**request, "selection": str(uuid4())})).status_code == 409
    assert (await client.post("/api/ask", json={**request, "question": "How much stock?"})).status_code == 409
    # A separate credential for this shop cannot resume another actor's turn.
    token = uuid4().hex
    with psycopg.connect(os.environ["QWIKLOG_MIGRATOR_DSN"]) as conn:
        conn.execute(
            "INSERT INTO shop_credentials (shop_id, actor_id, token_hash) "
            "SELECT shop_id, %s, %s FROM parties WHERE id=%s",
            (uuid4(), hashlib.sha256(token.encode()).hexdigest(), aslam["id"]),
        )
    denied = await client.post("/api/ask", json=request, headers={"Authorization": f"Bearer {token}"})
    assert denied.status_code == 409
    response = await client.post("/api/ask", json=request)
    response.raise_for_status()
    answer = response.json()
    assert (answer["status"], answer["value"], answer["unit"]) == ("answered", 20000, "paisa")
    assert set(answer["evidence"]) == {sale, receipt}
    assert answer["entity_id"] == aslam["id"]
    assert (await client.get("/api/summary")).json() == before
    assert schemas(calls) == ["question"]


async def test_free_text_clarification_resumes_original_question_and_expires(client, monkeypatch):
    from qwiklog import continuation

    sales = {"entity": "Milk", "period": "last week", "unit": None, "whole_shop": False}
    stub_groq(monkeypatch, lambda words: {**sales, "operation": "net_sales" if words.startswith("{")
                                          else "clarify_measure"})  # the follow-up is sent as JSON
    question = {"question": "Milk sales last week?"}
    first = await client.post("/api/ask", json=question)
    first.raise_for_status()
    offered = first.json()
    assert offered["status"] == "clarify" and offered["followup_prompt"]
    request = {**question, "reply": "rupees", "continuation": offered["continuation"]}
    answered = await client.post("/api/ask", json=request)
    answered.raise_for_status()
    assert (answered.json()["value"], answered.json()["unit"]) == (0, "paisa")
    future = continuation.time.time() + 901
    monkeypatch.setattr(continuation.time, "time", lambda: future)
    assert (await client.post("/api/ask", json=request)).status_code == 409


async def test_shared_quota_blocks_both_workflows_without_posting(client, monkeypatch):
    calls = stub_groq(monkeypatch, {}, status=429, expected_text=BALANCE)
    before = (await client.get("/api/summary")).json()
    question = await client.post("/api/ask", json={"question": BALANCE})
    assert question.status_code == 429 and int(question.headers["Retry-After"]) >= 1
    capture = await client.post("/api/drafts", json={"text": PURCHASE})
    assert capture.status_code == 429 and int(capture.headers["Retry-After"]) >= 1
    assert schemas(calls) == ["question"]
    assert (await client.get("/api/summary")).json() == before
