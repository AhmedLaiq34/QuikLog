# Phase 1 decisions taken without the owner

Choices made while building and closing Phase 1 (2 and 3 December 2026) without a specific answer from the owner. Each can be changed: read the reason, then say what you want. What the owner did decide: D1 to D5 as recommended, to push a branch and continue, to ignore the exposed key, and to push, open the pull request and merge.

## Check these first

These affect money, your data or your repository.

| # | In short | Shop example |
| --- | --- | --- |
| 1 | PR 21 was merged although no CI run had appeared. It passed afterwards | A problem CI would have caught could have reached `main` |
| 2 | (Settled 3 December) A supplier credit of zero now warns and needs a reason | Type the reason, or the right credit |
| 3 | A reversal counts on the day it is posted | Yesterday's profit still shows a sale you corrected today |
| 4 | An entry is not reversed while a later entry moved the same product (D3) | Correcting Monday's milk purchase means reversing the milk sales since |
| 5 | The data copy before the merge is a CSV export, not a `pg_dump` | It holds the figures but cannot be restored with one command |
| 6 | The value of surplus stock is a total for the extra quantity | Two extra packets at 100 each: type 200, not 100 |

## Design decisions D6 to D10

The plan recommended these. The owner approved D1 to D5 by name; these stood.

| # | Decision | Why | To change it |
| --- | --- | --- | --- |
| D6 | No exchange (return and sale in one) | Two entries do the same | A new kind or a joint confirmation, like corrections |
| D7 | A supplier's credit for a line is at most that line's remaining net cost | A larger credit is not a return | `posting/returns.py` and a new migration for the database rule |
| D8 | A second opening stock or tender amount is refused | It would count the same goods or money twice | `posting/opening.py` and a new migration |
| D9 | Surplus value is typed or tapped, never filled | Code must not invent a value | The count card |
| D10 | A database guard stops stock going below zero | Python alone could be bypassed | A new migration |

## All other decisions

| # | Task | Decision | Why | To change it |
| --- | --- | --- | --- | --- |
| 7 | All | One integration branch and one pull request for the phase, merged with a merge commit | The owner asked for local branches first; the pieces depend on each other | Ask for a pull request per task next phase |
| 8 | All | Subagents ran on Sonnet, at most three at once | Cost, and the shared files | Say which model |
| 9 | P1 | Three database helper functions are executable by the writer | Deferred checks run as the writer | |
| 10 | P1 | The database checks return bounds and exact final recovery, not each partial rounded share | The plan's 3.7 | A stricter trigger in a new migration |
| 11 | P1 | "other needs a note" is checked in Python only | The note lives in the draft, not on the event | Store it on the event |
| 12 | P1 | Updated four browser tests to ignore the opening event | A seeded shop now has one | |
| 13 | P2 | A shortfall found at confirm of a sale or purchase is 422, not 409 | The same `prepare` gives the same issue; no test relied on 409 | `_prepared` in `posting/__init__.py` |
| 14 | P2 | The new-kind draft's title is the note or a fixed label | Drafts require text | `ledger/entries.py` |
| 15 | P3, P4 | No payments with money to move is an issue, not cash | No new fallback | |
| 16 | P3 | A zero cost counts as no cost | Free stock is not an opening cost | `posting/opening.py` |
| 17 | P5 | Surplus `value_paisa` and the offered average are totals | The owner values what was found | The count card and `posting/stock_count.py` |
| 18 | P6 | Reports read through the writer role, read-only | The reader has no grant on the journal | Add column grants in a new migration |
| 19 | P7 | A reversal with issues gets no replacement draft | Nothing valid to preview against | |
| 20 | P7 | Gaps in `posting_seq` are accepted | Previews roll back an inserted reversal | Preview without inserting, a larger change |
| 21 | W2 | The page learns a viewer cannot write only from the 403 | No API response carries the role | Add the role to a response |
| 22 | W3 | "Return items" and "Correct this entry" show to everyone | Same reason | Same |
| 23 | P9 | Keys ending in `:replacement` are refused | Fix for a 500 the verifier found | |
| 24 | P9 | Added the build plan's milk return fixture the verifier had missed | It is an acceptance item | |
| 25 | P9 | The reversal date behaviour is stated on the card, README and ADR, not changed | The plan chose it | Decide a "by reference date" view |
| 26 | P9 | Zero supplier credit and duplicate opening debt left accepted, recorded as open. The owner settled zero credit on 3 December | The specification allows several opening documents; refusing zero credit is a rule the owner should set | See [Phase_1_Issues.md](Phase_1_Issues.md) |
| 27 | Merge | CSV export of all public tables to `.local/backups/`, because `pg_dump` is missing | Some copy before the merge | Install the PostgreSQL client tools |
| 28 | Merge | Migration 009 not applied to the shared database at merge time. Applied on 3 December at the owner's instruction | It drops a column; the owner's data | Restore from the export |
| 29 | Close | Removed 10 worktrees and 34 merged local branches; kept remote branches | Local ones are recoverable from the saved list; remote deletion is outward-facing | `.local/backups/deleted-branches-20261203.txt` |
| 30 | Close | Dropped seven leftover test databases; kept `qwiklog_base` and `qwiklog_smoke` | The two kept ones are from earlier evaluation work, not Phase 1 | Drop them if no longer needed |
| 31 | Close | Moved the plan, log, findings and ADR 002 into `docs/Phase 1 Docs/` and updated two code comments | The owner asked for a folder like Phase 0's, which holds ADR 001 | Move back |
| 32 | Close | The zero-credit rule applies to each line, not only to a return whose credit is zero in all, and is checked in Python, not the database | Any zero line books that line as a loss; no new migration | `posting/returns.py`; a stricter trigger would be migration 010 |

## Confusions found while building

| What | What was done |
| --- | --- |
| "Value" on a count could mean per unit or total | Total, with a test (3 units worth 1000, 5 counted, 667 offered) |
| The plan placed the settlement default in `ledger/settlements.py`; it ended up in `posting/settlement.py` | ADR and register say where it is |
| The plan's acceptance task listed fixtures without the build plan's milk return | Both are tested now |
| `pg_dump` was assumed | Not installed; recorded |
| "No CI run" after the pull request | Written down as fact too early. The runs were only late; corrected on 3 December |
