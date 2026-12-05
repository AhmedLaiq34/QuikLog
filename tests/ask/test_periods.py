"""Typed periods: the resolver and the calendar text (Phase 4 plan, step 4). Offline: no database, no model."""

import json
import re
import typing
from datetime import date
from pathlib import Path

import pytest
from pydantic import ValidationError

from qwiklog.ask.errors import ToolError
from qwiklog.ask.periods import KINDS, Period, PeriodError, Span, calendar, resolve

ROOT = Path(__file__).resolve().parents[2]
THURSDAY = date(2026, 12, 3)
D = date.fromisoformat


def span(kind, today=THURSDAY, dates=None, **fields):
    return resolve(Period(kind=kind, **fields), today, dates)


def dates_of(s: Span):
    return (s.start, s.end)


def test_the_kinds_tuple_matches_the_schema():
    assert typing.get_args(Period.model_fields["kind"].annotation) == KINDS


def test_every_kind_on_a_thursday():
    expected = {
        "now": (None, THURSDAY),
        "today": (THURSDAY, THURSDAY),
        "yesterday": (D("2026-12-02"), D("2026-12-02")),
        "day_before_yesterday": (D("2026-12-01"), D("2026-12-01")),
        "this_week": (D("2026-11-30"), THURSDAY),
        "last_week": (D("2026-11-23"), D("2026-11-29")),
        "this_month": (D("2026-12-01"), THURSDAY),
        "last_month": (D("2026-11-01"), D("2026-11-30")),
        "this_year": (D("2026-01-01"), THURSDAY),
        "all_time": (None, THURSDAY),
    }
    for kind, want in expected.items():
        assert dates_of(span(kind)) == want, kind
    assert dates_of(span("on_date", date="2026-11-25")) == (D("2026-11-25"), D("2026-11-25"))
    assert dates_of(span("as_of_date", date="2026-12-02")) == (None, D("2026-12-02"))
    assert dates_of(span("between", start="2026-11-10", end="2026-11-20")) == (D("2026-11-10"), D("2026-11-20"))
    assert dates_of(span("between", start="2026-11-20")) == (D("2026-11-20"), THURSDAY)
    assert dates_of(span("last_n_days", days=7)) == (D("2026-11-27"), THURSDAY)
    assert dates_of(span("last_n_days", days=1)) == (THURSDAY, THURSDAY)


def test_balances_and_flows():
    assert span("now").flow is False
    assert span("as_of_date", date="2026-11-30").flow is False
    for kind in ("today", "this_week", "last_month", "all_time"):
        assert span(kind).flow is True, kind


def test_words_hold_no_digit():
    for kind in KINDS:
        if kind in ("future", "unclear"):
            continue
        fields = {"on_date": {"date": "2026-11-25"}, "as_of_date": {"date": "2026-11-25"},
                  "between": {"start": "2026-11-01"}, "last_n_days": {"days": 7}}.get(kind, {})
        words = span(kind, **fields).words
        assert words and not re.search(r"[0-9]", words), kind


def test_week_boundaries():
    monday = D("2026-11-30")
    assert dates_of(span("this_week", today=monday)) == (monday, monday)
    sunday = D("2026-12-06")
    assert dates_of(span("last_week", today=sunday)) == (D("2026-11-23"), D("2026-11-29"))
    assert dates_of(span("this_week", today=sunday)) == (monday, sunday)
    assert dates_of(span("last_week", today=D("2026-12-07"))) == (D("2026-11-30"), D("2026-12-06"))


def test_month_and_year_boundaries():
    assert dates_of(span("last_month", today=D("2027-01-15"))) == (D("2026-12-01"), D("2026-12-31"))
    assert dates_of(span("last_month", today=D("2026-03-01"))) == (D("2026-02-01"), D("2026-02-28"))
    assert dates_of(span("last_month", today=D("2028-03-01"))) == (D("2028-02-01"), D("2028-02-29"))
    assert dates_of(span("this_year", today=D("2027-01-01"))) == (D("2027-01-01"), D("2027-01-01"))
    assert dates_of(span("this_month", today=D("2027-01-01"))) == (D("2027-01-01"), D("2027-01-01"))
    assert dates_of(span("last_n_days", today=D("2027-01-03"), days=7)) == (D("2026-12-28"), D("2027-01-03"))
    assert dates_of(span("last_week", today=D("2027-01-02"))) == (D("2026-12-21"), D("2026-12-27"))


@pytest.mark.parametrize("kind, fields, message", [
    ("future", {}, "future"),
    ("unclear", {}, "not clear"),
    ("on_date", {"date": "2026-12-04"}, "future"),
    ("as_of_date", {"date": "2027-01-01"}, "future"),
    ("between", {"start": "2026-11-20", "end": "2026-12-10"}, "future"),
    ("between", {"start": "2026-11-20", "end": "2026-11-10"}, "starts after it ends"),
    ("on_date", {}, 'needs the field "date"'),
    ("as_of_date", {}, 'needs the field "date"'),
    ("between", {}, 'needs the field "start"'),
    ("last_n_days", {}, 'needs the field "days"'),
    ("on_date", {"date": "2026-02-30"}, "not a real day"),
    ("on_date", {"date": "25 November"}, "YYYY-MM-DD"),
])
def test_future_unclear_and_bad_fields_are_refused(kind, fields, message):
    with pytest.raises(PeriodError, match=message) as caught:
        span(kind, **fields)
    assert isinstance(caught.value, ToolError)


@pytest.mark.parametrize("fields", [
    {"kind": "last_n_days", "days": 0},
    {"kind": "last_n_days", "days": 367},
    {"kind": "next_week"},
    {"kind": "today", "weekday": "monday"},
    {"kind": "last_n_days", "days": "7"},
])
def test_the_model_cannot_write_an_invalid_period(fields):
    with pytest.raises(ValidationError):
        Period(**fields)


def test_date_labels_resolve():
    labels = {"d1": D("2026-11-06"), "d2": D("2026-11-10")}
    assert dates_of(span("on_date", date="d1", dates=labels)) == (D("2026-11-06"), D("2026-11-06"))
    assert dates_of(span("between", start="d1", end="d2", dates=labels)) == (D("2026-11-06"), D("2026-11-10"))
    assert dates_of(span("as_of_date", date="d2", dates=labels)) == (None, D("2026-11-10"))
    with pytest.raises(PeriodError, match='unknown date label "d9"'):
        span("on_date", date="d9", dates=labels)


def _lab_form(s: Span):
    """The lab's way of writing a resolved period (evals/ask/lab/periods.py)."""
    if not s.flow:
        return ["through", s.end.isoformat()]
    if s.start is None:
        return ["all_time"]
    return [s.start.isoformat(), s.end.isoformat()]


def test_the_lab_periods_resolve_to_the_lab_dates():
    """Port of the lab's offline scoring: each saved period resolves to the dates the lab's code made of it."""
    runs = sorted((ROOT / "evals" / "ask" / "lab" / "runs").glob("x5_*.jsonl"))
    assert runs, "the lab's period runs are missing"
    checked = 0
    for path in runs:
        for line in path.read_text(encoding="utf-8").splitlines():
            row = json.loads(line)
            saved = row.get("period")
            if not saved or row.get("error") or saved.get("kind") not in KINDS:
                continue  # a failed call, or a kind of the lab's second variant that the product does not use
            fields = {k: saved[k] for k in ("kind", "date", "start", "end", "days") if k in saved}
            got = row["got"]
            backwards = isinstance(got, list) and len(got) == 2 and "through" not in got and got[0] > got[1]
            if got in ("future", "unclear") or backwards:
                # The lab kept a span that starts after its end (Qwen read "15 tareekh se" as 15 December);
                # the product refuses it, so the agent is told and the owner never sees an empty answer.
                with pytest.raises(PeriodError):
                    resolve(Period(**fields), THURSDAY)
            else:
                assert _lab_form(resolve(Period(**fields), THURSDAY)) == got, (path.name, row["id"])
            checked += 1
    assert checked >= 40


def test_calendar_text():
    text = calendar(THURSDAY)
    days = text.split("; ")
    assert len(days) == 35
    assert days[0] == "Thu 2026-12-03 (today)"
    assert days[1] == "Wed 2026-12-02"
    assert days[3] == "Mon 2026-11-30"
    assert days[-1] == "Fri 2026-10-30"
    assert sum("(today)" in d for d in days) == 1
    for d in days:
        name, iso = d.split()[:2]
        assert date.fromisoformat(iso).strftime("%a") == name
    assert len(calendar(THURSDAY, days=7).split("; ")) == 7


def test_the_period_cases_are_the_labs():
    lab = (ROOT / "evals" / "ask" / "lab" / "periods.jsonl").read_text(encoding="utf-8")
    product = (ROOT / "evals" / "ask" / "periods.jsonl").read_text(encoding="utf-8")
    assert product == lab
    ids = [json.loads(line)["id"] for line in product.splitlines()]
    assert ids == [f"P{i:02d}" for i in range(1, 41)]
