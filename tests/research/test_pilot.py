import io
import json
import sqlite3
from collections import Counter
from contextlib import closing

import pytest

from qwiklog.research import prepare, run_prepared
from research.fixtures import BASE, CATALOG, EXPECTED, Fixture, SNAPSHOTS
from research.manifest import ARMS, AS_OF, FAMILIES, FORMS, SHOP_ID
from research.pilot import compare, main, run


def test_manifest_and_receipt_arithmetic():
    assert Counter(f.status for f in FAMILIES) == dict(answered=8, clarify=2, partial=1, unsupported=1)
    assert Counter(f.metric for f in FAMILIES if f.status == "answered") == dict(stock=3, quantity=2, net=1, balance=2)
    assert len({q for f in FAMILIES for q in f.forms}) == 48
    assert all(a != b for a, b in EXPECTED.values())
    for index, (name, receipts) in enumerate(SNAPSHOTS.items()):
        with closing(Fixture(receipts)) as conn:
            for family in FAMILIES:
                gold = conn.gold(family, name)
                if family.entity:
                    assert gold["value"] == EXPECTED[family.id][index]
            with pytest.raises(sqlite3.OperationalError, match="readonly"):
                conn.execute("DELETE FROM report_sale_lines", {})


def test_single_generation_two_replays_and_arm_inputs():
    log = io.StringIO()
    summary = run(output=log)
    assert summary["matched_both"] == summary["attempted"] == 144
    assert summary["fixture_interpretations"] == 288
    records = [json.loads(line) for line in log.getvalue().splitlines()]
    assert len(records) == 144
    assert len({(r["question"], r["arm"]) for r in records}) == 144
    assert all(len(r["fixtures"]) == 2 and r["trace"]["usage"] is None for r in records)
    for f in FAMILIES:
        for form in FORMS:
            rows = [r for r in records if (r["family"], r["form"]) == (f.id, form)]
            prompts = {r["arm"]: json.loads(r["trace"]["prompt"]) for r in rows}
            assert set(prompts) == set(ARMS)
            assert "candidates" not in prompts["plain"] and "paths" not in prompts["value"]
            assert prompts["graph"].pop("paths") is not None
            assert prompts["graph"] == prompts["value"]
            prompts["value"].pop("candidates")
            assert prompts["value"] == prompts["plain"]


def test_failure_of_one_generation_keeps_all_denominators():
    calls = Counter()
    def generate(*args, **kwargs):
        calls["prepare"] += 1
        if calls["prepare"] == 1:
            raise TimeoutError()
        return prepare(*args, **kwargs)

    def replay(*args):
        calls["replay"] += 1
        return run_prepared(*args)

    summary = run(prepare_fn=generate, replay_fn=replay)
    assert calls == {"prepare": 144, "replay": 286}
    assert summary["attempted"] == 144 and summary["failed_attempts"] == 1
    assert summary["fixture_interpretations"] == 288 and summary["matched_both"] == 143
    assert summary["fixture_errors"] == {"prepare_exception": 2}


def test_wrong_date_source_or_display_fails_even_if_value_matches():
    f = FAMILIES[0]
    with closing(Fixture(BASE)) as conn:
        gold = conn.gold(f, "base")
        prepared = prepare(f.forms[0], CATALOG, AS_OF)
        actual = run_prepared(conn, SHOP_ID, prepared)
        assert compare(f, gold, prepared, actual) == []
        assert "end" in compare(f, gold, prepared, {**actual, "end": "2026-11-29"})
        assert "measure_or_source" in compare(f, gold, {**prepared, "sql": "SELECT 27"}, actual)
        wrong_display = actual["answer"].replace("27 bottle", "127 bottle")
        assert "displayed_fact" in compare(f, gold, prepared, {**actual, "answer": wrong_display})


def test_model_mode_requires_config_before_starting(monkeypatch, tmp_path):
    for key in ("GROQ_API_KEY", "QWIKLOG_GROQ_FREE_PLAN_CONFIRMED"):
        monkeypatch.delenv(key, raising=False)
    path = tmp_path / "run.jsonl"
    with pytest.raises(SystemExit) as exc:
        main(["--mode", "model", "--output", str(path)])
    assert exc.value.code == 2 and not path.exists()


def test_optional_model_price_estimate(monkeypatch):
    from decimal import Decimal
    from research.pilot import estimate_usd, pricing_from_env
    monkeypatch.setenv("QWIKLOG_QUERY_INPUT_USD_PER_MILLION", "1.2")
    monkeypatch.setenv("QWIKLOG_QUERY_OUTPUT_USD_PER_MILLION", "6")
    rates = pricing_from_env()
    assert estimate_usd({"prompt_tokens": 1000, "completion_tokens": 200}, rates) == Decimal("0.0024")
    assert estimate_usd({"prompt_tokens": 1000}, rates) is None
    assert estimate_usd({"prompt_tokens": 0, "completion_tokens": 0}, None) is None
    monkeypatch.setenv("QWIKLOG_QUERY_OUTPUT_USD_PER_MILLION", "NaN")
    with pytest.raises(ValueError):
        pricing_from_env()
