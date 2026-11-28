import pytest

from qwiklog import capture
from qwiklog.errors import Problem


CATALOG = {
    "products": [{"id": "milk-shop-a", "name": "Full Cream Milk 1 L", "unit": "bottle",
                  "sale_price_paisa": 15000, "aliases": ["milk", "دودھ"]}],
    "parties": [
        {"id": "supplier", "name": "Noor", "role": "supplier", "aliases": ["shop"]},
        {"id": "customer", "name": "Aslam", "role": "customer", "aliases": ["shop"]},
    ],
}


def test_model_resolves_only_in_supplied_catalogue_and_role(monkeypatch):
    monkeypatch.setenv("QWIKLOG_CAPTURE_MODE", "groq")
    proposal = {
        "kind": "sale", "party": "SHOP", "paid_paisa": None, "discount_paisa": 0,
        "lines": [{"product": "دودھ", "quantity": "2", "unit": "بوتلیں", "unit_price_paisa": 15000}],
        "issues": ["Check the stated date."],
    }
    monkeypatch.setattr(capture.provider, "extract_mentions", lambda text: proposal)
    result = capture.extract("نقد یا ادھار؟", CATALOG)
    assert result["party_id"] == "customer"
    assert result["paid_paisa"] is None
    assert result["lines"] == [{"product_id": "milk-shop-a", "quantity": "2", "unit_price_paisa": 15000}]
    assert "Check the stated date." in result["issues"]
    assert any("original words" in issue for issue in result["issues"])

    result = capture.extract("نقد یا ادھار؟", {"products": [], "parties": []})
    assert result["party_id"] is None
    assert result["lines"][0]["product_id"] is None


def test_model_never_converts_unmapped_units_or_chooses_a_colliding_alias(monkeypatch):
    monkeypatch.setenv("QWIKLOG_CAPTURE_MODE", "groq")
    proposal = {
        "kind": "purchase", "party": "Noor", "paid_paisa": 0, "discount_paisa": 0,
        "lines": [{"product": "milk", "quantity": "2", "unit": "cases", "unit_price_paisa": 12000}],
        "issues": [],
    }
    monkeypatch.setattr(capture.provider, "extract_mentions", lambda text: proposal)
    result = capture.extract("Buy two cases of milk from Noor on credit.", CATALOG)
    assert result["lines"] == [{"product_id": "milk-shop-a", "quantity": None, "unit_price_paisa": None}]
    assert any("bottle" in issue for issue in result["issues"])
    ambiguous = [*CATALOG["products"], {**CATALOG["products"][0], "id": "milk-b"}]
    result = capture.extract("Buy milk.", {**CATALOG, "products": ambiguous})
    assert result["lines"][0]["product_id"] is None
    assert any("Several product" in issue for issue in result["issues"])


@pytest.mark.parametrize("text", [" ", "", "x" * 4001])
def test_invalid_text_precedes_provider_request(monkeypatch, text):
    monkeypatch.setenv("QWIKLOG_CAPTURE_MODE", "groq")
    monkeypatch.setattr(capture.provider, "extract_mentions", lambda _: pytest.fail("unexpected call"))
    with pytest.raises(Problem) as raised:
        capture.extract(text, CATALOG)
    assert raised.value.status == 422


def test_openai_key_alone_never_enables_providers(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "test-value")
    monkeypatch.delenv("QWIKLOG_CAPTURE_MODE", raising=False)
    monkeypatch.delenv("QWIKLOG_TRANSCRIPTION_MODE", raising=False)
    monkeypatch.setattr(capture.provider, "extract_mentions", lambda *_a, **_k: pytest.fail("unexpected call"))
    result = capture.extract("Sold 2 bottles of milk to Aslam at PKR 150 each on credit", CATALOG)
    assert result["kind"] == "sale"
    assert result["issues"] == []
    with pytest.raises(Problem) as raised:
        capture.transcribe(b"mock", "audio/webm")
    assert raised.value.status == 503


@pytest.mark.parametrize(("data", "mime", "status"), [
    (b"", "audio/wav", 422), (b"mock", "text/html", 415),
    (bytes(capture.MAX_AUDIO_BYTES + 1), "audio/webm", 413),
], ids=["empty", "unsupported type", "oversize"])
def test_invalid_audio_precedes_provider_request(monkeypatch, data, mime, status):
    monkeypatch.setenv("QWIKLOG_TRANSCRIPTION_MODE", "openai")
    monkeypatch.setattr(capture.provider, "extract_mentions", lambda *_a, **_k: pytest.fail("unexpected call"))
    with pytest.raises(Problem) as raised:
        capture.transcribe(data, mime)
    assert raised.value.status == status


def test_old_paid_settings_fail_closed(monkeypatch):
    monkeypatch.setenv("QWIKLOG_CAPTURE_MODE", "openai")
    monkeypatch.setenv("QWIKLOG_TRANSCRIPTION_MODE", "openai")
    with pytest.raises(Problem) as entry:
        capture.extract("Purchase", CATALOG)
    assert entry.value.status == 503
    with pytest.raises(Problem) as audio:
        capture.transcribe(b"audio", "audio/webm")
    assert audio.value.status == 503


def test_missing_product_keeps_spoken_figures_in_review(monkeypatch):
    monkeypatch.setenv("QWIKLOG_CAPTURE_MODE", "groq")
    monkeypatch.setattr(capture.provider, "extract_mentions", lambda _: {
        "kind": "purchase", "party": "Noor", "paid_paisa": None, "discount_paisa": 0,
        "lines": [{"product": None, "quantity": "10", "unit": "bottles", "unit_price_paisa": 10000}],
        "issues": [],
    })
    result = capture.extract("Noor se 10 bottles khareedi 100 rupay each ki.", CATALOG)
    assert result["party_id"] == "supplier"
    assert result["lines"] == [{"product_id": None, "quantity": "10", "quoted_unit": "bottle", "unit_price_paisa": 10000}]
    assert result["paid_paisa"] is None
