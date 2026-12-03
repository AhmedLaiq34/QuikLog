# Handoff: from the Ask design session to the orchestrator

**For:** the orchestrator session that rebuilds the build plan and then plans the remaining phases.
**From:** the Ask design session (brainstorm prompt `PHASE_PROMPTS/ASK_AGENT_BRAINSTORM_PROMPT.md`, handoff [Ask_Brainstorm_Handoff.md](../../Phase%201%20Docs/Ask_Brainstorm_Handoff.md)), 3 December 2026.
**State:** Ask is designed with the owner and measured in a lab. **Nothing in the product, the migrations or the build plan was changed** (the design prompt's rule). This document carries everything the session decided and found, and every change the build plan and other documents need.

## 0. Your job, in order (owner, 3 December 2026)

1. **Rebuild `QWIKLOG_BUILD_PLAN.md` exhaustively**, from three sources: what Phases 0 and 1 actually built (their completion reports and handoffs in `docs/Phase 0 Docs/` and `docs/Phase 1 Docs/`, and the code on `main`), the entry graph as merged (ADR 004), and everything in this handoff (decisions, evidence, the Ask build plan, the knowledge base plan, the amendments in section 5, the findings in section 4). The result is one current plan, not a patched old one: every phase from here to release, with its entry conditions, tasks, contracts, acceptance and dependencies, and the phase numbering settled (section 2).
2. **Delete the stale plan documents** (section 0a) once the rebuilt plan has absorbed what is still true in them. Owner's decision of 3 December 2026; it replaces the build plan's rule "mark stale documents, do not delete them" for plans. Git history keeps every deleted file. Fix every link that pointed at a deleted file.
3. **Only then plan the implementation of the remaining phases** in detail, phase by phase, from the rebuilt plan.

Ask the owner before deleting anything outside the list in 0a, and before changing the phase numbering.

### 0a. Stale documents

Every file below is marked stale or partly stale in its first lines (build plan section 3 lists them). Proposed action, to be applied after the rebuild:

| File | What it is | Action |
| --- | --- | --- |
| `docs/implementation/PLAN.md`, `docs/implementation/LOG.md` | The first-increment plan and its log | **Delete** (plans; superseded by the build plan) |
| `docs/implementation/teams/*.md` (capture, ledger, platform, research, web) | Team plans and reports of the first increment | **Delete** |
| `docs/implementation/phases/entry-graph-and-fix-pass.md`, `entry-graph-contracts.md` | The entry graph's build plan and contracts, built and merged | **Delete** after moving any contract still in force into ADR 004 or the rebuilt plan |
| `project-memory/` (architecture, product, research, sources, README) | Early notes, superseded by the plan and the refinement specs | **Delete** after re-pointing the links to it in `refinement/language.md`, `refinement/bookkeeping.md` and `refinement/evaluation.md` (ask the owner whether editing those specs' links is allowed; otherwise keep `project-memory/` marked) |
| `QWIKLOG_BUILD_PLAN.pdf` | A PDF copy of the old build plan | **Delete**, or regenerate from the rebuilt plan |
| `docs/guides/*.pdf` (three guides) | Guides for the product as of Phase 0 | Not plans: **ask the owner** (delete, or rewrite after Phase 4) |
| `docs/Phase 0 Docs/*`, `docs/research/entry-pipeline-report.md`, `docs/research/number-words-experiment.md`, `genai-practice-notes/genai-lessons-for-qwiklog.md` | Records of what was built and measured (evidence, decisions) | **Keep, marked**: not plans; the paper and later decisions cite them. Ask the owner if they should go too |
| `docs/proposals/*.pdf` | Submitted course proposals | **Keep** (deliverables already submitted) |

Do not read or change `docs/course/`, `docs/assessment/` or `refinement/delivery.md`.

## 1. Read these first

| Document | What it gives you |
| --- | --- |
| [ADR 006: Ask as a reading agent](../../decisions/006-ask-agent.md) | The decision, the flow diagram, three walked-through questions, fallbacks, what it reverses |
| [Ask pipeline report](../../research/ask-pipeline-report.md) | Options, evidence, lab results, sources, what is still unmeasured |
| [Ask build plan](ask-agent-build-plan.md) | Phase 4 rewritten as tasks 4.0 to 4.12 with contracts and exit checks |
| [Knowledge base plan](ask-knowledge-base-plan.md) | For a separate Sonnet lead session with subagents (owner's choice) |
| `.local/ask-lab/README.md` (git-ignored) | The lab: how to run, re-score and remove it; the remaining runs |

## 2. Phase numbering: settle it in the rebuild

The owner calls the next work "Phase 2". **In `QWIKLOG_BUILD_PLAN.md`, Phase 2 is "Accounts, catalogue and vocabulary" (section 9) and Ask is Phase 4 (section 11).** Two readings are possible; settle the numbering with the owner as part of the rebuild:

1. **Phase 2 as numbered** (accounts, catalogue, vocabulary), planned with Ask's knock-on changes folded in (section 5 below lists them), and Ask (Phase 4) after it.
2. **Ask next**, as the owner's "Phase 2" of work. This is now possible: the new design no longer needs the two things Phase 4 was waiting for. ADR 004 part 2 was needed because questions were to follow entry's pattern; ADR 006 replaces that for Ask. Phase 2.3's aliases improve `find_records` but are not required, because `vocabulary.lookup.find` (migration 008) already searches names and aliases. **Ask's real prerequisites are Phase 1 (met) and the gateway work of task 4.2**, which is shared with Phase 3A task 3.1 step 6.

Recommendation: reading 2 if the owner wants Ask soonest, with 2.1 to 2.5 planned next; the phase map's dependency for Phase 4 changes either way.

## 3. What the owner decided in this session (3 December 2026)

| # | Decision |
| --- | --- |
| 1 | **The model may see ledger figures.** A free agent reads tool results, so shop figures and names go to Groq. Accepted for development only, like shop sentences (section 3's hard constraint) |
| 2 | **Fixed read tools first, plus guarded model-written SQL** when no tool fits |
| 3 | **The model writes the reply's sentences; code puts in the figures.** The reply is in the language and script of the question |
| 4 | Spoken replies: later phases |
| 5 | Voice questions: later, as planned (Phase 5). This handoff carries the larger build-plan updates |
| 6 | Requests to change the books are refused |
| 7 | **"The model calls no tools" (1 December) is reversed for Ask, and permitted for entry later.** Entry does not change now |
| 8 | A knowledge base of help passages: this session plans it; a new Sonnet lead session with subagents writes it |
| 9 | **Budgets later.** "Not meant to be a production app as of yet": record budgets as a consideration, not a gate |
| 10 | Strict step loop (form B) preferred, **but compared against native tool calling (form A) "to be definitive"** |
| 11 | LangGraph as the runner |
| 12 | Typed periods turned into dates by code; **weeks start on Monday** |
| 13 | A local embedding model is acceptable; the retrieval method is chosen by evidence |
| 14 | Figure labels and a no-digits guard on the reply |
| 15 | gpt-oss-120b is "overkill" for the product; preview status of a model is not a concern |
| 16 | The deciding rules for the comparison (build plan 4.9) and the experiments, in a virtual environment that can be deleted |
| 17 | **The next step is a full rebuild of the build plan** by the orchestrator from this handoff and what Phases 0 and 1 built; **stale plan documents are then deleted**; only after that are the remaining phases planned in detail (section 0) |

The rules that still hold, word for word: "The model interprets words, Python validates, PostgreSQL computes every amount, and a human approves every posting. Ask never writes to the books." "No code interprets the user's language." No fallbacks unless they make sense, each one reported and registered. Tests never call Groq. Zero spend.

## 3a. Recommendations that need the owner's decision

These come from the lab's evidence (report, section 5) and are provisional until the gate (build plan 4.9):

0. **Qwen in JSON-object mode for every role, entry included, as the first gateway change** (section 4, item 1). It fixes a failure the product has today.
1. **Form A (native tool calls), not the owner's preferred form B**, on gpt-oss-20b: Groq refused 12 of 20 form-B steps (the model answers with a tool call) against 2 of 29 form-A steps. The owner's 3-in-30 rule could not be applied on so few questions.
2. **gpt-oss-20b for the agent step**, not Qwen (Qwen's strict mode fails often; Qwen is a preview model and carries entry's load).
3. **The SQL tool built but off by default.** It gave the pilot's only silent wrong answer (S04), so under the owner's rule it does not yet qualify. Add fixed tools for what the SQL questions needed (sales by day, by customer, a count of credit bills).
4. **Periods: typed period plus a 35-day calendar in the prompt**, with dates shown on every figure.
5. **Help retrieval: BGE-M3 over passages plus `asks`** (0.92 top-3). If the host cannot spare 2 GB: e5-small fused with BM25 over the agent's search words (0.87).

## 4. What the lab found that matters beyond Ask

Report these to the owner; several affect other phases.

1. **Urgent, affects entry today: Qwen's strict JSON is failing on Groq.** The product's own question prompt and schema, sent as the gateway sends them, were refused 4 times in 22 on 3 to 4 December, against none on 1 December; JSON-object mode with the shape checked by code had none refused in 16, with the same readings (report, section 4). Entry's read and review use the same strict mode. **Fix first, in the gateway, for every Qwen role** (build plan 4.2), then confirm on entry's 30 development cases. Background: Qwen's strict JSON is unreliable. It depends on how a schema writes nullable fields (4 of 8 calls failed with `"type": [T, "null"]`, 1 of 8 with `anyOf`), and on larger schemas it fails often even in `anyOf` form (in the lab: 46 of 85 short retrieval calls, 14 of 40 period calls, and runaway output on the agent's step schema). In JSON-object mode (schema in the instructions, shape checked by code) Qwen had **no** refused reply in about 120 lab calls. Entry uses Qwen with strict schemas today and passed its smoke test, but **the gateway should write nullable fields as `anyOf`**, the entry evaluation should count refused replies, and the mitigation test in the report should be run on entry's schemas.
2. **gpt-oss models want to call tools.** Given a strict JSON "step" reply, gpt-oss-20b answered with a tool call instead 11 times in 20 (Groq refuses it: "Tool choice is none, but model called a tool"). Naming the schema `reply` rather than `step` reduced it but did not stop it. This affects 3A task 3.1 steps 4 and 5 (entry steps on gpt-oss) only if their schemas look like tool calls; check the review's schema there.
3. **Groq refuses invalid replies with HTTP 400** and one of three codes: `json_validate_failed`, `tool_use_failed`, `output_parse_failed`. The gateway should type them (build plan 4.2) for entry as well.
4. **`llama-3.3-70b-versatile` is not available** to the second account (HTTP 404). Its models on 3 December 2026: qwen3.8-27b, gpt-oss-20b, gpt-oss-120b, gpt-oss-safeguard-20b, allam-2-7b, whisper-large-v3 and -turbo, prompt-guard and orpheus.
5. **No cached tokens** were reported in any usage reply. The 3A cost study's option of caching long fixed instructions on gpt-oss (step 5) is unproven on this account.
6. **The reader role cannot read expense categories** (`ledger_journal.category` is not granted in migration 002). The handoff's "the reader has no journal" was wrong: it has the journal except that column.
7. **A damaged sales return counts differently in product sales and shop net sales.** `report_sale_lines` (migration 009) leaves out its lines; the journal's net sales include it. Settle in task 4.1 and state it in the knowledge base.
8. **sqlglot 30 classes AND and OR as functions**, so an allowlist of function types rejects every query with two conditions. Any SQL guard (Ask's, and R0's if it widens its guard) must skip `exp.Connector`.

## 5. Amendments to `QWIKLOG_BUILD_PLAN.md`, section by section

Each item says what the rebuilt plan must contain because of this session. Wording is a proposal; keep the plan's style. In a full rebuild these become content of the new plan, not edits to the old one.

**Section 1, "Where we are"**
- Done: "Ask designed and measured in a lab (3 December 2026): [ADR 006], [report], [build plan], [knowledge base plan]. Not built."
- Supporting documents: add the four documents above.
- Problems to solve next: add the eight findings of section 4 above that affect entry (1, 2, 3, 5).

**Section 3, "Constraints and rules"**
- Hard constraints: "Sending shop sentences, including customer names, to Groq is accepted for development" becomes "**Sending shop sentences, names and Ask's ledger figures to Groq is accepted for development** (owner, 3 December 2026). It is not accepted for production."
- The stale-documents rule: replace it with the owner's decision of 3 December 2026: "stale **plans** are deleted once the build plan has absorbed them (git keeps them); records of what was built and measured are kept and marked."
- Engineering rules: add "**Ask never writes to the books.** It reads through the `ask` views as `qwiklog_ask_reader` in a read-only transaction. No figure is written by a model: replies use labels that code fills."
- The rule naming the code word lists ("The Phase 0 checks in `capture/words.py`, `capture/vocab.py` and the question qualifiers…"): add `ask/questions.py`'s regexes and `reporting/language.py`'s word lists, and say the question ones are removed by Phase 4 task 4.10, not 3B.
- Migrations: "010 is Ask's `ask` views and reader role (Phase 4 task 4.1)." If Phase 2 needs a migration first, the numbers follow the order of merging; say so.
- Prompts and schemas versioned: add "the knowledge base version and the embedding model are part of the release manifest."
- **Fallback register:** add the four rows in the build plan's "Fallbacks this plan adds" table (invalid step re-asked; SQL when no tool fits; reply re-asked once with figure cards always shown; JSON-object mode for a model without reliable strict output, only if adopted). Mark the two question rows ("a question whose period the model left out takes it from the words"; "a currency word given as the unit of a money question is ignored") as "Remove in Phase 4 task 4.10".

**Section 6, "Phase map"**
- Phase 4's "Depends on" changes from "1, 2.3, 3A's design for questions" to "**1 (met) and the per-role gateway setting (4.2, shared with 3A 3.1 step 6)**". 2.3 improves record finding but is not required.
- Phase 4's name: "Ask (reading agent) and reports". Size stays L. Add "knowledge base (separate session)" as a parallel item.
- The diagram: Phase 4 no longer hangs under Phase 2.

**Section 9, Phase 2**
- 2.1: the session must set `app.shop_id` for the `ask` views as it does for the row policies; the API's Ask runs `SET LOCAL ROLE qwiklog_ask_reader`. **Decide whether a viewer may use Ask**: Phase 2's acceptance says a viewer "cannot post or spend quota", and every Ask question spends quota, so as written a viewer cannot ask. Record the decision.
- 2.2: retired products and parties stay in `ask.products` and `ask.parties` with a `retired` flag (history questions must still find them); `find_records` prefers active records. **Owner-made expense categories** change the `expenses` tool: its category list must come from the shop's categories per request, not a fixed enum, and the knowledge base's categories passage changes.
- 2.3: "replace `intent._rank` in Ask with it" becomes "**Ask's `find_records` uses the shared lookup**; `intent._rank` is removed with today's Ask (Phase 4 task 4.10)". The vocabulary snapshot ID is recorded in Ask's audit for each question.
- 2.4: `ask.entry_lines` exposes the entered quantity and unit beside the base quantity; the stock tool answers in the base unit and says so.
- 2.5: Ask reads posted events only; drafts are never visible to Ask. Say so.

**Section 10, Phase 3**
- "Built and merged" / ADR 004: add "the 1 December decision 'the model does not call tools' is reversed for Ask by ADR 006 and permitted for entry later (owner, 3 December 2026). Entry does not change now."
- 3.1 step 6 (model per step) is **the same work as Ask's 4.2**: do it once, in whichever phase runs first, for all roles.
- 3.1 steps 4 and 5 (gpt-oss): add the gpt-oss tool-call finding (section 4, item 2) as a risk to measure.
- 3.3: "the same pattern as Ask's clarification reply" no longer holds: Ask's clarification reply is the next turn of the agent, with options from refs its tools returned. Entry's 3.3 keeps its single call.
- 3B.6 (remove the word lists): the question qualifiers move to Phase 4 task 4.10.

**Section 11, Phase 4**: replace the tasks and acceptance with the [Ask build plan](ask-agent-build-plan.md) (4.0 to 4.12). Entry conditions: "Phase 1 merged (met); task 4.2's per-role gateway setting (or 3A 3.1 step 6) merged." Keep the goal.

**Section 12, Phase 5 (Voice)**: add "Questions by voice reach Ask through the same transcript review. **Spoken replies are out of scope until a later phase** (owner, 3 December 2026); when added, the reply is in the question's language and script, so the voice output must handle Roman Urdu text and Urdu script."

**Section 13, Phase 6**: add to packaging: "The help retrieval's local embedding model (BGE-M3 in the lab) needs about 2 GB of memory and about 2.3 GB of files, and about 105 ms a question on a 16-core CPU. A free host must fit it, or the gate must accept a smaller model's measured recall." Telegram Ask replies use the same reply step (language and script of the question).

**Section 14, Research track**
- R0's Option A asks for "a wider SQL guard, reviewed reader grants and new gold data" over the base ledger with multi-step questions such as "Jin gahakon ne is hafte cheeni li un mein se kis ka udhaar baqi hai?". **Ask's `ask` views (migration 010), its sqlglot guard and its lab questions S01 to S08 are directly reusable for that**, and the lab's X3 results (report) are early evidence on how a free model writes SQL over those views. The research decision is still R0's, in ADR 005; the product's design does not decide it.
- "Product code must not change research results": confirmed. `qwiklog/research/` keeps its own registry and interpreter; removing today's Ask (4.10) does not touch it.
- Note that the product now differs from the research arms: the product's Ask is an agent with tools; the study compares text-to-SQL arms on fixed inputs. The paper's system section must describe the product as built (ADR 006), not as the arms.
- `refinement/feedback.md` S11 ("validate the query before composing the answer") is met in the product by fixed tools whose SQL is reviewed code, by the guard on model-written SQL (safety, not meaning) and by figure cards that show what each figure is and its dates. The guard does not check a model's SQL for meaning; say so in the paper's threats to validity if product SQL appears there.

**Section 15, Track E**
- `evals/ask/`: the lab's 46 questions and fixture shop move in (build plan 4.0); the 22 existing cases convert to the figure-gold format; the scorer's `ask` suite is rewritten. Add `evals/ask/periods.jsonl` (40 period cases) and `evals/ask/help.jsonl` (help questions written by someone other than the passages' `asks` author).
- Cost of a full Ask pass: about **10,000 to 12,500 tokens a question** on the agent (measured, both forms, every model tried), about 400 for the reply step. 40 questions on one model is about 450,000 tokens: **three days of one model's free allowance**. Pace over days; re-score from saved replies.

**Section 17, Decisions**: add the rows of section 3 above, dated 3 December 2026.

**Section 18, Open items**
- Add "**Budgets** (owner, 3 December 2026: later; not a production app yet). Measured: an agent question costs 10,000 to 12,500 tokens and 3 to 6 model calls, so one account's daily allowance on one model answers about 16 to 20 questions. Production would need a paid plan, a cheaper step format or fewer calls per question. Decide before any pilot with shops."
- Add the gate's remaining runs (section 7 below) and the unmeasured items (section 8).
- Add "Groq terms of use: ledger figures now go to Groq; read the terms before real shop data" to the existing terms item.

**Section 19, Phase log**: Phase 4 row: "Designed 3 December 2026 ([ADR 006], [report], [build plan]); not started."

## 6. Amendments to other documents

| Document | Change |
| --- | --- |
| `docs/decisions/004-entry-graph.md` | Add under "Why this shape": "For Ask, ADR 006 (3 December 2026) reverses 'the model never calls the database': the Ask agent calls read-only tools. Entry is unchanged; tool calling is permitted for it later." **Done by this session** as a note. |
| `docs/Phase 1 Docs/Ask_Brainstorm_Handoff.md` | Corrections: the reader role reads the journal and lines (not the category); the gateway has one model per process today; there are more word lists than named (`reporting/language.py`); answers today are English only; Phase 1 reports run as the writer role in a read-only transaction. **Done by this session** as a dated correction block. |
| `docs/research/entry-pipeline-report.md` | Its rejection of a tool loop and of text-to-SQL was for entry; add one line that Ask chose differently (ADR 006) and why (questions need several lookups and the model reads results, entries do not). **Done by this session.** |
| `genai-practice-notes/genai-lessons-for-qwiklog.md` | Partly stale: its "no RAG, no agent" advice is overtaken for Ask. Mark per the stale-document rule. **Done by this session.** |
| `evals/README.md` | The `ask` suite changes (build plan 4.0). |
| `services/api/README` or API docs, if any describe `/api/ask` | The response shape changes in 4.10. |
| Memory and Phase 1 docs | No change needed. |

Not to be read or changed (prompt rule): `docs/course/`, `docs/assessment/`, `refinement/delivery.md`.

## 7. Runs still to do (the gate, build plan 4.9)

The lab measured a pilot, not the full grid: on 3 December 2026 the agent ran on 2 to 8 questions per form and model (21 question runs in all), the period reader on all 40 cases, retrieval on all 85 queries. The full grid (46 questions × 2 forms × 2 models, plus repeats) is about 2 million tokens, ten days of allowance. The harness resumes where a daily limit stops it. Commands, from `.local/ask-lab/` with the second account's key loaded (`set -a; . ../../.env; set +a; export ASKLAB_MODE=live ASKLAB_LIVE=yes`):

```
.venv/bin/python qwen_json.py question json                       # finish the Qwen JSON test (16 of 22 done)
.venv/bin/python qwen_json.py entry strict 15; .venv/bin/python qwen_json.py entry json 15   # entry's read schema, both modes
.venv/bin/python run.py x2 --arm B --model oss120 --set X3 --ids H01,H02,H03,H04,S07,S08   # hostile set first (reference model)
.venv/bin/python run.py x2 --arm A --model oss20 --set X3          # the same on the product candidate
.venv/bin/python run.py x2 --arm A --model oss20 --set all
.venv/bin/python run.py x2 --arm B --model oss20 --set all
ASKLAB_NO_STRICT=qwen/qwen3.8-27b .venv/bin/python run.py x2 --arm B --model qwen --set all
.venv/bin/python run.py x2 --arm A --model qwen --set all
.venv/bin/python run.py x2 --arm <winner> --model <winner> --set X2 --repeat 2   # run-to-run variation
.venv/bin/python run.py x4 --model oss20 --source runs/x2_<winner>.jsonl
.venv/bin/python run.py x5 --model oss20 --schema v3      # and v1, on any new period cases
.venv/bin/python score.py -v
```

Better: port the harness into `evals/ask/` first (task 4.0) and run the gate there, so the product's code is what is measured.

## 8. Still unmeasured

- **The hostile set (H01 to H04: change requests, another shop, an instruction in a question) was not run live**; the daily allowances ran out first. Run it before anything else at the gate.
- **The reply step on more than three current replies.**
- The SQL questions S07 and S08.
- Form A against form B on enough questions to apply the 3-in-30 rule (section 7).
- Follow-ups (Q33, Q34) and clarification replies, live.
- Run-to-run variation at temperature 0.
- Urdu-script questions on the agent (the lab's X2 runs were mostly Roman Urdu).
- Help retrieval on questions written by someone other than the `asks` author.
- Latency per question end to end (model seconds were recorded: about 4 to 8 s of model time per question).
- Whether the reply step keeps Urdu script for Urdu-script questions across many cases (spot-checked only).
- The knowledge base's passages do not exist yet; retrieval was measured on 25 lab passages.
