# Evaluation sets

Hand-written shop sentences with the draft or answer each should produce (build plan, Track E).

| Path | Holds |
| --- | --- |
| `catalog/dev-1.json` | The fictional catalogue the cases are written against |
| `entry/dev.jsonl` | Entry cases: words, language form, tags, expected draft. Amounts are in PKR |
| `ask/dev.jsonl` | Question cases: words, form, tags, expected status, measure, record and period |
| `replies/` | The model's saved replies, one line per case, with tokens and latency |
| `graph/` | The entry graph's smoke sentences, their expected drafts and their own catalogue |
| `run.py` | The scorer and the live recorder |

```bash
.venv/bin/python -m evals.run --suite entry          # score the saved replies; no model call
.venv/bin/python -m evals.run --suite ask
```

A live run calls Groq and spends quota. Start the database, load `.env`, and give a new reply file so the saved baseline is not overwritten:

```bash
set -a; . ./.env; set +a
.venv/bin/python -m evals.run --suite entry --live --replies .local/entry-check.jsonl
```

It creates a shop named "Evaluation dev-1" in your local database and sends each case through the real API, so every call is in the audit store. The calls count against the research and evaluation allowance (50,000 tokens a day, `QWIKLOG_RESEARCH_DAILY_TOKENS`), which one run of both suites fits inside.

**Replaying entry replies.** The entry suite saves the reading step's reply only. Re-scoring gives older replies the fields the entry graph added (no search words; "words" only for a quote without digits), searches the catalogue by exact name, answers amounts from `replies/number-reader.json`, agrees with the reading on spelled quantities and stands in a review with no objection. It therefore tests the checks in code, not the graph, its lookup, its review or how it reads quantities.

**The graph suite** runs each smoke sentence through the real API, with the real lookup and every model step, and saves the draft and each step (node, raw reply, tokens, latency, status):

```bash
.venv/bin/python -m evals.run --suite graph          # re-score evals/replies/graph-smoke.jsonl
.venv/bin/python -m evals.run --suite graph --live   # run the cases not yet saved; spends quota
```

In `graph/smoke.jsonl`, expected values are in PKR, `null` must be left blank for the owner, and a record `"ask"` must be offered, not chosen. The report gives, for each case, wrong values filled (and those with no warning about that field), wrong records chosen (and those without a warning), offered values right or wrong, blanks, the values the draft or offer corrected or broke compared with the reading, the review's own differences that were right or wrong, calls, tokens and latency. An entry makes two or three calls, so a run waits on quota refusals, and needs `QWIKLOG_RESEARCH_DAILY_TOKENS` raised (up to about 60,000 for the 15 cases, an estimate, not yet measured). Fifteen sentences find broken behaviour; they do not measure accuracy.

**What the scores mean.** *Exact* is a draft or interpretation with every field right. *Wrong values* counts fields filled with something incorrect, which is the main harm. *Without a warning* counts those on drafts that carry no warning beyond the standard "check the interpretation" line.

**Limits.** This is a development set: one author wrote it, no second speaker has checked the wording or the expected results, and prompts have been tuned against it. Do not report its scores as accuracy. Validation and test splits are still to be written and reviewed by the team.
