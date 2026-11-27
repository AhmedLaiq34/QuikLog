from datetime import date
import json

import pytest

from qwiklog.research.intent import analyze
from qwiklog.research.registry import METRICS


def product(id, name, unit, *aliases):
    return {"id": id, "name": name, "unit": unit, "aliases": list(aliases)}


CATALOG = {
    "products": [
        product("milk", "Full Cream Milk 1 L", "bottle", "milk", "doodh"),
        product("sugar", "White sugar", "kg", "cheeni", "sugar"),
        product("tea1", "Tea 95 g", "packet", "laal chai"),
        product("tea2", "Tea 190 g", "packet", "laal chai"),
    ],
    "parties": [
        {"id": "a", "name": "Aslam", "role": "customer", "aliases": ["Malik"]},
        {"id": "s", "name": "Wholesale Malik", "role": "supplier", "aliases": ["Malik"]},
    ],
}
CLOCK = date(2026, 11, 27)


def parse(question, **kwargs):
    return analyze(question, kwargs.get("catalog", CATALOG), kwargs.get("clock", CLOCK))


@pytest.mark.parametrize(("question", "metric", "entity", "start", "end"), [
    ("Aslam ka kitna udhaar baqi hai?", "receivable", "a", None, "2026-11-28"),
    ("آج اسلم کا کتنا ادھار باقی ہے؟", "receivable", "a", None, "2026-11-28"),
    ("Doodh ka stock kitna hai?", "stock", "milk", None, "2026-11-28"),
    ("How many bottles of milk were sold today?", "sold_quantity", "milk", "2026-11-27", "2026-11-28"),
    ("Pichlay hafte kitni cheeni biki?", "sold_quantity", "sugar", "2026-11-16", "2026-11-23"),
    ("What were the net sales of sugar on 2026-11-26?", "net_sales", "sugar", "2026-11-26", "2026-11-27"),
    ("Net sales from 2026-11-10 through 2026-11-12", "net_sales", None, "2026-11-10", "2026-11-13"),
    ("How much did Aslam owe us at the end of yesterday?", "receivable", "a", None, "2026-11-27"),
    ("Net sales all time", "net_sales", None, None, "2026-11-28"),
])
def test_scalar_interpretation(question, metric, entity, start, end):
    spec = parse(question)
    assert spec["status"] == "ready"
    assert (spec["metric"], spec["start"], spec["end"]) == (metric, start, end)
    assert (spec["entity"] or {}).get("id") == entity


@pytest.mark.parametrize("question", [
    "How many bottles of milk were sold?", "How much milk was sold during fiscal 2026?",
    "Net sales last week versus this week?", "Net sales for another shop today?",
    "Net sales for missing today?", "How much milk was sold between Monday and Wednesday?",
    "Net sales on 2026-02-31?", "Net sales on 2026-12-01?", "Net sales on 04/05/2026?",
    "How much milk was sold before yesterday?", "How many bags of milk were sold today?",
    "How much does the shop owe Aslam?", "What was Aslam's balance?",
    "Kal doodh ka stock kitna hai?", "What were total milk and cheeni sales today?",
    "How many units were sold today?", "How much does Wholesale Malik owe us?",
    "Doodh ka stock kitna hai except damaged bottles?", "Net sales of milk each day this week?",
    "How much milk was sold today to Aslam?", "How much milk was sold for cash today?",
    "How much milk was sold for 150 today?", "Net sales on 2026-11-26 and stock today?",
])
def test_incomplete_or_incompatible_requests_do_not_answer(question):
    assert parse(question)["status"] in {"clarify", "unsupported"}


def test_role_filtered_path_uses_fact_grain_and_preserves_unfiltered_candidates():
    spec = parse("How much does Malik owe us?")
    assert spec["entity"]["id"] == "a"
    assert {c["entity_type"] for c in spec["candidates"]} == {"customer", "supplier"}
    path, = spec["paths"]
    assert path["candidate_id"] == "a"
    assert path["role"] == "receivable customer" and path["unit"] == "paisa"
    assert path["grain"] == METRICS["receivable"]["grain"]
    assert path["steps"][0]["keys"] == [["shop_id", "shop_id"], ["party_id", "id"]]
    assert path["steps"][0]["cardinality"] == "many-to-one"
    json.dumps(spec["paths"])
    json.dumps(spec["candidates"])


def test_ranked_ties_are_preserved_across_catalog_order():
    rows = [product(str(i), f"Tea packet {i}", "packet", "laal chai") for i in range(5)]
    specs = [parse("Laal chai ka stock kitna hai?", catalog={"products": order})
             for order in (rows, list(reversed(rows)))]
    assert specs[0] == specs[1]
    assert specs[0]["status"] == "clarify"
    assert len(specs[0]["paths"]) == len(specs[0]["candidates"]) == 5
    assert all(r["name"] in specs[0]["message"] for r in rows)


def test_unconfirmed_fuzzy_name_is_only_a_suggestion():
    spec = parse("What is the stock of doodhh?")
    assert spec["status"] == "clarify" and spec["entity"] is None
    assert spec["candidates"][0]["evidence"] == "fuzzy alias"


def test_partial_identifies_supported_entity_and_unavailable_part():
    spec = parse("How many bottles of milk are in stock now, and when is the next delivery?")
    assert (spec["status"], spec["metric"], spec["entity"]["id"]) == ("partial", "stock", "milk")
    assert "delivery" in spec["message"]


def test_closing_period_and_promise_dates():
    assert parse("Doodh ka stock kitna hai last week?")["status"] == "clarify"
    assert parse("When did Aslam promise to pay us?")["status"] == "unsupported"
    assert parse("Net sales last month", clock=date(2024, 3, 1))["start"] == "2024-02-01"
    assert parse("Net sales last month", clock=date(2026, 1, 3))["end"] == "2026-01-01"
