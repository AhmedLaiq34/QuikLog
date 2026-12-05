"""The period suite: how well one model call writes the typed period of a question (Phase 4 plan, step 4).

The model reads only the period, as a `Period` (qwiklog/ask/periods.py). Code turns it into dates with the
product's `resolve`, and the dates are compared with the case's expected dates, so equivalent kinds ("November" as
`between` or as `last_month`) both count. Re-scoring a saved reply file calls no model. Recording (`--live`) makes
one `research` call per case through the gateway and needs the owner's go-ahead (about 500 tokens a case plain,
760 with the calendar).

    python -m evals.run --suite periods --replies evals/ask/lab/runs/x5_qwen.jsonl     # re-score, no model call
    python -m evals.run --suite periods --live --variant calendar --replies .local/periods-calendar.jsonl
"""

from __future__ import annotations

import json
import time
from datetime import date
from pathlib import Path

TODAY = date(2026, 12, 3)  # the cases' "today": Thursday 3 December 2026

PLAIN = ("Read the time period in a Pakistani shopkeeper's question about their books. Today is {weekday} "
         "{today}; weeks start on Monday. Return the period as kind and fields; unused fields are null. "
         "kind: now (a balance now), today, yesterday, day_before_yesterday, this_week, last_week, this_month, "
         "last_month, this_year, on_date (date), as_of_date (date: a balance at the end of that day), between "
         "(start, end; end null means today), last_n_days (days, counting today), all_time, future (the "
         "question is about the future), unclear (the period cannot be told; it should be asked). "
         "Write every date as YYYY-MM-DD.")
CALENDAR = " Calendar (copy dates from it; never count days yourself): {calendar}."


def schema() -> dict:
    """The strict reply schema: every field required, nullable fields as anyOf (Groq validates it)."""
    from qwiklog.ask.periods import KINDS

    def nullable(kind, **extra):
        return {"anyOf": [{"type": kind, **extra}, {"type": "null"}]}

    return {
        "type": "object", "additionalProperties": False,
        "required": ["kind", "date", "start", "end", "days"],
        "properties": {
            "kind": {"type": "string", "enum": list(KINDS)},
            "date": nullable("string", description="YYYY-MM-DD, for on_date and as_of_date"),
            "start": nullable("string", description="YYYY-MM-DD, for between"),
            "end": nullable("string", description="YYYY-MM-DD inclusive, for between; null means today"),
            "days": nullable("integer", description="for last_n_days, counting today"),
        },
    }


def instruction(variant: str, today: date = TODAY) -> str:
    from qwiklog.ask.periods import calendar

    text = PLAIN.format(weekday=today.strftime("%A"), today=today.isoformat())
    if variant == "calendar":
        text += CALENDAR.format(calendar=calendar(today))
    elif variant != "plain":
        raise ValueError(f"unknown variant {variant!r}")
    return text


def dates_of(period: dict | None, today: date = TODAY):
    """The product's dates for a saved period, in the lab's form: [start, end], ["through", day], ["all_time"],
    "future", "unclear", or "refused" (the resolver refused it for another reason). None when nothing was read."""
    from pydantic import ValidationError

    from qwiklog.ask.periods import Period, PeriodError, resolve

    if not period:
        return None
    try:
        span = resolve(Period(**period), today)
    except ValidationError:
        return "invalid"
    except PeriodError:
        return period.get("kind") if period.get("kind") in ("future", "unclear") else "refused"
    if not span.flow:
        return ["through", span.end.isoformat()]
    if span.start is None:
        return ["all_time"]
    return [span.start.isoformat(), span.end.isoformat()]


def correct(got, case: dict) -> bool:
    expected = case["expected"]
    if case.get("ambiguous"):
        return any(got == option for option in expected)
    return got == expected


def score(cases: list[dict], replies: list[dict]) -> dict:
    by_id = {reply["id"]: reply for reply in replies}
    rows, tokens = [], []
    for case in cases:
        reply = by_id.get(case["id"])
        if reply is None:
            continue
        got = dates_of(reply.get("period"))
        rows.append({"id": case["id"], "text": case["text"], "got": got, "expected": case["expected"],
                     "correct": got is not None and correct(got, case), "error": reply.get("error")})
        if reply.get("tokens"):
            tokens.append(reply["tokens"])
    return {"cases": len(cases), "scored": len(rows), "correct": sum(r["correct"] for r in rows),
            "errors": sum(1 for r in rows if r["error"]), "tokens": sum(tokens),
            "median_tokens": sorted(tokens)[len(tokens) // 2] if tokens else 0, "rows": rows}


def record(cases: list[dict], path: Path, variant: str) -> None:
    """One research call per case not yet saved. Spends quota: run only with the owner's go-ahead."""
    from qwiklog.ai import gateway

    seen = set()
    if path.exists():
        seen = {json.loads(line)["id"] for line in path.read_text(encoding="utf-8").splitlines() if line}
    path.parent.mkdir(parents=True, exist_ok=True)
    text = instruction(variant)
    for case in cases:
        if case["id"] in seen:
            continue
        started = time.perf_counter()
        try:
            with gateway.record() as usage:
                period = gateway.structured("research", text, case["text"], schema())
            tokens, error = usage.get("tokens", 0), None
        except Exception as exc:  # noqa: BLE001  a refused or failed call is a scored failure, not a crash
            period, tokens, error = None, 0, f"{type(exc).__name__}: {exc}"
            if getattr(exc, "status", None) == 429:
                print("Stopped by the quota; run again later to resume.")
                break
        reply = {"id": case["id"], "variant": variant, "period": period, "tokens": tokens, "error": error,
                 "latency_ms": round((time.perf_counter() - started) * 1000)}
        with path.open("a", encoding="utf-8") as out:
            out.write(json.dumps(reply, ensure_ascii=False) + "\n")
        print(case["id"], case["text"], "->", dates_of(period), flush=True)


def report(cases: list[dict], replies: list[dict], *, verbose: bool) -> dict:
    result = score(cases, replies)
    if verbose:
        for row in result["rows"]:
            if not row["correct"]:
                print(f"  {row['id']} {row['text']!r}: got {row['got']}, expected {row['expected']}"
                      + (f" ({row['error']})" if row["error"] else ""))
    summary = {k: v for k, v in result.items() if k != "rows"}
    print(json.dumps({"suite": "periods", **summary}))
    return summary
