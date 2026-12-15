> **Partly stale, marked 2 December 2026.** Written 1 December 2026; newer changes have since made parts of it out of date. It describes `main` at `835cdb4`. Phase 0's results still stand, but the entry pipeline it describes was replaced by the entry graph on 2 December 2026. For the current state, see [the build plan, section 1](../../QWIKLOG_BUILD_PLAN.md) and [ADR 004](../decisions/004-entry-graph.md).

# Phase 0 completion report: Foundations and safety net

**For:** the project lead orchestrator agent.
**Status:** Phase 0 is complete, 1 December 2026. All ten tasks are merged and every exit check was run. One change was made after it closed (pull request 15, section 7a).
**Code described:** `main` at `835cdb4`. Phase 0 closed at `312c551`; baseline before Phase 0: `0e1a4c3`. Statements about the phase as closed say so.
**Last updated:** 1 December 2026, after pull request 15. At `835cdb4`, backend tests, lint and re-scoring of saved replies were re-run for this update; web, browser, build and pilot checks passed in CI.

Start with [Phase_0_Handoff.md](Phase_0_Handoff.md) for what to do next.

Related documents in this folder:

| File | Holds |
| --- | --- |
| [phase-0.md](phase-0.md) | The working plan and dated log: baseline, plan-against-code findings, tasks, exit checks |
| [phase-0-decisions.md](phase-0-decisions.md) | 41 decisions taken without the owner during the phase and 12 after it, with reasons |
| [001-groq-free-tier-measurements.md](001-groq-free-tier-measurements.md) | ADR 001: model choice, account limits, token and latency measurements |
| [Phase_0_Pipeline_Issues.md](Phase_0_Pipeline_Issues.md) | The spoken-amount defect found after close: issues, options and decisions |
| [Phase_0_Handoff.md](Phase_0_Handoff.md) | Where to start: current state, what needs a decision, what comes next |

The agenda for the whole project remains `QWIKLOG_BUILD_PLAN.md` at the repository root. Where this report and the plan differ, check the code, then correct whichever is wrong.

---

## 1. Summary

Enterlogue is a digital khata for Pakistani kiryana shops: a Next.js dashboard, a FastAPI service and PostgreSQL. The rule that shapes everything: **the model interprets words, Python validates, PostgreSQL computes every amount, and a human approves every posting.**

Phase 0 made later work safe, traceable and measurable, fixed the defects that lost shop data or failed on the headline sentences, and removed offline mode.

| | Before | After |
| --- | --- | --- |
| Live model calls | Every call to the chosen model (Qwen) was refused (section 6, task 0.7) | Working; eight entries in one minute accepted |
| CI | None | One GitHub Actions job on every pull request |
| Tests | 267 backend, 3 web | At close: 358 backend, 3 web, 17 browser. Now: 387, 3, 18 |
| Offline interpretation | A rule parser could stand in for the model | Removed. Without a usable key, entry and questions fail clearly |
| One bad phrase in a model reply | The whole entry was rejected | Only that field is blanked and named |
| Tracing a wrong draft or answer | Not possible | Words, reply, result and evidence stored in PostgreSQL |
| Quota | Shared by everyone; viewers could spend it | Per-shop, per-person and research allowances; owner only |
| Lost approval reply | A sale or purchase draft vanished on reload | Recovered and posted once |
| New shop | Needed the demo seed and a guessable token | `create-shop` makes an empty shop with a random token |

Size of the phase at close: 81 files, 5,077 lines added and 898 removed (including lockfiles). Pull request 15 added another 44 files, much of it research notes and saved replies. CI still finds the research pilot unchanged.

---

## 2. What needs your attention

Ordered by how much it could hurt if missed.

1. **Nobody has reviewed Phase 0 as a person.** Pull requests were merged after CI passed, with no human review. The owner said they would examine the decisions list and may change things. Treat those decisions as provisional until then.
2. **Evaluation data is thin.** 52 development sentences, one unreviewed author, prompts tuned against them. No validation or test split exists. No score here is an accuracy figure.
3. **Groq's terms of use have not been read.** Required before any real shop's data is sent.
4. **The model is a Groq preview model** (`qwen/qwen3.8-27b`) that may be withdrawn at short notice. There is no automatic switch, by design.
5. **Throughput is tight.** About eight one-line entries a minute for the whole account when amounts are in digits. An amount said in words takes a second call: about 2,640 tokens against 810, so 2 to 3 such entries a minute and about 75 a day.
6. **Spoken amounts are fixed only partly** (section 7a). Prices, payments and discounts said in words are now offered for a tap, not filled. **Quantities said in words are still filled unchecked**, and only one sentence shape was tested live.
7. **Streams A, B and C are not assigned.** The owner built Phase 0 alone and will assign them with the team.
8. **Two PDFs are stale:** `QWIKLOG_BUILD_PLAN.pdf` and `docs/guides/groq-workflows.pdf`.
9. **Phase 3 work was started out of order** and without ADR 004, which that phase requires first (section 7a).

---

## 3. Rules that bind all later work

These come from the owner, `CLAUDE.md`, and plan section 3.

| Area | Rule |
| --- | --- |
| Money | Zero spend. All model calls go through the Groq free tier and the local gateway |
| GitHub | Free plan only, no premium Actions features. The owner calls this mandatory |
| Quota | Ask the owner before a live run that would use a large part of the daily quota |
| Secrets | The key is in `.env`. Never print `.env` or the key, and never commit it |
| Fallbacks | None by default. Report every fallback added, kept or found, and record it in plan section 3 |
| Language | No code interprets the user's language (owner, 1 December). Model steps read words, match records and understand numbers. Code checks shape, quotes, offered IDs and digits, looks up and computes. Older word lists stay until Phase 3 replaces them |
| Database | Never edit an applied migration. Add a new one |
| Frontend | Read `apps/web/AGENTS.md` and the relevant Next.js guide before writing frontend code |
| Git | Commit, push or merge only when the owner asks. One author per commit, never a `Co-authored-by` line, even if a tool suggests one. Check outgoing commits before pushing. The author account is named in plan section 3 |
| Never commit | `.env`, keys, `.local/`, `course-lectures/`, `PHASE_PROMPTS/`, `QUIKLOG_BUILD_BRIEF_POST_A3.md` (also never move it) |
| Never read or update | `docs/course/`, `docs/assessment/`, `refinement/delivery.md` |
| Process | Agree a task list with the owner before coding a phase. A task is done only when its exit check has been run and passed. Log in the phase log and plan section 19 |
| Style | Explain in plain language with shop examples. Use the ponytail skill; the plan and `CLAUDE.md` win where they conflict, including on testing |

The permission to commit, push and merge covered Phase 0, then pull requests 13, 14 and 15 one at a time. Ask again for new work.

---

## 4. Delivery record

Each step was one pull request, merged by fast-forwarding `main` after CI passed. Commit dates are 1 December 2026 (Asia/Karachi).

| Order | Task | Pull request | Commit |
| --- | --- | --- | --- |
| 1 | 0.1 CI and test suite | #1 | `5acf597` |
| 2 | 0.5 Separate product Ask from the experiment | #2 | `3895375` |
| 3 | 0.8 Shop provisioning | #3 | `4c54ac2` |
| 4 | 0.2 Keep partial entries | #4 | `6d32ef0` |
| 5 | 0.4 Audit store | #5 | `45f6d02` (gateway move), `3f958b3` |
| 6 | 0.7 Measure and calibrate | #6 | `6c8e22f` |
| 7 | 0.9 Fix the live Groq path | #7 | `96da1dd` |
| 8 | 0.6 Gateway hardening | #8 | `111e657` |
| 9 | 0.3 Lost approval recovery | #9 | `b46c1a0` |
| 10 | 0.10 Retire offline mode | #10 | `a9b8f4b` |
| 11 | Code review fixes | #11 | `00febd8` |
| 12 | Close the phase | #12 | `6aa32a2` |
| 13 | Record console checks (after close) | #13 | `312c551` |
| 14 | Completion report, Phase 0 documents grouped | #14 | `9c34a5e` |
| 15 | Offer amounts said in words instead of filling them in | #15 | `835cdb4` |

The order differs from the task numbers on purpose: the package split went first because it moves files, and calibration went before the live fixes and the per-shop allowance. The reasons are in the phase log, section 4.

The task list was one sequence, not parallel waves, because one person built it.

---

## 5. Starting point and corrections to the plan

Baseline at `0e1a4c3`: 267 backend tests, 3 web tests, production build, and the pilot (144 of 144, SHA-256 `bf7b7ce59922467fc88452fdf4420c457e9c1bacd01e506d5791427fbfc54f70`).

Reading the code against the plan found these, all now reflected in the plan:

| Finding | Resolution |
| --- | --- |
| Task 0.4 and Phase 1 both claimed migration 006 | Audit store is 006. **The Phase 1 ledger schema is 009** (on 1 December 2026, 007 and 008 were later given to the entry graph) |
| "The SQLite log keeps metadata only" was already true | Covered by a test, no new code |
| Task 0.9 assumed an unpriced sale showed the catalogue price. Only offline mode did, silently | Built, with a marker on the card |
| 0.3 did not need `GET /api/drafts/{id}` | Dropped by the owner; retrying the confirm with the same key is enough |
| The reservation target and long-entry target conflicted under a byte-based estimate | 0.7 estimates tokens and sizes the output cap per call |
| System tests ran in offline mode | Converted to stubbed replies in 0.10 |
| Product Ask lived inside `research/` and used its internals | A real split, not a rename |
| Several tasks had no exit check | Added |

Owner decisions on 30 November: only the owner uses the model; no `GET /api/drafts/{id}`; the owner builds Phase 0 alone.

---

## 6. Implementation by task

### 0.1 Repository hygiene and CI

- `.env.example` lists every setting the code reads, model settings commented out.
- `.github/workflows/ci.yml`: one `ubuntu-24.04` job with a `postgres:16` service, throwaway credentials, no secrets, no Groq key, 20-minute timeout. A newer push cancels the older run. A failed run keeps the browser report for 3 days.
- Job order: guards, install (`uv sync --locked`, `npm ci`), ruff, `pip-audit` and `npm audit --audit-level=high`, provision and migrate, pytest, pilot diff, web tests, build, type check, Playwright.
- `scripts/check_commits.sh` (pull requests only): fails if an existing migration is changed, deleted or renamed, or a commit has a `Co-authored-by` line.
- `ruff` selects errors only (`E4`, `E7`, `E9`, `F`), so switching lint on did not rewrite the codebase.
- New development dependencies: `ruff`, `pip-audit`, `@playwright/test` 1.65.1. All free.
- Make targets added: `lint`, `e2e`, `create-shop`.

**Exit:** CI green on pull requests. The guards were shown to block bad changes in a local rehearsal, not by pushing a bad pull request to GitHub.

### 0.5 Product Ask separated from the experiment

- New `qwiklog/reporting/` (metric registry, SQL builder and validator, answer renderer, language and period helpers) and `qwiklog/ask/questions.py` (was `research/product.py`).
- `research/` keeps its own frozen copies. Product and experiment therefore hold **two copies** of the registry, SQL grammar, date parsing and renderer, so a product fix cannot change research results. `tests/research/test_frozen.py` fails if `research/` imports product code.
- `/api/ask` no longer accepts `arm`. The experiment has no HTTP route; it runs from `python -m research.pilot`.
- `research.ask` now takes `mode` as an argument (default `"offline"`, the harness's deterministic check).
- Later in 0.4 the gateways moved to `qwiklog/ai/`.

**Exit:** pilot output byte-identical. CI diffs it on every pull request.

### 0.8 Shop provisioning without demo data

- `manage.py create-shop --shop-name "..."`: no products, parties or opening cash. A random owner token is printed once; only its SHA-256 digest is stored.
- `manage.py seed` renamed `seed-demo`; it requires `QWIKLOG_DEMO_TOKEN`. The default token `qwiklog-demo-token` is gone.
- No command reissues a lost token. Accounts arrive in Phase 2.

**Exit:** tests pass; the README walkthrough matched on a fresh database.

### 0.2 Partial entries

- `capture/provider.py`: a phrase or number that fails its check blanks only its field and adds an issue naming it. Only an invalid schema rejects the reply.
- Phrases are compared after `vocab.normalize` (case, Unicode, whitespace). A quote the model shortened with "..." counts if its parts appear in order.
- `capture/__init__.py`: no unit means the product's base unit, shown on the card. Only a different unit that was actually said blanks quantity and price.

Shop example: "Aslam ko 2 doodh becha 150 ka" keeps Aslam, milk and 2, and asks whether 150 is each or the total.

**Exit:** the partial-entry sentences keep every recognised field, in backend and browser tests.

### 0.4 Audit store

- Migration `db/migrations/006_interpretations.sql`, tables `questions` and `interpretations` (section 8.3).
- `qwiklog/ai/audit.py`: two context managers. The words are committed **before** the model is called; if they cannot be stored, the model is not called. The outcome is written afterwards, including failures.
- `gateway.record()` hands back the model name, prompt and schema hashes and the raw reply. The SQLite log still holds no shop words.
- Records carry `code_version`, a hash of the running package's source files.
- `manage.py purge-audit [--days 180]` clears raw replies. Words, parsed results and warnings are kept for good. Nothing schedules it.
- Voice transcription is **not** recorded here (Phase 5).

**Exit:** an entry, a failed entry and a question can each be reconstructed from PostgreSQL (`tests/system/test_audit.py`).

### 0.7 Measure and calibrate

**The important discovery:** the account limits `qwen/qwen3.8-27b` to **1,000 output tokens a minute**, which the console's Limits table did not show. The app asked for up to 1,024 on every call, so every call to Qwen, the model the project had chosen, was refused and reported as "quota is busy". Tests with a stubbed model could not have caught it.

- Account limits: 30 requests and 8,000 tokens a minute, 1,000 requests and 200,000 tokens a day, **7,000 input and 1,000 output tokens a minute**. Limits are shared by the whole Groq organization, so each teammate needs their own.
- Input is estimated as request bytes ÷ 3.5 + 64, not bytes.
- Output cap per call: questions 120; entries 150 + one per character + 40 per "aur", "and" or comma, at most 1,000.
- A call Groq rejects holds no tokens; a call with no answer keeps its reservation.
- `qwen/qwen3.8-27b` is the code default.
- Added `evals/run.py`, 30 entry and 22 question cases, and saved replies.

The plan asked for about 30 questions; 22 were run.

**Exit:** eight entries sent back to back were accepted in 5.5 seconds; 4,000-character entries in Roman Urdu and Urdu script were accepted; ADR 001 is final.

### 0.9 Live path fixes

Prompts now state that the shopkeeper is speaking, and the rules for credit, amounts and units. Checks live in the new `capture/words.py` and are listed in section 9.

Planned fixes: udhaar means zero cash; "Aslam ne 3 packet chai liye" is a sale; unpriced sale takes the catalogue price, marked; number words are converted; a cash sale with no amount gets its total from Python, marked; "abhi" no longer causes a period question.

Also found by the live run and fixed: "150 rupay kilo" as a per-unit price; shortened quotes; a discount silently read as zero; "3 jam" read as a unit; case and script differences refusing questions; "rupees" treated as a product unit; "kab" (when) answered with a balance; a supplier's name in a balance question.

The draft payload gained `price_source` and `paid_source` (section 8.4).

**Exit:** the three headline sentences passed live and in tests.

### 0.6 Gateway hardening

- Each reservation stores shop, actor and charge.
- Allowances: 100,000 tokens a day per shop, 10 requests a minute per person, 50,000 tokens a day for research and evaluation (`QWIKLOG_BUDGET=research`). These defaults are not measured against real shop use.
- An entry or question call that names no shop is refused.
- New permissions `model.use` and `audit.write`, held by `owner` only. Viewers can read the books and nothing else.
- `GET /api/ready` checks the database (including that it is migrated), the gateway store and the continuation key. It does not check the model key. `/api/health` stays liveness only.

**Exit:** tests show an over-allowance shop refused while another works, research use not blocking entries, a viewer refused, and readiness naming each broken part.

### 0.3 Lost approval recovery

- `Capture.tsx` saves the draft in `sessionStorage` (`qwiklog.pending-entry`) before confirming.
- While the outcome is unknown the card is locked, including **Leave draft**. The button reads "Retry confirmation", or "Check this approval" after a reload. The same key (`draft id:version`) returns the same event.
- A refusal (404, 409 or 422) means nothing was posted: the card unlocks and the checkpoint is cleared.
- Another shop in the same tab does not see the pending entry.
- One pending approval at a time, per tab. Closing the tab loses it.

**Exit:** browser tests post one event after a lost reply and after a request that never arrived.

### 0.10 Offline mode retired

- Deleted `capture/offline.py`, `tests/capture/test_offline.py`, the product's rule-based question interpreter and the offline balance rule.
- `QWIKLOG_CAPTURE_MODE` and `QWIKLOG_QUERY_MODE` are no longer read. The audit `mode` column is always `groq`.
- `QWIKLOG_TRANSCRIPTION_MODE=groq` still switches voice on.
- A missing key, or a key Groq refuses (401 or 403), gives a clear error naming the key. Errors suggesting manual entry were removed.
- Every draft now carries "Check the model's interpretation against the original words", which must be ticked and saved before approval.

**Exit:** no product code imports the offline rules; tests passed with outbound access to Groq blocked; a live walkthrough with the key removed returned clear errors and posted nothing.

---

## 7. Code review after the tasks

A review of `0e1a4c3..a9b8f4b` found 10 defects, 7 able to record or answer something wrong. All are fixed in `00febd8`, with regression tests for the product defects.

| # | Defect | Behaviour now |
| --- | --- | --- |
| 1 | A spelled part payment became the full total | An unexplained figure stops the total fill |
| 2 | Digital payments (Easypaisa and similar) booked as cash | Only an amount the words call cash is recorded |
| 3 | A spoken price replaced by the catalogue price | A stated price is never replaced |
| 4 | A qualified period ("since yesterday") answered for the wrong dates | The owner is asked |
| 5 | A filled cash total stayed after the draft was edited | Cleared in the card, and refused by the ledger if stale |
| 6 | A catalogue sale price carried into a purchase | Cleared in the card, and flagged by the ledger |
| 7 | A follow-up reply refused over capital letters | Compared without case |
| 8 | "300/-" read as a per-unit price | Not treated as per unit |
| 9 | Evaluation runner did not retry a failed call cleanly | A call with no model reply is not saved, so it runs again |
| 10 | Gaps in the fallback register | Filled |

---

## 7a. After close: amounts said in words (pull request 15)

**Defect.** "Aslam ko ek doodh pachpan mein becha" put 50 on the card instead of 55, with no warning. The model misreads most Urdu number words above 20, and code checked a number only when its quote held digits.

**Change.** An amount of money quoted without digits is left blank. A second model call, which only reads numbers and has the number words in its instructions, suggests it, and the owner taps to use it. Amounts in digits are handled as before.

**Evidence.** Number reader alone: 106 of 108 phrases. Whole sentences, live: 9 of 9 spoken prices offered correctly, all of one shape and used while fixing, so not an accuracy figure.

**Scope.** This is Phase 3 work (number handling, a multi-step pipeline), built at the owner's request before Phase 1, task 2.3 and ADR 004. The full account is in [Phase_0_Pipeline_Issues.md](Phase_0_Pipeline_Issues.md).

---

## 8. The system as it now stands

### 8.1 Package map

```
services/api/qwiklog/
  main.py, api_models.py, errors.py, continuation.py, readiness.py
  ai/         gateway.py, audio_gateway.py, audit.py
  platform/   db.py (sessions, permissions), catalog.py, manage.py
  capture/    __init__.py (resolution, fills), provider.py (prompt, schema, checks),
              numbers.py (second call for amounts said in words),
              words.py (what the words state), vocab.py (names and units)
  ask/        questions.py
  reporting/  registry.py, sql.py, language.py, answer.py
  ledger/     drafts, review, posting, settlements, statements, balances, reporting
  research/   frozen experiment, no product imports
apps/web/     Next.js 16 dashboard; components/Capture.tsx, ShopTools.tsx; e2e/
db/migrations/  001 to 006
evals/        cases, catalogue snapshot, saved replies (including number-reader.json), run.py
research/     repository root: pilot, plus the number-word experiments and their replies
docs/research/  entry-pipeline report and notes, number-word experiment
tests/        ask, capture, evals, ledger, platform, research, system, e2e/serve.py
```

### 8.2 Request flow

**Entry** (`POST /api/drafts`, at most 4,000 characters):

1. Authenticate; require `entry.draft`; load the shop's catalogue.
2. Write the words to `interpretations`.
3. Gateway reserves quota, then calls Groq with a JSON schema marked strict (temperature 0, 30-second timeout, no automatic retry). On Qwen the mark did not stop broken replies (ADR 001), so every reply is checked.
4. `provider.py` checks each phrase and number against the words.
   - Then, only if a price, payment or discount was quoted without digits (or a number word came back as the unit), a second call reads those phrases (`numbers.py`). One call covers all of them. Its answer is a suggestion.
5. `capture/__init__.py` resolves names to catalogue records and applies the marked fills.
6. Create the draft; complete the audit row. Nothing is posted.
7. The owner reviews, saves (`PUT`) and confirms (`POST .../confirm`). PostgreSQL computes the amounts.

**Question** (`POST /api/ask`, at most 2,000 characters):

1. Authenticate; require `model.use`. The shop date is Asia/Karachi.
2. Write the question to `questions`.
3. The model returns a `QuestionPlan`: operation, entity, period, unit, whole-shop flag. It never writes SQL or an amount.
4. Code checks that quoted phrases are in the question, resolves the record and period, builds and validates the SQL.
5. PostgreSQL answers through the reader role, with receipt IDs as evidence.

Supported measures: stock, quantity sold, net sales, customer receivable. Supplier balances, "when will they pay", comparisons, grouped totals and writes are unsupported.

Choosing an offered record resumes without a model call. A typed clarification uses one call (at most three replies, 240 characters each). Continuations are HMAC-signed, expire after 15 minutes, and are bound to shop, actor, question and date.

### 8.3 Data added by migration 006

| Table | Columns that matter |
| --- | --- |
| `questions` | `text`, `reply`, `selection`, `previous_id`, `mode`, `as_of`, `disposition` (pending, answered, clarify, partial, unsupported, failed), `plan`, `answer`, `sql_text`, `params`, `evidence_ids`, `error` |
| `interpretations` | `workflow` (entry, question, reply), `draft_id`, `question_id`, `input_text`, `mode`, `model`, `prompt_hash`, `schema_hash`, `code_version`, `raw_output`, `parsed`, `issues`, `status` (pending, ok, failed), `error` |

Both: keyed by `(shop_id, id)`, forced row-level security, writer role only (the reporting reader has no access), column-level update grants, and a trigger so the application cannot change a completed row. `interpretations.draft_id` references `ledger_drafts`. A new workflow value, such as transcription, needs a new migration because of the check constraint.

### 8.4 Draft payload contract

```
{ kind: "sale" | "purchase" | null,
  party_id, discount_paisa, paid_paisa,
  paid_source?: "total",              // cash filled from the invoice total
  spoken_paid?: Spoken, spoken_discount?: Spoken,
  lines: [ { product_id, quantity, unit_price_paisa,
             quoted_unit?, price_source?: "catalogue", spoken_price?: Spoken } ],
  issues: [string] }
Spoken = { words: string, paisa: int | null }   // shown on the card, never posted
```

Money is integer paisa; quantities are decimal strings. `ledger/review.py` rejects unknown fields (`FIELDS`, `LINE_FIELDS`), flags a catalogue price on a purchase, and refuses a stale filled total. The web types are in `apps/web/lib/api.ts`.

### 8.5 HTTP API

| Route | Needs |
| --- | --- |
| `GET /api/health`, `GET /api/ready` | No sign-in |
| `GET /api/catalog` | A valid shop token |
| `GET /api/summary`, `GET /api/events/{id}`, `GET /api/parties/{id}/statement` | `shop.read` |
| `POST /api/products`, `POST /api/parties` | `catalogue.write` |
| `POST /api/drafts`, `PUT /api/drafts/{id}`, `POST /api/transcribe` | `entry.draft` |
| `POST /api/settlements`, `PUT /api/settlements/{id}` | `entry.draft` |
| `POST /api/drafts/{id}/confirm` | `ledger.post` |
| `POST /api/ask` | `model.use` |

`owner` holds all permissions; `viewer` holds only `shop.read`. Whether the viewer role stays is a Phase 2 decision. Request bodies are limited to 128 KiB, audio to 10 MiB. Responses are `no-store`.

### 8.6 Gateway

State lives in a SQLite file (`.local/groq-gateway.sqlite3`) shared by every process on one host: `calls` (reservations), `cooldowns`, `events` (metadata only). It does not work across several hosts.

Checked before each call: account requests and tokens per minute and per day, output tokens per minute (default model only), the research or shop allowance, and the per-person rate.

The 7,000 input-per-minute limit is **not** enforced separately. The total-token reservation stops a minute first (simulated: 24 questions = 6,672 input; 8 entries = 5,760). Revisit if the estimate is tightened or the limit drops.

| Situation | Response |
| --- | --- |
| Over a limit or allowance | 429 with `Retry-After` and a message naming the cause |
| Request larger than a per-call or per-minute limit | 422, or 503 "Retrying will not help" |
| Reply cut off at the output cap | 422, "Split it into smaller entries" |
| No key or plan not confirmed; key refused; Groq down | 503 with a specific message |
| Reply not valid JSON or schema | 502 |
| Entry or question call without a shop | 503 |

Call roles: `entry`, `numbers`, `question`, `research`. A `numbers` call counts against the same shop and account limits as an entry. Its input estimate is about 25% low, because Urdu script takes more tokens per byte (ADR 001). If it is refused for quota, the whole entry is refused and retrying reads the entry again.

Selectable models: `qwen/qwen3.8-27b` (default), `openai/gpt-oss-20b`, `openai/gpt-oss-120b`.

### 8.7 Settings and commands

Required for model calls: `GROQ_API_KEY` and `QWIKLOG_GROQ_FREE_PLAN_CONFIRMED=1` (a person confirms the account is free). Database: `QWIKLOG_MIGRATOR_DSN`, `QWIKLOG_WRITER_DSN`, `QWIKLOG_READER_DSN`. Everything else has a default; see `.env.example`.

```bash
make -C ops setup | local-db | init-db | api | web
make -C ops test | lint | e2e
make -C ops create-shop SHOP_NAME="Ali General Store"
.venv/bin/python -m qwiklog.platform.manage provision | migrate | seed-demo | purge-audit
.venv/bin/python -m research.pilot
.venv/bin/python -m evals.run --suite entry      # re-score saved replies, no model call
```

Versions: Python 3.12, Node 22.13+, PostgreSQL 16+.

---

## 9. How the model's reading is checked

Shop examples of what code does after the model replies:

| Rule | Example and result |
| --- | --- |
| Credit | "sab udhaar" allows zero cash. If cash is blank, a warning asks for 0 |
| Cash must be stated | A total the model worked out is dropped. For a phrase without digits ("paisay de diye"), the number reader finding no amount is what drops it |
| Amount said in words | "pachpan mein": price left blank, "Use PKR 55.00" offered. No reading: "Type the amount" |
| Number word read as the unit | "doodh painsath mein" came back as unit "painsath": sent to the number reader |
| Cash words without an amount | "cash mein becha": Python fills the total, marked |
| Digital payment | "easypaisa se diye": cash left blank with a warning |
| Catalogue price | "Aslam ko do doodh diye": catalogue price, marked. Not applied to purchases, to a stated or spoken price, or when the words hold an unexplained figure |
| Per-unit basis | "150 rupay kilo" is per unit. "150 ka" for 2 items is asked about |
| Quantity of 1 | A stated amount is accepted as the unit price |
| Discount | Not mentioned means zero. Mentioned but unread stays blank |
| Number words as quantities | "do", "دس", "aadha" become digits. Quantities are not sent to the number reader |
| Unit | None said means base unit. A different unit blanks quantity and price |
| Period of a question | If the model leaves it out, it is read from "aaj", "abhi", "now", "kal"; if words like "since" or "before" appear, the owner is asked |

---

## 10. Fallback register

Copy of plan section 3 at `835cdb4`. The plan is the master.

**Removed in Phase 0:** the offline rule parser and interpreter and their unset-mode default; manual-entry error wording; `QWIKLOG_QUERY_MODE=model` meaning `groq`; the offline balance rule; the unmarked catalogue price; the guessable seed token; the `gpt-oss-20b` default; model calls without a shop.

| Fallback | Where | Decision |
| --- | --- | --- |
| A 16 kHz mono WAV works without FFmpeg, and the error suggests uploading one | `audio_gateway.py` | Remove (Phase 5): FFmpeg is required |
| A wrong transcript can be re-recorded, edited or typed instead | Voice review (Phase 5) | Keep: typing is a normal input and still uses the model |
| A sale with no stated price takes the catalogue price, marked as such. Not applied when the words hold an unexplained figure, or when a price was said in words | `capture/__init__.py`, draft card | Keep: shown before approval. Known gap: if the entry reading drops a price completely (no price and no stray unit), the catalogue price still fills |
| Cash words with no amount ("cash", "paisay de diye", "paid in full"): the invoice total is filled in as cash, marked as such | `capture/__init__.py`, `capture/words.py`, draft card | Keep: shown before approval. Added in 0.9 |
| An amount of money said without digits is not filled in. A second model call (the number reader) suggests it and the owner taps to use it. If the reader gives no amount, the card asks the owner to type it. If the reader call itself fails, the whole entry fails with an error | `capture/numbers.py`, `capture/provider.py`, draft card | Keep: nothing said in words reaches the books unconfirmed. Added 1 Dec 2026 |
| A cash phrase without digits in which the number reader finds no amount ("paisay de diye") is ignored, and the cash-words rule above then applies | `capture/provider.py` | Keep: no amount was said. Added 1 Dec 2026, replacing a word-list check |
| A word the entry reading gave as the unit, which is not a known unit and came with no price and a quantity of 1, is taken as the price suggestion if the number reader reads an amount from it | `capture/provider.py` | Keep: seen live ("painsath" returned as the unit). Added 1 Dec 2026 |
| A question whose period the model left out takes it from the words (aaj, abhi, now, kal) | `ask/questions.py` | Keep: the words state it. Added in 0.9 |
| A unit equal to the product's own name ("3 jam") is read as no unit | `capture/__init__.py` | Keep: the quantity is shown in the product's unit. Added in 0.9 |
| A currency word the model gives as the unit of a money question ("rupay") is ignored | `ask/questions.py` | Keep: the word names money, not a product unit. Added in 0.9, registered 1 Dec 2026 |
| No unit said: quantity and price are read in the product's base unit | `capture/__init__.py` | Keep: the unit is shown on the card |
| With a quantity of exactly 1, a stated amount is accepted as the unit price without "each" or "fi" | `capture/provider.py` | Keep: for one unit the total and the price are the same |
| A quote the model shortened with "..." counts as the words if its parts appear in order | `capture/provider.py` | Keep: the field is shown for review. Added in 0.9 |
| No stated discount means zero | `capture/provider.py` | Keep: shown before approval |
| An unreadable `Retry-After` from Groq means waiting 60 seconds | `gateway.py` | Keep |
| If browser storage is blocked, the sign-in is silently not remembered after a reload | `apps/web/app/page.tsx` | Keep until 2.1 replaces sign-in |
| If browser storage is blocked, an unresolved approval cannot be recovered after a reload. The card says to keep the tab open | `apps/web/components/Capture.tsx`, `PaymentReview.tsx` | Keep: the person is told. Added for entries in 0.3 |
| The study shrinks to 24 question families if review time or quota runs short | Research protocol (R1, R2) | Keep: declared before the test set is opened |

---

## 11. Tests and CI

| Check | At close (`312c551`) | Now (`835cdb4`) |
| --- | --- | --- |
| Backend (`make -C ops test`) | 358 passed | 387 passed |
| Web unit tests | 3 passed | 3 passed |
| Production build, `tsc --noEmit`, `ruff` | Passed | Passed |
| Browser (Playwright, `make -C ops e2e`) | 17 passed | 18 passed |
| Research pilot | Byte-identical to the baseline | Unchanged (CI check) |

CI history up to `835cdb4`: 30 runs, all successful, about 92 of the free plan's 2,000 monthly minutes (estimated from run durations, rounded up per run). Longest run about 3 minutes.

**No test calls Groq.** An autouse fixture (`tests/conftest.py`) removes the key and model settings and fails any connection outside the machine. In CI, missing database settings fail the run instead of skipping.

| Layer | Where |
| --- | --- |
| Modules and database | `tests/capture`, `ledger`, `platform`, `ask`, `research` |
| HTTP workflows and audit | `tests/system` |
| Phase 0 behaviour, written before the code | `tests/system/test_phase0_acceptance.py` |
| Review defects | `tests/capture/test_review_findings.py`, `tests/ledger/test_filled_values.py` |
| Recorded live replies | `tests/evals/test_recorded_replies.py` |
| Amounts said in words | `tests/capture/test_numbers.py`, `tests/system/test_number_reader.py`, one browser test in `phase0.spec.mjs` |
| Browser, real API and throwaway database | `apps/web/e2e/ledger.spec.mjs`, `phase0.spec.mjs` (replies from `tests/replies.json`) |
| Browser, forced failures with a synthetic API | `payment-retry.spec.mjs`, `clarification.spec.mjs` |

`tests/groq_stub.py` stands in for Groq. The browser server (`tests/e2e/serve.py`) answers a sentence it has no reply for with an error, so a test cannot pass on an invented reply.

**Limits of the guards:** they run on pull requests only, so a direct push to `main` skips them. Branch protection and required checks need a paid plan on a private repository, so they are not set.

---

## 12. Evaluation results

Development set: 30 entry cases (18 Roman Urdu, 5 English, 4 Urdu script, 3 mixed) and 22 question cases (11, 6, 2, 3), against the catalogue `evals/catalog/dev-1.json`. Live runs on 1 December, one pass each.

**As measured at the time** (old prompts and code, then new prompts and code):

| | Entry before | Entry after | Questions before | Questions after |
| --- | ---: | ---: | ---: | ---: |
| Exactly right | 11/30 | 26/30 | 9/22 | 22/22 |
| Fields filled wrongly | 4 | 0 | 10 | 0 |

**Old replies re-read by today's code** (isolates the effect of the code checks):

| | Entry | Questions |
| --- | ---: | ---: |
| Exactly right | 23/30 | 21/22 |
| Fields filled wrongly | 3, all on drafts with a warning | 1, with no warning |

So most of the gain came from the code checks. The one remaining question error shows their limit: "کل کتنی چینی بکی تھی؟" (how much sugar sold yesterday) was read as stock. Code cannot catch a wrong measure; only the prompt line about "بکی" fixed it.

**After pull request 15** (current replies, current code): entries **25 of 30**, questions 22 of 22, no field filled wrongly. Old replies: entries 22 of 30 with 3 wrong values, all warned; questions 21 of 22 with 1 unwarned error. An amount the number reader suggests is scored as that suggestion, using its saved answers (`evals/replies/number-reader.json`). The test floors were lowered from 26 to 25 and from 23 to 22.

**Current entry misses** (fields blank, none filled wrongly):

| Case | Words | Left blank |
| --- | --- | --- |
| `entry-dev-008` | آدھا کلو چینی، ڈیڑھ سو روپے فی کلو، نقد بیچی۔ | Cash: no longer worked out, because the price is only suggested |
| `entry-dev-009` | نور سے دس بوتل دودھ خریدا، ہر بوتل سو روپے، سب ادھار | Unit price spelled in Urdu |
| `entry-dev-024` | Hina ko 2 jam 120 fi jam, 40 rupay discount poore bill pe, cash | Product, discount, cash |
| `entry-dev-028` | Aslam ko do doodh aur teen anday diye udhaar | Kind, customer, both prices |
| `entry-dev-030` | Ali ke khate mein 500 | Customer (a payment, not a sale or purchase) |

| Current prompts | Entry | Question |
| --- | ---: | ---: |
| Mean total tokens | 832 | 311 |
| Median / 95th percentile latency | 0.52 s / 0.85 s | 0.34 s / 0.46 s |
| Cut off, schema failures | 0, 0 | 0, 0 |

Roughly 240 entries or 640 questions a day on one account, or about 75 entries whose amounts are said in words (about 810 + 1,820 tokens each). The phase's own live runs used about 80,000 tokens; the work after close used about 170,000 on Qwen the same day.

---

## 13. Decisions taken without the owner

41 during the phase and 12 after it (numbers 42 to 53), in [phase-0-decisions.md](phase-0-decisions.md). From the phase, those with the widest effect:

| # | Decision |
| --- | --- |
| 1 | Merged each step after CI with no human review |
| 4, 5 | No HTTP route for the experiment; product and experiment keep separate copies of shared logic |
| 10 | 180-day retention clears only the model's raw reply; shop words, including customer names, are kept |
| 12 | If the audit row cannot be written, the model is not called |
| 18 | Output cap sized per entry; a very long entry is refused with "split it" |
| 19, 27 | Ran live measurements (about 80,000 tokens) without asking again |
| 22, 39, 40 | Code decides cash; when in doubt, cash or price is left blank |
| 28 | Allowance defaults: 100,000 / 10 / 50,000 |
| 30 | Viewers can no longer ask questions |
| 33, 34 | Card locked while an approval is unresolved; checkpoint is per tab |
| 38 | Every draft needs its "check the reading" box ticked before approval |

---

## 14. Differences from the plan

| Plan said | What happened |
| --- | --- |
| Owner checks the Groq console | Done by the owner on 1 December. Zero Data Retention left as it was; the owner is not concerned about retention |
| About 30 entries and 30 questions live | 30 and 22 |
| Re-test the model on the Track E validation set | Open: no validation set |
| Experiment from the pilot "or an owner-only gated route" | Pilot command only |
| Three streams in waves | One person, one sequence |
| Decisions in `docs/decisions/`, logs in `docs/implementation/phases/` | Phase 0's documents are now together in `docs/Phase 0 Docs/` at the owner's request. Later phases follow the original rule unless the owner says otherwise |
| Number handling and the pipeline design belong to Phase 3, after Phases 0, 1 and task 2.3, with ADR 004 approved first | A number-reader step was built early (section 7a). ADR 004 is not written |

---

## 15. Known limits and risks

Behaviour to expect, not open defects:

- The checks in `capture/words.py` and the question qualifiers are finite word lists, and unlisted spellings pass unnoticed. They break the language rule and stay until Phase 3 replaces them.
- Quantities said in words are filled from the entry reading, unchecked.
- "5 sau" or "2 hazaar" (digits and words together) is left blank with no suggestion.
- A price the entry reading drops completely still gets the marked catalogue price.
- A cash sale priced in words no longer has its cash filled in.
- Names match only when spelled as saved: "dudh" does not find Milk.
- The checks blank more than strictly necessary, for example when a bare currency word appears.
- A wrong posting cannot be corrected until Phase 1 adds reversals.
- Lost owner tokens cannot be reissued.
- Only one pending approval per browser tab is recoverable.
- The gateway's quota store is single-host.
- Speech has no per-shop allowance and is untested live; FFmpeg was not installed at the baseline.
- `purge-audit` is manual until Phase 6.

Seen by reading the code, not tested:

- If completing the audit row fails after a draft was created, the request errors although the draft exists. A retry makes a second draft. Nothing is posted without approval.
- A process that crashes mid-call leaves its audit row `pending`.

| Risk | Mitigation in place |
| --- | --- |
| Qwen withdrawn | ADR 001 records the alternatives; saved replies keep tests running |
| Calibration fits one author's wording | Re-measure with reviewed data in Phase 3 |
| Groq refuses a call the gateway allowed | The gateway records real usage and honours Groq's reset headers |
| Private-repository minutes run out | One job, cancel superseded runs; about 4% used. The planned "browser tests only when web or API change" was not built |

---

## 16. Open items

| Item | Who |
| --- | --- |
| Examine the 53 decisions and change any | Owner |
| Test the number reader on other sentence shapes: two items, payments, other word orders | Next session with quota |
| Write ADR 004 before more Phase 3 work | Phase 3.0 |
| Assign streams A, B, C | Owner and team |
| Read Groq's terms of use before real shop data | Owner |
| Second reviewer for `evals/*/dev.jsonl`; write validation and test splits (targets: 60 / 40 / 40 each for entries and questions) | Team (Track E) |
| Re-test the model choice on the validation set | Whoever builds it |
| Regenerate `QWIKLOG_BUILD_PLAN.pdf` and `docs/guides/groq-workflows.pdf` | Team. Other guide PDFs were not checked for staleness |
| Teammates remove the two old mode lines from `.env`, and use their own Groq organization | Teammates |
| `docs/implementation/PLAN.md` and `LOG.md` predate Phase 0 and were not updated | Decide whether to retire or link them |
| Research venue and supervisor agreement | Phase R0 |

---

## 17. Handoff: what the next phases inherit

**Phase 1 (ledger completion)** may start: its entry condition, Phase 0 merged, is met. Before coding, plan section 5 requires an agreed task list, and section 8 requires ADR 002. Read `refinement/bookkeeping.md` in full.

Things Phase 0 left that Phase 1 will touch:

- Its schema is **migration 009** (on 1 December 2026, 007 and 008 were later given to the entry graph).
- Split tenders replace the single `paid_paisa`. Revisit with it: `paid_source`, the digital-payment rule in `capture/provider.py`, the entry prompt line "A digital payment cannot count as cash", the credit and full-cash checks in `capture/words.py`, `ledger/review.py`, the web types and the draft card, and the related eval cases.
- A new event kind needs its own balance validator, a review of reporting views and reader grants, and, if it moves money out, the posting-lock and cash-availability triggers.
- `interpretations.draft_id` references `ledger_drafts`.
- Split tenders must also replace `spoken_paid`, and a new money field said in words must go through the number reader.
- The number reader's raw reply is not in the audit store; its result is in `interpretations.parsed`.
- Any new route that calls the model needs the gateway, the audit store and an owner-only permission.
- Any prompt, schema or model change is re-evaluated before merge (Track E). Product changes must leave the pilot output unchanged.

**Phase R0 (research check)** depends only on task 0.5, so it can run alongside Phase 1. It works from the frozen copy in `qwiklog/research/`.

**Later:** Phase 2 decides the viewer role and adds accounts and token reissue. Phase 3 should re-measure token use and trim the entry prompt against a validation set. Phase 4 owns supplier balances and comparisons. Phase 5 owns voice: audit rows for transcription, a per-shop audio allowance and FFmpeg. Phase 6 schedules `purge-audit`.
