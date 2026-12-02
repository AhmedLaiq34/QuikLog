"""Opening balances and expenses over HTTP: draft, edit, approve, replay by key, and what the books then say."""
from uuid import uuid4

import pytest

pytestmark = pytest.mark.anyio


async def ids(client):
    catalog = (await client.get("/api/catalog")).json()
    return ({p["name"]: p["id"] for p in catalog["products"]}["Full Cream Milk 1 L"],
            {p["name"]: p["id"] for p in catalog["parties"]})


async def approve(client, preview, key=None):
    return await client.post(f"/api/drafts/{preview['id']}/confirm",
                             json={"version": preview["version"], "key": key or uuid4().hex})


async def test_opening_stock_tenders_and_a_debt_over_http(client):
    milk, parties = await ids(client)
    body = {"kind": "opening", "stock": [{"product_id": milk, "quantity": "12", "cost_paisa": 96000}],
            "tenders": [{"tender": "bank", "amount_paisa": 40000}]}
    created = await client.post("/api/entries", json=body)
    assert created.status_code == 201, created.text
    preview = created.json()
    assert (preview["kind"], preview["status"], preview["issues"], preview["total_paisa"]) == (
        "opening", "draft", [], 136000)
    assert preview["effects"]["stock"] == [{"product_id": milk, "name": "Full Cream Milk 1 L", "unit": "bottle",
                                            "before": "0", "change": "12", "after": "12", "average_value_paisa": None}]
    assert preview["effects"]["tenders"] == [{"tender": "bank", "before": 0, "change": 40000, "after": 40000}]

    edited = await client.put(f"/api/entries/{preview['id']}", json={
        "version": 1, "entry": {**body, "tenders": [{"tender": "bank", "amount_paisa": 45000}]}})
    assert edited.status_code == 200 and edited.json()["version"] == 2 and edited.json()["total_paisa"] == 141000
    key = uuid4().hex
    assert (await approve(client, preview, key)).status_code == 409           # the old version
    receipt = await approve(client, edited.json(), key)
    assert receipt.status_code == 200, receipt.text
    assert (await approve(client, edited.json(), key)).json() == receipt.json()   # replay by key
    summary = (await client.get("/api/summary")).json()
    assert (summary["cash_paisa"], summary["bank_paisa"], summary["inventory_paisa"]) == (100000, 45000, 96000)
    detail = (await client.get("/api/events/" + receipt.json()["event_id"])).json()
    assert detail["kind"] == "opening"
    assert [row["account"] for row in detail["journal"]] == ["inventory", "bank", "opening_equity"]

    debt = await client.post("/api/entries", json={"kind": "opening", "party_id": parties["Aslam"],
                                                   "amount_paisa": 25000})
    assert debt.json()["effects"]["party"] == {"id": parties["Aslam"], "name": "Aslam", "before": 0,
                                               "change": 25000, "after": 25000}
    assert (await approve(client, debt.json())).status_code == 200
    statement = (await client.get(f"/api/parties/{parties['Aslam']}/statement")).json()
    assert [(e["kind"], e["balance_paisa"], e["outstanding_paisa"]) for e in statement["entries"]] == [
        ("opening", 25000, 25000)]
    settled = await client.post("/api/settlements", json={"party_id": parties["Aslam"], "amount_paisa": 25000})
    assert (await approve(client, settled.json())).status_code == 200
    assert (await client.get(f"/api/parties/{parties['Aslam']}/statement")).json()["balance_paisa"] == 0


async def test_an_opening_with_issues_or_that_repeats_a_balance_cannot_be_approved(client):
    milk, _ = await ids(client)
    missing_cost = (await client.post("/api/entries", json={
        "kind": "opening", "stock": [{"product_id": milk, "quantity": "3"}]})).json()
    assert missing_cost["issues"] == ["Line 1: enter what this stock cost."]
    refused = await approve(client, missing_cost)
    assert refused.status_code == 422 and "enter what this stock cost" in refused.json()["detail"]
    cash_again = (await client.post("/api/entries", json={
        "kind": "opening", "tenders": [{"tender": "cash", "amount_paisa": 5}]})).json()
    assert cash_again["issues"] and "Post a correction" in cash_again["issues"][0]
    assert (await approve(client, cash_again)).status_code == 422
    assert (await client.get("/api/summary")).json()["cash_paisa"] == 100000


async def test_an_expense_over_http_split_across_tenders_with_replay(client):
    opening = await client.post("/api/entries", json={
        "kind": "opening", "tenders": [{"tender": "wallet", "amount_paisa": 20000}]})
    assert (await approve(client, opening.json())).status_code == 200
    body = {"kind": "expense", "category": "utilities", "amount_paisa": 30000, "note": "Electricity bill",
            "payments": [{"tender": "cash", "amount_paisa": 15000}, {"tender": "wallet", "amount_paisa": 15000}]}
    created = await client.post("/api/entries", json=body)
    assert created.status_code == 201, created.text
    preview = created.json()
    assert preview["issues"] == [] and preview["total_paisa"] == 30000
    assert preview["effects"]["tenders"] == [{"tender": "cash", "before": 100000, "change": -15000, "after": 85000},
                                             {"tender": "wallet", "before": 20000, "change": -15000, "after": 5000}]
    key = uuid4().hex
    receipt = await approve(client, preview, key)
    assert receipt.status_code == 200, receipt.text
    assert (await approve(client, preview, key)).json() == receipt.json()
    assert (await approve(client, preview)).status_code == 409                 # posted: a new key cannot post it again
    summary = (await client.get("/api/summary")).json()
    assert (summary["cash_paisa"], summary["wallet_paisa"]) == (85000, 5000)
    detail = (await client.get("/api/events/" + receipt.json()["event_id"])).json()
    assert detail["category"] == "utilities" and detail["payments"] == [
        {"tender": "cash", "amount_paisa": 15000}, {"tender": "wallet", "amount_paisa": 15000}]


async def test_an_expense_that_cannot_be_paid_or_lacks_a_note_cannot_be_approved(client):
    broke = (await client.post("/api/entries", json={
        "kind": "expense", "category": "rent", "amount_paisa": 5000,
        "payments": [{"tender": "bank", "amount_paisa": 5000}]})).json()
    assert broke["issues"] == ["The expense exceeds the bank available."]
    assert (await approve(client, broke)).status_code == 422
    other = (await client.post("/api/entries", json={
        "kind": "expense", "category": "other", "amount_paisa": 500,
        "payments": [{"tender": "cash", "amount_paisa": 500}]})).json()
    assert other["issues"] == ["Add a note saying what this expense was for."]
    assert (await approve(client, other)).status_code == 422
    unpaid = (await client.post("/api/entries", json={"kind": "expense", "category": "rent",
                                                     "amount_paisa": 500})).json()
    assert unpaid["issues"] == ["Choose how it was paid."]
    assert (await client.get("/api/summary")).json()["cash_paisa"] == 100000
