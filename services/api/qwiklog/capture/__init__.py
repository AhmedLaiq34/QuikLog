"""Create reviewable proposals from typed or dictated shop entries."""

import os

from qwiklog.ai import audio_gateway, gateway
from qwiklog.errors import Problem

from . import provider
from .offline import extract_offline
from .vocab import base_unit, candidates

MAX_TEXT_LENGTH = 4000
MAX_AUDIO_BYTES = 10 * 1024 * 1024


def _resolve(mention: str | None, rows: list[dict], label: str, issues: list[str], *, role=None):
    if not mention:
        return None
    matches = candidates(mention, rows, role=role)
    gateway.audit("entry.lookup", tool=label, candidate_count=len(matches),
                  entity_id=matches[0]["id"] if len(matches) == 1 else None)
    if len(matches) == 1:
        return matches[0]
    if matches:
        choices = ", ".join(row["name"] for row in matches[:4])
        issues.append(f"Several {label} records match “{mention}”. Choose the correct record ({choices}).")
    else:
        issues.append(f"Choose the {label} for “{mention}” or add a new record in this shop's catalogue.")
    return None


def _resolve_mentions(mentions: dict, catalog: dict) -> dict:
    # Models can omit a qualifier even when every extracted field has a source phrase.
    issues = ["Check the model's interpretation against the original words before saving the review."]
    issues.extend(mentions["issues"])
    kind = mentions["kind"]
    role = {"sale": "customer", "purchase": "supplier"}.get(kind)
    party = None
    if role:
        party = _resolve(mentions["party"], catalog["parties"], role, issues, role=role)
    lines = []
    for position, line in enumerate(mentions["lines"], start=1):
        product = _resolve(line["product"], catalog["products"], "product", issues)
        quantity = line["quantity"]
        price = line["unit_price_paisa"]
        # No unit said means the product's base unit, shown on the card. Only a different one blocks.
        if product and line["unit"] and base_unit(line["unit"]) != base_unit(product["unit"]):
            issues.append(f"Line {position}: enter the quantity and unit price in {product['unit']}.")
            quantity = price = None
        if not line["product"]:
            issues.append(f"Line {position}: which product did you buy or sell? Select it or add it to the catalogue.")
        lines.append({
            **({"quoted_unit": base_unit(line["unit"])} if not product and line["unit"] else {}),
            "product_id": str(product["id"]) if product else None,
            "quantity": quantity,
            "unit_price_paisa": price,
        })
    return {
        "kind": kind, "party_id": str(party["id"]) if party else None, "lines": lines,
        "paid_paisa": mentions["paid_paisa"], "discount_paisa": mentions["discount_paisa"],
        "issues": issues,
    }


def mode() -> str:
    return os.getenv("QWIKLOG_CAPTURE_MODE", "offline")


def extract(text: str, catalog: dict) -> dict:
    if not isinstance(text, str) or not text.strip():
        raise Problem(422, "Enter the shopkeeper's words to prepare a draft.")
    if len(text) > MAX_TEXT_LENGTH:
        raise Problem(422, f"Use at most {MAX_TEXT_LENGTH} characters for one entry.")
    selected = mode()
    if selected == "offline":
        return extract_offline(text, catalog)
    if selected == "groq":
        return _resolve_mentions(provider.extract_mentions(text), catalog)
    raise Problem(503, "Set QWIKLOG_CAPTURE_MODE to offline or groq.")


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
