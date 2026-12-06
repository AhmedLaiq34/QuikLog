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


def test_the_template_schema_has_no_labels_and_no_titles(sent_to_gateway):
    # sent_to_gateway has built an entry's schema, which leaves the template alone.
    assert '"title"' not in json.dumps(review.TEMPLATE_SCHEMA)
    assert review.TEMPLATE_SCHEMA["properties"]["party"] == {"type": "string"}
    assert review.TEMPLATE_SCHEMA["$defs"]["_Line"]["properties"]["product"] == {"type": "string"}
    assert review.TEMPLATE_SCHEMA == review._SCHEMA


def _answering(monkeypatch, replies):
    """Groq answers the review with each reply in turn; returns the request bodies."""
    from tests.groq_stub import chat_response

    sent = []
    monkeypatch.setenv("GROQ_API_KEY", "test-only")
    monkeypatch.setenv("QWIKLOG_GROQ_FREE_PLAN_CONFIRMED", "1")

    def post(url, **kwargs):
        sent.append(kwargs["json"])
        return chat_response(replies[len(sent) - 1])

    monkeypatch.setattr(gateway.httpx, "post", post)
    return sent


SHOP = "22222222-2222-4222-8222-222222222222"


def test_on_a_strict_model_a_label_of_another_line_fails_with_no_reask(monkeypatch):
    """A1: strict mode (gpt-oss) does not run the gateway's check, and its enum is the union over the lines,
    so the label rule runs after the reply. It is the guard's 502, and nothing is asked again."""
    from qwiklog.errors import Problem

    monkeypatch.setenv("QWIKLOG_GROQ_MODEL_REVIEW", "openai/gpt-oss-120b")
    sent = _answering(monkeypatch, [reply(products=("p3", "p3"))])
    with gateway.trace(SHOP), pytest.raises(Problem) as raised:
        review.check(SENT, "words", 2)
    assert (raised.value.status, raised.value.message) == (502, review.NOT_OFFERED)
    assert len(sent) == 1 and sent[0]["response_format"]["type"] == "json_schema"
    assert "tools" not in sent[0] and "tool_choice" not in sent[0]


def test_on_qwen_a_label_of_another_line_is_asked_for_once_more(monkeypatch):
    monkeypatch.setenv("QWIKLOG_GROQ_MODEL_REVIEW", gateway.DEFAULT_MODEL)
    sent = _answering(monkeypatch, [reply(products=("p3", "p3")), reply()])
    with gateway.trace(SHOP):
        found = review.check(SENT, "words", 2)
    assert [line.product for line in found.lines] == ["p1", "p3"]
    assert len(sent) == 2 and 'line 1 product \\"p3\\" was not offered' in json.dumps(sent[1]["messages"][0])


def test_on_qwen_a_second_wrong_label_fails_with_the_guards_message(monkeypatch):
    from qwiklog.errors import Problem

    monkeypatch.setenv("QWIKLOG_GROQ_MODEL_REVIEW", gateway.DEFAULT_MODEL)
    _answering(monkeypatch, [reply(products=("p3", "p3"))] * 2)
    with gateway.trace(SHOP), pytest.raises(Problem) as raised:
        review.check(SENT, "words", 2)
    assert (raised.value.status, raised.value.message) == (502, review.NOT_OFFERED)
