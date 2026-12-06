"""The reply guard and fill (Phase 4 plan, step 14). Characters only; no database, no model."""

from datetime import date

import pytest

from qwiklog.ask.labels import Session
from qwiklog.ask.reply import fill, guard, material

TODAY = date(2026, 12, 3)


def book():
    session = Session(TODAY)
    session.ref("customer", "33333333-3333-4333-8333-333333333333", "Aslam", exact=True)
    session.ref("product", "44444444-4444-4444-8444-444444444444", "Red Tea 95g", unit="pack")
    session.figure(416000, "paisa", "what {r1} owes the shop", start=None, end=TODAY, tool="balance",
                   args={"party": "r1"})
    session.figure(884000, "paisa", "net sales", start=date(2026, 11, 23), end=date(2026, 11, 29), tool="sales",
                   args={"period": {"kind": "last_week"}})
    session.date(date(2026, 11, 6), "the best day")
    return session


KNOWN = set(book().labels())


@pytest.mark.parametrize("reply", ["Aslam ka udhaar 4160 hai", "اسلم کا ادھار ۴۱۶۰ ہے", "اسلم کا ادھار ٤١٦٠ ہے",
                                   "Aslam ka udhaar ४१६० hai", "Aslam ka udhaar ４１６０ hai", "Aslam ka udhaar ² hai"])
def test_digits_in_every_script_fail(reply):
    assert "digit outside a label" in guard(reply + " {f1}", ["f1"], KNOWN, answered=True)


def test_the_good_reply_passes_and_is_filled():
    reply = "Aslam ka udhaar {f1} hai."
    assert guard(reply, ["f1"], KNOWN, answered=True) == []
    assert fill(reply, book()) == "Aslam ka udhaar Rs 4,160.00 hai."


def test_unknown_and_missing_labels():
    assert guard("Udhaar {f9} hai.", ["f1"], KNOWN, answered=True) == ["unknown label", "label left out"]


def test_answered_with_no_figure_fails():
    assert guard("Aslam ka udhaar hai.", [], KNOWN, answered=True) == ["answered with no figure"]
    assert guard("Maaf kijiye, yeh nahin bata sakte.", [], KNOWN, answered=False) == []


def test_names_with_digits_are_braced():
    assert "digit outside a label" in guard("Red Tea 95 g ka stock {f1}", ["f1"], KNOWN, answered=True)
    assert guard("{r2} ka stock {f1}", ["f1"], KNOWN, answered=True) == []
    assert fill("{r2} ka stock", book()) == "Red Tea 95g ka stock"


def test_a_figure_in_words_is_not_caught_by_code():
    # The gate checks every reply by hand for figures in words (figure_in_words); code never reads words.
    assert guard("Aslam ka udhaar paanch hazaar hai, yaani {f1}.", ["f1"], KNOWN, answered=True) == []


def test_stray_braces_and_length():
    assert guard("Udhaar {f1} hai {x}", ["f1"], KNOWN, answered=True) == ["stray brace"]
    assert guard("{f1}" + "a" * 600, ["f1"], KNOWN, answered=True) == ["bad length"]
    assert guard("", [], KNOWN, answered=False) == ["bad length"]


def test_flow_figures_carry_their_dates():
    assert fill("Pichlay hafte {f2} ki sale hui.", book()) == (
        "Pichlay hafte Rs 8,840.00 (2026-11-23 to 2026-11-29) ki sale hui.")
    assert fill("Sab se achha din {d1} tha.", book()) == "Sab se achha din Fri 6 Nov 2026 tha."


def test_the_material_has_no_value_name_or_date():
    session = book()
    text = material("Aslam ka kitna udhaar hai?", "answered", session,
                    {"status": "answered", "figures": ["f1", "f2", "d1"], "options": [], "clarify_question": None,
                     "refuse_reason": None})
    assert "{f1}: what {r1} owes the shop" in text and "{d1}: the best day" in text
    body = text.split("\n", 1)[1]                 # the question line is the shopkeeper's own words
    assert "4,160" not in body and "Rs" not in body and "Aslam" not in body and "2026" not in body
