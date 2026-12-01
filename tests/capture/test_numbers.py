"""Amounts said in words are read by their own model call and offered, never filled in."""
import pytest

from qwiklog import capture
from qwiklog.capture import numbers, provider
from qwiklog.errors import Problem


def _reader(monkeypatch, rupees, calls=None):
    from qwiklog.ai import gateway

    def completion(role, instruction, text, response_format, output_tokens):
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
    assert "55 pachpan" in instruction and "55 پچپن" in instruction and cap == 160


def test_reader_with_no_phrases_makes_no_call(monkeypatch):
    from qwiklog.ai import gateway

    monkeypatch.setattr(gateway, "completion", lambda *_: pytest.fail("unexpected call"))
    assert numbers.read([]) == []


@pytest.mark.parametrize("rupees", ["0", "-5", "5.555", "1e3", " "])
def test_reader_never_suggests_zero_or_a_malformed_amount(monkeypatch, rupees):
    _reader(monkeypatch, [rupees])
    assert numbers.read(["kuch"]) == [None]


def test_reader_matches_answers_by_number_not_order(monkeypatch):
    from qwiklog.ai import gateway

    monkeypatch.setattr(gateway, "completion", lambda *_: ({"amounts": [{"n": 2, "rupees": "300"}]}, {}))
    assert numbers.read(["pachpan", "teen sau"]) == [None, 30000]


def test_a_reply_of_the_wrong_shape_is_an_error(monkeypatch):
    from qwiklog.ai import gateway

    monkeypatch.setattr(gateway, "completion", lambda *_: ({"amount": "55"}, {}))
    with pytest.raises(Problem) as raised:
        numbers.read(["pachpan"])
    assert raised.value.status == 502


def _extraction(price=None, paid=None, discount=None, quantity=("1", "ek")):
    return {
        "kind": {"value": "sale", "source": "becha"},
        "lines": [{"product": "doodh", "quantity": {"value": quantity[0], "source": quantity[1]}, "unit": None,
                   "unit_price_paisa": price and {"value": price[0], "source": price[1]}}],
        "party": "Aslam", "paid_paisa": paid and {"value": paid[0], "source": paid[1]},
        "discount_paisa": discount and {"value": discount[0], "source": discount[1]}, "issues": [],
    }


def _mentions(monkeypatch, text, extraction, readings):
    from qwiklog.ai import gateway

    asked = []
    monkeypatch.setattr(gateway, "structured", lambda *_: extraction)
    monkeypatch.setattr(numbers, "read", lambda phrases: asked.append(phrases) or readings[:len(phrases)])
    return provider.extract_mentions(text), asked


def test_a_price_said_in_words_is_offered_not_filled(monkeypatch):
    text = "Aslam ko ek doodh pachpan mein becha"
    mentions, asked = _mentions(monkeypatch, text, _extraction(price=(5000, "pachpan mein")), [5500])
    line, = mentions["lines"]
    assert line["unit_price_paisa"] is None and line["price_stated"] is True
    assert line["spoken_price"] == {"words": "pachpan mein", "paisa": 5500}
    assert asked == [["pachpan mein"]]


def test_digits_are_used_as_before_and_the_reader_is_not_called(monkeypatch):
    text = "Aslam ko ek doodh 55 mein becha"
    mentions, asked = _mentions(monkeypatch, text, _extraction(price=(5500, "55 mein")), [])
    assert mentions["lines"][0]["unit_price_paisa"] == 5500 and "spoken_price" not in mentions["lines"][0]
    assert asked == []


def test_cash_and_discount_said_in_words_share_one_reading(monkeypatch):
    text = "Aslam ko ek doodh 200 mein becha, sau diye, bees kam kiye"
    extraction = _extraction(price=(20000, "200 mein"), paid=(10000, "sau diye"), discount=(2000, "bees kam"))
    mentions, asked = _mentions(monkeypatch, text, extraction, [2000, 10000])
    assert asked == [["bees kam", "sau diye"]]
    assert mentions["paid_paisa"] is None and mentions["spoken_paid"] == {"words": "sau diye", "paisa": 10000}
    assert mentions["discount_paisa"] is None and mentions["spoken_discount"] == {"words": "bees kam", "paisa": 2000}


def test_zero_cash_from_udhaar_is_not_read(monkeypatch):
    text = "Aslam ko ek doodh 55 mein udhaar becha"
    mentions, asked = _mentions(monkeypatch, text, _extraction(price=(5500, "55 mein"), paid=(0, "udhaar")), [])
    assert mentions["paid_paisa"] == 0 and asked == []


def test_a_bill_amount_in_words_is_still_asked_about_not_read(monkeypatch):
    text = "Aslam ko do doodh do sau ka becha"
    mentions, asked = _mentions(monkeypatch, text, _extraction(price=(10000, "do sau ka"), quantity=("2", "do")), [])
    assert asked == [] and "spoken_price" not in mentions["lines"][0]
    assert any("one unit or the whole bill" in issue for issue in mentions["issues"])


def test_a_cash_phrase_with_no_amount_leaves_no_suggestion(monkeypatch):
    text = "Aslam ko ek doodh 55 mein becha, paisay de diye"
    mentions, asked = _mentions(monkeypatch, text,
                                _extraction(price=(5500, "55 mein"), paid=(5500, "paisay de diye")), [None])
    assert asked == [["paisay de diye"]]
    assert mentions["paid_paisa"] is None and "spoken_paid" not in mentions
    assert "paisay de diye" not in mentions["accounted"]


CATALOG = {
    "products": [{"id": "p1", "name": "Milk", "aliases": ["doodh"], "unit": "bottle", "sale_price_paisa": 15000}],
    "parties": [{"id": "c1", "name": "Aslam", "aliases": [], "role": "customer"}],
}


def _draft(monkeypatch, mentions):
    monkeypatch.setattr(capture.provider, "extract_mentions", lambda _: mentions)
    monkeypatch.setattr(capture.gateway, "audit", lambda *_, **__: None)
    return capture.extract("Aslam ko ek doodh pachpan mein becha, cash", CATALOG)


def _said(**line):
    return {"kind": "sale", "party": "Aslam", "paid_paisa": None, "discount_paisa": 0, "issues": [],
            "lines": [{"product": "doodh", "quantity": "1", "unit": None, "unit_price_paisa": None,
                       "price_stated": True, "spoken_price": {"words": "pachpan mein", "paisa": 5500}, **line}],
            "accounted": ["ek", "pachpan mein"]}


def test_a_spoken_price_never_becomes_the_catalogue_price(monkeypatch):
    line, = _draft(monkeypatch, _said())["lines"]
    assert line["unit_price_paisa"] is None and "price_source" not in line
    assert line["spoken_price"] == {"words": "pachpan mein", "paisa": 5500}


def test_a_spoken_price_for_another_unit_is_dropped(monkeypatch):
    line, = _draft(monkeypatch, _said(unit="kilo"))["lines"]
    assert line["unit_price_paisa"] is None and "spoken_price" not in line


def test_cash_said_in_words_is_not_replaced_by_the_total(monkeypatch):
    mentions = {**_said(unit_price_paisa=5500, spoken_price=None), "spoken_paid": {"words": "sau", "paisa": 10000}}
    mentions["lines"][0].pop("spoken_price")
    draft = _draft(monkeypatch, mentions)
    assert draft["paid_paisa"] is None and "paid_source" not in draft
    assert draft["spoken_paid"] == {"words": "sau", "paisa": 10000}


@pytest.mark.parametrize(("reading", "unit", "offered"), [
    (6500, None, {"words": "painsath", "paisa": 6500}),  # it was the price
    (None, "painsath", None),  # not an amount: the line is left as the entry reading gave it
])
def test_a_number_word_read_as_the_unit_is_offered_as_the_price(monkeypatch, reading, unit, offered):
    extraction = _extraction()
    extraction["lines"][0]["unit"] = "painsath"
    mentions, asked = _mentions(monkeypatch, "Aslam ko ek doodh painsath mein becha", extraction, [reading])
    line, = mentions["lines"]
    assert asked == [["painsath"]] and line["quantity"] == "1"
    assert line["unit"] == unit and line.get("spoken_price") == offered
    assert line["price_stated"] is (offered is not None)


@pytest.mark.parametrize("unit", ["botal", "kilo", "doodh"])
def test_a_known_unit_or_the_products_name_is_not_sent_to_the_reader(monkeypatch, unit):
    extraction = _extraction()
    extraction["lines"][0]["unit"] = unit
    _, asked = _mentions(monkeypatch, f"Aslam ko ek {unit} doodh becha", extraction, [])
    assert asked == []
