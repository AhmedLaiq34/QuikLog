"""The smoke suite's recorder and scorer (evals/run.py --suite graph). No model is called."""
import json

import pytest

from evals import run
from tests.groq_stub import stub_groq

CASES = run.load(run.ROOT / "graph" / "smoke.jsonl")
SNAPSHOT = json.loads((run.ROOT / "graph" / "catalog.json").read_text(encoding="utf-8"))


def _fact(value, source, written="digits"):
    return {"value": value, "source": source, "written": written}


# smoke-04: "Bilal ko 2 dudh 150 each udhaar"
SPELLING = {
    "kind": {"value": "sale", "source": "udhaar"},
    "lines": [{"product": "dudh", "terms": ["doodh", "milk"], "quantity": _fact("2", "2"), "unit": None,
               "unit_price_paisa": _fact(15000, "150 each")}],
    "party": "Bilal", "party_terms": ["Bilal"], "paid_paisa": _fact(0, "udhaar", "words"),
    "discount_paisa": None, "issues": [],
}


def test_a_case_is_recorded_through_the_api_with_every_step_and_scored(disposable_database, monkeypatch, tmp_path,
                                                                     capsys):
    monkeypatch.setenv("QWIKLOG_BUDGET", "research")  # record_graph sets it; restore it afterwards
    stub_groq(monkeypatch, SPELLING)
    case, path = CASES[3], tmp_path / "graph.jsonl"
    assert case["id"] == "smoke-04"
    run.record_graph([case], SNAPSHOT, path)
    item, = run.load(path)
    assert item["http"] == 201 and item["error"] is None
    assert [step["node"] for step in item["steps"]] == ["read", "lookup", "review", "guard"]
    assert item["tokens"] == 2 * 680 and json.loads(item["steps"][0]["raw_output"]) == SPELLING
    assert item["records"][item["payload"]["party_id"]] == "Bilal"

    summary, (result,) = run.report_graph([case], [item], verbose=True)
    assert (summary["scored"], summary["calls"], summary["tokens"]) == (1, 2, 1360)
    # The database lookup found Milk by a search word, and the draft says what the owner should check.
    assert result["wrong_values"] == result["wrong_records"] == result["left_blank"] == []
    assert any("dudh" in issue for issue in item["payload"]["issues"])
    run.record_graph([case], SNAPSHOT, path)  # already saved: not run again
    assert len(run.load(path)) == 1
    assert "smoke-04" in capsys.readouterr().out


def test_a_saved_case_is_scored_without_a_database_or_model():
    names = {"m": "Milk", "a": "Aslam Khan", "b": "Aslam Baig"}
    expected = {"kind": "sale", "party": "ask", "paid": 2000, "discount": 0,
                "lines": [{"product": "Milk", "quantity": "2", "price": 500},
                          {"product": "ask", "quantity": "1", "price": None}]}
    payload = {
        "kind": "sale", "party_id": "a", "paid_paisa": None, "discount_paisa": 0, "issues": ["Check it."],
        "spoken_paid": {"words": "2 hazaar", "paisa": 200000, "other_paisa": 200},
        "lines": [
            {"product_id": "m", "quantity": "3", "unit_price_paisa": None,
             "spoken_price": {"words": "5 sau", "paisa": 50000}},
            {"product_id": None, "choices": ["a"], "quantity": None, "unit_price_paisa": 700,
             "spoken_quantity": {"words": "ek", "value": "1"}},
        ],
    }
    read = {"kind": {"value": "sale"}, "discount_paisa": None, "paid_paisa": {"value": 200},
            "lines": [{"quantity": {"value": "2"}, "unit_price_paisa": {"value": 50000}},
                      {"quantity": {"value": "do"}, "unit_price_paisa": None}]}
    review = {"kind": "unclear", "paid_rupees": "2000", "discount_rupees": None,
              "lines": [{"n": 1, "quantity": "3", "unit_price_rupees": None},
                        {"n": 2, "quantity": None, "unit_price_rupees": "7"}]}
    step = {"model": "m", "latency_ms": 10, "tokens": 100}
    item = {"id": "x", "payload": payload, "records": names, "tokens": 200,
            "steps": [{**step, "node": "read", "raw_output": json.dumps(read)},
                      {**step, "node": "review", "raw_output": json.dumps(review)},
                      {"node": "guard", "model": None, "latency_ms": 1, "raw_output": None}]}
    result = run.graph_case({"id": "x", "expected": expected}, item)
    assert (result["calls"], result["tokens"], result["latency_ms"]) == (2, 200, 20)
    assert [note.split(":")[0] for note in result["wrong_values"]] == ["line 1 quantity", "line 2 price"]
    assert result["unwarned_values"] == result["wrong_values"]
    assert result["wrong_records"] == result["unwarned_records"] == ["party: expected ask, chose Aslam Khan"]
    assert [note.split(":")[0] for note in result["offered_right"]] == ["paid", "line 1 price", "line 2 quantity"]
    assert [note.split(":")[0] for note in result["offered_wrong"]] == ["paid"]
    # Reading to final: the offered 2,000 mends the reading's 2; the quantity was broken; 7 was added.
    assert [note.split(":")[0] for note in result["read_fixed"]] == ["paid", "line 2 quantity"]
    assert [note.split(":")[0] for note in result["read_broke"]] == ["line 1 quantity", "line 2 price"]
    assert [note.split(":")[0] for note in result["review_right"]] == ["paid"]
    assert [note.split(":")[0] for note in result["review_wrong"]] == ["line 1 quantity", "line 2 price"]
    summary, _ = run.report_graph([{"id": "x", "text": "w", "expected": expected}], [item], verbose=False)
    assert (summary["wrong_values"], summary["unwarned_values"], summary["wrong_records"]) == (2, 2, 1)


def test_a_failed_case_is_reported_as_failed():
    item = {"id": "x", "payload": None, "error": "The review model left out an item.", "tokens": 5, "steps": []}
    summary, (result,) = run.report_graph([{"id": "x", "text": "w", "expected": {}}], [item], verbose=True)
    assert summary["failed"] == 1 and result["failed"] == item["error"]


@pytest.mark.parametrize("role", ["numbers", "review"])
def test_the_last_reading_call_is_not_confused_with_the_later_calls(monkeypatch, role):
    from qwiklog.ai import gateway

    shop = "11111111-1111-4111-8111-111111111111"
    with gateway.trace(shop):
        for name, tokens in (("entry", 1), (role, 2)):
            gateway.audit("model.request", role=name, count=1)
            gateway.audit("model.result", role=name, tokens=tokens)
    assert run.last_call(shop)["tokens"] == 1


@pytest.mark.parametrize(("review", "saved"), [
    ({"unexpected": "shape"}, True),  # the model replied and its reply failed: a result
    (None, False),  # no model could be reached: left to be run again
])
def test_a_failure_is_saved_only_when_a_model_replied(disposable_database, monkeypatch, tmp_path, review, saved):
    monkeypatch.setenv("QWIKLOG_BUDGET", "research")
    if review is not None:
        stub_groq(monkeypatch, SPELLING, review=review)
    path = tmp_path / "graph.jsonl"
    run.record_graph([CASES[3]], SNAPSHOT, path)
    items = run.load(path)
    assert len(items) == saved
    if saved:
        assert items[0]["http"] == 502 and items[0]["payload"] is None and "review" in items[0]["error"]
        # The wrong-shaped review was asked for once more (Qwen, G1): both calls are counted.
        result = run.graph_case({"id": "smoke-04", "expected": {}}, items[0])
        assert (result["calls"], result["rejected"], result["refused"]) == (3, 1, 0)


# entry-dev-011: "2 doodh cash mein becha 150 rupay each", the read reply saved in G1's check
DEV_011 = {
    "kind": {"value": "sale", "source": "becha"},
    "lines": [{"product": "doodh", "terms": ["doodh", "dudh", "milk"], "quantity": _fact("2", "2"), "unit": None,
               "unit_price_paisa": _fact(15000, "150 rupay each")}],
    "party": None, "party_terms": [], "paid_paisa": None, "discount_paisa": None, "issues": [],
}


def test_an_entry_case_runs_in_its_own_catalogue_and_counts_a_refused_reply(disposable_database, monkeypatch,
                                                                           tmp_path):
    """G1.5: the 30 entry cases run through the graph in a shop holding their catalogue, and every call,
    a refused one and its re-ask included, is saved and counted."""
    import httpx

    from qwiklog.ai import gateway

    monkeypatch.setenv("QWIKLOG_BUDGET", "research")
    stub_groq(monkeypatch, DEV_011)
    answer, refused = gateway.httpx.post, []

    def post(url, **kwargs):
        if not refused:  # Groq refuses the first reply once; the gateway asks again (Qwen, G1)
            refused.append(kwargs)
            return httpx.Response(400, json={"error": {"code": "json_validate_failed", "message": "bad"}})
        return answer(url, **kwargs)

    monkeypatch.setattr(gateway.httpx, "post", post)
    cases = run.load(run.graph_cases_path("dev"))
    assert len(cases) == 30 and all(case["catalog"] for case in cases)
    case = next(case for case in cases if case["id"] == "entry-dev-011")
    path = tmp_path / "graph-dev.jsonl"
    run.record_graph([case], None, path)
    item, = run.load(path)
    assert item["http"] == 201
    assert [call["role"] for call in item["calls"]] == ["entry", "entry", "review"]
    assert [call["http_status"] for call in item["calls"]] == [400, 200, 200]
    assert item["tokens"] == 2 * 680  # the refused call wrote nothing
    assert "Milk" in item["records"].values()  # the shop holds the case's catalogue, dev-1
    summary, (result,) = run.report_graph([case], [item], verbose=True)
    assert (result["calls"], result["refused"], result["rejected"]) == (3, 1, 0)
    assert result["kind_right"] and result["records_right"]
    assert (summary["scored"], summary["not_run"], summary["refused"]) == (1, 0, 1)


def test_the_smoke_sentences_are_their_own_split():
    cases = run.load(run.graph_cases_path("smoke"))
    assert len(cases) == 15
    summary, results = run.report_graph(cases, run.load(run.ROOT / "replies" / run.GRAPH_REPLIES["smoke"]),
                                        verbose=False)
    assert summary["not_run"] == 15 - summary["scored"]
    assert summary["exact"] == sum(result["exact"] for result in results)
    assert summary["by_role"] == [] and summary["counted_tokens"] == summary["tokens"]  # saved before calls


def test_the_report_gives_each_role_and_model_its_tokens_and_cache():
    """3A, A2: per role and model, input, output, cached and reasoning tokens, refused replies, latency."""
    qwen, oss = "qwen/qwen3.8-27b", "openai/gpt-oss-120b"
    calls = [
        {"role": "entry", "model": qwen, "http_status": 400, "status": "failed", "latency_ms": 100},
        {"role": "entry", "model": qwen, "http_status": 200, "status": "ok", "finish_reason": "stop", "tokens": 1500,
         "prompt_tokens": 1300, "completion_tokens": 200, "latency_ms": 900},
        {"role": "review", "model": oss, "http_status": 200, "status": "ok", "finish_reason": "stop", "tokens": 1000,
         "prompt_tokens": 800, "completion_tokens": 200, "cached_tokens": 512, "reasoning_tokens": 90,
         "latency_ms": 700},
    ]
    item = {"id": "x", "payload": None, "error": "e", "tokens": 2500, "steps": [], "calls": calls}
    summary, (result,) = run.report_graph([{"id": "x", "text": "w", "expected": {}}], [item], verbose=False)
    entry, review = summary["by_role"]
    assert entry == {"role": "entry", "model": qwen, "calls": 2, "input": 1300, "output": 200, "cached": 0,
                     "reasoning": 0, "tokens": 1500, "refused": 1, "with_cache": 0, "counted": 1500,
                     "median_latency_ms": 500}
    assert (review["cached"], review["reasoning"], review["counted"], review["with_cache"]) == (512, 90, 488, 1)
    assert summary["counted_tokens"] == 2500 - 512
    assert (result["calls"], result["refused"], result["latency_ms"]) == (3, 1, 1700)
