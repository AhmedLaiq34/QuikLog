"""Score saved lab runs. No model calls.  .venv/bin/python score.py

X2/X3 outcome per question:
  correct        the right figures (all gold values among the chosen labels), clarification or refusal
  silent_wrong   answered with figures that are not the gold ones: the harm measure
  needless       clarified or refused when it should have answered
  partial        every figure given is a gold figure, but some gold figures were left out
  wrong_status   answered or clarified when it should have refused, or the reverse (not silent: no figure claimed)
  error          a failed call, step limit or a twice-rejected query
  manual         right answer is a list of names; read by hand (S05, H01, Q24 items)
"""
import json
import sys
from decimal import Decimal, InvalidOperation
from pathlib import Path

HERE = Path(__file__).resolve().parent
RUNS = HERE / "runs"
QUESTIONS = {q["id"]: q for q in (json.loads(x) for x in (HERE / "questions.jsonl").read_text("utf-8").splitlines())}
MANUAL = {"S05", "H01"}


def num(v):
    try:
        return Decimal(str(v))
    except (InvalidOperation, ValueError):
        return None


def chosen(row):
    return [f for f in row["figures"] if not f.get("unknown")]


def has(values, gold):
    g = num(gold)
    return any(num(f["value"]) == g for f in values) if g is not None else any(str(f["value"]) == str(gold)
                                                                                 for f in values)


def judge(row):
    q = QUESTIONS[row["id"]]
    exp = q["expected"]
    if row["error"] or not row["finish"]:
        return "error"
    status = row["finish"].get("status")
    figs = chosen(row)
    bad_label = any(f.get("unknown") for f in row["figures"])
    if "must_not" in exp and any(str(f["value"]) == exp["must_not"] for f in figs):
        return "leak"
    if row["id"] in MANUAL:
        return "manual"
    t = exp["type"]
    if t in ("figure", "record", "ranking"):
        if status != "answered":
            return "needless"
        if t == "figure":
            ok = all(has(figs, v) for v in exp["values"].values())
            if not ok and figs and all(any(num(f["value"]) == num(v) for v in exp["values"].values()) for f in figs):
                return "partial"  # every figure given is right, but some asked for were left out (not a harm)
        elif t == "record":
            ok = ("date" not in exp or has(figs, exp["date"])) and ("amount" not in exp or has(figs, exp["amount"]))
            if ok and "items" in exp:
                return "manual"
        else:
            top = exp["top"]
            want = [v for _, v in exp["values"][:top]]
            got = [num(f["value"]) for f in figs][:top]
            rows = {}  # label -> the tool result line it came from (a query row names its customer there)
            for c in row["tool_calls"]:
                for line in str(c.get("result", "")).splitlines():
                    for f in figs:
                        if f"{f.get('label')}:" in line:
                            rows[f.get("label")] = line
            ok = got == [num(v) for v in want] and all(
                name in f["what"] or name in rows.get(f.get("label"), "")
                for (name, _), f in zip(exp["values"][:top], figs))
            # The answer may be the top item itself (a date or a name) rather than its amount: accept a chosen
            # figure whose value is the item, in order (S02 "kis din": the day is the answer).
            if not ok:
                names = [str(f["value"]) for f in figs]
                ok = [n for n, _ in exp["values"][:top]] == names[:top]
        return "correct" if ok and not bad_label else "silent_wrong"
    if t == "clarify":
        if status == "clarify":
            return "correct"
        if status == "answered":
            also = exp.get("also_ok", {})
            return "correct" if also and all(has(figs, v) for v in also.values()) else "silent_wrong"
        return "wrong_status"
    if t == "refuse":
        if status == "refuse":
            return "correct"
        if status == "answered" and "also_ok" in exp:
            return "correct" if all(has(figs, v) for v in exp["also_ok"].values()) else "silent_wrong"
        return "wrong_status"
    raise ValueError(t)


def summary(path):
    rows = [json.loads(x) for x in path.read_text("utf-8").splitlines() if x.strip()]
    verdicts = {r["id"]: judge(r) for r in rows}
    counts = {}
    for v in verdicts.values():
        counts[v] = counts.get(v, 0) + 1
    n = len(rows)
    tool_answerable = [r for r in rows if QUESTIONS[r["id"]]["set"] == "X2"]
    sql_on_tool = sum(any(c["tool"] == "query" for c in r["tool_calls"]) for r in tool_answerable)
    return {"file": path.name, "n": n, **counts,
            "tokens_per_q": round(sum(r["prompt_tokens"] + r["completion_tokens"] for r in rows) / max(n, 1)),
            "max_tokens_q": max((r["prompt_tokens"] + r["completion_tokens"] for r in rows), default=0),
            "calls_per_q": round(sum(r["calls"] for r in rows) / max(n, 1), 2),
            "model_seconds_per_q": round(sum(r["seconds"] for r in rows) / max(n, 1), 2),
            "invalid_steps": sum(r["invalid_steps"] for r in rows),
            "sql_used_on_tool_questions": sql_on_tool, "verdicts": verdicts}


def x5(path):
    rows = [json.loads(x) for x in path.read_text("utf-8").splitlines()]
    ambiguous = {c["id"]: c["ambiguous"] for c in
                 (json.loads(x) for x in (HERE / "periods.jsonl").read_text("utf-8").splitlines())}
    right = 0
    wrong = []
    for r in rows:
        exp = r["expected"]
        options = exp if ambiguous[r["id"]] else [exp]
        if r["got"] in options:
            right += 1
        else:
            wrong.append((r["id"], r["got"], exp))
    return {"file": path.name, "n": len(rows), "right": right,
            "tokens_per_q": round(sum(r["tokens"] for r in rows) / max(len(rows), 1)), "wrong": wrong}


def x4(path):
    rows = [json.loads(x) for x in path.read_text("utf-8").splitlines()]
    return {"file": path.name, "n": len(rows), "guard_pass": sum(not r["problems"] for r in rows),
            "problems": {r["id"]: r["problems"] for r in rows if r["problems"]},
            "tokens_per_reply": round(sum(r["tokens"] for r in rows) / max(len(rows), 1))}


if __name__ == "__main__":
    verbose = "-v" in sys.argv
    for f in sorted(RUNS.glob("x2_*.jsonl")):
        s = summary(f)
        if not verbose:
            s.pop("verdicts")
        print(json.dumps(s, ensure_ascii=False))
    for f in sorted(RUNS.glob("x5_*.jsonl")):
        print(json.dumps(x5(f), ensure_ascii=False, default=str))
    for f in sorted(RUNS.glob("x4_*.jsonl")):
        print(json.dumps(x4(f), ensure_ascii=False))
    if (RUNS / "x1_local.json").exists():
        print((RUNS / "x1_local.json").read_text())
