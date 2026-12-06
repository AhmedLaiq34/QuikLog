"""Exercise the public HTTP contract against a fresh PostgreSQL shop."""
from datetime import datetime
from uuid import uuid4
from zoneinfo import ZoneInfo

import pytest

from qwiklog import research
from qwiklog.platform.catalog import catalog
from qwiklog.platform.db import session
from tests.ask.scripted import aslam_balance, script

pytestmark = pytest.mark.anyio


def ok(response):
    assert response.is_success, (response.status_code, response.text)
    return response.json()


async def test_review_post_retry_and_trace(client, recorded, monkeypatch):
    assert ok(await client.get("/api/summary"))["cash_paisa"] == 100000
    product = ok(await client.post("/api/products", json={"name": "Tea", "unit": "packet", "sale_price_paisa": 20000}))
    products = ok(await client.get("/api/catalog"))["products"]
    assert product["id"] in {item["id"] for item in products}

    raw = "Noor se das botal doodh khareeda"
    purchase = ok(await client.post("/api/drafts", json={
        "text": "Bought 10 bottles of milk from Noor at PKR 100 each", "original_transcript": raw,
    }))
    assert purchase["issues"] and purchase["payload"]["paid_paisa"] is None
    path = "/api/drafts/" + purchase["id"]
    assert (await client.post(path+"/confirm", json={"version": 1, "key": "missing-tender"})).is_client_error
    assert [row["kind"] for row in ok(await client.get("/api/summary"))["recent"]] == ["opening"]
    revised = ok(await client.put(path, json={
        "version": 1, "payload": {**purchase["payload"], "paid_paisa": 100000, "issues": []}
    }))
    assert revised["issues"] == []
    assert (await client.post(path+"/confirm", json={"version": 1, "key": "old-card"})).status_code == 409
    receipt = ok(await client.post(path+"/confirm", json={"version": revised["version"], "key": "buy-once"}))
    assert ok(await client.get("/api/events/"+receipt["event_id"]))["original_transcript"] == raw

    sale = ok(await client.post("/api/drafts", json={"text": "Sold 2 bottles of milk to Aslam at PKR 150 each on credit"}))
    assert sale["due_paisa"] == 30000
    sale = ok(await client.put("/api/drafts/" + sale["id"], json={  # the owner has checked the reading
        "version": sale["version"], "payload": {**sale["payload"], "issues": []}}))
    assert sale["issues"] == []
    url = "/api/drafts/" + sale["id"] + "/confirm"
    card = {"version": sale["version"], "key": "sell-once"}
    posted = ok(await client.post(url, json=card))
    assert ok(await client.post(url, json=card)) == posted
    summary = ok(await client.get("/api/summary"))
    assert (summary["cash_paisa"], summary["net_sales_paisa"], summary["cogs_paisa"],
            summary["receivable_paisa"], summary["inventory_paisa"]) == (0, 30000, 20000, 30000, 80000)
    assert next(p["quantity"] for p in summary["stock"] if "Milk" in p["name"]) == "8"
    question = "aaj Aslam ka kitna udhaar baqi hai?"
    script(monkeypatch, aslam_balance())
    answer = ok(await client.post("/api/ask", json={"question": question}))
    assert (answer["status"], answer["figures"][0]["raw"]) == ("answered", 30000)
    # The experiment runs outside the API, here against the same posted books.
    token = client.headers["Authorization"].removeprefix("Bearer ")
    with session(token, readonly=True) as (conn, shop, _):
        for arm in ("plain", "value", "graph"):
            result = research.ask(conn, shop, question, catalog(conn, shop), datetime.now(ZoneInfo("Asia/Karachi")).date(),
                                  arm=arm)
            assert (result["status"], result["value"], result["evidence"]) == ("answered", 30000, [posted["event_id"]])
    assert ok(await client.get("/api/events/"+posted["event_id"]))["lines"][0]["net_paisa"] == 30000


async def test_invalid_requests(client):
    assert (await client.get("/api/catalog", headers={"Authorization": "Bearer incorrect"})).status_code == 401
    assert (await client.post("/api/drafts", json={"text": "x", "shop_id": str(uuid4())})).status_code == 422
    assert (await client.post("/api/drafts", json={"text": "a\x00b"})).status_code == 422
    assert (await client.post("/api/drafts", content=b"x"*150000, headers={"Content-Type": "application/json"})).status_code == 413
    audio = await client.post("/api/transcribe", files={"audio": ("voice.webm", b"test", "audio/webm")})
    assert audio.status_code in (422, 503)
