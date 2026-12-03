# Phase 1 handoff

**For:** the project lead orchestrator agent.
**Date:** 3 December 2026.
**Product code described:** `main` at `12a858a`.

Start here. This page says where things stand, what the owner now wants next and what that does to the larger plan. The detail is in the other documents in this folder.

## 1. Where things stand

- **Phase 1 is built and merged** (pull requests 21 and 22). Every acceptance item of build plan section 8 passes.
- **Pull request 23 is merged** (3 December): these documents, a required reason for a zero supplier credit, and an expense form with no preselected category ([report](Phase_1_Completion_Report.md), section 7a). `main` is at `12a858a`.
- **CI passed on `12a858a`**, on the pull request and on `main`. Both runs finished **after** the merge, which was made seconds after the pull request opened.
- **The shared local database is at migration 009**, upgraded after a data export. The demo shop's cash is unchanged.
- **Checks run locally:** 951 backend, 12 web and 43 browser tests, lint, types, build and the research pilot.
- **No person has reviewed any of it.**
- The new kinds of entry are entered through forms. A typed sentence still makes only sales and purchases.

Phase 1 added opening balances, bank and wallet payments, expenses, sales and supplier returns, stock counts, corrections by reversal, and reports. None of it calls a model.

## 2. The owner's new direction: asking the khata

On 3 December the owner described what they want from the question side of the product:

- The shopkeeper asks about the ledger **by voice or text, mostly in Roman Urdu**.
- An **agent with read-only database tools** works out what is asked and gets the figures (the owner also mentions text-to-SQL).
- A **knowledge base in a vector store** explains, from the user's side, how things are calculated and how the application works, without anything confidential about how it is built.
- Retrieval, rank fusion, orchestration (LangGraph, LangChain or other) and production practice to be chosen with the course lectures.

**Status: an idea, not a design. Nothing is built, decided or changed in the plan.** A separate design session will brainstorm it with the owner. It is not your task.

| Document | What it is |
| --- | --- |
| `PHASE_PROMPTS/ASK_AGENT_BRAINSTORM_PROMPT.md` | The prompt the owner gives that session, with the vision in their own words. Git-ignored: it exists only on the owner's machine |
| [Ask_Brainstorm_Handoff.md](Ask_Brainstorm_Handoff.md) | The facts for that session: how Ask works today, what data exists, limits, rules touched |

### What it changes in the larger project

| Area | The plan today | With this direction |
| --- | --- | --- |
| Phase 4 (Ask and reports) | Grow today's Ask: more metrics, typed plan, SQL built by code | A larger pipeline: agent, tools, knowledge base, retrieval. Explaining the application is new scope. The dashboard reports are largely built already by Phase 1 |
| Order | Phase 4 after Phases 1 and 2.3, and 3A's design for questions | The owner is looking at it now. 2.3 is only partly built (the lookup) |
| Voice (Phase 5) | After Phase 3B; voice questions come last | Voice is part of asking. At least FFmpeg and a first test of real clips would move earlier |
| A recorded decision | "The model does not call tools" (1 December) | Would be reversed, at least for questions |
| Privacy | Shop sentences and names may go to Groq in development | Tool results would also send balances and amounts: needs the owner's yes |
| Budget | 100,000 tokens a shop a day, mostly entries. A question costs about 311 | Several calls a question compete with entries |
| Infrastructure | PostgreSQL with `pg_trgm` | Embeddings and a vector store, none installed; pgvector is not available. Affects the Phase 6 image and backups |
| Model gateway | One instruction, one message, a JSON reply | An agent may need tool calls and message history, with new roles and limits |
| Database | Reader role sees three report views, no journal | New read access for the tools: migration 010 or later |
| Evaluation (Track E) | 22 question cases; target 60, 40, 40 | Also how-it-works questions, retrieval gold and faithfulness |
| Research (R0 to R3) | Retrieval for text-to-SQL; R1 after Phase 4 | The product's design of retrieval and SQL may feed or delay it. Research code stays frozen |

### Does the build plan need changing?

**Not yet.** Change it after the owner approves a design. These are the changes to expect, for you to check against that design:

| Plan section | Likely change |
| --- | --- |
| 2, end state | Questions by voice or Roman Urdu, including how things are worked out |
| 3, constraints and fallback register | What may be sent to Groq; the read-only boundary for an agent; any new fallback |
| 4, streams | Stream B owns both 3A and Ask: split or sequence them |
| 6, phase map | Where Ask and the voice work for it go |
| 9, 2.3 | Whether the alias table must come before Ask |
| 11, Phase 4 | Entry conditions; tasks 3 and 4; new tasks for the knowledge base, retrieval and tools; acceptance |
| 12, Phase 5 | What moves earlier |
| 13, Phase 6 | The embedding model and vector store in packaging and backups |
| 14, research | Effect on the R0 decision and on R1's timing |
| 15, Track E | New question sets |
| 16, layout | Where the pipeline and knowledge base live |
| 17, decisions | The tools decision, and text-to-SQL if chosen |

One stale line to fix whenever you next edit the plan: section 1, "What works on `main` now", still says 510 backend tests.

### What this means for work you start now

- **Migration numbers:** Ask, Phase 2 and any other work all want 010. Give them out one at a time.
- **The 3A cost package is still worth doing:** a question pipeline will need the quota it frees.
- **Do not build Phase 4's current tasks 1 to 5** until the design is settled. They may be replaced or reshaped into tools.
- **ADR 004 part 2** is still unwritten. Both 3A and Phase 4 expect it; agree which session writes what.
- **A cheap early fact:** a few real Roman Urdu voice questions through transcription would show which script comes back. It spends quota and sends audio to Groq, so it needs the owner's go-ahead.

## 3. What to read

| Order | Document | Read it for |
| --- | --- | --- |
| 1 | This page | State, the new direction, next steps |
| 2 | [Phase_1_Completion_Report.md](Phase_1_Completion_Report.md) | The full account. Section 3 (binding rules), 8 (the system), 10 (fallbacks), 17 (what later phases inherit) |
| 3 | [Phase_1_Issues.md](Phase_1_Issues.md) | What is open and what each means in the shop |
| 4 | [phase-1-decisions.md](phase-1-decisions.md) | Choices made without the owner. Start with "Check these first" |
| 5 | [Ask_Brainstorm_Handoff.md](Ask_Brainstorm_Handoff.md) | How Ask works today and what the new direction touches |
| When needed | [002-ledger.md](002-ledger.md) | The accounting: what each kind posts |
| When needed | [phase-1-ledger.md](phase-1-ledger.md) | The plan as approved (historical) |
| When needed | [phase-1.md](phase-1.md) | The dated log |
| When needed | [phase-1-p8-findings.md](phase-1-p8-findings.md) | The verifier's report |

Outside this folder: `QWIKLOG_BUILD_PLAN.md` is the agenda; `refinement/bookkeeping.md` is the accounting specification; [Phase 0 handoff](../Phase%200%20Docs/Phase_0_Handoff.md) is marked stale.

## 4. Rules you must not break

- Zero spend: Groq free tier through the local gateway, GitHub free plan only.
- The model interprets words, Python validates, PostgreSQL computes, a human approves every posting.
- No code interprets the user's language.
- No fallbacks by default. Report each one and record it in build plan section 3.
- Never edit an applied or merged migration. The next is 010.
- Posted entries are never edited. Corrections are reversals.
- Commit, push or merge only when the owner asks. One author per commit, never a `Co-authored-by` line.
- Never print or commit `.env` or a key. Never read or update `docs/course/`, `docs/assessment/` or `refinement/delivery.md`.
- Agree a task list with the owner before coding a phase. A task is done only when its exit check has passed.
- The owner wants plain language with shop examples.

## 5. If you upgrade another database

Copy the data first (`pg_dump` is not installed on the development machine), then run `migrate` as in [db/README.md](../../db/README.md). 009 drops `shops.opening_cash_paisa`; going back means restoring a copy. The export taken before the shared upgrade is in `.local/backups/qwiklog-before-009-20261203-180111/`.

## 6. Needs the owner's decision

| Question | Recommendation |
| --- | --- |
| Reports by reference date | Leave until a shopkeeper asks |
| Review of Phase 1 | Try the sugar example from `refinement/bookkeeping.md` in the browser, then read "Check these first" |
| Delete the merged branches on GitHub | Yes, once you are satisfied; nothing depends on them |
| What comes next | The design session for Ask (section 2) can run beside the 3A cost package, which collides with nothing it will decide yet. ADR 004 part 2 and Phase 2 stay open |
| When the design is ready | Whether Ask moves ahead of 2.3 and 3B; whether ledger figures may go to Groq; whether the tools decision is reversed |

## 7. Next work: what Phase 1 means for it

- **Teaching sentences the new kinds** (Phase 3): aim a reading step at `POST /api/entries` and its strict bodies. Bank and wallet by sentence removes the all-cash default and touches `paid_source`, `spoken_paid`, the digital-payment rule and `capture/words.py`.
- **Accounts and catalogue** (Phase 2): put the role in an API response; owner expense categories need migration and check changes.
- **Ask** (Phase 4): use `ledger/reports.py` figures so Ask and Reports agree, whatever the design.
- **Release** (Phase 6): measure the guards on a long history; make backup and restore real.
- Any new route that calls a model needs the gateway, the audit store and an owner-only capability.

## 8. Known gaps

| Gap | Effect in the shop | Belongs to |
| --- | --- | --- |
| Ask answers four things: stock, quantity sold, net sales, customer balance | Profit, expenses and supplier dues are on the Reports screen but cannot be asked | Phase 4 |
| The Ask screen has no voice | Questions are typed | Phases 4 and 5 |
| New kinds by form only | An expense cannot be typed as a sentence | Phase 3 |
| No exchange | Two entries for a swap | Later |
| Old entries are hard to reverse if the product kept moving | Several reversals, newest first | Revisit with real use |
| Viewers see forms they cannot use | A 403 message | Phase 2 |
| No backdating | A late bill is dated today | By design |
| Never used by a shopkeeper | Wording and flow untested | Before release |

## 9. Running and verifying

```bash
make -C ops local-db     # private PostgreSQL, from the main checkout
make -C ops test         # backend, no model calls (about 6 minutes)
make -C ops lint
make -C ops e2e          # browser, recorded replies
make -C ops stop-local-db
.venv/bin/python -m research.pilot
.venv/bin/python -m evals.run --suite entry
scripts/check_commits.sh origin/main
```

No test calls Groq. Anything with `--live` spends quota: ask first.

## 10. Not verified

- Nothing was reviewed by a person.
- The upgraded shared database was checked through the API (ready, summary), not used in the browser.
- The changed digital-payment message was not tried against the live model.
- The entry graph suite was not re-scored (its saved replies do not exist).
- Performance on a long history was not measured.
- Voice was not touched.
- Why GitHub queued the first CI runs late is unknown.
- Nothing about the new direction has been tried: no embedding model, retrieval, tool call or voice question.
