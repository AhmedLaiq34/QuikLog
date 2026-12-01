"""Create reviewable proposals from typed or dictated shop entries."""

from decimal import Decimal
from fractions import Fraction
import os

from qwiklog.ai import audio_gateway, gateway
from qwiklog.errors import Problem

from . import provider, words
from .vocab import base_unit, candidates, normalize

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


def _invoice_total(lines: list[dict], discount: int | None) -> int | None:
    from qwiklog.ledger.review import round_paisa  # the ledger imports this package for unit names

    if not lines or discount is None:
        return None
    if any(line["quantity"] is None or line["unit_price_paisa"] is None for line in lines):
        return None
    total = sum(round_paisa(Fraction(line["quantity"]) * line["unit_price_paisa"]) for line in lines) - discount
    return total if total >= 0 else None


def _resolve_mentions(text: str, mentions: dict, catalog: dict) -> dict:
    # Models can omit a qualifier even when every extracted field has a source phrase.
    issues = ["Check the model's interpretation against the original words before saving the review."]
    issues.extend(mentions["issues"])
    kind = mentions["kind"]
    role = {"sale": "customer", "purchase": "supplier"}.get(kind)
    party = None
    if role:
        party = _resolve(mentions["party"], catalog["parties"], role, issues, role=role)
    lines = []
    paid, discount = mentions["paid_paisa"], mentions["discount_paisa"]
    # Figures the draft already accounts for. Any other figure in the words may be a price.
    used = [*(line["quantity"] for line in mentions["lines"]),
            *(Decimal(v) / 100 for v in (paid, discount) if v is not None),
            *(Decimal(line["unit_price_paisa"]) / 100 for line in mentions["lines"]
              if line["unit_price_paisa"] is not None)]
    spare_figure = words.unused_figures(text, used, mentions.get("accounted", []))
    for position, line in enumerate(mentions["lines"], start=1):
        product = _resolve(line["product"], catalog["products"], "product", issues)
        quantity = line["quantity"]
        price = line["unit_price_paisa"]
        unit = line["unit"]
        if unit and line["product"] and normalize(unit) == normalize(line["product"]):
            unit = None  # "3 jam": the model gave the product's name as its unit
        # No unit said means the product's base unit, shown on the card. Only a different one blocks.
        mismatch = bool(product and unit and base_unit(unit) != base_unit(product["unit"]))
        if mismatch:
            issues.append(f"Line {position}: enter the quantity and unit price in {product['unit']}.")
            quantity = price = None
        # An amount said in words is suggested, not filled in. It was said for the spoken unit.
        spoken = {} if mismatch or "spoken_price" not in line else {"spoken_price": line["spoken_price"]}
        if not line["product"]:
            issues.append(f"Line {position}: which product did you buy or sell? Select it or add it to the catalogue.")
        marker = {}
        # A sale with no stated price takes the catalogue price, and says so on the card.
        if kind == "sale" and product and price is None and not mismatch and not line.get("price_stated") and not spare_figure:
            price, marker = product["sale_price_paisa"], {"price_source": "catalogue"}
        lines.append({
            **({"quoted_unit": base_unit(unit)} if not product and unit else {}),
            "product_id": str(product["id"]) if product else None,
            "quantity": quantity,
            "unit_price_paisa": price,
            **marker,
            **spoken,
        })
    if discount == 0 and words.states_discount(text):
        discount = None
        issues.append("Your words mention a discount, but its amount was not read. Enter it, or zero.")
    filled = {}
    said = {key: mentions[key] for key in ("spoken_paid", "spoken_discount") if key in mentions}
    if kind and paid is None and "spoken_paid" not in said:
        if words.states_credit(text):
            issues.append("Your words say udhaar (credit), but the cash paid was not read. Enter 0 if nothing was paid.")
        elif words.states_full_cash(text) and not spare_figure:  # a part payment would be a spare figure
            paid = _invoice_total(lines, discount)
            if paid is not None:
                filled = {"paid_source": "total"}
    return {
        "kind": kind, "party_id": str(party["id"]) if party else None, "lines": lines,
        "paid_paisa": paid, "discount_paisa": discount, "issues": issues, **filled, **said,
    }


def extract(text: str, catalog: dict) -> dict:
    if not isinstance(text, str) or not text.strip():
        raise Problem(422, "Enter the shopkeeper's words to prepare a draft.")
    if len(text) > MAX_TEXT_LENGTH:
        raise Problem(422, f"Use at most {MAX_TEXT_LENGTH} characters for one entry.")
    return _resolve_mentions(text, provider.extract_mentions(text), catalog)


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
