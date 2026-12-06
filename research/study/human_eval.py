"""Human evaluation of Ask reply wording (course D6): two people rate the same sample; agreement is Cohen's kappa.

    .venv/bin/python -m research.study.human_eval sheet      # writes research/results/submission/human_eval_sheet.csv
    .venv/bin/python -m research.study.human_eval score      # reads the filled sheet, prints kappa per criterion

Each rater fills their own columns, without seeing the other's, for every reply:
  correct      1 if the reply states the asked figure/record correctly for the question (compare with the gold), else 0
  grounded     1 if every figure and name in the reply comes from the tool results shown, else 0 (hallucination check)
  language     1 if the reply is in the language and script of the question, else 0
  clear        1 if a shopkeeper would understand it without help, else 0
No score in the paper uses these ratings until both raters have filled the sheet.
"""

from __future__ import annotations

import csv
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "research" / "results" / "submission"
SOURCES = [ROOT / "evals" / "replies" / "study" / "ask-oss20-dev.jsonl",
           ROOT / "evals" / "replies" / "study" / "ask-oss20-hostile.jsonl"]
CRITERIA = ("correct", "grounded", "language", "clear")


def reply_text(item: dict) -> str:
    for exchange in reversed(item.get("exchanges", [])):
        if exchange.get("role") == "ask_reply" and exchange.get("text"):
            return exchange["text"]
    return item.get("error") or ""


def sheet():
    questions = {}
    for split in ("dev", "hostile"):
        for line in (ROOT / "evals" / "ask" / f"{split}.jsonl").read_text(encoding="utf-8").splitlines():
            case = json.loads(line)
            questions[case["id"]] = case
    OUT.mkdir(parents=True, exist_ok=True)
    path = OUT / "human_eval_sheet.csv"
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(["id", "question", "gold", "reply (labels are filled by code)"]
                        + [f"rater{r}_{c}" for r in (1, 2) for c in CRITERIA])
        for source in SOURCES:
            if not source.exists():
                continue
            for line in source.read_text(encoding="utf-8").splitlines():
                item = json.loads(line)
                case = questions.get(item["id"], {})
                writer.writerow([item["id"], case.get("text", ""), json.dumps(case.get("expected", {}),
                                 ensure_ascii=False)[:300], reply_text(item)] + [""] * 8)
    print("wrote", path)


def kappa(a: list[int], b: list[int]) -> float:
    n = len(a)
    if n == 0:
        return float("nan")
    observed = sum(x == y for x, y in zip(a, b)) / n
    pa, pb = sum(a) / n, sum(b) / n
    expected = pa * pb + (1 - pa) * (1 - pb)
    return 1.0 if expected == 1 else (observed - expected) / (1 - expected)


def score():
    rows = list(csv.DictReader((OUT / "human_eval_sheet.csv").open(encoding="utf-8")))
    for c in CRITERIA:
        pairs = [(int(r[f"rater1_{c}"]), int(r[f"rater2_{c}"])) for r in rows
                 if r[f"rater1_{c}"].strip() and r[f"rater2_{c}"].strip()]
        if not pairs:
            print(f"{c}: not rated yet")
            continue
        a, b = zip(*pairs)
        print(f"{c}: n={len(pairs)}, rater1 {sum(a)}/{len(a)}, rater2 {sum(b)}/{len(b)}, "
              f"agreement {sum(x == y for x, y in pairs) / len(pairs):.2f}, Cohen's kappa {kappa(list(a), list(b)):.2f}")


if __name__ == "__main__":
    {"sheet": sheet, "score": score}[sys.argv[1] if len(sys.argv) > 1 else "sheet"]()
