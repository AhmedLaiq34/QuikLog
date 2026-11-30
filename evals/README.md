# Evaluation sets

Hand-written shop sentences with the draft or answer each should produce (build plan, Track E).

| Path | Holds |
| --- | --- |
| `catalog/dev-1.json` | The fictional catalogue the cases are written against |
| `entry/dev.jsonl` | Entry cases: words, language form, tags, expected draft. Amounts are in PKR |
| `ask/dev.jsonl` | Question cases: words, form, tags, expected status, measure, record and period |
| `replies/` | The model's saved replies, one line per case, with tokens and latency |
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

**What the scores mean.** *Exact* is a draft or interpretation with every field right. *Wrong values* counts fields filled with something incorrect, which is the main harm. *Without a warning* counts those on drafts that carry no warning beyond the standard "check the interpretation" line.

**Limits.** This is a development set: one author wrote it, no second speaker has checked the wording or the expected results, and prompts have been tuned against it. Do not report its scores as accuracy. Validation and test splits are still to be written and reviewed by the team.
