"""A stand-in for Groq's chat endpoint, shared by the pytest and browser suites."""
import json
from pathlib import Path

import httpx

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


def stub_groq(monkeypatch, reply=None, *, status=200, expected_text=None):
    """Answer model calls. `reply` is one reply, or a function of the words; the default is the
    recorded reply for the words, and a sentence with none fails. Returns the request bodies."""
    if reply is None:
        reply = recorded_replies().__getitem__
    from qwiklog.ai import gateway

    calls = []
    monkeypatch.setenv("GROQ_API_KEY", "test-only")
    monkeypatch.setenv("QWIKLOG_GROQ_FREE_PLAN_CONFIRMED", "1")

    def post(url, **kwargs):
        assert url == URL
        assert kwargs["headers"] == {"Authorization": "Bearer test-only"}  # the configured key, unchanged
        calls.append(kwargs["json"])
        if expected_text is not None:
            assert kwargs["json"]["messages"][-1] == {"role": "user", "content": expected_text}
        answer = reply(kwargs["json"]["messages"][-1]["content"]) if callable(reply) else reply
        return chat_response(answer, status=status)

    monkeypatch.setattr(gateway.httpx, "post", post)
    return calls
