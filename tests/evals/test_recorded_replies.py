"""The product code run on saved live replies. No model is called (build plan, Track E).

`*-dev.jsonl` are replies to the current prompts. `*-dev-before-fixes.jsonl` are replies to the
Phase 0 prompts before task 0.9, which keep testing the code checks on the mistakes the model made
then. A new live run replaces the current files; raise the floors when scores improve.
"""
import pytest

from evals import run


def scores(suite, name):
    cases = run.load(run.cases_path(suite, "dev"))
    results = run.score(suite, cases, run.load(run.ROOT / "replies" / f"{name}.jsonl"))
    return {result["id"]: result for result in results}


@pytest.mark.parametrize(("suite", "name", "exact", "wrong"), [
    ("entry", "entry-dev", 25, 0),  # 26 before amounts said in words stopped being filled in (see 008)
    ("ask-legacy", "ask-legacy-dev", 22, 0),
    ("entry", "entry-dev-before-fixes", 22, 3),
    ("ask-legacy", "ask-legacy-dev-before-fixes", 21, 1),
])
def test_saved_replies_do_not_score_worse(suite, name, exact, wrong):
    results = scores(suite, name).values()
    assert sum(result["exact"] for result in results) >= exact
    assert sum(result["wrong_values"] for result in results) <= wrong
    if suite == "entry":  # a wrong value must never reach the card without a warning
        assert sum(result["unwarned"] for result in results) == 0


@pytest.mark.parametrize(("suite", "case"), [
    ("entry", "entry-dev-002"),  # "Aslam ko do botal doodh udhaar diye." records zero cash paid
    ("entry", "entry-dev-003"),  # "Aslam ko 2 doodh becha 150 ka" keeps the 2
    ("entry", "entry-dev-006"),  # "Aslam ne 3 packet chai liye ..." is a sale
    ("entry", "entry-dev-011"),  # "2 doodh cash mein becha 150 rupay each"
    ("ask-legacy", "ask-dev-001"),  # "Aslam se abhi kitne paise lene hain?" answers without asking the period
])
def test_headline_sentences_are_read_exactly(suite, case):
    result = scores(suite, f"{suite}-dev")[case]
    assert result["exact"], result["misses"]


def test_a_cash_sale_priced_in_words_suggests_the_price_and_leaves_the_cash_to_the_owner():
    """"آدھا کلو چینی، ڈیڑھ سو روپے فی کلو، نقد بیچی": the total is not worked out from an unconfirmed price."""
    result = scores("entry", "entry-dev")["entry-dev-008"]
    assert result["misses"] == ["paid: expected 75, got None"] and result["wrong_values"] == 0
