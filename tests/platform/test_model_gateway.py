"""Quota and audit behavior at the outbound provider boundary."""
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import sqlite3
from uuid import uuid4

import httpx
import pytest

from qwiklog.ai import gateway
from qwiklog.errors import Problem


@pytest.fixture
def store(monkeypatch, tmp_path):
    db = tmp_path / "gateway.sqlite"
    monkeypatch.setenv("GROQ_API_KEY", "fixture-secret")
    monkeypatch.setenv("QWIKLOG_GROQ_FREE_PLAN_CONFIRMED", "1")
    monkeypatch.setenv("QWIKLOG_GATEWAY_DB", str(db))
    monkeypatch.setenv("QWIKLOG_GROQ_MODEL", "openai/gpt-oss-20b")
    return db


SHOP, ACTOR = "11111111-1111-4111-8111-111111111111", "22222222-2222-4222-8222-222222222222"


def interpret(shop=SHOP, actor=ACTOR, role="entry"):
    with gateway.trace(shop, actor):
        return gateway.structured(role, "Return JSON.", "private shop words", {
            "type": "object", "properties": {"kind": {"type": "string"}},
            "required": ["kind"], "additionalProperties": False,
        })


def send(role, words):
    with gateway.trace(SHOP, ACTOR):
        return gateway.structured(role, "System", words, {})


def successful(url, *, headers, json, timeout):
    assert url == gateway.ENDPOINT
    assert headers == {"Authorization": "Bearer fixture-secret"}
    assert json["response_format"]["json_schema"]["strict"]
    return httpx.Response(200, json={"usage": {"total_tokens": 80}, "choices": [
        {"message": {"content": '{"kind":"sale"}'}, "finish_reason": "stop"}
    ]})


def test_atomic_workers_share_minute_budget(store, monkeypatch):
    monkeypatch.setenv("QWIKLOG_GROQ_RPM", "1")
    monkeypatch.setattr(gateway.httpx, "post", successful)

    def worker(_):
        try:
            interpret()
            return 200
        except Problem as err:
            return err.status

    with ThreadPoolExecutor(max_workers=5) as executor:
        codes = sorted(executor.map(worker, range(5)))
    assert codes == [200, 429, 429, 429, 429]
    with sqlite3.connect(store) as db:
        assert db.execute("SELECT tokens FROM calls").fetchall() == [(80,)]


def test_a_refused_call_holds_no_tokens_but_honors_shared_retry_after(store, monkeypatch):
    sent = []

    def limited(*args, **kwargs):
        sent.append(1)
        return httpx.Response(429, headers={"retry-after": "97"})

    monkeypatch.setattr(gateway.httpx, "post", limited)
    for role in ("entry", "question"):
        with pytest.raises(Problem) as err:
            send(role, "hello")
        assert err.value.status == 429
        assert 95 <= err.value.retry_after <= 97
    assert sent == [1]
    with sqlite3.connect(store) as db:
        assert db.execute("SELECT tokens, output FROM calls").fetchall() == [(0, 0)]


def test_audit_correlates_without_text_or_credentials(store, monkeypatch):
    monkeypatch.setattr(gateway.httpx, "post", successful)
    shop, actor, evidence = uuid4(), uuid4(), uuid4()
    with gateway.trace(shop, actor) as trace_id:
        assert gateway.structured("entry", "Return JSON.", "private shop words", {
            "type": "object", "properties": {"kind": {"type": "string"}},
            "required": ["kind"], "additionalProperties": False,
        }) == {"kind": "sale"}
        gateway.audit("report.read", evidence_ids=[str(evidence), "untrusted string"],
                      credential="fixture-secret", text="private shop words")
    with sqlite3.connect(store) as db:
        rows = db.execute("SELECT trace_id,shop_id,actor_id,event,fields FROM events ORDER BY sequence").fetchall()
    assert [row[3] for row in rows] == ["model.request", "model.result", "report.read"]
    assert all(row[:3] == (trace_id, str(shop), str(actor)) for row in rows)
    assert json.loads(rows[-1][-1]) == {"evidence_ids": [str(evidence)]}
    assert all(word not in str(rows) for word in ("fixture-secret", "private shop words", "untrusted string"))


@pytest.mark.parametrize(("name", "value"), [
    ("GROQ_API_KEY", ""), ("QWIKLOG_GROQ_FREE_PLAN_CONFIRMED", "0"),
    ("QWIKLOG_GROQ_MODEL", "unverified"), ("QWIKLOG_GROQ_TPD", "999999"),
])
def test_unusable_or_paid_configuration_stops_before_transport(store, monkeypatch, name, value):
    monkeypatch.setenv(name, value)
    monkeypatch.setattr(gateway.httpx, "post", lambda *args, **kwargs: pytest.fail("unexpected network call"))
    with pytest.raises(Problem) as err:
        interpret()
    assert err.value.status == 503


def test_oversized_input_and_daily_tokens_are_checked_before_transport(store, monkeypatch):
    monkeypatch.setenv("QWIKLOG_GROQ_TPD", "2000")
    monkeypatch.setattr(gateway.httpx, "post", successful)
    with pytest.raises(Problem, match="per-call") as oversized:
        send("entry", "a"*6000)
    assert oversized.value.status == 422
    interpret()
    with sqlite3.connect(store) as db:
        db.execute("UPDATE calls SET started=started-70, tokens=1800")
    with pytest.raises(Problem) as exhausted:
        interpret()
    assert exhausted.value.status == 429 and exhausted.value.retry_after > 86000


def test_successful_call_exhausting_provider_budget_pauses_other_workers(store, monkeypatch):
    def last_allowed(*args, **kwargs):
        response = successful(*args, **kwargs)
        response.headers.update({"x-ratelimit-remaining-requests": "0",
                                 "x-ratelimit-reset-requests": "1m5.3s"})
        return response

    monkeypatch.setattr(gateway.httpx, "post", last_allowed)
    interpret()
    with pytest.raises(Problem) as err:
        interpret()
    assert err.value.status == 429 and 64 <= err.value.retry_after <= 66


def reply(status=200, *, finish="stop", usage=None, message=None):
    def post(url, **kwargs):
        if message:
            return httpx.Response(status, json={"error": {"message": message}})
        return httpx.Response(status, json={
            "usage": usage or {"total_tokens": 700, "prompt_tokens": 560, "completion_tokens": 140},
            "choices": [{"message": {"content": '{"kind":"sale"}'}, "finish_reason": finish}]})
    return post


def test_output_limit_counts_what_was_written_plus_the_next_cap(store, monkeypatch):
    monkeypatch.setenv("QWIKLOG_GROQ_MODEL", "qwen/qwen3.8-27b")
    monkeypatch.setenv("QWIKLOG_GROQ_OTPM", "550")
    monkeypatch.setattr(gateway.httpx, "post", reply())
    for _ in range(3):  # each caps at 268 and writes 140: 0, 140 and 280 written leave room
        interpret()
    with pytest.raises(Problem) as err:
        interpret()  # 420 written and 268 more would not fit
    assert err.value.status == 429
    with sqlite3.connect(store) as db:
        assert db.execute("SELECT DISTINCT tokens, output FROM calls").fetchall() == [(700, 140)]


def test_output_cap_never_exceeds_the_model_limit(store, monkeypatch):
    monkeypatch.setenv("QWIKLOG_GROQ_MODEL", "qwen/qwen3.8-27b")
    monkeypatch.setenv("QWIKLOG_GROQ_OTPM", "100")
    sent = []

    def post(url, **kwargs):
        sent.append(kwargs["json"]["max_completion_tokens"])
        return reply()(url, **kwargs)

    monkeypatch.setattr(gateway.httpx, "post", post)
    interpret()
    assert sent == [100]


@pytest.mark.parametrize("status", [500, 503])
def test_a_retry_works_after_the_provider_fails(store, monkeypatch, status):
    monkeypatch.setattr(gateway.httpx, "post", reply(status, message="upstream failed"))
    monkeypatch.setenv("QWIKLOG_GROQ_TPM", "1000")
    for _ in range(3):  # each holds nothing, so the next is not refused as "quota busy"
        with pytest.raises(Problem) as err:
            interpret()
        assert err.value.status == 503


def test_an_unknown_outcome_keeps_its_reservation(store, monkeypatch):
    def lost(url, **kwargs):
        raise httpx.ReadTimeout("no answer")

    monkeypatch.setattr(gateway.httpx, "post", lost)
    with pytest.raises(Problem, match="could not be reached"):
        interpret()
    with sqlite3.connect(store) as db:
        tokens, output = db.execute("SELECT tokens, output FROM calls").fetchone()
    assert output == 618 and tokens > output


def test_a_request_too_large_for_the_account_says_retrying_will_not_help(store, monkeypatch):
    message = "Request too large for model `qwen` on output tokens per minute (OTPM): Limit 1000, Requested 1024."
    monkeypatch.setattr(gateway.httpx, "post", reply(429, message=message))
    for _ in range(2):  # no cooldown: the second attempt reaches the provider too
        with pytest.raises(Problem, match="will not help") as err:
            interpret()
        assert err.value.status == 503


def test_a_cut_off_reply_asks_for_a_smaller_entry(store, monkeypatch):
    monkeypatch.setattr(gateway.httpx, "post", reply(finish="length"))
    with pytest.raises(Problem, match="Split it") as err:
        interpret()
    assert err.value.status == 422


def test_an_older_store_gains_the_output_column(store, monkeypatch):
    with sqlite3.connect(store) as db:
        db.execute("CREATE TABLE calls (id TEXT PRIMARY KEY, model TEXT NOT NULL, started REAL NOT NULL,"
                   " tokens INTEGER NOT NULL)")
    monkeypatch.setattr(gateway.httpx, "post", successful)
    assert interpret() == {"kind": "sale"}


def test_the_output_cap_covers_the_measured_replies_with_room_to_spare():
    """Every saved live reply fits well inside the cap its words would get today."""
    root = Path(__file__).resolve().parents[2] / "evals"
    for suite, role in (("entry", "entry"), ("ask-legacy", "question")):
        cases = root / "entry" / "dev.jsonl" if suite == "entry" else root / "ask" / "legacy-dev.jsonl"
        words = {case["id"]: case["text"] for case in map(json.loads, cases.open(encoding="utf-8"))}
        for item in map(json.loads, (root / "replies" / f"{suite}-dev.jsonl").open(encoding="utf-8")):
            cap = gateway.output_cap(role, words[item["id"]], gateway.DEFAULT_MODEL)
            assert item["completion_tokens"] * 1.2 <= cap, item["id"]


@pytest.mark.parametrize(("model", "role", "words", "cap"), [
    ("qwen/qwen3.8-27b", "question", "x" * 50, 120),
    ("qwen/qwen3.8-27b", "entry", "do chai aur doodh", 250 + 17 + 80),
    ("qwen/qwen3.8-27b", "review", "do chai aur doodh", 190),
    ("qwen/qwen3.8-27b", "entry", "x" * 4000, 1000),
    ("qwen/qwen3.8-27b", "review", "x" * 4000, 190),
    ("openai/gpt-oss-20b", "question", "x" * 50, 400),
    ("openai/gpt-oss-120b", "entry", "doodh", 605),
    ("openai/gpt-oss-120b", "review", "doodh", 540),
    ("openai/gpt-oss-120b", "entry", "x" * 4000, 1000),
])
def test_each_model_gets_its_own_reply_limit(model, role, words, cap):
    assert gateway.output_cap(role, words, model) == cap


@pytest.mark.parametrize(("model", "role", "sent_cap"), [
    ("qwen/qwen3.8-27b", "numbers", 70), ("openai/gpt-oss-20b", "numbers", 420),
    ("qwen/qwen3.8-27b", "entry", 268), ("openai/gpt-oss-20b", "entry", 618),
    ("openai/gpt-oss-20b", "review", 540),
])
def test_the_limit_sent_to_groq_suits_the_model(store, monkeypatch, model, role, sent_cap):
    monkeypatch.setenv("QWIKLOG_GROQ_MODEL", model)
    sent = []

    def post(url, **kwargs):
        sent.append(kwargs["json"]["max_completion_tokens"])
        return reply()(url, **kwargs)

    monkeypatch.setattr(gateway.httpx, "post", post)
    if role == "numbers":
        with gateway.trace(SHOP, ACTOR):
            gateway.completion(role, "System", "words", {"type": "json_object"}, 70)
    else:
        interpret(role=role)
    assert sent == [sent_cap]


def test_a_recorded_call_carries_its_tokens_and_latency(store, monkeypatch):
    monkeypatch.setattr(gateway.httpx, "post", successful)
    with gateway.record() as exchange:
        interpret()
        assert exchange["tokens"] == 80 and exchange["latency_ms"] >= 0
        monkeypatch.setattr(gateway.httpx, "post", reply(500, message="upstream failed"))
        with pytest.raises(Problem):
            interpret()
    assert "tokens" not in exchange and exchange["latency_ms"] >= 0


OTHER_SHOP, OTHER_ACTOR = "33333333-3333-4333-8333-333333333333", "44444444-4444-4444-8444-444444444444"


def test_a_shop_over_its_allowance_is_refused_while_another_still_works(store, monkeypatch):
    monkeypatch.setenv("QWIKLOG_SHOP_DAILY_TOKENS", "900")
    monkeypatch.setattr(gateway.httpx, "post", reply())  # each call uses 700 tokens
    interpret()
    with pytest.raises(Problem, match="This shop has used today's model allowance") as err:
        interpret()
    assert err.value.status == 429 and err.value.retry_after > 86000
    assert interpret(OTHER_SHOP, OTHER_ACTOR) == {"kind": "sale"}


def test_one_person_cannot_send_faster_than_their_rate(store, monkeypatch):
    monkeypatch.setenv("QWIKLOG_ACTOR_RPM", "2")
    monkeypatch.setattr(gateway.httpx, "post", successful)
    interpret()
    interpret()
    with pytest.raises(Problem, match="too many requests") as err:
        interpret()
    assert err.value.status == 429 and 55 <= err.value.retry_after <= 61
    assert interpret(actor=OTHER_ACTOR) == {"kind": "sale"}


@pytest.mark.parametrize("how", ["research role", "evaluation setting"])
def test_research_has_its_own_budget_and_cannot_use_up_the_shops(store, monkeypatch, how):
    monkeypatch.setenv("QWIKLOG_RESEARCH_DAILY_TOKENS", "800")
    monkeypatch.setenv("QWIKLOG_SHOP_DAILY_TOKENS", "2000")
    monkeypatch.setattr(gateway.httpx, "post", reply())

    def research():
        if how == "research role":
            return gateway.completion("research", "System", "words", {"type": "json_object"}, 100)
        monkeypatch.setenv("QWIKLOG_BUDGET", "research")
        try:
            return interpret(actor=OTHER_ACTOR)
        finally:
            monkeypatch.delenv("QWIKLOG_BUDGET")

    research()
    with pytest.raises(Problem, match="research and evaluation allowance"):
        research()
    interpret()  # the shop is untouched by research spending
    interpret()


@pytest.mark.parametrize("role", ["entry", "question", "review", "ask_step", "ask_reply"])
@pytest.mark.parametrize("shop", [None, "not-a-shop"])
def test_a_shop_call_without_a_shop_is_refused(store, monkeypatch, role, shop):
    monkeypatch.setattr(gateway.httpx, "post", lambda *a, **k: pytest.fail("unexpected network call"))
    with pytest.raises(Problem, match="does not name its shop"):
        if shop is None:
            gateway.structured(role, "System", "words", {})
        else:
            interpret(shop, ACTOR, role)


@pytest.mark.parametrize(("name", "value"), [
    ("QWIKLOG_SHOP_DAILY_TOKENS", "0"), ("QWIKLOG_ACTOR_RPM", "many"),
    ("QWIKLOG_RESEARCH_DAILY_TOKENS", "-5"), ("QWIKLOG_BUDGET", "free"),
])
def test_a_bad_allowance_setting_stops_before_transport(store, monkeypatch, name, value):
    monkeypatch.setenv(name, value)
    monkeypatch.setattr(gateway.httpx, "post", lambda *a, **k: pytest.fail("unexpected network call"))
    with pytest.raises(Problem) as err:
        interpret()
    assert err.value.status == 503
