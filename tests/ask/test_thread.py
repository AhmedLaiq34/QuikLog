"""The Ask thread token (Phase 4 plan, step 13): bound to shop, person and 30 minutes; no figure value in it."""

import base64
import json

import pytest

from qwiklog import continuation
from qwiklog.errors import Problem

SHOP, ACTOR = "11111111-1111-4111-8111-111111111111", "22222222-2222-4222-8222-222222222222"
LABELS = {"refs": [{"label": "r1", "kind": "customer", "id": "33333333-3333-4333-8333-333333333333",
                    "name": "Aslam", "unit": None, "exact": True, "from_search": False}],
          "dates": [{"label": "d1", "value": "2026-11-10", "description": "date of {r1}", "from_search": False}],
          "figures": [{"label": "f1", "tool": "balance", "args": {"party": "r1", "period": None},
                       "description": "what {r1} owes the shop", "unit": "paisa", "as_of": "2026-12-03"}]}


def turn(number):
    return {"question": f"question {number}", "status": "answered", "record": f"record {number}",
            "finish": {"status": "answered", "figures": ["f1"]}}


def payload(token):
    return json.loads(base64.urlsafe_b64decode(token.partition(".")[0]))


def test_a_token_round_trips_three_turns():
    token = continuation.issue_thread(SHOP, ACTOR, {"turns": [turn(n) for n in range(1, 5)], "labels": LABELS})
    thread = continuation.read_thread(token, SHOP, ACTOR)
    assert [t["question"] for t in thread["turns"]] == ["question 2", "question 3", "question 4"]
    assert thread["labels"] == LABELS
    assert "value" not in json.dumps(payload(token)["labels"]["figures"])


@pytest.mark.parametrize("shop, actor", [("44444444-4444-4444-8444-444444444444", ACTOR),
                                         (SHOP, "55555555-5555-4555-8555-555555555555")])
def test_a_token_from_shop_a_is_refused_in_shop_b(shop, actor):
    token = continuation.issue_thread(SHOP, ACTOR, {"turns": [turn(1)], "labels": LABELS})
    with pytest.raises(Problem) as err:
        continuation.read_thread(token, shop, actor)
    assert err.value.status == 409


def test_a_token_expires_after_thirty_minutes_and_not_before(monkeypatch):
    now = 1_800_000_000.0
    monkeypatch.setattr(continuation.time, "time", lambda: now)
    token = continuation.issue_thread(SHOP, ACTOR, {"turns": [turn(1)], "labels": LABELS})
    monkeypatch.setattr(continuation.time, "time", lambda: now + 29 * 60 + 59)
    assert continuation.read_thread(token, SHOP, ACTOR)["turns"] == [turn(1)]
    monkeypatch.setattr(continuation.time, "time", lambda: now + 30 * 60 + 1)
    with pytest.raises(Problem) as err:
        continuation.read_thread(token, SHOP, ACTOR)
    assert err.value.status == 409


def test_a_forged_or_altered_token_is_refused():
    token = continuation.issue_thread(SHOP, ACTOR, {"turns": [turn(1)], "labels": LABELS})
    record = payload(token)
    record["labels"]["refs"][0]["id"] = "66666666-6666-4666-8666-666666666666"
    altered = base64.urlsafe_b64encode(json.dumps(record).encode()).decode() + "." + token.partition(".")[2]
    for bad in (altered, "garbage", token[:-2] + "00", token.partition(".")[0]):
        with pytest.raises(Problem) as err:
            continuation.read_thread(bad, SHOP, ACTOR)
        assert err.value.status == 409


def test_the_old_question_bound_token_still_works_until_step_22():
    prepared = {"continuation_state": {"record": "x"}, "choices": [{"id": "77777777-7777-4777-8777-777777777777"}]}
    token = continuation.issue(SHOP, ACTOR, "doodh kitna hai", "2026-12-03", prepared)
    assert continuation.read(token, SHOP, ACTOR, "doodh kitna hai", "2026-12-03",
                             "77777777-7777-4777-8777-777777777777") == {"record": "x"}
