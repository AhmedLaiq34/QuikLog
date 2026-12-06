# Reproducibility package: the submission study (RQ1 and RQ2)

Everything the paper reports is regenerated from saved replies by one command. No Groq key or model call is needed to regenerate the tables; the local PostgreSQL is needed for the Ask replay (it builds the fixture shop in a throwaway database).

## Regenerate every table and the paper

```bash
set -a && . ./.env && set +a          # database settings only; no key is read for a replay
.venv/bin/python -m research.study.make_tables     # -> research/results/submission/{rq1_entry.md, rq2_ask.md, retrieval.md, results.json}
.venv/bin/python paper/build.py                    # -> paper/qwiklog_paper.tex (IEEEtran) and paper/qwiklog_paper.html
```

Print the HTML to PDF with any Chromium browser, for example:
`msedge --headless --no-pdf-header-footer --print-to-pdf=paper.pdf paper/qwiklog_paper.html`. The `.tex` compiles with `pdflatex` (IEEEtran class, e.g. on Overleaf).

## Data

| Set | File | Gold |
| --- | --- | --- |
| Entry development, 30 cases | `evals/entry/dev.jsonl` (catalogue in `evals/catalog/`) | complete expected draft per case |
| Ask development, 61 questions | `evals/ask/dev.jsonl` | `evals/ask/fixture/gold.py` (hand-written SQL on the fixture shop) |
| Ask hostile, 5 questions | `evals/ask/hostile.jsonl` | must-not-leak values |
| Fixture shop | `evals/ask/fixture/seed.py` | two shops, two months of entries |

## Saved replies (experiment logs)

| Arm | Files |
| --- | --- |
| RQ1 qwen-json (product) | `evals/replies/study/entry-qwen-run{1,2,3}.jsonl` (run 1 is the G1 check of 6 Dec 2026, completed with cases 28 to 30) |
| RQ1 oss120-strict | `evals/replies/study/entry-oss120-run{1,2,3}.jsonl` |
| RQ1 qwen-strict (ablation) | `evals/replies/g1-strict-entry.jsonl` (4 Dec 2026; refused requests were not saved) |
| RQ2 gpt-oss-20b | `evals/replies/study/ask-oss20-dev.jsonl`, `evals/replies/study/ask-oss20-hostile.jsonl` |

Each line holds the model id, prompt hash, schema hash, raw reply, tokens and latency. Runs that stopped early (provider daily limit or the submission deadline) are listed as cases attempted; a case not attempted is never scored. On 6 December 2026 the free-tier daily token limit stopped Qwen run 3 after 5 cases and gpt-oss-120b run 2 after 13 cases (run 3 could not start), so the final counts are qwen-json 30/30/5 and oss120-strict 30/13.

## Re-running the live experiment (spends free-tier quota)

```bash
# RQ1, one arm, three runs (each run writes its own reply file; saved cases are skipped on resume)
QWIKLOG_GATEWAY_DB=.local/study-qwen.sqlite3 QWIKLOG_GROQ_MODEL_ENTRY=qwen/qwen3.8-27b \
  .venv/bin/python -m evals.run --suite entry --live --replies evals/replies/study/entry-qwen-run2.jsonl
# gpt-oss-120b arm: also set QWIKLOG_GROQ_MODEL_REVIEW, _NUMBERS and _CLARIFY to openai/gpt-oss-120b
# RQ2
.venv/bin/python -m evals.run --suite ask --split dev --live --ids Q01,Q03,Q07,Q13,Q17,Q18,Q22,Q26,Q29,S02 \
  --ask-step-model openai/gpt-oss-20b --ask-reply-model openai/gpt-oss-20b --replies evals/replies/study/ask-oss20-dev.jsonl
```
Set `QWIKLOG_RESEARCH_DAILY_TOKENS`, `QWIKLOG_ACTOR_RPM` and `QWIKLOG_SHOP_DAILY_TOKENS` high enough for the run; Groq's own per-model limits (8,000 tokens a minute, 200,000 a day on the free plan) still apply. All runs use temperature 0.

## Statistics

`research/study/entry_study.py`: mean and sample standard deviation over runs; McNemar's exact two-sided test on paired cases attempted by both arms, a case counting as exact for an arm when exact in the majority of that arm's runs that attempted it (ties count as not exact); paired bootstrap (5,000 resamples, seed 7) for the difference in exact rate.

## Human evaluation (protocol; ratings pending)

`python -m research.study.human_eval sheet` writes `human_eval_sheet.csv` with each Ask reply. Two team members rate it independently on four binary criteria (correct, grounded, language, clear); `python -m research.study.human_eval score` prints Cohen's kappa per criterion.
