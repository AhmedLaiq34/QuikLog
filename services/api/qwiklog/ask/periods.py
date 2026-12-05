"""Typed periods for Ask: the model writes a kind and fields, code turns them into dates.

A question's period is never read from its words by code (build plan section 3, rule 1). The agent writes a
`Period` as a tool argument; `resolve` makes the business dates, so a misread period is visible in the dates it
gives. Dates are Asia/Karachi business dates, weeks start on Monday, and an entry belongs to its business date.
Phase 4 plan, step 4 (task 4.5).
"""

from __future__ import annotations

import re
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import date, timedelta
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from qwiklog.ask.errors import ToolError

KINDS = ("now", "today", "yesterday", "day_before_yesterday", "this_week", "last_week", "this_month",
         "last_month", "this_year", "on_date", "as_of_date", "between", "last_n_days", "all_time", "future",
         "unclear")

Kind = Literal["now", "today", "yesterday", "day_before_yesterday", "this_week", "last_week", "this_month",
               "last_month", "this_year", "on_date", "as_of_date", "between", "last_n_days", "all_time", "future",
               "unclear"]

_DATE_LABEL = re.compile(r"d[1-9][0-9]*")
_ISO_DAY = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}")
_WEEKDAYS = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")

# Words for a span's description. They hold no digit: a description never carries a figure or a date.
_WORDS = {
    "now": "now",
    "as_of_date": "as of the day asked",
    "today": "today",
    "yesterday": "yesterday",
    "day_before_yesterday": "the day before yesterday",
    "this_week": "this week",
    "last_week": "last week",
    "this_month": "this month",
    "last_month": "last month",
    "this_year": "this year",
    "on_date": "on the day asked",
    "between": "between the days asked",
    "last_n_days": "in the last days asked",
    "all_time": "since the books began",
}


class Period(BaseModel):
    """The period the agent writes. Strict, extra fields refused; its JSON schema is the tool argument."""

    model_config = ConfigDict(extra="forbid", strict=True)

    kind: Kind
    date: str | None = None    # YYYY-MM-DD or a d label (d1); for on_date and as_of_date
    start: str | None = None   # YYYY-MM-DD or a d label; for between
    end: str | None = None     # inclusive; null means today; for between
    days: int | None = Field(None, ge=1, le=366)  # for last_n_days, counting today


@dataclass(frozen=True)
class Span:
    start: date | None  # None: from the beginning of the books
    end: date           # inclusive; for a balance, the as-of day
    flow: bool          # False for now and as_of_date (a balance), True otherwise
    words: str          # "last week": no digit, for descriptions


class PeriodError(ToolError):
    """The period cannot be turned into dates. The message goes back to the model."""


def _day(value: str | None, field: str, kind: str, dates: Mapping[str, date]) -> date:
    if value is None or value == "":
        raise PeriodError(f'the period kind "{kind}" needs the field "{field}"')
    if _DATE_LABEL.fullmatch(value):
        try:
            return dates[value]
        except KeyError:
            raise PeriodError(f'unknown date label "{value}". Use a date label a tool returned') from None
    if not _ISO_DAY.fullmatch(value):
        raise PeriodError(f'"{field}" must be a day written YYYY-MM-DD or a date label such as d1')
    try:
        return date.fromisoformat(value)
    except ValueError:
        raise PeriodError(f'"{field}" is not a real day') from None


def _span(period: Period, today: date, dates: Mapping[str, date]) -> Span:
    kind = period.kind
    words = _WORDS.get(kind, "")
    monday = today - timedelta(days=today.weekday())
    first = today.replace(day=1)
    if kind == "future":
        raise PeriodError("the books cannot answer a question about the future")
    if kind == "unclear":
        raise PeriodError("the period is not clear; ask the shopkeeper")
    if kind == "now":
        return Span(None, today, False, words)
    if kind == "as_of_date":
        return Span(None, _day(period.date, "date", kind, dates), False, words)
    if kind == "today":
        return Span(today, today, True, words)
    if kind == "yesterday":
        day = today - timedelta(days=1)
        return Span(day, day, True, words)
    if kind == "day_before_yesterday":
        day = today - timedelta(days=2)
        return Span(day, day, True, words)
    if kind == "this_week":
        return Span(monday, today, True, words)
    if kind == "last_week":
        return Span(monday - timedelta(days=7), monday - timedelta(days=1), True, words)
    if kind == "this_month":
        return Span(first, today, True, words)
    if kind == "last_month":
        last = first - timedelta(days=1)
        return Span(last.replace(day=1), last, True, words)
    if kind == "this_year":
        return Span(today.replace(month=1, day=1), today, True, words)
    if kind == "on_date":
        day = _day(period.date, "date", kind, dates)
        return Span(day, day, True, words)
    if kind == "between":
        start = _day(period.start, "start", kind, dates)
        end = today if period.end in (None, "") else _day(period.end, "end", kind, dates)
        return Span(start, end, True, words)
    if kind == "last_n_days":
        if period.days is None:
            raise PeriodError('the period kind "last_n_days" needs the field "days"')
        return Span(today - timedelta(days=period.days - 1), today, True, words)
    if kind == "all_time":
        return Span(None, today, True, words)
    raise PeriodError(f'unknown period kind "{kind}"')  # unreachable: the model's Literal refuses it


def resolve(period: Period, today: date, dates: Mapping[str, date] | None = None) -> Span:
    """Turn a typed period into business dates, or raise PeriodError with a message for the model.

    A span that ends after today, or starts after its end, is refused. Fields the kind does not use are ignored.
    """
    span = _span(period, today, dates or {})
    if span.end > today:
        raise PeriodError("the books cannot answer a question about the future")
    if span.start is not None and span.start > span.end:
        raise PeriodError("the period starts after it ends")
    return span


def calendar(today: date, days: int = 35) -> str:
    """The last `days` days, newest first, for the agent's first message: "Thu 2026-12-03 (today); Wed ..."."""
    parts = []
    for back in range(days):
        day = today - timedelta(days=back)
        text = f"{_WEEKDAYS[day.weekday()]} {day.isoformat()}"
        parts.append(f"{text} (today)" if back == 0 else text)
    return "; ".join(parts)
