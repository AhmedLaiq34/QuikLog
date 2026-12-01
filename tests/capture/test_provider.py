import pytest

from qwiklog.capture import provider
from qwiklog.errors import Problem


_TEXT = "Sam ko do chai packet 125.50 rupay each beche, sab udhaar."


def _extraction():
    return {
        "kind": {"value": "sale", "source": "beche"},
        "lines": [{
            "product": "chai",
            "quantity": {"value": "2", "source": "do"},
            "unit": "packet",
            "unit_price_paisa": {"value": 12550, "source": "125.50 rupay each"},
        }],
        "party": "Sam",
        "paid_paisa": {"value": 0, "source": "sab udhaar"},
        "discount_paisa": None,
        "issues": [],
    }


def test_extraction_uses_strict_schema_and_only_source_words(monkeypatch):
    from qwiklog.ai import gateway

    def structured(role, instruction, text, schema):
        assert role == "entry" and text == _TEXT
        for obj in [schema, *schema["$defs"].values()]:
            assert obj["additionalProperties"] is False
            assert set(obj["required"]) == set(obj["properties"])
        return _extraction()

    monkeypatch.setattr(gateway, "structured", structured)
    assert provider.extract_mentions(_TEXT) == {
        "kind": "sale",
        "lines": [{"product": "chai", "quantity": "2", "unit": "packet", "unit_price_paisa": 12550, "price_stated": True}],
        "party": "Sam", "paid_paisa": 0, "discount_paisa": 0, "issues": [],
        "accounted": ["do", "125.50 rupay each"],
    }


def _extract(monkeypatch, extraction, text=_TEXT):
    from qwiklog.ai import gateway

    monkeypatch.setattr(gateway, "structured", lambda *_: extraction)
    return provider.extract_mentions(text)


@pytest.mark.parametrize(("field", "value"), [
    ("quantity", {"value": 2, "source": "do"}),
    ("unit_price_paisa", {"value": True, "source": "125.50"}),
    ("catalog_id", "generated ID"),
])
def test_a_reply_that_breaks_the_schema_is_refused(monkeypatch, field, value):
    extraction = _extraction()
    extraction["lines"][0][field] = value
    with pytest.raises(Problem) as exc:
        _extract(monkeypatch, extraction)
    assert exc.value.status == 502


@pytest.mark.parametrize(("field", "value"), [
    ("unit_price_paisa", {"value": 99999, "source": "125.50 rupay each"}),
    ("unit_price_paisa", {"value": -1, "source": "125.50 rupay each"}),
    ("unit_price_paisa", {"value": 10**30, "source": "125.50 rupay each"}),
    ("unit_price_paisa", {"value": 12550, "source": "unspoken price"}),
    ("quantity", {"value": "1e12", "source": "do"}),
    ("quantity", {"value": "0.00", "source": "do"}),
    ("unit", "cartons"),
    ("product", "doodh"),
])
def test_an_unverifiable_field_is_blanked_and_named_and_the_rest_kept(monkeypatch, field, value):
    extraction = _extraction()
    extraction["lines"][0][field] = value
    result = _extract(monkeypatch, extraction)
    expected = {"product": "chai", "quantity": "2", "unit": "packet", "unit_price_paisa": 12550,
                "price_stated": True, field: None}
    assert result["lines"] == [expected]
    assert (result["kind"], result["party"], result["paid_paisa"]) == ("sale", "Sam", 0)
    assert len(result["issues"]) == 1 and result["issues"][0].startswith("Line 1 ")


def test_phrases_match_despite_case_spacing_and_urdu_digits(monkeypatch):
    extraction = _extraction()
    extraction["party"] = "sam"
    extraction["lines"][0]["unit_price_paisa"] = {"value": 12550, "source": "125.50  RUPAY each"}
    extraction["lines"][0]["quantity"] = {"value": "2", "source": "۲"}
    result = _extract(monkeypatch, extraction, _TEXT.replace("ko do", "ko 2"))
    assert result["issues"] == []
    assert (result["party"], result["lines"][0]["quantity"], result["lines"][0]["unit_price_paisa"]) == ("sam", "2", 12550)


@pytest.mark.parametrize(("field", "value", "key"), [
    ("kind", {"value": "sale", "source": "sold"}, "kind"),
    ("party", "Kamran", "party"),
    ("paid_paisa", {"value": 500, "source": "sab udhaar 9 diye"}, "paid_paisa"),
    ("discount_paisa", {"value": 100, "source": "one rupee off"}, "discount_paisa"),
])
def test_an_unverifiable_total_stays_blank_never_zero(monkeypatch, field, value, key):
    extraction = {**_extraction(), field: value}
    result = _extract(monkeypatch, extraction)
    assert result[key] is None and result["lines"][0]["quantity"] == "2"
    assert len(result["issues"]) == 1


def test_source_amount_without_per_unit_basis_stays_unresolved(monkeypatch):
    from qwiklog.ai import gateway

    extraction = _extraction()
    extraction["lines"][0]["unit_price_paisa"]["source"] = "125.50 rupay"
    monkeypatch.setattr(gateway, "structured", lambda *_: extraction)
    result = provider.extract_mentions(_TEXT.replace("rupay each", "rupay"))
    assert result["lines"][0]["quantity"] == "2"
    assert result["lines"][0]["unit_price_paisa"] is None
    assert any("whole bill" in issue for issue in result["issues"])


def _priced(monkeypatch, text, quote, rupees):
    """Two units of milk whose price the model quotes as `quote` and reads as `rupees`."""
    extraction = {**_extraction(), "kind": {"value": "sale", "source": "becha"}, "paid_paisa": None, "lines": [{
        "product": "doodh", "quantity": {"value": "2", "source": "2"}, "unit": None,
        "unit_price_paisa": {"value": rupees * 100, "source": quote}}]}
    result = _extract(monkeypatch, extraction, text)
    return result["lines"][0]["unit_price_paisa"], result["issues"]


def _after(quote):
    return f"Sam ko 2 doodh becha, {quote}", quote


@pytest.mark.parametrize(("text", "quote", "rupees"), [
    (*_after("rs150 each"), 150),
    (*_after("150rs each"), 150),
    (*_after("Rs.150 each"), 150),
    (*_after("1,500 each"), 1500),
    (*_after("1,50,000 each"), 150000),
    (*_after("۱۵۰ روپے فی"), 150),
    (*_after("2 rupay each"), 2),  # the quantity was said elsewhere, so this 2 is the price
    ("Sam ko 2 doodh 150 each becha", "2 doodh 150 each", 150),
    ("Sam ko 2 doodh 2 rupay each becha", "2 doodh 2 rupay each", 2),
])
def test_a_price_among_the_quotes_digits_is_kept(monkeypatch, text, quote, rupees):
    assert _priced(monkeypatch, text, quote, rupees) == (rupees * 100, [])


@pytest.mark.parametrize(("text", "quote", "rupees"), [
    (*_after("rs150 each"), 999),
    (*_after("150rs each"), 999),
    (*_after("1,500 each"), 999),
    (*_after("1,500 each"), 500),
    ("Sam ko 2 doodh 150 each becha", "2 doodh 150 each", 999),
    ("Sam ko 2 doodh 150 each becha", "2 doodh 150 each", 2),
    ("Sam ko 2 doodh pachpan each becha", "2 doodh pachpan each", 2),
])
def test_a_price_the_quotes_digits_do_not_hold_is_blanked_and_the_quote_named(monkeypatch, text, quote, rupees):
    price, issues = _priced(monkeypatch, text, quote, rupees)
    assert price is None
    assert issues == [f"Line 1 price: the number read from “{quote}” could not be verified. Enter it."]


def test_cash_not_among_the_quotes_digits_is_blanked(monkeypatch):
    extraction = {**_extraction(), "paid_paisa": {"value": 99900, "source": "rs150 diye, 100 baqi"}}
    result = _extract(monkeypatch, extraction, _TEXT.replace("sab udhaar", "rs150 diye, 100 baqi"))
    assert result["paid_paisa"] is None
    assert result["issues"] == ["Cash paid: the number read from “rs150 diye, 100 baqi” could not be verified. Enter it."]
