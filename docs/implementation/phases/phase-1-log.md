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
