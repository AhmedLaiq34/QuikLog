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

**The graph suite** runs each case through the real API, with the real lookup and every model step, and saves the draft, each step (node, raw reply, tokens, latency, status) and each model call the gateway made (role, model, HTTP status, tokens, latency; no words). The default split is the 30 entry development cases (`entry/dev.jsonl`, G1.5), each in a shop holding its own catalogue; `--split smoke` is the 15 smoke sentences in `graph/catalog.json`:

```bash
.venv/bin/python -m evals.run --suite graph                  # re-score evals/replies/graph-dev.jsonl
.venv/bin/python -m evals.run --suite graph --live           # run the cases not yet saved; spends quota
.venv/bin/python -m evals.run --suite graph --split smoke    # re-score replies/g1-json-graph.jsonl
.venv/bin/python -m evals.run --suite graph --live --ids entry-dev-001,entry-dev-002 --replies .local/try.jsonl
```

Besides the per-field notes below, the report counts cases `exact` (nothing wrong, nothing left blank that should be filled), `kind_right` and `records_right` (the merge rules of G1 and 3A), `not_run`, every call's tokens (a refused reply and its re-ask included, so `tokens_per_entry` is what an entry really cost), `refused` (Groq refused the reply with a 400, such as `json_validate_failed`) and `rejected` (the reply was not JSON or failed the caller's check; on Qwen both are re-asked once).

In `graph/smoke.jsonl`, expected values are in PKR, `null` must be left blank for the owner, and a record `"ask"` must be offered, not chosen. The report gives, for each case, wrong values filled (and those with no warning about that field), wrong records chosen (and those without a warning), offered values right or wrong, blanks, the values the draft or offer corrected or broke compared with the reading, the review's own differences that were right or wrong, calls, tokens and latency. An entry makes two or three calls, so a run waits on quota refusals, and needs `QWIKLOG_RESEARCH_DAILY_TOKENS` raised: the merged code (JSON-object mode on Qwen) used 3,678 tokens an entry on the 12 smoke sentences saved on 5 December, so about 55,000 for the 15 and about 110,000 for the 30 development cases, nearly all on Qwen. Fifteen sentences find broken behaviour; they do not measure accuracy.

**What the scores mean.** *Exact* is a draft or interpretation with every field right. *Wrong values* counts fields filled with something incorrect, which is the main harm. *Without a warning* counts those on drafts that carry no warning beyond the standard "check the interpretation" line.

**Limits.** This is a development set: one author wrote it, no second speaker has checked the wording or the expected results, and prompts have been tuned against it. Do not report its scores as accuracy. Validation and test splits are still to be written and reviewed by the team.
