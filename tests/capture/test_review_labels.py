"""The review may only answer with the labels it was offered."""
import json

import pytest
from evals.run import agree

from qwiklog.ai import gateway
from qwiklog.capture import review

SENT = json.dumps({"draft": {"kind": "sale"}, "records_data": {
    "party": ["c1", "c2"], "lines": [{"n": 1, "labels": ["p1", "p2"]}, {"n": 2, "labels": ["p3"]}], "names": {}}})


@pytest.fixture
def sent_to_gateway(monkeypatch):
    seen = {}

    def completion(role, instruction, text, response_format, output_tokens, check=None):
        seen.update(schema=response_format["json_schema"]["schema"], check=check)
        return agree(text), {}

    monkeypatch.setattr(gateway, "completion", completion)
    review.check(SENT, "words", 2)
    return seen


def reply(party="c1", products=("p1", "p3")):
    out = agree(SENT)
    out["party"] = party
    for line, product in zip(out["lines"], products):
        line["product"] = product
    return out


def test_the_schema_lists_exactly_the_offered_labels(sent_to_gateway):
    schema = sent_to_gateway["schema"]
    assert schema["properties"]["party"]["enum"] == ["c1", "c2", "ask", "none"]
    assert schema["$defs"]["_Line"]["properties"]["product"]["enum"] == ["p1", "p2", "ask", "none", "p3"]
    assert "title" not in json.dumps(schema)


@pytest.mark.parametrize("party, products", [("c2", ("p2", "p3")), ("ask", ("ask", "none")), ("none", ("none", "ask"))])
def test_offered_labels_ask_and_none_are_accepted(sent_to_gateway, party, products):
    sent_to_gateway["check"](reply(party, products))


def test_a_product_named_instead_of_labelled_is_refused(sent_to_gateway):
    with pytest.raises(ValueError, match='line 1 product "Milk" was not offered; use one of p1, p2, ask, none'):
        sent_to_gateway["check"](reply(products=("Milk", "p3")))


def test_a_party_named_instead_of_labelled_is_refused(sent_to_gateway):
    with pytest.raises(ValueError, match='party "Aslam" was not offered; use one of c1, c2, ask, none'):
        sent_to_gateway["check"](reply(party="Aslam"))


def test_a_label_offered_for_another_line_is_refused(sent_to_gateway):
    with pytest.raises(ValueError, match='line 1 product "p3" was not offered'):
        sent_to_gateway["check"](reply(products=("p3", "p3")))
