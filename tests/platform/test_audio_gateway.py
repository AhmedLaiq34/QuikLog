"""Free-plan transcription boundaries using a fabricated PCM clip and a mocked transport."""

from concurrent.futures import ThreadPoolExecutor
import io
import sqlite3
import wave

import httpx
import pytest

from qwiklog.ai import audio_gateway as audio
from qwiklog.capture import transcribe
from qwiklog.errors import Problem


def clip(seconds=1):
    buf = io.BytesIO()
    with wave.open(buf, "wb") as f:
        f.setparams((1, 2, audio.RATE, 0, "NONE", ""))
        f.writeframes(bytes(2 * audio.RATE * seconds))
    return buf.getvalue()


@pytest.fixture
def store(monkeypatch, tmp_path):
    path = tmp_path / "limits.sqlite"
    monkeypatch.setenv("QWIKLOG_GATEWAY_DB", str(path))
    monkeypatch.setenv("GROQ_API_KEY", "unusable-test-key")
    monkeypatch.setenv("QWIKLOG_GROQ_FREE_PLAN_CONFIRMED", "1")
    monkeypatch.setenv("QWIKLOG_TRANSCRIPTION_MODE", "groq")
    return path


def test_transcription_sends_only_canonical_frames_and_redacts_output(store, monkeypatch):
    def post(url, **kw):
        assert url == "https://api.groq.com/openai/v1/audio/transcriptions"
        assert kw["data"]["model"] == audio.MODEL
        name, data, mime = kw["files"]["file"]
        assert name == "entry.wav" and mime == "audio/wav"
        assert b"private metadata" not in data
        return httpx.Response(200, json={"text": "Noor se doodh khareeda."})
    monkeypatch.setattr(audio.httpx, "post", post)
    assert transcribe(clip() + b"private metadata", "audio/wav") == "Noor se doodh khareeda."
    with sqlite3.connect(store) as db:
        assert db.execute("SELECT seconds FROM audio_calls").fetchone()[0] == 10
        trace = db.execute("SELECT trace_id,fields FROM events").fetchall()
        assert len(trace) == 2 and trace[0][0] == trace[1][0]
        assert "Noor" not in str(trace) and "unusable-test-key" not in str(trace)


def test_audio_budget_atomic_and_retained_after_failure(store, monkeypatch):
    monkeypatch.setenv("QWIKLOG_GROQ_AUDIO_ASH", "10")
    monkeypatch.setattr(audio.httpx, "post", lambda *a, **k: httpx.Response(503))
    data = clip()
    def run(_):
        with pytest.raises(Problem) as failure:
            transcribe(data, "audio/wav")
        return failure.value.status
    with ThreadPoolExecutor(max_workers=2) as pool:
        assert sorted(pool.map(run, range(2))) == [429, 503]


def test_audio_honors_provider_cooldown(store, monkeypatch):
    monkeypatch.setattr(audio.httpx, "post", lambda *a, **k: httpx.Response(429, headers={"Retry-After": "8"}))
    with pytest.raises(Problem) as exc:
        transcribe(clip(), "audio/wav")
    assert exc.value.retry_after == 8
    monkeypatch.setattr(audio.httpx, "post", lambda *a, **k: pytest.fail("Unexpected retry"))
    with pytest.raises(Problem) as exc:
        transcribe(clip(), "audio/wav")
    assert exc.value.status == 429


def test_duration_and_invalid_recordings_rejected_before_dispatch(store, monkeypatch):
    monkeypatch.setattr(audio.httpx, "post", lambda *a, **k: pytest.fail("Unexpected dispatch"))
    for data, status in [(clip(121), 413), (b"not-a-wav", 422)]:
        with pytest.raises(Problem) as exc:
            transcribe(data, "audio/wav")
        assert exc.value.status == status
