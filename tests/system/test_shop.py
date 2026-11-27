"""Exercise the public HTTP contract against a fresh PostgreSQL shop."""
import os
from uuid import uuid4

import psycopg
import pytest
from httpx import ASGITransport, AsyncClient

from qwiklog.main import app
from qwiklog.platform.manage import seed


pytestmark = pytest.mark.anyio


@pytest.fixture
def anyio_backend():
    return "asyncio"


@pytest.fixture
async def client(disposable_database, monkeypatch):
    token = uuid4().hex
    monkeypatch.setenv("QWIKLOG_DEMO_TOKEN", token)
    monkeypatch.setenv("QWIKLOG_CAPTURE_MODE", "offline")
    monkeypatch.setenv("QWIKLOG_QUERY_MODE", "offline")
    monkeypatch.setenv("QWIKLOG_TRANSCRIPTION_MODE", "disabled")
    with psycopg.connect(os.environ["QWIKLOG_MIGRATOR_DSN"]) as conn:
        seed(conn, uuid4(), uuid4(), "HTTP acceptance fixture")
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test",
                           headers={"Authorization": f"Bearer {token}"}) as client:
        yield client


def ok(response):
    assert response.is_success, (response.status_code, response.text)
    return response.json()


async def test_review_post_retry_and_trace(client):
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
    assert ok(await client.get("/api/summary"))["recent"] == []
    revised = ok(await client.put(path, json={
        "version": 1, "payload": {**purchase["payload"], "paid_paisa": 100000, "issues": []}
    }))
    assert revised["issues"] == []
    assert (await client.post(path+"/confirm", json={"version": 1, "key": "old-card"})).status_code == 409
    receipt = ok(await client.post(path+"/confirm", json={"version": revised["version"], "key": "buy-once"}))
    assert ok(await client.get("/api/events/"+receipt["event_id"]))["original_transcript"] == raw

    sale = ok(await client.post("/api/drafts", json={"text": "Sold 2 bottles of milk to Aslam at PKR 150 each on credit"}))
    assert sale["issues"] == [] and sale["due_paisa"] == 30000
    url = "/api/drafts/" + sale["id"] + "/confirm"
    card = {"version": sale["version"], "key": "sell-once"}
    posted = ok(await client.post(url, json=card))
    assert ok(await client.post(url, json=card)) == posted
    summary = ok(await client.get("/api/summary"))
    assert (summary["cash_paisa"], summary["net_sales_paisa"], summary["cogs_paisa"],
            summary["receivable_paisa"], summary["inventory_paisa"]) == (0, 30000, 20000, 30000, 80000)
    assert next(p["quantity"] for p in summary["stock"] if "Milk" in p["name"]) == "8"
    for arm in ("plain", "value", "graph"):
        answer = ok(await client.post("/api/ask", json={"question": "aaj Aslam ka kitna udhaar baqi hai?", "arm": arm}))
        assert answer["status"] == "answered" and answer["value"] == 30000
        assert answer["evidence"] == [posted["event_id"]]
    assert ok(await client.get("/api/events/"+posted["event_id"]))["lines"][0]["net_paisa"] == 30000


async def test_invalid_requests(client):
    assert (await client.get("/api/catalog", headers={"Authorization": "Bearer incorrect"})).status_code == 401
    assert (await client.post("/api/drafts", json={"text": "x", "shop_id": str(uuid4())})).status_code == 422
    assert (await client.post("/api/drafts", json={"text": "a\x00b"})).status_code == 422
    assert (await client.post("/api/drafts", content=b"x"*150000, headers={"Content-Type": "application/json"})).status_code == 413
    audio = await client.post("/api/transcribe", files={"audio": ("voice.webm", b"test", "audio/webm")})
    assert audio.status_code in (422, 503)
