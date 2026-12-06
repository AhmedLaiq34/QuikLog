"""A scripted stand-in for Groq in the Ask agent tests (Phase 4 plan, section 11.3).

`script(monkeypatch, steps)` answers each model call with the next step. It stubs `gateway.httpx.post`, as
`tests/groq_stub.py` does, so the gateway, its quota store and the audit really run. A step is:

- `call("balance", {"party": "r1"})`: one tool call;
- `refused("tool_use_failed")`: Groq's 400 for an invalid reply;
- `text("...")`: a message with no tool call;
- `calls(call(...), call(...))`: two tool calls in one message;
- `raw("finish", "{not json")`: a call whose arguments are the given text;
- `limited(seconds)`: a 429 with that Retry-After.

A reply call (role `ask_reply`, with a response_format) takes the next step when it is `say("...")` or
`refused(...)`; otherwise it gets a default reply that places every label it was given, so a test that is not
about the reply need not script one.
"""

import json

import httpx

from qwiklog.ai import gateway

SHOP, ACTOR = "11111111-1111-4111-8111-111111111111", "22222222-2222-4222-8222-222222222222"
TOKENS = 1         # tiny, so the local minute allowance never decides a test by accident


def _message(content, tool_calls):
    finish = "tool_calls" if tool_calls else "stop"
    return httpx.Response(200, json={
        "choices": [{"finish_reason": finish, "message": {"role": "assistant", "content": content,
                                                          "tool_calls": tool_calls or None}}],
        "usage": {"total_tokens": TOKENS, "prompt_tokens": 0, "completion_tokens": TOKENS}})


def _tool_call(number, name, arguments):
    text = arguments if isinstance(arguments, str) else json.dumps(arguments, ensure_ascii=False)
    return {"id": f"call_{number}", "type": "function", "function": {"name": name, "arguments": text}}


def call(name, arguments):
    return ("calls", [(name, arguments)])


def calls(*steps):
    return ("calls", [pair for _, pairs in steps for pair in pairs])


def raw(name, text):
    return ("calls", [(name, text)])


def text(words):
    return ("text", words)


def refused(code):
    return ("refused", code)


def limited(seconds):
    return ("limited", seconds)


def say(words):
    return ("say", words)


def _default_reply(request):
    material = request["messages"][1]["content"]
    labels = [line.split(":", 1)[0] for line in material.splitlines() if line.startswith("{")]
    return "Jawab: " + " ".join(labels) if labels else "Maaf kijiye, yeh nahin bata sakte."


def _json_reply(words):
    return httpx.Response(200, json={
        "choices": [{"finish_reason": "stop", "message": {"role": "assistant",
                                                          "content": json.dumps({"reply": words}, ensure_ascii=False)}}],
        "usage": {"total_tokens": TOKENS, "prompt_tokens": 0, "completion_tokens": TOKENS}})


def aslam_balance():
    """The agent finds Aslam, reads his balance and answers with it (the system tests' Ask question)."""
    return [call("find_records", {"kind": "party", "search_words": ["Aslam"]}), call("balance", {"party": "r1"}),
            call("finish", {"status": "answered", "figures": ["f1"]})]


def script(monkeypatch, steps):
    """Answer model calls from `steps` in order. Returns the request bodies sent."""
    queue, requests = list(steps), []
    monkeypatch.setenv("GROQ_API_KEY", "test-only")
    monkeypatch.setenv("QWIKLOG_GROQ_FREE_PLAN_CONFIRMED", "1")
    monkeypatch.setenv("QWIKLOG_ACTOR_RPM", "30")      # a test asks several questions within a minute

    def post(url, *, headers, json, timeout):
        requests.append(json)
        if "response_format" in json and not (queue and queue[0][0] in ("say", "refused")):
            return _json_reply(_default_reply(json))
        assert queue, "the agent made more model calls than the script has steps"
        kind, value = queue.pop(0)
        if kind == "say":
            return _json_reply(value)
        if kind == "refused":
            return httpx.Response(400, json={"error": {"message": "refused", "type": "invalid_request_error",
                                                       "code": value}})
        if kind == "limited":
            return httpx.Response(429, headers={"Retry-After": str(value)}, json={"error": {"message": "slow"}})
        if kind == "text":
            return _message(value, [])
        return _message(None, [_tool_call(len(requests) * 10 + i, name, args) for i, (name, args) in
                               enumerate(value)])

    monkeypatch.setattr(gateway.httpx, "post", post)
    return requests
