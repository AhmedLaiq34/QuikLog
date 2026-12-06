"""Ask's two model roles (Task G, G4a): ask_step and ask_reply. Offline: Groq is stubbed."""
import httpx
import pytest

from qwiklog.ai import gateway
from qwiklog.errors import Problem
from tests.groq_stub import tool_response

SHOP, ACTOR = "11111111-1111-4111-8111-111111111111", "22222222-2222-4222-8222-222222222222"
OTHER_ACTOR = "44444444-4444-4444-8444-444444444444"
QWEN, GPT20, GPT120 = "qwen/qwen3.8-27b", "openai/gpt-oss-20b", "openai/gpt-oss-120b"
TOOLS = [{"type": "function", "function": {"name": "finish", "description": "End.", "parameters": {
    "type": "object", "additionalProperties": False, "required": ["status"],
    "properties": {"status": {"type": "string"}}}}}]
FORMAT = {"type": "json_schema", "json_schema": {"name": "reply", "strict": True, "schema": {
    "type": "object", "additionalProperties": False, "required": ["kind"], "properties": {"kind": {"type": "string"}}}}}


@pytest.fixture
def stub(monkeypatch, tmp_path):
    monkeypatch.setenv("GROQ_API_KEY", "fixture-secret")
    monkeypatch.setenv("QWIKLOG_GROQ_FREE_PLAN_CONFIRMED", "1")
    monkeypatch.setenv("QWIKLOG_GATEWAY_DB", str(tmp_path / "gateway.sqlite"))
    monkeypatch.setenv("QWIKLOG_GROQ_MODEL", QWEN)
    for name in gateway.ROLE_MODEL_ENV.values():
        monkeypatch.delenv(name, raising=False)
    requests = []

    def post(url, *, headers, json, timeout):
        requests.append(json)
        if "tools" in json:
            return tool_response("finish", {"status": "answered"}, tokens=700)
        return httpx.Response(200, json={"usage": {"total_tokens": 700, "prompt_tokens": 600,
                                                   "completion_tokens": 100},
                                         "choices": [{"message": {"content": '{"kind":"x"}'},
                                                      "finish_reason": "stop"}]})

    monkeypatch.setattr(gateway.httpx, "post", post)
    return requests


def step(actor=ACTOR):
    with gateway.trace(SHOP, actor):
        output = gateway.output_cap("ask_step", "", gateway.model_name("ask_step"))
        return gateway.chat("ask_step", [{"role": "system", "content": "S"}, {"role": "user", "content": "Q"}],
                            output, tools=TOOLS)


def reply():
    with gateway.trace(SHOP, ACTOR):
        output = gateway.output_cap("ask_reply", "", gateway.model_name("ask_reply"))
        return gateway.chat("ask_reply", [{"role": "system", "content": "S"}, {"role": "user", "content": "Q"}],
                            output, response_format=FORMAT)


def test_ask_roles_default_to_gpt_oss_20b_and_follow_their_settings(stub, monkeypatch):
    step()
    reply()
    assert [request["model"] for request in stub] == [GPT20, GPT20]     # even though QWIKLOG_GROQ_MODEL is Qwen
    monkeypatch.setenv("QWIKLOG_GROQ_MODEL_ASK_STEP", GPT120)
    monkeypatch.setenv("QWIKLOG_GROQ_MODEL_ASK_REPLY", QWEN)
    step()
    reply()
    assert [request["model"] for request in stub[2:]] == [GPT120, QWEN]
    assert gateway.model_name("entry") == QWEN


@pytest.mark.parametrize(("model", "step_cap", "reply_cap"), [(GPT20, 700, 400), (QWEN, 350, 120)])
def test_ask_caps(stub, monkeypatch, model, step_cap, reply_cap):
    monkeypatch.setenv("QWIKLOG_GROQ_MODEL_ASK_STEP", model)
    monkeypatch.setenv("QWIKLOG_GROQ_MODEL_ASK_REPLY", model)
    step()
    reply()
    assert [request["max_completion_tokens"] for request in stub] == [step_cap, reply_cap]
    assert max(step_cap, reply_cap) <= gateway.OUTPUT_CEILINGS[QWEN]


def test_ask_calls_are_charged_to_the_shop_or_to_research(stub, monkeypatch):
    # Each step reports 3,000 tokens; the shop may spend 2,000 a day (a step reserves under 1,000 before it).
    monkeypatch.setattr(gateway.httpx, "post", lambda url, **kwargs: tool_response("finish", {}, tokens=3000))
    monkeypatch.setenv("QWIKLOG_SHOP_DAILY_TOKENS", "2000")
    monkeypatch.setenv("QWIKLOG_RESEARCH_DAILY_TOKENS", "100000")
    monkeypatch.setenv("QWIKLOG_BUDGET", "research")
    step()
    step()                                                   # research pays: the shop's allowance is untouched
    monkeypatch.delenv("QWIKLOG_BUDGET")
    step()                                                   # now the shop has spent 3,000 of its 2,000
    with pytest.raises(Problem, match="This shop has used today's model allowance"):
        with gateway.trace(SHOP, ACTOR):
            gateway.completion("entry", "S", "words", {"type": "json_object"}, 50)


def test_the_person_rate_counts_every_step(stub, monkeypatch):
    for _ in range(10):
        step()
    with pytest.raises(Problem, match="too many requests") as busy:
        step()
    assert busy.value.status == 429 and busy.value.retry_after > 0
    step(OTHER_ACTOR)                                        # another person in the shop is not held back
