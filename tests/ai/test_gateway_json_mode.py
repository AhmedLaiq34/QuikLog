"""Qwen is asked in JSON-object mode and its reply shape is checked here; gpt-oss stays strict."""
import json

import httpx
import pytest

from qwiklog.ai import gateway
from qwiklog.errors import Problem

SHOP, ACTOR = "11111111-1111-4111-8111-111111111111", "22222222-2222-4222-8222-222222222222"
QWEN, GPT = "qwen/qwen3.8-27b", "openai/gpt-oss-20b"
SCHEMA = {"type": "object", "properties": {"kind": {"type": "string"}}, "required": ["kind"],
          "additionalProperties": False}


def good(content='{"kind":"sale"}'):
    return httpx.Response(200, json={"usage": {"total_tokens": 80}, "choices": [
        {"message": {"content": content}, "finish_reason": "stop"}]})


def refused(code):
    return httpx.Response(400, json={"error": {"message": "refused", "code": code}})


def setup(monkeypatch, model, replies):
    monkeypatch.setenv("GROQ_API_KEY", "fixture-secret")
    monkeypatch.setenv("QWIKLOG_GROQ_FREE_PLAN_CONFIRMED", "1")
    monkeypatch.setenv("QWIKLOG_GROQ_MODEL", model)
    queue, requests = list(replies), []

    def post(url, *, headers, json, timeout):
        requests.append(json)
        return queue.pop(0)

    monkeypatch.setattr(gateway.httpx, "post", post)
    return requests


def ask():
    def check(reply):
        if not isinstance(reply.get("kind"), str):
            raise ValueError("kind must be a string")

    with gateway.trace(SHOP, ACTOR):
        return gateway.structured("entry", "Return JSON.", "words", SCHEMA, check=check)


def test_qwen_gets_json_object_mode_with_the_schema_in_the_instructions(monkeypatch):
    requests = setup(monkeypatch, QWEN, [good()])
    assert ask() == {"kind": "sale"}
    (request,) = requests
    assert request["response_format"] == {"type": "json_object"}
    assert json.dumps(SCHEMA, separators=(",", ":")) in request["messages"][0]["content"]


def test_gpt_oss_keeps_strict_schema_mode(monkeypatch):
    requests = setup(monkeypatch, GPT, [good()])
    ask()
    (request,) = requests
    assert request["response_format"]["type"] == "json_schema" and request["response_format"]["json_schema"]["strict"]
    assert "JSON Schema" not in request["messages"][0]["content"]


def test_qwen_wrong_shape_is_asked_again_once(monkeypatch):
    requests = setup(monkeypatch, QWEN, [good('{"other":1}'), good()])
    assert ask() == {"kind": "sale"}
    assert len(requests) == 2
    second = requests[1]["messages"][0]["content"]
    assert "previous reply was rejected" in second and second.count("must match this JSON Schema") == 1


def test_qwen_refused_reply_is_asked_again_once(monkeypatch):
    requests = setup(monkeypatch, QWEN, [refused("json_validate_failed"), good()])
    assert ask() == {"kind": "sale"}
    assert len(requests) == 2


def test_qwen_two_wrong_shapes_return_the_second_reply_for_the_caller_to_judge(monkeypatch):
    requests = setup(monkeypatch, QWEN, [good('{"other":1}'), good('{"other":2}')])
    assert ask() == {"other": 2}
    assert len(requests) == 2


def test_qwen_two_refused_replies_fail_with_502(monkeypatch):
    requests = setup(monkeypatch, QWEN, [refused("json_validate_failed"), refused("output_parse_failed")])
    with pytest.raises(Problem) as err:
        ask()
    assert err.value.status == 502 and len(requests) == 2


def test_gpt_oss_refused_reply_fails_with_502_and_no_retry(monkeypatch):
    requests = setup(monkeypatch, GPT, [refused("tool_use_failed")])
    with pytest.raises(Problem) as err:
        ask()
    assert err.value.status == 502 and len(requests) == 1


def test_gpt_oss_does_not_call_check(monkeypatch):
    requests = setup(monkeypatch, GPT, [good('{"other":1}')])
    with gateway.trace(SHOP, ACTOR):
        reply = gateway.structured("entry", "Return JSON.", "words", SCHEMA, check=lambda _: pytest.fail("called"))
    assert reply == {"other": 1} and len(requests) == 1


def test_the_audit_hashes_the_callers_schema_not_the_rewritten_format(monkeypatch):
    hashes = []
    for model in (QWEN, GPT):
        setup(monkeypatch, model, [good()])
        exchange = {}
        token = gateway._exchange.set(exchange)
        try:
            with gateway.trace(SHOP, ACTOR):
                gateway.structured("entry", "Return JSON.", "words", SCHEMA)
        finally:
            gateway._exchange.reset(token)
        hashes.append(exchange["schema_hash"])
    assert hashes[0] == hashes[1]


# One test per Groq 400 code (G1 open exit check). The tool_use_failed body is the one Groq sent in the Ask
# lab (evals/ask/lab/runs/exchanges.jsonl, X2B Q01), with its failed_generation field; the other two follow
# the same form (the output_parse_failed text is the one the 4 December status page quotes).
BODIES = {
    "json_validate_failed": {"error": {"message": "Failed to validate JSON", "type": "invalid_request_error",
                                       "code": "json_validate_failed"}},
    "tool_use_failed": {"error": {
        "message": "Tool choice is none, but model called a tool", "type": "invalid_request_error",
        "code": "tool_use_failed",
        "failed_generation": '{"name": "step", "arguments": {"step":{"tool":"find_records","args":'
                             '{"kind":"customer","search_words":["Aslam","اسلم"]}}}}'}},
    "output_parse_failed": {"error": {"message": "Parsing failed. The model generated output that could not be "
                                                 "parsed.", "type": "invalid_request_error",
                                      "code": "output_parse_failed", "failed_generation": "Need to clarify."}},
}


@pytest.mark.parametrize("code", gateway.InvalidReply.CODES)
def test_each_refusal_code_is_asked_again_once_on_qwen_with_the_code_as_reason(monkeypatch, code):
    requests = setup(monkeypatch, QWEN, [httpx.Response(400, json=BODIES[code]), good()])
    assert ask() == {"kind": "sale"}
    assert len(requests) == 2
    note = requests[1]["messages"][0]["content"]
    assert f"previous reply was rejected: {code}." in note
    assert "failed_generation" not in note and "Aslam" not in note     # the refused text is not echoed back


@pytest.mark.parametrize("code", gateway.InvalidReply.CODES)
def test_each_refusal_code_is_a_502_once_on_gpt_oss(monkeypatch, code):
    requests = setup(monkeypatch, GPT, [httpx.Response(400, json=BODIES[code])])
    with pytest.raises(Problem) as err:
        ask()
    assert err.value.status == 502 and len(requests) == 1


@pytest.mark.parametrize("code", gateway.InvalidReply.CODES)
def test_each_refusal_code_raises_invalid_reply_with_that_code(monkeypatch, code):
    setup(monkeypatch, GPT, [httpx.Response(400, json=BODIES[code])])
    with gateway.trace(SHOP, ACTOR), pytest.raises(gateway.InvalidReply) as err:
        gateway._attempt("entry", [{"role": "system", "content": "Return JSON."}, {"role": "user", "content": "words"}],
                         {"type": "json_schema", "json_schema": {"name": "r", "strict": True, "schema": SCHEMA}},
                         None, 200, None)
    assert err.value.code == code


@pytest.mark.parametrize("body", [{"error": {"message": "x", "code": "model_decommissioned"}}, {"error": "x"},
                                  ["not", "an", "object"]])
def test_another_400_is_not_a_refused_reply_and_is_not_asked_again(monkeypatch, body):
    requests = setup(monkeypatch, QWEN, [httpx.Response(400, json=body)])
    with pytest.raises(Problem) as err:
        ask()
    assert err.value.status == 503 and len(requests) == 1


def _results():
    import sqlite3

    with sqlite3.connect(gateway.os.environ["QWIKLOG_GATEWAY_DB"]) as db:
        return [json.loads(row[0]) for row in db.execute(
            "SELECT fields FROM events WHERE event='model.result' ORDER BY sequence")]


def _usage(**usage):
    return httpx.Response(200, json={"usage": usage, "choices": [
        {"message": {"content": '{"kind":"sale"}'}, "finish_reason": "stop"}]})


def test_cached_and_reasoning_tokens_are_recorded_when_groq_reports_them(monkeypatch):
    """3A, A2: measured only. The calls store still counts the whole total."""
    setup(monkeypatch, GPT, [
        _usage(total_tokens=900, prompt_tokens=800, completion_tokens=100,
               prompt_tokens_details={"cached_tokens": 512}, completion_tokens_details={"reasoning_tokens": 60}),
        _usage(total_tokens=900, prompt_tokens=800, completion_tokens=100),
        _usage(total_tokens=900, prompt_tokens=800, completion_tokens=100,
               prompt_tokens_details={"cached_tokens": -1}, completion_tokens_details=None)])
    exchanges = []
    for _ in range(3):
        with gateway.record() as exchange:
            ask()
        exchanges.append(exchange)
    first, second, third = _results()
    assert (first["cached_tokens"], first["reasoning_tokens"], first["tokens"]) == (512, 60, 900)
    assert (exchanges[0]["cached_tokens"], exchanges[0]["reasoning_tokens"]) == (512, 60)
    for fields, exchange in ((second, exchanges[1]), (third, exchanges[2])):
        assert "cached_tokens" not in fields and "reasoning_tokens" not in fields
        assert "cached_tokens" not in exchange and "reasoning_tokens" not in exchange
    import sqlite3

    with sqlite3.connect(gateway.os.environ["QWIKLOG_GATEWAY_DB"]) as db:
        assert [row[0] for row in db.execute("SELECT tokens FROM calls")] == [900, 900, 900]


def test_an_earlier_calls_cached_tokens_are_not_carried_into_the_next(monkeypatch):
    setup(monkeypatch, GPT, [
        _usage(total_tokens=900, prompt_tokens=800, completion_tokens=100,
               prompt_tokens_details={"cached_tokens": 512}),
        _usage(total_tokens=900, prompt_tokens=800, completion_tokens=100)])
    with gateway.record() as exchange:
        ask()
        ask()
    assert "cached_tokens" not in exchange
