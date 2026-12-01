> **Partly stale, marked 2 December 2026.** Written 1 December 2026; newer changes have since made parts of it out of date. It is the Phase 0 log as closed. Its results stand, but its pointers to the entry pipeline and the next steps predate the entry graph (merged 2 December 2026). For the current state, see [the build plan, section 19](../../QWIKLOG_BUILD_PLAN.md).

# Phase 0: Foundations and safety net

Working plan and log for Phase 0 of `QWIKLOG_BUILD_PLAN.md` (section 7). Status: **complete, 1 December 2026.** All ten tasks are merged to `main` through pull requests 1 to 11 with green CI, and every exit check in section 6 was run. What is left for people to do is in section 10. Choices made without the owner are in [phase-0-decisions.md](phase-0-decisions.md).

**After close:** one further change was merged, for amounts said in words (pull request 15). See [Phase_0_Pipeline_Issues.md](Phase_0_Pipeline_Issues.md). To pick up the work, start with [Phase_0_Handoff.md](Phase_0_Handoff.md).

Sections 1 to 4 describe the starting point and the plan as agreed; sections 5a, 6, 9 and 10 describe the result.

## 1. Baseline (30 November 2026, commit `0e1a4c3`)

Run with the local database up and outbound access to Groq blocked (the command in the phase prompt).

| Check | Result |
| --- | --- |
| Backend tests | 267 passed |
| Web tests | 3 passed |
| Production build | passes |
| Research pilot | 144 of 144 matched, 0 failed. Output is identical on two runs. SHA-256 `bf7b7ce59922467fc88452fdf4420c457e9c1bacd01e506d5791427fbfc54f70` (the reference for 0.5) |

The pilot uses an in-memory SQLite fixture and needs no PostgreSQL, so CI can run it without the database.

## 2. The plan checked against the code

### Confirmed

- **One bad phrase rejects the whole entry.** `capture/provider.py:100-103` raises an error for any phrase not found byte for byte in the words, so "noor" against "Noor" loses everything.
- **A missing unit erases the quantity and price.** `capture/__init__.py:47` compares `base_unit("")` with the product's unit, finds they differ and blanks both. "Aslam ko 2 doodh becha 150 ka" loses the 2.
- **"abhi" causes a period question.** In `research/product.py` (`_model_spec`), the model returns no period, but the code reads "abhi" from the original words, sees the two disagree and asks "Please confirm the period".
- **Viewers can spend quota and run the experiment.** `/api/ask` (`main.py:199`) opens a read-only session, which any viewer has, and accepts `arm`.
- **The code default model is `openai/gpt-oss-20b`** (`gateway.py:102`).
- **The guessable seed token** `qwiklog-demo-token` is the default in `platform/manage.py:117`.
- **Payments already recover from a lost confirmation** (`PaymentReview.tsx` keeps a `sessionStorage` checkpoint). Merchandise drafts do not (`Capture.tsx`).
- **Failed entries are lost.** `main.py:159` calls the model before any draft row exists, so a failed extraction leaves no record of the words.

### Wrong or needing a change in the plan text

1. **Migration number clash.** 0.4 uses migration 006 for the audit store, but sections 6 and 8 call 006 the Phase 1 ledger schema. Proposal: 0.4 takes 006 and the Phase 1 ledger schema moves up by one (it is now 009, after the entry graph took two more numbers).
2. **0.4 "the SQLite gateway log keeps metadata only" is already true.** `gateway.audit` only accepts a fixed list of identifier and number fields. This needs a test, not new code.
3. **0.9 "a sale with no stated price shows the catalogue price" does not exist in the Groq path.** Only the offline parser fills the catalogue price (`capture/offline.py:189`), and it does so silently with no marker. The Groq path leaves the price blank (defect 3 in section 1). Draft lines need a new field saying where the price came from. `ledger/review.py` only accepts four line fields (`LINE_FIELDS`), so the field has to be added there and in the web types.
4. **0.3 may not need `GET /api/drafts/{id}`.** The confirm key is `draft id : version` (`Capture.tsx:235`), and posting returns the same event for the same key. Payments recover with a checkpoint and a retried confirm, without a read endpoint. Copying that pattern is enough unless the endpoint is wanted for something else (see question 2).
5. **The reservation target and the long-entry target conflict today.** Eight entries a minute under 8,000 tokens a minute means at most 1,000 tokens reserved per entry. The code reserves the request's size in **bytes** plus 1,024 output tokens, so the output cap alone is over 1,000. A 4,000-character Urdu entry is about 12,000 bytes, so it is refused as oversize even though it is far fewer tokens. 0.7 must estimate input tokens (not bytes) and set the output cap from measurements.

### Missing from the plan

1. **The system tests run in offline mode.** `tests/system/conftest.py` sets both modes to `offline`, and the public HTTP purchase-to-evidence workflow (`tests/system/test_product_workflows.py`) runs in both modes. 0.10 must convert them to stubbed replies. That is the largest part of 0.10. A helper that stubs Groq already exists (`simulate_groq` in that file) and is reused.
2. **The ADR 001 replies were not saved.** The gateway stores no text, so the "recorded replies" for regression tests must either be written by hand from the ADR's description or recorded in the 0.7 live run. Proposal: write them by hand for 0.2 and 0.9, and replace them with real recordings from 0.7.
3. **Tooling is not installed.** `ruff`, `pip-audit` and `playwright-core` are not dependencies. 0.1 adds them as development dependencies (free).
4. **Product Ask lives inside `research/` and uses research internals.** `research/product.py` imports the period parser, name ranking and SQL validator from `research/intent.py`, `research/sql.py` and `research/registry.py`, and `main.py` uses `research.run_prepared` for product answers. 0.5 is a real split, not a rename.
5. **Missing exit checks.** None for 0.8 (create-shop), the "chai liye" sale, number words, Python filling the cash total, `/api/ready`, or what the vulnerability scan blocks. Added in section 5 below.
6. **The repository is private.** GitHub Actions minutes are limited on a free account. The owner checks the allowance on the billing page.

### Fallbacks found that are not in the register

| Fallback | Where | Proposed decision |
| --- | --- | --- |
| `QWIKLOG_QUERY_MODE=model` silently means `groq` | `main.py:206`, `research/__init__.py:153` | Remove (0.5 and 0.10) |
| Offline-only rule that answers "X se abhi kitne paise lene hain" without a model | `research/product.py`, `_offline_balance` | Remove (0.10) |
| The offline parser fills the catalogue price with no marker | `capture/offline.py:189` | Remove (0.10). Replaced by the marked catalogue price in 0.9 |
| A model call made outside a request runs under an anonymous trace with no shop | `gateway.py:197-199` | Change (0.6): an entry or question call without a shop is refused, so no call escapes the shop allowance |

These go into the section 3 register when the tasks that touch them are built.

## 3. Ownership

The owner builds all of Phase 0 alone (decided 30 November 2026). Streams A, B and C are assigned for the later phases once Phase 0 is complete. The tasks therefore run as one sequence, not in parallel waves.

## 4. Order and dependencies

| Step | Task | Needs | Why here |
| --- | --- | --- | --- |
| 1 | 0.1 CI | none | Every later change is checked automatically. Ruff starts with rules the code passes today |
| 2 | 0.5 Package split | 0.1 | It moves many files. Anything that edits `research/product.py` first would have to be redone |
| 3 | 0.8 Provisioning | 0.1 | Small and separate. The system test fixtures change before 0.10 rewrites them |
| 4 | 0.2 Partial entries | 0.1 | Fixes data loss. 0.9 builds on the same code in `capture/provider.py` |
| 5 | 0.4 Audit store | 0.5 | The 0.7 live run and the 0.9 fixes are then traceable in PostgreSQL |
| 6 | 0.7 Measure and calibrate | 0.2, 0.4 | Records real replies for the 0.9 and 0.10 tests. Fixes the reservation before 0.6 counts per shop |
| 7 | 0.9 Live path fixes | 0.2, 0.5, 0.7 | Uses the recorded replies. Moves the catalogue price into shared code before 0.10 removes the offline parser |
| 8 | 0.6 Gateway hardening | 0.7 | Per-shop allowance counted in calibrated tokens |
| 9 | 0.3 Lost approval | 0.9 | 0.9 changes the draft card. The checkpoint is added after it |
| 10 | 0.10 Retire offline mode | 0.2, 0.5, 0.8, 0.9 | Deletes the offline parser, so every test must already use stubbed replies |
| 11 | Exit checks, review, log | all | |

Each step is one pull request, merged only with CI green.

## 5. Tasks

Each task lists what changes, how it is tested and its exit check. "Recorded reply" means a model answer stored as a test file and returned by a stub instead of calling Groq.

### 0.1 Repository hygiene and CI (C, wave 1)

- `.env.example` listing every variable. Model settings commented out.
- GitHub Actions on every pull request:
  - backend tests with a PostgreSQL 16 service, using `scripts/configure.py` to create throwaway credentials and `GROQ_API_KEY=blocked` with outbound access blocked;
  - web tests and the production build;
  - research pilot, compared with the saved reference output;
  - `ruff` and TypeScript `tsc --noEmit`;
  - `pip-audit` and `npm audit`;
  - browser smoke tests for the lost payment (existing) and lost merchandise approval (after 0.3), using `playwright-core` with Chromium;
  - migration guard: fails if any file in `db/migrations/` that exists on `main` is changed;
  - commit check: fails if any commit in the pull request has a `Co-authored-by` trailer.
- **Test:** open a pull request; then push a deliberately failing commit to a throwaway branch to see each guard fail.
- **Exit:** CI green on a pull request. Each guard shown to fail on a bad change.

### 0.2 Keep partial entries (B, wave 1)

- `provider.py`: a phrase or number that fails its check blanks only that field and adds an issue naming it. Only an invalid schema rejects the reply. Compare phrases after `vocab.normalize`.
- `capture/__init__.py`: no unit means the product's base unit, shown on the card. Block only a different unit that was actually said.
- **Tests (stubbed replies):** "Noor se 10 bottles khareedi 100 rupay each ki" keeps purchase, Noor, 10 bottles and PKR 100 each, and asks for the product and payment. The "noor" and "bottles" variants. "Aslam ko 2 doodh becha 150 ka" keeps Aslam, milk and 2, and asks whether 150 is each or the total. One reply with a made-up phrase blanks only that field.
- **Exit:** those tests pass.

### 0.3 Lost approval recovery (A and C, wave 2)

- `Capture.tsx`: save the draft and confirm key in `sessionStorage` before confirming, as `PaymentReview.tsx` does. On reload, offer "Check this approval", which retries the confirm with the same key.
- No `GET /api/drafts/{id}`: the owner dropped it. Retrying the confirm with the saved key is enough.
- **Tests:** browser smoke test that drops the confirm response, reloads, retries and checks there is one event. A backend test that confirming twice with the same key returns the same event (exists; check it covers merchandise).
- **Exit:** the smoke test passes with one event.

### 0.4 Audit store (A builds, B wires in, wave 2)

- Migration `006_interpretations.sql`: `interpretations` and `questions` tables as listed in the plan, with tenant row-level security and grants, and their own constraint tests.
- The entry and question routes store the words before calling the model, then the outcome, including failures. The gateway hands back the raw reply text so it can be stored.
- Retention: raw model output kept 180 days. A `manage.py` command deletes older rows. Documented in the README.
- **Tests:** another shop cannot read the rows. A failed extraction leaves a row with the words. The SQLite log contains no source text.
- **Exit:** for one entry, one failed entry and one question, a single SQL query shows the words, mode, model, prompt hash, raw output, result and evidence.

### 0.5 Separate product Ask from the experiment (C, wave 1)

- Move product code to `qwiklog/reporting/` (metric registry, SQL builder and validator, answer renderer, period parser) and `qwiklog/ask/` (product questions). `research/` keeps the experiment arms and a frozen copy of what they use.
- `/api/ask` stops accepting `arm`. The experiment runs only from `python -m research.pilot`. No route for it unless the owner asks.
- Move the product question tests with the code. No behaviour change.
- **Exit:** pilot output has the SHA-256 in section 1, and all tests pass.

### 0.6 Gateway hardening (B, after 0.7)

- Store the shop and actor with each reservation. Per-shop daily token allowance and per-actor request rate, alongside the per-model limits.
- A separate research and evaluation budget, so an experiment or evaluation run cannot use up product quota.
- An entry or question call without a shop is refused.
- `GET /api/ready` checks the database, the gateway store and the continuation key. `/api/health` stays liveness only.
- **Tests:** a shop over its allowance gets a clear refusal while another shop still works. A viewer is refused on `/api/ask`, `/api/drafts` and `/api/transcribe`. The research budget running out does not block entries. `/api/ready` fails when the database is down.
- **Exit:** those tests pass.

### 0.7 Groq onboarding and measurement (B, wave 2; owner does the console checks)

- **Owner, in the Groq console:** whether limits are counted per model, the data-use terms and Data Controls page, and any separate input and output token limits.
- **Live run** of about 30 entries and 30 questions (roughly 30,000 tokens, about 15% of one day). Save every reply as a recorded reply for tests and Track E.
- Reserve estimated input tokens (not bytes) plus a measured output cap with a margin.
- Make `qwen/qwen3.8-27b` the code default.
- Found while testing (30 November 2026): a call that fails with no usage count keeps its whole reservation for the minute. After one Groq error, the retry the message suggests is refused as "quota is busy". Decide with the calibration what a failed call should hold.
- Finish ADR 001.
- **Exit:** eight typical entries in one minute are accepted (stubbed test of the reservation arithmetic, and one live check). A 4,000-character Roman Urdu entry and a long Urdu-script entry are not refused as oversize. ADR 001 is marked final.

### 0.8 Shop provisioning without demo data (A, wave 1)

- `manage.py create-shop` makes a shop and an owner token, with no products, parties or opening cash, and prints the token once. `seed-demo` keeps today's fixture. No default token anywhere.
- Update `ops/Makefile` (`init-db`, `shop-token`), the README and the system test fixtures.
- **Tests:** a new shop has an empty catalogue and zero cash. Seeding without a token set fails with a clear message. Running it twice does not duplicate anything.
- **Exit:** those tests pass, and the README walkthrough works from a fresh database.

### 0.9 Fix the live Groq path (B, wave 2)

- **Credit:** "udhaar", "ادھار" and "on credit" mean zero cash paid. Strengthen the prompt, plus a Python check that flags a draft whose words say credit but whose payment is blank.
- **Price:** a sale with no stated price takes the catalogue price, marked "from catalogue" on the card (new line field, shared with C).
- **Point of view:** the prompt says the shopkeeper is speaking. "Aslam ne 3 packet chai liye" is a sale.
- **Number words:** "دس", "do" and "آدھا" as quantities are converted, not rejected.
- **Cash sale with no amount:** Python fills paid with the total. The model never computes it.
- **Questions:** if the model returns no period, the code takes it from the original words ("abhi", "aaj", "now"), and asks only when the two truly conflict.
- Every failing sentence becomes a regression test and a Track E development case (`evals/entry/`, `evals/ask/`).
- **Exit:** in tests and live, the udhaar sale records zero cash paid, "Aslam ne 3 packet chai liye" is a sale, and "Aslam se abhi kitne paise lene hain?" answers without asking for the period.

### 0.10 Retire offline mode (B with C, wave 3)

- Delete `capture/offline.py`, the product's rule-based question interpreter and `_offline_balance`, and the capture and question mode settings.
- Convert offline tests, including the system workflow tests, to stubbed replies.
- With no key or an unusable key, entry and questions fail with a clear error. Remove "manual entry" wording from errors.
- Update the README, `.env.example` and the fallback register.
- **Exit:** a search finds no product import of the offline rules. Tests pass with Groq blocked. With the key removed, entry and questions return a clear error and nothing is posted.

## 5a. Test suite

At close: 358 backend tests, 3 web tests, 17 browser tests and the research pilot. After pull request 15: 387, 3 and 18. None calls Groq.

| Layer | Where | What it proves | Model |
| --- | --- | --- | --- |
| Module and database tests | `tests/capture`, `tests/ledger`, `tests/platform`, `tests/ask`, `tests/research` | Rules, constraints, tenant isolation, gateway quotas | Stubbed |
| HTTP workflow tests | `tests/system` | Shop workflows through the public API on real PostgreSQL, the audit store | Stubbed |
| Phase 0 acceptance | `tests/system/test_phase0_acceptance.py` | The tasks' required behaviour, written before the code | Hand-written replies |
| Amounts said in words (after close) | `tests/capture/test_numbers.py`, `tests/system/test_number_reader.py` | Spoken amounts are offered, never filled or posted unconfirmed | Stubbed |
| Review findings | `tests/capture/test_review_findings.py`, `tests/ledger/test_filled_values.py` | The ten defects found at review stay fixed | Hand-written replies |
| Recorded live replies | `tests/evals`, `evals/replies` | The code does not score worse on what the model really replied | Saved replies |
| Suite safety | `tests/conftest.py`, `tests/platform/test_suite_safety.py` | No test can reach Groq or use `.env` model settings | None |
| Web unit tests | `apps/web/tests` | Money parsing and request handling | None |
| Browser, real stack | `apps/web/e2e/ledger.spec.mjs`, `phase0.spec.mjs` | What a shopkeeper does, on the real API and database | `tests/replies.json` |
| Browser, forced failures | `apps/web/e2e/payment-retry.spec.mjs`, `clarification.spec.mjs` | Lost responses and quota refusals, with a synthetic API | None |
| Research pilot | `research/pilot.py` against `research/results/dev-pilot-1-offline.json` | Experiment output unchanged | None |
| Repository guards | `scripts/check_commits.sh` | Migrations append-only, single commit author | None |

CI blocks on any `pip-audit` finding and on `npm audit` findings of high severity or worse.

## 6. Exit checks (plan section 7, plus additions)

- [x] CI is green on a pull request: tests, build, pilot, lint, type check, dependency scan, browser tests, migration guard and co-author check. *Pull requests 1 to 11; the guards were shown to block bad changes.*
- [x] The partial-entry sentences keep every recognised field, with recorded replies. *Acceptance and browser tests.*
- [x] Live and in tests: the udhaar sale records zero cash paid, "Aslam ne 3 packet chai liye" is a sale, and "Aslam se abhi kitne paise lene hain?" answers without asking for the period. *Live runs of 1 December; `tests/evals`.*
- [x] No product code path uses the offline rule parser, and tests pass with outbound access to Groq blocked. *`tests/research/test_frozen.py`; 358 passed with the blocked-network command.*
- [x] With the key removed, entry and questions fail with a clear error and nothing substitutes for the model. *Live walkthrough and acceptance test.*
- [x] The lost-approval browser test passes, with one event.
- [x] Every entry and question, including failures, can be reconstructed from PostgreSQL. *`tests/system/test_audit.py`. Voice transcription is not covered (Phase 5).*
- [x] A viewer cannot spend model quota or run the experiment. A shop over its allowance gets a clear refusal.
- [x] The pilot output is unchanged after the package split. *Byte-identical, checked in CI on every pull request.*
- [x] ADR 001 is final, and eight entries in one minute are accepted. *Live: eight in 5.5 seconds.*
- [x] *(added)* `create-shop` makes an empty shop, and no default token remains.
- [x] *(added)* `/api/ready` reports an unreachable database.

## 7. Risks

| Risk | Effect | Mitigation |
| --- | --- | --- |
| Qwen is a preview model and may be withdrawn | Entry and questions stop working | No automatic switch (by design). ADR 001 names the replacement to test. Recorded replies keep tests working |
| The 0.7 live run is one author's sentences | Calibration fits our wording, not shopkeepers' | Track E adds a second reviewer. Re-measure in Phase 3 |
| Lower reservations let Groq refuse a call the gateway allowed | An occasional "quota busy" error | The gateway already records the real token count and honours Groq's reset headers |
| 0.5 changes pilot output by accident | Research results silently change | Byte-identical check against the saved SHA-256 in CI |
| Dependency scans fail on day one | CI red before any real change | Record existing findings once. Block only new high-severity findings |
| Private repository minutes run out | CI stops | Browser tests run only when the web or API changes. *Not built: every run does everything. About 92 of 2,000 minutes used by 1 December* |
| Many pull requests touch `main.py` | Merge conflicts | 0.5 merges first. Small pull requests, rebased before merging |

## 8. Owner decisions (30 November 2026)

1. **Only the owner uses the model.** A khata is the owner's book. In Phase 0, every route that calls the model (entry, questions, transcription) requires the owner role. Whether the viewer role (migration 005) is kept at all is decided with accounts in Phase 2.
2. **`GET /api/drafts/{id}` is dropped** from 0.3.
3. **The owner builds Phase 0 alone.** Streams are assigned after Phase 0.

## 9. Log

| Date | Task | Who | What happened | Checks run |
| --- | --- | --- | --- | --- |
| 30 Nov 2026 | Planning | Owner | Baseline run, plan checked against the code, task list proposed | Baseline in section 1 |
| 30 Nov 2026 | Planning | Owner | Decisions recorded (section 8). Order changed to one sequence | none |
| 30 Nov 2026 | 0.1 and test suite | Owner | Added `.env.example`, CI workflow, guards, ruff (error rules only), `pip-audit`, Playwright 1.65.1, suite safety rules, acceptance and browser tests. The two hand-run smoke scripts became Playwright specs with the same assertions. No product code changed | 268 backend passed, 17 expected failures. 10 browser tests (7 pass, 3 expected failures), twice. Web tests, build, types, lint, pilot, `pip-audit`, `npm audit`: clean. Every CI step rehearsed on a clean copy and a new PostgreSQL cluster. Guards shown to block edited, deleted and renamed migrations and a co-author line |
| 1 Dec 2026 | 0.1 | Owner | Pull request 1: CI green on GitHub (under 3 minutes) and merged. `actions/checkout`, `setup-node`, `upload-artifact` v7 and `setup-uv` v10.4.0 | 0.1 exit met |
| 1 Dec 2026 | 0.5 | Owner | Product questions moved to `qwiklog/ask/` and `qwiklog/reporting/`, with their own copies of the registry, SQL builder, language helpers and renderer. `/api/ask` no longer accepts `arm`. A test fails if `research/` imports product code. Until 0.10 the product's offline mode still calls `research.intent.analyze` | 270 passed, 16 expected failures, pilot output byte-identical |
| 1 Dec 2026 | 0.8 | Owner | `create-shop` and `seed-demo`. No default token anywhere. README, database guide and Makefile updated | See exit checks |
| 1 Dec 2026 | 0.2 | Owner | A failed phrase or number blanks its field and names it. Phrases are compared after normalising. No unit means the base unit | Partial-entry exit sentences pass in backend and browser tests |
| 1 Dec 2026 | 0.4 | Owner | Migration 006, `qwiklog/ai/audit.py`, `purge-audit`. Entry and question routes record words first, then the outcome. Gateways moved to `qwiklog/ai/` | `tests/system/test_audit.py`: reconstruction, failures, chains, isolation, write-once, no words in the SQLite log, retention |
| 1 Dec 2026 | 0.7 | Owner | **Found: every live call was being refused** (1,000 output tokens a minute on Qwen against a 1,024 cap). Gateway recalibrated, Qwen made the default, evaluation runner and 52 cases added, replies recorded, ADR 001 completed. Console checks for input-limit breakdown and Data Controls are the owner's | Live: 30 of 30 entries and 4,000-character entries accepted. Suite 306 passed. Eight-a-minute is checked live after 0.9 |
| 1 Dec 2026 | 0.9 | Owner | Entry and question prompts and code checks (`capture/words.py`), markers on the draft card, recorded-reply regression tests | Live: entries 26/30 exact with 0 wrong values (before: 11, 4), questions 22/22. Udhaar sale records zero cash, "chai liye" is a sale, "abhi" question answers. Eight live entries in 5.5 s all accepted (0.7 exit) |
| 1 Dec 2026 | 0.6 | Owner | Per-shop daily allowance, per-person rate, research budget, shop required on entry and question calls, owner-only model use, `GET /api/ready` | Tests: over-allowance shop refused while another works, research budget does not block entries, viewer refused (backend and browser), readiness names each broken part |
| 1 Dec 2026 | 0.3 | Owner | Checkpoint before confirming, locked card while unresolved, "Check this approval" after reload | Browser: lost reply, request never sent, refusal and another shop. One event each time |
| 1 Dec 2026 | 0.10 | Owner | Offline parser, rule question interpreter and mode settings removed. Tests use recorded replies. README, `.env.example` and fallback register updated | 336 backend and 15 browser tests, no expected failures left. Pilot unchanged. Live walkthrough on a fresh database matched every README figure, and with the key removed entry and questions returned a clear error |
| 1 Dec 2026 | Review | Owner | Code review of the phase diff (`0e1a4c3..a9b8f4b`) found 10 defects, 7 of them able to record or answer something wrong: a spelled part payment becoming the full total, digital payments booked as cash, a spoken price replaced by the catalogue price, a qualified period answered for the wrong dates, a stale cash total after edits, a sale price carried into a purchase, and follow-ups refused over capitals. All 10 fixed, each with a test | 358 backend and 17 browser tests. Saved-reply scores unchanged. Live browser pass on a throwaway database: purchase, udhaar sale, balance question and an Easypaisa sale, no page errors |
| 1 Dec 2026 | Close | Owner | Exit checks ticked here and in the plan. Section 19 updated | `main` CI green. 22 CI runs, all passed, about 68 of the free plan's 2,000 monthly minutes. All commits single-author |
| 1 Dec 2026 | Handover | Owner | Phase 0 documents moved to `docs/Phase 0 Docs/` and links updated. Wrote [Phase_0_Completion_Report.md](Phase_0_Completion_Report.md). Added one missed entry to the fallback register (currency word as a money question's unit) | 358 backend, 3 web and 17 browser tests, lint, types, build and pilot passed. Saved replies re-scored |
| 1 Dec 2026 | After close | Owner | Spoken amounts were shown wrong with no warning ("pachpan" as 50). Branch `phase-0/15-number-reader`: amounts without digits are offered by a second model call and never filled. [Results](../research/number-words-experiment.md) | 387 backend, 3 web and 18 browser tests; build and types pass; pilot records unchanged apart from timings; 11 live sentences. History: [Phase_0_Pipeline_Issues.md](Phase_0_Pipeline_Issues.md) |
| 1 Dec 2026 | After close | Owner | Merged through pull request 15 (`835cdb4`). Number reader re-tested on its final instructions before merge | CI green on the pull request and on `main`. 106 of 108 phrases |
| 1 Dec 2026 | Handover | Owner | Phase 0 documents brought up to `835cdb4`. Wrote [Phase_0_Handoff.md](Phase_0_Handoff.md). Documentation only | 387 backend tests and lint passed. Saved replies re-scored |

## 10. Left for the team

| Item | Why it is open |
| --- | --- |
| Read Groq's terms of use before real shop data | Not reviewed. The input limit (7,000 a minute) was confirmed and data retention set aside by the owner on 1 December |
| A second person reviews `evals/*/dev.jsonl`; write validation and test splits (Track E targets 60/40/40) | One unreviewed author wrote the 52 development cases |
| Re-test the model choice on a validation set (task 0.7) | There is no validation set yet |
| Regenerate `QWIKLOG_BUILD_PLAN.pdf` and `docs/guides/groq-workflows.pdf` | They predate Phase 0. The guide still describes offline behaviour |
| Teammates remove `QWIKLOG_CAPTURE_MODE` and `QWIKLOG_QUERY_MODE` from their `.env` | No longer read. Done in the owner's |
| Assign streams A, B and C | Owner's decision, after Phase 0 |
| Examine decisions 1 to 53 | Taken without the owner |
| Test the number reader on other sentence shapes (two items, payments, other word orders) | Only one shape was tried live |
| Decide how quantities said in words, "5 sau", and a completely dropped price are handled | Not covered by pull request 15 |
| Write ADR 004 before further Phase 3 work | The number reader was built without it |
