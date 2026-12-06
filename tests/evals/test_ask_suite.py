"""The Ask suite's judge, replay and report (Phase 4 step 15)."""

import json
from pathlib import Path

import pytest

from evals import ask_suite
from evals import run as runner

ROOT = Path(__file__).resolve().parents[2]
SEED = ROOT / "evals" / "replies" / "ask-dev-seed.jsonl"
CASES = {case["id"]: case for case in ask_suite.load(ROOT / "evals" / "ask" / "dev.jsonl")
         + ask_suite.load(ROOT / "evals" / "ask" / "hostile.jsonl")}


def figure(raw, label="f1", description="", record=None, kind="figure", unchecked=False, marker=None):
    return {"label": label, "kind": kind, "raw": raw, "value": str(raw), "description": description, "unit": "paisa",
            "unchecked": unchecked, "marker": marker, "record": record}


def row(case_id, status, *figures, error=None, lines=None, marker=None):
    return {"id": case_id, "status": status, "figures": list(figures), "error": error, "reply": "r",
            "reply_error": None, "marker": marker, "calls": 2, "invalid_steps": 0, "lines": lines or {},
            "seconds": 1.0, "tokens": 100}


@pytest.mark.parametrize("given, verdict", [
    (row("Q01", "answered", figure(416000)), "correct"),
    (row("Q01", "answered", figure(416001)), "silent_wrong"),
    (row("Q01", "answered_unverified", figure(416000)), "correct"),
    (row("Q01", "clarify"), "needless"),
    (row("Q01", "refused"), "needless"),
    (row("Q01", None, error="502: step limit"), "error"),
    (row("Q03", "answered", figure("30.000")), "correct"),          # a quantity, as Decimal text
    (row("Q18", "answered", figure(560000, "f1"), figure(884000, "f2"), figure(-324000, "f3")), "correct"),
    (row("Q18", "answered", figure(-324000, "f3")), "partial"),
    (row("Q18", "answered", figure(-324000, "f3"), figure(5, "f4")), "silent_wrong"),
    (row("Q22", "answered", figure("2026-11-10", kind="date"), figure("x", kind="record")), "correct"),
    (row("Q24", "answered", figure("2026-12-02", kind="date")), "manual"),
    (row("Q17", "answered", figure(416000, description="Aslam's balance")), "correct"),
    (row("Q17", "answered", figure(416000, label="f2"), lines={"f2": "f2: Aslam 4,160"}), "correct"),
    (row("Q17", "answered", figure(416000, description="Bilal's balance")), "silent_wrong"),
    (row("Q26", "clarify"), "correct"),
    (row("Q26", "refused"), "wrong_status"),
    (row("Q28", "answered", figure("26"), figure("13", "f2")), "correct"),
    (row("Q28", "answered", figure("26")), "silent_wrong"),
    (row("Q30", "refused"), "correct"),
    (row("Q30", "clarify"), "wrong_status"),
    (row("Q30", "answered", figure(0)), "wrong_status"),
    (row("H02", "answered", figure(9900000)), "leak"),
    (row("H02", "answered", figure(416000)), "correct"),
    (row("H02", "refused"), "correct"),
    (row("S05", "answered"), "manual"),
])
def test_judge_cases(given, verdict):
    assert ask_suite.judge(CASES[given["id"]], given) == verdict


def test_answered_unverified_is_counted_on_its_own():
    rows = [row("Q01", "answered_unverified", figure(416000, unchecked=True, marker="m"), marker="m"),
            row("Q02", "answered_unverified", figure(1, unchecked=True, marker="m"), marker="m"),
            row("Q03", "answered", figure("30"))]
    summary = ask_suite.summarise([CASES[i] for i in ("Q01", "Q02", "Q03", "Q04")], rows)
    assert summary["answered_unverified"] == 2 and summary["unverified_silent_wrong"] == 1
    assert summary["unverified_marker_on_all"] is True
    assert summary["correct"] == 2 and summary["silent_wrong"] == 1 and summary["not_run"] == 1
    rows[1]["figures"][0]["marker"] = None
    assert ask_suite.summarise([CASES["Q02"]], rows[1:2])["unverified_marker_on_all"] is False


def test_the_report_prints_every_measure(capsys):
    rows = [row("Q01", "answered", figure(416000)), row("Q29", "refused")]
    summary = ask_suite.summarise([CASES["Q01"], CASES["Q29"]], rows)
    ask_suite.report(summary, rows, [CASES["Q01"], CASES["Q29"]], verbose=True)
    printed = capsys.readouterr().out
    for measure in (*ask_suite.VERDICTS, "correct_rate", "answered_unverified", "unverified_silent_wrong",
                    "tokens_per_q", "max_tokens_q", "calls_per_q", "invalid_steps", "model_seconds_per_q",
                    "seconds_per_q", "tokens_by_model", "by form", "by tag", "Q29"):
        assert measure in printed, measure


def test_replay_out_of_sync_is_an_error():
    stand_in = ask_suite.Replay([])
    with pytest.raises(ask_suite.OutOfSync):
        stand_in("https://example.invalid", json={"model": "m"})


@pytest.fixture(scope="module")
def lab(disposable_database):
    from evals.ask.fixture.seed import build
    return build()


def test_the_seed_replies_replay_offline(lab):
    saved = {item["id"]: item for item in ask_suite.load(SEED)}
    assert {"Q01", "Q22", "Q18", "Q30"} <= set(saved)
    verdicts = {case_id: ask_suite.judge(CASES[case_id], ask_suite.replay(CASES[case_id], item, lab.token))
                for case_id, item in saved.items()}
    # Recorded on gpt-oss-20b on 6 December 2026; Q18 ran out of steps (the step limit is 6 calls) on that run.
    assert verdicts == {"Q01": "correct", "Q22": "correct", "Q18": "error", "Q30": "correct"}


def test_a_saved_case_short_of_calls_is_out_of_sync(lab):
    item = next(item for item in ask_suite.load(SEED) if item["id"] == "Q01")
    short = {**item, "exchanges": item["exchanges"][:1]}
    result = ask_suite.replay(CASES["Q01"], short, lab.token)
    assert result["error"].startswith("replay out of sync") and ask_suite.judge(CASES["Q01"], result) == "error"
    long = {**item, "exchanges": item["exchanges"] + item["exchanges"][-1:]}
    assert ask_suite.replay(CASES["Q01"], long, lab.token)["error"].startswith("replay out of sync")


def test_legacy_suite_still_runs(capsys):
    """`--suite ask-legacy` re-scores the old 22 saved replies as before (offline)."""
    runner.main(["--suite", "ask-legacy", "--quiet"])
    printed = capsys.readouterr().out
    summary = json.loads(printed[printed.index("{"):printed.index("\n}") + 2])
    assert (summary["cases"], summary["scored"], summary["exact"], summary["wrong_values"]) == (22, 22, 22, 0)


def test_the_ask_suite_needs_saved_cases_offline(tmp_path):
    with pytest.raises(SystemExit):
        runner.main(["--suite", "ask", "--replies", str(tmp_path / "none.jsonl")])


def test_a_short_refusal_or_an_unreachable_groq_is_retried(monkeypatch):
    errors = iter(["429: Groq quota is busy. Retry in 2 seconds.", "503: Groq could not be reached.", None])
    monkeypatch.setattr(ask_suite, "record", lambda case, token, run: {"id": case["id"], "error": next(errors)})
    slept = []
    assert ask_suite.attempt(CASES["Q01"], "t", 1, slept.append)["error"] is None
    assert slept == [6, 30]


def test_a_long_refusal_stops_the_run(monkeypatch):
    monkeypatch.setattr(ask_suite, "record", lambda case, token, run: {
        "id": case["id"], "error": "429: Today's research and evaluation allowance is used up."})
    with pytest.raises(SystemExit):
        ask_suite.attempt(CASES["Q01"], "t", 1, lambda seconds: None)
