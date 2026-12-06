"""A model per role (Task G, G2): each role may run on its own model, and nothing changes for anyone who sets
nothing. Offline: Groq is stubbed."""
import json
import sqlite3
from types import SimpleNamespace

import httpx
import pytest

from qwiklog.ai import gateway
from qwiklog.capture import graph
from qwiklog.errors import Problem

SHOP, ACTOR = "11111111-1111-4111-8111-111111111111", "22222222-2222-4222-8222-222222222222"
QWEN, GPT20, GPT120, SAFEGUARD = ("qwen/qwen3.8-27b", "openai/gpt-oss-20b", "openai/gpt-oss-120b",
                                  "openai/gpt-oss-safeguard-20b")
G2_ROLES = ("entry", "numbers", "review", "question", "research", "clarify")


@pytest.fixture
def store(monkeypatch, tmp_path):
    db = tmp_path / "gateway.sqlite"
    monkeypatch.setenv("GROQ_API_KEY", "fixture-secret")
    monkeypatch.setenv("QWIKLOG_GROQ_FREE_PLAN_CONFIRMED", "1")
    monkeypatch.setenv("QWIKLOG_GATEWAY_DB", str(db))
    monkeypatch.delenv("QWIKLOG_GROQ_MODEL", raising=False)
    for name in gateway.ROLE_MODEL_ENV.values():
        monkeypatch.delenv(name, raising=False)
    return db


@pytest.fixture
def sent(monkeypatch):
    requests = []

    def post(url, *, headers, json, timeout):
        requests.append(json)
        return httpx.Response(200, json={"usage": {"total_tokens": 80, "prompt_tokens": 60, "completion_tokens": 20},
                                         "choices": [{"message": {"content": '{"kind":"sale"}'},
                                                      "finish_reason": "stop"}]})

    monkeypatch.setattr(gateway.httpx, "post", post)
    return requests


def call(role):
    with gateway.trace(SHOP, ACTOR):
        return gateway.completion(role, "Return JSON.", "words", {"type": "json_object"}, 50)


@pytest.mark.parametrize("role", G2_ROLES)
def test_each_role_resolves_its_own_model(store, sent, monkeypatch, role):
    call(role)
    assert sent[-1]["model"] == QWEN                                   # nothing set: Qwen
    monkeypatch.setenv("QWIKLOG_GROQ_MODEL", GPT120)
    call(role)
    assert sent[-1]["model"] == GPT120                                 # the global setting
    monkeypatch.setenv(gateway.ROLE_MODEL_ENV[role], GPT20)
    call(role)
    assert sent[-1]["model"] == GPT20                                  # the role's own setting wins
    others = [other for other in G2_ROLES if other != role]
    assert all(gateway.model_name(other) == GPT120 for other in others)


def test_unknown_role_fails(store, sent):
    with pytest.raises(ValueError):
        call("nope")
    with pytest.raises(ValueError):
        gateway.model_name("nope")
    assert sent == []


def test_model_outside_the_list_is_refused(store, sent, monkeypatch):
    monkeypatch.setenv("QWIKLOG_GROQ_MODEL_REVIEW", "llama-3.3-70b-versatile")
    with pytest.raises(Problem) as refused:
        call("review")
    assert refused.value.status == 503 and sent == []
    call("entry")                                                      # the other roles still work
    assert sent[-1]["model"] == QWEN


def rows(store):
    with sqlite3.connect(store) as db:
        calls = db.execute("SELECT model, tokens, output, charge FROM calls ORDER BY started").fetchall()
        events = [(event, json.loads(fields)) for event, fields in
                  db.execute("SELECT event, fields FROM events ORDER BY sequence")]
    return calls, events


def test_quota_and_audit_unchanged_for_entry(store, sent, monkeypatch):
    call("entry")
    calls, events = rows(store)
    assert calls == [(QWEN, 80, 20, "product")]
    request = next(fields for event, fields in events if event == "model.request")
    result = next(fields for event, fields in events if event == "model.result")
    assert request["role"] == "entry" and request["model"] == QWEN
    assert {key: result[key] for key in ("model", "role", "http_status", "tokens", "status")} == {
        "model": QWEN, "role": "entry", "http_status": 200, "tokens": 80, "status": "ok"}
    # The prompt version names the model: the same words on another model log another version.
    monkeypatch.setenv("QWIKLOG_GROQ_MODEL_ENTRY", GPT20)
    call("entry")
    _, events = rows(store)
    versions = [fields["prompt_version"] for event, fields in events if event == "model.result"]
    assert len(set(versions)) == 2


def test_roles_on_different_models_count_separately(store, sent, monkeypatch):
    monkeypatch.setenv("QWIKLOG_GROQ_MODEL_REVIEW", GPT120)
    monkeypatch.setenv("QWIKLOG_GROQ_OTPM", "60")          # Qwen may write 60 output tokens a minute here
    call("entry")                                           # Qwen: a cap of 50 within its 60
    call("review")                                          # gpt-oss: not counted against Qwen's output limit
    calls, _ = rows(store)
    assert [row[0] for row in calls] == [QWEN, GPT120]
    with pytest.raises(Problem) as busy:
        call("entry")                                       # Qwen's own output minute is now spent
    assert busy.value.status == 429


def test_output_cap_per_role_model():
    assert gateway.output_cap("clarify", "words", GPT20) == 120 + 280
    assert gateway.output_cap("clarify", "words", QWEN) == 120
    assert gateway.output_cap("question", "words", QWEN) == 120
    assert gateway.output_cap("review", "words", GPT20, 2) == min(1000, 120 + 140 + 350)


def test_role_default_starts_empty_and_safeguard_is_allowed(store, sent, monkeypatch):
    assert not set(gateway.ROLE_DEFAULT) & set(G2_ROLES)           # G4a gives the Ask roles theirs
    assert SAFEGUARD in gateway.MODELS
    monkeypatch.setenv("QWIKLOG_GROQ_MODEL_REVIEW", SAFEGUARD)
    call("review")
    assert sent[-1]["model"] == SAFEGUARD


@pytest.mark.parametrize(("entry", "review", "refused"), [
    (None, None, True), (GPT20, None, True), (None, GPT20, True), (GPT20, GPT120, False)])
def test_the_four_item_limit_follows_the_entry_and_review_models(monkeypatch, entry, review, refused):
    monkeypatch.delenv("QWIKLOG_GROQ_MODEL", raising=False)
    for name, value in (("QWIKLOG_GROQ_MODEL_ENTRY", entry), ("QWIKLOG_GROQ_MODEL_REVIEW", review)):
        if value:
            monkeypatch.setenv(name, value)
        else:
            monkeypatch.delenv(name, raising=False)
    reading = SimpleNamespace(lines=[object()] * (graph.MAX_ITEMS + 1), model_dump=lambda: {})
    monkeypatch.setattr(graph.provider, "read", lambda text: reading)
    state = {"steps": [], "text": "five things"}
    if refused:
        with pytest.raises(Problem) as split:
            graph._read(state)
        assert split.value.status == 422
    else:
        assert graph._read(state) == {"reading": reading}
