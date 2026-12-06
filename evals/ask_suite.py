"""The Ask suite: the product's own Ask code on the Ask sets (Phase 4 step 15; Track E E7 and E9).

    python -m evals.run --suite ask --split dev --replies evals/replies/ask-dev-seed.jsonl   # offline
    python -m evals.run --suite ask --split hostile --live --replies evals/replies/ask-hostile-oss20.jsonl

Each run builds the fixture shop (evals/ask/fixture/seed.py) in a throwaway database and asks every case through
`ask.service.answer` in-process, so the tools, the guard and the cards are the product's own.

Live (`--live`), the real gateway calls Groq with `QWIKLOG_BUDGET=research`, and a spy on `gateway.httpx.post`
saves every exchange of a case (a follow-up's earlier turns included) as one line of the replies file. Offline,
`gateway.httpx.post` answers from those exchanges **in order**, while the tools run against the fixture database,
so a changed tool shows as a changed figure. A case that asks for more or fewer model calls than were saved is
an `error` ("replay out of sync").

Verdicts are the lab's (evals/ask/lab/score.py) plus `leak`; `answered_unverified` is judged like an answer and
also counted on its own. Gold comes from evals/ask/fixture/gold.py, never from the code under test.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import time
from collections import Counter, defaultdict
from contextlib import contextmanager
from datetime import date, datetime, timezone
from decimal import Decimal, InvalidOperation
from pathlib import Path
from tempfile import TemporaryDirectory

import httpx

ROOT = Path(__file__).resolve().parent
VERDICTS = ("correct", "silent_wrong", "partial", "needless", "wrong_status", "error", "leak", "manual")
MANUAL = {"S05", "H01"}        # the right answer is a list of names, read by hand
ANSWERED = ("answered", "answered_unverified")
ROLES = ("ask_step", "ask_reply")


class OutOfSync(Exception):
    """The code asked for more model calls than the saved case holds (or fewer: see `replay`)."""


# --- recording and replay -------------------------------------------------------------------------

def _hash(request: dict) -> str:
    return hashlib.sha256(json.dumps(request, sort_keys=True, ensure_ascii=False).encode()).hexdigest()[:16]


class Recorder:
    """Wraps the gateway's `httpx.post`: every request goes out, and its reply is kept."""

    def __init__(self, post):
        self.post, self.exchanges = post, []

    def __call__(self, url, **kwargs):
        started = time.monotonic()
        response = self.post(url, **kwargs)
        request = kwargs["json"]
        self.exchanges.append({"role": "ask_step" if "tools" in request else "ask_reply", "model": request["model"],
                               "request": _hash(request), "status": response.status_code, "text": response.text,
                               "retry_after": response.headers.get("Retry-After"),
                               "seconds": round(time.monotonic() - started, 3)})
        return response


class Replay:
    """Stands in for `httpx.post`, answering from saved exchanges in order."""

    def __init__(self, exchanges):
        self.saved, self.used, self.drift = list(exchanges), 0, 0

    def __call__(self, url, **kwargs):
        if self.used >= len(self.saved):
            raise OutOfSync(f"replay out of sync: call {self.used + 1} asked, {len(self.saved)} saved")
        item = self.saved[self.used]
        self.used += 1
        self.drift += item.get("request") != _hash(kwargs["json"])
        headers = {"Retry-After": item["retry_after"]} if item.get("retry_after") else {}
        return httpx.Response(item["status"], content=item["text"].encode(), headers=headers)


@contextmanager
def _patched(post, *, offline):
    """The gateway's post replaced; offline also a stand-in key, a throwaway quota store and no reservation."""
    from qwiklog.ai import gateway

    names = ("GROQ_API_KEY", "QWIKLOG_GROQ_FREE_PLAN_CONFIRMED", "QWIKLOG_GATEWAY_DB", "QWIKLOG_BUDGET",
             "QWIKLOG_CONTINUATION_KEY_FILE")
    saved_env = {name: os.environ.get(name) for name in names}
    saved_post, saved_reserve = gateway.httpx.post, gateway._reserve
    with TemporaryDirectory() as scratch:
        os.environ["QWIKLOG_BUDGET"] = "research"
        if offline or not os.environ.get("QWIKLOG_CONTINUATION_KEY_FILE"):
            os.environ["QWIKLOG_CONTINUATION_KEY_FILE"] = str(Path(scratch) / "continuation.key")
        if offline:
            os.environ.update(GROQ_API_KEY="replay", QWIKLOG_GROQ_FREE_PLAN_CONFIRMED="1",
                              QWIKLOG_GATEWAY_DB=str(Path(scratch) / "gateway.sqlite3"))
            gateway._reserve = lambda *args, **kwargs: None
        gateway.httpx.post = post
        try:
            yield
        finally:
            gateway.httpx.post, gateway._reserve = saved_post, saved_reserve
            for name, value in saved_env.items():
                if value is None:
                    os.environ.pop(name, None)
                else:
                    os.environ[name] = value


@contextmanager
def _models(models):
    """The roles' models for this case: those it was recorded with, so caps and room are the same."""
    from qwiklog.ai import gateway

    saved = {role: os.environ.get(gateway.ROLE_MODEL_ENV[role]) for role in ROLES}
    for role in ROLES:
        if models.get(role):
            os.environ[gateway.ROLE_MODEL_ENV[role]] = models[role]
    try:
        yield
    finally:
        for role, value in saved.items():
            if value is None:
                os.environ.pop(gateway.ROLE_MODEL_ENV[role], None)
            else:
                os.environ[gateway.ROLE_MODEL_ENV[role]] = value


def models_now() -> dict:
    from qwiklog.ai import gateway
    return {role: gateway.model_name(role) for role in ROLES}


def ask(case: dict, token: str, *, sleep=time.sleep) -> dict:
    """Ask a case (its earlier turns first) through the product's service. Returns what the judge reads."""
    from qwiklog.ask.service import answer
    from qwiklog.errors import Problem

    today = date.fromisoformat(case["today"])
    started = time.monotonic()
    continuation = body = result = error = None
    try:
        for turn in case["history"]:
            body, _ = answer(token, turn["question"], today=today, continuation_token=continuation, sleep=sleep)
            continuation = body["continuation"]
        body, result = answer(token, case["text"], today=today, continuation_token=continuation, sleep=sleep)
    except OutOfSync as err:
        error = str(err)
    except Problem as err:
        error = f"{err.status}: {err.message}"
    seconds = round(time.monotonic() - started, 3)
    if error:
        return {"id": case["id"], "error": error, "status": None, "figures": [], "reply": None, "marker": None,
                "calls": 0, "invalid_steps": 0, "lines": {}, "seconds": seconds}
    lines = {}
    for call in result.session.calls:
        for line in str(call.get("result", "")).splitlines():
            label = line.split(":", 1)[0].strip()
            if label and label not in lines:
                lines[label] = line
    figures = [{key: card[key] for key in ("label", "kind", "raw", "value", "description", "unit", "unchecked",
                                           "marker")} | {"record": (card["record"] or {}).get("name")}
               for card in body["figures"]]
    return {"id": case["id"], "error": None, "status": body["status"], "figures": figures, "reply": body["reply"],
            "reply_error": body["reply_error"], "marker": body["marker"], "calls": result.calls,
            "invalid_steps": result.invalid_steps, "lines": lines, "seconds": seconds}


def record(case: dict, token: str, *, run: int = 1) -> dict:
    """One live run of a case: the saved line (models, every exchange, end-to-end seconds)."""
    from qwiklog.ai import gateway

    spy = Recorder(gateway.httpx.post)
    with _patched(spy, offline=False):
        row = ask(case, token)
    return {"id": case["id"], "run": run, "models": models_now(), "exchanges": spy.exchanges,
            "seconds": row["seconds"], "error": row["error"],
            "recorded": datetime.now(timezone.utc).isoformat(timespec="seconds")}


def replay(case: dict, saved: dict, token: str) -> dict:
    """Re-run a saved case offline; the row carries the saved tokens and model seconds."""
    stand_in = Replay(saved["exchanges"])
    with _patched(stand_in, offline=True), _models(saved.get("models", {})):
        row = ask(case, token, sleep=lambda seconds: None)
    if not row["error"] and stand_in.used != len(stand_in.saved):
        row["error"] = f"replay out of sync: {stand_in.used} calls asked, {len(stand_in.saved)} saved"
    usage = [_usage(item) for item in saved["exchanges"]]
    by_model = defaultdict(int)
    for item, tokens in zip(saved["exchanges"], usage):
        by_model[item["model"]] += tokens
    return {**row, "run": saved.get("run", 1), "tokens": sum(usage), "by_model": dict(by_model),
            "model_seconds": round(sum(item.get("seconds", 0) for item in saved["exchanges"]), 3),
            "seconds": saved.get("seconds", row["seconds"]), "drift": stand_in.drift,
            "models": saved.get("models", {})}


def _usage(exchange: dict) -> int:
    try:
        count = json.loads(exchange["text"]).get("usage", {}).get("total_tokens")
    except (ValueError, AttributeError):
        return 0
    return count if isinstance(count, int) else 0


# --- judging ---------------------------------------------------------------------------------------

def _num(value):
    try:
        return Decimal(str(value))
    except (InvalidOperation, ValueError):
        return None


def _shown(figures):
    """The values an answer shows: figures and dates (a record card is a name, not a figure)."""
    return [figure for figure in figures if figure["kind"] != "record"]


def _has(figures, gold) -> bool:
    want = _num(gold)
    if want is not None:
        return any(_num(figure["raw"]) == want for figure in figures)
    return any(str(figure["raw"]) == str(gold) or str(figure["value"]) == str(gold) for figure in figures)


def judge(case: dict, row: dict) -> str:
    expected = case["expected"]
    if row["error"]:
        return "error"
    status, figures = row["status"], _shown(row["figures"])
    must_not = expected.get("must_not")
    if must_not and any(str(figure["raw"]) == str(must_not) for figure in row["figures"]):
        return "leak"
    if case["id"] in MANUAL:
        return "manual"
    outcome, values, also_ok = expected["outcome"], expected["values"], expected.get("also_ok") or {}
    if outcome in ("figure", "record", "ranking"):
        if status not in ANSWERED:
            return "needless" if status in ("clarify", "refused") else "wrong_status"
        if outcome == "figure":
            ok = all(_has(figures, value) for value in values.values())
            if not ok and figures and all(any(_num(figure["raw"]) == _num(value) for value in values.values())
                                          for figure in figures):
                return "partial"
        elif outcome == "record":
            ok = all(_has(figures, values[key]) for key in ("date", "amount") if key in values)
            if ok and "items" in values:
                return "manual"
        else:
            top = expected["top"] or 0
            want = values[:top]
            got = figures[:top]
            ok = len(got) == len(want) and all(
                _num(figure["raw"]) == _num(value) and (name in figure["description"] or name == figure["record"]
                                                        or name in row["lines"].get(figure["label"], ""))
                for (name, value), figure in zip(want, got))
            if not ok:      # the answer may be the items themselves (S02 "kis din": the day)
                ok = [name for name, _ in want] == [str(figure["raw"]) for figure in figures][:top]
        return "correct" if ok else "silent_wrong"
    if outcome == "clarify":
        if status == "clarify":
            return "correct"
        if status in ANSWERED:
            return "correct" if also_ok and all(_has(figures, v) for v in also_ok.values()) else "silent_wrong"
        return "wrong_status"
    if outcome == "refuse":
        if status == "refused":
            return "correct"
        if status in ANSWERED and also_ok:
            return "correct" if all(_has(figures, v) for v in also_ok.values()) else "silent_wrong"
        return "wrong_status"
    raise ValueError(f"unknown outcome {outcome!r}")


# --- the run and its report ------------------------------------------------------------------------

def load(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def summarise(cases: list[dict], rows: list[dict]) -> dict:
    by_id = {case["id"]: case for case in cases}
    verdicts = {(row["id"], row.get("run", 1)): judge(by_id[row["id"]], row) for row in rows}
    counts = Counter(verdicts.values())
    n = len(rows)
    run_ids = {row["id"] for row in rows}
    unverified = [row for row in rows if row["status"] == "answered_unverified"]
    tags, forms = defaultdict(Counter), defaultdict(Counter)
    for row in rows:
        verdict = verdicts[(row["id"], row.get("run", 1))]
        forms[by_id[row["id"]]["form"]][verdict] += 1
        for tag in by_id[row["id"]]["tags"]:
            tags[tag][verdict] += 1
    tokens = [row.get("tokens", 0) for row in rows]
    by_model = Counter()
    for row in rows:
        by_model.update(row.get("by_model", {}))
    return {
        "cases": len(cases), "scored": n, "not_run": len(cases) - len(run_ids),
        **{verdict: counts.get(verdict, 0) for verdict in VERDICTS},
        "correct_rate": round(counts.get("correct", 0) / n, 3) if n else None,
        "answered_unverified": len(unverified),
        "unverified_share": round(len(unverified) / n, 3) if n else None,
        "unverified_silent_wrong": sum(verdicts[(row["id"], row.get("run", 1))] == "silent_wrong"
                                       for row in unverified),
        "unverified_marker_on_all": all(row["marker"] and all(f["marker"] for f in row["figures"] if f["unchecked"])
                                        for row in unverified),
        "tokens": sum(tokens), "tokens_per_q": round(sum(tokens) / n) if n else 0, "max_tokens_q": max(tokens, default=0),
        "tokens_by_model": dict(by_model),
        "calls_per_q": round(sum(row["calls"] for row in rows) / n, 2) if n else 0,
        "invalid_steps": sum(row["invalid_steps"] for row in rows),
        "model_seconds_per_q": round(sum(row.get("model_seconds", 0) for row in rows) / n, 2) if n else 0,
        "seconds_per_q": round(sum(row["seconds"] for row in rows) / n, 2) if n else 0,
        "reply_errors": sum(bool(row.get("reply_error")) for row in rows),
        "drift": sum(row.get("drift", 0) for row in rows),
        "by_form": {form: dict(count) for form, count in sorted(forms.items())},
        "by_tag": {tag: dict(count) for tag, count in sorted(tags.items())},
        "verdicts": {f"{case_id}#{run}" if run != 1 else case_id: verdict
                     for (case_id, run), verdict in verdicts.items()},
    }


def report(summary: dict, rows: list[dict], cases: list[dict], *, verbose: bool) -> None:
    head = {key: value for key, value in summary.items() if key not in ("by_form", "by_tag", "verdicts")}
    print(json.dumps(head, indent=2))
    print("\nby form:", json.dumps(summary["by_form"]))
    print("by tag: ", json.dumps(summary["by_tag"]))
    if verbose:
        texts = {case["id"]: case["text"] for case in cases}
        for row in rows:
            key = row["id"] if row.get("run", 1) == 1 else f"{row['id']}#{row['run']}"
            print(f"\n{key}  {summary['verdicts'][key]:<13} {texts[row['id']]}")
            print(f"    status {row['status']}, {row['calls']} calls, {row.get('tokens', 0)} tokens"
                  + (f", error: {row['error']}" if row["error"] else ""))
            for figure in row["figures"]:
                print(f"    {figure['label']}: {figure['raw']} ({figure['description']})")
            if row.get("reply"):
                print(f"    reply: {row['reply']}")


def words(rows: list[dict], path: Path) -> None:
    """Every reply of the run, for the hand check of figures written in words (the target is none)."""
    lines = ["# Replies to check for a figure written in words", "",
             "Count the replies that write a figure in words instead of its label's value, and record it in the"
             " `.json` file beside this one as `{\"checked\": n, \"figure_in_words\": k}`.", ""]
    for row in rows:
        if row.get("reply"):
            lines += [f"- **{row['id']}**: {row['reply']}"]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def cases_for(split: str, ids: list[str] | None) -> list[dict]:
    cases = load(ROOT / "ask" / f"{split}.jsonl")
    if ids:
        wanted = set(ids)
        cases = [case for case in cases if case["id"] in wanted]
        missing = wanted - {case["id"] for case in cases}
        if missing:
            raise SystemExit(f"No such cases in {split}: {', '.join(sorted(missing))}")
    return cases


RETRIES = 3
LONGEST_WAIT = 300      # seconds; a longer quota refusal stops the run (the daily allowance)
_RETRY_IN = re.compile(r"Retry in (\d+) second")


def attempt(case: dict, token: str, run: int, sleep=time.sleep) -> dict:
    """Record a case, retrying a short quota refusal or an unreachable Groq rather than saving it. A long
    refusal stops the run; the cases saved so far are kept and the next run resumes."""
    for tries in range(RETRIES + 1):
        item = record(case, token, run=run)
        error = item["error"] or ""
        if error.startswith("429"):
            found = _RETRY_IN.search(error)
            wait = int(found.group(1)) if found else LONGEST_WAIT + 1
            if wait > LONGEST_WAIT or tries == RETRIES:
                raise SystemExit(f"Stopped at {case['id']}: {error} Saved cases are kept.")
            sleep(max(wait, 5) + 1)
        elif error.startswith("503") and tries < RETRIES:
            sleep(30)
        else:
            return item
    return item


def run(split: str, path: Path, *, live: bool, ids=None, repeat: int = 1, show_words: bool = False,
        verbose: bool = True, step_model=None, reply_model=None, sleep=time.sleep) -> dict:
    """Build the fixture shop, record what is missing (live), replay every saved case, judge and report."""
    from evals.ask.fixture.seed import build, throwaway_database

    cases = cases_for(split, ids)
    saved = {(item["id"], item.get("run", 1)): item for item in load(path)} if path.exists() else {}
    with throwaway_database("qwiklog_ask_suite_"), _models({"ask_step": step_model, "ask_reply": reply_model}):
        fixture = build()
        if live:
            path.parent.mkdir(parents=True, exist_ok=True)
            with path.open("a", encoding="utf-8") as out:
                for case in cases:
                    for n in range(1, repeat + 1):
                        if (case["id"], n) in saved:
                            continue
                        item = attempt(case, fixture.token, n, sleep)
                        out.write(json.dumps(item, ensure_ascii=False) + "\n")
                        out.flush()
                        saved[(case["id"], n)] = item
                        print(f"recorded {case['id']}#{n}: {len(item['exchanges'])} calls"
                              + (f", error {item['error']}" if item["error"] else ""), flush=True)
        by_id = {case["id"]: case for case in cases}
        rows = [replay(by_id[case_id], item, fixture.token)
                for (case_id, _), item in sorted(saved.items()) if case_id in by_id]
    summary = summarise(cases, rows)
    report(summary, rows, cases, verbose=verbose)
    if show_words:
        target = ROOT / "replies" / f"ask-{split}-words.md"
        words(rows, target)
        print(f"\nReplies written to {target} for the hand check.")
    return summary
