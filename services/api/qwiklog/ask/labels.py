"""One question's labels: records r1, figures f1 (and unchecked u1), dates d1 (Phase 4 plan, section 2.1).

Code makes every label; a model only points at one. A description holds no digit and no figure; a name inside it
is a braced record label ("what {r1} owes the shop"), so a name with a digit never reaches the reply model as text.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal
from typing import Literal

_DIGIT = re.compile(r"\d")      # any script's digit, not only 0 to 9
_BRACED = re.compile(r"\{[rfdu][1-9][0-9]*\}")     # a label in braces, which code fills in


def without_labels(text: str) -> str:
    return _BRACED.sub("", text)


@dataclass(frozen=True)
class Ref:
    label: str
    kind: Literal["product", "customer", "supplier", "entry"]
    id: str                     # never shown to any model
    name: str
    unit: str | None = None     # a product's unit
    exact: bool = False
    from_search: bool = False


@dataclass(frozen=True)
class Figure:
    label: str
    value: int | Decimal        # paisa as int; a quantity as Decimal; a count as int
    unit: str                   # "paisa", "count", or the product's unit
    description: str
    start: date | None
    end: date | None
    tool: str
    args: dict
    entries: dict | None
    from_search: bool = False
    unchecked: bool = False
    sources: tuple[str, ...] = ()   # the search labels a fixed tool computed this figure from
    search: dict | None = None      # for a u label: {"purpose", "sql", "event_ids"}


@dataclass(frozen=True)
class DateLabel:
    label: str
    value: date
    description: str
    from_search: bool = False


def _next(prefix: str, labels) -> str:
    """The label after the highest of this prefix, so labels carried from earlier turns are never reused."""
    numbers = [int(label[1:]) for label in labels if label[0] == prefix and label[1:].isdigit()]
    return f"{prefix}{max(numbers, default=0) + 1}"


@dataclass(frozen=True)
class Carried:
    """A figure of an earlier turn of the thread (step 13): how it was made, never its value. Code re-runs it
    when the agent uses it, so the answer shows a fresh value."""

    label: str
    tool: str
    args: dict
    description: str
    unit: str
    as_of: str


def _plain(description: str) -> str:
    if _DIGIT.search(without_labels(description)):
        raise ValueError(f"A label description may not hold a digit: {description!r}")
    return description


@dataclass
class Session:
    """The labels of one question and a log of every tool call."""

    today: date
    refs: dict[str, Ref] = field(default_factory=dict)
    figures: dict[str, Figure] = field(default_factory=dict)
    dates: dict[str, DateLabel] = field(default_factory=dict)
    calls: list[dict] = field(default_factory=list)
    sql_rejections: int = 0
    finish: dict | None = None      # the checked arguments of the tool "finish", once called
    carried: dict[str, Carried] = field(default_factory=dict)    # earlier turns' figures, not yet re-run
    passages: dict[str, object] = field(default_factory=dict)    # h labels: help passages search_help returned

    def ref(self, kind, id, name, *, unit=None, exact=False, from_search=False) -> Ref:
        """The record's ref. A record found again keeps its first ref (an exact match is remembered, and a fixed
        tool finding a record first seen in a search confirms it: from_search becomes False)."""
        for ref in self.refs.values():
            if ref.id == str(id) and ref.kind == kind:
                confirmed = ref.from_search and not from_search
                if (exact and not ref.exact) or confirmed:
                    ref = Ref(ref.label, ref.kind, ref.id, ref.name, ref.unit, ref.exact or exact,
                              ref.from_search and from_search)
                    self.refs[ref.label] = ref
                return ref
        label = _next("r", self.refs)
        self.refs[label] = Ref(label, kind, str(id), name, unit, exact, from_search)
        return self.refs[label]

    def figure(self, value, unit, description, *, start, end, tool, args, entries=None,
               from_search=False, unchecked=False, sources=(), search=None) -> Figure:
        label = _next("u" if unchecked else "f", [*self.figures, *self.carried])
        self.figures[label] = Figure(label, value, unit, _plain(description), start, end, tool, dict(args), entries,
                                     from_search, unchecked, tuple(sources), search)
        return self.figures[label]

    def date(self, value: date, description: str, *, from_search=False) -> DateLabel:
        for existing in self.dates.values():
            if existing.value == value and existing.description == description:
                return existing
        label = _next("d", self.dates)
        self.dates[label] = DateLabel(label, value, _plain(description), from_search)
        return self.dates[label]

    def date_values(self) -> dict[str, date]:
        """For periods.resolve: a period may name a date label a tool returned."""
        return {label: d.value for label, d in self.dates.items()}

    def passage(self, passage) -> str:
        """The passage's h label; a passage found again keeps its first label."""
        for label, known in self.passages.items():
            if known.id == passage.id:
                return label
        label = _next("h", self.passages)
        self.passages[label] = passage
        return label

    def labels(self) -> list[str]:
        return [*self.refs, *self.figures, *self.carried, *self.dates, *self.passages]
