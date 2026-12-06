"""The Ask agent's system prompt and first user message (Phase 4 plan, step 12).

The system prompt is the same every day, so its hash in the audit names the instructions alone: today's date
and the calendar go in the first user message. The rules are in `qwiklog/ai/prompts/ask_step.txt`; the period
help (`schemas.PERIOD_HELP`) is appended once here instead of being repeated in every tool's parameters.
"""

from __future__ import annotations

import os
import re
from datetime import date
from functools import cache
from pathlib import Path

from qwiklog.ask.periods import calendar
from qwiklog.ask.schemas import PERIOD_HELP

PROMPT_VERSION = 1
PROMPT_FILE = Path(__file__).resolve().parents[1] / "ai" / "prompts" / "ask_step.txt"
_WEEKDAYS = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")
_REF = re.compile(r"r[1-9][0-9]{0,3}")


@cache
def system_prompt() -> str:
    return PROMPT_FILE.read_text(encoding="utf-8").strip() + "\n\n" + PERIOD_HELP


def calendar_enabled() -> bool:
    """QWIKLOG_ASK_CALENDAR=0 is the plain period enum; the default (1) adds a 35-day calendar (variant v3,
    provisional until the gate)."""
    return os.getenv("QWIKLOG_ASK_CALENDAR", "1") != "0"


def first_message(question: str, today: date, *, selection: str | None = None) -> str:
    """'Today is Thu 2026-12-03.' [the calendar] [the option the shopkeeper tapped], then the question."""
    lines = [f"Today is {_WEEKDAYS[today.weekday()]} {today.isoformat()}."]
    if calendar_enabled():
        lines.append("Calendar (copy dates from it; never count days yourself): " + calendar(today))
    if selection is not None:
        if not _REF.fullmatch(selection):
            raise ValueError("A selection is a record label such as r2")
        lines.append(f"The shopkeeper chose {selection}.")
    lines.append(question)
    return "\n".join(lines)
