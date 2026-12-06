"""Amounts said in words are read by their own model call and offered, never filled in."""
import pytest

from qwiklog.capture import numbers
from qwiklog.errors import Problem
from tests.capture.stub import fact, line, reading, run


def _reader(monkeypatch, rupees, calls=None):
    from qwiklog.ai import gateway

    def completion(role, instruction, text, response_format, output_tokens, check=None):
        if calls is not None:
            calls.append((role, instruction, text, output_tokens))
        return {"amounts": [{"n": n, "rupees": value} for n, value in enumerate(rupees, 1)]}, {}

    monkeypatch.setattr(gateway, "completion", completion)


def test_reader_sends_numbered_phrases_with_the_number_words_and_returns_paisa(monkeypatch):
    calls = []
    _reader(monkeypatch, ["55", "", "12.50", "abc"], calls)
    assert numbers.read(["pachpan  mein", "paisay de diye", "saadhe baarah", "x"]) == [5500, None, 1250, None]
    (role, instruction, text, cap), = calls
    assert role == "numbers" and text == "1: pachpan mein\n2: paisay de diye\n3: saadhe baarah\n4: x"
    assert "55 pachpan" in instruction and "55 پچپن" not in instruction and cap == 160
    assert instruction == numbers.instructions(["pachpan mein"])


@pytest.mark.parametrize(("phrases", "roman", "urdu"), [
    (["pachpan mein"], True, False),
    (["پچپن میں"], False, True),
    (["pachpan", "پچپن میں"], True, True),
    (["5 sau", "۵۵"], True, False),  # Urdu digits are not letters
    (["۵۵ روپے"], False, True),
    (["55", "1,200"], True, False),  # digits only count as Roman
    (["ﻻ"], False, True),  # a presentation form is Arabic script
])
def test_the_script_is_told_by_characters(phrases, roman, urdu):
    assert numbers.scripts(phrases) == (roman, urdu)


def test_each_script_gets_only_its_own_number_list_and_both_keep_the_tail():
    roman, urdu, both = (numbers.instructions(p) for p in (["pachpan"], ["پچپن"], ["pachpan", "پچپن"]))
    assert "Urdu script numbers" not in roman and "55 پچپن" not in roman and "55 pachpan" in roman
    assert "Roman Urdu numbers" not in urdu and "55 pachpan" not in urdu and "55 پچپن" in urdu
    assert both == numbers.PROMPT and "55 pachpan" in both and "55 پچپن" in both
    for text in (roman, urdu, both):  # the larger amounts, examples and reply format in both scripts
        assert "sau or سو is 100" in text and "hazaar or ہزار is 1000" in text and '{"amounts":[' in text
    # The Roman call is shorter by the whole Urdu list (about 700 tokens).
    assert len(both) - len(roman) == len(numbers._URDU_LIST)
    assert numbers.instructions(["55"]) == roman


def test_the_instructions_are_the_same_text_for_the_same_scripts():
    """Byte for byte, so a provider can cache them (3.1 step 5)."""
    assert numbers.instructions(["pachpan mein"]) == numbers.instructions(["teen sau", "do"])
    assert numbers.instructions(["پچپن"]) == numbers.instructions(["تین سو روپے"])


def test_reader_with_no_phrases_makes_no_call(monkeypatch):
    from qwiklog.ai import gateway

    monkeypatch.setattr(gateway, "completion", lambda *_, **__: pytest.fail("unexpected call"))
    assert numbers.read([]) == []


@pytest.mark.parametrize("rupees", ["0", "-5", "5.555", "1e3", " "])
def test_reader_never_suggests_zero_or_a_malformed_amount(monkeypatch, rupees):
    _reader(monkeypatch, [rupees])
    assert numbers.read(["kuch"]) == [None]


def test_reader_matches_answers_by_number_not_order(monkeypatch):
    from qwiklog.ai import gateway

    monkeypatch.setattr(gateway, "completion", lambda *_, **__: ({"amounts": [{"n": 2, "rupees": "300"}]}, {}))
    assert numbers.read(["pachpan", "teen sau"]) == [None, 30000]


def test_a_reply_of_the_wrong_shape_is_an_error(monkeypatch):
    from qwiklog.ai import gateway

    monkeypatch.setattr(gateway, "completion", lambda *_, **__: ({"amount": "55"}, {}))
    with pytest.raises(Problem) as raised:
        numbers.read(["pachpan"])
    assert raised.value.status == 502


def test_the_reader_is_told_about_quantities_and_that_a_unit_is_not_a_number():
    assert "one quantity of\ngoods" in numbers.PROMPT and "pao" in numbers.PROMPT and "dedh kilo 1.5" in numbers.PROMPT


def test_a_reading_may_be_a_fraction_of_a_quantity_but_money_is_whole_paisa(monkeypatch):
    _reader(monkeypatch, ["0.125", "0", "1.5", "1234567890123"])
    found = numbers.values(["a", "b", "c", "d"])
    assert [numbers.quantity(value) for value in found] == ["0.125", None, "1.5", None]
    assert [numbers.paisa(value) for value in found] == [None, None, 150, 123456789012300]


def _entry(price=None, paid=None, discount=None, quantity=("1", "ek"), unit=None):
    return reading([line("doodh", fact(*quantity), unit, price and fact(*price))], party="Aslam",
                   paid=paid and fact(*paid), discount=discount and fact(*discount))


CATALOG = {
    "products": [{"id": "p1", "name": "Milk", "aliases": ["doodh"], "unit": "bottle", "sale_price_paisa": 15000}],
    "parties": [{"id": "c1", "name": "Aslam", "aliases": [], "role": "customer"}],
}


def _draft(monkeypatch, text, extraction, rupees=()):
    """The draft and what the number reader was sent. `rupees` answers each phrase after "ek"."""
    calls = []
    answers = {"ek": "1", "do": "2", **dict(rupees)}
    draft = run(monkeypatch, text, extraction, CATALOG, numbers=answers, calls=calls)
    asked = [row.split(": ", 1)[1] for name, sent in calls if name == "amounts" for row in sent.splitlines()]
    return draft, asked


PACHPAN = "Aslam ko ek doodh pachpan mein becha"


def test_a_price_said_in_words_is_offered_not_filled(monkeypatch):
    draft, asked = _draft(monkeypatch, PACHPAN, _entry(price=(5000, "pachpan mein")), {"pachpan mein": "55"})
    row, = draft["lines"]
    assert row["quantity"] == "1" and row["unit_price_paisa"] is None and "price_source" not in row
    assert row["spoken_price"] == {"words": "pachpan mein", "paisa": 5500}
    assert asked == ["ek", "pachpan mein"]


def test_digits_are_used_as_before_and_only_the_spelled_quantity_is_read_again(monkeypatch):
    draft, asked = _draft(monkeypatch, "Aslam ko ek doodh 55 mein becha", _entry(price=(5500, "55 mein")))
    assert draft["lines"][0]["unit_price_paisa"] == 5500 and "spoken_price" not in draft["lines"][0]
    assert asked == ["ek"]


def test_quantity_cash_and_discount_said_in_words_share_one_reading(monkeypatch):
    text = "Aslam ko ek doodh 200 mein becha, sau diye, bees kam kiye"
    extraction = _entry(price=(20000, "200 mein"), paid=(10000, "sau diye"), discount=(2000, "bees kam"))
    draft, asked = _draft(monkeypatch, text, extraction, {"bees kam": "20", "sau diye": "100"})
    assert asked == ["ek", "bees kam", "sau diye"]
    assert draft["paid_paisa"] is None and draft["spoken_paid"] == {"words": "sau diye", "paisa": 10000}
    assert draft["discount_paisa"] is None and draft["spoken_discount"] == {"words": "bees kam", "paisa": 2000}


def test_zero_cash_from_udhaar_is_not_read(monkeypatch):
    extraction = _entry(price=(5500, "55 mein"), paid=(0, "udhaar"))
    draft, asked = _draft(monkeypatch, "Aslam ko ek doodh 55 mein udhaar becha", extraction)
    assert draft["paid_paisa"] == 0 and asked == ["ek"]


def test_a_bill_amount_in_words_is_still_asked_about_not_offered(monkeypatch):
    extraction = _entry(price=(10000, "do sau ka"), quantity=("2", "do"))
    draft, asked = _draft(monkeypatch, "Aslam ko do doodh do sau ka becha", extraction, {"do sau ka": "200"})
    assert asked == ["do", "do sau ka"] and "spoken_price" not in draft["lines"][0]
    assert draft["lines"][0]["unit_price_paisa"] is None and "price_source" not in draft["lines"][0]
    assert any("one unit or the whole bill" in issue for issue in draft["issues"])


def test_a_cash_phrase_with_no_amount_leaves_no_suggestion_and_the_total_is_filled(monkeypatch):
    extraction = _entry(price=(5500, "55 mein"), paid=(5500, "paisay de diye"))
    draft, asked = _draft(monkeypatch, "Aslam ko ek doodh 55 mein becha, paisay de diye", extraction,
                          {"paisay de diye": ""})
    assert asked == ["ek", "paisay de diye"]
    assert "spoken_paid" not in draft and (draft["paid_paisa"], draft["paid_source"]) == (5500, "total")


CASH = "Aslam ko ek doodh pachpan mein becha, cash"


def test_a_spoken_price_never_becomes_the_catalogue_price(monkeypatch):
    draft, _ = _draft(monkeypatch, CASH, _entry(price=(5500, "pachpan mein")), {"pachpan mein": "55"})
    row, = draft["lines"]
    assert row["unit_price_paisa"] is None and "price_source" not in row
    assert row["spoken_price"] == {"words": "pachpan mein", "paisa": 5500}
    assert draft["paid_paisa"] is None and "paid_source" not in draft  # no total from an unconfirmed price


def test_a_spoken_price_and_quantity_for_another_unit_are_dropped(monkeypatch):
    extraction = _entry(price=(5500, "pachpan mein"), unit="kilo")
    draft, _ = _draft(monkeypatch, "Aslam ko ek kilo doodh pachpan mein becha", extraction, {"pachpan mein": "55"})
    row, = draft["lines"]
    assert row["quantity"] is None and row["unit_price_paisa"] is None
    assert "spoken_price" not in row and "spoken_quantity" not in row


def test_cash_said_in_words_is_not_replaced_by_the_total(monkeypatch):
    extraction = _entry(price=(5500, "55 mein"), paid=(10000, "sau"))
    draft, _ = _draft(monkeypatch, "Aslam ko ek doodh 55 mein becha, sau cash", extraction, {"sau": "100"})
    assert draft["paid_paisa"] is None and "paid_source" not in draft
    assert draft["spoken_paid"] == {"words": "sau", "paisa": 10000}


@pytest.mark.parametrize(("rupees", "quoted_unit", "offered"), [
    ("65", None, {"words": "painsath", "paisa": 6500}),  # it was the price
    ("", "painsath", None),  # not an amount: the line is left as the entry reading gave it
])
def test_a_number_word_read_as_the_unit_is_offered_as_the_price(monkeypatch, rupees, quoted_unit, offered):
    draft, asked = _draft(monkeypatch, "Aslam ko ek doodh painsath mein becha", _entry(unit="painsath"),
                          {"painsath": rupees})
    row, = draft["lines"]
    assert asked == ["ek", "painsath"] and row.get("spoken_price") == offered
    assert "price_source" not in row
    if quoted_unit:  # an unknown unit blocks the figures
        assert row["quantity"] is None and any("bottle" in issue for issue in draft["issues"])
    else:
        assert row["quantity"] == "1"


@pytest.mark.parametrize("unit", ["botal", "kilo", "doodh"])
def test_a_known_unit_or_the_products_name_is_not_sent_to_the_reader(monkeypatch, unit):
    _, asked = _draft(monkeypatch, f"Aslam ko ek {unit} doodh becha", _entry(unit=unit))
    assert asked == ["ek"]
