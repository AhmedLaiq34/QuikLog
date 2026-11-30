"""Every entry and question, including failures, can be reconstructed from PostgreSQL."""
import hashlib
import os
import sqlite3
from uuid import uuid4

import psycopg
import pytest
from psycopg.rows import dict_row

from qwiklog.platform import manage
from qwiklog.platform.db import session
from tests.groq_stub import stub_groq

pytestmark = pytest.mark.anyio

WORDS = "Aslam ko 2 bottle doodh becha 150 rupay each, sab udhaar"
REPLY = {
    "kind": {"value": "sale", "source": "becha"},
    "lines": [{"product": "doodh", "unit": "bottle", "quantity": {"value": "2", "source": "2"},
               "unit_price_paisa": {"value": 15000, "source": "150 rupay each"}}],
    "party": "Aslam", "paid_paisa": {"value": 0, "source": "sab udhaar"}, "discount_paisa": None, "issues": [],
}
BALANCE = "Aslam se abhi kitne paise lene hain?"
PLAN = {"operation": "receivable", "entity": "Aslam", "period": "abhi", "unit": None, "whole_shop": False}


@pytest.fixture
def groq(client, monkeypatch):
    monkeypatch.setenv("QWIKLOG_CAPTURE_MODE", "groq")
    monkeypatch.setenv("QWIKLOG_QUERY_MODE", "groq")
    return lambda reply, **options: stub_groq(monkeypatch, reply, **options)


def token_of(client):
    return client.headers["Authorization"].removeprefix("Bearer ")


def rows(client, query):
    """Read as the shop itself, through the same row-level security the API uses."""
    with session(token_of(client), capability="audit.write") as (conn, shop, _):
        return conn.execute(query).fetchall()


async def test_an_entry_is_reconstructed_by_one_query(client, groq):
    groq(REPLY)
    draft = (await client.post("/api/drafts", json={"text": WORDS})).json()
    record, = rows(client, "SELECT * FROM interpretations")
    assert (record["workflow"], record["status"], record["mode"], record["input_text"]) == ("entry", "ok", "groq", WORDS)
    assert record["model"] and len(record["prompt_hash"]) == len(record["schema_hash"]) == 64
    assert record["code_version"] and '"becha"' in record["raw_output"]
    assert str(record["draft_id"]) == draft["id"]
    assert record["parsed"]["paid_paisa"] == 0 and record["issues"] == draft["issues"]
    assert record["completed_at"] >= record["created_at"]


@pytest.mark.parametrize(("reply", "status", "http"), [
    ({"unexpected": "shape"}, 200, 502),  # the schema is broken
    ({}, 429, 429),  # quota refused by Groq
    ({}, 500, 503),
])
async def test_a_failed_entry_keeps_the_words(client, groq, reply, status, http):
    groq(reply, status=status)
    assert (await client.post("/api/drafts", json={"text": WORDS})).status_code == http
    record, = rows(client, "SELECT * FROM interpretations")
    assert (record["status"], record["input_text"], record["draft_id"]) == ("failed", WORDS, None)
    assert record["error"] and record["model"]
    if reply:
        assert "unexpected" in record["raw_output"]


async def test_an_entry_without_a_key_keeps_the_words(client, monkeypatch):
    monkeypatch.setenv("QWIKLOG_CAPTURE_MODE", "groq")
    assert (await client.post("/api/drafts", json={"text": WORDS})).status_code == 503
    record, = rows(client, "SELECT * FROM interpretations")
    assert (record["status"], record["input_text"], record["model"]) == ("failed", WORDS, None)


async def test_a_question_and_its_follow_up_form_a_chain(client, groq):
    (await client.post("/api/parties", json={"name": "Aslam Ali", "role": "customer", "aliases": ["Aslam"]})
     ).raise_for_status()
    groq(PLAN)
    offered = (await client.post("/api/ask", json={"question": BALANCE})).json()
    chosen = offered["choices"][0]["id"]
    answer = (await client.post("/api/ask", json={
        "question": BALANCE, "selection": chosen, "continuation": offered["continuation"]})).json()
    first, second = rows(client, "SELECT * FROM questions ORDER BY created_at")
    assert (first["text"], first["disposition"], first["previous_id"]) == (BALANCE, "clarify", None)
    assert first["plan"]["model"] == PLAN
    assert second["previous_id"] == first["id"] and str(second["selection"]) == chosen
    assert second["disposition"] == answer["status"] == "answered"
    assert second["sql_text"].startswith("SELECT") and second["params"]["entity"] == chosen
    assert second["evidence_ids"] == answer["evidence"] and second["answer"] == answer["answer"]
    # Choosing a record calls no model, so only the first turn has an interpretation.
    call, = rows(client, "SELECT * FROM interpretations")
    assert (call["workflow"], call["question_id"], call["input_text"]) == ("question", first["id"], BALANCE)
    assert call["raw_output"] and call["prompt_hash"]


async def test_a_failed_question_is_kept(client, groq):
    groq({}, status=500)
    assert (await client.post("/api/ask", json={"question": BALANCE})).status_code == 503
    turn, = rows(client, "SELECT * FROM questions")
    assert (turn["text"], turn["disposition"]) == (BALANCE, "failed") and turn["error"]
    stale = {"question": BALANCE, "reply": "x", "continuation": "forged.token"}
    assert (await client.post("/api/ask", json=stale)).status_code == 409
    assert len(rows(client, "SELECT * FROM questions")) == 2


async def test_records_are_private_to_the_shop_and_written_once(client, groq):
    groq(REPLY)
    await client.post("/api/drafts", json={"text": WORDS})
    other = uuid4().hex
    with psycopg.connect(os.environ["QWIKLOG_MIGRATOR_DSN"]) as conn:
        shop = uuid4()
        conn.execute("INSERT INTO shops (id, name) VALUES (%s, 'Other')", (shop,))
        conn.execute("INSERT INTO shop_credentials (token_hash, shop_id, actor_id) VALUES (%s, %s, %s)",
                     (hashlib.sha256(other.encode()).hexdigest(), shop, uuid4()))
    with session(other, capability="audit.write") as (conn, _, _):
        assert conn.execute("SELECT * FROM interpretations").fetchall() == []
    for change in ("UPDATE interpretations SET status = 'failed'", "DELETE FROM interpretations",
                   "UPDATE interpretations SET input_text = 'x'"):
        with pytest.raises(psycopg.Error), session(token_of(client), capability="audit.write") as (conn, _, _):
            conn.execute(change)
    with pytest.raises(psycopg.errors.InsufficientPrivilege), session(token_of(client), readonly=True) as (conn, _, _):
        conn.execute("SELECT * FROM interpretations")


async def test_the_gateway_log_holds_no_shop_words(client, groq):
    groq(REPLY)
    await client.post("/api/drafts", json={"text": WORDS})
    with sqlite3.connect(os.environ["QWIKLOG_GATEWAY_DB"]) as log:
        text = "\n".join(str(row) for table in ("events", "calls") for row in log.execute(f"SELECT * FROM {table}"))
    assert "model.result" in text
    for private in ("Aslam", "doodh", "becha"):
        assert private not in text


async def test_retention_clears_only_old_raw_replies(client, groq):
    groq(REPLY)
    await client.post("/api/drafts", json={"text": WORDS})
    await client.post("/api/drafts", json={"text": WORDS})
    with psycopg.connect(os.environ["QWIKLOG_MIGRATOR_DSN"], row_factory=dict_row) as conn:
        old, new = [r["id"] for r in rows(client, "SELECT id FROM interpretations ORDER BY created_at")]
        conn.execute("UPDATE interpretations SET created_at = now() - interval '181 days' WHERE id = %s", (old,))
        manage.purge_audit(conn, 180)
    after = {r["id"]: r for r in rows(client, "SELECT * FROM interpretations")}
    assert after[old]["raw_output"] is None and after[old]["input_text"] == WORDS
    assert after[new]["raw_output"]
