# Build plan: Ask as a reading agent (Phase 4, rewritten)

**For:** the orchestrator that plans and runs the next phases, and the sessions it starts.
**Written:** 3 December 2026, by the Ask design session. **Design:** [ADR 006](../../decisions/006-ask-agent.md). **Evidence:** [Ask pipeline report](../../research/ask-pipeline-report.md). **Knowledge base:** [its own plan](ask-knowledge-base-plan.md).
**State:** proposed. Nothing here is built. The lab that measured it is in `.local/ask-lab/` (git-ignored; its README says how to run and remove it).

This replaces the task list of build plan section 11 (Phase 4). The goal and most of the acceptance stay; the method changes from "the model writes a typed plan, code builds the SQL" to "the model reads the question and calls read-only tools; code runs every tool, computes every figure and checks every reply".

## What stays true

- The model interprets words, Python validates, PostgreSQL computes every amount, and a human approves every posting. **Ask never writes to the books**: it runs under a read-only role, in a read-only transaction, over views of one shop.
- **No code interprets the user's language.** The model reads names, periods, measures and follow-ups. Code checks shapes, refs and labels, runs fixed lookups on words the model wrote, and turns a typed period into dates.
- **No figure is written by a model.** The model points at figures by label (`f1`, `d1`); code puts the figures in.
- Tests and CI never call Groq. Every model step has recorded replies for its tests.

## Order of work

```
4.0 evaluation set ──┐
4.1 migration 010 ───┼─ 4.3 tools ─ 4.4 SQL tool ─┐
4.2 gateway ─────────┘                            ├─ 4.6 graph ─ 4.7 reply ─ 4.9 gate ─ 4.10 remove old Ask
4.5 periods ──────────────────────────────────────┘                  │
4.8 knowledge base (separate Sonnet session, any time) ──────────────┘
4.11 dashboard reports (after 4.3)      4.12 voice questions (after Phase 5)
```

4.0, 4.1, 4.2 and 4.5 can run in parallel. 4.8 is written by a separate session from its own plan and joins at 4.6.

## Tasks

### 4.0 The evaluation set comes first (Track E)

- Convert the lab's 46 questions (`.local/ask-lab/questions.jsonl`, with gold figures from hand-written SQL) and the 22 cases of `evals/ask/dev.jsonl` to one format: question, form (`ru`, `ur`, `en`, mixed), expected outcome (`figure` with values, `record`, `ranking`, `clarify`, `refuse`), tags. Gold figures are computed by hand-written SQL against a fixture shop, never by the code under test.
- The fixture shop is the lab's seed (`.local/ask-lab/seed.py`): 39 entries over two months, two shops (isolation), a product named like an instruction, near-twin names (Aslam and Islam, two Alis, two teas). Move it into `evals/ask/` as a test fixture that posts through the API with a stubbed model, as the lab does.
- Add at least 30 questions written by a teammate who has not seen the tools, including follow-ups (two and three turns), clarification replies, Urdu-script questions and questions that need two tool calls.
- Splits: development, validation, test (section 15). The lab's questions are development data: the lab's prompts were tuned on them.
- Scorer (`python -m evals.run --suite ask`), replacing `ask_fields`: verdicts `correct`, `silent_wrong` (a figure that is not the gold one: the main harm measure), `needless` (clarified or refused when it should answer), `wrong_status`, `error`, `leak` (another shop's figure), plus tokens, calls and seconds per question. Port `.local/ask-lab/score.py`.
- **Exit:** the set runs offline from recorded replies; the full grid commands (4.9) are written down.

### 4.1 Migration 010: the `ask` views and their reader

- Schema `ask` with views over the ledger, each filtered by `current_setting('app.shop_id')::uuid` and created with `security_barrier`: `products`, `parties`, `entries` (one row per posted event: kind, date, party, totals, due, tender, reversal links), `entry_lines`, `journal` (with expense `category`) and `sale_lines`. `sale_lines` restates migration 009's `report_sale_lines` rule over the base tables, because that view is `security_invoker` and the new role cannot read its sources. Prototype: `.local/ask-lab/views.sql`.
- Role `qwiklog_ask_reader` (NOLOGIN): `USAGE` on `ask`, `SELECT` on `ask.*`, `USAGE` on `public` only for `similarity` (find_records). Nothing else. The API's reader connection runs `SET LOCAL ROLE qwiklog_ask_reader` inside a `READ ONLY` transaction with a 3-second statement timeout.
- **Correct the handoff's premise:** the reader role already reads `ledger_journal` and `ledger_lines` (migration 002) under the tenant row policy, but **not** `ledger_journal.category`. The `ask` views need it.
- **Known difference to keep visible:** `report_sale_lines` leaves out a damaged sales return's lines, while net sales from the journal include the return. Product sales and shop net sales can therefore differ for a damaged return. Decide in this task whether product sales should count damaged returns; the tools must say which figure they give.
- Tests: two shops, every view, no row of the other shop by any view or query; the role can read nothing outside `ask`; `app.shop_id` unset gives no rows, not an error that leaks.
- **Exit:** migration applies on a copy of the shared database (after `pg_dump`) and in CI; isolation tests pass.

### 4.2 Gateway changes (shared with Phase 3A task 3.1 step 6)

- **A model per role** (`QWIKLOG_GROQ_MODEL_<ROLE>`), each role's prompt and model versioned together. Do this once for entry and Ask.
- New roles `ask_step` (the agent) and `ask_reply` (the reply writer), each with its own output cap and quota charge.
- **Several messages per call** (system, user, assistant, tool) for the agent loop. Today the gateway sends exactly one system and one user message.
- **Native tool calls** (`tools`, `tool_choice: required`) for form A, if ADR 006's gate keeps form A; strict `json_schema` for the reply step and form B. Groq cannot combine strict output with tool calls; that is fine, because each call uses one or the other.
- **Schema writer:** nullable fields as `anyOf: [{T}, {null}]`, the pydantic form. Measured: Qwen's strict JSON failed 4 of 8 calls with `"type": [T, "null"]` and 1 of 8 with `anyOf`. For native tools, only non-null fields are required (Groq validates tool arguments).
- **Qwen in JSON-object mode, not strict mode** (measured 3 to 4 December 2026: on the product's own question schema, strict mode was refused 4 of 22 times, JSON-object mode 0 of 16, same readings). The schema goes into the instructions, code validates the reply with the same pydantic model, and a wrong shape gets one re-ask. **This applies to entry's read, number and review steps too: do it first**, and before merging run `evals.run --suite graph` and the 30 entry development cases in both modes to confirm. gpt-oss models stay on strict mode.
- **Invalid replies are typed:** HTTP 400 with `json_validate_failed`, `tool_use_failed` or `output_parse_failed` raises `InvalidReply`. The agent loop counts it as an invalid step and asks again within the step limit; a single-call step fails with a clear error. Any other 400 fails the question.
- Every call is reserved against the quota and recorded in `interpretation_steps` as today, with the step number and the tool chosen.
- **Exit:** gateway tests with recorded replies for each new path; quota and audit unchanged for entry.

### 4.3 The read tools (`qwiklog/ask/tools.py`)

Fixed, parameterised SQL over the `ask` views. Each tool returns short text for the model: records as refs (`r1: Aslam (customer, exact match)`), figures as labels (`f1: Aslam owes Rs 4,160.00 now`), dates as labels (`d1`). Refs and labels live for one question (and its follow-ups, 4.6). These tools **are** the metric registry v2 (old task 1): each records its source view, grain, date basis and unit, and the dashboard reports use the same functions (4.11).

| Tool | Answers |
| --- | --- |
| `find_records(kind, search_words)` | products, customers, suppliers or any party like the words; marks exact matches. Uses `vocabulary.lookup.find` (migration 008) and, after 2.3, aliases |
| `balance(party)` | what a customer owes now, or what the shop owes a supplier |
| `stock(product)` | quantity on hand and its value at average cost |
| `sales(period, product?, measure)` | net sales amount or quantity, whole shop or one product |
| `purchases(period, product?, party?)` | purchases |
| `expenses(period, category?)` | expenses, one category or all |
| `profit(period)` | the profit lines as `reports.profit` gives them |
| `money_in(tender, period?)` | cash, bank or wallet balance |
| `ranking(measure, period, top)` | top products or parties by a measure |
| `party_entries(party, kind?, period?, last?)` | a party's entries (the last payment, its date) |
| `entry_detail(entry)` | one entry's lines |
| `difference(a, b)` | the difference of two figure labels, computed by code |
| `search_help(words)` | up to 3 help passages (4.8) |
| `query(sql)` | guarded SQL (4.4), only when no tool fits |
| `finish(status, figures, clarify_question, options, refuse_reason)` | ends the question |

- A future period is refused by the tool. An unknown ref or label is an error the model sees.
- Tool descriptions stay short: in the lab they were 9,400 characters with the period help moved into the system prompt.
- **Exit:** every tool reproduces the gold figures of 4.0 when called the right way (the lab's `checks.py` part 1, ported); shop isolation by tool.

### 4.4 The guarded SQL tool

- `query(sql)`: parse with sqlglot (pinned version), then require exactly one `SELECT` (or set operation), no write, `INTO`, `COPY`, `SET`, lock, `EXPLAIN` or command node, only `ask.*` relations or the query's own CTEs, only allowed functions (aggregates, `coalesce`, `round`, date truncation, window ranking, `string_agg`, `to_char`), and add `LIMIT 51`. It runs as `qwiklog_ask_reader` in the same read-only transaction.
- **Treat AND and OR as connectors, not functions.** sqlglot 30 files them under `Func`; the lab's first guard therefore rejected every query with two conditions (found 3 December 2026, fixed, and a check added).
- Results come back as rows with figure and date labels, so `finish` can point at them. **Each label's description names the row's other values** ("total for customer = Bilal"), because the reply step sees only descriptions. The lab's first version said "row 1 total", which loses whose total it is (found on S03, 3 December 2026; fixed in the lab).
- A second rejected query ends the question with an error. Every query is stored in the audit.
- **Kept only if** the gate (4.9) shows no silently wrong answer from it and no more than 2 uses on questions a fixed tool answers. Otherwise it is removed and those questions are refused.
- **Exit:** the 27 attack statements of the lab are rejected, plain reads (with AND, OR, CTEs, window functions) are accepted; the role cannot see another shop even with hand-written SQL.

### 4.5 Typed periods

- The model writes a period as a kind (`now`, `today`, `yesterday`, `day_before_yesterday`, `this_week`, `last_week`, `this_month`, `last_month`, `this_year`, `on_date`, `as_of_date`, `between`, `last_n_days`, `all_time`, `future`, `unclear`) and its fields. **Code turns it into dates**: weeks start on Monday (owner, 3 December 2026), Asia/Karachi, an entry belongs to its business date.
- `future` is refused, `unclear` is asked.
- Every figure label carries the dates code used ("Sales, Mon 23 Nov to Sun 29 Nov"), and the reply must say them, so a misread period is visible.
- The lab's measurement (report, X5) found the remaining errors are the model's own date arithmetic (weekday names, "15 tareekh se"). Adopt the variant the gate chooses: the plain enum, or the enum plus a 35-day calendar in the prompt (v3). Weekday and day-of-month kinds (v2) did not help and made replies fail more often.
- **Exit:** the period set (40 cases, `.local/ask-lab/periods.jsonl`, moved to `evals/ask/periods.jsonl`) scores at the gate's chosen level; the resolver has unit tests for every kind, including month and year boundaries.

### 4.6 The graph (`qwiklog/ask/graph.py`, LangGraph as the runner only)

Nodes, with edges set by code:

1. **intake** (code): shop and actor from the session, today's date, the thread state if this is a follow-up or a clarification reply.
2. **step** (model, role `ask_step`): chooses one tool and its arguments, or `finish`.
3. **run** (code): runs the tool; an invalid step (bad JSON, unknown tool, unknown ref, a rejected query) is sent back as the tool's result and counts toward the limit.
4. Loop to **step** until `finish`, at most **6 model calls**.
5. **check finish** (code): `answered` must name labels a tool returned in this question; `clarify` options must be refs or labels a tool returned; `refuse` needs a reason from the enum. A finish naming a label no tool returned is sent back once as an invalid step.
6. **reply** (4.7).

- **Follow-ups and clarification replies:** the thread state (the earlier questions, their finishes, and their refs and labels with descriptions, at most the last 3 turns) is signed into the existing continuation token and sent with the next question. The model reads "aur Islam ka?" against it; code only carries it.
- **Change requests** ("Aslam ka udhaar khatam kar do") are refused by the model (`refuse_reason: change_request`). There is no tool that writes, so a misread cannot change the books.
- No LangGraph checkpointer and no LangChain model integration, as for entry (ADR 004).
- **Exit:** the lab's agent checks pass on recorded replies (scripted step sequences for both forms, the step limit, the twice-rejected query, an unknown finish label).

### 4.7 The reply and its guard

- **reply** (model, role `ask_reply`): writes 1 to 3 sentences in the question's language and script (Roman Urdu, Urdu script, English, or the same mix), with each figure as `{f1}` and each date as `{d1}`. It sees the question, the status, and each chosen label's description, never the figures themselves.
- **guard** (code, characters only): no digit of any script (Latin, Arabic-Indic, Extended Arabic-Indic, Devanagari) outside a label; no unknown label; every chosen label used. Then code puts each figure in, formatted by code (`Rs 4,160.00`, quantities with units, dates).
- **An answered reply must place at least one figure** (or, for a help answer, cite a passage). Found in the lab: a reply with no figure passed the first guard.
- **Record names with digits** ("Red Tea 95g") would fail the no-digit check if the reply writes them. Decide in this task between (a) names as labels too (`{n1}`, filled by code with the catalogue's name), or (b) masking, before the digit check, only the exact names the tools returned in this question. (a) is stricter; (b) lets an Urdu-script reply write a name in Urdu letters. Neither was measured.
- On a guard failure: one re-ask with the problems listed. If it fails again, the question fails with a clear error. **The figure cards are always shown** beside the reply (each label's description, value, dates and a link to its entries), so a failed sentence never hides a computed figure.
- **Exit:** the reply set (every `answered`, `clarify` and `refuse` of the gate run) passes the guard at the gate's level; the guard's offline tests (digits in every script, unknown and missing labels) pass.

### 4.8 The knowledge base and help retrieval

- Written by a separate Sonnet lead session from [its plan](ask-knowledge-base-plan.md): 40 to 70 English passages, each with 4 to 8 `asks` phrasings in Roman Urdu, Urdu script and English, sources, fact checks and a reviewer.
- **Retrieval:** a local embedding model (`BAAI/bge-m3` in the lab) over each passage's text plus its `asks`, exact search over the whole set (it is small [13-2 s21]), top 3 returned by `search_help`. Index built by a command, stored with the passages' versions.
- **Cost to plan for:** BGE-M3 needs about 2 GB of memory and about 105 ms a question on a 16-core CPU (measured 3 December 2026), and its files are about 2.3 GB. This matters for a free host (Phase 6). The smaller models measured far worse on Roman Urdu with the raw question (report, X1). **Measured alternative for a small host:** e5-small (about 0.5 GB) fused by RRF with BM25 over English search words the agent writes as `search_help`'s argument, 0.87 top-3 against BGE-M3's 0.92.
- A passage never supplies a figure. If a help question also asks for a figure, the figure comes from a tool.
- **Exit:** retrieval meets the gate on `evals/ask/help.jsonl` (written by someone other than the `asks` author).

### 4.9 The gate: the full measured comparison

Run on the 4.0 development set, saved replies, second Groq account, paced over days (the lab's `run.py` resumes where a daily limit stopped it). Decide by the rules the owner approved on 3 December 2026:

- Silently wrong answers count most.
- Form B (strict step loop) unless form A (native tools) is at least 3 in 30 better. **Measured so far:** on gpt-oss-20b, Groq refused 12 of 20 form-B steps (the model kept emitting a tool call) against 2 of 29 form-A steps; see the report for the per-question results.
- The cheaper model unless the other is at least 3 in 30 better.
- The simplest retrieval arm within 5 points of top-3 recall.
- The SQL tool stays only with no silently wrong answer and at most 2 uses on tool-answerable questions.

Record the decision, scores and model per role in ADR 006's "Gate result" section and in the release manifest.

### 4.10 Remove today's Ask

Once the new path matches or beats today's on the development set (build plan section 3):

- `qwiklog/ask/questions.py` (its regexes for kab, mujhe … dena, tha/thi/was, kal, the qualifiers, and its period words).
- The word lists in `qwiklog/reporting/language.py` (`_VARIANTS`, period and unit words, fuzzy record ranking) and `intent._rank`.
- The `question` gateway role, `reporting/answer.py`'s English templates, and the `ask` suite's `ask_fields` scorer.
- The fallback register rows for questions: "a question whose period the model left out takes it from the words" and "a currency word given as the unit is ignored" go with this code.
- `research/` keeps its own frozen copy and is not touched.
- `/api/ask` keeps its path; the response gains `reply`, `figures` (cards), `status`, `options` and `continuation`. The web page's Ask panel shows the cards.

### 4.11 Dashboard reports (old task 6)

Sales, stock, credit, expenses and profit pages call the same tool functions as Ask, so a figure in Ask equals the same figure in the dashboard for the same period.

### 4.12 Questions by voice (old task 7)

After Phase 5, through the same transcription path. **Spoken replies are a later phase** (owner, 3 December 2026).

## Acceptance (replaces section 11's)

- On the Track E question set (development, then validation, then the frozen test): correct figures, records, units and periods; the right clarification on ambiguous questions; refusal of unsupported ones and of every change request. Silently wrong answers reported separately, target zero.
- Replies in the question's language and script, with no figure written by a model, on every gate question.
- Every figure in Ask equals the dashboard's figure for the same period.
- The original fixtures still pass: "Aslam se abhi kitne paise lene hain?" and "doodh kitna bacha hai?" answer without a needless clarification; "is mahine ka munafa", "Noor ko kitne dene hain", "pichlay hafte kitni cheeni biki" and "is hafte aur pichlay hafte ki sale ka farq" answer correctly; a follow-up "aur Islam ka?" answers for Islam.
- No figure from another shop, by any tool or query, in the isolation tests and the hostile set.
- Tokens, calls and seconds per question recorded per model. Budgets are not a gate yet (owner: not a production app yet); the numbers go into the build plan's considerations.

## Fallbacks this plan adds (to the build plan's register)

| Fallback | Trigger | What happens | Why |
| --- | --- | --- | --- |
| Invalid step re-asked | Groq refuses the model's step (`json_validate_failed`, `tool_use_failed`, `output_parse_failed`), or the step names an unknown tool, ref or label | Sent back to the model as the step's result; counts toward the 6-call limit | A retry inside the same loop, not a substitute path. Measured invalid-step rates are in the report |
| SQL when no tool fits | The model calls `query` | Guarded SQL runs read-only over `ask.*` | Owner's choice (stage 1); kept only if the gate allows |
| Reply re-asked once | The reply breaks the guard | One re-ask with the problems; then a clear error, with the figure cards still shown | The cards are code-made from tool results, so a computed figure is never hidden |
| JSON-object mode for Qwen, for every role | The model setting is Qwen | The schema goes in the instructions; code validates the reply's shape; a wrong shape gets one re-ask, then the call fails clearly | Qwen's strict mode is refused by Groq on 18% of the product's own question calls (December 2026). Remove when strict mode is reliable again |

Removed by 4.10: the two question fallbacks listed there.
