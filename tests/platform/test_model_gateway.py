"""Quota and audit behavior at the outbound provider boundary."""
from concurrent.futures import ThreadPoolExecutor
import json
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


def interpret():
    return gateway.structured("entry", "Return JSON.", "private shop words", {
        "type": "object", "properties": {"kind": {"type": "string"}},
        "required": ["kind"], "additionalProperties": False,
    })


def successful(url, *, headers, json, timeout):
    assert url == gateway.ENDPOINT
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


def test_failure_keeps_budget_and_honors_shared_retry_after(store, monkeypatch):
    sent = []

    def limited(*args, **kwargs):
        sent.append(1)
        return httpx.Response(429, headers={"retry-after": "97"})

    monkeypatch.setattr(gateway.httpx, "post", limited)
    for role in ("entry", "question"):
        with pytest.raises(Problem) as err:
            gateway.structured(role, "System", "hello", {})
        assert err.value.status == 429
        assert 95 <= err.value.retry_after <= 97
    assert sent == [1]
    with sqlite3.connect(store) as db:
        assert db.execute("SELECT tokens FROM calls").fetchone()[0] >= 1024


def test_audit_correlates_without_text_or_credentials(store, monkeypatch):
    monkeypatch.setattr(gateway.httpx, "post", successful)
    shop, actor, evidence = uuid4(), uuid4(), uuid4()
    with gateway.trace(shop, actor) as trace_id:
        assert interpret() == {"kind": "sale"}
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
        gateway.structured("entry", "System", "a"*3000, {})
    assert oversized.value.status == 422
    interpret()
    with sqlite3.connect(store) as db:
        db.execute("UPDATE calls SET started=started-70, tokens=1100")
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
