"""The entry routes over HTTP: the contract for every kind, with a stand-in handler for the unbuilt ones."""
from types import SimpleNamespace
from uuid import uuid4

import pytest

from qwiklog.ledger import posting
from qwiklog.ledger.balances import available
from qwiklog.ledger.posting.base import Posting

pytestmark = pytest.mark.anyio


def spend(conn, shop_id, body):
    amount = body["amount_paisa"]
    issues = [] if amount <= available(conn, shop_id)["cash"] else ["The expense exceeds the cash available."]
    return issues, Posting(kind="expense", total=amount, paid=amount, journal=(
        ("operating_expense", amount, None, body["category"]), ("cash", -amount, None, None)))


def bodies():
    original, product = str(uuid4()), str(uuid4())
    return {
        "opening": {"kind": "opening", "stock": [{"product_id": product, "quantity": "2"}],
                    "tenders": [{"tender": "bank", "amount_paisa": 500}]},
        "expense": {"kind": "expense", "category": "rent", "amount_paisa": 500,
                    "payments": [{"tender": "cash", "amount_paisa": 500}], "note": "June"},
        "sales_return": {"kind": "sales_return", "original_event_id": original,
                         "lines": [{"original_line_no": 1, "quantity": "1", "condition": "damaged"}]},
        "purchase_return": {"kind": "purchase_return", "original_event_id": original,
                            "lines": [{"original_line_no": 1, "quantity": "1", "credit_paisa": 100}]},
        "stock_count": {"kind": "stock_count", "reason": "Shelf count",
                        "lines": [{"product_id": product, "counted_quantity": "3", "value_paisa": 900}]},
    }


@pytest.mark.parametrize("kind", ["opening", "expense", "sales_return", "purchase_return", "stock_count"])
async def test_every_kind_without_a_handler_answers_422(client, kind):
    response = await client.post("/api/entries", json=bodies()[kind])
    assert response.status_code == 422 and response.json() == {"detail": "This kind of entry cannot be recorded yet."}
    edit = await client.put(f"/api/entries/{uuid4()}", json={"version": 1, "entry": bodies()[kind]})
    assert edit.status_code == 422


@pytest.mark.parametrize("body", [
    {"kind": "reversal"}, {"kind": "sale"}, {"kind": "expense", "category": "tea", "amount_paisa": 1},
    {"kind": "expense", "category": "rent", "amount_paisa": -1},
    {"kind": "expense", "category": "rent", "amount_paisa": 1, "payments": [{"tender": "cheque", "amount_paisa": 1}]},
    {"kind": "expense", "category": "rent", "amount_paisa": 1, "shop_id": str(uuid4())},
    {"kind": "expense", "category": "rent", "amount_paisa": 1.5},
    {"kind": "stock_count", "lines": []},
    {"kind": "sales_return", "original_event_id": "x", "lines": []},
])
async def test_malformed_entries_are_refused_by_the_models(client, body):
    response = await client.post("/api/entries", json=body)
    assert response.status_code == 422 and isinstance(response.json()["detail"], list)


async def test_create_edit_and_confirm_an_entry_over_http(client, monkeypatch):
    monkeypatch.setitem(posting.HANDLERS, "expense", SimpleNamespace(prepare=spend))
    body = bodies()["expense"]
    created = await client.post("/api/entries", json=body)
    assert created.status_code == 201, created.text
    preview = created.json()
    assert preview["kind"] == "expense" and preview["status"] == "draft" and preview["issues"] == []
    assert preview["total_paisa"] == 500 and preview["effects"]["tenders"] == [
        {"tender": "cash", "before": 100000, "change": -500, "after": 99500}]
    assert preview["effects"]["party"] is None and preview["effects"]["dependents"] == []
    edited = await client.put(f"/api/entries/{preview['id']}", json={
        "version": 1, "entry": {**body, "amount_paisa": 700}})
    assert edited.status_code == 200 and edited.json()["version"] == 2 and edited.json()["total_paisa"] == 700
    key = uuid4().hex
    confirm = f"/api/drafts/{preview['id']}/confirm"
    assert (await client.post(confirm, json={"version": 1, "key": key})).status_code == 409
    receipt = await client.post(confirm, json={"version": 2, "key": key})
    assert receipt.status_code == 200, receipt.text
    assert (await client.post(confirm, json={"version": 2, "key": key})).json() == receipt.json()
    assert (await client.get("/api/summary")).json()["cash_paisa"] == 99300
    detail = (await client.get("/api/events/" + receipt.json()["event_id"])).json()
    assert detail["kind"] == "expense" and detail["category"] == "rent"
    assert detail["payments"] == [{"tender": "cash", "amount_paisa": 700}]
    assert [row["account"] for row in detail["journal"]] == ["operating_expense", "cash"]


async def test_summary_and_statement_contract(client):
    summary = (await client.get("/api/summary")).json()
    assert (summary["cash_paisa"], summary["bank_paisa"], summary["wallet_paisa"]) == (100000, 0, 0)
    parties = {p["name"]: p["id"] for p in (await client.get("/api/catalog")).json()["parties"]}
    url = f"/api/parties/{parties['Aslam']}/statement"
    empty = (await client.get(url)).json()
    assert empty["entries"] == [] and empty["balance_paisa"] == 0 and empty["next"] is None
    assert (await client.get(url, params={"through": "2026-01-01", "limit": 5, "before": 3})).status_code == 200
    for bad in ({"limit": 0}, {"limit": 101}, {"before": -1}, {"through": "yesterday"}):
        assert (await client.get(url, params=bad)).status_code == 422, bad
