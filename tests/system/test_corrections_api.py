"""Corrections over HTTP: the correction route, the two-part confirmation, and the specification's own
correction test (refinement/bookkeeping.md, reconciliation fixture) from event 0 to the replayed commit."""
import hashlib
import os
from uuid import uuid4

import psycopg
import pytest
from httpx import ASGITransport, AsyncClient

from qwiklog.main import app
from qwiklog.platform.manage import create_shop
from test_returns_api import approve, post_invoice

pytestmark = pytest.mark.anyio


async def correct(client, event_id, reason="Entered wrongly", replace=False):
    return await client.post(f"/api/events/{event_id}/correction", json={"reason": reason, "replace": replace})


async def confirm(client, preview, replacement=None, key=None):
    body = {"version": preview["version"], "key": key or uuid4().hex}
    if replacement is not None:
        body["replacement"] = {"draft_id": replacement["id"], "version": replacement["version"]}
    return await client.post(f"/api/drafts/{preview['id']}/confirm", json=body)


async def entry(client, body):
    created = await client.post("/api/entries", json=body)
    assert created.status_code == 201, created.text
    assert created.json()["issues"] == [], created.json()["issues"]
    receipt = await approve(client, created.json())
    assert receipt.status_code == 200, receipt.text
    return receipt.json()["event_id"]


@pytest.fixture
async def fixture_shop(disposable_database):
    """A shop with no opening entry, so that the specification's PKR 2,000 can be opened through the API."""
    with psycopg.connect(os.environ["QWIKLOG_MIGRATOR_DSN"]) as conn:
        _, token = create_shop(conn, "Reconciliation fixture")
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test",
                           headers={"Authorization": f"Bearer {token}"}) as client:
        yield client


async def test_the_specifications_correction_test_from_event_0_to_the_replayed_commit(fixture_shop):
    client = fixture_shop
    sugar = (await client.post("/api/products", json={"name": "Sugar", "unit": "packet", "sale_price_paisa": 16000,
                                                      "aliases": []})).json()["id"]
    aslam = (await client.post("/api/parties", json={"name": "Aslam", "role": "customer", "aliases": []})).json()["id"]
    noor = (await client.post("/api/parties", json={"name": "Noor", "role": "supplier", "aliases": []})).json()["id"]

    await entry(client, {"kind": "opening", "tenders": [{"tender": "cash", "amount_paisa": 200000}]})        # 0
    post_invoice(client, "purchase", [{"product_id": sugar, "quantity": "10", "unit_price_paisa": 10000}], 100000)  # 1
    post_invoice(client, "purchase", [{"product_id": sugar, "quantity": "10", "unit_price_paisa": 12000}], 0, noor)  # 2
    sale = post_invoice(client, "sale", [{"product_id": sugar, "quantity": "6", "unit_price_paisa": 15000}], 30000,
                        aslam)                                                                                 # 3
    await entry(client, {"kind": "sales_return", "original_event_id": sale,
                         "lines": [{"original_line_no": 1, "quantity": "2", "condition": "resalable"}]})       # 4
    for party, amount, tender in ((aslam, 25000, "cash"), (noor, 50000, "cash")):                              # 5, 6
        created = await client.post("/api/settlements", json={"party_id": party, "amount_paisa": amount,
                                                              "tender": tender})
        assert created.status_code == 201 and created.json()["issues"] == []
        assert (await approve(client, created.json())).status_code == 200
    await entry(client, {"kind": "stock_count", "reason": "Shelf count",
                         "lines": [{"product_id": sugar, "counted_quantity": "15"}]})                          # 7
    cleaning = await entry(client, {"kind": "expense", "category": "cleaning", "amount_paisa": 4000,
                                    "payments": [{"tender": "cash", "amount_paisa": 4000}]})                   # 8

    async def books():
        summary = (await client.get("/api/summary")).json()
        profit = (await client.get("/api/reports/profit")).json()["lines"]["operating_profit"]["paisa"]
        trial = (await client.get("/api/reports/trial-balance")).json()["total_paisa"]
        stock = (await client.get("/api/reports/stock")).json()
        return summary, profit, trial, stock

    summary, profit, trial, stock = await books()
    assert (summary["cash_paisa"], summary["receivable_paisa"], summary["payable_paisa"]) == (101000, 5000, 70000)
    assert (stock["total_paisa"], stock["products"][0]["quantity"]) == (165000, "15")
    assert profit == 1000 and trial == 0                       # operating profit 10, as in the specification

    # The owner finds that the cleaning cost 30, not 40. Preview a linked reversal and a replacement.
    made = await correct(client, cleaning, "Cleaning cost 30, not 40", replace=True)
    assert made.status_code == 201, made.text
    shown = made.json()
    reversal, replacement = shown["reversal"], shown["replacement"]
    assert reversal["kind"] == "reversal" and reversal["issues"] == [] and reversal["total_paisa"] == 4000
    assert reversal["effects"]["tenders"] == [{"tender": "cash", "before": 101000, "change": 4000, "after": 105000}]
    assert reversal["effects"]["dependents"] == []
    assert replacement["kind"] == "expense" and replacement["input"]["amount_paisa"] == 4000
    assert (await books())[0]["cash_paisa"] == 101000          # a preview posts nothing

    edited = await client.put(f"/api/entries/{replacement['id']}", json={"version": 1, "entry": {
        **replacement["input"], "amount_paisa": 3000, "payments": [{"tender": "cash", "amount_paisa": 3000}]}})
    assert edited.status_code == 200 and edited.json()["issues"] == []
    assert edited.json()["effects"]["tenders"] == [{"tender": "cash", "before": 105000, "change": -3000, "after": 102000}]

    alone = await confirm(client, edited.json())               # the replacement cannot be confirmed on its own
    assert alone.status_code == 409
    key = uuid4().hex
    committed = await confirm(client, reversal, edited.json(), key)
    assert committed.status_code == 200, committed.text
    receipt = committed.json()
    assert receipt["total_paisa"] == 4000 and receipt["replacement"]["total_paisa"] == 3000

    summary, profit, trial, stock = await books()
    assert summary["cash_paisa"] == 102000 and profit == 2000 and trial == 0      # cash 1,020, operating profit 20
    assert (summary["inventory_paisa"] + summary["cash_paisa"] + summary["receivable_paisa"]
            - summary["payable_paisa"]) == 202000                                  # stock + cash + receivables - payables
    listed = (await client.get("/api/events", params={"limit": 4})).json()["events"]
    assert [row["kind"] for row in listed] == ["expense", "reversal", "expense", "stock_count"]   # both stay visible
    assert [row["event_id"] for row in listed[:3]] == [receipt["replacement"]["event_id"], receipt["event_id"], cleaning]
    original = (await client.get("/api/events/" + cleaning)).json()
    assert (original["reversed_by"], original["replaced_by"]) == (receipt["event_id"], receipt["replacement"]["event_id"])
    replaced = (await client.get("/api/events/" + receipt["replacement"]["event_id"])).json()
    assert replaced["replaces_event_id"] == cleaning and replaced["payments"] == [{"tender": "cash", "amount_paisa": 3000}]

    again = await confirm(client, reversal, edited.json(), key)                    # replaying the confirmation
    assert again.status_code == 200 and again.json() == receipt
    assert (await books())[0]["cash_paisa"] == 102000 and (await books())[1] == 2000


async def test_the_correction_route_and_what_it_refuses(client):
    catalog = (await client.get("/api/catalog")).json()
    milk = catalog["products"][0]["id"]
    aslam = next(p["id"] for p in catalog["parties"] if p["name"] == "Aslam")
    post_invoice(client, "purchase", [{"product_id": milk, "quantity": "10", "unit_price_paisa": 10000}], 100000)
    sale = post_invoice(client, "sale", [{"product_id": milk, "quantity": "4", "unit_price_paisa": 15000}], 20000, aslam)

    for body in ({"reason": "x"}, {"replace": True}, {"reason": "", "replace": False},
                 {"reason": "x", "replace": "yes"}, {"reason": "x", "replace": False, "extra": 1},
                 {"reason": "x" * 501, "replace": False}):
        assert (await client.post(f"/api/events/{sale}/correction", json=body)).status_code == 422, body
    assert (await correct(client, str(uuid4()))).status_code == 404
    assert (await client.post("/api/events/nope/correction", json={"reason": "x", "replace": False})).status_code == 422

    plain = await correct(client, sale)
    assert plain.status_code == 201 and plain.json()["replacement"] is None
    assert set(plain.json()["reversal"]) == {"id", "version", "kind", "status", "input", "issues", "total_paisa", "effects"}
    assert plain.json()["reversal"]["input"] == {"kind": "reversal", "original_event_id": sale, "reason": "Entered wrongly"}
    both = (await correct(client, sale, replace=True)).json()
    assert both["replacement"]["payload"]["kind"] == "sale" and both["replacement"]["issues"] == []
    assert both["replacement"]["effects"]["stock"][0]["before"] == "10"           # as if the reversal had posted
    assert (await client.get("/api/summary")).json()["cash_paisa"] == 20000   # nothing was posted by drafting

    # The settled part cannot go while its receipt stands: a later entry depends on the sale.
    receipt = await client.post("/api/settlements", json={"party_id": aslam, "amount_paisa": 40000, "tender": "cash"})
    taken = await approve(client, receipt.json())
    refused = (await correct(client, sale)).json()["reversal"]
    assert [d["event_id"] for d in refused["effects"]["dependents"]] == [taken.json()["event_id"]]
    assert refused["issues"] and "depend" in refused["issues"][0]
    blocked = await confirm(client, refused)
    assert blocked.status_code == 422 and "customer receipt" in blocked.json()["detail"]

    # Corrected newest first, the sale goes, and it is no longer returnable.
    first = (await correct(client, taken.json()["event_id"])).json()["reversal"]
    assert (await confirm(client, first)).status_code == 200
    free = (await correct(client, sale)).json()["reversal"]
    assert free["issues"] == [] and free["effects"]["dependents"] == []
    assert (await confirm(client, free)).status_code == 200
    detail = (await client.get("/api/events/" + sale)).json()
    assert detail["reversed_by"] and detail["returnable"] == []
    assert (await correct(client, sale)).json()["reversal"]["issues"] == ["This entry was already reversed."]


async def test_a_confirmation_that_names_a_wrong_replacement_is_refused(client):
    first = await entry(client, {"kind": "expense", "category": "rent", "amount_paisa": 1000,
                                 "payments": [{"tender": "cash", "amount_paisa": 1000}]})
    second = await entry(client, {"kind": "expense", "category": "rent", "amount_paisa": 2000,
                                  "payments": [{"tender": "cash", "amount_paisa": 2000}]})
    mine = (await correct(client, first)).json()["reversal"]
    theirs = (await correct(client, second, replace=True)).json()["replacement"]
    wrong = await confirm(client, mine, theirs)
    assert wrong.status_code == 409
    key = uuid4().hex
    assert (await client.post(f"/api/drafts/{mine['id']}/confirm", json={
        "version": 1, "key": key, "replacement": {"draft_id": theirs["id"], "version": 1, "x": 1}})).status_code == 422
    assert (await client.post(f"/api/drafts/{mine['id']}/confirm", json={
        "version": 1, "key": key, "replacement": {"draft_id": "nope", "version": 1}})).status_code == 422
    assert (await client.post(f"/api/drafts/{mine['id']}/confirm", json={
        "version": 1, "key": key, "replacement": {"draft_id": theirs["id"], "version": 0}})).status_code == 422
    assert (await client.get("/api/summary")).json()["cash_paisa"] == 100000 - 3000


async def test_a_viewer_cannot_draft_or_confirm_a_correction(client):
    expense = await entry(client, {"kind": "expense", "category": "rent", "amount_paisa": 1000,
                                   "payments": [{"tender": "cash", "amount_paisa": 1000}]})
    pending = (await correct(client, expense)).json()["reversal"]
    party = next(p["id"] for p in (await client.get("/api/catalog")).json()["parties"])
    token, viewer = uuid4().hex, uuid4()
    with psycopg.connect(os.environ["QWIKLOG_MIGRATOR_DSN"]) as conn:
        shop = conn.execute("SELECT shop_id FROM parties WHERE id = %s", (party,)).fetchone()[0]
        conn.execute("INSERT INTO shop_actors VALUES (%s, %s, 'viewer')", (shop, viewer))
        conn.execute("INSERT INTO shop_credentials (token_hash, shop_id, actor_id) VALUES (%s, %s, %s)",
                     (hashlib.sha256(token.encode()).hexdigest(), shop, viewer))
    headers = {"Authorization": f"Bearer {token}"}
    assert (await client.post(f"/api/events/{expense}/correction", headers=headers,
                              json={"reason": "x", "replace": False})).status_code == 403
    assert (await client.post(f"/api/drafts/{pending['id']}/confirm", headers=headers,
                              json={"version": 1, "key": uuid4().hex})).status_code == 403
    assert (await client.post(f"/api/events/{expense}/correction", headers={"Authorization": "Bearer nobody"},
                              json={"reason": "x", "replace": False})).status_code == 401
