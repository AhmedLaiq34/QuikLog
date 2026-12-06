"""Regenerate every results table of the paper from saved replies only (no model call, no key needed).

    .venv/bin/python -m research.study.make_tables              # writes research/results/submission/

Outputs: rq1_entry.md (RQ1, three runs per arm), rq2_ask.md (RQ2, Ask development and hostile questions),
retrieval.md (help retrieval, from the Ask lab report), and results.json with every number the paper uses.
"""

from __future__ import annotations

import json
from pathlib import Path
from statistics import mean, median

from evals import ask_suite
from research.study import entry_study

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "research" / "results" / "submission"
STUDY = ROOT / "evals" / "replies" / "study"
ASK_RUNS = {   # arm -> (split, reply file); the hostile oss20 file recorded earlier the same day is reused
    "gpt-oss-20b": {"dev": STUDY / "ask-oss20-dev.jsonl",
                    "hostile": ROOT / "evals" / "replies" / "ask-hostile-oss20.jsonl"},
    "gpt-oss-120b": {"dev": STUDY / "ask-oss120-dev.jsonl", "hostile": STUDY / "ask-oss120-hostile.jsonl"},
}

# Help retrieval (Ask lab, docs/research/ask-pipeline-report.md, X1: 25 passages, 85 queries). Copied from the
# report's table; the lab's own scripts are kept in .local/ask-lab and are not part of this package.
RETRIEVAL = [
    ("BM25 on the raw words", 0.44, 0.12, 0.88, 0.36, 0.48, 0.46),
    ("BM25 + example phrasings", 0.88, 0.12, 0.92, 0.51, 0.64, 0.61),
    ("multilingual-e5-small", 0.24, 0.72, 0.96, 0.56, 0.64, 0.63),
    ("e5-small + phrasings", 0.36, 0.76, 1.00, 0.53, 0.71, 0.64),
    ("multilingual MiniLM", 0.12, 0.76, 1.00, 0.47, 0.63, 0.57),
    ("BGE-M3", 0.48, 0.88, 1.00, 0.61, 0.79, 0.72),
    ("BGE-M3 + phrasings (chosen)", 0.88, 0.88, 1.00, 0.77, 0.92, 0.85),
]


def ask_tables():
    lines = ["# RQ2 results: Ask agent (fixture shop, one run per model)", "",
             "| Model | Split | Questions run | Correct | Silent wrong | Partial | Needless | Wrong status | Error "
             "| Leak | Manual | Tokens / question | Calls / question | Invalid steps | Seconds / question (p50 / p95) |",
             "| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |"]
    data = {}
    for model, splits in ASK_RUNS.items():
        for split, path in splits.items():
            if not path.exists() or not path.read_text(encoding="utf-8").strip():
                lines.append(f"| {model} | {split} | not run | | | | | | | | | | | | |")
                continue
            items = ask_suite.load(path)
            ids = sorted({item["id"] for item in items})
            s = ask_suite.run(split, path, live=False, ids=ids, verbose=False)
            secs = sorted(item["seconds"] for item in items)   # wall time per question, model calls included
            p50 = median(secs)
            p95 = secs[int(0.95 * (len(secs) - 1))]
            data[f"{model}/{split}"] = {**{k: s[k] for k in ("scored", "correct", "silent_wrong", "partial", "needless",
                                                              "wrong_status", "error", "leak", "manual",
                                                              "tokens_per_q", "calls_per_q", "invalid_steps")},
                                        "p50_s": p50, "p95_s": p95, "verdicts": s["verdicts"]}
            lines.append(f"| {model} | {split} | {s['scored']} | {s['correct']} | {s['silent_wrong']} | {s['partial']} "
                         f"| {s['needless']} | {s['wrong_status']} | {s['error']} | {s['leak']} | {s['manual']} "
                         f"| {s['tokens_per_q']:,} | {s['calls_per_q']} | {s['invalid_steps']} | {p50:.1f} / {p95:.1f} |")
    lines += ["", "## Verdict per question", ""]
    for key, value in data.items():
        lines.append(f"- {key}: " + ", ".join(f"{q} {v}" for q, v in sorted(value["verdicts"].items())))
    return "\n".join(lines) + "\n", data


def retrieval_table():
    lines = ["# Help retrieval (25 passages, 85 queries; Ask lab, 3 December 2026)", "",
             "| Arm | Roman Urdu R@3 | Urdu script R@3 | English R@3 | All R@1 | All R@3 | MRR |",
             "| --- | --- | --- | --- | --- | --- | --- |"]
    lines += [f"| {name} | " + " | ".join(f"{v:.2f}" for v in values) + " |" for name, *values in RETRIEVAL]
    return "\n".join(lines) + "\n"


def by_tag():
    """Exact drafts by case tag and form, pooled over every run of each arm: {arm: {tag: [exact, attempted]}}."""
    from collections import defaultdict

    from evals.run import load as load_cases

    cases = load_cases(entry_study.EVALS / "entry" / "dev.jsonl")
    out = {}
    for arm, paths in entry_study.ARMS.items():
        counts = defaultdict(lambda: [0, 0])
        for path in paths:
            if not path.exists() or not path.stat().st_size:
                continue
            results, _ = entry_study.run_metrics(cases, load_cases(path))
            for case in cases:
                if case["id"] not in results:
                    continue
                for tag in [*case["tags"], "form:" + case["form"]]:
                    counts[tag][0] += results[case["id"]]["exact"]
                    counts[tag][1] += 1
        out[arm] = dict(counts)
    return out


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    entry_study.main(["--out", str(OUT)])
    runs = json.loads((OUT / "rq1_entry_runs.json").read_text(encoding="utf-8"))
    ask_md, ask_data = ask_tables()
    (OUT / "rq2_ask.md").write_text(ask_md, encoding="utf-8")
    (OUT / "retrieval.md").write_text(retrieval_table(), encoding="utf-8")
    summary = {"rq1": {arm: {"runs": len(r), **{k: mean(x[k] for x in r) for k in (
        "exact", "field_acc", "schema_valid", "tokens_per_case", "p50_ms", "p95_ms") if r},
        "attempted": [x["attempted"] for x in r], "unwarned_wrong": sum(x["unwarned_wrong"] for x in r)}
        for arm, r in runs.items()}, "rq2": ask_data}
    summary["rq1_by_tag"] = by_tag()
    summary["retrieval"] = RETRIEVAL
    (OUT / "results.json").write_text(json.dumps(summary, indent=1, default=str), encoding="utf-8")
    print(ask_md)
    print(retrieval_table())


if __name__ == "__main__":
    main()
