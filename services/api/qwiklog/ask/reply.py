"""The reply sentence and its guard (Phase 4 plan, step 14, task 4.7). The model writes words; code writes every
figure, date and name.

The reply model (role `ask_reply`) sees the question, the status and each chosen label's description, which holds
no figure, never a value, a name or a date. It writes each one as its label in braces. The guard checks
characters only: no character of a Unicode number category outside a label, no unknown label, every chosen label
used, at least one label in an answer, no stray brace, 1 to 600 characters. On a problem the model is asked once
more with the problems listed; a second failure leaves the reply empty and the cards still carry every figure.
"""

from __future__ import annotations

import json
import re
import time
import unicodedata
from functools import cache
from pathlib import Path

from qwiklog.ai import gateway
from qwiklog.ask import format as fmt
from qwiklog.ask.labels import Figure, Session
from qwiklog.errors import Problem

PROMPT_FILE = Path(__file__).resolve().parents[1] / "ai" / "prompts" / "ask_reply.txt"
SCHEMA = {"type": "object", "properties": {"reply": {"type": "string"}}, "required": ["reply"],
          "additionalProperties": False}
FORMAT = {"type": "json_schema", "json_schema": {"name": "reply", "strict": True, "schema": SCHEMA}}
PLACEHOLDER = re.compile(r"\{([rfdu][0-9]{1,3})\}")
MAX_LENGTH = 600
REPLY_ERROR = "The sentence could not be written. The figures below are correct."

REASONS = {
    "change_request": "the shopkeeper asked to change the books, and this app only reads them",
    "future": "the question is about the future, which the books cannot know",
    "another_shop": "the question is about another shop",
    "cannot_know": "the books do not record this",
    "unsupported": "this kind of question is not supported yet",
}


@cache
def instruction() -> str:
    return PROMPT_FILE.read_text(encoding="utf-8").strip()


def chosen(finish: dict) -> list[str]:
    """The labels the reply must use: the finish's figures, or a clarification's options."""
    return list(finish["options"] if finish["status"] == "clarify" else finish["figures"])


def _meaning(session: Session, label: str) -> str:
    if label in session.figures:
        return session.figures[label].description
    if label in session.dates:
        return session.dates[label].description
    ref = session.refs[label]
    return f"a {ref.kind}" if ref.kind != "entry" else "an entry"


def material(question: str, status: str, session: Session, finish: dict) -> str:
    """What the reply model reads. Descriptions name records only as {r} labels, so no name reaches it."""
    lines = [f"Question: {question}", f"Status: {status}"]
    if finish["status"] == "clarify":
        lines.append(f"Ask: {finish['clarify_question']}")
    if finish["status"] == "refuse":
        lines.append(f"Reason: {REASONS[finish['refuse_reason']]}")
    for label in finish.get("passages", []):
        passage = session.passages[label]
        lines.append(f"Help passage (explain from it, in the question's language): {passage.title}. {passage.text}")
    labels = chosen(finish)
    if labels:
        lines.append("Labels:")
        lines += [f"{{{label}}}: {_meaning(session, label)}" for label in labels]
    else:
        lines.append("Labels: none. Write no label.")
    return "\n".join(lines)


def guard(text: str, chosen_labels: list[str], known: set[str], *, answered: bool, cites: bool = False) -> list[str]:
    """Problems (fixed phrases), empty when the reply passes. Characters only: it never reads words."""
    problems = []
    rest = PLACEHOLDER.sub("", text)
    used = PLACEHOLDER.findall(text)
    if any(unicodedata.category(ch)[0] == "N" for ch in rest):
        problems.append("digit outside a label")
    if any(label not in known for label in used):
        problems.append("unknown label")
    if any(label not in used for label in chosen_labels):
        problems.append("label left out")
    if answered and not used and not cites:
        problems.append("answered with no figure")
    if "{" in rest or "}" in rest:
        problems.append("stray brace")
    if not 1 <= len(text) <= MAX_LENGTH:
        problems.append("bad length")
    return problems


def value_text(figure: Figure) -> str:
    if figure.unit == "paisa":
        return fmt.money(figure.value)
    if figure.unit == "count":
        return fmt.count(figure.value)
    return fmt.quantity(figure.value, figure.unit)


def fill(text: str, session: Session, *, dates: bool = True) -> str:
    """Put each label's value in. A flow figure (over a period) carries its dates in brackets, so the period is
    always stated by code."""
    def one(match):
        label = match.group(1)
        if label in session.figures:
            figure = session.figures[label]
            value = value_text(figure)
            if dates and figure.start is not None and figure.end is not None:
                value += f" ({figure.start.isoformat()} to {figure.end.isoformat()})"
            return value
        if label in session.dates:
            return fmt.day(session.dates[label].value)
        if label in session.refs:
            return session.refs[label].name
        return match.group(0)
    return PLACEHOLDER.sub(one, text)


def _check(reply: dict) -> None:
    if not isinstance(reply.get("reply"), str):
        raise ValueError("reply must be a string")


def write(question: str, status: str, session: Session, finish: dict, steps: list[dict]) -> tuple[str | None, str | None]:
    """(reply, reply_error). Two attempts; a refused reply counts as a failed attempt. A transport error (429,
    503, 502) is raised. Each attempt leaves an `ask_reply` and an `ask_guard` step."""
    sent = material(question, status, session, finish)
    messages = [{"role": "system", "content": instruction()}, {"role": "user", "content": sent}]
    labels, known = chosen(finish), set(session.labels())
    answered = status in ("answered", "answered_unverified")
    cap = gateway.output_cap("ask_reply", question, gateway.model_name("ask_reply"))
    for attempt in (1, 2):
        step = {"node": "ask_reply", "input": sent, "parsed": {"attempt": attempt}, "status": "ok", "error": None}
        started = time.monotonic()
        text = None
        with gateway.record() as exchange:
            try:
                reply, _ = gateway.chat("ask_reply", messages, cap, response_format=FORMAT, check=_check,
                                        raise_refused=True)
                text = reply.get("reply") if isinstance(reply.get("reply"), str) else None
            except gateway.InvalidReply as refused:
                step.update(status="failed", error=refused.code)
            except BaseException as exc:
                step.update(status="failed", error=exc.message if isinstance(exc, Problem) else type(exc).__name__)
                raise
            finally:
                step.update({key: exchange.get(key) for key in (
                    "model", "prompt_hash", "schema_hash", "raw_output", "tokens", "latency_ms")})
                if step["latency_ms"] is None:
                    step["latency_ms"] = round((time.monotonic() - started) * 1000)
                steps.append(step)
        problems = ["no reply"] if text is None else guard(text, labels, known, answered=answered,
                                                                       cites=bool(finish.get("passages")))
        steps.append({"node": "ask_guard", "status": "ok" if not problems else "failed",
                      "parsed": {"attempt": attempt, "problems": problems}})
        if not problems:
            return fill(text, session), None
        earlier = [] if text is None else [{"role": "assistant",
                                            "content": json.dumps({"reply": text}, ensure_ascii=False)}]
        messages = [*messages, *earlier,
                    {"role": "user", "content": "Your reply had these problems: " + "; ".join(problems)
                     + ". Write it again, with every figure, date and name only as its label."}]
    if finish["status"] == "clarify" and finish["clarify_question"]:
        # The agent's own question already passed the no-digit check; it is the clarification.
        return finish["clarify_question"], None
    return None, REPLY_ERROR
