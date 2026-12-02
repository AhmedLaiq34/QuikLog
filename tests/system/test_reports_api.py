"""The report routes over HTTP: shapes, validation, and a viewer who can read them all."""
import hashlib
import os
from uuid import uuid4

import psycopg
import pytest

from test_returns_api import approve, post_invoice

pytestmark = pytest.mark.anyio


async def test_every_report_over_http_and_the_drill_down_of_a_figure(client):
    catalog = (await client.get("/api/catalog")).json()
    milk = catalog["products"][0]["id"]
    aslam = next(p["id"] for p in catalog["parties"] if p["name"] == "Aslam")
    post_invoice(client, "purchase", [{"product_id": milk, "quantity": "10", "unit_price_paisa": 10000}], 100000)
    sale = post_invoice(client, "sale", [{"product_id": milk, "quantity": "4", "unit_price_paisa": 15000}], 20000, aslam)
    entry = {"kind": "sales_return", "original_event_id": sale,
             "lines": [{"original_line_no": 1, "quantity": "1", "condition": "resalable"}]}
    assert (await approve(client, (await client.post("/api/entries", json=entry)).json())).status_code == 200

    profit = (await client.get("/api/reports/profit")).json()
    assert profit["note"] == "Profit depends on the costs and expenses that have been entered."
    figures = {name: line["paisa"] for name, line in profit["lines"].items()}
    assert figures == {"gross_sales": 60000, "sales_returns": 15000, "net_sales": 45000, "cogs": 30000,
                       "gross_profit": 15000, "expenses": 0, "shrinkage": 0, "damage": 0,
                       "purchase_return_variance": 0, "count_gains": 0, "operating_profit": 15000}
    # The filter of a line is the query of the events behind it.
    drill = profit["lines"]["sales_returns"]["filter"]
    assert drill == {"account": "sales_returns"}
    listed = (await client.get("/api/events", params=drill)).json()
    assert [(e["kind"], e["delta_paisa"]) for e in listed["events"]] == [("sales_return", 15000)] and listed["next"] is None
    dated = (await client.get("/api/reports/profit", params={"start": "2000-01-01", "end": "2000-01-31"})).json()
    assert dated["start"] == "2000-01-01" and dated["lines"]["gross_sales"]["filter"] == {
        "account": "sales", "start": "2000-01-01", "end": "2000-01-31"} and dated["lines"]["net_sales"]["paisa"] == 0

    cash = (await client.get("/api/reports/tenders/cash")).json()
    assert (cash["opening_paisa"], cash["closing_paisa"]) == (0, 20000)
    assert [e["kind"] for e in cash["entries"]] == ["opening", "purchase", "sale"]
    assert (await client.get("/api/reports/tenders/cash", params={"limit": 1})).json()["next"] is not None
    stock = (await client.get("/api/reports/stock")).json()
    assert [(p["quantity"], p["value_paisa"], p["average_cost_paisa"]) for p in stock["products"]] == [("7", 70000, 10000)]
    assert stock["total_paisa"] == 70000
    trial = (await client.get("/api/reports/trial-balance")).json()
    assert trial["total_paisa"] == 0 and trial["through"] is None and len(trial["accounts"]) == 15
    assert (await client.get("/api/reports/trial-balance", params={"through": "2000-01-01"})).json()["total_paisa"] == 0


@pytest.mark.parametrize(("path", "params"), [
    ("/api/events", {"limit": 0}), ("/api/events", {"limit": 101}), ("/api/events", {"before": -1}),
    ("/api/events", {"start": "yesterday"}), ("/api/events", {"product_id": "x"}),
    ("/api/events", {"kind": "gift"}), ("/api/events", {"account": "tips"}), ("/api/events", {"category": "tea"}),
    ("/api/events", {"start": "2026-02-01", "end": "2026-01-01"}),
    ("/api/reports/profit", {"start": "2026-02-01", "end": "2026-01-01"}), ("/api/reports/profit", {"end": "x"}),
    ("/api/reports/tenders/cheque", {}), ("/api/reports/tenders/inventory", {}),
    ("/api/reports/tenders/cash", {"limit": 101}), ("/api/reports/trial-balance", {"through": "x"}),
])
async def test_bad_report_requests_are_422(client, path, params):
    assert (await client.get(path, params=params)).status_code == 422


async def test_reports_need_a_token_and_a_viewer_reads_all_of_them(client):
    paths = ["/api/events", "/api/reports/profit", "/api/reports/tenders/wallet", "/api/reports/stock",
             "/api/reports/trial-balance"]
    for path in paths:
        assert (await client.get(path, headers={"Authorization": "Bearer nobody"})).status_code == 401
    party = next(p["id"] for p in (await client.get("/api/catalog")).json()["parties"])
    token, viewer = uuid4().hex, uuid4()
    with psycopg.connect(os.environ["QWIKLOG_MIGRATOR_DSN"]) as conn:
        shop = conn.execute("SELECT shop_id FROM parties WHERE id = %s", (party,)).fetchone()[0]
        conn.execute("INSERT INTO shop_actors VALUES (%s, %s, 'viewer')", (shop, viewer))
        conn.execute("INSERT INTO shop_credentials (token_hash, shop_id, actor_id) VALUES (%s, %s, %s)",
                     (hashlib.sha256(token.encode()).hexdigest(), shop, viewer))
    headers = {"Authorization": f"Bearer {token}"}
    for path in paths:
        response = await client.get(path, headers=headers)
        assert response.status_code == 200, path
    assert (await client.get("/api/events", headers=headers)).json()["events"][0]["kind"] == "opening"
    assert (await client.post("/api/entries", headers=headers, json={
        "kind": "sales_return", "original_event_id": str(uuid4()), "lines": []})).status_code == 403
