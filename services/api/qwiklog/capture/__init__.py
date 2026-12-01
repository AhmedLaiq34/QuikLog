"""Create reviewable proposals from typed or dictated shop entries."""

from collections.abc import Callable
import os

from qwiklog.ai import audio_gateway
from qwiklog.errors import Problem

from . import graph, provider

MAX_TEXT_LENGTH = 4000
MAX_AUDIO_BYTES = 10 * 1024 * 1024


def extract(text: str, catalog: dict, *, search: Callable[[list[tuple[str, list[str]]]], list[list[dict]]],
            steps: list | None = None) -> dict:
    """The draft for the shopkeeper's words (capture/graph.py). `search` looks the shop's records up
    (vocabulary.lookup.find); each node's record is appended to `steps`."""
    if not isinstance(text, str) or not text.strip():
        raise Problem(422, "Enter the shopkeeper's words to prepare a draft.")
    if len(text) > MAX_TEXT_LENGTH:
        raise Problem(422, f"Use at most {MAX_TEXT_LENGTH} characters for one entry.")
    return graph.run(text, catalog, search, [] if steps is None else steps)


def transcribe(audio_bytes: bytes, content_type: str) -> str:
    if not audio_bytes:
        raise Problem(422, "Choose a recording with audio.")
    if len(audio_bytes) > MAX_AUDIO_BYTES:
        raise Problem(413, "Choose a recording of 10 MiB or less.")
    mime = (content_type or "").split(";", 1)[0].strip().lower()
    aliases = {"audio/x-wav": "audio/wav", "audio/x-m4a": "audio/mp4", "audio/mp3": "audio/mpeg",
               "audio/x-flac": "audio/flac"}
    mime = aliases.get(mime, mime)
    if mime not in provider.AUDIO_SUFFIXES:
        raise Problem(415, "Choose a WebM, Ogg, MP4, MP3, WAV or FLAC audio recording.")
    if os.getenv("QWIKLOG_TRANSCRIPTION_MODE", "disabled") != "groq":
        raise Problem(503, "Voice transcription is disabled. Type the entry or configure Groq speech.")
    return audio_gateway.transcribe(audio_bytes, mime)
