import json
from datetime import datetime, timezone

import httpx
import pytest

from qwiklog.research import ask, prepare, run_prepared
from qwiklog.research import generation
from qwiklog.research.sql import Rejected, build_query, validate
from research.fixtures import CATALOG, PARTIES, Fixture, Receipt
from research.manifest import SHOP_ID


def balance_spec():
    return {"metric": "receivable", "entity": PARTIES["khan"], "start": None, "end": "2026-11-28"}


def query(spec, selector="entity"):
    params = {"end": spec["end"]}
    if spec.get("start"):
        params["start"] = spec["start"]
    if selector == "entity":
        params["entity"] = spec["entity"]["id"]
    elif selector == "term":
        params["term"] = spec["entity"]["name"]
    return {"action": "query", "sql": build_query(spec, selector), "params": params}


def test_name_filter_and_explicit_id_queries_represent_the_same_customer():
    spec = balance_spec()
    for selector in ("entity", "term"):
        candidate = query(spec, selector)
        assert validate(candidate, spec, CATALOG) == (candidate["sql"], candidate["params"])
    candidate = query(spec)
    candidate["sql"] = (
        "Select coalesce(sum(r.delta_paisa),0) FROM report_customer_entries AS r "
        "WHERE r.party_id = :entity AND r.business_date < :end AND r.shop_id = :shop;"
    )
    assert validate(candidate, spec, CATALOG)[0] == build_query(spec, "entity")


@pytest.mark.parametrize(("old", "new"), [
    ("delta_paisa", "net_paisa"), ("SUM", "MAX"),
    ("report_customer_entries", "report_sale_lines"),
    ("party_id = :entity", "product_id = :entity"),
    ("business_date < :end", "business_date <= :end"),
    (" AND party_id = :entity", ""),
    (" AND business_date < :end", ""),
    ("shop_id = :shop", "shop_id = shop_id"),
    (" AND party_id = :entity", " OR party_id = :entity"),
    (" AS value", " AS value, COUNT(*)"),
    ("report_customer_entries", "report_customer_entries JOIN report_sale_lines"),
    ("party_id = :entity", "party_id = :entity GROUP BY event_id"),
    ("party_id = :entity", "party_id = :entity LIMIT 1"),
])
def test_query_changes_that_break_meaning_are_rejected(old, new):
    spec = balance_spec()
    candidate = query(spec)
    candidate["sql"] = candidate["sql"].replace(old, new)
    with pytest.raises(Rejected):
        validate(candidate, spec, CATALOG)


@pytest.mark.parametrize(("key", "value"), [
    ("entity", PARTIES["baig"]["id"]), ("end", "2026-11-27"), ("shop", "another shop"),
    ("metric", "stock"),
])
def test_parameter_values_must_cover_exactly_the_question(key, value):
    spec = balance_spec()
    candidate = query(spec)
    candidate["params"][key] = value
    with pytest.raises(Rejected):
        validate(candidate, spec, CATALOG)


@pytest.mark.parametrize("name", ["Aslam", "Noor", "Sana", "unknown"])
def test_name_subquery_must_resolve_uniquely_in_the_correct_role(name):
    spec = balance_spec()
    candidate = query(spec, "term")
    candidate["params"]["term"] = name
    with pytest.raises(Rejected):
        validate(candidate, spec, CATALOG)


def test_three_arms_share_base_and_exact_candidate_evidence():
    question = "Aslam Khan ka kitna udhaar baqi hai?"
    prepared = [prepare(question, CATALOG, "2026-11-27", arm) for arm in ("plain", "value", "graph")]
    plain, value, graph = [json.loads(p["trace"]["prompt"]) for p in prepared]
    assert graph.pop("paths")
    assert graph["candidates"] == value["candidates"]
    assert graph == value
    value.pop("candidates")
    assert plain == value
    assert PARTIES["khan"]["id"] not in json.dumps(plain)
    assert all(p["trace"]["usage"] is None and p["mode"] == "offline" for p in prepared)


def test_mocked_generator_plain_can_bind_a_name(monkeypatch, tmp_path):
    spec = balance_spec()
    candidate = query(spec, "term")
    monkeypatch.setenv("QWIKLOG_GATEWAY_DB", str(tmp_path / "budget.db"))
    monkeypatch.setenv("QWIKLOG_GROQ_FREE_PLAN_CONFIRMED", "1")
    monkeypatch.setenv("GROQ_API_KEY", "unit-test-key")
    calls = []

    def fake_post(url, *, headers, json, timeout):
        calls.append(json)
        return httpx.Response(200, request=httpx.Request("POST", url), json={
            "model": "fixture-generator-v1", "usage": {"prompt_tokens": 20, "completion_tokens": 10},
            "choices": [{"finish_reason":"stop", "message": {"content": __import__("json").dumps(candidate)}}],
        })

    monkeypatch.setattr(generation.gateway.httpx, "post", fake_post)
    prepared = prepare("Aslam Khan ka kitna udhaar baqi hai?", CATALOG,
                       datetime(2026, 11, 26, 20, tzinfo=timezone.utc), "plain", mode="model")
    assert len(calls) == 1
    assert prepared["as_of"] == "2026-11-27" and prepared["disposition"] == "ready"
    assert prepared["params"]["term"] == "Aslam Khan"
    assert prepared["trace"]["usage"]["prompt_tokens"] == 20


def test_model_failure_stays_visible_and_executes_no_database_query(monkeypatch):
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    monkeypatch.setenv("QWIKLOG_QUERY_MODE", "model")
    result = ask(None, "shop", "Doodh ka stock kitna hai?", CATALOG, "2026-11-27")
    assert result["status"] == "unsupported" and result["mode"] == "model"
    assert "generator is unavailable" in result["answer"]
    assert not result["evidence"] and result["value"] is None and "trace" not in result


def test_evidence_cap_preserves_full_total_and_receipt_dates():
    receipts = [Receipt(i, "2026-11-05", "purchase", (("milk", 2, 10000),)) for i in range(1, 13)]
    fixture = Fixture(receipts)
    try:
        prepared = prepare("Doodh ka stock kitna hai?", CATALOG, "2026-11-27")
        response = run_prepared(fixture, SHOP_ID, prepared)
        assert response["value"] == "24" and response["row_count"] == 12
        assert response["evidence_truncated"] and len(set(response["evidence"])) == 8
        assert all(r["business_date"] == "2026-11-05" for r in response["evidence_details"])
        other_shop = run_prepared(fixture, "other-shop", prepared)
        assert other_shop["value"] == "0" and other_shop["evidence"] == []
        assert "No matching posted entries" in other_shop["answer"]
    finally:
        fixture.close()
