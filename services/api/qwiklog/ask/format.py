"""How code writes Ask's figures and dates (Phase 4 plan, section 2.1). A model never formats a number."""

from datetime import date
from decimal import Decimal

_DAYS = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")
_MONTHS = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")


def money(paisa: int) -> str:
    """Rs 4,160.00; a negative amount is Rs -3,240.00."""
    sign = "-" if paisa < 0 else ""
    rupees, cents = divmod(abs(int(paisa)), 100)
    return f"Rs {sign}{rupees:,}.{cents:02d}"


def quantity(value: Decimal | int | str, unit: str) -> str:
    """12 kg, 0.5 kg, 30 bottle: trailing zeros dropped, the unit from the catalogue."""
    number = Decimal(str(value))
    text = format(number.normalize(), "f") if number != 0 else "0"
    if "." in text:
        text = text.rstrip("0").rstrip(".")
    return f"{text} {unit}"


def count(value: int) -> str:
    return str(int(value))


def day(value: date) -> str:
    """Fri 6 Nov 2026, for cards and spans."""
    return f"{_DAYS[value.weekday()]} {value.day} {_MONTHS[value.month - 1]} {value.year}"


def span(start: date | None, end: date) -> str:
    """The days a figure used: "through Thu 3 Dec 2026", "Mon 23 Nov to Sun 29 Nov 2026" or one day."""
    if start is None:
        return f"through {day(end)}"
    if start == end:
        return day(end)
    if start.year == end.year:
        first = f"{_DAYS[start.weekday()]} {start.day} {_MONTHS[start.month - 1]}"
        return f"{first} to {day(end)}"
    return f"{day(start)} to {day(end)}"
