"""One Ask question from start to end (Phase 4 plan, step 13): the thread, the audit rows, the agent.

`answer()` checks the credential may use the model (a viewer gets 403 before any model call), reads the thread
token (shop, person and 30 minutes), opens the audit rows, runs the agent with the earlier turns, records every
step and issues the next thread token. Step 14 adds the reply sentence, its guard and the figure cards.

The thread carries how each figure was made, never its value. Refs and dates keep their labels, so `r1` in a
follow-up is still the same record; a carried figure the new answer uses is worked out again by code.
"""

from __future__ import annotations

import time
from collections.abc import Callable
from dataclasses import asdict
from datetime import date
from uuid import uuid4

from qwiklog import continuation
from qwiklog.ai import audit, gateway
from qwiklog.ask.graph import AgentResult, run_agent
from qwiklog.ask.labels import Carried, DateLabel, Ref, Session
from qwiklog.ask.reader import AskReader
from qwiklog.ask.tools import Tools
from qwiklog.errors import Problem
from qwiklog.platform.db import Credential, session

CARRY_LIMIT = 40           # labels of each kind carried in the token (the newest)

ERRORS = {
    "step limit": "The question took too many steps. Ask it more simply, one part at a time.",
    "search rejected twice": "The search for this question could not be used. Ask it another way.",
    "finish refused twice": "The answer could not be checked, so none is given. Ask the question again.",
}


def restore(labels: dict | None, today: date) -> Session:
    """A new question's session, holding the thread's refs, dates and figure recipes under their labels."""
    session_ = Session(today)
    if not labels:
        return session_
    for ref in labels["refs"]:
        session_.refs[ref["label"]] = Ref(**ref)
    for day in labels["dates"]:
        session_.dates[day["label"]] = DateLabel(day["label"], date.fromisoformat(day["value"]), day["description"],
                                                 day["from_search"])
    for figure in labels["figures"]:
        session_.carried[figure["label"]] = Carried(**figure)
    return session_


def carry(session_: Session) -> dict:
    """What the next turn may use: refs, dates, and how each figure was made (no value)."""
    made = [{"label": f.label, "tool": f.tool, "args": f.args, "description": f.description, "unit": f.unit,
             "as_of": session_.today.isoformat()} for f in session_.figures.values()]
    figures = [*(asdict(c) for c in session_.carried.values()), *made]
    figures.sort(key=lambda f: (f["label"][0], int(f["label"][1:])))
    return {"refs": [asdict(ref) for ref in session_.refs.values()][-CARRY_LIMIT:],
            "dates": [{"label": d.label, "value": d.value.isoformat(), "description": d.description,
                       "from_search": d.from_search} for d in session_.dates.values()][-CARRY_LIMIT:],
            "figures": figures[-CARRY_LIMIT:]}


def _label_lines(labels: dict) -> list[str]:
    lines = [f"{ref['label']}: {ref['name']} ({ref['kind']})" for ref in labels["refs"]]
    lines += [f"{f['label']}: {f['description']} (worked out on {f['as_of']})" for f in labels["figures"]]
    lines += [f"{d['label']}: {d['description']}" for d in labels["dates"]]
    return lines


def history(thread: dict | None) -> list[dict]:
    """The earlier turns as the agent sees them: each question, then what was answered and with which labels.
    No figure value; the last turn also lists every label the new question may use."""
    if not thread:
        return []
    messages = []
    for number, turn in enumerate(thread["turns"], 1):
        finish = turn.get("finish") or {}
        text = f"Earlier answer: {turn['status']}"
        if finish.get("figures"):
            text += ", naming " + ", ".join(finish["figures"])
        if finish.get("options"):
            text += ", offering " + ", ".join(finish["options"])
        if finish.get("refuse_reason"):
            text += f" ({finish['refuse_reason']})"
        text += "."
        if number == len(thread["turns"]):
            text += " Labels you may use again (figures are worked out afresh): " + "; ".join(
                _label_lines(thread["labels"]))
        messages += [{"role": "user", "content": turn["question"]}, {"role": "assistant", "content": text}]
    return messages


def _selected(thread: dict | None, selection: str | None, session_: Session) -> str | None:
    """The record id of a tapped option. It must be an option of the last answer."""
    if selection is None:
        return None
    options = thread["turns"][-1]["finish"]["options"] if thread else []
    if selection not in options or selection not in session_.refs:
        raise Problem(409, "Choose one of the options offered with the last answer.")
    return session_.refs[selection].id


def answer(cred: str | Credential, question: str, *, today: date, selection: str | None = None,
           continuation_token: str | None = None, sleep: Callable[[float], None] = time.sleep) -> tuple[dict, AgentResult]:
    """Run one question. Returns the body so far (status, finish, options, continuation, as_of) and the agent's
    result, which step 14 turns into the reply and the cards."""
    with session(cred, readonly=True, capability="model.use") as (_, shop, actor):
        pass                       # a viewer stops here: no quota spent, no model call
    thread = continuation.read_thread(continuation_token, shop, actor) if continuation_token else None
    session_ = restore(thread["labels"] if thread else None, today)
    selected = _selected(thread, selection, session_)
    record = uuid4()
    steps: list[dict] = []
    with audit.question(cred, record, text=question, as_of=today, selection=selected) as turn:
        if thread:
            turn["previous_id"] = thread["turns"][-1]["record"]
        with audit.interpretation(cred, "question", question, question_id=record) as outcome:
            outcome["steps"] = steps
            with gateway.trace(shop, actor):
                result = run_agent(Tools(AskReader(cred), today, session_), question, history=history(thread),
                                   selection=selection, sleep=sleep, steps=steps)
            outcome["parsed"] = {"status": result.status, "finish": result.finish, "calls": result.calls,
                                 "invalid_steps": result.invalid_steps, "waited": result.waited,
                                 "error": result.error}
            if result.error:
                raise Problem(502, ERRORS[result.error])
        turn["disposition"] = result.status
        turn["plan"] = outcome["parsed"]
        turn["evidence"] = result.finish["figures"]
    finish = result.finish
    new_turn = {"question": question, "status": result.status, "record": str(record), "finish": finish}
    token = continuation.issue_thread(shop, actor, {"turns": [*(thread["turns"] if thread else []), new_turn],
                                                    "labels": carry(result.session)})
    body = {"status": result.status, "options": finish["options"], "refuse_reason": finish["refuse_reason"],
            "continuation": token, "as_of": today.isoformat()}
    return body, result
