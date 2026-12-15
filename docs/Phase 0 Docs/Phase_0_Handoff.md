> **Stale, marked 2 December 2026.** Written 1 December 2026; newer changes have since made it out of date. It describes `main` at `835cdb4`, before the entry graph and the draft card were merged on 2 December 2026. Its description of the entry pipeline, its list of gaps and its next steps have changed. For the current state, see [the build plan, section 1](../../QWIKLOG_BUILD_PLAN.md) and [ADR 004](../decisions/004-entry-graph.md).

# Phase 0 handoff

**For:** the project lead orchestrator agent.
**Date:** 1 December 2026.
**Product code described:** `main` at `835cdb4`. Documentation updates after it change no product code.

Start here. This page says where things stand, what needs a decision and what comes next. The detail is in the other documents in this folder.

## 1. Where things stand

- **Phase 0 is complete.** All ten tasks are merged and every exit check was run.
- **One change was merged after it closed** (pull request 15): amounts of money said in words are no longer filled in.
- **Phase 1 has not started.** Its entry condition, Phase 0 merged, is met.
- **Checks at `835cdb4`:** 387 backend, 3 web and 18 browser tests, lint, types, build and the research pilot. CI is green on `main`.
- **No person has reviewed any of it.** Pull requests were merged after CI passed.

Enterlogue is a digital khata for Pakistani kiryana shops: a Next.js dashboard, a FastAPI service and PostgreSQL. A shopkeeper types a sentence, a model reads it, the owner approves a card, and PostgreSQL computes every amount.

## 2. What to read

| Order | Document | Read it for |
| --- | --- | --- |
| 1 | This page | State, decisions needed, next steps |
| 2 | [Phase_0_Completion_Report.md](Phase_0_Completion_Report.md) | The full account. Section 3 (binding rules), 8 (the system), 10 (fallbacks), 12 (evaluation), 17 (what later phases inherit) |
| 3 | [Phase_0_Pipeline_Issues.md](Phase_0_Pipeline_Issues.md) | The defect found after close: what was tried, what was rejected and why |
| 4 | [phase-0-decisions.md](phase-0-decisions.md) | 53 choices made without the owner, each with how to reverse it. Start with "Check these first" |
| When needed | [phase-0.md](phase-0.md) | The task plan, exit checks and dated log |
| When needed | [001-groq-free-tier-measurements.md](001-groq-free-tier-measurements.md) | Model, account limits, token costs |

Outside this folder:

- `QWIKLOG_BUILD_PLAN.md` is the agenda for the whole project. Where it and these documents differ, check the code, then correct whichever is wrong.
- [Number-words experiment](../research/number-words-experiment.md): the measurements behind pull request 15.
- [Entry-pipeline report](../research/entry-pipeline-report.md): research for Phase 3. Its two-reading design was proposed **before** the experiment showed that a second reading often repeats the same wrong number. Read the two together.

## 3. Rules you must not break

The full list is in the [report](Phase_0_Completion_Report.md), section 3.

- Zero spend: Groq free tier through the local gateway, GitHub free plan only.
- The model interprets words, code validates, PostgreSQL computes, a human approves every posting.
- **No code interprets the user's language** (new on 1 December). Model steps read, match and understand numbers. Code checks shape, quotes, IDs and digits, looks up and computes.
- No fallbacks by default. Report each one and record it in plan section 3.
- Never edit an applied migration.
- Commit, push or merge only when the owner asks. One author per commit, never a `Co-authored-by` line.
- Never print or commit `.env` or the key. Never read or update `docs/course/`, `docs/assessment/` or `refinement/delivery.md`.
- Agree a task list with the owner before coding a phase. A task is done only when its exit check has passed.
- The owner wants plain language with shop examples.

## 4. What happened after close, in brief

The report had listed a small gap: an unlisted number word could go unnoticed. Testing showed something worse. "Ek doodh becha pachpan mein" (55) put **50** on the card with no warning, because the model misreads most Urdu number words above 20.

Now an amount quoted without digits is left blank, a second model call that only reads numbers suggests it, and the owner taps to use it. The reader got 106 of 108 phrases right. Whole sentences were right 9 of 9, but all had one shape and the fixes were made while looking at them. **Do not quote this as accuracy.**

This was **Phase 3 work built early**, at the owner's request, before Phase 1, task 2.3 and ADR 004. Details: [pipeline issues](Phase_0_Pipeline_Issues.md).

## 5. Needs the owner's decision

| Question | Recommendation |
| --- | --- |
| What comes next? | **Phase 1** (ledger). Wrong postings cannot be corrected until it adds reversals |
| Is a cash sale priced in words acceptable with its cash left blank? (decision 48) | Revisit with split tenders in Phase 1 |
| Are the lowered test floors accepted? (decision 49) | Accept: only the filled cash was lost in one case |
| How much quota may testing use? (decision 51) | Agree a limit at the start of each session |
| Who owns streams A, B and C? | Assign before Phase 1 and R0 run side by side |
| Review the other decisions | Begin with "Check these first" |

## 6. Next: Phase 1

Before any code:

1. Read plan section 8 and all of `refinement/bookkeeping.md`.
2. Write ADR 002, which section 8 requires.
3. Agree a task list with the owner.

What Phase 0 and pull request 15 mean for it:

- The ledger schema is **migration 009** (006 is the audit store; on 1 December 2026, 007 and 008 were later given to the entry graph).
- Split tenders replace the single `paid_paisa`. Revisit together: `paid_source`, **`spoken_paid`**, the digital-payment rule, the entry prompt's payment lines, the credit and cash checks in `capture/words.py`, `ledger/review.py`, the web types, the draft card and the related eval cases.
- Any new money field that can be said in words must go through the number reader (`capture/numbers.py`).
- A new event kind needs its own balance validator, a review of reporting views and reader grants and, if it moves money out, the posting-lock and cash-availability triggers.
- Any new route that calls a model needs the gateway, the audit store and an owner-only permission.
- A changed prompt, schema or model is re-evaluated before merge. The research pilot output must stay unchanged.

Phase R0 (research check) can run alongside; it needs only the frozen code in `qwiklog/research/`.

## 7. Known gaps

| Gap | Effect in the shop | Belongs to |
| --- | --- | --- |
| Quantities said in words are not checked | "Pachees kilo" could be filled wrong | Phase 3 |
| Only one sentence shape tested live with spoken prices | Two items or a payment may behave differently | Test next |
| "5 sau" is left blank with no suggestion | Owner types it | Phase 3 |
| A price the model drops completely | The marked list price appears | Phase 3 |
| Names match only as saved | "Dudh" does not find Milk | Task 2.3, Phase 3 |
| Word lists in code remain, and pull request 15 relies on two of them (decision 52) | Against the new language rule | Phase 3 |
| Evaluation data is 52 sentences by one author | No accuracy figure exists | Track E |
| Groq's terms of use are unread | No real shop data yet | Owner |
| The model is a preview model | It may be withdrawn at short notice | ADR 001 |

**For Phase 3 later:** ADR 004 is unwritten. Treat the number reader as one measured input to it, not as a settled design. Collect real shopkeeper sentences now; every choice there depends on them.

## 8. Running and verifying

```bash
make -C ops local-db     # private PostgreSQL
make -C ops test         # backend, no model calls
make -C ops lint
make -C ops e2e          # browser, recorded replies
make -C ops stop-local-db
.venv/bin/python -m research.pilot
.venv/bin/python -m evals.run --suite entry    # replay saved replies, no model call
```

No test calls Groq. Anything with `--live`, and the `research/number_*` scripts, **spends quota**: ask first. On 1 December about 170,000 of the model's 200,000 daily tokens were used; the limit rolls over 24 hours.

## 9. Not verified

- Nothing was reviewed by a person.
- No real shopkeeper has used it, and no real shop data has been sent.
- Voice has not been tested live.
- Two PDFs (`QWIKLOG_BUILD_PLAN.pdf`, `docs/guides/groq-workflows.pdf`) are out of date.
- `docs/implementation/PLAN.md` and `LOG.md` predate Phase 0 and were not updated.
