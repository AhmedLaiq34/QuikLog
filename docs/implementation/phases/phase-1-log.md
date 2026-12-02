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

## 2 December 2026: wave 2 merged (P2), gate 2

- **P2** (`phase-1/p2-core`): `posting.py` became the `ledger/posting/` package (move-only first commit, 682 tests untouched), handlers for sale, purchase and settlements, payments and tenders, `POST`/`PUT /api/entries`, all entry and preview models, stored preview and its comparison, statement from the journal with `through`, `before`, `limit`, `reason` and `reference_date` on merchandise drafts, and the one message in `capture/guard.py`.
- Gate on `phase-1/ledger`: backend 755 passed (no skips), ruff clean, pilot identical, web unit 3 passed, typecheck and build pass, browser tests 20 passed, `check_commits.sh` fine, no co-author trailer.
- Evaluation floors: `evals.run --suite entry` and `--suite ask` are byte-identical before and after the message change. The graph suite cannot be re-scored: `evals/replies/graph-smoke.jsonl` does not exist and would need a live Groq run.

Points from review of P2:
- An oversell or an insufficient tender found at confirm is now a 422 with the issue, not a 409. No test depended on the old status; the browser mock still returns 409 for "exceeds the cash available".
- Merchandise drafts show stock and tender issues at draft time, because the preview now uses `prepare`.
- The cash-default for settlements lives in `posting/settlement.py` and `api_models.py` (ADR 002's fallback table says so).
- The new-kind stored-preview tests use a test-only expense handler registered with `monkeypatch`. P3 replaces it with the real one.
- Not built yet (P7): the correction route and the `replacement` field on confirm.

## 2 December 2026: W2 merged (wave 3, first agent back)

- **W2** (`phase-1/w2-forms`): `lib/api.ts` types and labels for every kind, `useApproval`, `EntryReview`, the "Other entries" page (opening, expense, count), bank and wallet rows in Capture, tender choice on receipts and payments. The new forms are tested against mocked API responses until P3 and P5 merge; real-backend flows are W3's.
- Gate on `phase-1/ledger` after the merge: web unit 8 passed, typecheck and build pass, browser tests 26 passed (20 old, untouched, plus 6 new). Backend untouched by this merge.

Points from review of W2:
- No API response tells the page the shop role, so a viewer sees the new forms until the first 403, then the whole form is disabled for the session. The existing pages do the same (show the API's message). Worth an API field later.
- Capture adds up the typed payment rows (`reduce`) because `paid_paisa` must equal their sum. That is the one money addition beyond `lineAmount`.
- Stock count `value_paisa` and the offered `average_value_paisa` are the TOTAL value of the surplus quantity, not per unit (lead decision, sent to the P5 agent).
- Opening and expense receipts show the event ID until W3 adds the receipt view for every kind (`Receipt.tsx` assumes lines).
- `tsconfig.json` gained `allowImportingTsExtensions` so node's test runner can import `lib/entries.ts`.

## 2 December 2026: wave 3 merged (P3, P5, P4, P6)

- **P3 and P5** (`phase-1/p3-p5-kinds-a`): handlers for opening, expense and stock count. The test-only expense handler from P2 is gone; its tests run on the real one.
- **P4 and P6** (`phase-1/p4-p6-kinds-b`): sales and supplier return handlers, and `ledger/reports.py` with the five report routes and Ask's "Quantity sold, less returns" label.
- Merge: three trivial conflicts (the `posting/__init__.py` import and `HANDLERS` lines, and the two "unbuilt kinds answer 422" tests). Every kind except `reversal` now has a handler, so those tests had nothing left to test and were removed. P7 adds the reversal path and its own refusal test.
- Gate on `phase-1/ledger`: backend 871 passed (no skips), ruff clean, pilot identical, `check_commits.sh` fine. Web is untouched by this merge (last run: 8 unit, 26 browser tests).

Points from review:
- With no `payments` and money to move, an expense or a return is an issue ("Choose how ... is paid"), not a cash default. No fallback was added.
- A stock line with a zero cost counts as having no cost. `value_paisa` on a non-surplus count line is an issue.
- Stock count `value_paisa` and `average_value_paisa` are totals for the surplus quantity (test pins 3 units at 1000, 5 counted: offers 667).
- Report lines for expenses, shrinkage and count gains were tested with raw rows by the P6 agent (the handlers were not merged yet). Re-check in P8.
- The reversed-sale and reversed-return tests write reversal rows by hand; P7's tests should replace them with the real handler.
- Reports read through the writer role in a read-only repeatable-read session, as `receipt_detail` does, because the reader role has no column grants on the journal.
- Incident: PostgreSQL stopped during wave 3 (probably with the rate-limit stop). The kinds A agent restarted it from the main checkout's `scripts/local_postgres.py`. It had first created and then deleted an empty cluster under its worktree's `.local/`. Start the database with `make -C ops local-db` from the main checkout only.

## 2 December 2026: wave 4 merged (P7), gate 3

- **P7** (`phase-1/p7-corrections`): `posting/reversal.py`, the two-part confirm (`replacement` on `POST /api/drafts/{id}/confirm`), `POST /api/events/{id}/correction`, replacement drafts marked by `replaces_event_id`, previews computed after a rolled-back reversal. 62 ledger tests and 4 HTTP tests, including the specification's correction test end to end (cleaning 40 to 30: closing cash 1,020, operating profit 20, balance check 2,020, replay keeps it). The hand-written `reverse()` helper in the returns tests now uses the real handler, except where a test back-dates a reversal (back-dating is out of scope).
- Gate on `phase-1/ledger`: backend 937 passed (no skips), ruff clean, pilot identical, web unit 8 passed, typecheck and build pass, browser tests 26 passed, `check_commits.sh` fine. `origin/main` has not moved since the branch was made.

Points from review of P7:
- Posting sequence numbers have gaps (each replacement preview inserts and rolls back a reversal). Recorded in ADR 002.
- A correction made with `replace: true` can be confirmed without its replacement; the orphan replacement draft can then never be posted alone. Discarding drafts is out of scope (build plan 2.5).
- A receipt carries a `replacement` key only when a replacement was posted with the reversal. W3 must read it as optional.
- A key over 180 characters is refused when a replacement is named, so `<key>:replacement` fits the 200-character column.

## 2 December 2026: wave 5 merged (W3)

- **W3** (`phase-1/w3-reports`): receipt for every kind with links both ways, "Return items", "Correct this entry" (one approval for reversal and replacement, lost-reply safe), the Reports page (profit, tender book, stock, trial balance, all entries, every figure opens its events), statement cutoff and paging, bank and wallet balances. 15 new browser tests against the real backend and 1 against a synthetic API (statement paging needs more than 50 entries).
- Gate on `phase-1/ledger`: web unit 12 passed, typecheck and build pass, browser tests 42 passed (26 before), ruff clean, `check_commits.sh` fine. Backend untouched by this merge (last run: 937 passed).

Points from review of W3:
- No API response tells the page the shop role, so "Return items" and "Correct this entry" are shown to everyone and the API's 403 is displayed (the viewer test confirms nothing posts). A role field on the API would let the page hide them.
- `receipt_detail` gives a stock count line only the absolute quantity difference, so the receipt cannot say shortage or surplus except through the journal. Candidate API addition.
- Two unresolved approvals from different cards would overwrite each other's saved checkpoint (the existing one-unresolved-approval-at-a-time assumption).
- Opening a replacement from a draft's stored input drops anything the form does not show (for example a reason on an opening).
- The first W3 commit is large (the implementation and the re-indent of `page.tsx` for the context provider).
