"""The number reader's suite (Phase 3 plan, 3A step A3): the 108 phrases of research/number_reader_eval.py, with
their amounts in paisa, read by the product's `capture.numbers.values`.

The phrases are read ten to a call in file order, then the cases marked `single` one to a call (most entries send
one phrase), so a run is 11 batches and 10 singles. `--variant full` sends both number lists whatever the script
(the instructions before 3.1 step 2, the baseline); `script` (the default) sends the lists for the scripts in the
phrases. Re-scoring a saved reply file calls no model. Recording (`--live`) makes `research` calls through the
gateway on the role's model (`QWIKLOG_GROQ_MODEL_RESEARCH`), about 12,000 tokens a run on Qwen.

    python -m evals.run --suite numbers --replies evals/replies/numbers-dev-script.jsonl        # re-score
    python -m evals.run --suite numbers --live --variant full --replies .local/numbers-full.jsonl
"""

from __future__ import annotations

from collections import Counter
from contextlib import contextmanager
from decimal import Decimal
import json
from pathlib import Path
import time

BATCH = 10


def batches(cases: list[dict]) -> list[tuple[str, list[str]]]:
    """(key, phrases) for each call of a run: the batches, then each single phrase once."""
    phrases = [case["phrase"] for case in cases]
    calls = [(f"batch {start}", phrases[start:start + BATCH]) for start in range(0, len(phrases), BATCH)]
    singles = dict.fromkeys(case["phrase"] for case in cases if case.get("single"))
    return calls + [(f"single {phrase}", [phrase]) for phrase in singles]


@contextmanager
def _variant(name: str):
    from qwiklog.capture import numbers

    if name not in ("full", "script"):
        raise ValueError(f"unknown variant {name!r}")
    original = numbers.instructions
    if name == "full":
        numbers.instructions = lambda phrases: numbers.PROMPT
    try:
        yield
    finally:
        numbers.instructions = original


def record(cases: list[dict], path: Path, variant: str) -> None:
    import os

    from qwiklog.ai import gateway
    from qwiklog.capture import numbers
    from qwiklog.errors import Problem

    os.environ["QWIKLOG_BUDGET"] = "research"
    done = {item["key"] for item in map(json.loads, path.open(encoding="utf-8"))} if path.exists() else set()
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as out, _variant(variant):
        for key, phrases in batches(cases):
            if key in done:
                continue
            while True:
                try:
                    with gateway.trace(), gateway.record() as exchange:
                        read = numbers.values(phrases, role="research")
                    break
                except Problem as problem:
                    wait = getattr(problem, "retry_after", None)
                    if problem.status != 429 or not wait or wait > 300:
                        raise SystemExit(f"Stopped at {key}: {problem.message} Saved calls are kept.") from None
                    time.sleep(max(wait, 60) + 1)
            item = {"key": key, "variant": variant, "phrases": phrases, "values": read,
                    **{field: exchange.get(field) for field in ("model", "prompt_hash", "tokens", "latency_ms",
                                                                "cached_tokens", "reasoning_tokens")}}
            out.write(json.dumps(item, ensure_ascii=False) + "\n")
            out.flush()
            print(key, item["tokens"], "tokens", flush=True)


def _paisa(value: str | None) -> int | None:
    return None if value is None else int(Decimal(value) * 100)


def report(cases: list[dict], items: list[dict], *, verbose: bool) -> dict:
    """Right per group in the batches, right alone in the singles, tokens and cache. A phrase is right when
    the reading in paisa equals the case's (null: no number)."""
    batched = {phrase: value for item in items if item["key"].startswith("batch")
               for phrase, value in zip(item["phrases"], item["values"])}
    single = {item["phrases"][0]: item["values"][0] for item in items if item["key"].startswith("single")}
    groups, right, wrong = Counter(), Counter(), []
    for case in cases:
        if case["phrase"] not in batched:
            continue
        groups[case["group"]] += 1
        got = _paisa(batched[case["phrase"]])
        if got == case["paisa"]:
            right[case["group"]] += 1
        else:
            wrong.append(f"{case['id']} {case['phrase']}: said {case['paisa']}, read {got}")
    gold = {case["phrase"]: case["paisa"] for case in cases}
    calls = [item for item in items if item.get("tokens")]
    summary = {
        "suite": "numbers", "phrases": len(cases), "scored": sum(groups.values()),
        "right": sum(right.values()), "by_group": {group: f"{right[group]} of {count}" for group, count in groups.items()},
        "singles_right": f"{sum(_paisa(value) == gold[phrase] for phrase, value in single.items())} of {len(single)}",
        "calls": len(items), "tokens": sum(item["tokens"] for item in calls),
        "cached_tokens": sum(item.get("cached_tokens") or 0 for item in items),
        "calls_with_cache": sum(bool(item.get("cached_tokens")) for item in items),
        "models": sorted({item["model"] for item in items if item.get("model")}),
        "variants": sorted({item["variant"] for item in items}),
    }
    print(json.dumps(summary, indent=2, ensure_ascii=False))
    if verbose:
        for note in wrong:
            print("   ", note)
        for phrase, value in single.items():
            if _paisa(value) != gold[phrase]:
                print(f"    alone: {phrase}: said {gold[phrase]}, read {_paisa(value)}")
    return summary
