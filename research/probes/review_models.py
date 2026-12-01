"""Replay the entry graph's saved review inputs (15 smoke sentences) on other models, and score them.
Research only (2 December 2026); see docs/research/entry-cost-options.md.

    PYTHONPATH=services/api:. QWIKLOG_BUDGET=research .venv/bin/python -m research.probes.review_models \
        openai/gpt-oss-120b [--enum]          # call the model, save the replies
    PYTHONPATH=services/api:. .venv/bin/python -m research.probes.review_models --score [--enum]

--enum limits each record field to the labels offered for that entry, plus "ask" and "none".
"""
import collections
import copy
import json
import os
import sys
import time
import uuid

from evals import run
from qwiklog.ai import gateway
from qwiklog.capture import review
from qwiklog.errors import Problem

RESULTS = run.ROOT.parent / "research" / "results"
INPUTS = json.loads((RESULTS / "review-inputs-smoke-2026-12-02.json").read_text(encoding="utf-8"))


def schema(sent, enum):
    out = copy.deepcopy(review._SCHEMA)
    if enum:
        data = json.loads(sent)["records_data"]
        out["properties"]["party"] = {"type": "string", "enum": data["party"] + ["ask", "none"]}
        labels = sorted({label for line in data["lines"] for label in line["labels"]})
        out["$defs"]["_Line"]["properties"]["product"] = {"type": "string", "enum": labels + ["ask", "none"]}
    return {"type": "json_schema", "json_schema": {"name": "review", "strict": True, "schema": out}}


def call(models, path, enum):
    done = {(r["model"], r["id"]) for r in map(json.loads, path.open())} if path.exists() else set()
    for model in models:
        os.environ["QWIKLOG_GROQ_MODEL"] = model
        for cid, saved in sorted(INPUTS.items()):
            if (model, cid) in done:
                continue
            lines = len(json.loads(saved["sent"])["draft"]["lines"])
            rec = {"model": model, "id": cid}
            for _ in range(4):
                try:
                    with gateway.trace(str(uuid.uuid4())):
                        started = time.monotonic()
                        reply, meta = gateway.completion("review", review.PROMPT, saved["sent"],
                                                         schema(saved["sent"], enum),
                                                         gateway.output_cap("review", "", model, lines))
                    rec.update(reply=reply, usage=meta["usage"], ms=round((time.monotonic() - started) * 1000))
                    break
                except Problem as problem:
                    if problem.status != 429:
                        raise
                    time.sleep(62)
            with path.open("a", encoding="utf-8") as out:
                out.write(json.dumps(rec, ensure_ascii=False) + "\n")
            print(model, cid, rec.get("usage", {}).get("total_tokens"), flush=True)


def score(path):
    cases = {c["id"]: c for c in run.load(run.ROOT / "graph" / "smoke.jsonl")}
    items = {i["id"]: i for name in ("graph-smoke-run1", "graph-smoke-run2")
             for i in run.load(run.ROOT / "replies" / f"{name}.jsonl")}
    by_model = collections.defaultdict(dict)
    for rec in map(json.loads, path.open()):
        by_model[rec["model"]][rec["id"]] = rec
    for model, recs in by_model.items():
        tot, notes = collections.Counter(), []
        for cid, rec in sorted(recs.items()):
            case, item, reply = cases[cid], copy.deepcopy(items[cid]), rec["reply"]
            for step in item["steps"]:
                if step["node"] == "review":
                    step["raw_output"] = json.dumps(reply)
            result = run.graph_case(case, item)
            tot["right"] += len(result["review_right"])
            tot["wrong"] += len(result["review_wrong"])
            notes += [f"{cid} wrong {n}" for n in result["review_wrong"]]
            names, want = json.loads(INPUTS[cid]["sent"])["records_data"]["names"], case["expected"]
            checks = [(reply["party"], want["party"])] + [
                (line["product"], want["lines"][line["n"] - 1]["product"])
                for line in reply["lines"] if line["n"] <= len(want["lines"])]
            for label, expected in checks:
                tot["labels"] += 1
                tot["label_ok"] += (label == "ask") if expected == "ask" else names.get(label, [None])[0] == expected
            tot["kind_ok"] += reply["kind"] == want["kind"]
            usage = rec["usage"]
            tot["prompt"] += usage["prompt_tokens"]
            tot["completion"] += usage["completion_tokens"]
            tot["cached"] += (usage.get("prompt_tokens_details") or {}).get("cached_tokens") or 0
            tot["n"] += 1
        n = tot["n"]
        print(f"{model}: review fixed {tot['right']}, wrong {tot['wrong']}; records {tot['label_ok']}/{tot['labels']};"
              f" kind {tot['kind_ok']}/{n}; per call {tot['prompt'] / n:.0f} in ({tot['cached'] / n:.0f} cached),"
              f" {tot['completion'] / n:.0f} out")
        for note in notes:
            print("   ", note)


if __name__ == "__main__":
    enum = "--enum" in sys.argv
    path = RESULTS / ("review-models-label-enum-2026-12-02.jsonl" if enum else "review-models-2026-12-02.jsonl")
    if "--score" in sys.argv:
        score(path)
    else:
        call([a for a in sys.argv[1:] if not a.startswith("--")], path, enum)
