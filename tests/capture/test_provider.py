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
