import pytest

from qwiklog.capture import provider
from qwiklog.errors import Problem
from tests.capture.stub import run


def _product(name, unit):
    return {"id": name, "name": name, "unit": unit, "sale_price_paisa": 15000, "aliases": []}


_CATALOG = {"products": [_product("chai", "packet"), _product("doodh", "bottle")],
            "parties": [{"id": "Sam", "name": "Sam", "role": "customer", "aliases": []}]}
_TEXT = "Sam ko do chai packet 125.50 rupay each beche, sab udhaar."


def _extraction():
    return {
        "kind": {"value": "sale", "source": "beche"},
        "lines": [{
            "product": "chai", "terms": ["chai", "tea"],
            "quantity": {"value": "2", "source": "do", "written": "words"},
            "unit": "packet",
            "unit_price_paisa": {"value": 12550, "source": "125.50 rupay each", "written": "digits"},
        }],
        "party": "Sam", "party_terms": ["Sam"],
        "paid_paisa": {"value": 0, "source": "sab udhaar", "written": "words"},
        "discount_paisa": None,
        "issues": [],
    }


def _extract(monkeypatch, extraction, text=_TEXT, readings=()):
    """The draft, and the issues without the standard one."""
    draft = run(monkeypatch, text, extraction, _CATALOG, numbers={"do": "2", **dict(readings)})
    return draft, draft["issues"][1:]


_LINE = {"product_id": "chai", "quantity": "2", "unit_price_paisa": 12550}


def test_extraction_uses_strict_schema_and_only_source_words(monkeypatch):
    from qwiklog.ai import gateway

    def structured(role, instruction, text, schema, check=None):
        assert role == "entry" and text == _TEXT
        for obj in [schema, *schema["$defs"].values()]:
            assert obj["additionalProperties"] is False
            assert set(obj["required"]) == set(obj["properties"])
        assert "terms" in schema["$defs"]["_Line"]["properties"] and "party_terms" in schema["properties"]
        return _extraction()

    monkeypatch.setattr(gateway, "structured", structured)
    assert provider.read(_TEXT).model_dump() == _extraction()


@pytest.mark.parametrize(("field", "value"), [
    ("quantity", {"value": 2, "source": "do", "written": "words"}),
    ("quantity", {"value": "2", "source": "do"}),  # the reply must say how it was written
    ("unit_price_paisa", {"value": True, "source": "125.50", "written": "digits"}),
    ("catalog_id", "generated ID"),
])
def test_a_reply_that_breaks_the_schema_is_refused(monkeypatch, field, value):
    extraction = _extraction()
    extraction["lines"][0][field] = value
    with pytest.raises(Problem) as exc:
        _extract(monkeypatch, extraction)
    assert exc.value.status == 502


def _digits(value, source):
    return {"value": value, "source": source, "written": "digits"}


@pytest.mark.parametrize(("field", "value"), [
    ("unit_price_paisa", _digits(99999, "125.50 rupay each")),
    ("unit_price_paisa", _digits(-1, "125.50 rupay each")),
    ("unit_price_paisa", _digits(10**30, "125.50 rupay each")),
    ("unit_price_paisa", _digits(12550, "unspoken price")),
    ("quantity", {"value": "1e12", "source": "do", "written": "words"}),
    ("quantity", {"value": "0.00", "source": "do", "written": "words"}),
    ("unit", "cartons"),
    ("product", "doodh"),
])
def test_an_unverifiable_field_is_blanked_and_flagged_and_the_rest_kept(monkeypatch, field, value):
    extraction = _extraction()
    extraction["lines"][0][field] = value
    draft, issues = _extract(monkeypatch, extraction)
    row, = draft["lines"]
    expected = dict(_LINE)
    if field == "quantity":  # the number reader's 2 differs from this, so it is only offered
        expected.update(quantity=None, spoken_quantity={"words": "do", "value": "2"})
        assert issues == []
    else:
        if field == "unit_price_paisa":
            expected["unit_price_paisa"] = None
        if field == "product":
            expected.update(product_id=None, quoted_unit="packet")
        assert issues and all(issue.startswith("Line 1") for issue in issues)
    assert row == expected
    assert (draft["kind"], draft["party_id"], draft["paid_paisa"]) == ("sale", "Sam", 0)


def test_phrases_match_despite_case_spacing_and_urdu_digits(monkeypatch):
    extraction = _extraction()
    extraction["party"] = "sam"
    extraction["lines"][0]["unit_price_paisa"] = _digits(12550, "125.50  RUPAY each")
    extraction["lines"][0]["quantity"] = _digits("2", "۲")
    draft, issues = _extract(monkeypatch, extraction, _TEXT.replace("ko do", "ko 2"))
    assert issues == []
    assert draft["lines"] == [_LINE] and draft["party_id"] == "Sam"


@pytest.mark.parametrize(("field", "value", "key"), [
    ("kind", {"value": "sale", "source": "sold"}, "kind"),
    ("party", "Kamran", "party_id"),
    ("paid_paisa", _digits(900, "sab udhaar 9 diye"), "paid_paisa"),
    ("discount_paisa", {"value": 100, "source": "one rupee off", "written": "words"}, "discount_paisa"),
])
def test_an_unverifiable_total_stays_blank_never_zero(monkeypatch, field, value, key):
    draft, issues = _extract(monkeypatch, {**_extraction(), field: value})
    assert draft[key] is None and draft["lines"][0]["quantity"] == "2"
    assert issues[0].startswith(("Transaction type", "Customer or supplier", "Cash paid", "Discount"))


def test_source_amount_without_per_unit_basis_stays_unresolved(monkeypatch):
    extraction = _extraction()
    extraction["lines"][0]["unit_price_paisa"]["source"] = "125.50 rupay"
    draft, issues = _extract(monkeypatch, extraction, _TEXT.replace("rupay each", "rupay"))
    assert draft["lines"][0]["quantity"] == "2"
    assert draft["lines"][0]["unit_price_paisa"] is None
    assert any("whole bill" in issue for issue in issues)


def _priced(monkeypatch, text, quote, rupees):
    """Two units of milk whose price the model quotes as `quote` and reads as `rupees`."""
    extraction = {**_extraction(), "kind": {"value": "sale", "source": "becha"}, "paid_paisa": None, "lines": [{
        "product": "doodh", "terms": [], "quantity": _digits("2", "2"), "unit": None,
        "unit_price_paisa": _digits(rupees * 100, quote)}]}
    draft, issues = _extract(monkeypatch, extraction, text)
    return draft["lines"][0]["unit_price_paisa"], issues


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
    extraction = {**_extraction(), "paid_paisa": _digits(99900, "rs150 diye, 100 baqi")}
    draft, issues = _extract(monkeypatch, extraction, _TEXT.replace("sab udhaar", "rs150 diye, 100 baqi"))
    assert draft["paid_paisa"] is None
    assert "Cash paid: the number read from “rs150 diye, 100 baqi” could not be verified. Enter it." in issues
