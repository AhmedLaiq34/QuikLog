"""Decode a bounded mono clip, reserve shared free-plan Whisper quota, and transcribe."""

import io
import math
import os
import subprocess
import time
from uuid import uuid4
import wave

import httpx

from . import gateway
from ..errors import Problem


MODEL = "whisper-large-v3-turbo"
ENDPOINT = "https://api.groq.com/openai/v1/audio/transcriptions"
RATE = 16_000
MAX_SECONDS = 120
CEILINGS = {"RPM": 20, "RPD": 2_000, "ASH": 7_200, "ASD": 28_800}
FORMATS = {"audio/webm": "matroska", "audio/ogg": "ogg", "audio/mp4": "mov",
           "audio/mpeg": "mp3", "audio/wav": "wav", "audio/flac": "flac"}


def _normalize(data, mime):
    """Rebuild the upload from decoded frames; container duration is untrusted."""
    pcm = None
    if mime == "audio/wav":
        try:
            with wave.open(io.BytesIO(data)) as src:
                if (src.getnchannels(), src.getsampwidth(), src.getframerate()) == (1, 2, RATE):
                    pcm = src.readframes(RATE * MAX_SECONDS + 1)
        except (wave.Error, EOFError):
            raise Problem(422, "Choose a readable WAV recording.") from None
    if pcm is None:
        args = [os.getenv("QWIKLOG_FFMPEG") or "ffmpeg", "-nostdin", "-v", "error", "-xerror",
                "-protocol_whitelist", "pipe", "-threads", "1", "-f", FORMATS[mime], "-i", "pipe:0",
                "-map", "0:a:0", "-t", str(MAX_SECONDS + 1), "-ac", "1", "-ar", str(RATE),
                "-f", "s16le", "pipe:1"]
        try:
            run = subprocess.run(args, input=data, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=10)
        except OSError:
            raise Problem(503, "This server needs FFmpeg for this recording. Upload mono 16 kHz PCM WAV or type the entry.") from None
        except subprocess.TimeoutExpired:
            raise Problem(422, "This recording could not be decoded in time. Choose a shorter clip.") from None
        if run.returncode:
            raise Problem(422, "Choose a readable audio recording.")
        pcm = run.stdout
    frames = len(pcm) // 2
    if frames > RATE * MAX_SECONDS:
        raise Problem(413, "Record up to two minutes per clip.")
    if frames < RATE // 100 or len(pcm) % 2:
        raise Problem(422, "Choose a recording with at least 0.01 seconds of audio.")
    buf = io.BytesIO()
    with wave.open(buf, "wb") as dest:
        dest.setparams((1, 2, RATE, 0, "NONE", ""))
        dest.writeframes(pcm)
    return buf.getvalue(), max(10, math.ceil(frames / RATE))


def _reserve(seconds):
    limits = {}
    for name, ceiling in CEILINGS.items():
        try:
            limit = int(os.getenv("QWIKLOG_GROQ_AUDIO_" + name, str(ceiling)))
            if not 0 < limit <= ceiling:
                raise ValueError
        except ValueError:
            raise Problem(503, "Configure audio quotas within Groq's free-plan ceilings.") from None
        limits[name] = limit
    if seconds > min(limits["ASH"], limits["ASD"]):
        raise Problem(422, "This clip exceeds the configured audio budget.")
    now, call_id = time.time(), str(uuid4())
    with gateway._store() as db:
        db.execute("BEGIN IMMEDIATE")
        db.execute("""CREATE TABLE IF NOT EXISTS audio_calls
                   (id TEXT PRIMARY KEY, model TEXT NOT NULL, started REAL NOT NULL, seconds INTEGER NOT NULL)""")
        db.execute("DELETE FROM audio_calls WHERE started<=?", (now - 86400,))
        cooldown = db.execute("SELECT until FROM cooldowns WHERE model=?", (MODEL,)).fetchone()
        wait = max(0, cooldown[0] - now) if cooldown else 0
        for budget, window, units in (("RPM", 60, "1"), ("RPD", 86400, "1"),
                                      ("ASH", 3600, "seconds"), ("ASD", 86400, "seconds")):
            rows = db.execute(f"SELECT started,{units} FROM audio_calls WHERE model=? AND started>? ORDER BY started",
                              (MODEL, now - window)).fetchall()
            total = sum(row[1] for row in rows) + (1 if units == "1" else seconds)
            for started, consumed in rows:
                if total <= limits[budget]:
                    break
                total -= consumed
                wait = max(wait, started + window - now)
        if wait:
            gateway._event(db, "model.denied", {"role": "speech", "model": MODEL, "reason": "quota"})
            db.commit()
            raise gateway._limited(wait)
        db.execute("INSERT INTO audio_calls VALUES(?,?,?,?)", (call_id, MODEL, now, seconds))
        gateway._event(db, "model.request", {"role": "speech", "model": MODEL, "call_id": call_id,
                                             "reserved_seconds": seconds})
        db.commit()
    return call_id


def transcribe(data: bytes, mime: str) -> str:
    if gateway._context.get() is None:
        with gateway.trace():
            return transcribe(data, mime)
    key = os.getenv("GROQ_API_KEY", "").strip()
    if not key or os.getenv("QWIKLOG_GROQ_FREE_PLAN_CONFIRMED") != "1":
        raise Problem(503, "Groq transcription requires a key from a confirmed free-plan organization.")
    audio, seconds = _normalize(data, mime)
    call_id = _reserve(seconds)
    started = time.monotonic()
    fields = {"model": MODEL, "role": "speech", "call_id": call_id, "status": "failed"}
    try:
        response = httpx.post(ENDPOINT, headers={"Authorization": "Bearer " + key},
                              data={"model": MODEL, "response_format": "json", "temperature": "0"},
                              files={"file": ("entry.wav", audio, "audio/wav")}, timeout=30)
        fields["http_status"] = response.status_code
        wait = gateway._depleted_until(response.headers)
        if response.status_code == 429:
            wait = max(wait, gateway._retry_seconds(response.headers.get("Retry-After")))
        gateway._cooldown(MODEL, wait)
        if response.status_code == 429:
            raise gateway._limited(wait)
        if response.status_code != 200:
            raise Problem(503, "Groq could not transcribe this clip. Retry later or type the entry.")
        result = response.json()
        text = result.get("text") if isinstance(result, dict) else None
        if not isinstance(text, str) or not text.strip():
            raise Problem(502, "The transcription service returned no usable text.")
        if len(text) > 4000 or "\x00" in text:
            raise Problem(422, "Choose a shorter recording or type the entry.")
        fields["status"] = "ok"
        return text.strip()
    except httpx.RequestError:
        raise Problem(503, "Groq transcription is unavailable. Retry later or type the entry.") from None
    except ValueError:
        raise Problem(502, "The transcription service returned an invalid response.") from None
    finally:
        fields["latency_ms"] = round((time.monotonic() - started) * 1000)
        with gateway._store() as db:
            gateway._event(db, "model.result", fields)
