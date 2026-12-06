"""The status of an answer, set by code from the finish and the labels (Phase 4 plan, section 10.4).

`answered` becomes `answered_unverified` when the finish names a u label, a search ref or date that no fixed
tool confirmed, or a figure a fixed tool computed from such a ref or date. The reply and its cards then carry
MARKER. A model never sets this.
"""

from __future__ import annotations

from qwiklog.ask.labels import Session

STATUSES = {"answered": "answered", "clarify": "clarify", "refuse": "refused"}


def confirmed(session: Session, label: str) -> bool:
    """A search label that a fixed tool gave too: the same record (its ref is no longer from_search) or the
    same day (a date label of that day that did not come from a search)."""
    if label in session.refs:
        return not session.refs[label].from_search
    if label in session.dates:
        day = session.dates[label]
        return not day.from_search or any(other.value == day.value and not other.from_search
                                          for other in session.dates.values())
    return False


def unverified(session: Session, label: str) -> bool:
    figure = session.figures.get(label)
    if figure is not None:
        if figure.unchecked:
            return True
        return figure.from_search and not all(confirmed(session, source) for source in figure.sources)
    if label in session.refs or label in session.dates:
        return not confirmed(session, label)
    return False


def answer_status(session: Session) -> str:
    """answered, answered_unverified, clarify or refused, from the session's finish."""
    finish = session.finish
    if finish is None:
        raise ValueError("The question has not finished.")
    status = STATUSES[finish["status"]]
    if status == "answered" and any(unverified(session, label) for label in finish["figures"]):
        return "answered_unverified"
    return status
