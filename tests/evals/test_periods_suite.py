"""The period suite re-scores saved readings with the product's resolver. No model call."""

import json
from pathlib import Path

import pytest

from evals import periods_suite
from evals.run import load, main

ROOT = Path(__file__).resolve().parents[2]
CASES = load(ROOT / "evals" / "ask" / "periods.jsonl")


@pytest.mark.parametrize("name", ["x5_qwen.jsonl", "x5_oss20.jsonl", "x5_oss20_v3.jsonl"])
def test_the_product_resolver_agrees_with_the_lab_on_its_runs(name):
    """For every saved reading in a product kind, the product scores a case right exactly when the lab did,
    except where the lab kept a backwards span that the product refuses (still wrong either way)."""
    replies = load(ROOT / "evals" / "ask" / "lab" / "runs" / name)
    rows = {row["id"]: row for row in periods_suite.score(CASES, replies)["rows"]}
    cases = {case["id"]: case for case in CASES}
    compared = 0
    for reply in replies:
        period = reply.get("period")
        if not period or reply.get("error") or period.get("kind") not in periods_suite.schema()["properties"][
                "kind"]["enum"]:
            continue
        lab_right = periods_suite.correct(reply["got"], cases[reply["id"]])
        assert rows[reply["id"]]["correct"] == lab_right, (name, reply["id"])
        compared += 1
    assert compared >= 20


def test_the_schema_is_strict_and_nullable_fields_use_any_of():
    schema = periods_suite.schema()
    assert schema["additionalProperties"] is False
    assert set(schema["required"]) == {"kind", "date", "start", "end", "days"}
    for name in ("date", "start", "end", "days"):
        assert "anyOf" in schema["properties"][name]
        assert "type" not in schema["properties"][name]


def test_the_instruction_variants():
    plain = periods_suite.instruction("plain")
    calendar = periods_suite.instruction("calendar")
    assert "Thursday 2026-12-03" in plain and "Calendar" not in plain
    assert calendar.startswith(plain) and "Thu 2026-12-03 (today)" in calendar
    with pytest.raises(ValueError):
        periods_suite.instruction("v2")


def test_an_ambiguous_case_accepts_any_listed_answer():
    case = {"expected": [["2026-11-23", "2026-11-29"], "unclear"], "ambiguous": True}
    assert periods_suite.correct("unclear", case)
    assert periods_suite.correct(["2026-11-23", "2026-11-29"], case)
    assert not periods_suite.correct(["2026-11-01", "2026-11-30"], case)


def test_the_runner_re_scores_without_a_model(tmp_path, capsys):
    saved = tmp_path / "periods.jsonl"
    lines = [{"id": "P01", "period": {"kind": "today"}, "tokens": 800, "error": None},
             {"id": "P02", "period": {"kind": "today"}, "tokens": 800, "error": None}]
    saved.write_text("\n".join(json.dumps(line) for line in lines), encoding="utf-8")
    main(["--suite", "periods", "--replies", str(saved), "--quiet"])
    summary = json.loads(capsys.readouterr().out.strip().splitlines()[-1])
    assert summary["suite"] == "periods" and summary["scored"] == 2 and summary["correct"] == 1
