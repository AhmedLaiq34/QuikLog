# Phase 1 handoff

**For:** the project lead orchestrator agent.
**Date:** 3 December 2026.
**Product code described:** `main` at `811d2b5`. Documentation updates after it change no product behaviour.

Start here. This page says where things stand, what needs a decision and what comes next. The detail is in the other documents in this folder.

## 1. Where things stand

- **Phase 1 is built and merged** (pull requests 21 and 22). Every acceptance item of build plan section 8 passes.
- **The shared local database is at migration 006.** 007, 008 and 009 are not applied, and the code on `main` needs them.
- **Checks at `811d2b5`:** 950 backend, 12 web and 42 browser tests, lint, types, build, dependency scans and the research pilot. CI passed, **after** the merge.
- **No person has reviewed any of it.**
- The new kinds of entry are entered through forms. A typed sentence still makes only sales and purchases.

Phase 1 added opening balances, bank and wallet payments, expenses, sales and supplier returns, stock counts, corrections by reversal, and reports. None of it calls a model.

## 2. What to read

| Order | Document | Read it for |
| --- | --- | --- |
| 1 | This page | State, decisions needed, next steps |
| 2 | [Phase_1_Completion_Report.md](Phase_1_Completion_Report.md) | The full account. Section 3 (binding rules), 8 (the system), 10 (fallbacks), 17 (what later phases inherit) |
| 3 | [Phase_1_Issues.md](Phase_1_Issues.md) | What is open and what each means in the shop |
| 4 | [phase-1-decisions.md](phase-1-decisions.md) | Choices made without the owner. Start with "Check these first" |
| When needed | [002-ledger.md](002-ledger.md) | The accounting: what each kind posts |
| When needed | [phase-1-ledger.md](phase-1-ledger.md), [phase-1.md](phase-1.md), [phase-1-p8-findings.md](phase-1-p8-findings.md) | The plan, the dated log, the verifier's report |

Outside this folder: `QWIKLOG_BUILD_PLAN.md` is the agenda; `refinement/bookkeeping.md` is the accounting specification; [Phase 0 handoff](../Phase%200%20Docs/Phase_0_Handoff.md) is marked stale.

## 3. Rules you must not break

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

## 4. First thing to do

Upgrade the shared database, with the owner's go-ahead:

1. Copy the data. `pg_dump` is not installed here; install it, or accept a table export. An export from 2 December is in `.local/backups/qwiklog-before-009-20261202-2228/`.
2. `make -C ops local-db`, then `make -C ops init-db`, from the main checkout.
3. Check each shop's cash against its old opening amount, then start the API and web.

009 drops `shops.opening_cash_paisa`. Going back means restoring a copy.

## 5. Needs the owner's decision

| Question | Recommendation |
| --- | --- |
| Apply migrations 007 to 009 now? | Yes, after a copy. The database held 7 shops and no entries |
| Zero credit on a supplier return | Warn and require a reason |
| The expense form starting on Rent | Start empty |
| Reports by reference date | Leave until a shopkeeper asks |
| Review of Phase 1 | Try the sugar example from `refinement/bookkeeping.md` in the browser, then read "Check these first" |
| Delete the merged branches on GitHub | Yes, once you are satisfied; nothing depends on them |
| What comes next | Build plan section 6. Phase 3's core is already built, ADR 004 part 2 and the cost work are open, and Phase 2 now has what it needs from the ledger |

## 6. Next work: what Phase 1 means for it

- **Teaching sentences the new kinds** (Phase 3): aim a reading step at `POST /api/entries` and its strict bodies. Bank and wallet by sentence removes the all-cash default and touches `paid_source`, `spoken_paid`, the digital-payment rule and `capture/words.py`.
- **Accounts and catalogue** (Phase 2): put the role in an API response; owner expense categories need migration and check changes.
- **Ask** (Phase 4): use `ledger/reports.py` figures so Ask and Reports agree.
- **Release** (Phase 6): measure the guards on a long history; make backup and restore real.
- Any new route that calls a model needs the gateway, the audit store and an owner-only capability.

## 7. Known gaps

| Gap | Effect in the shop | Belongs to |
| --- | --- | --- |
| New kinds by form only | An expense cannot be typed as a sentence | Phase 3 |
| No exchange | Two entries for a swap | Later |
| Old entries are hard to reverse if the product kept moving | Several reversals, newest first | Revisit with real use |
| Viewers see forms they cannot use | A 403 message | Phase 2 |
| No backdating | A late bill is dated today | By design |
| Never used by a shopkeeper | Wording and flow untested | Before release |

## 8. Running and verifying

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

## 9. Not verified

- Nothing was reviewed by a person.
- Migration 009 has run on test databases only, never on the shared one.
- The changed digital-payment message was not tried against the live model.
- The entry graph suite was not re-scored (its saved replies do not exist).
- Performance on a long history was not measured.
- Voice was not touched.
- Why GitHub queued the CI runs late is unknown.
