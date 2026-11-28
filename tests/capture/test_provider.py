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
    from qwiklog import gateway

    def structured(role, instruction, text, schema):
        assert role == "entry" and text == _TEXT
        for obj in [schema, *schema["$defs"].values()]:
            assert obj["additionalProperties"] is False
            assert set(obj["required"]) == set(obj["properties"])
        return _extraction()

    monkeypatch.setattr(gateway, "structured", structured)
    assert provider.extract_mentions(_TEXT) == {
        "kind": "sale",
        "lines": [{"product": "chai", "quantity": "2", "unit": "packet", "unit_price_paisa": 12550}],
        "party": "Sam", "paid_paisa": 0, "discount_paisa": 0, "issues": [],
    }


@pytest.mark.parametrize(("field", "value"), [
    ("unit_price_paisa", {"value": 99999, "source": "125.50 rupay each"}),
    ("quantity", {"value": "1e12", "source": "do"}),
    ("quantity", {"value": "0.00", "source": "do"}),
    ("quantity", {"value": 2, "source": "do"}),
    ("unit_price_paisa", {"value": True, "source": "125.50"}),
    ("unit_price_paisa", {"value": -1, "source": "125.50"}),
    ("unit_price_paisa", {"value": 10**30, "source": "125.50"}),
    ("unit_price_paisa", {"value": 12550, "source": "unspoken price"}),
    ("unit", "cartons"),
    ("catalog_id", "generated ID"),
])
def test_unusable_or_ungrounded_fields_fail_closed(monkeypatch, field, value):
    from qwiklog import gateway

    extraction = _extraction()
    extraction["lines"][0][field] = value
    monkeypatch.setattr(gateway, "structured", lambda *_: extraction)
    with pytest.raises(Problem) as exc:
        provider.extract_mentions(_TEXT)
    assert exc.value.status == 502


def test_source_amount_without_per_unit_basis_stays_unresolved(monkeypatch):
    from qwiklog import gateway

    extraction = _extraction()
    extraction["lines"][0]["unit_price_paisa"]["source"] = "125.50 rupay"
    monkeypatch.setattr(gateway, "structured", lambda *_: extraction)
    result = provider.extract_mentions(_TEXT.replace("rupay each", "rupay"))
    assert result["lines"][0]["quantity"] == "2"
    assert result["lines"][0]["unit_price_paisa"] is None
    assert any("whole bill" in issue for issue in result["issues"])
