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
