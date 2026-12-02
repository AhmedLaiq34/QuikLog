# Phase 1 log

Newest entries last. Real numbers only.

## 2 December 2026: P0 baseline

`origin/main` at `c86cbd6`, worktree `.local/worktrees/p1`, branch `phase-1/ledger`, PostgreSQL started with `make -C ops local-db`.

| Check | Result |
| --- | --- |
| Backend tests | 510 passed (50 s) |
| ruff | All checks passed |
| Research pilot diff | identical |
| `scripts/check_commits.sh origin/main` | fine |
| Web unit tests | 3 passed |
| Web typecheck, build | pass |
| Browser tests (`e2e`) | 20 passed |

Owner's decisions D1 to D5 recorded in [ADR 002](../../decisions/002-ledger.md).

## 2 December 2026: wave 1 merged (W1, P1)

- **W1** (`phase-1/w1-split`): `ShopTools.tsx` split into `Catalogue`, `Balances`, `Receipt`, `Questions` and `lib/errorMessage.ts`. Only imports differ from the old file. Web unit tests 3 passed, typecheck and build pass, browser tests 20 passed.
- **P1** (`phase-1/p1-migration`): migration 009 (893 lines), `manage.py` seed and `create_shop`, tests. 171 raw-insert constraint tests plus the schema-8 upgrade test. The agent broke the migration about 20 ways and saw a test fail each time. Minimal change to `balances.py` and `reporting.py` (cash read from the journal) so the dropped column does not break `main`'s code.
- Lead change: four browser tests asserted an empty `recent` on a seeded shop, which now has its opening event. They ignore the opening event now (plan section 4).
- Gate on `phase-1/ledger` after both merges: backend 682 passed (no skips), ruff clean, pilot identical, `check_commits.sh` fine, web unit 3 passed, browser tests 20 passed.

Points from review of 009:
- The database checks that returns never exceed a line's quantity, net or cost and recover them exactly once the whole quantity is back (plan 3.7). The proportional rounded entitlement of 3.4 is computed in Python (P4), not enforced by a trigger. P8's invariants cover it.
- A purchase return has no "exactly recovered" rule, only credit at most the line's net (D7).
- The helpers `qwiklog_check_entry`, `qwiklog_is_standing` and `qwiklog_dependents` are executable by the writer, because the deferred checks run as the writer. A test checks the reader and PUBLIC cannot call them.
- "other needs a note" is checked in Python (P3), not the database.
