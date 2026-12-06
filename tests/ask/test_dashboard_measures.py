"""Dashboard measures come from the Ask tools' own functions (Phase 4 plan, step 18; task 4.11)."""

import hashlib
import os
from datetime import date
from decimal import Decimal
from uuid import uuid4

import psycopg
import pytest
from fastapi.testclient import TestClient
from psycopg.rows import dict_row

from evals.ask.fixture.seed import TODAY
from qwiklog.ask.labels import Session
from qwiklog.ask.measures import measure
from qwiklog.ask.reader import AskReader
from qwiklog.ask.tools import PROFIT_LINES, Tools
from qwiklog.errors import Problem
from qwiklog.ledger import reports
from qwiklog.main import app

NOVEMBER = (date(2026, 11, 1), date(2026, 11, 30))


def migrator():
    return psycopg.connect(os.environ["QWIKLOG_MIGRATOR_DSN"], row_factory=dict_row)


def values(body):
    return [card["raw"] for card in body["figures"]]


def test_measure_equals_the_ask_tool(lab):
    tools = Tools(AskReader(lab.token), TODAY, Session(TODAY), sql=False)
    november = {"kind": "between", "start": "2026-11-01", "end": "2026-11-30"}
    for name, args, kwargs in (
            ("sales", {"period": november}, {"start": NOVEMBER[0], "end": NOVEMBER[1]}),
            ("credit_bills", {"period": november}, {"start": NOVEMBER[0], "end": NOVEMBER[1]}),
            ("purchases", {"period": november}, {"start": NOVEMBER[0], "end": NOVEMBER[1]}),
            ("expenses", {"period": {"kind": "all_time"}}, {}),
            ("money_in", {"tender": "cash"}, {"tender": "cash"})):
        before = len(tools.session.figures)
        assert not tools.run(name, args).startswith("Error"), name
        expected = [figure.value for figure in list(tools.session.figures.values())[before:]]
        got = values(measure(lab.token, name, today=TODAY, **kwargs))
        assert [Decimal(str(value)) for value in got] == [Decimal(str(value)) for value in expected], name


def test_a_balance_names_its_record(lab):
    body = measure(lab.token, "balance", today=TODAY, party_id=lab.parties["Aslam"])
    (card,) = body["figures"]
    assert card["raw"] == 416000 and card["record"]["name"] == "Aslam" and card["kind"] == "figure"
    assert card["entries"]["party_id"] == lab.parties["Aslam"]


def test_profit_lines_equal_the_profit_report(lab):
    for start, end in (NOVEMBER, (date(2026, 11, 30), TODAY), (None, None)):
        body = measure(lab.token, "profit", today=TODAY, start=start, end=end)
        with migrator() as conn:
            report = reports.profit(conn, lab.shop_id, start, end or (TODAY if start else None))["lines"]
        assert values(body) == [report[name]["paisa"] for name in PROFIT_LINES], (start, end)


def test_stock_equals_the_stock_report(lab):
    body = measure(lab.token, "stock", today=TODAY)
    shown = {card["description"]: card["raw"] for card in body["figures"]}
    with migrator() as conn:
        report = reports.stock(conn, lab.shop_id)
    assert report["products"]
    for row in report["products"]:
        assert Decimal(shown[f"{row['name']} in stock now"]) == Decimal(row["quantity"]), row["name"]
        assert shown[f"value of {row['name']} in stock, at average cost"] == row["value_paisa"], row["name"]


def test_bad_measures_are_422_or_404(lab):
    for kwargs, status in (({"name": "weather"}, 422), ({"name": "balance"}, 422),
                           ({"name": "sales", "end": TODAY}, 422),
                           ({"name": "sales", "start": TODAY, "end": date(2026, 11, 1)}, 422),
                           ({"name": "money_in"}, 422), ({"name": "sales", "measure": "colour"}, 422),
                           ({"name": "balance", "party_id": str(uuid4())}, 404),
                           ({"name": "balance", "party_id": lab.other_shop_id}, 404)):
        name = kwargs.pop("name")
        with pytest.raises(Problem) as err:
            measure(lab.token, name, today=TODAY, **kwargs)
        assert err.value.status == status, (name, kwargs)


def test_another_shops_party_is_not_found(lab):
    with migrator() as conn:
        other = conn.execute("SELECT id::text FROM parties WHERE shop_id = %s LIMIT 1", (lab.other_shop_id,)
                             ).fetchone()["id"]
    with pytest.raises(Problem) as err:
        measure(lab.token, "balance", today=TODAY, party_id=other)
    assert err.value.status == 404


def test_a_viewer_can_read_measures_but_not_ask(lab):
    token, viewer = uuid4().hex, uuid4()
    with migrator() as conn:
        conn.execute("INSERT INTO shop_actors VALUES (%s, %s, 'viewer')", (lab.shop_id, viewer))
        conn.execute("INSERT INTO shop_credentials (token_hash, shop_id, actor_id) VALUES (%s, %s, %s)",
                     (hashlib.sha256(token.encode()).hexdigest(), lab.shop_id, viewer))
    headers = {"Authorization": f"Bearer {token}"}
    with TestClient(app) as client:
        read = client.get("/api/reports/measure", params={"name": "profit"}, headers=headers)
        asked = client.post("/api/ask", json={"question": "Aslam ka udhar?"}, headers=headers)
    assert read.status_code == 200 and len(read.json()["figures"]) == len(PROFIT_LINES)
    assert asked.status_code == 403
