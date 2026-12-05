"""Run the lab experiments. Results go to runs/; every model exchange to runs/exchanges.jsonl.

  .local/ask-lab/.venv/bin/python run.py x2 --arm B --model qwen [--ids Q01,Q02] [--set X2|X3|all] [--repeat 2]
  .local/ask-lab/.venv/bin/python run.py x4 --source runs/x2_B_qwen.jsonl --model qwen
  .local/ask-lab/.venv/bin/python run.py x5 --model qwen
  .local/ask-lab/.venv/bin/python run.py x1 --model qwen          (pick and rewrite calls)
  .local/ask-lab/.venv/bin/python run.py x1-local                 (local rankers, using saved rewrites)

Live calls need: set -a; . ../../.env; set +a; ASKLAB_MODE=live ASKLAB_LIVE=yes. Without them nothing calls Groq.
Finished cases are skipped on a re-run, so a run stopped by a daily limit continues where it stopped.
"""
import argparse
import json
import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
RUNS = HERE / "runs"


def load(name):
    return [json.loads(x) for x in (HERE / name).read_text(encoding="utf-8").splitlines()]


def done(path, key="id"):
    if not path.exists():
        return set()
    return {json.loads(x)[key] for x in path.read_text(encoding="utf-8").splitlines() if x.strip()}


def append(path, row):
    RUNS.mkdir(exist_ok=True)
    with path.open("a", encoding="utf-8") as f:
        f.write(json.dumps(row, ensure_ascii=False, default=str) + "\n")


def x2(args):
    import agent
    import groq_client
    cases = load("questions.jsonl")
    if args.set != "all":
        cases = [c for c in cases if c["set"] == args.set]
    if args.ids:
        cases = [c for c in cases if c["id"] in args.ids.split(",")]
    suffix = f"_r{args.repeat}" if args.repeat else ""
    path = RUNS / f"x2_{args.arm}_{args.model}{suffix}.jsonl"
    seen = done(path)
    for case in cases:
        if case["id"] in seen:
            continue
        result = agent.run(case, args.arm, args.model)
        result["json_mode"] = "json_object" if groq_client.MODELS.get(args.model) in os.environ.get(
            "ASKLAB_NO_STRICT", "") else ("strict" if args.arm == "B" else "tools")
        append(path, result)
        print(case["id"], (result["finish"] or {}).get("status"), result["error"] or "",
              result["prompt_tokens"] + result["completion_tokens"], "tokens", flush=True)
        if result["error"] and "daily limit" in result["error"]:
            sys.exit("Stopped: daily limit. Re-run later to continue.")


def x4(args):
    import compose
    questions = {q["id"]: q for q in load("questions.jsonl")}
    path = RUNS / f"x4_{args.model}_from_{Path(args.source).stem}.jsonl"
    seen = done(path)
    for line in Path(args.source).read_text(encoding="utf-8").splitlines():
        row = json.loads(line)
        if row["id"] in seen or not row["finish"]:
            continue
        labels = {k: {**v, "value": v["value"]} for k, v in row["labels"].items()}
        try:
            out = compose.compose(questions[row["id"]]["text"], row["finish"], labels, args.model, tag=row["id"])
        except compose.groq_client.InvalidReply as e:
            out = {"raw": None, "problems": ["Groq refused the reply as invalid JSON"], "filled": None, "tokens": 0,
                   "seconds": 0, "detail": str(e)[:300]}
        out.update(id=row["id"], form=questions[row["id"]]["form"], status=row["finish"].get("status"))
        append(path, out)
        print(row["id"], out["problems"] or "ok", "|", out["filled"] or out["raw"], flush=True)


def x5(args):
    import groq_client
    from periods import PERIOD_SCHEMA, PERIOD_SCHEMA_V2, resolve
    v2 = args.schema == "v2"
    path = RUNS / f"x5_{args.model}{'' if args.schema == 'v1' else '_' + args.schema}.jsonl"
    seen = done(path)
    system = ("Read the time period in a Pakistani shopkeeper's question about their books. Today is Thursday "
              "3 December 2026; weeks start on Monday. Return the period as kind and fields; unused fields are null. "
              "kind: now (a balance now), today, yesterday, day_before_yesterday, this_week, last_week, this_month, "
              "last_month, this_year, on_date (date), as_of_date (date: a balance at the end of that day), between "
              "(start, end; end null means today), last_n_days (days, counting today), all_time, future (the "
              "question is about the future), unclear (the period cannot be told; it should be asked).")
    if args.schema == "v3":  # v1's schema, plus a calendar the model copies dates from instead of counting
        from datetime import timedelta
        from periods import TODAY
        days = [TODAY - timedelta(n) for n in range(35)]
        system += (" Calendar (copy dates from it; never count days yourself): " + "; ".join(
            f"{d:%a} {d.isoformat()}" + (" (today)" if d == TODAY else "") for d in days) + ".")
    for case in load("periods.jsonl"):
        if case["id"] in seen or (args.ids and case["id"] not in args.ids.split(",")):
            continue
        try:
            m, u, s = groq_client.chat(args.model, [{"role": "system", "content": system},
                                                    {"role": "user", "content": case["text"]}],
                                       schema=PERIOD_SCHEMA_V2 if v2 else PERIOD_SCHEMA, max_tokens=150, tag=f"X5 {case['id']}")
            period = json.loads(m["content"])
            got = resolve(period)
            got = got if isinstance(got, str) else [x.isoformat() if hasattr(x, "isoformat") else x for x in got]
            error = None
        except Exception as e:  # noqa: BLE001  a bad reply is a scored failure, not a crash
            period, got, u, error = None, None, {}, f"{type(e).__name__}: {e}"
        append(path, {"id": case["id"], "period": period, "got": got, "expected": case["expected"],
                      "tokens": u.get("total_tokens", 0), "error": error})
        print(case["id"], case["text"], "->", got, flush=True)


def x1(args):
    import groq_client
    import retrieval
    path = RUNS / f"x1_{args.model}.jsonl"
    seen = done(path)
    for q in retrieval.QUERIES:
        if q["id"] in seen or (args.ids and q["id"] not in args.ids.split(",")):
            continue
        row = {"id": q["id"], "mode": "json_object" if groq_client.MODELS.get(args.model) in os.environ.get("ASKLAB_NO_STRICT", "") else "strict"}
        try:
            row["pick"], t1 = retrieval.pick(args.model, q["text"])
            row["rewrite"], t2 = retrieval.rewrite(args.model, q["text"])
            row["tokens"] = t1 + t2
        except Exception as e:  # noqa: BLE001
            row["error"] = f"{type(e).__name__}: {e}"
        append(path, row)
        print(q["id"], row.get("pick"), row.get("rewrite"), flush=True)


def x1_local(args):
    import retrieval
    rewrites = {}
    for f in RUNS.glob("x1_*.jsonl"):
        if f.stem == "x1_local":
            continue
        rows = [json.loads(x) for x in f.read_text(encoding="utf-8").splitlines()]
        gold = {q["id"] for q in retrieval.QUERIES if q["gold"]}
        if len({r["id"] for r in rows} & gold) >= 0.9 * len(gold):
            rewrites[f.stem[3:]] = {r["id"]: r["rewrite"] for r in rows if r.get("rewrite")}
    RUNS.mkdir(exist_ok=True)
    arms = retrieval.local_arms(rewrites)
    (RUNS / "x1_local.json").write_text(json.dumps(retrieval.table(arms), indent=1), encoding="utf-8")
    (RUNS / "x1_rankings.json").write_text(json.dumps(arms), encoding="utf-8")
    print("wrote runs/x1_local.json for", len(arms), "arms")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("exp", choices=["x1", "x1-local", "x2", "x4", "x5"])
    p.add_argument("--arm", choices=["A", "B"])
    p.add_argument("--model", choices=["qwen", "oss20", "oss120"])
    p.add_argument("--ids")
    p.add_argument("--set", default="X2", choices=["X2", "X3", "all"])
    p.add_argument("--repeat", type=int)
    p.add_argument("--source")
    p.add_argument("--schema", default="v1", choices=["v1", "v2", "v3"])
    a = p.parse_args()
    {"x1": x1, "x1-local": x1_local, "x2": x2, "x4": x4, "x5": x5}[a.exp](a)
