# Plan: the research track, R0 to R3 (build plan section 14)

> **Replaced for submission (owner, 6 December 2026).** The [submission plan](../../../NEW_PROPOSED_CUT_DOWN_PLAN.md) governs until submission. The research gate is cut: plain, value and graph arms run in one study (24 families, Roman Urdu and English, no oracle arm) on `openai/gpt-oss-120b`. R0.0, R0.6 to R0.8, ADR 005, the validation split, four forms, six authoring waves, the CI freeze step, the repeat subset, the ablation and the release bundle are cut until after submission. The contracts of R0.1 to R0.5, R2.4 and R2.5 are reused, shrunk, in the submission plan. This plan is kept for after submission.

Written 5 December 2026 for the approved build plan. It details section 14 and changes nothing in it. Where the plan is wrong or cannot be done on the code, the item is under "Questions for the owner" or "Found on the code". Streams are from section 4: every step here is **Stream C** unless it says otherwise.

## 1. Summary

The paper asks one question: does giving a text-to-SQL model a map that links shop words, business measures and ledger records (the "graph") beat giving it the matching names alone (the "value-aware" arm), mainly on Roman Urdu? Example: Aslam's shop asks "Aslam ki aakhri payment kis bill par lagi?". The model must pick Aslam (not Islam), pick the payments, join them to the bill, and not count Noor the supplier's payments or sugar and milk lines twice. Before weeks of question writing, **R0** repairs the test harness, runs a small live check on development data and asks: do the errors a model makes involve joins and grain at all, and does a hand-made correct path fix them? The stopping rule for that is written and committed **before any result**. The answer, agreed with the supervisor, picks the study: keep the graph question on harder base-table questions (option A), or study what helps Roman Urdu (option C). **R1** builds the benchmark, **R2** runs it once, frozen, over several days of free quota and analyses it, and **R3** writes the paper.

Three notes that govern everything below:

1. **The product's Ask is not the research arms.** The product's Ask is an agent with fixed tools (ADR 006). The study compares text-to-SQL arms on fixed inputs. The paper's system section describes the product as built.
2. **Research SQL runs only on a synthetic research database**, a separate PostgreSQL database with its own role, and the tenant is bound by row-level security and a session setting, never by a predicate the model writes (R0.5). `qwiklog_ask_reader`, the `ask` views of migration 010 and the shared development database are never widened for the study.
3. **`qwiklog/research/` stays frozen.** Its files, `research/fixtures.py`, `research/manifest.py`, `research/pilot.py` and `research/results/dev-pilot-1-offline.json` do not change. The CI step "Research pilot is unchanged" keeps passing. The repaired harness is new code in `research/study/` and `research/db/` that reads the frozen pieces and never edits them. **Import rule (one sentence, used by R0.1 and R0.3):** `research/study/` may import `qwiklog.ai.gateway`, `qwiklog.errors` and, read-only, the frozen `qwiklog.research` modules, and nothing else from `qwiklog`. This keeps "product code must not change research results" (build plan section 3) true while R0 repairs what the plan lists.

## 2. What exists, checked on the code (5 December 2026)

| Piece | Where | Fact |
| --- | --- | --- |
| Three arms | `services/api/qwiklog/research/__init__.py`, `generation.py` | `prompt_for` gives plain: question, schema, keys, metrics, today. Value adds `candidates`. Graph adds `paths` |
| Rules decide success | `research/__init__.py` `prepare` | The rule interpreter `intent.analyze` makes a `spec`. If its status is `clarify` or `unsupported`, the answer is forced to that whatever the model said (`validator_override`). Otherwise `sql.validate` rebuilds the one expected query from the spec and rejects any SQL whose token signature differs |
| Measure hint for graph only | `registry.paths_for(metric, candidates)` | The graph's `paths` are computed from the metric the rules chose. Plain and value never see it |
| No joins | `sql.py` | `build_query` makes one single-table `SELECT COALESCE(SUM(col),0)`; `_signature` rejects anything else. `DIMENSION_EDGES` holds three one-step edges |
| Equivalent SQL rejected | `sql._signature` | Token comparison with `AND` order ignored; an equal query written another way fails |
| No pacing | `generation.generate` | A 429 becomes `GenerationError` and a failed attempt (README: "quota denials count as failed attempts") |
| JSON mode | `generation.generate` | `{"type": "json_object"}`, 512 output tokens, role `research` |
| Fixtures | `research/fixtures.py` | 14 receipts in two SQLite projections (`base`, `changed`); gold SQL is checked against receipt arithmetic (`EXPECTED`) before any generation |
| Manifest | `research/manifest.py` | 12 development families (3 stock, 3 sales, 2 balance, 2 ambiguous, 1 partial, 1 unsupported) in four forms; as-of 27 November 2026; 144 generations |
| Pilot compare | `research/pilot.py` `compare` | Checks the displayed text and the SQL string by regex (`sum(column)`, `from relation where`): the scorer also reads SQL text |
| CI | `.github/workflows/ci.yml` | "Research pilot is unchanged": `python -m research.pilot | diff research/results/dev-pilot-1-offline.json -` |
| Frozen test | `tests/research/test_frozen.py` | `glob("*.py")` of `qwiklog/research/` (not recursive): it may import only `ai.gateway` and `errors`. Nothing outside it imports `research` |
| Gateway | `ai/gateway.py` | `MODELS` holds three models (Qwen, `gpt-oss-20b`, `gpt-oss-120b`). `ROLES` has `research`. `completion(role, instruction, text, response_format, output_tokens)`. The research role is charged to `QWIKLOG_RESEARCH_DAILY_TOKENS` (default 50,000) whatever the model. `REASONING_ROOM` has no `research` entry |
| Other `research/` files | `number_words*.py`, `number_reader_eval.py`, `probes/` | The number-word experiment and the review-model probe. Not part of the study; they stay |
| Ask lab | `evals/ask/lab/` (untracked in the working tree on 5 December, with `README_TRACKED.md` and `runs/` but no `shop.json`; Track E E7 / Phase 4 step 1 commits it in week 1) | A PostgreSQL synthetic shop (39 entries, two shops), `views.sql` (the prototype of migration 010), `tools.guard` (sqlglot 30.37.0, `exp.Connector` skipped), questions S01 to S08 |

### Found on the code

1. **The 12 development families cannot show a join or grain error.** All are single-table scalars with one-edge paths. Run alone, R0's stopping rule would fire by construction ("errors are rarely join or grain errors"). R0 therefore needs a small **path probe set** (step R0.5). See question 2.
2. **The research role has no reasoning room.** On `gpt-oss` models the reply limit includes reasoning (`REASONING_ROOM`: 350 for entry, numbers, review, question). `generation.OUTPUT_TOKENS = 512` has none. The study sets its own cap (512 plus 350) in its call site and does not touch the gateway table.
3. **Every model in `MODELS` is a product model.** Qwen (entry read, numbers, Ask reply), `gpt-oss-20b` (Ask agent, 3.1 step 5) and `gpt-oss-120b` (3.1 step 4, Ask reference). The plan's "a model the product is not using" needs a fourth model added to `MODELS` (step R0.0).
4. The one-line CI check would fail if R0 edited the frozen files. Hence the new package (section 1, note 3).

## 3. R0's research model, named

The product uses all three gateway models, and Qwen is a preview model (R2: "do not freeze the study on a preview model"). **Recommendation: `openai/gpt-oss-safeguard-20b`**, the unused text model on the second account (build plan section 3). It is a gpt-oss-20b variant, so it takes the same strict JSON mode and reasoning setting, it has its own daily allowance (the account's published ceiling is 200,000 tokens a day for the other free text models; the owner confirms this model's figure on the console), and no product role uses it, so a multi-day study run does not compete with the Ask gate or 3A. Its weakness is unknown: it is tuned for policy classification, not SQL. **R0.0 qualifies it with a fixed test before anything else.** If it fails, the fallback choice is `openai/gpt-oss-120b` on days with no product run on it, and R2 moves to the 24-family plan if days cannot be found. `allam-2-7b` is not an option: it scored 0 of 14 entry shapes (ADR 001).

Qualification (written now, run in R0.0): 20 generations (5 development prompts, plain and value, twice) in strict schema mode named `candidate`.

| Pass if | Limit |
| --- | --- |
| Valid candidate JSON | at least 18 of 20 |
| Replies that are a tool call, or cut off at the limit | at most 1 of 20 |
| Median tokens a generation, input plus output | at most 2,500 |
| The console shows the model's daily allowance separate from the other models' | yes |

If the model fails the table or Groq lists it as preview when R0 starts, the choice goes to the owner with the numbers.

## 4. Entry conditions and hand-offs

| Needs | State |
| --- | --- |
| Phase 0 (frozen research code, pilot in CI) | Met |
| Second Groq account key and its own gateway store file | Met (used by evaluation runs) |
| G2 merged (a model per role; `ROLE_DEFAULT` is created there, empty) | Wanted for live runs (week 2). The research role may set `QWIKLOG_GROQ_MODEL_RESEARCH` for the study: task G's ban on per-role model settings is lifted for research runs only. Until G2 merges, R0 sets `QWIKLOG_GROQ_MODEL` in the study's own process, as `research/probes/review_models.py` does |
| `openai/gpt-oss-safeguard-20b` in `gateway.MODELS` | A one-line change to a shared product file: G2 (Stream B, week 2) includes the `MODELS` line, or it is sent as its own small reviewed pull request (R0.0) |
| Phase 4 merged (migration 010, and the Ask fixture shop ported into `evals/ask/fixture/` by Track E E7) | Needed for **R1** only (the plan: R1 follows Phase 4). R0 uses the lab copy in `evals/ask/lab/` (committed in week 1) |
| `sqlglot` pinned in `services/api/pyproject.toml` | Phase 4 step 11 pins it for the product (30.37.0 in the lab). Whichever of step 11 and R0.1 merges first adds the pin; the other reuses it. Both change `uv.lock`, so rebase on it |

**When (first four weeks, Stream C; build plan section 4).** Week 2: R0.0 (live, about 30,000 tokens, second in the day order of section 10). Week 4: R0.1 to R0.4, beside Track E E5 and Phase 4 step 15. R0.5 and R0.6 follow once the Ask fixture shop exists; R0.6 is position 7 in the day order of section 10.

**Hands over.** R0 hands the supervisor a one-page decision and ADR 005. R1 hands a frozen benchmark and a tag. R2 hands the numbers. R3 hands the paper and the release bundle. Track E (`track-e-evaluation.md`, which governs the data formats and split file names) shares the Ask fixture shop with R0.5 and R1.

## 5. R0: harness repair and headroom check

### Order of work

| Step | Goal |
| --- | --- |
| R0.0 | Qualify the research model |
| R0.1 | A safety-only SQL guard (widened for joins) |
| R0.2 | Score outputs offline against gold, with a scorer self-test |
| R0.3 | Arms with equal information, plus the oracle-path arm |
| R0.4 | A paced, resumable runner that logs "not attempted" |
| R0.5 | The synthetic research database and the path probe set |
| R0.6 | Commit the stopping rule, then run the headroom check |
| R0.7 | Classify every error (two reviewers) and apply the rule |
| R0.8 | Decide with the supervisor; write ADR 005 |

#### R0.0 Qualify the research model (no study code; about 30,000 tokens)

- **Files:** `research/study/qualify.py` (new, about 80 lines). One-line `gateway.MODELS` addition (Stream B's pull request or its own). Result file `research/results/r0-qualification.jsonl`.
- **Contract:** `python -m research.study.qualify --model openai/gpt-oss-safeguard-20b --out research/results/r0-qualification.jsonl`. Sends the 20 prompts of section 3 through `gateway.completion("research", ...)` with `{"type": "json_schema", "json_schema": {"name": "candidate", "strict": true, "schema": CANDIDATE}}`, output cap 512 plus 350. `CANDIDATE` has `action` (enum `query`, `partial`, `clarify`, `unsupported`), `sql` (string or null as `anyOf`), `params` (array of `{name, value}` objects, because a strict schema cannot hold open keys). One line per call: model, tokens, `finish_reason`, valid, tool-call flag. Prints the pass table.
- **Tests:** `tests/research/test_qualify.py`: recorded replies (valid, cut off, tool call) give the right table; no network.
- **Exit check:** the command passes the table on the second account, and the owner has read the model's daily allowance on the console. Records the model in ADR 005.
- **Owner stream:** C, plus B for the `MODELS` line. **Depends on:** the owner's go-ahead for the live calls.

#### R0.1 A safety-only SQL guard (task 1, first half)

- **Goal:** the guard keeps only safety, so a correct query on words the rules do not know is not rejected.
- **Files:** `research/study/guard.py` (new, about 120 lines; ported from `evals/ask/lab/tools.guard`, copied, not imported, because of the import rule in section 1); `tests/research/test_study_guard.py`.
- **Contract:** `check(sql: str, *, relations: set[str], dialect: str = "postgres") -> str` returns the checked SQL (with `LIMIT 201` added) or raises `Rejected(reason)`. Accepts one `SELECT` or set operation; rejects any write, `INTO`, `COPY`, `SET`, lock, `EXPLAIN`, command node, a relation outside `relations` (CTE names allowed), a function outside a short allowed list (aggregates, `coalesce`, `round`, date truncation, window ranking, `string_agg`, `to_char`, `lower`), and a statement over 4,000 characters. **`exp.Connector` (AND, OR) is skipped as a connector, not checked as a function** (sqlglot 30 files it under `Func`; the lab's guard rejected every two-condition query until fixed). **The tenant is not bound by anything the model writes:** the guard does not look for a shop predicate, and the binding is row-level security plus the `app.shop_id` session setting that the runner sets (R0.5).
- **Tests:** accepts plain reads with AND, OR, CTEs, window functions and joins; rejects the lab's 27 attack statements (copied as data); a two-condition query passes. (The tenant test is in R0.5: a query ending in `OR 1=1` still sees only the bound shop.)
- **Exit check:** `.venv/bin/python -m pytest tests/research/test_study_guard.py`: all pass.
- **Owner stream:** C. **Depends on:** the `sqlglot` pin (section 4).

#### R0.2 Offline scoring against gold, and the scorer's self-test (task 1, second half)

- **Goal:** success is the executed result and a reviewer's label, not the rule parser's opinion.
- **Files:** `research/study/score.py` (new, about 220 lines), `research/study/mutants.py` (new, about 100 lines), `research/study/db.py` (a small adapter: SQLite for the frozen 12 families, PostgreSQL for the research database; `execute(conn, sql, params) -> list[dict]`), `tests/research/test_study_score.py`.
- **Contract:**
  - A saved prediction (one JSON line, written by the runner, R0.4): `{"id": "b1|ru|value|0", "family", "form", "arm", "repeat", "status": "ok" | "not_attempted" | "failed", "reason", "candidate": {"action", "sql", "params": [{"name","value"}]}, "usage", "latency_ms", "model", "prompt_sha256"}`.
  - `score(prediction, family, snapshots) -> {"action_ok": bool, "guard": "ok" | reason, "executed": {"base": rows, "changed": rows}, "result_match": {"base": bool, "changed": bool}, "evidence_match": bool | None, "auto": "match" | "mismatch" | "no_sql" | "rejected" | "not_attempted"}`. The result is compared with `family.gold[snapshot]` by value, unit, entity ID, row count and the evidence event IDs and dates, as `pilot.compare` does, **but never by SQL text**. Equivalent SQL passes.
  - Final success = `auto == "match"` on **both** snapshots **and** a reviewer's `semantic_ok == true` where a review exists (`research/results/<run>/review.jsonl`, rows `{id, reviewer, semantic_ok, error_class, secondary, minutes, note}`). A matching number cannot override a reviewer's semantic failure (`refinement/evaluation.md`).
  - `not_attempted` is never counted wrong; denominators list attempted and not attempted separately.
  - `mutants.py`: for a gold SQL, builds single-defect variants (wrong date bound, wrong entity, wrong role, duplicated join that multiplies a fact, wrong sign, wrong unit). The scorer self-test (feedback S11) requires each mutant to score `mismatch` on at least one snapshot, and the gold SQL itself to score `match` on every family.
- **Tests:** gold SQL replays score 12 of 12 families (both snapshots); every mutant is caught; an equivalent rewrite (a join in place of the `IN` subquery) matches; a prediction with a 429 stays `not_attempted`.
- **Exit check:** `.venv/bin/python -m pytest tests/research/test_study_score.py` passes offline, and `python -m research.study.score --selftest` prints "gold 12/12, mutants caught n/n".
- **Owner stream:** C. **Depends on:** R0.1.

#### R0.3 Equal information, and the oracle-path arm (tasks 2 and 4)

- **Goal:** no arm gets a measure hint; add the arm that gets the right path by hand.
- **Files:** `research/study/arms.py` (new, about 200 lines), `research/study/registry.py` (new: the metric registry `posted-facts-v1` copied by value from `qwiklog/research/registry.py`, so the study owns its copy), `tests/research/test_study_arms.py`.
- **Contract:** `build(question, as_of, arm, catalog, *, oracle=None) -> {"instructions": str, "prompt": str, "arm_inputs": dict}`; arms `plain`, `value`, `graph`, `oracle`.
  - `plain`: question, compact schema, keys and cardinalities, **all** metric definitions, shop calendar. This is what every arm gets.
  - `value`: plain plus ranked entity candidates. They come from the frozen `qwiklog.research.intent._rank` run on the question's tokens, which the import rule of section 1 allows. This code retrieval **is** the treatment being studied: it is a named exception to the no-code-language rule, kept inside the frozen research package and never imported by the product, and `tests/research/test_frozen.py` is its exit test. The candidate bytes are identical for value, graph and oracle (test).
  - `graph`: value plus a **path menu computed from the candidates and the registry alone**: for every metric whose entity role fits a candidate, the approved role- and grain-aware path (steps, keys, cardinality, role, grain). It lists every measure's path per candidate, so it is not a hint about which measure the question wants. The rule interpreter's `spec` is **not** called in the study (test: the module does not import `intent.analyze`).
  - `oracle`: value plus `oracle_path`, written by hand per family in the manifest (`research/study/probe/` data, R0.5): the correct ordered steps and grain, in the graph's entry format. For the 12 original families it equals the graph's one edge; its value shows on the probe set.
  - Same instructions, same context ceiling, temperature 0, zero solved examples, one attempt (`refinement/retrieval.md`).
- **Tests:** value, graph and oracle carry byte-identical `candidates`; plain has no `candidates`; no arm's prompt names the question's measure unless the question's words do; the prompt's size stays under the frozen character limit for every family; `intent.analyze` is never imported.
- **Exit check:** `.venv/bin/python -m pytest tests/research/test_study_arms.py tests/research/test_frozen.py` passes (the second proves no product module imports `research`).
- **Owner stream:** C. **Depends on:** R0.2 (for the manifest read).

#### R0.4 A paced, resumable runner (task 3)

- **Goal:** a live run waits out quota instead of counting it as wrong, and a run stopped by the daily limit resumes.
- **Files:** `research/study/run.py` (new, about 200 lines), `tests/research/test_study_run.py`.
- **Contract:** `python -m research.study.run --manifest <path> --arms plain value oracle --model <id> --out <dir> [--max-tokens-today N] [--repeat K]`.
  - The unit of work is **one utterance with all its arms**, run together, so every pair is made on the same day (a mid-run stop never separates a pair). Order is shuffled with a fixed seed.
  - One call site, `call_model(instructions, prompt) -> (candidate, meta)`, over `gateway.completion("research", ..., CANDIDATE strict schema, 512 + 350)`. The model comes from `QWIKLOG_GROQ_MODEL_RESEARCH` once G2 lands, else `QWIKLOG_GROQ_MODEL`. If the gateway signature changes in G2 or G3, only this function changes.
  - A 429 waits the stated `Retry-After` (a wait over 300 seconds stops the run cleanly with "resume after <time>"). A refused call is written `status: "not_attempted"`, `reason: "quota"` and is retried on resume; it is never written wrong. A 503 for a missing key or model stops the run. There is **no switch to another model**.
  - Output: `<dir>/predictions.jsonl` (append only; ids already `ok` are skipped), `<dir>/run.json` (settings, model, commit, prompt hashes, tokens used, started, stopped).
  - `--max-tokens-today` stops after the stated tokens (the day's allowance), saying how many remain.
- **Tests:** stubbed gateway: a 429 then success writes one `ok`; a long wait stops cleanly and a second invocation resumes without repeating; arms for one utterance are adjacent; never calls the network in tests.
- **Exit check:** `.venv/bin/python -m pytest tests/research/test_study_run.py` passes; a stubbed 10-utterance run stopped at 5 and resumed gives the same file as an uninterrupted run.
- **Owner stream:** C. **Depends on:** R0.3.

#### R0.5 The synthetic research database and the path probe set (task 4, data)

- **Goal:** a place where joins and grain can go wrong, and 12 questions that need it. This is the "new gold data" of option A, small, and also the headroom check's evidence.
- **Files:** `research/db/create.py` (new, about 150 lines), `research/db/README.md` is not written (the command's `--help` and `research/study/` docstrings carry the use), `research/study/probe/manifest.jsonl` (12 families), `research/study/probe/oracle.jsonl`, `research/db/fixture-probe.jsonl` (exported rows, hashed in the manifest), `tests/research/test_research_db.py`.
- **Contract:**
  - `python -m research.db.create --name qwiklog_research` creates a **new database** on the local cluster with the migrator DSN, applies migrations 001 to the newest file in `db/migrations/` (schema only), creates `qwiklog_research_reader` (NOLOGIN) with `SELECT` on `ledger_events`, `ledger_lines`, `ledger_journal`, `ledger_allocations`, `products`, `parties` and the `report_*` views **in that database only**, and loads the shop. It refuses the name `qwiklog` and any database that holds a shop it did not create. The product's roles and the shared database are not touched.
  - Rows come from the Ask lab's seed (`evals/ask/lab/seed.py`, later Track E E7's fixture at `evals/ask/fixture/seed.py`), which posts through the product's API with a stubbed model, then exported to `fixture-probe.jsonl`. The loader inserts them as the migrator with `session_replication_role = replica` (they were validated when posted). The fixture's sha256 is in the manifest.
  - Runtime queries run as `SET LOCAL ROLE qwiklog_research_reader`, in a `READ ONLY` transaction, `statement_timeout = '3s'`, `app.shop_id` set by the runner. **The tenant binding is the row-level security the migrations already force on the fact tables (policies on `qwiklog_current_shop()`, which reads `app.shop_id`)**; where a table has no policy for this role, `create.py` adds one. A model's SQL carries no shop predicate and could not defeat one.
  - Probe families (12, each in Roman Urdu and a code-mixed form, 24 utterances), all needing two or more steps on the base tables, for example: "Aslam ki aakhri payment kis bill par lagi?"; "Jin gahakon ne is hafte cheeni li un mein se kis ka udhaar baqi hai?"; a supplier's due after a return; sales net of returns by customer; credit bills counted as sales not purchases (the lab's S04 trap). The lab's S01 to S08 are reused where they fit. Each family has gold figures from hand-written SQL on the base tables, the hand-written oracle path, and the traps a wrong join falls into (a line-grain duplicate, the supplier role).
  - Gold is computed independently of the arms and of the product's tools; the two lab exceptions (product sales through `report_sale_lines`, profit through `reports.profit`) are re-derived from receipts for any probe family that uses them.
- **Tests:** two shops in the database: the reader sees no other shop's row, **including for a query written with `WHERE ... OR 1=1`, a `UNION` over another shop's rows and a subquery on the same tables**; the role cannot write, create or read outside its list; the database name guard; gold SQL equals the hand receipt arithmetic for all 12 families.
- **Exit check:** `.venv/bin/python -m research.db.create --name qwiklog_research_test && .venv/bin/python -m pytest tests/research/test_research_db.py` passes (CI: the postgres service is there; the tests make and drop a throwaway database).
- **Owner stream:** C, with A reviewing the grants. **Depends on:** R0.1; the lab copy; the owner's answer to question 2.

#### R0.6 Commit the stopping rule, then run (tasks 4 and 5)

- **Goal:** the rule exists in the repository before any live result.
- **Files:** `research/study/protocol-r0.json` (committed first, its commit id recorded in ADR 005), `research/study/headroom.py` (new, about 120 lines), `tests/research/test_headroom.py`.
- **Contract:** `python -m research.study.headroom --labels <review.jsonl> --scores <dir> --decide` reads the committed thresholds and prints the decision. Nothing is typed in by hand after the run.
- **The rule (fixed now).** Let H be the 12 development families in four forms (32 answerable utterances, 16 others) and P the probe set (24 utterances, all answerable), on the research model, arms `plain`, `value` (H and P) and `oracle` (P and the answerable utterances of H). Roughly 96 + 32 + 72 = 200 generations.
  1. **Enough errors to read.** The value arm has at least 8 wrong answers on the 56 answerable utterances of H and P. Fewer: "ceiling effect", reported as inconclusive, and outcome 4 below applies (the supervisor chooses).
  2. **Graph headroom exists only if all three hold:** (a) join or grain errors are at least 25% of the value arm's wrong answers and at least 4 in number; (b) the oracle arm turns at least half of those join or grain errors correct; (c) the oracle arm's net gain over value on P's answerable utterances is at least 3 utterances (it breaks at most 1 that value got right).
  3. **Roman Urdu headroom (option C) exists if either holds:** language-understanding plus entity-linking errors are at least 25% of the plain arm's wrong answers on Roman Urdu and code-mixed utterances, or value beats plain by at least 3 utterances on those forms.
  4. **Outcome:** (2) holds: keep the graph question (option A) with the probe set as its seed. (2) fails and (3) holds: option C. Neither holds: report to the supervisor, who chooses between a harder model or data, or a benchmark-and-negative-result paper (`benchmark only`).
  5. **Run-to-run variation.** The 16 answerable P utterances on the value arm run twice. If the two runs disagree on more than 2 of 16, any outcome within one utterance of a threshold is reported "inconclusive", not decided.
  6. Temperature is 0. The thresholds are descriptive, with no p value; this is a go-or-no-go check on development data.
- **Tests:** the thresholds in the JSON equal the numbers above; `--decide` on invented labels gives each of the four outcomes; changing a label file after the protocol commit is flagged (the protocol records its own sha256 in `run.json`).
- **Exit check:** the protocol commit is before the first `predictions.jsonl` (checked by `git log`); the run finishes (resumes across days if needed) with every prediction `ok` or `not_attempted` listed.
- **Owner stream:** C. **Depends on:** R0.0 to R0.5, the owner's go-ahead for the live spend (section 8).

#### R0.7 Classify every error (task 4)

- **Goal:** each wrong answer gets one primary class by two independent reviewers.
- **Files:** `research/study/review.py` (new, about 120 lines: builds the queue and merges labels), labels in `research/results/r0/review-<name>.jsonl` (data), `tests/research/test_review.py`.
- **Contract:** `python -m research.study.review --queue <dir>` writes `queue.jsonl` (prediction id, question, arm, SQL, results on both snapshots, gold, entity candidates; identical normalised SQL within one question appears once). Each reviewer writes `{id, error_class, secondary: [], minutes}`. **Primary class is the first wrong decision in this order:** (1) **language understanding** (the wrong action or intent, with right candidates); (2) **entity linking** (wrong record or role); (3) **measure** (wrong view, column or sign); (4) **date** (window or boundary); (5) **join or grain** (rows multiplied or dropped, a wrong path, a role confusion); (6) **SQL form** (decisions 1 to 5 right, the query still wrong or unparsable). Two reviewers label every value-arm and oracle-arm error independently; a disagreement goes to the third person, with the reason kept. Minutes are logged.
- **Tests:** the queue dedupes identical SQL; two label files with a conflict produce an adjudication item; the class order is enforced (a label missing a class is refused).
- **Exit check:** `.venv/bin/python -m research.study.review --merge <dir>` reports zero unlabelled wrong answers and the agreement count.
- **Owner stream:** C. Reviewers by rotation (section 10). **Depends on:** R0.6. About 40 errors at 5 minutes each, twice: 7 person-hours.

#### R0.8 Decide with the supervisor, and ADR 005

- **Files:** `docs/decisions/005-research-question.md` (new, Stream C).
- **Contract:** the ADR holds context; options A, C and "benchmark only"; the stopping rule (verbatim, with its commit id); the results table (errors by class and arm, oracle gain, run-to-run agreement, tokens a generation, minutes); the decision and who made it; the consequences below; the venue and format (decided here, because it sets length and style).
- **Consequences to write down:**

| | Option A (graph on base tables) | Option C (what helps Roman Urdu) |
| --- | --- | --- |
| Arms | plain, value, graph (oracle on development only) | plain, value, and three ablations of the value arm: no normalisation, no transliteration variants, no aliases |
| Generations at 48 families | 576 | 5 arms: 960 |
| Data | base tables, wider guard, new gold, second snapshot | reporting views are enough; each family tagged by how the shop word is written (name, alias, spelling variant, Urdu script, near-twin) |
| Graph | the primary comparison | exploratory or dropped |

- **Exit check:** the supervisor has agreed, in writing, to the option and the venue; the register's study-scope row still reads 24 families as the declared fallback.
- **Owner stream:** C, with the owner and the supervisor. **Depends on:** R0.7.

### R0 exit

- [ ] The research model is named, qualified and in ADR 005.
- [ ] The scorer replays gold 12 of 12 and catches every mutant; no arm gets a measure hint; the runner logs "not attempted".
- [ ] `tests/research/test_frozen.py` and the CI step "Research pilot is unchanged" pass; the tenant test (`OR 1=1`) passes on the research database.
- [ ] The stopping rule was committed before the first live prediction.
- [ ] Every error has a class from two reviewers; the decision came from `--decide`.
- [ ] ADR 005 is written and the supervisor has agreed.

## 6. R1: benchmark construction

**Entry:** Phase 4 merged, and ADR 005 decided. Steps marked [A] or [C] depend on the decision; the rest are common.

| Step | Goal |
| --- | --- |
| R1.1 | The study registry and fixture v2, with a second snapshot [A: base-table PostgreSQL; C: reporting views] |
| R1.2 | The manifest format, the splits and a validation split |
| R1.3 | Author and review the families in six waves |
| R1.4 | Predeclare the fallback and the ablations |
| R1.5 | Freeze and tag |

#### R1.1 Registry and fixture v2

- **Files:** `research/study/registry2.py` (study registry `posted-facts-v2`: measures for sales net of returns, purchases, expenses, customer credit, supplier payable, stock; each with source relation, grain, date basis, unit, allowed dimensions), `research/db/fixture-v2.jsonl` and `research/db/fixture-v2-changed.jsonl` (the snapshot with added events that change every answer), `research/db/create.py` extended, `tests/research/test_fixture_v2.py`.
- **Contract:** the same database command with `--fixture v2 --snapshot base|changed`. One shop for the benchmark, with near-twin names (Aslam Khan and Aslam Baig, Red Tea 95 g and 190 g), expenses in the nine categories, supplier returns, sales returns, and events on both sides of every date cutoff. [A] queries go to the base ledger tables; [C] to the `report_*` views plus term views.
- **Tests:** every gold figure agrees with receipt arithmetic on both snapshots; every discriminating event changes its family's answer; isolation as in R0.5.
- **Exit check:** `.venv/bin/python -m pytest tests/research/test_fixture_v2.py`. **Stream:** C, A reviews the ledger rules. **Depends on:** Phase 4 (ledger kinds and, for [A], migration 010 as design reference); ADR 005.

#### R1.2 Manifest format and splits

- **Files:** `research/study/manifest2.py` (loader and validator), `research/benchmark/dev.jsonl` (the existing 12, converted without change of meaning), `research/benchmark/validation.jsonl`, `research/benchmark/heldout.jsonl` (empty until frozen; the research held-out split keeps this name, and the other two follow Track E's `dev` and `validation`), `tests/research/test_manifest2.py`.
- **Contract (one family per line):** `{id, split, task, answerability, intent: {shop, fixture_version, party_or_sku, role, metric, unit, filters, grouping, fields, reference_date, interval (half-open), rule, supported: [], unsupported: [], clarification_options: []}, forms: {en, ru, ur, mix}, tags: {joins, aggregation, time, measure, misspelling, alias_collision, mention}, gold: {sql, figures: {base, changed}, events: [], multiplicity, ordering, rounding}, discriminating_fixture: "...", oracle_path (dev and validation only), author, meaning_reviewer, figures_reviewer, adjudicator, minutes: {author, meaning, figures, adjudication}, status: draft | reviewed | disputed | frozen}`.
- **Splits.** Development: the existing 12. **Validation: 12 new families** (8 answerable, 2 ambiguous, 1 partial, 1 unsupported; 48 utterances), used to tune thresholds and path limits and to choose between options. **Held-out: 48 fresh families, 192 utterances,** 32 fully answerable, 8 ambiguous, 4 partial, 4 unsupported, spread over the six primary tasks:

| Primary task | Answerable | Ambiguous | Partial | Unsupported | Total |
| --- | ---: | ---: | ---: | ---: | ---: |
| Product or stock lookup | 6 | 1 | 0 | 1 | 8 |
| Sales, purchases or expenses | 6 | 1 | 0 | 1 | 8 |
| Customer credit | 5 | 2 | 1 | 0 | 8 |
| Supplier payable | 6 | 1 | 1 | 0 | 8 |
| Period comparison | 6 | 1 | 0 | 1 | 8 |
| Multi-part reporting | 3 | 2 | 2 | 1 | 8 |
| **Total** | **32** | **8** | **4** | **4** | **48** |

- **Rules:** a family belongs to one split before its paraphrases are written; literal substitutions, translations and rewordings stay together; a duplicate check compares normalised intent specifications across splits (test); gold, annotations and test-derived aliases never reach prompts, indexes or tuning.
- **Tests:** the loader enforces the counts in the table, four forms per family, one split per family, no intent spec shared across splits, and that no `heldout` file field leaks into an arm prompt.
- **Exit check:** `.venv/bin/python -m pytest tests/research/test_manifest2.py`. **Stream:** C. **Depends on:** R1.1.

#### R1.3 Author and review in six waves (data pull requests of one task each, 8 families, 32 utterances)

Per family (`refinement/evaluation.md`): the **author** writes the intent specification, four natural forms (English, Roman Urdu, Urdu script, code-mixed), the gold SQL and a discriminating fixture. The **meaning reviewer** (bilingual) reconstructs the intent of each form **without seeing** the gold interpretation; every field (dates, units, components, unresolved ambiguity) is compared, and a form that adds a clue or changes meaning is rewritten. The **figures reviewer** derives the expected figures from the ledger events or a hand reconciliation, then checks the gold SQL against them. The **adjudicator** settles disputes and the decision and reason are kept. The meaning pass comes first and blind; the same person does the figures pass after. Minutes are logged per role.

- **Tests:** `tests/research/test_manifest2.py` also checks every frozen family has all three people, that they are distinct, and minutes recorded.
- **Exit check (R1):** the 48 families are reviewed, disagreements are logged with decisions, the commit is tagged (R1.5).
- **Rotation (families by task; A, B, C are the people on streams A, B, C):**

| Task wave | Author | Meaning and figures reviewer | Adjudicator |
| --- | --- | --- | --- |
| 1 Product or stock lookup | C | A | B |
| 2 Sales, purchases or expenses | A | B | C |
| 3 Customer credit | B | C | A |
| 4 Supplier payable | C | B | A |
| 5 Period comparison | A | C | B |
| 6 Multi-part reporting | B | A | C |
| Validation families (12), by thirds | C, A, B | A, B, C | B, C, A |

Nobody reviews their own family. Each person authors 2 tasks, reviews 2 and adjudicates 2. If one person cannot read Urdu script, that person is never the meaning reviewer of the `ur` form: another reviewer takes that form (question 6 below; Track E asks the same).

- **Budget (`refinement/evaluation.md`, planning assumptions):** 30 to 45 minutes of combined author and reviewer time per family: 60 families (12 development, 48 held-out) is 30 to 45 person-hours, plus the 12 validation families, 6 to 9 hours; predictions' review 3 to 6 minutes each (R2). Compare with the three people's available hours **before the held-out set is opened**; if it does not fit, drop the optional ablation first, then use the 24-family plan.

#### R1.4 Predeclare (before the held-out set is opened)

- **Files:** `research/benchmark/predeclared.json`, `tests/research/test_predeclared.py`.
- **Contract:** `{arms, ablations (the one optional ablation: ordinary shortest foreign-key paths in place of role- and grain-aware traversal, run once on the 32 answerable Roman Urdu intents: 32 extra generations; marked exploratory), fallback: {families: 24, per_task: 4, answerable: 16, ambiguous: 4, partial: 2, unsupported: 2, seed, custodian, selected_ids: []}, thresholds and path limits (frozen on development and validation), metrics, tests}`. The **custodian selects the 24 using only blinded family IDs, task and answerability labels, with the fixed seed** (a script; test: same seed, same ids). Preserve the original pilot. Recorded before scoring.
- **Fallback arithmetic (in the file):** 96 utterances, 288 generations, 16 primary Roman Urdu pairs.
- **Exit check:** `.venv/bin/python -m pytest tests/research/test_predeclared.py`; the file's commit is before the first held-out prediction. **Stream:** C (custodian: the person who authored the fewest held-out families). **Depends on:** R1.2.

#### R1.5 Freeze and tag

- **Files:** `research/results/freeze.json` (sha256 of the code files, vocabulary snapshot, registry, clock (as-of date, Asia/Karachi), prompts and instructions, fixtures, manifest, predeclared file; model id; temperature 0; output caps), `tests/research/test_freeze.py`, a CI step "Study files are frozen".
- **Contract:** `python -m research.study.freeze --write` (once) and `--check` (CI). The check fails if any listed file differs. `git tag research-freeze-1` on the commit.
- **Exit check:** `.venv/bin/python -m research.study.freeze --check` passes in CI; the scorer self-test (R0.2) and the gold replay pass on the frozen manifest; the tag exists. **Stream:** C. **Depends on:** R1.3, R1.4.

### R1 exit

- [ ] 48 held-out and 12 validation families reviewed; disagreements logged; minutes recorded.
- [ ] Predeclared file committed before the held-out set was opened; fallback ids selected by the custodian.
- [ ] Frozen and tagged; CI checks the freeze.

## 7. R2: the frozen run and analysis

**Quota plan.** Research prompts are measured in R0 (tokens a generation, on the research model). Days = generations × tokens a generation ÷ the model's daily allowance (200,000 if the console confirms it for the research model). The run is batched by utterance, so each day's work holds whole pairs.

| Generations | At 1,000 tokens | At 1,500 | At 2,500 |
| --- | ---: | ---: | ---: |
| 576 (option A, 192 utterances × 3 arms) | 3 days | 5 days | 8 days |
| 960 (option C, 5 arms) | 5 days | 8 days | 13 days |
| 288 (the 24-family plan) | 2 days | 3 days | 4 days |
| repeat subset: 16 answerable Roman Urdu families × 3 arms × 2 repeats = 96 | 1 day | 1 day | 2 days |
| optional ablation: 32 | under 1 day | under 1 day | under 1 day |

Also within a minute: 8,000 tokens means about 5 generations a minute at 1,500 tokens, so 576 take about 2 hours of pacing; the daily allowance, not the minute, limits the run. R0 fills the middle column from measured tokens. If the days cannot be found on a model the product does not use, use the 24-family plan (register row), declared before the held-out set is opened.

| Step | Goal |
| --- | --- |
| R2.1 | Plan check and go-ahead |
| R2.2 | The frozen run, with the repeat subset |
| R2.3 | Independent review of predictions |
| R2.4 | Metrics and statistics code |
| R2.5 | One command regenerates every table |
| R2.6 | Error analysis with bookkeeping consequences |

#### R2.1 Plan check and go-ahead

- **Files:** `research/study/plan.py` (about 60 lines), `tests/research/test_plan.py`.
- **Contract:** `python -m research.study.plan --manifest research/benchmark/heldout.jsonl --tokens-per-generation <measured> --allowance 200000` prints generations, tokens, days, the repeat subset, reviewer hours (3 to 6 minutes a distinct prediction) and compares them with the declared budgets. It refuses to print "go" if the freeze check fails.
- **Exit check:** the owner approves the printed plan (section 8). **Stream:** C. **Depends on:** R1.5, R0's measured tokens.

#### R2.2 The frozen run

- **Files:** none new (`research/study/run.py`); results in `research/results/r2/` (`predictions.jsonl`, `run.json`).
- **Contract:** `python -m research.study.run --manifest research/benchmark/heldout.jsonl --arms plain value graph --model <research model> --out research/results/r2 --max-tokens-today 190000`, repeated each day until complete; then `--repeat 2` on the repeat subset. Failures stay in the denominator. Every prediction records tokens, latency and the prompt hash. The model and settings are those in `freeze.json` (not a preview model).
- **Exit check:** every utterance has all arms `ok`, or the missing ones are listed as `not_attempted` with a reason; the freeze check still passes. **Stream:** C. **Depends on:** R2.1.

#### R2.3 Independent review of predictions

- **Files:** `research/study/review.py` (from R0.7), labels `research/results/r2/review-<name>.jsonl`.
- **Contract:** every distinct normalised SQL in a question is reviewed once by a reviewer who is **not** the family's author, without seeing which arm made it; disputes go to the family's adjudicator. About 576 predictions at 3 to 6 minutes is 29 to 58 person-hours before de-duplication and disputes; de-duplication (the same SQL from two arms) should cut it (measure it in R0.7).
- **Exit check:** `review --merge` reports zero unreviewed predictions. **Stream:** C and the rotation. **Depends on:** R2.2.

#### R2.4 Metrics and statistics

- **Files:** `research/study/stats.py` (about 160 lines), `research/study/metrics.py` (about 200 lines), `tests/research/test_stats.py`, `tests/research/test_metrics.py`.
- **Contract:**
  - **Primary:** the paired complete-and-correct rate on the 32 answerable Roman Urdu intents, graph minus value (option A) or the declared pair (option C). A pair counts only if all requested facts and units are right, the SQL is semantically right (reviewer) and the answer shows them.
  - **Stage metrics:** candidate recall and MRR (mean reciprocal rank: how high the right candidate ranks, averaged), correct path offered, semantically correct SQL, execution-result match on both snapshots, and semantic failures despite a matching result.
  - **Harm:** silently wrong answers per question and among answers given (undefined for an empty answered set), coverage, appropriate clarification, correct partial disclosure, unsupported abstention, absolute PKR error on comparable totals, wrong debtor or creditor, wrong comparison direction, wrong date window, wrong SKU chosen without clarification. A fall in harm with lower coverage reports both.
  - **Cost:** median and 95th percentile latency, tokens, per attempted answer.
  - `mcnemar_exact(b: int, c: int) -> float`: two-sided exact binomial on the discordant counts (`math.comb`; no new dependency). `bootstrap_diff(pairs, families, tasks, draws=10000, seed=...) -> (low, high)`: resamples whole families within primary task with all variants and arms attached; the interval is labelled approximate.
  - Language and task breakdowns are descriptive with numerators and denominators; if review finds related families they are collapsed into clusters and reported descriptively, not by an intent-level test.
- **Tests:** `mcnemar_exact(6, 0) == 0.03125`, `(5, 0) == 0.0625`, `(2, 10) == (10, 2) == 0.0386` (79/4096 doubled), `(7, 3) == 0.3438`; with 32 pairs, p < 0.05 needs at least 6 discordant pairs all one way (test of the stated rule); a bootstrap on a fixed table gives a fixed interval for a fixed seed; the metric code on a hand-made six-prediction file gives hand-computed numbers.
- **Exit check:** `.venv/bin/python -m pytest tests/research/test_stats.py tests/research/test_metrics.py`. **Stream:** C. **Depends on:** R1.2 (formats); can be written during R1.

#### R2.5 One command regenerates every table

- **Files:** `research/study/report.py` (about 150 lines), `tests/research/test_report.py`, output `research/results/r2/tables/`.
- **Contract:** `python -m research.study.report --run research/results/r2 --out research/results/r2/tables` writes every table of the paper as Markdown and CSV, from the saved predictions and review labels only (no model call, no database call after scoring is saved). Inconclusive results are stated as such in the text the command writes beside each table.
- **Tests:** a small saved run regenerates byte-identical tables twice.
- **Exit check:** the command reproduces every table in the paper draft with no diff. **Stream:** C. **Depends on:** R2.4.

#### R2.6 Error analysis

- **Contract:** every wrong answer is traced to the first incorrect decision (the six classes of R0.7), with its bookkeeping consequence in PKR and in who is affected (debtor, creditor, date, SKU). The product's own failure kinds (period arithmetic, near-twin names, silent figures) are compared, in prose, with the Ask gate's.
- **Exit check:** a table of errors by class, arm and consequence, regenerated by the R2.5 command. **Stream:** C. **Depends on:** R2.3.

### R2 exit

- [ ] One command regenerates every table; the run's freeze check passes; inconclusive results are labelled.

## 8. R3: the paper

| Step | Goal | Stream |
| --- | --- | --- |
| R3.1 | Venue and format agreed (already settled in R0.8); outline | C |
| R3.2 | System section (the product as built, ADR 006) | B |
| R3.3 | Method and benchmark sections | C |
| R3.4 | Results and error analysis (from R2.5, R2.6) | C |
| R3.5 | Related work, a fresh literature search | C (any person) |
| R3.6 | Threats, limitations; the ledger and posting rules in brief | A |
| R3.7 | Release bundle | C |
| R3.8 | Supervisor sign-off | owner |

- **Structure:** problem and setting (kiryana bookkeeping, Roman Urdu); system (the trust-boundary design, briefly; **the product as built, ADR 006, not the arms**); method; benchmark construction and validation; results; error analysis with bookkeeping consequences; threats to validity (synthetic shop, small sample, one model, team-authored questions) and limitations. The product's entry evaluation (Phases 3 and 5) and Ask's gate may appear as a secondary system evaluation.
- **`refinement/feedback.md` S11** ("validate the query before composing the answer") is met in the product by fixed tools whose SQL is reviewed code, by the guard on model-written SQL (safety, not meaning), by the rule that SQL figures are shown only as unchecked figures with a marker, and by figure cards that show what each figure is and its dates. **The guard does not check a model's SQL for meaning; the paper says so in the threats to validity if product SQL appears.** The study's own S11 evidence is the scorer self-test (R0.2): single-defect mutants for each dimension.
- **Related work:** CHESS, SchemaGraphSQL and DCG-SQL (already cited in `refinement/retrieval.md`), plus a fresh search on Roman Urdu and code-mixed NLP, low-resource text-to-SQL and value linking. The lectures do not cover these; a person or a research subagent searches, and every citation is opened and read by a person before it is used.
- **Release bundle** (`research/release/`): the benchmark, fixtures, run logs, the review labels (names removed) and the script that regenerates every table. It is synthetic, so it holds no shop data. Check each file before release.
- **Exit check:** the supervisor signs off; `report` regenerates the paper's tables from the bundle on a clean clone. **Depends on:** R2.5.

## 9. Migrations

**None.** The research database applies the existing migrations 001 to the newest file to a separate database and adds one role there by script. No file is added to `db/migrations/`, and the shared database, `qwiklog_ask_reader` and migration 010 are not changed by this track.

| Name | Purpose | Tables touched |
| --- | --- | --- |
| (none) | The study's role and database are made by `research/db/create.py`, in the research database only | none in `qwiklog` |

## 10. Live-model spend (each step needs the owner's go-ahead; all runs share the second account's research counter, so one run a day)

Order across all plans: G1 check; **R0.0 qualification**; Phase 4 periods; 3A L1 to L3; Ask hostile and development sets on `gpt-oss-20b`; 3A L4 to L7; **R0.6**; Ask on Qwen; 3B; voice; **R2**. The whole programme is about 6 to 7 million tokens (Qwen about 1.6 million, `gpt-oss-20b` about 2.6 million, `gpt-oss-safeguard-20b` 1.1 to 2.0 million). The research runs are the `gpt-oss-safeguard-20b` share.

| Step | Tokens | Model | Allowance | Days |
| --- | --- | --- | --- | --- |
| R0.0 qualification | about 30,000 | research candidate | 50,000 research default | 1 |
| R0.6 headroom check, about 200 generations (96 + 32 + 72) | about 360,000 (range 300,000 to 450,000) | the research model | raise `QWIKLOG_RESEARCH_DAILY_TOKENS` to 190,000 | 2 |
| R2.2 frozen run | 576 generations: 0.58 to 1.4 million (section 7) | the research model | same | 3 to 8 |
| R2.2 repeats | 96 generations: 0.1 to 0.24 million | same | same | 1 to 2 |

R0's total, 390,000 tokens, replaces "to be estimated" in the build plan's live-run table (section 18). The research allowance is one counter for every model, so raise it for the run and put it back.

## 11. Fallbacks

| | Decision |
| --- | --- |
| The study shrinks to 24 families if review time or quota runs short (register, section 3) | **Keep.** Declared before the held-out set is opened; chosen by the custodian with a seed (R1.4) |
| Quota refusals (R0.4) | **Not a fallback.** A refused call waits and is retried; it is recorded `not_attempted` and never scored wrong |
| An unavailable research model | **No substitute.** The run stops and says so; the owner changes the setting. This matches G2 |
| Code retrieval in the value arm (spelling variants, fuzzy ranking in `qwiklog/research/intent.py`) | **Register row (frozen research only).** *Trigger:* a study run of the value, graph or oracle arm. *What happens:* code, not a model, ranks entity candidates from the question's tokens and adds them to the prompt. *Why:* it is the experiment's treatment, a named exception to the no-code-language rule, product-isolated (the frozen research package, never imported by the product; exit test `tests/research/test_frozen.py`) |

This track adds one register row (the last one above) and no other fallback.

## 12. Risks, and what is decided after an earlier result

| Risk or decision | Handling |
| --- | --- |
| The research model cannot write SQL | R0.0 stops it before any other spend; then `gpt-oss-120b` on free days |
| Headroom is absent for both questions | The rule's outcome 4: supervisor chooses a harder model or benchmark-only paper |
| One model, one account (threat to validity) | Said in the paper; a second model is a limitation, not a plan item |
| Options A and C differ in size (576 or 960 generations) | **Decide after R0.8:** arms, days, reviewer hours |
| Venue and length | **Decide in R0.8** with the supervisor |
| Validation split size (12) | **Decide after R0.6** whether tuning needs more; each extra family costs 30 to 45 minutes |
| Tokens a generation are unmeasured for the base-table schema | **Decide after R0.6:** the days column of section 7 |
| The gateway's `completion` signature changes in G2 and G3 | Only `run.py::call_model` changes |
| `uv.lock` conflicts with Phase 4 step 11 over `sqlglot` | Rebase on whichever merges first |
| Temperature 0 is not identical output | The repeat subset measures it (R2.2) |
| A path in the prompt may be followed even when wrong | The graph arm's paths are computed, not oracles; reported as a threat |

## 13. Questions for the owner

1. **Research model.** Name `openai/gpt-oss-safeguard-20b` (add it to `MODELS`) after the R0.0 test; fall back to `gpt-oss-120b` on free days if it fails. Recommend yes.
2. **Path probe set.** The 12 development families cannot show a join or grain error, so R0 needs 12 probe questions on the research database (about 6 to 9 hours of authoring). Recommend yes; otherwise the stopping rule fires by construction.
3. **Frozen means untouched.** Leave `qwiklog/research/` and the v1 pilot byte-identical and put the repaired harness in `research/study/`. Recommend yes. (The alternative edits frozen files and the CI diff.)
4. **Validation split of 12 families**, which the plan lists as missing but does not size. Recommend 12.
5. **Supervisor.** A date for the R0.8 meeting and who decides the venue. Recommend the week R0.7 finishes.
6. **Reviewers' languages.** Which of the three people read and write Roman Urdu and Urdu script fluently? The rotation (section 6) needs two such readers on every family.
