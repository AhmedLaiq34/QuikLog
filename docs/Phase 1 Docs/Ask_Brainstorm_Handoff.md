# Handoff: from Phase 1 to the design of Ask

**For:** the agent that designs the new Ask pipeline (a design session, not the orchestrator).
**Date:** 3 December 2026.
**Code described:** `main` at `12a858a`.

> **Corrections, 3 December 2026 (Ask design session).** This page was used and is now superseded for the design by [ADR 006](../decisions/006-ask-agent.md) and the [Ask build plan](../../QWIKLOG_BUILD_PLAN.md#11-phase-4-ask-reading-agent-and-reports). Checked against the code, five statements below need correcting:
> 1. The reader role **does read the journal and lines**: migration 002 grants it `ledger_journal (shop_id, event_id, party_id, account, delta_paisa)` and `ledger_lines (shop_id, event_id, product_id, stock_delta, quantity, net_paisa)` under the tenant row policy. What it cannot read is the expense `category` (added in 009) and most `ledger_events` columns. So supplier and tender figures are readable by the reader; expense categories are not.
> 2. The gateway uses **one model per process** (`QWIKLOG_GROQ_MODEL`) for every role; a model per role does not exist yet (Phase 3A task 3.1 step 6).
> 3. Besides `language.py` and `questions.py`'s word lists, `questions.py` also has regexes for "kab"/"when", "mujhe … dena", "tha/thi/was" and "kal".
> 4. Answers today are **English only**, written by templates in `reporting/answer.py`.
> 5. `report_sale_lines` leaves out a damaged sales return's lines, so product sales and shop net sales can differ for a damaged return.

The owner wants to ask the shop's ledger questions in Roman Urdu, by voice or text, and have the application find the answer. This page records what exists, what limits it and which rules and recorded decisions the idea touches. **It does not design anything.** The owner's words are in the prompt you were given.

## 1. How a question is answered today

```
browser (Questions.tsx, typed text only)
  -> POST /api/ask                       owner only (capability model.use)
  -> ask/questions.py                    ONE model call, question text in, typed QuestionPlan out
  -> code resolves the name, the period and the unit
  -> reporting/sql.py builds and validates the SQL      (the model writes no SQL)
  -> reader role, read-only transaction
  -> reporting/answer.py renders the answer and receipts by code
  -> audit tables questions and interpretations
```

| Part | What it does | File |
| --- | --- | --- |
| Plan | `operation` (stock, sold_quantity, net_sales, receivable, clarify_measure, clarify_period, unsupported), `entity`, `period`, `unit`, `whole_shop` | [questions.py](../../services/api/qwiklog/ask/questions.py) |
| Metrics | Four: stock, quantity sold, net sales, customer receivable | [registry.py](../../services/api/qwiklog/reporting/registry.py) |
| Names | Exact or prefix match on names and aliases, in code. Does not use the `pg_trgm` lookup | `questions.py`, [language.py](../../services/api/qwiklog/reporting/language.py) |
| Periods | Code reads the date words | `language.py` |
| Clarification | Signed continuation, 15 minutes, at most three replies | `ask/`, `main.py` |
| Answer | Written by code from executed rows, up to 8 receipts | [answer.py](../../services/api/qwiklog/reporting/answer.py) |

What it cannot answer: supplier balances, profit, expenses, purchases, cash, bank or wallet, comparisons, totals by group, two things at once, and anything about how the application works.

**Text-to-SQL is not in the product.** It exists only in the frozen research code (`services/api/qwiklog/research/`), as part of the paper's experiment.

**Known defects in this design:** `language.py` holds a spelling table and fuzzy matching, and `questions.py` holds word lists. Both break the later rule that no code interprets the user's language (build plan section 3 says they stay until a model pipeline matches them on the evaluation set).

## 2. What data exists to read

Phase 1 added much that Ask does not use yet.

| Function | Gives | File |
| --- | --- | --- |
| `reports.profit(start, end)` | Gross and net sales, returns, cost, gross profit, expenses by category, losses, operating profit | [reports.py](../../services/api/qwiklog/ledger/reports.py) |
| `reports.events(...)` | Entries filtered by kind, account, category, product, party, dates; paged | `reports.py` |
| `reports.tender_book(tender, ...)` | Opening, entries with running balance, closing for cash, bank or wallet | `reports.py` |
| `reports.stock()` | Quantity, value and average cost per product | `reports.py` |
| `reports.trial_balance(through)` | Balance of every account | `reports.py` |
| `statements.party_statement(party, ...)` | One customer's or supplier's entries and balance | [statements.py](../../services/api/qwiklog/ledger/statements.py) |
| `reporting.summary`, `receipt_detail` | Today's position; one receipt | [reporting.py](../../services/api/qwiklog/ledger/reporting.py) |
| `vocabulary.lookup.find` | Up to 8 records resembling search words (`pg_trgm`). Never chooses | [lookup.py](../../services/api/qwiklog/vocabulary/lookup.py) |

**Database access.** Row-level security is forced; the shop comes from the signed-in token, never from the model ([db.py](../../services/api/qwiklog/platform/db.py)).

| Role | Reads | Used by |
| --- | --- | --- |
| `qwiklog_reader` | shops, products, parties, the two term views, a few columns of `ledger_events`, and three report views (`report_stock_moves`, `report_sale_lines`, `report_customer_entries`). **No journal** | Ask, the entry lookup |
| `qwiklog_writer`, in a read-only repeatable-read transaction | The journal and the rest | The Phase 1 reports |

Reader sessions have a 5 second statement timeout. Profit, expenses, tender and supplier figures are not readable by the reader role today; changing that needs new grants or views in migration 010. Accounting meaning: [ADR 002](002-ledger.md).

Two accounting behaviours a user may well ask about: a reversal counts on the day it is posted, and profit depends on the costs and expenses the owner entered.

## 3. Building blocks and limits

| Thing | State |
| --- | --- |
| Model access | Only through [gateway.py](../../services/api/qwiklog/ai/gateway.py): one system and one user message, temperature 0, a strict JSON schema reply, 30 s timeout. **No tool calling and no multi-turn messages.** Roles are a fixed set (`entry`, `numbers`, `review`, `question`, `research`) |
| Models | `qwen/qwen3.8-27b` (default, preview), `openai/gpt-oss-120b`, `openai/gpt-oss-20b` |
| Allowances | 100,000 tokens a shop a day (shared with entries), 10 requests a minute a person, 50,000 a day for research. Qwen: 7,000 input and 1,000 output tokens a minute. One entry costs about 2,500 tokens, about 80 entries a day on one account. Today's one-call question cost about 311 tokens on 1 December |
| Orchestration | LangGraph 1.2.25 installed (`langchain-core` comes with it). The entry graph uses it only to run steps: code sets every edge; no model integration, checkpointer or tracing ([graph.py](../../services/api/qwiklog/capture/graph.py), [ADR 004 part 1](../decisions/004-entry-graph.md)) |
| Embeddings and vectors | **None installed.** No embedding or vector library. **pgvector is not available**: the embedded PostgreSQL ships `pg_trgm` only. Whether Groq's free tier offers embeddings: not checked |
| Urdu script | The database uses the C locale, so `pg_trgm` ignores Urdu letters; the lookup finds exact Urdu matches in Python |
| Development machine | 16 cores, 31 GiB RAM, NVIDIA T1200 (4 GB), 225 GB free disk. The product must eventually fit one Docker Compose host |
| Voice | `POST /api/transcribe` with `whisper-large-v3-turbo`, off by default, **never run against Groq**. Which script it returns for Urdu speech is unknown. FFmpeg is not installed. The recorder is on the entry screen only; **the Ask screen has no voice** |
| Knowledge base | None. README and `refinement/` are written for developers, not shopkeepers |
| Evaluation | [evals/ask/dev.jsonl](../../evals/ask/dev.jsonl): 22 cases, one author, not reviewed. Target 60 development, 40 validation, 40 test |
| Tests and CI | Never call a model; recorded or stubbed replies. CI runs on GitHub free minutes |

**What leaves for Groq today.** Ask sends the question (and, for a follow-up, the earlier words and a fixed clarification text). The entry pipeline sends the sentence and, to its review step, the names and units of the few matching records. **No balance or ledger figure is ever sent.**

## 4. Rules and recorded decisions the idea touches

Surface each of these to the owner. Do not settle them quietly.

| Rule or decision | Source | How the idea touches it |
| --- | --- | --- |
| The model does not call tools: graph edges call Python functions, and no MCP server | Owner, 1 December, build plan section 17. Recorded while designing entry | The owner now asks for an agent with tools. A change to record, with its scope (Ask only, or entry too) |
| Model-written SQL and a tool-calling agent loop were rejected | [Entry pipeline report](../research/entry-pipeline-report.md), for entry | The reasons should be weighed again for questions, not assumed either way |
| Ask: "the model produces a typed plan, and code builds and validates the SQL" | Build plan Phase 4, task 3 | The owner mentions text-to-SQL. It is not what the plan or the product does today |
| The model interprets words, Python validates, PostgreSQL computes every amount | Build plan section 3 | A model that writes the answer's prose must not compute, round or invent a figure |
| No code interprets the user's language | Build plan section 3 | Affects keyword search over the user's own words, routing by words, date parsing and spelling tables. Fixed lookups on search words **the model wrote** are allowed |
| No fallbacks unless they make sense; report and register each | `CLAUDE.md`, build plan section 3 | For example "no relevant passage found" or "tool failed" must not become a quiet substitute |
| Sending shop sentences, including names, to Groq is accepted for development only | Build plan section 3 | Tool results would add balances, names and amounts. That is more than what was accepted |
| Zero spend | Build plan section 3 | Embedding model, reranker and vector store must be free; extra calls compete with entries |
| Least privilege; posting needs an explicit action | Build plan section 3 | Ask must be unable to write, by database role and not only by prompt |
| Prompts, schemas and models are versioned and re-evaluated | Build plan section 3 | Applies to knowledge-base chunks and the embedding model too |
| Research code and results are frozen | Build plan section 3 | Do not reuse by editing `research/` |
| Only the owner uses the model | Owner, 30 November | A viewer cannot ask |

Also: shop names and aliases, and any retrieved passage, are untrusted text for the model (`[15-2 s11]`).

## 5. Where this sits in the plan

- It is **Phase 4 (Ask and reports)**, [build plan](../../QWIKLOG_BUILD_PLAN.md) section 11, with voice questions that the plan puts after Phase 5.
- Phase 4's entry conditions are Phase 1 merged (met), Phase 2.3 merged (**not met**: only the lookup is built) and **ADR 004 part 2 approved (not written)**.
- The plan's Phase 4 does not include a knowledge base, retrieval over documents or explanations of how the application works. Those are new.
- Research track: the paper's question is about retrieval for text-to-SQL in Roman Urdu (`refinement/retrieval.md`, build plan section 14). R1 is scheduled after Phase 4, so the design of Ask may affect it.

Re-ordering the plan is the orchestrator's and the owner's call. Say what your design needs first; do not edit the plan.

## 6. Reading for the design

| What | Where |
| --- | --- |
| Lectures (8 decks, git-ignored, never commit) | `course-lectures/`. Deck map in the practice notes, section 16 |
| Retrieval, hybrid, RRF, query rewriting, reranking | `[14-1 s7]` to `[14-1 s18]` |
| Knowledge engineering, chunking, metadata, embeddings, vector indexes | `[13-2 s4]` to `[13-2 s24]` |
| Agentic against workflow, tools, failure modes | `[14-2 s10]` to `[14-2 s16]`, `[16-2 s20]` |
| Retrieval and generation evaluation | `[14-2 s23]` to `[14-2 s27]` |
| Structured output, prompt evaluation, injection, context | `[15-1 s24]` to `[15-1 s26]`, `[15-2 s5]` to `[15-2 s12]` |
| Production architecture, security, operations | `[16-2 s19]`, `[16-2 s28]` to `[16-2 s31]` |
| Earlier notes on the lectures | [genai-lessons-for-qwiklog.md](../../genai-practice-notes/genai-lessons-for-qwiklog.md). Written 30 November, **before** the entry graph and the no-code-parsing rule: its "normalise in Python" advice is overruled, and its "no document RAG" was about shop figures |
| Specifications | `refinement/retrieval.md`, `language.md`, `evaluation.md`, `bookkeeping.md` |
| How the last design went | `docs/research/` (report, notes, experiment), [ADR 004 part 1](../decisions/004-entry-graph.md), `docs/implementation/phases/` (plan, then contracts) |

The lectures do **not** cover text-to-SQL or SQL safety, Roman Urdu, speech quality or clarification dialogue (practice notes, section 2). Those need other sources.

## 7. Not known, and worth measuring early

- What Whisper returns for a spoken Roman Urdu or Urdu question, and how it spells names.
- Whether any free embedding model can match a Roman Urdu question to a passage, in either script.
- Tokens per question for a multi-step design, against the daily allowance.
- Whether the current models call tools or choose tools reliably through Groq.
- How well anything does on questions it was not tuned on. Today's call got 22 of 22 development questions exactly right on 1 December ([measurements](../Phase%200%20Docs/001-groq-free-tier-measurements.md)), on sentences its prompt was tuned against.
