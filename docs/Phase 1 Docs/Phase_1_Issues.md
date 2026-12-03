# Phase 1 issues

Every defect and open issue found while building Phase 1, and what happened to it. Written 3 December 2026 against `main` at `811d2b5`. Next steps: [Phase_1_Handoff.md](Phase_1_Handoff.md).

## Summary

- **No wrong books were found** by the specification fixtures, the invariant test or the verifier.
- **One error was fixed** before the merge (a 500 on a colliding confirmation key).
- **Fixed after the merge, 3 December:** a zero supplier credit now warns and needs a reason; the expense form no longer preselects Rent.
- **Open:** the reversal date rule, duplicate opening debts, and smaller items.

## Open, needing a decision

### 1. A reversal does not change an earlier day's report (verifier F4)

- **Shop example:** yesterday's 600 sale reversed today: yesterday still shows +600, today −600. A customer statement up to yesterday still shows it owed.
- **State:** as designed, and said on the correction card, in the README and in ADR 002. `reference_date` is stored and shown on the receipt but no report uses it.
- **Option:** a view of reports by reference date.

### 2. A second opening debt for the same customer or supplier is accepted (code review)

The specification allows several opening documents per party, so a debt typed twice is not caught. Option: warn when one already stands.

## Open, smaller

| # | Issue | From | Note |
| --- | --- | --- | --- |
| 3 | A receipt's `payments` shows amounts as positive whether money came in or went out | Code review | The journal beside it has signs |
| 4 | The database does not check the rounded share of a partial return, nor recompute the carrying value of a supplier return or shortage | Verifier F3 | Only a writer bypassing Python could use it. Python was right in 40 randomised trials |
| 5 | Three key length limits: 128 over HTTP, 200 in `confirm()`, 180 with a replacement | Verifier F2 | The 180 rule is unreachable over HTTP |
| 6 | The API does not tell the page the shop role | W2, W3 | Viewers see forms and get 403 |
| 7 | A stock count receipt shows the absolute difference only | W3 | Shortage or surplus is visible in the journal |
| 8 | Two unresolved approvals from different cards overwrite each other's saved copy | W3 | The existing one-at-a-time assumption |
| 9 | A replacement opened from the old draft drops fields the form does not show | W3 | |
| 10 | A correction's unused replacement draft can never be posted or removed | P7 | Needs discarding drafts (build plan 2.5) |
| 11 | Correction radio buttons are unstyled | Browser pass | Cosmetic |
| 12 | A failing invariant test also reports `ObjectInUse` from teardown | Verifier F7 | Test noise only |
| 13 | The browser test mock still answers 409 for "exceeds the cash available", where the API now answers 422 | P2 | The mock should follow |
| 14 | Running-balance guards and reports are not measured on a long history | Plan risk | Release work |

## Fixed or closed

| Issue | From | What happened |
| --- | --- | --- |
| A supplier return line with a credit of 0 booked the goods as a loss without a word | Verifier F5 | Owner's decision, 3 December: the card warns and approval needs a reason. Test failed first |
| The expense form started on Rent, so an untouched list recorded rent | Found while writing the report | Starts with no category; nothing is sent until one is chosen. Test failed first |
| A key ending in `:replacement` made a later correction answer 500 | Verifier F1 | Refused with 422; test failed first. The books were never at risk |
| Silent defaults not in the register | Verifier F6 | Added to build plan section 3 and ADR 002 |
| Three database rules untested (tender twice, negative receipt allocation, return against a reversed sale) | P1 break tests | Tests added |
| The milk return fixture was not tested | Lead | Added and passes |
| "GitHub started no CI run" | Lead's own record | Wrong: runs were late and passed. Corrected in the log and build plan |

## Process issues

| What | Effect | For next time |
| --- | --- | --- |
| Merged before CI appeared | The merge rested on local checks | Wait for the run, or ask the owner before merging without it |
| One push without a clear instruction | Disclosed to the owner | Push only when told |
| An agent printed a Groq key in its tool output | In a local transcript only; the owner chose not to act | Tell agents not to read `.env` |
| An agent started PostgreSQL from a worktree and created an empty cluster | Deleted; no data lost | `make -C ops local-db` from the main checkout only |
| Agents hit a rate limit mid-wave | Resumed | |
