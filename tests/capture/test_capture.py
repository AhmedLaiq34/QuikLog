import pytest

from evals.run import exact_search
from qwiklog import capture
from qwiklog.ai import gateway
from qwiklog.errors import Problem
from tests.capture.stub import fact, line, reading, run


CATALOG = {
    "products": [{"id": "milk-shop-a", "name": "Full Cream Milk 1 L", "unit": "bottle",
                  "sale_price_paisa": 15000, "aliases": ["milk", "دودھ"]}],
    "parties": [
        {"id": "supplier", "name": "Noor", "role": "supplier", "aliases": ["shop"]},
        {"id": "customer", "name": "Aslam", "role": "customer", "aliases": ["shop"]},
    ],
}


def test_records_come_only_from_the_search_for_the_role_of_the_kind(monkeypatch):
    read = reading([line("دودھ", fact("2", "2"), "بوتلیں", fact(15000, "150 فی"))], party="SHOP",
                   issues=["Check the stated date."])
    text = "shop ko 2 بوتلیں دودھ 150 فی becha"
    result = run(monkeypatch, text, read, CATALOG)
    assert result["party_id"] == "customer"
    assert result["paid_paisa"] is None
    assert result["lines"] == [{"product_id": "milk-shop-a", "quantity": "2", "unit_price_paisa": 15000}]
    assert "Check the stated date." in result["issues"]
    assert any("original words" in issue for issue in result["issues"])

    result = run(monkeypatch, text, read, {"products": [], "parties": []})
    assert result["party_id"] is None
    assert result["lines"][0]["product_id"] is None


def test_model_never_converts_unmapped_units_or_chooses_a_colliding_alias(monkeypatch):
    read = reading([line("milk", fact("2", "two"), "cases", fact(12000, "120 each"))], kind=("purchase", "Buy"),
                   party="Noor", paid=fact(0, "on credit"))
    text = "Buy two cases of milk from Noor at 120 each on credit."
    result = run(monkeypatch, text, read, CATALOG, numbers={"two": "2"})
    assert result["lines"] == [{"product_id": "milk-shop-a", "quantity": None, "unit_price_paisa": None}]
    assert any("bottle" in issue for issue in result["issues"])
    ambiguous = [*CATALOG["products"], {**CATALOG["products"][0], "id": "milk-b"}]
    result = run(monkeypatch, "Buy milk.", reading([line("milk")], kind=("purchase", "Buy")),
                 {**CATALOG, "products": ambiguous})
    assert result["lines"][0]["product_id"] is None
    assert result["lines"][0]["choices"] == ["milk-shop-a", "milk-b"]
    assert any("several records" in issue for issue in result["issues"])


@pytest.mark.parametrize("text", [" ", "", "x" * 4001])
def test_invalid_text_precedes_provider_request(monkeypatch, text):
    monkeypatch.setattr(gateway, "completion", lambda *_, **__: pytest.fail("unexpected call"))
    with pytest.raises(Problem) as raised:
        capture.extract(text, CATALOG, search=exact_search(CATALOG))
    assert raised.value.status == 422


def test_voice_stays_off_until_enabled_and_another_providers_key_changes_nothing(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "test-value")
    with pytest.raises(Problem) as raised, gateway.trace("11111111-1111-4111-8111-111111111111"):
        capture.extract("Sold 2 bottles of milk to Aslam at PKR 150 each on credit", CATALOG,
                        search=exact_search(CATALOG))
    assert raised.value.status == 503 and "not set up" in raised.value.message  # nothing substitutes for the model
    with pytest.raises(Problem) as audio:
        capture.transcribe(b"mock", "audio/webm")
    assert audio.value.status == 503


@pytest.mark.parametrize(("data", "mime", "status"), [
    (b"", "audio/wav", 422), (b"mock", "text/html", 415),
    (bytes(capture.MAX_AUDIO_BYTES + 1), "audio/webm", 413),
], ids=["empty", "unsupported type", "oversize"])
def test_invalid_audio_precedes_provider_request(monkeypatch, data, mime, status):
    monkeypatch.setenv("QWIKLOG_TRANSCRIPTION_MODE", "openai")
    monkeypatch.setattr(gateway, "completion", lambda *_a, **_k: pytest.fail("unexpected call"))
    with pytest.raises(Problem) as raised:
        capture.transcribe(data, mime)
    assert raised.value.status == status


def test_an_old_paid_speech_setting_fails_closed(monkeypatch):
    monkeypatch.setenv("QWIKLOG_TRANSCRIPTION_MODE", "openai")
    with pytest.raises(Problem) as audio:
        capture.transcribe(b"audio", "audio/webm")
    assert audio.value.status == 503


def test_missing_product_keeps_spoken_figures_in_review(monkeypatch):
    read = reading([line(None, fact("10", "10"), "bottles", fact(10000, "100 rupay each"))],
                   kind=("purchase", "khareedi"), party="Noor")
    result = run(monkeypatch, "Noor se 10 bottles khareedi 100 rupay each ki.", read, CATALOG)
    assert result["party_id"] == "supplier"
    assert result["lines"] == [{"product_id": None, "quantity": "10", "quoted_unit": "bottle", "unit_price_paisa": 10000}]
    assert result["paid_paisa"] is None
