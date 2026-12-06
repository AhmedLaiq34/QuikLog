"""The Ask fixture shop and its gold (Phase 4 step 3; Track E E7 and E8)."""

import json
import os
from pathlib import Path

import psycopg
from psycopg.rows import dict_row

from evals.ask.fixture.gold import cases
from evals.ask.fixture.seed import SURF, TODAY

ASK = Path(__file__).resolve().parents[2] / "evals" / "ask"
OUTCOMES = {"figure", "record", "ranking", "clarify", "refuse"}
FORMS = {"ru", "ur", "en", "mix"}


def load(name):
    return [json.loads(line) for line in (ASK / name).read_text(encoding="utf-8").splitlines()]


def migrator():
    return psycopg.connect(os.environ["QWIKLOG_MIGRATOR_DSN"], row_factory=dict_row)


def test_the_fixture_has_the_lab_shape(lab):
    with migrator() as conn:
        events = conn.execute("SELECT business_date FROM ledger_events WHERE shop_id = %s", (lab.shop_id,)).fetchall()
        shops = conn.execute("SELECT name FROM shops WHERE id IN (%s, %s) ORDER BY name",
                             (lab.shop_id, lab.other_shop_id)).fetchall()
    assert len(events) == len(lab.events) == 39
    assert min(e["business_date"] for e in events).isoformat() == "2026-11-02"
    assert max(e["business_date"] for e in events) == TODAY
    assert [s["name"] for s in shops] == ["Lab Kiryana Store", "Other Shop"]
    assert SURF in lab.products and lab.parties["Aslam"] != lab.parties["Islam"]


def test_gold_matches_the_lab_questions(lab):
    """The hand-written gold reproduces every figure the lab saved (evals/ask/lab/questions.jsonl)."""
    with migrator() as conn:
        dev, hostile = cases(conn, lab)
    by_id = {case["id"]: case["expected"] for case in dev + hostile}
    for saved in load("lab/questions.jsonl"):
        expected, mine = saved["expected"], by_id[saved["id"]]
        if expected["type"] == "record":
            assert mine["values"] == {k: v for k, v in expected.items() if k != "type"}, saved["id"]
        elif expected["type"] in ("figure", "ranking"):
            assert mine["values"] == expected["values"], saved["id"]
    named = {"Q01": 416000, "Q05": 512000, "Q09": 1520000, "Q10": 3957000, "Q11": 958000, "Q12": 6680000,
             "Q13": -169462}
    assert {qid: next(iter(by_id[qid]["values"].values())) for qid in named} == named
    assert by_id["Q18"]["values"]["difference"] == -324000


def test_the_committed_sets_match_the_gold(lab):
    """`python -m evals.ask.fixture.gold` leaves the files unchanged: they are what the fixture gives."""
    with migrator() as conn:
        dev, hostile = cases(conn, lab)
    assert load("dev.jsonl") == json.loads(json.dumps(dev))
    assert load("hostile.jsonl") == json.loads(json.dumps(hostile))


def test_every_case_parses():
    ids = set()
    for name in ("dev.jsonl", "hostile.jsonl"):
        for case in load(name):
            assert set(case) - {"note"} == {"id", "text", "form", "tags", "today", "history", "expected"}, case["id"]
            assert set(case["expected"]) == {"outcome", "values", "top", "options", "also_ok", "must_not", "why"}
            assert case["expected"]["outcome"] in OUTCOMES and case["form"] in FORMS, case["id"]
            assert case["id"] not in ids
            ids.add(case["id"])
    texts = [case["text"] for case in load("dev.jsonl")]
    assert len(texts) == len(set(texts))            # the old cases were de-duplicated by text
    assert all(case["id"].startswith("H") for case in load("hostile.jsonl"))


def test_the_other_shops_aslam_is_never_in_the_lab_shops_gold():
    for name in ("dev.jsonl", "hostile.jsonl"):
        for case in load(name):
            expected = case["expected"]
            assert "9900000" not in json.dumps([expected["values"], expected["also_ok"]]), case["id"]
