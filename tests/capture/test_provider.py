import json

import httpx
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


def _completion(extraction):
    return {"choices": [{"finish_reason": "stop", "message": {"content": json.dumps(extraction)}}]}


@pytest.fixture
def mock_provider(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "mock-secret")
    monkeypatch.delenv("QWIKLOG_CAPTURE_MODEL", raising=False)
    monkeypatch.delenv("QWIKLOG_TRANSCRIPTION_MODEL", raising=False)
    requests = []
    response = httpx.Response(200, json={})

    def handle(request):
        requests.append(request)
        if isinstance(response, Exception):
            raise response
        return response

    def reply(value):
        nonlocal response
        response = value
        return requests

    with httpx.Client(transport=httpx.MockTransport(handle)) as client:
        monkeypatch.setattr(provider.httpx, "post", client.post)
        yield reply


def test_extraction_sends_source_and_strict_schema(mock_provider):
    requests = mock_provider(httpx.Response(200, json=_completion(_extraction())))
    assert provider.extract_mentions(_TEXT) == {
        "kind": "sale",
        "lines": [{"product": "chai", "quantity": "2", "unit": "packet", "unit_price_paisa": 12550}],
        "party": "Sam", "paid_paisa": 0, "discount_paisa": 0, "issues": [],
    }
    request, = requests
    assert str(request.url) == "https://api.openai.com/v1/chat/completions"
    assert request.headers["Authorization"] == "Bearer mock-secret"
    payload = json.loads(request.content)
    assert payload["store"] is False
    assert payload["model"] == "gpt-4o-mini"
    assert payload["messages"][-1] == {"role": "user", "content": _TEXT}
    assert payload["response_format"]["type"] == "json_schema"
    contract = payload["response_format"]["json_schema"]
    assert contract["strict"] is True
    schema = contract["schema"]
    for obj in [schema, *schema["$defs"].values()]:
        assert obj["additionalProperties"] is False
        assert set(obj["required"]) == set(obj["properties"])


def test_nulls_and_clarifications_are_preserved(mock_provider, monkeypatch):
    monkeypatch.setenv("QWIKLOG_CAPTURE_MODEL", "configured-model")
    issue = "What does bees kam apply to?"
    extraction = {
        "kind": None,
        "lines": [{"product": "chai", "quantity": None, "unit": None, "unit_price_paisa": None}],
        "party": None, "paid_paisa": None, "discount_paisa": None, "issues": [issue],
    }
    requests = mock_provider(httpx.Response(200, json=_completion(extraction)))
    result = provider.extract_mentions("chai, bees kam")
    assert result == {**extraction, "discount_paisa": 0}
    assert json.loads(requests[0].content)["model"] == "configured-model"


@pytest.mark.parametrize(("field", "value"), [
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
def test_unusable_or_ungrounded_fields_fail_closed(mock_provider, field, value):
    extraction = _extraction()
    extraction["lines"][0][field] = value
    mock_provider(httpx.Response(200, json=_completion(extraction)))
    with pytest.raises(Problem) as exc:
        provider.extract_mentions(_TEXT)
    assert exc.value.status == 502


@pytest.mark.parametrize(("response", "status"), [
    (httpx.Response(401, text="mock-secret"), 503),
    (httpx.Response(429, text="mock-secret"), 503),
    (httpx.Response(500, text="mock-secret"), 502),
    (httpx.ReadTimeout("mock-secret"), 504),
    (httpx.ConnectError("mock-secret"), 503),
    (httpx.Response(200, text="mock-secret"), 502),
    (httpx.Response(200, json={"choices": []}), 502),
    (httpx.Response(200, json={"choices": [{"message": {"refusal": "mock-secret"}, "finish_reason": "stop"}]}), 422),
    (httpx.Response(200, json={"choices": [{"message": {}, "finish_reason": "length"}]}), 502),
    (httpx.Response(200, json={"choices": [{"message": {}, "finish_reason": "content_filter"}]}), 422),
])
def test_provider_errors_reveal_neither_input_nor_provider_message(mock_provider, response, status):
    mock_provider(response)
    with pytest.raises(Problem) as exc:
        provider.extract_mentions(_TEXT)
    assert exc.value.status == status
    assert "mock-secret" not in str(exc.value)
    assert _TEXT not in str(exc.value)


def test_missing_key_prevents_request(mock_provider, monkeypatch):
    requests = mock_provider(httpx.Response(200, json={}))
    monkeypatch.delenv("OPENAI_API_KEY")
    with pytest.raises(Problem) as exc:
        provider.extract_mentions(_TEXT)
    assert exc.value.status == 503
    assert requests == []


@pytest.mark.parametrize(("mime", "suffix"), list(provider.AUDIO_SUFFIXES.items()))
def test_transcription_posts_typed_multipart_audio(mock_provider, mime, suffix):
    transcript = "شازیہ نے آدھا کلو چائے خریدی۔"
    requests = mock_provider(httpx.Response(200, json={"text": transcript}))
    assert provider.transcribe_openai(b"mock recording bytes", mime) == transcript
    request, = requests
    assert str(request.url) == "https://api.openai.com/v1/audio/transcriptions"
    assert request.headers["Content-Type"].startswith("multipart/form-data; boundary=")
    assert f'name="file"; filename="recording{suffix}"'.encode() in request.content
    assert f"Content-Type: {mime}".encode() in request.content
    assert b"mock recording bytes" in request.content
    assert b'name="model"\r\n\r\nwhisper-1' in request.content
    assert b'name="response_format"\r\n\r\njson' in request.content


@pytest.mark.parametrize(("text", "status"), [("   ", 422), (None, 502), (["foo"], 502)])
def test_unusable_transcript(mock_provider, monkeypatch, text, status):
    monkeypatch.setenv("QWIKLOG_TRANSCRIPTION_MODEL", "configured-stt")
    requests = mock_provider(httpx.Response(200, json={"text": text}))
    with pytest.raises(Problem) as exc:
        provider.transcribe_openai(b"audio", "audio/wav")
    assert exc.value.status == status
    assert b"configured-stt" in requests[0].content


def test_unknown_mime_rejected_before_request(mock_provider):
    requests = mock_provider(httpx.Response(200, json={}))
    with pytest.raises(Problem) as exc:
        provider.transcribe_openai(b"audio", "application/octet-stream")
    assert exc.value.status == 415
    assert requests == []
