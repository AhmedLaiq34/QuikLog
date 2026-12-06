"""The gateway's general call (Task G, G3): a message history, and native tool calls. Offline: Groq is stubbed
with reply shapes recorded in the Ask lab."""
import hashlib
import json
import sqlite3

import httpx
import pytest

from tests.groq_stub import tool_response
from qwiklog.ai import gateway
from qwiklog.errors import Problem
from test_gateway_json_mode import BODIES

SHOP, ACTOR = "11111111-1111-4111-8111-111111111111", "22222222-2222-4222-8222-222222222222"
QWEN, GPT = "qwen/qwen3.8-27b", "openai/gpt-oss-20b"
TOOLS = [{"type": "function", "function": {
    "name": "find_records", "description": "Find products or parties.",
    "parameters": {"type": "object", "additionalProperties": False, "required": ["kind", "search_words"],
                   "properties": {"kind": {"type": "string", "enum": ["product", "party"]},
                                  "search_words": {"type": "array", "items": {"type": "string"}}}}}}]
SYSTEM = {"role": "system", "content": "You answer questions about the shop's books with tools."}
QUESTION = {"role": "user", "content": "Aslam se abhi kitne paise lene hain?"}
SCHEMA = {"type": "object", "properties": {"kind": {"type": "string"}}, "required": ["kind"],
          "additionalProperties": False}


@pytest.fixture
def stub(monkeypatch, tmp_path):
    monkeypatch.setenv("GROQ_API_KEY", "fixture-secret")
    monkeypatch.setenv("QWIKLOG_GROQ_FREE_PLAN_CONFIRMED", "1")
    monkeypatch.setenv("QWIKLOG_GATEWAY_DB", str(tmp_path / "gateway.sqlite"))
    monkeypatch.delenv("QWIKLOG_GROQ_MODEL", raising=False)
    state = {"replies": [], "requests": [], "db": tmp_path / "gateway.sqlite"}

    def post(url, *, headers, json, timeout):
        state["requests"].append(json)
        return state["replies"].pop(0)

    monkeypatch.setattr(gateway.httpx, "post", post)
    return state


def step(messages, **kwargs):
    with gateway.trace(SHOP, ACTOR), gateway.record() as exchange:
        result = gateway.chat("research", messages, 700, tools=TOOLS, **kwargs)
    return result, exchange


@pytest.mark.parametrize("model", [GPT, QWEN])
def test_a_tool_call_comes_back_whole(stub, monkeypatch, model):
    monkeypatch.setenv("QWIKLOG_GROQ_MODEL", model)
    stub["replies"].append(tool_response("find_records", {"kind": "party", "search_words": ["Aslam", "اسلم"]}))
    (message, meta), _ = step([SYSTEM, QUESTION])
    assert message == {"content": None, "tool_calls": [{"id": "call_1", "type": "function", "function": {
        "name": "find_records", "arguments": json.dumps({"kind": "party", "search_words": ["Aslam", "اسلم"]},
                                                        ensure_ascii=False)}}]}
    assert meta["model"] == model and meta["role"] == "research" and meta["usage"]["total_tokens"] == 3616
    (request,) = stub["requests"]
    assert request["tools"] == TOOLS and request["tool_choice"] == "required" and "response_format" not in request
    assert set(request) <= {"model", "temperature", "max_completion_tokens", "messages", "tools", "tool_choice",
                            "reasoning_effort"}
    assert ("reasoning_effort" in request) == model.startswith("openai/gpt-oss")


def test_a_message_history_is_sent_in_order(stub):
    stub["replies"].append(tool_response("balance", {"party": "r1"}, call_id="call_2"))
    history = [SYSTEM, QUESTION,
               {"role": "assistant", "content": None, "tool_calls": [{"id": "call_1", "type": "function", "function": {
                   "name": "find_records", "arguments": '{"kind":"party","search_words":["Aslam"]}'}}]},
               {"role": "tool", "tool_call_id": "call_1", "content": "r1: Aslam (customer, exact match)"},
               {"role": "user", "content": "aur Islam ka?"}]
    step(history)
    assert [m["role"] for m in stub["requests"][0]["messages"]] == ["system", "user", "assistant", "tool", "user"]
    assert stub["requests"][0]["messages"][0] == SYSTEM
    with pytest.raises(ValueError):
        step([*history[:3], {"role": "tool", "tool_call_id": "call_9", "content": "x"}])
    with pytest.raises(ValueError):
        step([QUESTION])
    with pytest.raises(ValueError):
        step([SYSTEM, {"role": "tool", "tool_call_id": "call_1", "content": "x"}])
    assert len(stub["requests"]) == 1


@pytest.mark.parametrize("code", sorted(BODIES))
def test_every_refusal_code_reaches_the_caller(stub, code):
    stub["replies"].append(httpx.Response(400, json=BODIES[code]))
    with pytest.raises(gateway.InvalidReply) as refused:
        step([SYSTEM, QUESTION])
    assert refused.value.code == code and len(stub["requests"]) == 1


def test_a_refused_tool_call_still_costs_a_request_not_tokens(stub):
    stub["replies"].append(httpx.Response(400, json=BODIES["tool_use_failed"]))
    with pytest.raises(gateway.InvalidReply):
        step([SYSTEM, QUESTION])
    with sqlite3.connect(stub["db"]) as db:
        assert db.execute("SELECT tokens, output FROM calls").fetchall() == [(0, 0)]


def test_a_cut_off_tool_step_is_a_clear_error(stub):
    reply = tool_response("balance", {"party": "r1"}).json()
    reply["choices"][0]["finish_reason"] = "length"
    stub["replies"].append(httpx.Response(200, json=reply))
    with pytest.raises(Problem) as cut:
        step([SYSTEM, QUESTION])
    assert (cut.value.status, cut.value.message) == (422, "The model's step was cut off.")


@pytest.mark.parametrize(("model", "requests", "mode"), [(QWEN, 2, "json_object"), (GPT, 1, "json_schema")])
def test_structured_mode_for_reply_is_unchanged(stub, monkeypatch, model, requests, mode):
    monkeypatch.setenv("QWIKLOG_GROQ_MODEL", model)
    good = httpx.Response(200, json={"usage": {"total_tokens": 80}, "choices": [
        {"message": {"content": '{"kind":"sale"}'}, "finish_reason": "stop"}]})
    stub["replies"] += [httpx.Response(400, json=BODIES["json_validate_failed"]), good]
    response_format = {"type": "json_schema", "json_schema": {"name": "reply", "strict": True, "schema": SCHEMA}}
    with gateway.trace(SHOP, ACTOR):
        if model == QWEN:
            reply, meta = gateway.chat("entry", [SYSTEM, QUESTION], 200, response_format=response_format)
            assert reply == {"kind": "sale"} and meta["role"] == "entry"
        else:
            with pytest.raises(Problem) as refused:
                gateway.chat("entry", [SYSTEM, QUESTION], 200, response_format=response_format)
            assert refused.value.status == 502
    assert len(stub["requests"]) == requests
    assert stub["requests"][0]["response_format"]["type"] == mode and "tools" not in stub["requests"][0]


def test_both_or_neither_of_format_and_tools_is_an_error(stub):
    with gateway.trace(SHOP, ACTOR):
        with pytest.raises(ValueError):
            gateway.chat("entry", [SYSTEM, QUESTION], 200)
        with pytest.raises(ValueError):
            gateway.chat("entry", [SYSTEM, QUESTION], 200, response_format={"type": "json_object"}, tools=TOOLS)
    assert stub["requests"] == []


def test_the_audit_hashes_the_tools(stub):
    stub["replies"].append(tool_response("find_records", {"kind": "party", "search_words": ["Aslam"]}))
    _, exchange = step([SYSTEM, QUESTION])
    assert exchange["schema_hash"] == hashlib.sha256(json.dumps(TOOLS, sort_keys=True).encode()).hexdigest()
    assert exchange["prompt_hash"] == hashlib.sha256(SYSTEM["content"].encode()).hexdigest()
    assert json.loads(exchange["raw_output"])["tool_calls"][0]["function"]["name"] == "find_records"


def test_a_long_history_is_refused_before_the_network(stub):
    history = [SYSTEM, {"role": "user", "content": "x" * 40000}]
    with pytest.raises(Problem) as refused:
        step(history)
    assert refused.value.status == 422 and stub["requests"] == []
