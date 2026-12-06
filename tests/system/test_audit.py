"""Every entry and question, including failures, can be reconstructed from PostgreSQL."""
import hashlib
import os
import sqlite3
from uuid import uuid4

import psycopg
import pytest
from psycopg.rows import dict_row

from qwiklog.ai import audit
from qwiklog.platform import manage
from qwiklog.platform.db import session
from tests.groq_stub import stub_groq
from tests.ask.scripted import call, limited, script

pytestmark = pytest.mark.anyio

WORDS = "Aslam ko 2 bottle doodh becha 150 rupay each, sab udhaar"
REPLY = {
    "kind": {"value": "sale", "source": "becha"},
    "lines": [{"product": "doodh", "terms": ["doodh", "milk"], "unit": "bottle",
               "quantity": {"value": "2", "source": "2", "written": "digits"},
               "unit_price_paisa": {"value": 15000, "source": "150 rupay each", "written": "digits"}}],
    "party": "Aslam", "party_terms": ["Aslam"],
    "paid_paisa": {"value": 0, "source": "sab udhaar", "written": "words"}, "discount_paisa": None, "issues": [],
}
BALANCE = "Aslam se abhi kitne paise lene hain?"
PLAN = {"operation": "receivable", "entity": "Aslam", "period": "abhi", "unit": None, "whole_shop": False}


@pytest.fixture
def groq(client, monkeypatch):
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


async def test_an_entry_without_a_key_keeps_the_words(client):
    assert (await client.post("/api/drafts", json={"text": WORDS})).status_code == 503
    record, = rows(client, "SELECT * FROM interpretations")
    assert (record["status"], record["input_text"], record["model"]) == ("failed", WORDS, None)


async def test_a_question_and_its_follow_up_form_a_chain(client, monkeypatch):
    (await client.post("/api/parties", json={"name": "Aslam Ali", "role": "customer", "aliases": ["Aslam"]})
     ).raise_for_status()
    script(monkeypatch, [call("find_records", {"kind": "party", "search_words": ["Aslam"]}),
                         call("finish", {"status": "clarify", "clarify_question": "Kaun sa Aslam?",
                                         "options": ["r1", "r2"]}),
                         call("balance", {"party": "r1"}),
                         call("finish", {"status": "answered", "figures": ["f1"]})])
    offered = (await client.post("/api/ask", json={"question": BALANCE})).json()
    assert offered["status"] == "clarify", offered
    choice = offered["options"][0]
    answer = (await client.post("/api/ask", json={
        "question": choice["name"], "selection": choice["label"], "continuation": offered["continuation"]})).json()
    first, second = rows(client, "SELECT * FROM questions ORDER BY created_at")
    assert (first["text"], first["disposition"], first["previous_id"]) == (BALANCE, "clarify", None)
    assert second["previous_id"] == first["id"] and second["selection"] is not None
    assert second["disposition"] == answer["status"] == "answered"
    assert second["answer"] == answer["reply"]
    # Each turn is one interpretation.
    calls = rows(client, "SELECT * FROM interpretations ORDER BY created_at")
    assert [(c["workflow"], c["question_id"]) for c in calls] == [("question", first["id"]), ("question", second["id"])]


async def test_a_failed_question_is_kept(client, monkeypatch):
    script(monkeypatch, [limited(3600)])
    assert (await client.post("/api/ask", json={"question": BALANCE})).status_code == 429
    turn, = rows(client, "SELECT * FROM questions")
    assert (turn["text"], turn["disposition"]) == (BALANCE, "failed") and turn["error"]
    stale = {"question": BALANCE, "continuation": "forged.token"}
    assert (await client.post("/api/ask", json=stale)).status_code == 409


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


STEPS = [
    {"node": "read", "input": WORDS, "model": "qwen/qwen3.8-27b", "prompt_hash": "a" * 64, "schema_hash": "b" * 64,
     "raw_output": '{"kind": "sale"}', "parsed": {"kind": "sale"}, "tokens": 900, "latency_ms": 640,
     "status": "ok", "error": None},
    {"node": "lookup", "input": None, "model": None, "prompt_hash": None, "schema_hash": None, "raw_output": None,
     "parsed": [[{"name": "دودھ", "exact": True}]], "tokens": None, "latency_ms": 3, "status": "ok", "error": None},
]


def steps_of(token):
    with session(token, capability="audit.write") as (conn, _, _):
        return conn.execute(
            "SELECT s.* FROM interpretations i JOIN interpretation_steps s"
            " ON (s.shop_id, s.interpretation_id) = (i.shop_id, i.id) ORDER BY i.created_at, s.step_no").fetchall()


async def test_every_step_of_an_entry_is_reconstructed(client):
    with audit.interpretation(token_of(client), "entry", WORDS) as outcome:
        outcome["steps"] = STEPS
    stored = steps_of(token_of(client))
    assert [row["step_no"] for row in stored] == [1, 2]
    assert [{key: row[key] for key in STEPS[0]} for row in stored] == STEPS


async def test_the_steps_of_a_failed_entry_are_kept(client):
    with pytest.raises(RuntimeError), audit.interpretation(token_of(client), "entry", WORDS) as outcome:
        steps = outcome["steps"] = []
        steps.append({"node": "read", "status": "ok"})
        steps.append({"node": "review", "status": "failed", "input": "a\x00b", "raw_output": "c\x00d",
                      "parsed": {"e\x00": "f\x00"}, "error": "g\x00h"})
        raise RuntimeError("review failed")
    record, = rows(client, "SELECT * FROM interpretations")
    assert record["status"] == "failed"
    read, review = steps_of(token_of(client))
    assert (read["node"], read["status"]) == ("read", "ok")
    assert all(read[key] is None for key in STEPS[0] if key not in ("node", "status"))
    assert (review["status"], review["input"], review["raw_output"], review["parsed"], review["error"]) == (
        "failed", "ab", "cd", {"e": "f"}, "gh")


async def test_steps_are_private_to_the_shop_written_once_and_purged(client):
    token = token_of(client)
    for _ in range(2):
        with audit.interpretation(token, "entry", WORDS) as outcome:
            outcome["steps"] = STEPS[:1]
    old, new = [row["interpretation_id"] for row in steps_of(token)]
    with psycopg.connect(os.environ["QWIKLOG_MIGRATOR_DSN"]) as conn:
        _, other = manage.create_shop(conn, "Other")
    assert steps_of(other) == []
    with session(other, capability="audit.write") as (conn, _, _):
        assert conn.execute("SELECT * FROM interpretation_steps").fetchall() == []
    # Another shop cannot add a step to this shop's entry, under either shop's ID.
    shop = rows(client, "SELECT shop_id FROM interpretations LIMIT 1")[0]["shop_id"]
    insert = ("INSERT INTO interpretation_steps (shop_id, interpretation_id, step_no, node, status)"
              " VALUES (%s, %s, 9, 'guard', 'ok')")
    with pytest.raises(psycopg.errors.ForeignKeyViolation), session(other, capability="audit.write") as (conn, own, _):
        conn.execute(insert, (own, old))
    with pytest.raises(psycopg.errors.InsufficientPrivilege), session(other, capability="audit.write") as (conn, _, _):
        conn.execute(insert, (shop, old))
    for change in ("UPDATE interpretation_steps SET status = 'failed'", "DELETE FROM interpretation_steps"):
        with pytest.raises(psycopg.errors.InsufficientPrivilege), session(token, capability="audit.write") as (conn, _, _):
            conn.execute(change)
    with pytest.raises(psycopg.errors.InsufficientPrivilege), session(token, readonly=True) as (conn, _, _):
        conn.execute("SELECT * FROM interpretation_steps")
    with psycopg.connect(os.environ["QWIKLOG_MIGRATOR_DSN"]) as conn:
        conn.execute("UPDATE interpretation_steps SET created_at = now() - interval '181 days'"
                     " WHERE interpretation_id = %s", (old,))
        manage.purge_audit(conn, 180)
    after = {row["interpretation_id"]: row for row in steps_of(token)}
    assert (after[old]["raw_output"], after[old]["input"], after[old]["parsed"]) == (None, None, {"kind": "sale"})
    assert after[new]["raw_output"] and after[new]["input"] == WORDS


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


def stored_steps(client):
    return rows(client, "SELECT * FROM interpretation_steps ORDER BY step_no")


async def test_the_api_records_every_step_of_the_graph(client, groq):
    groq(REPLY)
    draft = (await client.post("/api/drafts", json={"text": WORDS})).json()
    steps = stored_steps(client)
    assert [(row["node"], row["status"]) for row in steps] == [
        ("read", "ok"), ("lookup", "ok"), ("review", "ok"), ("guard", "ok")]
    read, lookup, review, guard = steps
    record, = rows(client, "SELECT * FROM interpretations")
    # The entry's own record is the reading: its model, hashes and raw reply, not the review's.
    assert all(record[key] == read[key] for key in ("model", "prompt_hash", "schema_hash", "raw_output"))
    assert all(read[key] != review[key] for key in ("prompt_hash", "schema_hash", "raw_output"))
    assert read["tokens"] == review["tokens"] == 680 and review["latency_ms"] is not None
    assert lookup["parsed"][1][0]["name"] == "Full Cream Milk 1 L" and lookup["model"] is None
    assert guard["parsed"] == draft["payload"]


async def test_a_failed_review_fails_the_entry_and_keeps_every_step(client, groq):
    groq(REPLY, review={"unexpected": "shape"})
    response = await client.post("/api/drafts", json={"text": WORDS})
    assert response.status_code == 502 and "review model" in response.json()["detail"]
    steps = stored_steps(client)
    assert [(row["node"], row["status"]) for row in steps] == [("read", "ok"), ("lookup", "ok"), ("review", "failed")]
    assert "unexpected" in steps[-1]["raw_output"] and steps[-1]["error"] == response.json()["detail"]
    record, = rows(client, "SELECT * FROM interpretations")
    assert (record["status"], record["draft_id"], record["error"]) == ("failed", None, response.json()["detail"])
    assert '"becha"' in record["raw_output"]


async def test_no_model_is_called_inside_a_database_transaction(client, monkeypatch):
    from qwiklog.ai import gateway

    stub_groq(monkeypatch, REPLY)
    send, open_transactions = gateway.httpx.post, []

    def post(url, **kwargs):
        with psycopg.connect(os.environ["QWIKLOG_MIGRATOR_DSN"]) as conn:
            open_transactions.append(conn.execute(
                "SELECT count(*) FROM pg_stat_activity WHERE datname = current_database()"
                " AND usename IN ('qwiklog_reader', 'qwiklog_writer') AND xact_start IS NOT NULL").fetchone()[0])
        return send(url, **kwargs)

    monkeypatch.setattr(gateway.httpx, "post", post)
    assert (await client.post("/api/drafts", json={"text": WORDS})).status_code == 201
    assert open_transactions == [0, 0]
