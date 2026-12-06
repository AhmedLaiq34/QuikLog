"""The entry pipeline as a LangGraph: read -> lookup -> numbers -> review -> guard.

read, numbers and review are model calls, always through qwiklog.ai.gateway. LangGraph only runs the
steps: no model integration, checkpointer or tracing. Each node appends its step record (see
QWIKLOG_BUILD_PLAN.md section 10 and docs/decisions/004-entry-graph.md). A node that fails fails the entry.
"""

from collections.abc import Callable
from contextlib import contextmanager
import json
import time
from typing import TypedDict

from langgraph.graph import END, START, StateGraph
from langsmith import tracing_context

from qwiklog.ai import gateway
from qwiklog.errors import Problem

from . import guard, numbers, provider, review


# shortcut: Qwen may write 1,000 tokens a minute, which fits about 4 items through the three calls
# (read about 80 a item, review 50; measured 1 December 2026). Raise this with the account's limits.
MAX_ITEMS = 4


class _State(TypedDict, total=False):
    text: str
    catalog: dict
    search: Callable
    steps: list
    reading: provider._Extraction
    found: dict  # the records offered: {"party": [...], "lines": [[...], ...]}
    readings: dict  # the number reader's digits, by the field they answer
    shortlists: dict  # the same records, labelled for the review
    checked: review.Review
    draft: dict


@contextmanager
def _step(steps: list, node: str, sent: str | None = None, *, share: bool = False):
    """Record one node, whether it succeeds or fails. The caller fills "parsed".
    `share` also gives the node's model call to the entry's own record."""
    step = {"node": node, "input": sent, "parsed": None, "status": "ok", "error": None}
    started = time.monotonic()
    with gateway.record(share=share) as exchange:
        try:
            yield step
        except BaseException as exc:
            step.update(status="failed", error=exc.message if isinstance(exc, Problem) else type(exc).__name__)
            raise
        finally:
            step.update({key: exchange.get(key) for key in (
                "model", "prompt_hash", "schema_hash", "raw_output", "tokens", "latency_ms")})
            if step["latency_ms"] is None:
                step["latency_ms"] = round((time.monotonic() - started) * 1000)
            steps.append(step)


def _read(state: _State):
    # The entry's own record keeps this call's model, hashes and raw reply.
    with _step(state["steps"], "read", state["text"], share=True) as step:
        reading = provider.read(state["text"])
        step["parsed"] = reading.model_dump()
    if len(reading.lines) > MAX_ITEMS and (gateway.model_name("entry") in gateway.OUTPUT_CEILINGS
                                           or gateway.model_name("review") in gateway.OUTPUT_CEILINGS):
        # The review could never fit in this minute, so "retry" would fail every time.
        raise Problem(422, f"This is too long to check in one go. Split it into entries of up to {MAX_ITEMS} items.")
    return {"reading": reading}


def _lookup(state: _State):
    """Search with the quoted phrase and the model's search words. A phrase not in the words is not used."""
    text, reading = state["text"], state["reading"]
    wanted = []  # (line index, or None for the party; request)
    role = guard.ROLES.get(guard.kind_of(text, reading))
    if role and guard.quoted(text, reading.party):
        wanted.append((None, (role, [reading.party, *reading.party_terms])))
    for index, line in enumerate(reading.lines):
        if guard.quoted(text, line.product):
            wanted.append((index, ("product", [line.product, *line.terms])))
    requests = [request for _, request in wanted]
    with _step(state["steps"], "lookup", json.dumps(requests, ensure_ascii=False)) as step:
        results = state["search"](requests) if requests else []
        step["parsed"] = results
    found = {"party": [], "lines": [[] for _ in reading.lines]}
    for (index, _), records in zip(wanted, results, strict=True):
        if index is None:
            found["party"] = records
        else:
            found["lines"][index] = records
    return {"found": found}


def _after_lookup(state: _State):
    return "numbers" if guard.to_read(state["text"], state["reading"]) else "review"


def _numbers(state: _State):
    wanted = guard.to_read(state["text"], state["reading"])
    phrases = [phrase for _, phrase in wanted]
    with _step(state["steps"], "numbers", numbers.message(phrases)) as step:
        values = numbers.values(phrases)
        step["parsed"] = [{"words": phrase, "number": value} for phrase, value in zip(phrases, values)]
    return {"readings": {key: value for (key, _), value in zip(wanted, values)}}


def _review(state: _State):
    text, reading, readings = state["text"], state["reading"], state.get("readings", {})
    shortlists = review.label(state["found"])
    sent = review.message(text, reading, [(phrase, readings.get(key)) for key, phrase in
                                          guard.to_read(text, reading)], shortlists)
    with _step(state["steps"], "review", sent) as step:
        checked = review.check(sent, text, len(reading.lines))
        step["parsed"] = checked.model_dump()
    return {"shortlists": shortlists, "checked": checked}


def _guard(state: _State):
    with _step(state["steps"], "guard") as step:
        draft = guard.draft(state["text"], state["catalog"], state["reading"], state["shortlists"],
                            state.get("readings", {}), state["checked"])
        step["parsed"] = draft
    return {"draft": draft}


def _build():
    graph = StateGraph(_State)
    for name, node in (("read", _read), ("lookup", _lookup), ("numbers", _numbers), ("review", _review),
                       ("guard", _guard)):
        graph.add_node(name, node)
    graph.add_edge(START, "read")
    graph.add_edge("read", "lookup")
    graph.add_conditional_edges("lookup", _after_lookup, ["numbers", "review"])
    graph.add_edge("numbers", "review")
    graph.add_edge("review", "guard")
    graph.add_edge("guard", END)
    return graph.compile()


_GRAPH = _build()


def run(text: str, catalog: dict, search: Callable, steps: list) -> dict:
    # LangSmith would send the shop's words out if the environment switched tracing on.
    with tracing_context(enabled=False):
        return _GRAPH.invoke({"text": text, "catalog": catalog, "search": search, "steps": steps})["draft"]
