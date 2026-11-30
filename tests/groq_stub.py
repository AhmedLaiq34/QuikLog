"""A stand-in for Groq's chat endpoint, shared by the pytest and browser suites."""
import json

import httpx

URL = "https://api.groq.com/openai/v1/chat/completions"


def chat_response(reply, *, status=200, tokens=680):
    if status != 200:
        return httpx.Response(status, headers={"Retry-After": "60"})
    return httpx.Response(200, json={
        "choices": [{"finish_reason": "stop", "message": {"content": json.dumps(reply, ensure_ascii=False)}}],
        "usage": {"total_tokens": tokens, "prompt_tokens": tokens - 105, "completion_tokens": 105},
    })


def stub_groq(monkeypatch, reply, *, status=200, expected_text=None):
    """Answer every model call with one recorded reply. Returns the request bodies."""
    from qwiklog.ai import gateway

    calls = []
    monkeypatch.setenv("GROQ_API_KEY", "test-only")
    monkeypatch.setenv("QWIKLOG_GROQ_FREE_PLAN_CONFIRMED", "1")

    def post(url, **kwargs):
        assert url == URL
        calls.append(kwargs["json"])
        if expected_text is not None:
            assert kwargs["json"]["messages"][-1] == {"role": "user", "content": expected_text}
        return chat_response(reply, status=status)

    monkeypatch.setattr(gateway.httpx, "post", post)
    return calls
