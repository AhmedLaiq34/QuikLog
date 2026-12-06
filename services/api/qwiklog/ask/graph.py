"""The Ask agent loop (Phase 4 plan, step 12, section 11.1): a question becomes tool calls, a checked finish
and a status. Native tool calls only (form A).

Each step is one model call (role `ask_step`, tool_choice required, so `finish` is a tool too); code runs the tool
and hands its text back. At most MAX_CALLS model calls, refused ones included. An invalid step (a Groq refusal,
no tool call, two calls, an unknown tool, ref or label, arguments that do not fit) goes back to the model as that
step's result and counts toward the limit. Code, never the model, sets the status (`status.answer_status`).

LangGraph only runs the nodes: no checkpointer, no model integration, no tracing (as for entry, ADR 004). Every
model call, tool run and finish leaves a step record in Task G4b's shapes, for `audit.interpretation`.
"""

from __future__ import annotations

import json
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import TypedDict

from langgraph.graph import END, START, StateGraph
from langsmith import tracing_context

from qwiklog.ai import gateway
from qwiklog.ai.audit import args_hash
from qwiklog.ask.errors import SearchUnusable
from qwiklog.ask.labels import Session
from qwiklog.ask.prompt import first_message, system_prompt
from qwiklog.ask.schemas import tool_specs
from qwiklog.ask.status import answer_status
from qwiklog.ask.tools import Tools
from qwiklog.errors import Problem

MAX_CALLS = 6
MAX_RETRY_AFTER = 60     # a 429 asking for a longer wait ends the question
# Seconds a question may wait in all for the minute allowance. The plan said 120; measured live on 6 December
# 2026, a step of gpt-oss-20b costs about 3,800 tokens, so the 8,000-token minute fits about one step a minute
# and a four-step question needs three to four minutes. The owner may lower this once the tool list is shorter.
MAX_WAIT = 300
SHORTENED = "(shortened to save room: {} more lines not shown)"

# What the model is told when Groq refused its step (register row "Ask invalid step").
REFUSED = {
    "json_validate_failed": "the arguments were not valid JSON",
    "tool_use_failed": "the tool call did not fit its tool",
    "output_parse_failed": "the reply could not be read as a tool call",
}


@dataclass
class AgentResult:
    finish: dict | None
    status: str | None              # answered, answered_unverified, clarify or refused; None on an error
    session: Session                # refs, figures, dates and every tool call
    calls: int                      # model calls made, refused ones included
    invalid_steps: int
    steps: list[dict]               # audit step records (Task G4b's node shapes)
    error: str | None               # "step limit" | "search rejected twice" | "finish refused twice" | None
    waited: float = 0.0             # seconds waited for the minute allowance


@dataclass
class _Run:
    tools: Tools
    messages: list[dict]
    specs: list[dict]
    sleep: Callable[[float], None]
    steps: list[dict] = field(default_factory=list)
    calls: int = 0
    invalid: int = 0
    waited: float = 0.0
    finish_resent: bool = False
    pending: tuple[str, str, dict] | None = None      # (call id, tool name, arguments) of the last step
    next: str = "step"
    error: str | None = None
    status: str | None = None


class _State(TypedDict):
    run: _Run


def _tool_name(name) -> str | None:
    """The audit's tool column holds 1 to 64 characters."""
    return str(name)[:64] or None


def _size(run: _Run) -> int:
    body = {"messages": run.messages, "tools": run.specs}
    return len(json.dumps(body, ensure_ascii=False, separators=(",", ":")).encode()) + 300


def _shorten(text: str) -> str:
    lines = [line for line in text.split("\n") if not line.startswith("(shortened to save room")]
    if len(lines) <= 1:
        return text[: max(80, len(text) // 2)]
    keep = max(1, len(lines) // 2)
    return "\n".join([*lines[:keep], SHORTENED.format(len(lines) - keep)])


def _fit(run: _Run, room: int) -> None:
    """Shorten the longest earlier tool results until the request fits the per-call budget, so a long question
    is not refused with 422. Their labels stay in the session; only the model's view of them is cut."""
    while _size(run) > room:
        results = [m for m in run.messages if m["role"] == "tool" and len(m["content"]) > 120]
        if not results:
            return
        longest = max(results, key=lambda m: len(m["content"]))
        shorter = _shorten(longest["content"])
        if len(shorter) >= len(longest["content"]):
            return
        longest["content"] = shorter


def _call(run: _Run):
    """One model call. A 429 with a short Retry-After waits and repeats without counting a call."""
    cap = gateway.output_cap("ask_step", "", gateway.model_name("ask_step"))
    _fit(run, gateway.request_room("ask_step", cap))
    while True:
        try:
            return gateway.chat("ask_step", run.messages, cap, tools=run.specs)
        except Problem as problem:
            wait = getattr(problem, "retry_after", None)
            if (problem.status != 429 or wait is None or wait > MAX_RETRY_AFTER
                    or run.waited + wait > MAX_WAIT):
                raise
            run.sleep(wait)
            run.waited += wait


def _step(state: _State):
    run = state["run"]
    if run.calls >= MAX_CALLS:
        run.error, run.next = "step limit", END
        return {"run": run}
    run.calls += 1
    run.next = "step"
    step = {"node": "ask_step", "parsed": {"call": run.calls}, "status": "ok", "error": None}
    started = time.monotonic()
    with gateway.record() as exchange:
        try:
            try:
                message, _ = _call(run)
            except gateway.InvalidReply as refused:
                run.invalid += 1
                step.update(status="failed", error=refused.code)
                run.messages.append({"role": "user", "content": (
                    f"Your last step was refused ({REFUSED[refused.code]}). Reply with one valid tool call. "
                    "If the tools already gave what the question needs, call finish.")})
                return {"run": run}
            _read_step(run, message, step)
        except BaseException as exc:
            step.update(status="failed", error=exc.message if isinstance(exc, Problem) else type(exc).__name__)
            raise
        finally:
            step.update({key: exchange.get(key) for key in (
                "model", "prompt_hash", "schema_hash", "raw_output", "tokens", "latency_ms")})
            if step["latency_ms"] is None:
                step["latency_ms"] = round((time.monotonic() - started) * 1000)
            run.steps.append(step)
    return {"run": run}


def _read_step(run: _Run, message: dict, step: dict) -> None:
    """Act on the model's message: no call, two calls and arguments that are not a JSON object are invalid
    steps; otherwise the call goes to `finish` (check) or to its tool (run)."""
    text, calls = message.get("content") or "", message["tool_calls"]
    if text:
        step["parsed"]["text"] = text[:500]       # words outside a tool call are ignored, and kept here
    if not calls:
        run.invalid += 1
        run.messages += [{"role": "assistant", "content": text},
                         {"role": "user", "content": "Call a tool, or finish."}]
        return
    first = calls[0]
    name, raw = first["function"]["name"], first["function"]["arguments"]
    step["tool"] = _tool_name(name)
    step["parsed"]["tool"] = str(name)[:64]
    run.messages.append({"role": "assistant", "content": text, "tool_calls": [first]})
    try:
        args = json.loads(raw)
    except ValueError:
        args = None
    if isinstance(args, dict):
        step["args_hash"] = args_hash(args)
    problem = ("one tool at a time. Call them one by one." if len(calls) > 1
               else "the arguments are not a JSON object." if not isinstance(args, dict) else None)
    if problem is not None:
        run.invalid += 1
        step["parsed"]["invalid"] = problem
        run.messages.append({"role": "tool", "tool_call_id": first["id"], "content": "Error: " + problem})
        return
    run.pending = (first["id"], name, args)
    run.next = "check" if name == "finish" else "run"


def _run_tool(state: _State):
    run = state["run"]
    call_id, name, args = run.pending
    session = run.tools.session
    before = set(session.labels())
    step = {"node": "ask_tool", "tool": _tool_name(name), "args_hash": args_hash(args), "status": "ok",
            "input": json.dumps(args, ensure_ascii=False)}
    run.next = "step"
    try:
        text = run.tools.run(name, args)
    except SearchUnusable as error:
        step.update(status="failed", error=str(error), raw_output=str(error))
        run.error, run.next = "search rejected twice", END
        run.steps.append(step)
        return {"run": run}
    record = session.calls[-1]
    if record["invalid"]:
        run.invalid += 1
    step.update(raw_output=text, parsed={"labels": [label for label in session.labels() if label not in before],
                                         "ok": record["ok"], "invalid": record["invalid"]})
    run.steps.append(step)
    run.messages.append({"role": "tool", "tool_call_id": call_id, "content": text})
    return {"run": run}


def _check(state: _State):
    """`Tools.finish` checks the labels, the clarification and the reason. A refused finish goes back once."""
    run = state["run"]
    call_id, _, args = run.pending
    session = run.tools.session
    text = run.tools.run("finish", args)
    step = {"node": "ask_finish", "tool": "finish", "args_hash": args_hash(args), "status": "ok",
            "input": json.dumps(args, ensure_ascii=False), "raw_output": text}
    if session.finish is not None:
        run.status = answer_status(session)
        step["parsed"] = {"status": session.finish["status"], "labels": session.finish["figures"],
                          "set_status": run.status}
        run.next = END
    else:
        run.invalid += 1
        step.update(status="failed", error=text[:300])
        if run.finish_resent:
            run.error, run.next = "finish refused twice", END
        else:
            run.finish_resent, run.next = True, "step"
            run.messages.append({"role": "tool", "tool_call_id": call_id, "content": text})
    run.steps.append(step)
    return {"run": run}


def _build():
    graph = StateGraph(_State)
    graph.add_node("step", _step)
    graph.add_node("run", _run_tool)
    graph.add_node("check", _check)
    graph.add_edge(START, "step")
    for node in ("step", "run", "check"):
        graph.add_conditional_edges(node, lambda state: state["run"].next, ["step", "run", "check", END])
    return graph.compile()


_GRAPH = _build()


def run_agent(tools: Tools, question: str, *, history: list[dict] | tuple = (), selection: str | None = None,
              sleep: Callable[[float], None] = time.sleep, steps: list[dict] | None = None) -> AgentResult:
    """Run one question. `history` is the thread's earlier turns as user and assistant messages (step 13);
    `selection` is an option the shopkeeper tapped. The caller opens the gateway trace (shop and actor). Step
    records are appended to `steps` when given, so the caller keeps them even when a model call raises."""
    messages = [{"role": "system", "content": system_prompt()}, *history,
                {"role": "user", "content": first_message(question, tools.today, selection=selection)}]
    run = _Run(tools, messages, tool_specs(sql="query" in tools.names, help="search_help" in tools.names), sleep)
    if steps is not None:
        run.steps = steps
    # LangSmith would send the shop's words out if the environment switched tracing on.
    with tracing_context(enabled=False):
        _GRAPH.invoke({"run": run}, {"recursion_limit": 4 * MAX_CALLS + 8})
    session = tools.session
    return AgentResult(session.finish if run.status else None, run.status, session, run.calls, run.invalid,
                       run.steps, run.error, run.waited)
