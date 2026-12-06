"""Follow both sides of a credit transaction through the owner-facing API."""
from uuid import uuid4

import pytest

from tests.ask.scripted import aslam_balance, script

pytestmark = pytest.mark.anyio


async def post_document(client, text):
    response = await client.post("/api/drafts", json={"text": text})
    response.raise_for_status()
    draft = response.json()
    # The one standing warning asks the owner to check the model's reading.
    assert len(draft["issues"]) == 1 and "original words" in draft["issues"][0], draft["issues"]
    response = await client.put(f"/api/drafts/{draft['id']}",
                                json={"version": draft["version"], "payload": {**draft["payload"], "issues": []}})
    response.raise_for_status()
    draft = response.json()
    response = await client.post(
        f"/api/drafts/{draft['id']}/confirm",
        json={"version": draft["version"], "key": uuid4().hex},
    )
    response.raise_for_status()
    return response.json()["event_id"]


async def test_payment_workflow(client, recorded, monkeypatch):
    catalog = (await client.get("/api/catalog")).json()
    parties = {party["name"]: party["id"] for party in catalog["parties"]}
    purchase = await post_document(client, "Bought 10 bottles of milk from Noor at PKR 100 each on credit")
    sale = await post_document(client, "Sold 2 bottles of milk to Aslam at PKR 150 each on credit")

    for name, document, kind, due, paid in (
        ("Aslam", sale, "customer_receipt", 30000, 10000),
        ("Noor", purchase, "supplier_payment", 100000, 40000),
    ):
        party_id = parties[name]
        url = f"/api/parties/{party_id}/statement"
        statement = (await client.get(url)).json()
        assert statement["balance_paisa"] == due
        assert statement["entries"][0]["outstanding_paisa"] == due

        request = {"party_id": party_id, "amount_paisa": paid, "invoice_id": document}
        created = await client.post("/api/settlements", json=request)
        assert created.status_code == 201, created.text
        preview = created.json()
        assert preview["kind"] == kind and not preview["issues"]
        assert preview["balance_after_paisa"] == due - paid
        assert preview["allocations"] == [{
            "invoice_id": document,
            "business_date": statement["entries"][0]["business_date"],
            "amount_paisa": paid,
        }]
        assert (await client.get(url)).json() == statement

        edit = await client.put(
            f"/api/settlements/{preview['id']}", json={**request, "version": preview["version"]}
        )
        edit.raise_for_status()
        confirm_url = f"/api/drafts/{preview['id']}/confirm"
        key = uuid4().hex
        assert (await client.post(confirm_url, json={"key": key, "version": preview["version"]})).status_code == 409
        approved = {"key": key, "version": edit.json()["version"]}
        response = await client.post(confirm_url, json=approved)
        response.raise_for_status()
        receipt = response.json()
        assert (await client.post(confirm_url, json=approved)).json() == receipt
        detail = (await client.get(f"/api/events/{receipt['event_id']}")).json()
        assert detail["allocations"] == preview["allocations"]
        assert detail["lines"] == [] and detail["paid_paisa"] == paid
        statement = (await client.get(url)).json()
        assert statement["balance_paisa"] == due - paid
        assert [entry["delta_paisa"] for entry in statement["entries"]] == [due, -paid]
        assert [entry["outstanding_paisa"] for entry in statement["entries"]] == [due - paid, None]
        if kind == "customer_receipt":
            script(monkeypatch, aslam_balance())
            answer = (await client.post("/api/ask", json={"question": "aaj Aslam ka kitna udhaar baqi hai?"})).json()
            assert answer["status"] == "answered" and answer["figures"][0]["raw"] == 20000

    totals = (await client.get("/api/summary")).json()
    assert totals["receivable_paisa"] == 20000
    assert totals["payable_paisa"] == 60000
    assert totals["cash_paisa"] == 70000
    assert totals["inventory_paisa"] == 80000 and totals["stock"][0]["quantity"] == "8"
    assert totals["net_sales_paisa"] == 30000 and totals["cogs_paisa"] == 20000


@pytest.mark.parametrize("amount", [0, -4, True, "100", 10.75])
async def test_payments_require_positive_integer_paisa(client, amount):
    response = await client.post("/api/settlements", json={"party_id": str(uuid4()), "amount_paisa": amount})
    assert response.status_code == 422
