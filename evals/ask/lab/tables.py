"""Markdown tables for the report from saved runs. No model calls."""
import json, glob, collections
from pathlib import Path
import score
R = Path(__file__).resolve().parent / "runs"
Q = score.QUESTIONS

def x2():
    files = [f for f in sorted(R.glob("x2_*.jsonl")) if "guardbug" not in f.name]
    out = ["| Run (form, model) | Questions | Correct | Partial | Silent wrong | Needless | Error | Tokens a question | Calls a question | Invalid steps |",
           "| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |"]
    per = collections.defaultdict(dict)
    for f in files:
        rows = [json.loads(x) for x in f.read_text("utf-8").splitlines() if x.strip()]
        rows = [r for r in rows if "too many retries" not in (r["error"] or "")]
        v = collections.Counter(score.judge(r) for r in rows)
        n = len(rows)
        tok = round(sum(r["prompt_tokens"] + r["completion_tokens"] for r in rows) / max(n, 1))
        out.append(f"| {f.stem[3:]} | {n} | {v["correct"]} | {v["partial"]} | {v["silent_wrong"]} | {v['needless']} | {v['error']} | {tok:,} | "
                   f"{sum(r['calls'] for r in rows)/max(n,1):.1f} | {sum(r['invalid_steps'] for r in rows)} |")
        for r in rows:
            per[r["id"]][f.stem[3:]] = score.judge(r)
    runs = [f.stem[3:] for f in files]
    out += ["", "| Question | " + " | ".join(runs) + " |", "| --- |" + " --- |" * len(runs)]
    for i in sorted(per):
        out.append(f"| {i} {Q[i]['text']} | " + " | ".join(per[i].get(r, "") for r in runs) + " |")
    return "\n".join(out)

def steps():
    c = collections.Counter()
    for l in open(R / "exchanges.jsonl", encoding="utf-8"):
        r = json.loads(l)
        if not r["tag"].startswith("X2"):
            continue
        m = r["request"]["model"].split("/")[-1]
        form = "A" if "tools" in r["request"] else "B"
        mode = "" if form == "A" else (" (JSON mode)" if r["request"].get("response_format", {}).get("type") == "json_object" else " (strict)")
        e = r["error"] or ""
        if "404" in e or "rate limit" in e.lower():
            continue
        c[(f"{form}{mode}", m, "refused" if e else "ok")] += 1
    keys = sorted({(f, m) for f, m, _ in c})
    out = ["| Form | Model | Model calls | Refused by Groq | Share refused |", "| --- | --- | ---: | ---: | ---: |"]
    for f, m in keys:
        ok, bad = c[(f, m, "ok")], c[(f, m, "refused")]
        out.append(f"| {f} | {m} | {ok+bad} | {bad} | {bad/(ok+bad):.0%} |")
    return "\n".join(out)

if __name__ == "__main__":
    print(x2()); print(); print(steps())
