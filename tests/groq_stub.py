"""A stand-in for Groq's chat endpoint, shared by the pytest and browser suites."""
import json
from pathlib import Path

import httpx

from evals.run import agree

URL = "https://api.groq.com/openai/v1/chat/completions"


def chat_response(reply, *, status=200, tokens=680):
    if status != 200:
        return httpx.Response(status, headers={"Retry-After": "60"})
    return httpx.Response(200, json={
        "choices": [{"finish_reason": "stop", "message": {"content": json.dumps(reply, ensure_ascii=False)}}],
        "usage": {"total_tokens": tokens, "prompt_tokens": tokens - 105, "completion_tokens": 105},
    })


def recorded_replies():
    """Shop sentences and the model reply recorded or written for each (tests/replies.json)."""
    return json.loads(Path(__file__).with_name("replies.json").read_text(encoding="utf-8"))


def tool_response(name, arguments, *, tokens=3616, call_id="call_1"):
    """Groq's reply to a tool step (shape recorded in the Ask lab): finish_reason tool_calls and no content."""
    return httpx.Response(200, json={
        "choices": [{"finish_reason": "tool_calls", "message": {"role": "assistant", "content": None, "tool_calls": [
            {"id": call_id, "type": "function",
             "function": {"name": name, "arguments": json.dumps(arguments, ensure_ascii=False)}}]}}],
        "usage": {"total_tokens": tokens, "prompt_tokens": tokens - 57, "completion_tokens": 57},
    })


def role_of(request):
    """Which call this is, by the name of its reply schema: entry, amounts, review or question; a request with
    tools and no response_format is an Ask step."""
    if "tools" in request and "response_format" not in request:
        return "ask_step"
    if request["response_format"]["type"] == "json_schema":
        return request["response_format"]["json_schema"]["name"]
    # Qwen's JSON-object mode: the schema is in the instructions, so tell the role by its fields.
    schema = request["messages"][0]["content"].split("exactly:\n", 1)[1].split("\n\nYour previous reply", 1)[0]
    fields = json.loads(schema)["properties"]
    return next(role for role, field in (("amounts", "amounts"), ("question", "operation"),
                                         ("review", "missed"), ("entry", "issues")) if field in fields)


def stub_groq(monkeypatch, reply=None, *, status=200, expected_text=None, review=agree):
    """Answer model calls. `reply` is one reply, or a function of the words; the default is the
    recorded reply for the words, and a sentence with none fails. The number reader always answers
    with its recorded reply, and the review with `review` (a reply, or a function of what it was
    sent; by default it agrees). Returns the request bodies."""
    recorded = recorded_replies()
    if reply is None:
        reply = recorded.__getitem__
    from qwiklog.ai import gateway

    calls = []
    monkeypatch.setenv("GROQ_API_KEY", "test-only")
    monkeypatch.setenv("QWIKLOG_GROQ_FREE_PLAN_CONFIRMED", "1")

    def post(url, **kwargs):
        assert url == URL
        assert kwargs["headers"] == {"Authorization": "Bearer test-only"}  # the configured key, unchanged
        calls.append(kwargs["json"])
        content, role = kwargs["json"]["messages"][-1]["content"], role_of(kwargs["json"])
        source = review if role == "review" else recorded.__getitem__ if role == "amounts" else reply
        if expected_text is not None and role in ("entry", "question"):
            assert kwargs["json"]["messages"][-1] == {"role": "user", "content": expected_text}
        if status != 200:
            return chat_response(None, status=status)
        return chat_response(source(content) if callable(source) else source, status=status)

    monkeypatch.setattr(gateway.httpx, "post", post)
    return calls
