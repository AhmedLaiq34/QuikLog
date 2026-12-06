"""RQ1: reading Roman Urdu shop entries into the draft schema, compared across model and output mode.

Regenerates the main results table of the paper from the saved replies only (no model call):

    .venv/bin/python -m research.study.entry_study            # prints the tables
    .venv/bin/python -m research.study.entry_study --out research/results/entry   # also writes them

Arms (each a set of runs over the 30 hand-labelled entry development cases, evals/entry/dev.jsonl):
- qwen-json: qwen/qwen3.8-27b, JSON-object mode with our own schema check and one re-ask (the product);
- oss120-strict: openai/gpt-oss-120b, Groq strict json_schema mode;
- qwen-strict (ablation, one run, recorded 4 December 2026 before the change): Qwen in strict mode.

Scoring is evals.run.score: a reply is replayed through the product's own code checks and compared field by
field with the hand-written gold (kind, party, paid, discount, line count, and each line's product, quantity
and price). "Exact" means every field is right. A refused or schema-invalid reply is a failure, never skipped.
"""

from __future__ import annotations

import argparse
import json
import math
import random
from pathlib import Path
from statistics import mean, median, pstdev

from evals.run import ROOT as EVALS, load, score

REPLIES = EVALS / "replies"
ARMS = {
    "qwen-json": sorted((REPLIES / "study").glob("entry-qwen-run*.jsonl")),
    "oss120-strict": sorted((REPLIES / "study").glob("entry-oss120-run*.jsonl")),
    "qwen-strict (ablation)": [REPLIES / "g1-strict-entry.jsonl"],
}


def run_metrics(cases, replies):
    """Per-case results and the run's summary. Cases with no saved reply are counted as not attempted."""
    results = {r["id"]: r for r in score("entry", cases, replies)}
    attempted = [c["id"] for c in cases if c["id"] in results]
    calls = [item for item in replies if item.get("tokens")]
    latencies = sorted(item["latency_ms"] for item in calls if item.get("latency_ms") is not None)
    fields = sum(results[i]["fields"] for i in attempted)
    return results, {
        "attempted": len(attempted),
        "not_attempted": len(cases) - len(attempted),
        "exact": sum(results[i]["exact"] for i in attempted) / len(attempted) if attempted else float("nan"),
        "schema_valid": sum(results[i]["valid"] for i in attempted) / len(attempted) if attempted else float("nan"),
        "field_acc": sum(results[i]["right"] for i in attempted) / fields if fields else float("nan"),
        "unwarned_wrong": sum(results[i]["unwarned"] for i in attempted),
        "tokens_per_case": mean(item["tokens"] for item in calls) if calls else float("nan"),
        "p50_ms": median(latencies) if latencies else float("nan"),
        "p95_ms": latencies[int(0.95 * (len(latencies) - 1))] if latencies else float("nan"),
        "refused": sum(1 for item in replies if item.get("http") not in (None, 200, 201) or item.get("error")),
    }


def mcnemar_exact(b: int, c: int) -> float:
    """Exact two-sided McNemar test (binomial on the discordant pairs)."""
    n = b + c
    if n == 0:
        return 1.0
    k = min(b, c)
    tail = sum(math.comb(n, i) for i in range(k + 1)) / 2 ** n
    return min(1.0, 2 * tail)


def bootstrap_diff(a: list[float], b: list[float], *, rounds: int = 5000, seed: int = 7) -> tuple[float, float]:
    """95% interval of mean(a) - mean(b) over cases resampled with replacement (paired)."""
    rng = random.Random(seed)
    n = len(a)
    diffs = sorted(mean(a[j] - b[j] for j in (rng.randrange(n) for _ in range(n))) for _ in range(rounds))
    return diffs[int(0.025 * rounds)], diffs[int(0.975 * rounds)]


def fmt(values, pct=True):
    values = [v for v in values if not (isinstance(v, float) and math.isnan(v))]
    if not values:
        return "n/a"
    if len(values) == 1:
        return f"{100 * values[0]:.1f}%" if pct else f"{values[0]:.0f}"
    m, s = mean(values), pstdev(values) if len(values) > 1 else 0.0
    from statistics import stdev
    s = stdev(values)
    return f"{100 * m:.1f} ± {100 * s:.1f}%" if pct else f"{m:.0f} ± {s:.0f}"


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--out", type=Path)
    args = parser.parse_args(argv)
    cases = load(EVALS / "entry" / "dev.jsonl")
    per_arm, summaries = {}, {}
    for arm, paths in ARMS.items():
        runs = [(p, load(p)) for p in paths if p.exists() and p.stat().st_size]
        runs = [(p, r) for p, r in runs if r]
        per_arm[arm] = []
        summaries[arm] = []
        for path, replies in runs:
            results, summary = run_metrics(cases, replies)
            per_arm[arm].append(results)
            summaries[arm].append({"run": path.name, **summary})
    lines = ["# RQ1 results: entry read (30 hand-labelled Roman Urdu/English entries)", "",
             "Mean ± sample standard deviation over runs; one run shows a single value.", "",
             "| Arm | Runs | Cases attempted | Exact (all fields right) | Field accuracy | Schema-valid "
             "| Wrong values shown without a warning | Tokens / case | p50 latency (ms) | p95 latency (ms) |",
             "| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |"]
    for arm, runs in summaries.items():
        if not runs:
            lines.append(f"| {arm} | 0 | not run | | | | | | | |")
            continue
        get = lambda key: [r[key] for r in runs]  # noqa: E731
        lines.append(f"| {arm} | {len(runs)} | {'/'.join(str(a) for a in get('attempted'))} of {len(cases)} "
                     f"| {fmt(get('exact'))} | {fmt(get('field_acc'))} | {fmt(get('schema_valid'))} "
                     f"| {sum(get('unwarned_wrong'))} | {fmt(get('tokens_per_case'), pct=False)} "
                     f"| {fmt(get('p50_ms'), pct=False)} | {fmt(get('p95_ms'), pct=False)} |")
    # Paired comparison on cases attempted at least once by both arms: a case counts as right for an arm if it
    # is exact in the majority of the runs of that arm that attempted it (ties count as not exact).
    lines += ["", "## Paired comparison (majority of attempting runs exact, cases attempted by both arms)", ""]
    names = [a for a in ARMS if per_arm.get(a)]
    for i, first in enumerate(names):
        for second in names[i + 1:]:
            ids = [c["id"] for c in cases
                   if any(c["id"] in r for r in per_arm[first]) and any(c["id"] in r for r in per_arm[second])]
            if not ids:
                continue

            def maj(arm, cid):
                runs = [r[cid]["exact"] for r in per_arm[arm] if cid in r]
                return sum(runs) * 2 > len(runs)

            a = [float(maj(first, cid)) for cid in ids]
            b = [float(maj(second, cid)) for cid in ids]
            only_a = sum(1 for x, y in zip(a, b) if x and not y)
            only_b = sum(1 for x, y in zip(a, b) if y and not x)
            lo, hi = bootstrap_diff(a, b)
            lines.append(f"- {first} vs {second}: n={len(ids)}; exact {int(sum(a))} vs {int(sum(b))}; "
                         f"discordant {only_a}/{only_b}; McNemar exact p={mcnemar_exact(only_a, only_b):.3f}; "
                         f"difference {100 * (mean(a) - mean(b)):+.1f} points (95% bootstrap {100 * lo:+.1f} to "
                         f"{100 * hi:+.1f})")
    # Per-case errors for the error analysis.
    lines += ["", "## Failures by case (every run)", ""]
    for arm, runs in per_arm.items():
        for n, results in enumerate(runs, 1):
            for cid, r in results.items():
                if not r["exact"]:
                    lines.append(f"- {arm} run {n} {cid}: " + "; ".join(r["misses"])[:300])
    text = "\n".join(lines) + "\n"
    print(text)
    if args.out:
        args.out.mkdir(parents=True, exist_ok=True)
        (args.out / "rq1_entry.md").write_text(text, encoding="utf-8")
        (args.out / "rq1_entry_runs.json").write_text(json.dumps(summaries, indent=1, default=str), encoding="utf-8")


if __name__ == "__main__":
    main()
