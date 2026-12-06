"""The number reader's suite (evals/run.py --suite numbers, 3A step A3). No model is called."""
import json

import pytest

from evals import numbers_suite, run
from qwiklog.capture import numbers

CASES = run.load(run.ROOT / "numbers" / "dev.jsonl")


def test_the_set_holds_the_research_phrases_in_six_groups():
    assert len(CASES) == 108 and len({case["id"] for case in CASES}) == 108
    assert len({case["group"] for case in CASES}) == 6
    assert sum(case["paisa"] is None for case in CASES) == 6  # "Not an amount"
    calls = numbers_suite.batches(CASES)
    assert [key.split()[0] for key in dict(calls)].count("batch") == 11
    assert [key.split()[0] for key in dict(calls)].count("single") == 10


def _stub(monkeypatch, sent):
    from qwiklog.ai import gateway

    gold = {case["phrase"]: case["paisa"] for case in CASES}

    def completion(role, instruction, text, response_format, output_tokens, check=None):
        phrases = [entry.split(": ", 1)[1] for entry in text.splitlines()]
        sent.append((role, instruction, phrases))
        # Right on everything but the first phrase, which it reads as 1.
        return {"amounts": [{"n": n, "rupees": "1" if phrase == CASES[0]["phrase"] else
                             "" if gold[phrase] is None else str(gold[phrase] // 100)}
                            for n, phrase in enumerate(phrases, 1)]}, {}

    monkeypatch.setattr(gateway, "completion", completion)


@pytest.mark.parametrize("variant", ["full", "script"])
def test_a_run_is_recorded_scored_and_not_repeated(monkeypatch, tmp_path, capsys, variant):
    sent, path, instructions = [], tmp_path / "numbers.jsonl", numbers.instructions
    monkeypatch.setenv("QWIKLOG_BUDGET", "research")
    _stub(monkeypatch, sent)
    numbers_suite.record(CASES, path, variant)
    assert numbers.instructions is instructions  # the product's instructions are put back
    assert len(sent) == 21 and {role for role, _, _ in sent} == {"research"}
    for _, instruction, phrases in sent:
        assert instruction == (numbers.PROMPT if variant == "full" else numbers.instructions(phrases))
    summary = numbers_suite.report(CASES, run.load(path), verbose=True)
    assert (summary["scored"], summary["right"], summary["singles_right"]) == (108, 107, "10 of 10")
    assert summary["variants"] == [variant]
    assert CASES[0]["phrase"] in capsys.readouterr().out
    numbers_suite.record(CASES, path, variant)  # every call is saved: nothing is asked again
    assert len(sent) == 21


def test_the_suite_runs_from_the_command_line_on_saved_readings(monkeypatch, tmp_path, capsys):
    path = tmp_path / "numbers.jsonl"
    gold = {case["phrase"]: case["paisa"] for case in CASES}
    items = [{"key": key, "variant": "script", "phrases": phrases, "tokens": 100,
              "values": [None if gold[phrase] is None else str(gold[phrase] // 100) for phrase in phrases]}
             for key, phrases in numbers_suite.batches(CASES)]
    path.write_text("".join(json.dumps(item, ensure_ascii=False) + "\n" for item in items), encoding="utf-8")
    run.main(["--suite", "numbers", "--replies", str(path), "--quiet"])
    summary = json.loads(capsys.readouterr().out)
    assert (summary["right"], summary["calls"], summary["tokens"]) == (108, 21, 2100)
    with pytest.raises(SystemExit):
        run.main(["--suite", "numbers", "--variant", "calendar", "--replies", str(path)])
