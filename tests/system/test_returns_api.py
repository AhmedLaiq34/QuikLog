"""Sales and supplier returns over HTTP: draft, edit, approve, replay, and what the receipt shows."""
from uuid import uuid4

import pytest

from qwiklog.ledger import confirm, create_draft
from qwiklog.platform.db import session

pytestmark = pytest.mark.anyio


def post_invoice(client, kind, lines, paid, party=None):
    """Post a sale or purchase straight through the ledger: drafting from words needs a model."""
    token = client.headers["authorization"].removeprefix("Bearer ")
    payload = {"kind": kind, "lines": lines, "paid_paisa": paid, "party_id": party, "discount_paisa": 0, "issues": []}
    with session(token) as (conn, shop, actor):
        draft = create_draft(conn, shop, actor, "Owner entry", payload)
        assert draft["issues"] == []
        return confirm(conn, shop, actor, draft["id"], draft["version"], uuid4().hex)["event_id"]


async def approve(client, preview, key=None):
    return await client.post(f"/api/drafts/{preview['id']}/confirm",
                             json={"version": preview["version"], "key": key or uuid4().hex})


async def test_a_sales_return_over_http_with_credit_then_refund_and_replay(client):
    catalog = (await client.get("/api/catalog")).json()
    milk = catalog["products"][0]["id"]
    parties = {p["name"]: p["id"] for p in catalog["parties"]}
    post_invoice(client, "purchase", [{"product_id": milk, "quantity": "10", "unit_price_paisa": 10000}], 100000)
    sale = post_invoice(client, "sale", [{"product_id": milk, "quantity": "4", "unit_price_paisa": 15000}], 20000,
                        parties["Aslam"])        # 60,000, of which 40,000 is owed

    # Two back: 30,000, all of it taken off the 40,000 owed.
    entry = {"kind": "sales_return", "original_event_id": sale,
             "lines": [{"original_line_no": 1, "quantity": "2", "condition": "resalable"}]}
    created = await client.post("/api/entries", json=entry)
    assert created.status_code == 201, created.text
    first = created.json()
    assert first["kind"] == "sales_return" and first["issues"] == [] and first["total_paisa"] == 30000
    assert (first["effects"]["credit_paisa"], first["effects"]["refund_paisa"]) == (30000, 0)
    assert first["effects"]["tenders"] == [] and first["effects"]["party"] == {
        "id": parties["Aslam"], "name": "Aslam", "before": 40000, "change": -30000, "after": 10000}
    assert [(s["before"], s["change"], s["after"]) for s in first["effects"]["stock"]] == [("6", "2", "8")]
    key = uuid4().hex
    receipt = await approve(client, first, key)
    assert receipt.status_code == 200, receipt.text
    assert (await approve(client, first, key)).json() == receipt.json()          # replay
    summary = (await client.get("/api/summary")).json()
    assert (summary["receivable_paisa"], summary["net_sales_paisa"], summary["cash_paisa"]) == (10000, 30000, 20000)

    # Two more: 30,000, of which 10,000 is still owed and 20,000 is refunded in cash.
    entry["payments"] = [{"tender": "cash", "amount_paisa": 20000}]
    second = (await client.post("/api/entries", json={**entry, "payments": [{"tender": "cash", "amount_paisa": 1}]})).json()
    assert second["issues"] == ["The payments must add up to the amount paid."]
    assert (await approve(client, second)).status_code == 422
    edited = await client.put(f"/api/entries/{second['id']}", json={"version": 1, "entry": entry})
    assert edited.status_code == 200 and edited.json()["issues"] == []
    assert (edited.json()["effects"]["credit_paisa"], edited.json()["effects"]["refund_paisa"]) == (10000, 20000)
    assert edited.json()["effects"]["tenders"] == [{"tender": "cash", "before": 20000, "change": -20000, "after": 0}]
    assert (await approve(client, second)).status_code == 409                     # the old version is stale
    taken = await approve(client, edited.json())
    assert taken.status_code == 200, taken.text
    detail = (await client.get("/api/events/" + taken.json()["event_id"])).json()
    assert detail["kind"] == "sales_return" and detail["original_event_id"] == sale
    assert detail["payments"] == [{"tender": "cash", "amount_paisa": 20000}]
    assert [(row["account"], row["delta_paisa"]) for row in detail["journal"] if row["account"] != "inventory"] == [
        ("sales_returns", 30000), ("receivable", -10000), ("cash", -20000), ("cogs", -20000)]
    original = (await client.get("/api/events/" + sale)).json()
    assert original["returnable"] == [{"line_no": 1, "name": "Full Cream Milk 1 L", "unit": "bottle",
                                       "quantity": "4", "remaining": "0"}]
    summary = (await client.get("/api/summary")).json()
    assert (summary["receivable_paisa"], summary["net_sales_paisa"], summary["cash_paisa"]) == (0, 0, 0)

    # Nothing is left to return.
    again = (await client.post("/api/entries", json={**entry, "payments": []})).json()
    assert again["total_paisa"] is None and len(again["issues"]) == 1
    assert (await approve(client, again)).status_code == 422


async def test_a_supplier_return_over_http(client):
    catalog = (await client.get("/api/catalog")).json()
    milk = catalog["products"][0]["id"]
    parties = {p["name"]: p["id"] for p in catalog["parties"]}
    bill = post_invoice(client, "purchase", [{"product_id": milk, "quantity": "5", "unit_price_paisa": 12000}], 0,
                        parties["Noor"])
    entry = {"kind": "purchase_return", "original_event_id": bill,
             "lines": [{"original_line_no": 1, "quantity": "1", "credit_paisa": 12000}]}
    created = await client.post("/api/entries", json=entry)
    assert created.status_code == 201, created.text
    shown = created.json()
    assert shown["issues"] == [] and shown["total_paisa"] == 12000
    assert shown["effects"]["party"] == {"id": parties["Noor"], "name": "Noor", "before": 60000, "change": -12000,
                                        "after": 48000}
    assert (shown["effects"]["credit_paisa"], shown["effects"]["refund_paisa"]) == (12000, 0)
    key = uuid4().hex
    receipt = await approve(client, shown, key)
    assert receipt.status_code == 200, receipt.text
    assert (await approve(client, shown, key)).json() == receipt.json()
    summary = (await client.get("/api/summary")).json()
    assert (summary["payable_paisa"], summary["inventory_paisa"]) == (48000, 48000)
    # More than was received is an issue, and credit above the line's cost is too.
    too_many = (await client.post("/api/entries", json={**entry, "lines": [
        {"original_line_no": 1, "quantity": "5", "credit_paisa": 1000}]})).json()
    assert too_many["total_paisa"] is None and "4" in too_many["issues"][0]
    too_dear = (await client.post("/api/entries", json={**entry, "lines": [
        {"original_line_no": 1, "quantity": "1", "credit_paisa": 48001}]})).json()
    assert "48000" in too_dear["issues"][0]
    # A body that names a field the model does not know, or the wrong kind of original, is not accepted.
    assert (await client.post("/api/entries", json={**entry, "shop_id": str(uuid4())})).status_code == 422
    assert (await client.post("/api/entries", json={**entry, "original_event_id": str(uuid4())})).status_code == 404
