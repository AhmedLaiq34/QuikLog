"""The Ask response body (Phase 4 plan, sections 2.3 and 2.4, step 14): the reply, the marker and the cards.

Every label the answer uses gets a card with its value written by code, what it is, its dates, its record and a
query for its entries, so a reply that failed its guard never hides a computed figure. For an
`answered_unverified` answer code adds MARKER to the body and to every card that a search produced; a model
cannot remove or reword it.
"""

from __future__ import annotations

import re

from qwiklog.ask import format as fmt
from qwiklog.ask.labels import Ref, Session
from qwiklog.ask.reply import chosen, fill, value_text
from qwiklog.ask.status import unverified

MARKER = "Worked out by a search the app could not check. Open the entries to confirm."
_LISTED = re.compile(r"^(r[0-9]+): ", re.MULTILINE)


def _record(ref: Ref) -> dict:
    return {"id": ref.id, "name": ref.name, "kind": ref.kind}


def _alternatives(session: Session, label: str) -> list[dict]:
    """The similar records find_records listed beside this one."""
    for call in session.calls:
        if call["tool"] == "find_records" and call["ok"]:
            listed = _LISTED.findall(call["result"])
            if label in listed:
                return [_record(session.refs[other]) for other in listed if other != label and other in session.refs]
    return []


def _iso(day):
    return day.isoformat() if day is not None else None


def card(session: Session, label: str) -> dict:
    flagged = unverified(session, label)
    base = {"label": label, "record": None, "alternatives": [], "entries": None, "start": None, "end": None,
            "unit": None, "unchecked": flagged, "search": None, "marker": MARKER if flagged else None}
    if label in session.figures:
        figure = session.figures[label]
        ref_label = next((figure.args.get(key) for key in ("party", "product")
                          if isinstance(figure.args.get(key), str) and figure.args.get(key) in session.refs), None)
        return {**base, "kind": "unchecked" if figure.unchecked else "figure",
                "description": fill(figure.description, session, dates=False), "value": value_text(figure),
                "raw": figure.value if isinstance(figure.value, int) else str(figure.value), "unit": figure.unit,
                "start": _iso(figure.start), "end": _iso(figure.end),
                "record": _record(session.refs[ref_label]) if ref_label else None,
                "alternatives": _alternatives(session, ref_label) if ref_label else [],
                "entries": figure.entries, "search": figure.search}
    if label in session.dates:
        day = session.dates[label]
        return {**base, "kind": "date", "description": fill(day.description, session, dates=False),
                "value": fmt.day(day.value), "raw": day.value.isoformat(), "start": day.value.isoformat(),
                "end": day.value.isoformat()}
    ref = session.refs[label]
    return {**base, "kind": "record", "description": ref.kind, "value": ref.name, "raw": ref.id,
            "record": _record(ref), "alternatives": _alternatives(session, label)}


def body(status: str, reply: str | None, reply_error: str | None, session: Session, finish: dict,
         continuation: str, as_of: str) -> dict:
    options = []
    if finish["status"] == "clarify":
        for label in finish["options"]:
            if label in session.refs:
                ref = session.refs[label]
                options.append({"label": label, "name": ref.name, "kind": ref.kind})
            else:
                options.append({"label": label, "name": fill(session.figures[label].description, session,
                                                             dates=False), "kind": "figure"})
    return {"status": status, "reply": reply, "reply_error": reply_error,
            "marker": MARKER if status == "answered_unverified" else None,
            "figures": [card(session, label) for label in chosen(finish)],
            "options": options,
            "passages": [{"id": label, "title": session.passages[label].title} for label in finish.get("passages", [])],
            "refuse_reason": finish["refuse_reason"],
            "continuation": continuation, "as_of": as_of}
