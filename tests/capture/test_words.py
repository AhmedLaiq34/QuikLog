"""Code checks on what the words state, used after the model has read them."""
import pytest

from qwiklog.capture import provider, words


@pytest.mark.parametrize(("text", "full_cash"), [
    ("2 doodh cash mein becha", True), ("paisay de diye", True), ("نقد بیچی", True), ("paid in full", True),
    ("cash nahi diya", False), ("200 cash baqi udhaar", False), ("no cash", False), ("doodh diya", False),
])
def test_only_unqualified_cash_words_fill_the_total(text, full_cash):
    assert words.states_full_cash(text) is full_cash


@pytest.mark.parametrize(("text", "credit"), [
    ("udhaar diye", True), ("سب ادھار", True), ("on credit", True), ("udhar", True), ("cash diye", False),
])
def test_credit_words(text, credit):
    assert words.states_credit(text) is credit


@pytest.mark.parametrize(("text", "used", "spare"), [
    ("2 doodh 150 each", ["2", 150], False), ("2 doodh 160 mein", ["2"], True),
    ("1,000 cash diye", [1000], False), ("۲ دودھ", ["2"], False), ("95 gram chai 1 packet", ["1"], True),
])
def test_a_figure_the_draft_does_not_account_for(text, used, spare):
    assert words.unused_figures(text, used) is spare


@pytest.mark.parametrize("value", ["دس", "do", "آدھا", "ڈیڑھ", "۱۰"])
def test_number_words_become_digits(value):
    assert words.quantity_from(value).replace(".", "").isdigit()


@pytest.mark.parametrize(("source", "has_basis"), [
    ("150 rupay kilo", True), ("100 rupay each", True), ("23 rupay fi jam", True), ("سو روپے فی کلو", True),
    ("150 ka", False), ("200 mein", False), ("150 rupay", False),
])
def test_what_makes_an_amount_a_unit_price(source, has_basis):
    assert bool(words.PRICE_BASIS.search(source)) is has_basis


def extraction(**changes):
    return {"kind": None, "lines": [], "party": None, "paid_paisa": None, "discount_paisa": None, "issues": [], **changes}


@pytest.mark.parametrize(("text", "paid", "expected"), [
    ("sab udhaar", {"value": 0, "source": "sab udhaar"}, 0),
    ("doodh diya", {"value": 0, "source": "diya"}, None),  # zero needs credit or no-cash words
    ("2 doodh paisay de diye", {"value": 30000, "source": "paisay de diye"}, None),  # the model computed it
    ("300 cash diye", {"value": 30000, "source": "300 cash"}, 30000),
])
def test_cash_is_only_what_the_words_state(monkeypatch, text, paid, expected):
    from qwiklog.ai import gateway

    monkeypatch.setattr(gateway, "structured", lambda *_: extraction(paid_paisa=paid))
    # "paisay de diye" holds no digits, so the number reader is asked. It answers that no amount was said.
    monkeypatch.setattr(provider.numbers, "read", lambda phrases: [None] * len(phrases))
    assert provider.extract_mentions(text)["paid_paisa"] == expected


def test_a_shortened_quote_still_counts_as_the_words(monkeypatch):
    from qwiklog.ai import gateway

    fact = {"value": "sale", "source": "bought ... from us"}
    monkeypatch.setattr(gateway, "structured", lambda *_: extraction(kind=fact))
    assert provider.extract_mentions("Hina bought 3 jam from us")["kind"] == "sale"
    assert provider.extract_mentions("Hina took from us, then bought")["kind"] is None  # parts out of order
