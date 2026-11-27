"""Shop vocabulary shared by the deterministic and model-backed capture paths."""

import unicodedata
from collections.abc import Iterable


def normalize(value: str) -> str:
    """Compare aliases and recognize decimal digits without changing their meaning."""
    normalized = unicodedata.normalize("NFC", value).casefold()
    text = "".join(str(unicodedata.decimal(c)) if c.isdecimal() else c for c in normalized)
    return " ".join(text.split())


_UNIT_FORMS = {
    "bottle": ("bottles", "botal", "botel", "botalen", "بوتل", "بوتلیں", "بوتلوں"),
    "kg": ("kilo", "kilos", "kilogram", "kilograms", "kgs", "کلو", "کلوگرام", "کلو گرام"),
    "g": ("gram", "grams", "گرام"),
    "packet": ("packets", "packetain", "پیکٹ"),
    "piece": ("pieces", "pc", "pcs", "عدد"),
    "litre": ("litres", "liter", "liters", "l", "لیٹر"),
    "ml": ("millilitre", "millilitres", "milliliter", "milliliters", "ملی لیٹر"),
    "box": ("boxes", "ڈبہ", "ڈبے"),
    "case": ("cases", "peti", "petiyan", "پیٹی", "پیٹیاں"),
    "bag": ("bags", "تھیلا", "تھیلے"),
}
_UNITS = {alias: key for key, forms in _UNIT_FORMS.items() for alias in (key, *forms)}


def base_unit(value: str) -> str:
    unit = normalize(value)
    return _UNITS.get(unit, unit)


def candidates(mention: str, rows: Iterable[dict], *, role: str | None = None) -> list[dict]:
    name = normalize(mention)
    if not name:
        return []
    matches = []
    for row in rows:
        if role is not None and row["role"] != role:
            continue
        if any(normalize(alias) == name for alias in (row["name"], *row["aliases"])):
            matches.append(row)
    return matches
