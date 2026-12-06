# New proposed cut-down plan: what is built, studied and written before submission

Written 6 December 2026. Governs the project until submission. Read it before any other phase plan. Facts about `main` were checked on 6 December 2026 (`main` at `0026e76`, `git log` and `gh pr list`).

## 1. What this plan is

This plan **supersedes the phase plans until submission**. The build plan (`QWIKLOG_BUILD_PLAN.md`) and each phase plan carry a banner that points here. The other plans are kept, not deleted: they come back after submission.

The project is research and development. The paper must be well done and the product must be credible and presentable. Long testing and anything that waits on a time blocker are dropped, except what the paper needs.

| Date | Owner decision |
| --- | --- |
| 6 Dec 2026 | Submission is close. The plan is ordered by dependency, not by days: how fast it goes is the team's business |
| 6 Dec 2026 | The research gate is cut. Run the plain, value and graph arms in **one** study and report whatever comes out. The graph question and the Roman Urdu question are both answered from that one run |
| 6 Dec 2026 | The product demo must show the Ask agent live |
| 6 Dec 2026 | Not selected for new work: the Phase 2 web sign-in pages and the rest of 3A and Phase 6. **Anything already built is kept**: the open PRs 56, 57, 58 and 59 are built with CI green and are reviewed and merged, not parked (owner, 6 December 2026: cut only what is left to build) |

State of `main` now (differs from the status page and build plan section 19, which the banners correct):

- **Task G done:** G1, G1.5 (PR 55), G2, G3, G4a and G4b (migration 011). G1 entry check done on 27 of 30 cases.
- **Phase 4:** steps 1 to 15 and 17 to 19 merged (PRs 27 to 29, 32 to 36, 38, 43 to 51). Left: 16 (validation and test sets), 20 (gate), 21 (switch `/api/ask`, mount the panel), 22 (remove old Ask).
- **Phase 2:** steps 1 to 6 merged (PRs 30, 52 to 54): credential type, accounts, sessions, sign-in endpoints, shops, members, invitations, API tokens; migrations 012 and 013.

## 2. What is kept, what is cut

| Item | Decision | Why |
| --- | --- | --- |
| The research study, section 3 (RU-ShopSQL, submission run) | **Kept** | The paper's results |
| Phase 4 step 21 (switch `/api/ask`, mount the Ask panel) | **Kept** | The demo shows Ask live |
| Phase 4 step 22 (remove old Ask) | **Kept, last, skip if out of time** | Cleanup only; the demo does not need it |
| Phase 4 step 20 (gate) | **Reduced**: one live run of 16 questions, section 4 | Development numbers for the paper's system section |
| The paper (R3, shrunk), section 5 | **Kept** | The deliverable |
| Phase 2 steps 7 to 29 | Cut until after submission | Web sign-in, catalogue and vocabulary are not in the demo path. Steps 1 to 6 are merged and stay |
| 3A steps A1 to A3 (PRs 56, 58, 59, built) | **Kept: review and merge** (59 is a draft that waits for its short live check L1) | Already built; CI green |
| 3A steps A4 to A15 | Cut until after submission | Not built |
| 3B (every kind by sentence) | Cut | Entry for sales and purchases is the demo's entry story |
| Voice capture (built in Phase 0: audio upload, Groq Whisper transcription, draft names its voice source) | **Kept in the product** | Already built. Never run against the real speech service: one recorded clip is tried live before the demo (owner's go-ahead) |
| Phase 5 steps (transcription record, review screen, voice corpus and evaluation) | Cut until after submission | Not built |
| Phase 6 steps 6.1 to 6.3 (PR 57, built: API and web images, one Compose file) | **Kept: review and merge**; the demo runs from it | Already built; CI green |
| Phase 6 steps 6.4 to 6.14 (backups, manifest, security review, Telegram) | Cut until after submission | Not built |
| Track E work beyond what the study and the Ask run use | Cut | Data for gates that are cut |
| Phase 4 step 16 (validation and test sets) | Cut | No threshold is enforced |
| G1 cases 28 to 30 | Cut | 27 of 30 meets the merge rule |
| R0: R0.0, R0.6 to R0.8, ADR 005 supervisor meeting | Cut | The gate is gone; the study reports what it finds |
| R1: validation split, 48 families, four forms, six authoring waves, the CI freeze step | Cut (24 families, two forms, a local freeze) | Time |
| R2: repeat subset and optional ablation | Cut | Time and quota |
| R3: release bundle beyond the results folder | Cut | Time |

## 3. The study ("RU-ShopSQL, submission run")

Question: does a graph of paths beat matching names alone for a text-to-SQL model on shop questions, and does Roman Urdu cost accuracy against English? Arms: **plain, value, graph** (no oracle arm). All code is new, in `research/study/` and `research/db/` at the repository root, reading the frozen `qwiklog/research/` and never editing it. The contracts come from `research-r0-r3.md`, shrunk. Import rule (R0 section 1): `research/study/` may import `qwiklog.ai.gateway`, `qwiklog.errors` and, read-only, the frozen `qwiklog.research` modules.

| Step | Goal |
| --- | --- |
| S1 | Safety-only SQL guard |
| S2 | Research database and its tenant test |
| S3 | The benchmark: 24 families, 48 utterances |
| S4 | The three arms |
| S5 | Scorer and its self-test; error classes |
| S6 | Paced, resumable runner; the live run |
| S7 | Statistics and tables |
| S8 | Freeze |

**S1 guard.** Files: `research/study/guard.py`, `tests/research/test_study_guard.py`.
- Contract: copy (do not import) `services/api/qwiklog/ask/sqlguard.py` and widen it per R0.1: `check(sql, *, relations, dialect="postgres") -> str` returns the SQL with `LIMIT 201` or raises `Rejected(reason)`. One SELECT or set operation; joins, CTEs and window functions allowed; writes, `INTO`, `COPY`, `SET`, locks, `EXPLAIN` and relations outside the list rejected; AND and OR are connectors, not functions. No shop predicate is looked for; the database binds the shop (S2). The frozen-package rule and the CI step "Research pilot is unchanged" stay untouched.
- Offline test: accepts plain reads with AND, OR, CTEs, windows and joins; rejects the lab's attack statements.
- Exit check: `.venv/bin/python -m pytest tests/research/test_study_guard.py`.

**S2 research database.** Files: `research/db/create.py`, `tests/research/test_research_db.py`.
- Contract (R0.5): `python -m research.db.create --name qwiklog_research` makes a new database, applies the migrations (schema only), makes `qwiklog_research_reader` (NOLOGIN, SELECT on the fact tables and `report_*` views, in that database only) and loads the Ask fixture shop built by `evals/ask/fixture/seed.py` (two shops). It refuses the name `qwiklog`. Queries run as `SET LOCAL ROLE qwiklog_research_reader`, READ ONLY, `statement_timeout = '3s'`, `app.shop_id` set by the runner. Row-level security binds the tenant, never a predicate the model writes.
- Offline test (needs the local PostgreSQL, no model): the reader sees no other shop's row, including for `WHERE ... OR 1=1`, a `UNION` over another shop and a subquery; the role cannot write or read outside its list.
- Exit check: `.venv/bin/python -m pytest tests/research/test_research_db.py`.

**S3 benchmark.** Files: `research/benchmark/submission.jsonl`, `research/study/manifest.py` (loader), `tests/research/test_submission_manifest.py`.
- Contract: **24 families** (the size the fallback register already declares), each in **Roman Urdu and English** (2 forms) = **48 utterances**. Urdu script and code-mixed forms are cut and named as a limitation. Start from the questions in `evals/ask/dev.jsonl` whose gold values already exist on the fixture shop (`evals/ask/fixture/gold.py`). **At least 10 families must need two or more joins or a grain trap** (R0.5 examples: "Aslam ki aakhri payment kis bill par lagi?"; credit bills counted as sales, not purchases; a supplier's due after a return; sales net of returns by customer), so the graph question has something to show. Gold is a figure checked against `gold.py` or against hand receipt arithmetic. One person authors; a second person checks the meaning of each utterance blind (without seeing the gold). No adjudication rounds; a disagreement is rewritten by the author and noted in the file. The loader validates the counts (24 families, 2 forms, 48 utterances, at least 10 hard families, no duplicate intent).
- Exit check: `.venv/bin/python -m pytest tests/research/test_submission_manifest.py`.

**S4 arms.** Files: `research/study/arms.py`, `research/study/registry.py`, `tests/research/test_study_arms.py`.
- Contract (R0.3): `build(question, as_of, arm, catalog) -> {"instructions", "prompt", "arm_inputs"}`. **Plain:** question, compact schema, keys, all metric definitions, the shop's calendar. **Value:** plain plus ranked entity candidates (the frozen `qwiklog.research.intent._rank`: a registered exception, section 8). **Graph:** value plus a path menu computed from the candidates and a study registry over the fixture schema alone, listing every measure's path per candidate (steps, keys, cardinality, role, grain). `intent.analyze` is never called. Temperature 0, no solved examples, one attempt.
- Offline test: value and graph carry byte-identical candidates; plain has none; no prompt names the measure unless the question's words do; `intent.analyze` is not imported.
- Exit check: `.venv/bin/python -m pytest tests/research/test_study_arms.py tests/research/test_frozen.py`.

**S5 scorer and error classes.** Files: `research/study/score.py`, `research/study/mutants.py`, `tests/research/test_study_score.py`.
- Contract (R0.2): success is the **executed result against the gold figures** (value, unit, entity, row count), never the SQL text; an equivalent query passes. A refused call (`not_attempted`) is never counted wrong. The **mutant self-test stays**: each single-defect variant of a gold SQL (wrong date bound, wrong entity, wrong role, duplicated join, wrong sign, wrong unit) must score wrong, and every gold SQL must score right. This is the paper's validity evidence (feedback S11). One reviewer gives each wrong answer one of R0.7's six classes (language understanding, entity linking, measure, date, join or grain, SQL form; the first wrong decision in that order). A second person checks a random 25% and the agreement is reported.
- Offline test: gold replays 24 of 24; every mutant is caught.
- Exit check: `python -m research.study.score --selftest` prints "gold 24/24, mutants caught n/n".

**S6 runner and the live run.** Files: `research/study/run.py`, `tests/research/test_study_run.py`.
- Contract (R0.4): `python -m research.study.run --manifest research/benchmark/submission.jsonl --arms plain value graph --model openai/gpt-oss-120b --out research/results/submission --max-tokens-today 190000`. One utterance with all its arms runs together. A 429 waits the stated `Retry-After`; a longer wait stops cleanly with "resume after <time>"; a refused call is `not_attempted`, never wrong. No switch to another model. Output `predictions.jsonl` (append only, resumable) and `run.json`.
- Model: **`openai/gpt-oss-120b`**. It is in `gateway.MODELS` and no product role uses it now that 3A is cut (the Ask roles default to `gpt-oss-20b`), so there is no qualification step. A **5-call smoke runs first**.
- Spend: 144 generations (48 utterances, 3 arms) at about 1,500 tokens is about 220,000 tokens. It is above one account's 190,000 research counter, so when a quota limit is hit the run resumes at once on another Groq account key in `.env` (CLAUDE.md, "Several Groq accounts"); it stops only when every account is exhausted. **Needs the owner's go-ahead.**
- Offline test: stubbed gateway; a 429 then success writes one `ok`; a stopped run resumes without repeats. Exit check: `.venv/bin/python -m pytest tests/research/test_study_run.py`.

**S7 statistics and tables.** Files: `research/study/stats.py`, `research/study/metrics.py`, `research/study/report.py`, their tests.
- Contract (R2.4, R2.5): `mcnemar_exact(b, c)` (exact two-sided binomial), `bootstrap_diff` (resamples whole families), harm metrics (silently wrong, coverage, tokens, latency). One command regenerates every table: `python -m research.study.report --run research/results/submission --out research/results/submission/tables`, from saved predictions and labels only.
- **Primary comparisons:** graph against value (all 48 utterances); value against plain, and English against Roman Urdu (the Roman Urdu question). With 24 families the sample is small: report descriptively with numerators and denominators, and **label inconclusive results as inconclusive**.
- Exit check: the tests pass and the command twice gives byte-identical tables.

**S8 freeze.** Files: `research/study/freeze.py`, `research/results/freeze.json`.
- Contract: `--write` records sha256 of the study files, the manifest, the prompts, the model id and caps; `--check` verifies them. Git tag `research-freeze-1` is made **before the live run**. No CI step. Exit check: `--check` passes before the run starts.

## 4. Product: Ask live

- **Step 21** (Phase 4 plan, section 16): `POST /api/ask` calls `ask.service.answer`; `AskInput` is the request model; `AskPanel` replaces `Questions.tsx`; the e2e test and the system tests that call `/api/ask` are updated with the scripted agent. Exit check: tests pass, and "Aslam se abhi kitne paise lene hain?" answers in the browser against the real backend; a viewer token gets 403. The demo opens the shop with the existing token page: the sign-in, session, shop, member and API-token endpoints (Phase 2 steps 1 to 6) are built and stay, but their web pages (steps 8 and 9) are not built. The old Ask is not compared with the new one (the 25,000-token legacy baseline of step 21 is dropped; question 5).
- **Step 22:** remove the old Ask and its word lists (`ask/questions.py`, `reporting/language.py`, the `reporting/` package, the `question` role). Do it last. If time runs out, skip it and say so in the paper's limitations and the register.
- **Reduced step 20:** one live run of **16 development questions** from `evals/ask/dev.jsonl` on `openai/gpt-oss-20b` (about 10,000 to 12,500 tokens each, about 180,000 in all, inside one model's 200,000 a day), plus the hostile set already recorded. Reported as **development numbers; no threshold is enforced** and no model comparison is run. It uses another model's allowance, so it can run the same day as the study. The research counter is one counter for every model, so set it to the day's sum. Needs the owner's go-ahead.

## 5. The paper

R3 shrunk. Sections as R3 lists: problem and setting (kiryana bookkeeping, Roman Urdu); system; method; benchmark construction and validation; results; error analysis with bookkeeping consequences (PKR and who is affected); threats and limitations; related work.
- **System section:** the product as built (the entry graph, the ledger, the Ask agent of ADR 006), not the study's arms.
- **Method:** the three arms, the scorer, the mutant self-test, the freeze.
- **Threats to validity:** synthetic shop; 24 families; two forms (Urdu script and code-mixed cut); one model; team-authored questions; single-reviewer classification with a 25% second check; no second data snapshot; the value arm's code retrieval; the word-list exceptions of section 8; the Ask run is development numbers only.
- **Related work:** CHESS, SchemaGraphSQL and DCG-SQL, plus a fresh search on Roman Urdu, code-mixed and low-resource text-to-SQL. A person opens and reads every citation before it is used.
- **Supervisor:** sign-off before submission.

## 6. Order of work

Ordered by what depends on what, not by days. Work in different rows of one track, and in different tracks, can run in parallel; within a track, a row waits for the rows it names. Streams: A ledger and platform, B language and AI, C web, evaluation and research.

| # | Work | Waits for | Stream |
| --- | --- | --- | --- |
| 1 | Review and merge the built PRs 56, 58 and 57 (Compose) | nothing | any |
| 2 | PR 59's live check L1, then merge | 1 (it builds on 56 and 58), owner's go-ahead | B |
| 3 | S1 guard | nothing | A |
| 4 | S2 research database and tenant test | 3 | A |
| 5 | S3 benchmark authoring, then the blind meaning check | nothing (gold comes from the fixture shop) | C, then a second reader |
| 6 | S4 arms | 4, 5 (the schema and the manifest format) | C |
| 7 | S5 scorer and mutant self-test; S6 runner | 4, 6 | C |
| 8 | S7 stats and tables code | the S5 output format | A |
| 9 | S8 freeze and tag | 5 to 8 | A |
| 10 | Smoke (5 calls), then the study run | 9, owner's go-ahead | C |
| 11 | Error classification and the 25% check | 10 | B, a second reader |
| 12 | Tables regenerated by one command | 8, 11 | A |
| 13 | Ask step 21 (switch `/api/ask`, mount `AskPanel`) | nothing | B (backend), C (web) |
| 14 | Ask 16-question run | 13, owner's go-ahead | B |
| 15 | Ask step 22 (remove old Ask) | 13; last, skipped if time runs out | B |
| 16 | One voice clip live | 1 (Compose), owner's go-ahead | B |
| 17 | Final demo from the Compose stack: typed entry, voice entry, Ask live | 1, 13, 16 | any |
| 18 | Paper: introduction, related work, system section | nothing; start at once | any |
| 19 | Paper: method and benchmark | 5, 6 | C |
| 20 | Paper: results, error analysis, threats and limitations | 12, 14 | C |

If every account is exhausted before the study run finishes and the paper must be finished, report what finished: `not_attempted` calls are listed, never scored wrong.

## 7. Live spend

Every run needs the owner's go-ahead. Tests and CI never call Groq.

| Run | Tokens | Model | When |
| --- | --- | --- | --- |
| PR 59 check L1: 108 number phrases, full lists then script lists | about 24,000 | Qwen | Before merging PR 59 |
| Voice: one recorded clip through transcription and entry | a few thousand chat tokens and under a minute of audio | Whisper turbo, Qwen | Before the demo |
| Smoke: 5 calls | about 7,500 | `openai/gpt-oss-120b` | After S8 (freeze), before the study |
| Study: 144 generations | about 220,000 | `openai/gpt-oss-120b` | After the smoke; switches to the next account on a quota limit; counter raised to 190,000 per account |
| Ask: 16 dev questions | about 180,000 | `openai/gpt-oss-20b` | After step 21; independent of the study (another model's allowance) |

## 8. Fallbacks

**Switching Groq accounts during a live run** (owner, 6 December 2026; rule in `CLAUDE.md`). *Trigger:* a live evaluation or study run hits a quota limit (a Groq 429 for the day, or the local research counter). *What happens:* the run is resumed on another Groq account key from `.env`, whatever it is named, with its own gateway store, and the same model and settings. Saved cases are skipped. *Why:* the team holds several free accounts, and a run should not wait for an allowance to renew. It touches the people running evaluations only: the product's gateway does not switch keys, and no run switches models.

No new fallback is added by this plan. In the register (build plan section 3):

| Item | Status |
| --- | --- |
| The study shrinks to 24 families | **Now the plan, not a fallback** (owner, 6 Dec 2026). The register row says so |
| Value-arm code retrieval (`qwiklog/research/intent.py`) | Stays a registered exception: it is the treatment studied, frozen and product-isolated |
| Word lists `capture/words.py` and `capture/vocab.py` | Stay past submission, because 3B and Phase 2 are cut. Kept rule-1 exceptions; **named in the paper's limitations** |
| `qwiklog/units.py` | Does not exist on `main` (Phase 3 B2 is not built); nothing to name |
| `ask/questions.py` and `reporting/language.py` word lists | Removed by step 22. If step 22 is skipped they stay and are named in the limitations |
| Register rows for cut steps (Phase 2 steps 20 to 28, 3A, 3B, Phase 6) | Not in force until those steps are built |
| A refused call (quota) | Not a fallback: it waits and is recorded `not_attempted` |

## 9. Questions for the owner

1. Merge the built PRs 56, 57 and 58 after review, and 59 after its live check L1.
2. The go-ahead for the five live runs in section 7, and the research counter set to 190,000 (and to the sum when the study and the Ask run share a day).
3. Who checks the benchmark's meaning (blind) and the 25% classification check? Both need a Roman Urdu reader.
4. Step 21 normally waits for the gate and a comparison with the old Ask. This plan drops both because Ask must show live. Confirm.
