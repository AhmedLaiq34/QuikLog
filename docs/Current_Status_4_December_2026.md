# Enterlogue: current status, 5 December 2026

> **6 December 2026: scope cut for submission.** The owner cut the plan to a research study, the Ask agent shown live, and the paper. [The submission plan](../NEW_PROPOSED_CUT_DOWN_PLAN.md) now governs and overrides the phase plans and the phase map below. Sections 0 and 7.3 show the real state of `main` (`0026e76`); other sections are as written on 5 December.

*Updated 5 December 2026, after the plan and the Qwen fix (G1) were merged. The file name keeps "4 December" so that existing links work.*

**Who this is for.** Two teammates who will clone the repository and start working with nobody to ask, **and the AI agents they use**. You know Python and the course. You do not know this project's history. Everything below is in plain language with shop examples: **Aslam** (a customer who owes money), **Noor** (a supplier), and sugar and milk.

**How to read it.** Everyone reads [Start here](#start-here-how-to-find-every-other-document) first, then sections 0, 1, 2, 8 and 9. Use the rest as a reference. Every section points to the document that holds the detail. Where this page and the code disagree, the code is right; tell the owner and fix the page.

## Contents

- [Start here: how to find every other document](#start-here-how-to-find-every-other-document)

0. [Read this first](#0-read-this-first)
1. [What Enterlogue is](#1-what-qwiklog-is)
2. [The rules nobody may break](#2-the-rules-nobody-may-break)
3. [What is built and merged on `main`](#3-what-is-built-and-merged-on-main)
4. [The Qwen fix (G1)](#4-the-qwen-fix-g1)
5. [G1 live check: results, and what is still unchecked](#5-g1-live-check-results-and-what-is-still-unchecked)
6. [What is designed but not built](#6-what-is-designed-but-not-built)
7. [The plan](#7-the-plan)
8. [Getting started, step by step, on a fresh machine](#8-getting-started-step-by-step-on-a-fresh-machine)
9. [Your first tasks, per stream](#9-your-first-tasks-per-stream)
10. [Live model runs](#10-live-model-runs)
11. [Decisions already made](#11-decisions-already-made)
12. [Open questions for the owner](#12-open-questions-for-the-owner-with-the-recommended-default)
13. [Known risks and problems](#13-known-risks-and-problems)
14. [Fallback register summary](#14-fallback-register-summary)
15. [Where everything is](#15-where-everything-is)
16. [Glossary](#16-glossary)
17. [How to work with the plan](#17-how-to-work-with-the-plan)

---

## Start here: how to find every other document

This page is the entry point. It does not repeat the plans. It tells you which one to open, and when.

### The documents, from the top down

| Level | Document | It decides | When two disagree |
| --- | --- | --- | --- |
| 1 | This page | Nothing. It says where the project is and where to look | The documents below win |
| 2 | [`QWIKLOG_BUILD_PLAN.md`](../QWIKLOG_BUILD_PLAN.md), the **build plan** (the large one) | Phases, order, rules, decisions, acceptance checks, the fallback register | Wins over a phase plan on **what** and **why** |
| 3 | [`docs/implementation/phases/`](implementation/phases/), the **phase plans** (the smaller ones) | The steps of one phase: files, contracts, tests, exit checks | Wins on **how**, inside what the build plan says. Migration numbers: section 7 of this page and build plan section 3 |
| 4 | Decisions and specifications ([`docs/decisions/`](decisions/), [`refinement/`](../refinement/), ADR 001 and 002 in the phase folders) | One design each | A step names the ones it needs |
| 5 | The code and its tests | What actually happens today | The code is right about today. Fix the document |

### How the build plan is used to make and run the smaller plans

1. **The build plan comes first.** It names each phase, its tasks and what "done" means.
2. **A phase plan is derived from one phase of it.** It splits the phase into steps of one pull request each, with files, tests, an exit check, migrations, fallbacks, risks and questions for the owner. **All the phases have one already** (section 7.2), so do not write a competing plan.
3. **Before starting a phase,** read its phase plan, check its entry conditions against `main`, and agree the task list with the owner. The plan is a proposal until then.
4. **Do one step at a time:** branch, build, test, run the exit check, open a pull request.
5. **If the code shows the plan is wrong:** a detail inside the step is fixed in the phase plan, in the same pull request. A change to scope, order, a rule or a decision goes into the build plan first (with the owner's agreement), then into every phase plan it affects.
6. **If a phase ever needs a new or replacement plan,** write it from its build plan section in the same shape, and do not contradict sections 3 (rules, fallbacks) or 17 (decisions).
7. **When a step lands,** record it in build plan section 19 (the phase log). When the phase closes, move what is still true into the build plan and delete the phase plan.

### What to read for your task

Read the first row once, then only your row.

| Your task | Build plan sections | Phase plan | Also |
| --- | --- | --- | --- |
| **Everyone, once** | 1 to 6 | | Sections 2, 8 and 9 of this page; [`CLAUDE.md`](../CLAUDE.md) |
| Gateway, models (G) | 10, Task G | [`task-g-gateway.md`](implementation/phases/task-g-gateway.md) | [ADR 001](Phase%200%20Docs/001-groq-free-tier-measurements.md); sections 4 and 5 of this page |
| Typed entry (3A, 3B) | 10 | [`phase-3-entry.md`](implementation/phases/phase-3-entry.md) | [ADR 004](decisions/004-entry-graph.md); [`refinement/language.md`](../refinement/language.md) |
| Ask (Phase 4) | 11 | [`phase-4-ask.md`](implementation/phases/phase-4-ask.md) | [ADR 006](decisions/006-ask-agent.md); [Ask report](research/ask-pipeline-report.md); [knowledge base](implementation/phases/ask-knowledge-base-plan.md); [lab](../evals/ask/lab/README_TRACKED.md) |
| Accounts, catalogue (Phase 2) | 9 | [`phase-2-accounts.md`](implementation/phases/phase-2-accounts.md) | [`db/README.md`](../db/README.md) |
| Anything touching the ledger | 3, 8 | The step's own plan | [ADR 002](Phase%201%20Docs/002-ledger.md); [`refinement/bookkeeping.md`](../refinement/bookkeeping.md) |
| Voice (Phase 5) | 12 | [`phase-5-voice.md`](implementation/phases/phase-5-voice.md) | |
| Telegram, release (Phase 6) | 13 | [`phase-6-release.md`](implementation/phases/phase-6-release.md) | |
| Evaluation data | 15 | [`track-e-evaluation.md`](implementation/phases/track-e-evaluation.md) | [`evals/README.md`](../evals/README.md) |
| Research and paper | 14 | [`research-r0-r3.md`](implementation/phases/research-r0-r3.md) | [`research/README.md`](../research/README.md); [`refinement/evaluation.md`](../refinement/evaluation.md) |
| Web pages | The phase's section | The phase's plan | [`apps/web/AGENTS.md`](../apps/web/AGENTS.md) |

### If you are an AI agent

1. Read, in this order: [`CLAUDE.md`](../CLAUDE.md), this section, section 2 (the rules), your stream's tasks in section 9, then only your row above. Do not read every plan.
2. Ask your user which stream and step you are on if they have not said. Check the build plan's phase log (section 19), `git log` and open pull requests so you do not redo or collide with work.
3. Check what a plan says about the code against the code before you rely on it.
4. **Ask your user before:** any live model call; committing, pushing or merging; applying a migration to a database they use; changing a rule, a decision, or the scope of a step.
5. **Never:** read or print `.env` or a key; add a co-author line to a commit; edit an applied migration; add a fallback without registering and reporting it; write code that interprets the user's language; read `docs/course/`, `docs/assessment/` or `refinement/delivery.md`.
6. Report what ran and what it printed. If an exit check did not run, say so.

### A first message you can paste to your agent

> Read `docs/Current_Status_4_December_2026.md`: "Start here", section 2 and section 9. I am on stream ___. Find my next step, read the build plan section and phase plan it names, check its entry conditions against `main`, and give me the task list before writing any code.

---

## 0. Read this first

### The five facts that matter most

1. **Enterlogue is a digital khata for kiryana shops.** The owner types or says "Aslam ko do doodh udhaar diye". A language model reads it. A card appears. The owner checks it and approves. Only then does it become a record in the books. PostgreSQL does all the arithmetic.
2. **Built and merged on `main` (6 December 2026):** Phases 0 and 1, the entry graph, Task G (G1, G1.5, G2, G3, G4a, G4b with migration 011), Phase 4 steps 1 to 15 and 17 to 19 (Ask's views, tools, SQL search, agent loop, service, reply, scorer, help hook, dashboard measures and the panel, not yet mounted) and Phase 2 steps 1 to 6 (accounts, sessions, sign-in endpoints, shops, members, invitations, API tokens; migrations 012 and 013). G1's entry check ran on 27 of 30 cases. **Not built:** Phase 4 steps 16, 20, 21 and 22, 3A, 3B, Phase 2 steps 7 onwards, Phases 5 and 6 and the research study. Under the submission plan only the study, Phase 4 steps 20 (reduced), 21 and 22, and the paper go ahead.
3. **Nobody except the owner has reviewed any of it.** You are the first other readers. If something looks wrong, say so.
4. **No code may interpret the user's language, and nothing may spend money.** Section 2 explains both. They shape almost every design choice.
5. **Every live call to the language models needs the owner's go-ahead.** Tests never call them.

### What is on GitHub (6 December 2026)

| Branch | What it holds | State |
| --- | --- | --- |
| `main` (`0026e76`) | Phase 0, the entry graph, Phase 1, Task G (G1 to G4b), Phase 4 steps 1 to 15 and 17 to 19, Phase 2 steps 1 to 6, the Ask design (ADR 006, the lab report), the build plan, the phase plans, the submission plan, the tracked Ask lab (`evals/ask/lab/`) and this page | **This is what a fresh clone gives you. Branch from here** |
| Open pull requests 56, 58, 59 (3A) and 57 (Phase 6, Compose) | 3A steps A1 to A3 and the Compose stack | **Built, CI green: kept, to be reviewed and merged** (only unbuilt work is cut for submission). Previously written as parked; corrected the same day |
| `fix/qwen-json-mode`, `plan/rebuild`, `docs/phase-1`, `phase-0/*`, `graph/*`, `phase-1/ledger`, `plan/*`, `fix/phase-0-fix-pass`, `docs/mark-stale` | Old, merged work branches | Do not branch from them. Safe to delete once the owner agrees |

### What to do on day one

| Order | Do | Section |
| --- | --- | --- |
| 1 | Read sections 1 and 2 | here |
| 2 | Clone, install, start the database, run the tests | [8](#8-getting-started-step-by-step-on-a-fresh-machine) |
| 3 | Open the app and enter the sugar example in the browser (section 8, step 11) | 8 |
| 4 | Agree with the owner which stream (A, B or C) each of you takes | [7](#7-the-plan), [12](#12-open-questions-for-the-owner-with-the-recommended-default) |
| 5 | Read your stream's first tasks and the plan file they name | [9](#9-your-first-tasks-per-stream) |
| 6 | Get your own free Groq key (never share one) | [8](#8-getting-started-step-by-step-on-a-fresh-machine) |

---

## 1. What Enterlogue is

### The product in one page

A kiryana shop in Pakistan keeps a khata: a notebook of who owes what. Enterlogue is that notebook, kept properly.

| What the shopkeeper does | What happens |
| --- | --- |
| Types or says, in Roman Urdu, Urdu script, English or a mix: "Aslam ko do botal doodh udhaar diye" | A language model reads the words. A **draft card** appears: customer Aslam, product Milk, quantity 2, price from the catalogue (marked as such), nothing paid |
| Looks at the card, fixes what is wrong, ticks the warnings | Nothing is in the books yet |
| Taps **Approve** | Python checks the draft again and PostgreSQL posts it as a double-entry record. Stock falls by 2, Aslam's balance rises, sales rise |
| Taps **Approve** twice by accident, or the reply is lost | The same receipt comes back. It posts once |
| Types "aaj Aslam ka kitna udhaar baqi hai?" in **Ask** | Today: an answer for four kinds of question, in English only, with a link to the entries behind it. Planned: a reading agent that answers much more (section 6) |
| Finds a wrong posting | Posted entries are never edited. A **reversal** with a reason cancels it, and a **replacement** can be approved in the same step |

The books are a **double-entry ledger in PostgreSQL**. Every figure (cash, stock value, what Aslam owes, what the shop owes Noor, profit) is computed from the journal by SQL. No balance is stored anywhere.

### The trust boundary

This sentence is the heart of the project. It appears word for word in the build plan:

> **The model interprets words, Python validates, PostgreSQL computes every amount, and a human approves every posting. Ask never writes to the books.**

In a shop: the model may read "pachpan" and say it thinks that is 55. Python checks the model's reply has the right shape and quotes real words. PostgreSQL does the sums. Aslam's owner taps **Approve**. The model never adds, never posts and never has a pen on the khata.

### What works today, and what does not

| Works | Does not work yet |
| --- | --- |
| Typed sale and purchase drafts, with review, approval, stock at moving-average cost, cash, bank, wallet and credit | Typed sentences for expenses, returns, stock counts, openings (they are forms, not sentences) |
| Receipts from customers and payments to suppliers, with allocation to the oldest bills | Accounts, sign-in and invitations. A shop is made by an operator command and opened with a token |
| Opening balances, expenses, returns, stock counts, corrections by reversal | Voice has never run against the real speech service |
| Reports: profit, each tender's book, stock value, trial balance, all entries | Ask answers only four things (stock, quantity sold, net sales, customer balance), in English |
| Ask with a link to the entries behind each figure | Packaging, Telegram, backups, real users |

### The research paper

The project also produces a research paper. The question (from the [refined proposal](proposals/Qwiklog_Refined_Proposal.md)): **does giving a text-to-SQL model explicit paths linking shop words, business measures and ledger records beat giving it only the matching values, mainly in Roman Urdu?** Three arms are compared: plain, value-aware and graph-guided. The study is called RU-ShopSQL. It runs in `research/` and in the frozen package `services/api/qwiklog/research/`.

Two things you must know about the paper:

- **The owner has agreed the question may change.** Phase R0 checks whether a graph can show any benefit at all. If not, the study switches to "what helps Roman Urdu" (option C in section 7).
- **The product is not the study's arms.** The product's Ask is an agent with tools (ADR 006). The paper must describe the product as built, and must not let product changes alter research results ([research plan](implementation/phases/research-r0-r3.md)).

---

## 2. The rules nobody may break

From [build plan section 3](../QWIKLOG_BUILD_PLAN.md#3-constraints-and-rules), `CLAUDE.md` and `apps/web/AGENTS.md`. Each rule has a shop example.

| # | Rule | Shop example |
| --- | --- | --- |
| 1 | **No code interprets the user's language** (owner, 1 December 2026). Reading words, matching names, understanding numbers, spellings and periods belong to model steps only | The model may read "pachpan" and offer **PKR 55** for the owner to tap. Code may **not** turn "pachpan" into 55. Code **may** check that the quote "pachpan" appears in the sentence, that a chosen label (p1) was among the offered ones, and that the reply has the right shape |
| 2 | **Zero spend.** Groq free tier and the GitHub free plan only. No paid APIs, hosting, storage or logging | The free tier gives about 200,000 tokens a day per model. Nothing here buys more |
| 3 | **Tests and CI never call Groq.** They use recorded or stubbed replies. Each developer uses their own free-plan key in `.env` | A test that needs "the model's answer" reads it from `tests/replies.json` |
| 4 | **No fallbacks unless registered.** If the model cannot be used, fail with a clear error. A fallback is added only where it makes sense, reported to the owner and written in the register (section 14, [build plan section 3](../QWIKLOG_BUILD_PLAN.md#fallback-register)) | If Groq is down, "Read" shows an error and the owner's words are kept. There is no hidden offline parser |
| 5 | **Never edit an applied migration.** Add a higher-numbered file. CI refuses a change to an existing one | To change a table that migration 009 made, write migration 010 or the next free number in the table in section 7 |
| 6 | **One author per commit, never a `Co-authored-by` line** (`CLAUDE.md`). Check before pushing: `scripts/check_commits.sh origin/main`. CI runs the same check on every pull request | If a tool offers to add "Co-authored-by", remove it |
| 7 | **Never commit `.env`, keys, `.local/`, `course-lectures/` or `PHASE_PROMPTS/`.** All are already in `.gitignore`. Never print `.env` or paste a key anywhere | A key pasted in chat is a leaked key. An agent once printed one; it ended up in a local transcript |
| 8 | **Read the Next.js guide before frontend work.** This is not the Next.js you know. Read the relevant file in `apps/web/node_modules/next/dist/docs/` first (`apps/web/AGENTS.md`) | Before adding a page, read the routing guide there, not your memory of Next 13 |
| 9 | **Ask before any live model run.** Every run spends the shared daily allowance (section 10) | "Can I run the 30 entry cases live today, about 100,000 tokens?" is the right message |
| 10 | **Never read or update `docs/course/`, `docs/assessment/` or `refinement/delivery.md`.** They are course deliverables | They are in the repository. Leave them alone |
| 11 | **Money is integer paisa, quantities are decimal strings, the business calendar is Asia/Karachi (weeks start on Monday), IDs are UUIDs** | PKR 1,500 is `150000` |
| 12 | **Ask never writes to the books.** It reads through a read-only database role, in a read-only transaction, for one shop. No tool writes | "Aslam ka udhaar khatam kar do" is refused. No code path could do it |
| 13 | **Prompts, schemas and model settings are versioned.** Any change is re-evaluated against the evaluation sets before merge | Changing one sentence in the review prompt means re-scoring the 30 entry cases |
| 14 | **A new kind of ledger entry needs** its own balance validator in the database, a review of the reporting views and reader grants, and (if it moves money out) the posting-lock and tender-availability triggers | An expense kind that could lower cash must be added to the cash guard |
| 15 | **Product code must not change research results.** Re-run the pilot whenever shared code changes | `.venv/bin/python -m research.pilot` must print the same numbers as `research/results/dev-pilot-1-offline.json` (CI diffs it) |
| 16 | **Migrations apply in number order, and only after they merge.** Apply a new migration to the shared database only after it merges. Renumber only a file that was never applied anywhere | Two people must not both use number 010 |

**Word lists that exist today and break rule 1.** They are known, registered and have removal dates. Do not add to them. `capture/words.py` and `capture/vocab.py` (entry; removed in 3B.6), `ask/questions.py` and `reporting/language.py` (questions; removed in Phase 4 step 22), and `qwiklog/units.py` when it is created (removed in Phase 2 step 27).

**Allowed:** a list of number words **inside a model's instructions** (the number reader has one). The model reads; code does not. Code may also choose which number-word list to send by the **script** of the characters (Roman or Urdu letters; owner, 2 December 2026).

**Other working rules** (the plan was written for the AI agents that worked in the owner's checkout; the owner confirms how they apply to you, see section 12, item X1): commit and push only when the owner asks; wait for CI before any merge; tell any agent never to read `.env`; start the local database only from the main checkout.

---

## 3. What is built and merged on `main`

The newest product change is the Qwen fix (G1, section 4), merged on 5 December (`42370a4`). With it, **967 backend tests pass with the database**. The web code has not changed since 3 December, when **12 web unit tests and 43 browser tests passed**, plus lint, types, build and the research pilot. CI runs all of these on every pull request. Models: `qwen/qwen3.8-27b` (a Groq **preview** model) for entry and today's Ask; `gpt-oss-20b` and `gpt-oss-120b` are allowed in the gateway but not assigned to any role yet (used in measurements); `whisper-large-v3-turbo` is the code's speech model (Phase 5 also compares `whisper-large-v3`), never tried live.

### 3.1 Phase 0: foundations and safety net (merged 1 December 2026)

Record: [`Phase 0 Docs/`](Phase%200%20Docs/) (the [handoff](Phase%200%20Docs/Phase_0_Handoff.md) is marked stale; use the build plan). Built:

| Feature | What it means in the shop |
| --- | --- |
| **CI** on every pull request (tests, build, pilot, lint, dependency scan, two guards) | A broken change cannot be merged quietly |
| **Partial entries are kept field by field** | If the model finds the customer but not the price, the card shows the customer and leaves the price blank |
| **Lost-approval recovery** | The owner approves, the Wi-Fi drops, the owner reopens the page: **Check this approval** gives the same receipt. It never posts twice |
| **Audit store** (migration 006) | Every entry and question is recorded in PostgreSQL, including failures, so a wrong draft can be traced |
| **Product Ask separated from the frozen research arms** | Changing Ask cannot change research results |
| **Gateway allowances** per shop, per person and for research, plus a readiness check | One shop cannot use up the whole free allowance. `GET /api/ready` says whether the app can serve |
| **Qwen chosen, provisionally** ([ADR 001](Phase%200%20Docs/001-groq-free-tier-measurements.md)) | The measurements of Groq's free limits and model quality |
| **`create-shop` without demo data** | A real empty shop for testing |
| **No offline mode** | Without a Groq key, entry and questions fail with a clear error. The books, statements and payments still work |
| **Number words not filled** (PR 15, after close) | "pachpan" is never filled in as money. The number reader offers "Use PKR 55" and the owner taps it |

### 3.2 The entry graph (merged 2 December 2026, PRs 17 and 18)

Design: [ADR 004 part 1](decisions/004-entry-graph.md). A typed sale or purchase passes five steps, run by LangGraph (only as a runner; no checkpoints, no LangChain models):

| Step | Who | What | Aslam example: "Aslam ko do doodh 150 each udhaar diye" |
| --- | --- | --- | --- |
| 1 read | model | The kind, each quoted name and number, and search words in Roman and Urdu script | Sale; customer "Aslam"; item "doodh"; quantity "do" (words); price 150 |
| 2 lookup | code | Up to 8 of the shop's products and parties like those words, by PostgreSQL `pg_trgm`. Offers them as labels p1, c1 | "doodh" offers Milk as p1; "Aslam" offers Aslam as c1 and Islam as c2 |
| 3 numbers | model, only when a number is said in words | A second reading of just those numbers | "do" read as 2 |
| 4 review | model, a different prompt, always runs | Checks the draft against the words and points at records by label | Agrees: p1, c1 |
| 5 guard | code | Quotes, digits, offered labels, agreement between readings, arithmetic. Makes the card | A quantity said in words is filled only if the two readings agree. A price said in words is only **offered** |

Every step is recorded (migration 007). Similar-name search is migration 008. An entry costs about **2,500 tokens** and 2 to 3 model calls (about 80 entries a day on one account).

Measured on 2 December 2026 (15 live sentences; a smoke test, **not an accuracy figure**):

| | One call (before the graph) | Entry graph |
| --- | ---: | ---: |
| Wrong value filled with no warning | 1 | 0 |
| Wrong record chosen | 0 | 0 |
| Left blank or not offered when it should be | 8 | 2 |
| Tokens per entry | 950 | 2,500 |
| Model time per entry | 0.5 s | 1.5 s |

### 3.3 Phase 1: ledger completion (merged 2 and 3 December 2026, PRs 21, 22, 23)

Records: [`Phase 1 Docs/`](Phase%201%20Docs/) (start with the [handoff](Phase%201%20Docs/Phase_1_Handoff.md), then the [completion report](Phase%201%20Docs/Phase_1_Completion_Report.md); the accounting is in [ADR 002](Phase%201%20Docs/002-ledger.md) and [`refinement/bookkeeping.md`](../refinement/bookkeeping.md)). Migration 009. Verified by the specification fixtures (the sugar reconciliation with its refund and correction branches, the milk return), a seeded invariant test (6 seeds, 60 operations each) and a fresh agent that built none of it ([findings](Phase%201%20Docs/phase-1-p8-findings.md)).

| Feature | What the shopkeeper can do |
| --- | --- |
| **Opening balances** | Enter counted stock with its total cost, each tender's balance, and old debts: "Aslam already owed me 4,000 before I started" |
| **Bank and wallet tenders** | A sale can be paid in cash, bank, wallet or credit, or split across them |
| **Expenses** in nine fixed categories (rent, utilities, wages, transport, cleaning, packaging, repairs, fees, other) | Record the electricity bill. "Other" needs a note |
| **Sales returns** (resalable or damaged) and **supplier returns** | Aslam brings back one bottle of milk. Credit first, then refund. Several partial returns recover the invoice exactly. A supplier return with a credit of zero is booked as a loss and needs a typed reason |
| **Stock counts** | Count the shelf. A shortage is written off at average cost. For a surplus the owner types the value, never filled in |
| **Corrections by reversal** | A reversal posts with a reason, with an optional replacement approved in one step. Refused while a later entry depends on it (correct the newest first) |
| **Reports** | Profit, each tender's book, stock value, trial balance and all entries, paged. Every figure opens the entries behind it |
| **Database checks** for every kind, and a guard against negative cash, bank, wallet or stock | A writer that bypasses Python still cannot make the books wrong |
| **Web pages** for all of this | The dashboard components are in `apps/web/components/` (New entry, Other entries, Statements, Balances, Reports, Catalogue, Ask, Receipt, Correction, Return items) |

After 3 December: a zero supplier credit warns and needs a reason; the expense form starts with no category (PR 23).

### 3.4 Customer receipts and supplier payments, and the older ledger

Earlier migrations (001 to 005) built the platform, tenants, the ledger, receipts and payments with allocation to the oldest open bills, and shop-actor roles. Example: Aslam owes PKR 300 from the milk sale and pays PKR 100 cash. The preview shows the payment reduces his balance from 300 to 200 and names the sale it is applied to. Noor, the supplier, is paid the same way against open purchase bills.

### 3.5 Migrations on `main`

| No. | Name | What it holds |
| --- | --- | --- |
| 001 | `platform` | Shops, actors, credentials (stored as SHA-256 digests), tenant functions |
| 002 | `ledger` | Events, lines, journal, drafts, revisions, row-level security |
| 003 | `voice_source` | The voice source for a draft |
| 004 | `settlements` | Customer receipts, supplier payments, allocations |
| 005 | `actor_roles` | Owner and viewer roles |
| 006 | `interpretations` | The audit store (`interpretations`, `questions`) |
| 007 | `interpretation_steps` | One row per step of an entry |
| 008 | `vocabulary_search` | `pg_trgm` and the similar-name lookup |
| 009 | `ledger_completion` | Every Phase 1 kind, tenders, checks. **Drops `shops.opening_cash_paisa`** |

Next free numbers are fixed in [section 7](#migration-numbering-010-to-028).

---

## 4. The Qwen fix (G1)

**Merged into `main` on 5 December 2026** ([PR #25](https://github.com/AhmedLaiq34/QuikLog/pull/25), merge `42370a4`). Nothing else is built and waiting to be merged.

**The problem (found 4 December).** Groq started refusing many of Qwen's replies when Qwen was asked for a strict JSON shape. An owner who tapped **Read** saw "Groq could not complete this request", as if the model were down.

**The fix.** For Qwen only, the reply's shape is written in the instructions (JSON-object mode) and our own code checks it. `gpt-oss` models stay on strict mode. One re-ask on a refused or wrong-shaped reply; after that a clear error. Full text: [build plan section 10, G1](../QWIKLOG_BUILD_PLAN.md#10-phase-3-language-entry-and-task-g-the-gateway-for-every-role).

| Commit | What |
| --- | --- |
| `52587c6` | JSON-object mode for Qwen in every role. A Groq 400 (`json_validate_failed`, `tool_use_failed`, `output_parse_failed`) is typed and re-asked once |
| `e1c2b10` | The review may answer only with the labels offered for each line. A wrong label is re-asked once with the allowed list (build plan task 3.1 step 1) |

**Still open from G1:** the entry part of the live check (section 5); one test for each of the three Groq 400 codes (only one generic test exists); G1.5, the scorer taking the 30 entry cases through the graph.

---

## 5. G1 live check: results, and what is still unchecked

**Update, 6 December 2026: the entry check ran on 27 of the 30 cases, and G1 meets the merge rule on them.** Wrong values without a warning: 0 (strict 0). Exact cases: 26 of 27 scored (strict 15 of 17). Fields right: 218 of 219 (strict 137 of 142). Refused by Groq: 0 (strict about 13 of 30). The one wrong field is the strict run's own miss (entry-dev-008, a cash total of a half kilo). Cases 28 to 30 wait for the research allowance to renew; the strict run's one failure among them is entry-dev-028. Tokens per read call: 1,727 (strict 1,090: **58% more**). The saved replies are `evals/replies/g1-json-entry.jsonl`. A runner bug spent about 100,000 tokens on 6 cases first (a refusal at the review step retried the whole draft every few seconds); fixed in PR 37.

**The owner merged G1 with the check partly run.** The graph sentences ran; the 30 entry cases ran on 6 December (above).

| Run | Saved | Failed | Wrong values | Refused by Groq |
| --- | ---: | ---: | ---: | --- |
| Strict mode (before the fix), 15 graph sentences, 4 December | 9 | 0 of 9 | 0 | about 6 of 15 |
| Strict mode, 30 entry cases, 4 December | 17 (15 exact, 137 of 142 fields) | | 0 | about 13 of 30 |
| JSON mode **before** the label fix, entry, 4 December | 9 | 6 of 9 (the review named records instead of labels) | | 0 |
| **Merged code, graph sentences, 5 December** | **12 of 15** | **0** | **0** | **0** |
| **Merged code, 30 entry cases, 6 December** | **27 of 30 (26 exact, 218 of 219 fields)** | **0** | **0** | **0** |

On the 7 sentences both modes saved, the quality scores are identical. In one other sentence the review offered a price of 150 where the right answer was blank (offered, not filled). Of the 3 sentences not saved, 2 could not reach Groq and 1 hit the daily limit.

**A cost to plan for:** JSON mode used about **40% more tokens** on the same sentences (25,884 against 18,188). Budgets in the plans that assume about 2,500 tokens an entry are low until 3A's cost work.

**To finish the check** (first task of stream B; needs the owner's go-ahead; about 50,000 to 90,000 tokens). The saved replies are committed in `evals/replies/` as `g1-*.jsonl`. With PostgreSQL running and your key in `.env` (section 8):

```bash
set -a; . ./.env; set +a
export QWIKLOG_RESEARCH_DAILY_TOKENS=140000
# the 30 entry cases (new file, so the baseline is kept)
.venv/bin/python -m evals.run --suite entry --live --replies .local/g1-json-entry.jsonl
# the 3 graph sentences still missing (saved cases are skipped)
.venv/bin/python -m evals.run --suite graph --live --replies evals/replies/g1-json-graph.jsonl
# the strict baseline, re-scored with no model call
.venv/bin/python -m evals.run --suite entry --replies evals/replies/g1-strict-entry.jsonl
```

**Judge it by the rule the owner set:** wrong values shown without a warning not above strict (0); records and kinds at most 1 case lower; refused replies not higher. Anything else goes to the owner. If it is clearly worse, the fix is undone by reverting the merge `42370a4`. Record the result here and in build plan section 19.

---

## 6. What is designed but not built

### 6.1 Ask as a reading agent (ADR 006)

Records: [ADR 006](decisions/006-ask-agent.md) (accepted in part, 4 December), the [Ask report](research/ask-pipeline-report.md) (the lab and its numbers), the [knowledge base plan](implementation/phases/ask-knowledge-base-plan.md), and the detailed [Phase 4 plan](implementation/phases/phase-4-ask.md). Nothing is built. The Ask lab itself (46 questions, a fixture shop, a prototype of the views) is tracked in `evals/ask/lab/` ([how to set it up](../evals/ask/lab/README_TRACKED.md)).

**Today's Ask** answers four kinds of question in English with one model call that fills a fixed form. It cannot answer "Noor ko kitne dene hain?" (a supplier), "is mahine ka munafa?" (profit), "kis din sab se zyada sale hui?" (a ranking by day), "aur Islam ka?" (a follow-up) or "munafa kaise nikalta hai?" (how the app works).

**The new Ask** is a small agent. The question "Aslam se abhi kitne paise lene hain?" is answered like this:

| Step | Who | What happens |
| --- | --- | --- |
| 1 | model (`ask_step`) | Calls the tool `find_records(party, ["Aslam", "اسلم"])` |
| 2 | code | Runs fixed SQL over read-only views of one shop. Answers `r1: Aslam (customer, exact match)` and `r2: Islam (customer)` |
| 3 | model | Calls `balance(r1)` |
| 4 | code | PostgreSQL computes it: `f1`, "what Aslam owes now", Rs 4,160.00 |
| 5 | model | Calls `finish(answered, [f1])` |
| 6 | model (`ask_reply`) | Writes "Aslam ka udhaar {f1} hai." in the question's language and script. It never sees the figure, only the label's description |
| 7 | code (the guard) | Rejects any digit the model wrote outside a label. Fills `{f1}`: "Aslam ka udhaar Rs 4,160.00 hai." Shows a card for f1 linking Aslam's entries |

At most 6 model calls a question. About **10,000 to 12,500 tokens** a question, so one model's free allowance (200,000 tokens a day) answers about 16 to 20 questions. Labels: `r` records, `f` figures, `d` dates, `u` unchecked figures from the SQL search, `h` help passages.

**The tools** (build plan 4.3): `find_records`, `balance`, `stock`, `sales`, `sales_by_day`, `sales_by_customer`, `credit_bills`, `purchases`, `expenses`, `profit`, `money_in`, `ranking`, `party_entries`, `entry_detail`, `difference`, `search_help`, `query` (guarded SQL) and `finish`.

**Measured in the lab (3 December 2026, a pilot, not a proof):** 60 of 60 offline checks pass (every tool reproduces the hand-written gold figure; no other shop's figure by tool or SQL; 27 attack statements rejected). Everyday questions were correct on every form and model tried. 21 live question runs: 14 correct, 1 partial, 1 silent wrong (from SQL), 1 needless clarification, 3 errors. Help retrieval found the right passage in the top 3 for 92% of 85 questions (BGE-M3, 25 passages written by the same person as the questions: optimistic). Periods: `gpt-oss-20b` read 33 of 40 correctly.

### 6.2 The owner's decisions on Ask

| Date | Decision |
| --- | --- |
| 3 Dec | The model may see ledger figures (accepted for development only) |
| 3 Dec | Fixed read tools first, plus guarded model-written SQL when no tool fits |
| 3 Dec | The model writes the reply's sentences; **code puts in the figures**. The reply is in the language and script of the question |
| 3 Dec | Spoken replies later; voice questions as planned (Phase 5); requests to change the books are refused |
| 3 Dec | "The model calls no tools" (1 December) is **reversed for Ask**, permitted for entry later. Entry does not change now |
| 3 Dec | A knowledge base of help passages, written by a separate session from its own plan |
| 3 Dec | Budgets later ("not meant to be a production app yet") |
| 3 Dec | LangGraph as the runner; typed periods turned into dates by code; **weeks start on Monday**; a local embedding model is acceptable |
| 3 Dec | Figure labels and a no-digits guard on the reply; `gpt-oss-120b` is "overkill"; a model's preview status is not a concern |
| 4 Dec | **Native tool calls (form A) only.** The strict step loop (form B) is not built; reconsidered only if form A fails the gate |
| 4 Dec | The agent's model is **`gpt-oss-20b`**, provisional until the gate. The reply model is chosen at the gate |
| 4 Dec | **The SQL tool is on by default but never authoritative:** its figures are `u` labels with the fixed marker "Worked out by a search the app could not check. Open the entries to confirm." |
| 4 Dec | **Ask is for the shop owner.** Viewers are deferred (decided with Phase 2) |
| 4 Dec | **Phase numbers stay.** Ask is Phase 4 and runs next, after the shared gateway task G |
| 4 Dec | Ask answers with ledger figures may go through Telegram |

### 6.3 The knowledge base

40 to 70 short English help passages, each with 4 to 8 "asks" in Roman Urdu, Urdu script and English, found by a local embedding model (BGE-M3 in the lab: about 2 GB of memory, 105 ms a question). Example: a passage on "how profit is worked out" is found by "munafa kaise nikalta hai". A passage never states a shop's own figure and contains no digit. It is written by a separate session and kept true by tests that compare each passage's stated fact with the code. Plan: [`ask-knowledge-base-plan.md`](implementation/phases/ask-knowledge-base-plan.md). Built into Phase 4 as step 17 (the hook) and task 4.8.

### 6.4 Things the Ask design still must prove (the gate)

The hostile set live; the reply step on more than three current replies; SQL questions S07 and S08; form A on the whole development set; follow-ups and clarification replies live; run-to-run variation; Urdu-script questions on the agent; help retrieval on independently written questions; latency end to end ([build plan section 18](../QWIKLOG_BUILD_PLAN.md#18-open-items)).

---

## 7. The plan

### 7.1 How the documents fit

| Level | Document | What it is |
| --- | --- | --- |
| The agenda | [`QWIKLOG_BUILD_PLAN.md`](../QWIKLOG_BUILD_PLAN.md) | One plan for the whole project. 19 sections; **section numbers stay fixed** because other documents point at them (3 holds the fallback register, 19 the phase log). Rebuilt from scratch on 4 December 2026 and approved with the owner |
| The detail | Nine plans in [`docs/implementation/phases/`](implementation/phases/) | Each details one part. They change nothing in the build plan. Where code and plan disagree they say so under "Found on the code" and ask under "Questions for the owner". **A plan is deleted when its phase closes** (git keeps it) |
| The record | `docs/Phase 0 Docs/`, `docs/Phase 1 Docs/`, `docs/research/`, `docs/decisions/` | What was built and measured. Kept and marked when stale |

### 7.2 The nine detailed plans

| Plan file | Covers | Size |
| --- | --- | --- |
| [`task-g-gateway.md`](implementation/phases/task-g-gateway.md) | G2 to G4: a model per role, native tool calls, Ask's roles and step records | 317 lines |
| [`phase-2-accounts.md`](implementation/phases/phase-2-accounts.md) | 29 steps: users, sessions, shops, viewers, catalogue edits, aliases, packs, drafts | 734 |
| [`phase-3-entry.md`](implementation/phases/phase-3-entry.md) | 3A (cost, long entries, "what do you mean?") and 3B (every transaction kind) | 708 |
| [`phase-4-ask.md`](implementation/phases/phase-4-ask.md) | 22 steps: views, tools, SQL guard, agent loop, reply, scorer, gate, panel, removing old Ask | 1,095 |
| [`phase-5-voice.md`](implementation/phases/phase-5-voice.md) | Transcription, the review screen, the voice evaluation | 518 |
| [`phase-6-release.md`](implementation/phases/phase-6-release.md) | Telegram, Docker, backups, release manifest, security review | 586 |
| [`research-r0-r3.md`](implementation/phases/research-r0-r3.md) | The research harness, benchmark, frozen run and paper | 435 |
| [`track-e-evaluation.md`](implementation/phases/track-e-evaluation.md) | Evaluation sets, scorers, run pacing. **Governs data formats and file names** | 442 |
| [`ask-knowledge-base-plan.md`](implementation/phases/ask-knowledge-base-plan.md) | The help passages | 66 |

### 7.3 Phase map and order

| Phase | Name | Depends on | State |
| --- | --- | --- | --- |
| **0** | Foundations and safety net | none | **Done** |
| **3 core** | The entry graph | 0 | **Done and merged** |
| **1** | Ledger completion | 0, entry graph | **Done and merged** |
| **G** | Gateway for every role (G1 to G4, G1.5) | main | **Done** (G1, G1.5, G2, G3, G4a, G4b with migration 011). G1 entry check on 27 of 30 cases |
| **4** | Ask (reading agent) and reports | 1 (met); G (met) | Steps 1 to 15 and 17 to 19 **merged**. Steps 20 (reduced), 21 and 22 for submission; step 16 cut |
| **3A** | Entry graph: cost, long entries, questions in words | G1 and G2 | A1 to A3 built (PRs 56, 58, 59, to merge); **A4 to A15 cut until after submission** |
| **R0** | Research harness repair and headroom check | 0 | **Replaced by the submission study** (one run, no gate) |
| **2** | Accounts, catalogue, vocabulary | 0, 1 (met) | Steps 1 to 6 **merged** (migrations 012 and 013). Steps 7 to 29 cut until after submission |
| **3B** | Language entry for every transaction kind | 1, 3A | **Cut until after submission** |
| **5** | Voice | 3B (entries), 4 (questions by voice) | **Cut until after submission** |
| **6** | Telegram, packaging and release | 3B, 4, Phase 2 step 1 to 9, 5 for voice notes | 6.1 to 6.3 built (PR 57, to merge); **6.4 to 6.14 cut until after submission** |
| **R1 to R3** | Benchmark, frozen study, paper | R0 decision, 4 | **Replaced by the submission study and the paper** |
| **Track E** | Evaluation data | runs throughout | Reduced to what the study and the Ask run use |

Order of work (owner, 4 December): **G first (G1 is urgent), then Phase 4 with Track E's Ask set in parallel; 3A, Phase 2 and R0 run on the other streams.** G feeds only Phase 4 steps 12 to 14. Phase 4 steps 1 to 11 start now.

```
Phase 0 -- entry graph -- Phase 1                  (all done)
   |
   +-- G (gateway; G1 urgent) --+-- Phase 4 steps 12-14 (agent loop, reply)
   |                            +-- 3A (cost, long, questions) -- 3B (every kind) -- Phase 5 (voice)
   +-- Phase 4: steps 1-11 (views, periods, tools, SQL) need no G
   |         then 12-14, 15-17, 20 (the gate), 21-22 (switch, remove old Ask) -- R1 -- R2 -- R3 (paper)
   +-- Phase 2 (accounts, catalogue, vocabulary)
   +-- R0 (research check) --------------------------------------------- feeds R1
   +-- Track E (data, every phase)
   Phase 6 (Telegram, release) needs 3B, Phase 4 and Phase 2 (steps 1 to 9); 5 for voice notes
```

### Migration numbering (010 to 028)

Fixed by the 5 December review. **Every phase plan uses these numbers.** `manage.migrate` needs the applied versions to be a contiguous prefix, so migrations **merge and apply in number order**.

| No. | Name | Built in |
| --- | --- | --- |
| 010 | `ask_views` | Phase 4 step 5 |
| 011 | `ask_steps` | Task G, G4b |
| 012 | `accounts_and_sessions` | Phase 2 M1 (step 2) |
| 013 | `shops_and_members` | Phase 2 M2 |
| 014 | `reader_grants` | Phase 2 M3 |
| 015 | `catalogue_maintenance` | Phase 2 M4 |
| 016 | `expense_categories` | Phase 2 M5 |
| 017 | `ask_views_catalogue` | Phase 2 M6 (after 010) |
| 018 | `aliases` | Phase 2 M7 |
| 019 | `number_phrases` | Phase 2 M8 |
| 020 | `ask_view_aliases` | Phase 2 M9 (after 010) |
| 021 | `packs` | Phase 2 M10 |
| 022 | `ask_views_packs` | Phase 2 M11 (after 010) |
| 023 | `draft_discard` | Phase 2 M12 |
| 024 | `interpretations_clarify` | Phase 3 A11 |
| 025 | `voice_transcriptions` | Phase 5 step 5.4 |
| 026 | `telegram_links` | Phase 6 step 6.9 |
| 027 | `audit_channel` | Phase 6 step 6.10 |
| 028 | `entry_documents_grants` | Phase 3 B6, only if needed |

Rules that go with it: 010 merges before 011; whichever of 011 and 024 merges second lists every node name of `interpretation_steps`; `provision` (and a restore) creates the NOLOGIN roles `qwiklog_ask_owner` and `qwiklog_ask_reader` that 010 needs; each migration step adds its newest table to the `readiness._database` probe. **A plan that says "next free number" is out of date: use this table.**

### 7.4 The three streams

Three people, three lanes, chosen so that streams rarely collide ([build plan section 4](../QWIKLOG_BUILD_PLAN.md#4-team-and-workstreams)). **Who takes which stream is for the owner to say** (section 12, item X2).

| Stream | Owns | Phases |
| --- | --- | --- |
| **A. Ledger and platform** | Migrations, posting, reports, accounts, catalogue, packaging | Phase 4 steps 4 to 11 and 18, then Phase 2 (and its steps 26 to 28), then Phase 6 packaging |
| **B. Language and AI** | Gateway, entry graph, vocabulary, Ask agent, voice, Telegram | G, then Phase 4 steps 12 to 14, 17 and 20 to 22, then 3A, 3B, Phase 5, Phase 6 Telegram |
| **C. Web, evaluation and research** | Dashboard, evaluation data, the research harness and the paper | Track E, Phase 4 steps 1, 3, 15, 16, 19, then R0 to R3; web work for every phase |

The first free person takes **3A** after G1 and G2 merge (a proposal; the streams are already full: agree with the owner).

**The first four weeks per stream** (cross-stream order settled 5 December):

| Stream | Week 1 | Week 2 | Week 3 | Week 4 |
| --- | --- | --- | --- | --- |
| A | Phase 4 step 5 (migration 010), then steps 4 and 6 | Phase 2 step 1 (the credential type), then Phase 4 step 7 | Phase 4 steps 8 to 11 | Phase 4 steps 8 to 11 (continued). Phase 2 steps 2 to 7 from week 5 |
| B | G1 entry check (merged already); G1.5; ADR 006 part 1 | G2 (with the `MODELS` line for `gpt-oss-safeguard-20b`) | G3, G4a, G4b (migration 011) | Phase 4 step 12 (the agent loop). 3A and Phase 5 follow |
| C | E1, start E3 (the lab is already committed) | E7, E8, R0.0 (live, about 30,000 tokens) | E4 and the first 30 blind Ask questions | E5, Phase 4 step 15 (scorer), R0.1 to R0.4 |

The Ask gate (Phase 4 step 20) waits for steps 14 and 15: **week 5 or later**.

### 7.5 What is decided only after an earlier result

| Decision | Waits for | Who decides |
| --- | --- | --- |
| Keep or revert G1 | The 30 entry cases run live on the merged code (section 5) | Owner |
| Which model does each Ask role use; the plain or calendar period variant; the retrieval model; whether form B is needed | The Ask gate (Phase 4 step 20), measured | Owner, from the numbers |
| The Ask correct-rate threshold | Set before the test set is opened (Phase 4 step 16); recommendation 85% correct and zero silent wrong | Owner |
| Whether the entry cost package reaches 200 entries a day | Whether `gpt-oss` caching is real (cached tokens were seen sporadically; not measured) | Measured in 3A A2 and A6 |
| Chunks above 8 items, or ask the owner to split | Live run L7 | Owner |
| The research question: graph (option A) or "what helps Roman Urdu" (option C) | R0.6 headroom check, R0.7 classification, the supervisor meeting R0.8, recorded in ADR 005 | Owner and supervisor |
| The host memory limit (for example 4 GB) | Declared at the Ask gate before choosing retrieval; Phase 6 uses the same number | Owner |
| Whether a hosted demo exists | Phase 6 step 6.7 checks | Owner |
| Whether viewers may ask | Recorded in Phase 2 (until then they cannot) | Owner (recommend: never for now) |
| Use `llama-3.3-70b` or any other backup model | Not possible: it is not available to the second account (HTTP 404) | n/a |

---

## 8. Getting started, step by step, on a fresh machine

Commands are from the [README](../README.md), [`ops/Makefile`](../ops/Makefile), [`db/README.md`](../db/README.md) and the CI file, and are checked against them. I did not run the full set on a clean machine.

### 8.1 What you need

| Need | Detail |
| --- | --- |
| Git, and access to the GitHub repository | Ask the owner to add you as a collaborator (not in any plan; see item X3 in section 12) |
| **Python 3.12** | `services/api/pyproject.toml` allows `>=3.12,<3.15`. CI uses 3.12 |
| **uv** | `make -C ops setup` uses `.venv/bin/uv` if present, else `uv` on your path. Install it first (`pip install uv` or the installer from astral.sh) |
| **Node.js 22.13 or newer, and npm** | `apps/web/package.json` requires `>=22.13.0`; CI uses Node 22 |
| **Linux x86-64** for the built-in database, or **Docker** for any other platform | `make -C ops local-db` downloads pinned PostgreSQL binaries on Linux x86-64. `make -C ops compose-db` uses Docker Compose (`ops/compose.yaml`, `postgres:16-alpine`) |
| A **Groq account on the Free plan** and its own key | Section 8.3. Never share a key |
| Later: FFmpeg (voice, Phase 5), `postgresql-client` for `pg_dump` (copying data before a migration; not installed by default), Chromium for browser tests |  |

### 8.2 Clone, install, create `.env`

```bash
git clone <the repository URL>
cd Generative_AI_Project
make -C ops setup
```

`setup` does three things: runs `scripts/configure.py` (creates **`.env`** with random local PostgreSQL passwords, port 55432 and a demo shop token; it never overwrites an existing `.env`); runs `uv sync --project services/api --locked` into a root `.venv/`; runs `npm ci --prefix apps/web`.

The three database logins are three different roles: a **migrator** (superuser, used only for setup), a **writer** (the API) and a **reader** (read-only endpoints). The API never gets the migrator login. All three DSNs are in `.env`.

### 8.3 Your own Groq key

1. Make a Groq account on the **Free** plan. Open the [Groq console](https://console.groq.com). A console that offers **Upgrade to Dev Plan** is on the Free plan.
2. Add two lines to `.env` (never print the file, never commit it):

```dotenv
GROQ_API_KEY=your-key
QWIKLOG_GROQ_FREE_PLAN_CONFIRMED=1
```

The second line records that **a person** checked the account is free. The code cannot tell. Without it Enterlogue refuses every Groq call, so a paid key cannot be billed by accident. Remove the line if the account is ever upgraded. `qwen/qwen3.8-27b` is the code default model; the model line is optional.

**For evaluation runs** the project uses a *second* Groq account, so the product's own quota is kept. The plans' commands assume the owner keeps it as `GROQ_API_KEY_2` in `.env`. A run is started like this (from build plan section 18 and the Phase 4 plan):

```bash
set -a; . ./.env; set +a
export GROQ_API_KEY="$GROQ_API_KEY_2" \
       QWIKLOG_GATEWAY_DB=.local/groq-gateway-dev.sqlite3 \
       QWIKLOG_BUDGET=research
# raise the research allowance only for the day's run, and put it back
export QWIKLOG_RESEARCH_DAILY_TOKENS=100000
```

Why a separate store file: the gateway counts calls by model, not by account, so **each account needs its own `QWIKLOG_GATEWAY_DB`**. The product keeps `.local/groq-gateway.sqlite3`.

**Whose account you use for which run is for the owner to decide** (section 12, item X4). The plan's one-run-a-day order (section 10) assumes one shared account.

### 8.4 Start PostgreSQL

```bash
make -C ops local-db       # private PostgreSQL 16 on 127.0.0.1:55432, data in .local/pgdata
# or, on another platform or with Docker:
make -C ops compose-db
```

**Start the database only from your main checkout, never from a git worktree.** An agent once started it from a worktree and created an empty cluster.

The local cluster is created with `--no-locale` (C collation, UTF-8 encoding). Consequence: PostgreSQL's fuzzy matcher ignores Urdu **letters** on this cluster, so Urdu-script words find a record only when they equal its name or alias exactly. Check with `SELECT similarity('دودھ', 'دودھ');`: 0 on a C-locale cluster, 1 on a UTF-8 locale ([`db/README.md`](../db/README.md)). Roman Urdu and English fuzzy matching are fine.

Stop it with `make -C ops stop-local-db` (or `make -C ops stop-compose-db`).

### 8.5 Create the roles, apply migrations, make a demo shop

```bash
make -C ops init-db        # runs provision, migrate and seed-demo, in that order
```

| Command | What it does |
| --- | --- |
| `provision` | Creates and configures the writer and reader logins |
| `migrate` | Applies `db/migrations/*.sql` in number order. Records each file's SHA-256. Stops if an applied file has changed, gone missing or been renamed |
| `seed-demo` | A fictional shop with PKR 1,000 cash, zero stock, one milk product (Full Cream Milk 1 L, PKR 150), customer Aslam and supplier Noor, opened with the token in `QWIKLOG_DEMO_TOKEN` |

All three can be run again safely. Other commands (`python -m qwiklog.platform.manage ...`): `create-shop` (an empty shop; prints its owner token **once**; only the digest is stored, so a lost token cannot be shown again) and `purge-audit` (clears raw model replies and step inputs older than 180 days; nothing runs it automatically yet).

```bash
make -C ops create-shop SHOP_NAME="Ali General Store"
```

### 8.6 Run the API and the web app

```bash
make -C ops api       # terminal 1: http://127.0.0.1:8000 (API reference at /docs)
make -C ops web       # terminal 2: http://127.0.0.1:3000
make -s -C ops shop-token   # prints the demo token to paste into the page
```

`GET /api/health` says the process is up. `GET /api/ready` says it can serve (database migrated, quota store, follow-up key). It does not check the model key, because the books can be read without one.

### 8.7 Run the checks (none of these call Groq)

| Command | What it runs |
| --- | --- |
| `make -C ops test` | The whole backend suite against your database (about 6 minutes). Without database settings the PostgreSQL tests are **skipped** locally; in CI they must run |
| `make -C ops lint` | `ruff check` over `services tests research scripts evals` |
| `make -C ops e2e` | Browser tests with Playwright. Run `npx playwright install chromium` once in `apps/web`, or set `CHROME_BIN`. They start the real API on a temporary database with Groq replaced by `tests/replies.json`, and a build on port 3765, so run `npm run build` again before `next start` |
| `npm test --prefix apps/web` | 12 web unit tests |
| `npm run build --prefix apps/web` and `npm run typecheck --prefix apps/web` | Build and types |
| `.venv/bin/python -m research.pilot` | The deterministic research pilot (144 generations, no model). CI diffs its output against `research/results/dev-pilot-1-offline.json` |
| `.venv/bin/python -m evals.run --suite entry` | **Re-scores saved entry replies. No model call.** `--suite ask` and `--suite graph` do the same for their saved replies |

One file only, narrowed (this is the form the plans call **T path**):

```bash
set -a && . ./.env && set +a && .venv/bin/python -m pytest --rootdir=. -c services/api/pyproject.toml tests/ledger/test_returns.py -q
```

### 8.8 Before every push

```bash
scripts/check_commits.sh origin/main
```

It fails if an applied migration changed, or any commit since `origin/main` carries a `Co-authored-by:` line. CI runs it on every pull request.

### 8.9 How CI runs on GitHub's free minutes

`.github/workflows/ci.yml`: **one job** on one standard `ubuntu-24.04` runner, no paid or larger runners, **no secrets and no Groq key**, so every test uses recorded replies. A newer push cancels the run it replaces. Timeout 20 minutes. Steps in order: guards (pull requests only: migrations append-only, one author), install (`uv sync --locked`, `npm ci`), lint, dependency scans (`pip-audit`, `npm audit --audit-level=high`), database roles and migrations on a throwaway `postgres:16` service, backend tests, research pilot unchanged, web tests plus build plus typecheck, browser tests (Chromium via Playwright). A failed browser run uploads its report for three days.

**Do not merge before CI is green.** Phase 1's PR 21 was merged before CI had even started (it passed later). Ask the owner before merging without it.

### 8.10 What a fresh clone does not contain

`.env`, `.local/` (the database files, the gateway quota stores, the continuation key, backups), `course-lectures/`, `PHASE_PROMPTS/` and the root `QUIKLOG_BUILD_BRIEF*.md`. These are git-ignored on purpose. The owner's shared database (at migration 009) and the pre-009 export are on the owner's machine only. **You each have your own database.**

### 8.11 Try it: the sugar and milk example

After section 8.6, with the demo shop. From the README:

| In the dashboard | What to check |
| --- | --- |
| **New entry**: `Bought 10 bottles of milk from Noor at PKR 100 each` | The card shows PKR 1,000 and asks how much cash was paid. Books still show zero stock |
| Enter 1000 in **Cash paid**, tick each warning, save, approve | Ten bottles purchased. Cash zero, inventory PKR 1,000 (this needs a Groq key; otherwise use the structured forms) |
| `Aslam ko do botal doodh udhaar diye.` Check the two bottles and the catalogue price of PKR 150 (marked). Approve. Retry the confirmation | Both confirmations return the same event. Stock 8 bottles worth PKR 800. Net sales PKR 300, cost of goods PKR 200, Aslam owes PKR 300 |
| **Statements**, choose Aslam, enter PKR 100 cash received, preview, confirm | His balance goes from 300 to 200 and the receipt names the sale it pays |
| **Ask**: `aaj Aslam ka kitna udhaar baqi hai?` | The answer includes the business date, the amount and a link to the posted sale |

The full fixture figures are in [`refinement/bookkeeping.md`](../refinement/bookkeeping.md). The owner's own review of Phase 1 is to try this and then read "Check these first" in [`phase-1-decisions.md`](Phase%201%20Docs/phase-1-decisions.md).

---

## 9. Your first tasks, per stream

**Conventions used in every plan.** One branch and one pull request per step, about 400 lines of diff or fewer, with its tests. **T** means the backend test command (`make -C ops test`, or one path as shown in section 8.7). Branch from `main` unless a step says otherwise. Phase 4 steps are numbered 1 to 22 in [`phase-4-ask.md`](implementation/phases/phase-4-ask.md).

### 9.1 Stream A: ledger and platform

| Week | Step | Plan file and step | Read first | Exit check |
| --- | --- | --- | --- | --- |
| 1 | **Migration 010: the `ask` views and their reader, and the `provision` change** | [`phase-4-ask.md`](implementation/phases/phase-4-ask.md) section 7 (**step 5**, task 4.1a) | The plan's 7.1 (how the views read base tables that force row-level security), [ADR 006](decisions/006-ask-agent.md), `db/README.md`, migration 002 lines 96 to 110, migration 009's `report_sale_lines`, `evals/ask/lab/views.sql` (the prototype) | `T tests/platform tests/ask/test_views_basic.py` passes; the migration applies on a copy of the shared database or a throwaway database and in CI; `make -C ops init-db` runs twice without error |
| 1 | **Typed periods and the resolver** | `phase-4-ask.md` section 6 (**step 4**, task 4.5) | The plan's table of kinds; `evals/ask/lab/periods.py` and `periods.jsonl` | `T tests/ask/test_periods.py` passes. The live scoring run (about 50,000 tokens, `gpt-oss-20b`) needs the owner's go-ahead and G2 |
| 1 | **Isolation, privilege and bypass tests; the damaged-return test** | `phase-4-ask.md` section 8 (**step 6**, task 4.1b) | Section 8 of the plan | `T tests/ask/test_views_isolation.py tests/ask/test_views_privileges.py tests/ask/test_damaged_return.py` passes, in CI too. In week 1 write the helper and tests that build their own two small shops; the fixture-shop tests follow Track E E7 (week 2) |
| 2 | **Phase 2 step 1: ADR 003 and the credential type** | [`phase-2-accounts.md`](implementation/phases/phase-2-accounts.md) section 6 (**step 1**) and section 4 (decisions D1 to D14) | Section 13 questions 1, 2 and 5 (recommendations are the default) | `make -C ops test` passes with no changed expectation; ADR 003 lists D1 to D14 with a decision for each |
| 2 | **Phase 4 step 7: tool core, `find_records`, `balance`, `stock`** | `phase-4-ask.md` section 9 (**step 7**, task 4.3a) | Section 9.1 and 9.2; the fixture shop from Track E E7 | `T tests/ask/test_tools_core.py tests/ask/test_tools_records.py` passes. Whichever of this step and Phase 2 step 15 runs first creates `qwiklog/text.py` with `normalize()` and its test |

Then weeks 3 and 4: Phase 4 steps 8 to 11 (sales tools, books tools, ranking and the rest, the SQL tool and its guard). Phase 2 steps 2 to 7 from week 5.

**Gotchas for Stream A.** The views must use `public.qwiklog_current_shop()`, not `current_setting('app.shop_id')` as the lab did (a session can set any value; the function also checks the credential digest). `provision` currently refuses any application role that belongs to another role, so it must be changed to allow exactly the reader's one membership of `qwiklog_ask_reader`. Copy the shared database (or use a throwaway one) before applying a migration to it.

### 9.2 Stream B: language and AI

| Week | Step | Plan file and step | Read first | Exit check |
| --- | --- | --- | --- | --- |
| 1 | **G1 entry check** (G1 is already merged) | Build plan section 10 (G1); sections 4 and 5 of this page | `ai/gateway.py`; `evals/README.md` for `--live` and `--replies` | The 30 entry cases and 3 missing sentences run with the owner's go-ahead; the result is judged by the rule in section 5 and recorded. **Also:** one test per Groq 400 code (`json_validate_failed`, `tool_use_failed`, `output_parse_failed`) |
| 1 | **G1.5: the scorer takes the 30 entry development cases through the graph** | Build plan section 10, G1.5; [`track-e-evaluation.md`](implementation/phases/track-e-evaluation.md) E5 | `evals/run.py`, `evals/entry/dev.jsonl`, `evals/README.md` | The 30 cases run offline from saved replies and live by hand; the baseline for today's graph is recorded (G1's check supplies it); refused replies, tokens, calls and latency are counted |
| 1 | **ADR 006 amendment, part 1 (tools and labels)** | `phase-4-ask.md` section 4 (**step 2**) | ADR 006 | The file lists every tool of the plan and the register rows of Phase 4 section 19. Part 2 (role defaults) waits for G4a |
| 2 | **G2: a model per role** | [`task-g-gateway.md`](implementation/phases/task-g-gateway.md) section 3 | Section 1 and 2 of the plan (what G1 left; the role table) | `T tests/ai tests/platform/test_model_gateway.py tests/capture tests/system/test_audit.py -q` passes, then `make -C ops test`. It also adds `openai/gpt-oss-safeguard-20b` to `MODELS` (Stream C needs this for R0.0) |

Then week 3: G3 (several messages per call, native tool calls), G4a (roles `ask_step`, `ask_reply`), G4b (migration **011**, which merges after 010). Week 4: Phase 4 step 12 (the agent loop). 3A and Phase 5 follow.

**Gotchas for Stream B.** Branch from `main`: G1 is merged, so any plan line that says to branch from `fix/qwen-json-mode` is out of date. Groq cannot combine tool calls with a response format: each call is one or the other. `gpt-oss` models "want to call tools" (11 of 20 strict replies came back as tool calls in the lab). Do not set `QWIKLOG_GROQ_MODEL_RESEARCH` while the frozen research experiment runs (research runs for the Ask study may).

### 9.3 Stream C: web, evaluation and research

| Week | Step | Plan file and step | Read first | Exit check |
| --- | --- | --- | --- | --- |
| 1 | **E1: layout, case format, the checker** | `track-e-evaluation.md` E1 | Sections 5 and 6 (layout, case format) | `python -m evals.check` and `pytest tests/evals/test_sets.py tests/evals/test_graph_suite.py` pass; `python -m evals.run --suite graph --quiet --replies evals/replies/graph-smoke-run2.jsonl` still runs; a CI step "Evaluation sets are well formed" |
| 1 | **Start E3: second-person review of the 67 existing cases** | `track-e-evaluation.md` E3 and section 7 (authoring, review, adjudication) | `evals/README.md` | Every case has `status: reviewed`; the disputes and minutes are in the pull request. Also closes the Phase 0 open item |
| 2 | **E7: port the scorer and the fixture shop** | `track-e-evaluation.md` E7; `phase-4-ask.md` section 5 (**step 3**) | The lab's `seed.py`, `gold.py`, `score.py`, `checks.py` | `pytest tests/evals/test_ask_suite.py` passes; `python evals/ask/lab/checks.py` reports 60 of 60 |
| 2 | **E8: Ask development conversion** | `track-e-evaluation.md` E8 | Phase 4 step 3's case format | The set runs offline from the lab's recorded replies and gives the recorded verdicts (or each difference is explained). Gold is hand-written SQL on base tables, never product code |
| 2 | **R0.0: qualify the research model** (**live**, about 30,000 tokens) | [`research-r0-r3.md`](implementation/phases/research-r0-r3.md) section 3 and R0.0 | Sections 1 to 4 of that plan | `python -m research.study.qualify --model openai/gpt-oss-safeguard-20b ...` passes the table (at least 18 of 20 valid; at most 1 tool call or cut-off; median at most 2,500 tokens; the console shows its own daily allowance). Needs the owner's go-ahead and G2's `MODELS` line |

Then weeks 3 and 4: E4 and the first 30 blind Ask questions (written by a teammate who has not seen the tools); E5; Phase 4 step 15 (the scorer); R0.1 to R0.4.

**Gotchas for Stream C.** The research plan keeps `qwiklog/research/` and the v1 pilot byte-identical; the repaired harness is new code in `research/study/` (it does not exist yet). The Ask gold is computed by hand-written SQL, **not** by `reports.profit` or `report_sale_lines` (the product under test).

---

## 10. Live model runs

### 10.1 The allowances

| What | Value | Where it comes from |
| --- | --- | --- |
| Tokens a day, **per model** | **200,000**, in a rolling 24-hour window | Groq's free limits, counted by the gateway per model (`gateway.CEILINGS`, [ADR 001](Phase%200%20Docs/001-groq-free-tier-measurements.md)) |
| Tokens a minute | 8,000 for every model the account may use (`gpt-oss-20b`: 8,000) | ADR 001 |
| Qwen | 7,000 input and **1,000 output** tokens a minute | ADR 001; `gateway.OUTPUT_CEILINGS` |
| Requests | 30 a minute, 1,000 a day | `gateway.CEILINGS` |
| **Research allowance** (experiments and evaluation) | **50,000** tokens a day by default (`QWIKLOG_RESEARCH_DAILY_TOKENS`); counts **every model together**, not each; raised per run and put back | `gateway.ALLOWANCES` |
| **Per shop** | **100,000** tokens a day (`QWIKLOG_SHOP_DAILY_TOKENS`), every model and role | `gateway.ALLOWANCES` |
| **Per person** | 10 model requests a minute (`QWIKLOG_ACTOR_RPM`); proposed 20 (section 12, G3) | `gateway.ALLOWANCES` |
| Audio (free plan) | 20 requests a minute, 2,000 a day, 7,200 audio seconds an hour, 28,800 a day (not re-verified) | Phase 5 plan |
| Models allowed in `MODELS` today | `qwen/qwen3.8-27b`, `openai/gpt-oss-20b`, `openai/gpt-oss-120b` | `gateway.py:27` |
| Models on the second account (3 December) | `qwen3.8-27b`, `gpt-oss-20b`, `gpt-oss-120b`, `gpt-oss-safeguard-20b`, `allam-2-7b`, `whisper-large-v3` and `-turbo`, prompt-guard, orpheus. **Not** `llama-3.3-70b-versatile` (404) | Build plan section 3 |

**Shop example.** An Ask question costs about 11,000 tokens. A busy shop's 100,000-token daily allowance is therefore 8 to 10 Ask questions, shared with its entries. That is fine for development and not for production.

### 10.2 The one-run-a-day order

All live runs share the second account's research counter, so **one run a day, in this order** (council, 5 December). Each run needs the owner's go-ahead. About **6 to 7 million tokens** in all (Qwen about 1.6M, `gpt-oss-20b` about 2.6M, `gpt-oss-safeguard-20b` 1.1 to 2.0M).

| Order | Run | Tokens | Model | Days | Stream |
| --- | --- | --- | --- | --- | --- |
| 1 | G1 entry check | about 50,000 to 90,000 | Qwen | 1 | B |
| 2 | R0.0 qualification | about 30,000 | `gpt-oss-safeguard-20b` | 1 | C |
| 3 | Phase 4 periods (step 4) | about 50,000 | `gpt-oss-20b` | under 1 | A |
| 4 | 3A L1 to L3 (number reader and review prompt) | about 70,600 | Qwen, `gpt-oss-20b`, `gpt-oss-120b` | 3 | B |
| 5 | Ask hostile set, then development set (Phase 4 step 20, runs 1 and 2) | development about 730,000 plus hostile | `gpt-oss-20b` (and `-120b` as reference) | several | B |
| 6 | 3A L4 to L7 | about 240,000 | Qwen, `-120b`, `-20b` | 4 to 5 | B |
| 7 | R0.6 headroom check | about 360,000 | `gpt-oss-safeguard-20b` | 2 | C |
| 8 | Ask on Qwen (step 20, run 3 onward) | within the gate total | Qwen | several | B |
| 9 | 3B (M1 to M6) | about 580,000 | as configured | 9 to 11 | B |
| 10 | Voice | about 270,000 chat tokens and 1,560 audio seconds | Whisper, Qwen | 5 | B |
| 11 | R2 frozen run and repeats | about 0.68 to 1.64M | `gpt-oss-safeguard-20b` | 4 to 10 | C |

The Phase 4 gate rows sum to about 2.3 million tokens (about 10 days of one model's allowance). Costs per unit: entry about 2,500 tokens (about 1,000 after 3A's cost package); Ask about 11,250 a question plus 400 for the reply; period reading about 500 a case.

### 10.3 How to run, save and re-score

1. Get the owner's go-ahead. The plan wants a **run card** per run (`evals/results/run-card-<date>.md`: set, split, model and mode, commit, prompt hashes, expected tokens, the allowance used). Run cards are planned (Track E E14); they do not exist yet.
2. Use the second account's key and its own gateway store (section 8.3). Raise `QWIKLOG_RESEARCH_DAILY_TOKENS` only to the day's need, and put it back.
3. Start the database (not the API server): `evals.run --live` runs the API in-process (a `TestClient`), creates a shop "Evaluation dev-1" in your database and sends each case through it, so every call is in the audit store. Read [`evals/README.md`](../evals/README.md) first.
4. Give the run a **new reply file** so the saved baseline is not overwritten: `.venv/bin/python -m evals.run --suite entry --live --replies .local/entry-check.jsonl`. Every reply is saved, one line per case, with tokens and latency.
5. **Re-score from the saved replies, with no model call:** run the same command without `--live`. Only cases with no saved reply call Groq, so a run stopped by a daily limit resumes where it stopped.
6. Record scores, tokens and entries (or questions) a day in the phase log (build plan section 19).
7. **Test sets are run once per phase that claims a result** (Track E: `--split test --claim "<phase>"`; planned, not built). Do not chase a score by re-running the development set repeatedly.

---

## 11. Decisions already made

The full dated list is [build plan section 17](../QWIKLOG_BUILD_PLAN.md#17-decisions-already-made). The ones that shape your work:

| Date | Decision |
| --- | --- |
| 30 Nov 2026 | Build a complete product that stops short of paid infrastructure, plus a research paper. Three people |
| 30 Nov | **Ledger before language.** Phase order as in section 7 (changed 4 Dec: Ask next) |
| 30 Nov | Research may switch from the graph question to "what helps Roman Urdu" if R0 shows no room for a graph |
| 30 Nov | Groq free tier for development. Sending shop sentences to Groq is acceptable before production (widened 3 Dec to ledger figures) |
| 30 Nov | **Commits use the `i230657@isb.nu.edu.pk` account and carry a single author** |
| 30 Nov | No offline interpretation mode and no manual-entry substitute. Fallbacks only where they make sense, and always listed |
| 30 Nov | Interpretation model `qwen/qwen3.8-27b`, provisional |
| 30 Nov | Only the shop owner uses the model: a khata is the owner's book. Whether the viewer role stays is decided in Phase 2 |
| 1 Dec | **No code interprets the user's language** |
| 1 Dec | LangGraph runs the entry pipeline, with a review step |
| 1 Dec | The second Groq account (`GROQ_API_KEY_2`) is for development and evaluation, with its own gateway store file |
| 1 Dec | Choosing records and reviewing amounts are one model call that always runs. Every node goes through the gateway. No LangGraph save-points in the database |
| 1 Dec | Spelled quantities, as well as amounts, go to the number reader. Spoken amounts are offered, never filled |
| 2 Dec | The agent should know the shop's catalogue and, when "chai" matches nothing clearly, ask what is meant (task 3.3) |
| 2 Dec | Entries of more than 4 items being refused is a problem to solve (task 3.2) |
| 2 Dec | PRs 17 and 18 merged. The cost package's order approved, including steps on `gpt-oss` models. Code may choose which number-word list to send by script. Shops may remember number phrases the owner confirmed |
| 2 Dec | Phase 1 decisions D1 to D5 approved as recommended (Ask's sales net of returns; nine fixed expense categories; reversal refused while a later entry depends on it; `opening_cash_paisa` dropped in 009; a migrated opening entry under the all-zero actor). D6 to D10 stand |
| 3 Dec | A zero supplier credit warns and needs a reason; the expense form starts with no category |
| 3 and 4 Dec | The Ask decisions (section 6.2). **Native tool calls; `gpt-oss-20b` agent; SQL tool on but never authoritative with the unchecked marker; Ask owner-only and viewers deferred; phase numbers kept; Ask next after task G** |
| 4 Dec | **Task G, "Gateway for every role"**; **G1 is urgent**; a live check for G1 on the second account is approved |
| 4 Dec | Stale **plans** are deleted after the plan is approved (git keeps them); **records** of what was built and measured are kept and marked |
| 4 Dec | Delete the stale plans, the three guides, `project-memory/` and the plan PDF. The two proposal PDFs are kept as submitted deliverables |
| 4 Dec | **Ask answers with ledger figures may go through Telegram** |
| 4 Dec | **Groq's terms are read and are the owner's concern** |
| 5 Dec | **G1 merged** with the graph part of its live check run and the 30 entry cases still to run (owner) |
| 5 Dec | The council's settlements: migration numbering 010 to 028; Phase 2 steps 26 to 28 move to Stream A; an Ask step may wait up to 120 s for the per-minute window (row "Ask step waits" in the register) |

---

## 12. Open questions for the owner, with the recommended default

**Default until decided = the recommendation.** Where a plan marks a question *settled*, it is listed for completeness. Questions starting with **X** are mine, not from a plan.

### 12.1 Working agreement (not from a plan)

| # | Question | Recommendation (default) |
| --- | --- | --- |
| X1 | The plan says "commit and push only when the owner asks", written for AI agents in the owner's checkout. How does it apply to the two of you? | Work in branches, open pull requests, never merge your own without the owner's say. One author per commit |
| X2 | Who takes streams A, B and C? Names are also needed for Track E (below) | The owner assigns. Names in `evals/manifest.json` once Track E E2 exists |
| X3 | Collaborators and old branches | `Harris-05` has write access. **`SyedAshherMajid`'s invitation was still pending on 5 December.** Delete the old merged branches once the owner agrees |
| X4 | Whose Groq account runs live runs? The plan's one-run-a-day order assumes one shared research counter | Each person uses their own key for their own testing; evaluation runs follow the run card and the owner's go-ahead |
| X5 | The plan says commits are authored by `i230657@isb.nu.edu.pk` (the owner's account). Do teammates commit under their own identity? | Own identity, single author per commit |

### 12.2 Phase 2: accounts, catalogue, vocabulary ([plan section 13](implementation/phases/phase-2-accounts.md))

| # | Question | Recommendation (default) |
| --- | --- | --- |
| 2.1 | Record "viewers cannot ask; they read the books only"? | Yes |
| 2.2 | Accept unverified email or phone identifiers, one-time invitation links, and a password reset done by an operator command (no email or SMS, zero spend)? | Yes, for development |
| 2.3 | No party merge: retire the duplicate (its balance must be zero) and move its names to the other as aliases; a product retires only at zero stock? | Yes |
| 2.4 | The owner taps "per case" or "per bottle" on every pack line for now (a wrong guess is a factor-of-12 error)? | Yes |
| 2.5 | Shops made by the command line are linked to a user by the operator with `adopt-shop`; no claim screen in the browser? | Yes |
| 2.6 | Who builds steps 26 to 28 (they touch `capture/` with 3A)? | **Settled:** Stream A, after 3.1 and 3.2 merge |

### 12.3 Task G ([plan section 10](implementation/phases/task-g-gateway.md))

| # | Question | Recommendation (default) |
| --- | --- | --- |
| G1 | Migration 011 goes to G4b, Phase 2 starts at 012? | **Settled:** yes |
| G2 | An Ask question (about 10,000 tokens) does not fit one minute of `gpt-oss-20b` (8,000). Let the loop wait for the window, at most about 120 seconds, shown on the page ("Ask step waits" register row); also cut each call to about 2,500 tokens | Yes (settled by the council). If no: the question fails with the 429 message after spending its tokens |
| G3 | Raise `QWIKLOG_ACTOR_RPM` from 10 to 20? (a question uses 4 to 7 calls) | Yes. It is only a ceiling on one person's speed |
| G4 | May the global `QWIKLOG_GROQ_MODEL` also move `ask_step` and `ask_reply`? | No. Their default is `gpt-oss-20b`, so one global setting cannot move the agent onto Qwen by accident. Only the Ask variables change them |
| G5 | `QWIKLOG_GROQ_MODEL_RESEARCH` must stay unset while the frozen research experiment runs? | Yes, with one lift: research runs for the Ask study may set it |

### 12.4 Phase 3 ([plan section 12](implementation/phases/phase-3-entry.md))

| # | Question | Recommendation (default) |
| --- | --- | --- |
| 3.1 | Which kinds are read by sentence? | Stock count yes. Opening no (a one-time setup; a form is clearer). Correction no (needs the original entry). Revisit after 3B |
| 3.2 | `qwiklog/units.py` keeps the unit table (kilo, botal, peti): a word list in code, against the rule | Keep it as a registered, time-limited exception; Phase 2 step 27 removes it |
| 3.3 | A per-item discount said for one line of several can only be an invoice discount (shared across all lines by gross) | Accept, with a note on the card. Totals are right; only the per-line profit split changes slightly |
| 3.4 | May 3A and 3B accept "at most 1 case lower on records and kinds, and no more wrong values without a warning" (the rule G1 uses)? (1 case on 30 is noise) | Yes |
| 3.5 | Chunks above the item limit, or ask the owner to split | Decide after live run L7. No answer needed now |
| 3.6 | Put the adopted models in code (`ROLE_DEFAULT["review"]`, `["numbers"]`) rather than only in `.env`? | Yes, so the packaged stack and tests agree. The setting still overrides |
| 3.7 | Approve live runs L1 to L9 in order (about 400,000 tokens over 6 to 8 days) and M1 to M6 (about 580,000) later | Yes for L1 to L9 now; ask again before M1 |

### 12.5 Phase 4: Ask ([plan section 21](implementation/phases/phase-4-ask.md))

| # | Question | Recommendation (default) |
| --- | --- | --- |
| 4.1 | The loop waits for the per-minute window (at most 120 s) | **Settled:** yes |
| 4.2 | May the dev proxy wait up to 180 seconds for an answer (`proxyTimeout`)? | Yes, for development |
| 4.3 | **Validation threshold** before the frozen test set is opened | 85 percent correct and **no `silent_wrong`** on the validation set. The lab pilot was 14 correct of 21 |
| 4.4 | Should code add the dates after a flow figure ("Rs 8,840.00 (2026-11-23 to 2026-11-29)") rather than asking the model to write them with `{d}` labels? | Yes: the period is always stated, with no extra guard failures |
| 4.5 | A fixed-tool figure computed from a search-made ref or date (S02's `sales({on_date: d1})`) counts as unchecked: naming it gives `answered_unverified` and the marker? | Yes (stricter than the build plan's text) |
| 4.6 | The gate's run-to-run check on the whole development set twice costs about 1,460,000 tokens (7 days). Use a fixed 20-question subset (about 460,000)? | Yes, chosen before the runs |
| 4.7 | Add `period` to `balance` and `stock` (an as-of day) and `party` to `credit_bills`? | Yes (Q25 and "kal tak Aslam ka udhar" need them) |
| 4.8 | Names with digits ("Red Tea 95g"): (a) names as labels filled by code, or (b) masking | (a) |
| 4.9 | Task 4.11 narrowed to one measures endpoint, a "Sales and credit" card and equality tests; existing report pages keep their endpoints | Yes for Phase 4; moving every page onto the tool layer can be Phase 6 work |

### 12.6 Phase 5: voice ([plan section 10](implementation/phases/phase-5-voice.md))

| # | Question | Recommendation (default) |
| --- | --- | --- |
| 5.1 | Pull steps 5.0 to 5.3 earlier (before 3B and Phase 4) and give the go-ahead for the first clips? Needs FFmpeg, three consents and at most 480 audio seconds (under 2% of a day); decides the script and language question | Yes |
| 5.2 | Names are not highlighted in the transcript review (finding a name would be code reading language); numbers by character class plus the model's "spoken number" flags | Accept; 5.8 measures name errors. The alternative (the entry read returns a quote for each name) belongs to 3B |
| 5.3 | Replace the client-supplied `original_transcript` by a server-held `transcription_id` (changes `POST /api/drafts` for API clients) | Yes: the only way to prove what Whisper returned |
| 5.4 | Who are the three speakers (S1, S2, S3) and who reviews the reference transcripts? The held-out speaker takes no part in 5.3, 5.7 or 5.9 | The owner decides and records the codes in `speakers.json` before anyone records |

### 12.7 Phase 6: release ([plan section 10](implementation/phases/phase-6-release.md))

| # | Question | Recommendation (default) |
| --- | --- | --- |
| 6.1 | Telegram edits limited to tapping offers, ticking issues, approve or discard; anything needing typing opens the web app | Yes |
| 6.2 | Explicit entry or question mode (two buttons and `/ask`), never by reading the words | Yes |
| 6.3 | One bearer token per Telegram link, as an ordinary API client with no database or model key | Yes |
| 6.4 | Backups scheduled by the host's systemd timer or cron, not a container | Yes |
| 6.5 | Which demo, if any? | A team machine plus a recording; no hosted demo unless a free host passes 6.7's checks without a card on file |
| 6.6 | Who reads the Telegram Bot terms (6.8) and signs off any limit on storing shop data there? | The owner reads them once (Groq's terms are already the owner's concern) |

### 12.8 Research ([plan section 13](implementation/phases/research-r0-r3.md))

| # | Question | Recommendation (default) |
| --- | --- | --- |
| R.1 | Research model: `openai/gpt-oss-safeguard-20b` (add to `MODELS`) after the R0.0 test; `gpt-oss-120b` on free days if it fails | Yes |
| R.2 | The 12 development families cannot show a join or grain error, so R0 needs a **12-question path probe set** on the research database (about 6 to 9 hours to write) | Yes; otherwise the stopping rule fires by construction |
| R.3 | Leave `qwiklog/research/` and the v1 pilot byte-identical and put the repaired harness in `research/study/` | Yes |
| R.4 | A validation split of 12 families (the plan lists it as missing but does not size it) | 12 |
| R.5 | A date for the R0.8 supervisor meeting, and who decides the venue | The week R0.7 finishes |
| R.6 | Which of the three read and write Roman Urdu and Urdu script fluently? Every family needs two such readers | The owner names them |

### 12.9 Track E ([plan section 17](implementation/phases/track-e-evaluation.md))

| # | Question | Recommendation (default) |
| --- | --- | --- |
| E.1 | Who is A, B and C, and who reads Urdu script? (two fluent readers on every set) | Name them in `evals/manifest.json` |
| E.2 | Who collects real shopkeeper sentences, with what consent wording? | A one-paragraph consent text, names and phone numbers changed, 30 sentences |
| E.3 | Test sets in the repository: a hash freeze, a ledger and an exposure rule (no secret file) | Yes |
| E.4 | Ask validation and test sizes: 30 before the gate (4.0b), 80 by Phase 4's acceptance | Yes |
| E.5 | Periods: 20 validation and 20 test, with different clocks (about 20,000 tokens in all) | Yes |
| E.6 | The reserved voice speaker, chosen before any tuning | The person who tunes the entry prompts least |

### 12.10 From Phase 1 (owner's review, [issues](Phase%201%20Docs/Phase_1_Issues.md))

| # | Question | Recommendation (default) |
| --- | --- | --- |
| P1.1 | Reports by reference date (yesterday's sale reversed today: should yesterday's profit change?) | Leave until a shopkeeper asks |
| P1.2 | Warn when an opening debt already stands for the same party | Decide in Phase 2 or 3B |
| P1.3 | Delete the merged branches on GitHub | Yes, once you are satisfied |

---

## 13. Known risks and problems

### 13.1 The main ones, in shop terms

| # | Risk | Shop example | What the plan does |
| --- | --- | --- | --- |
| 1 | **Groq's strict-mode refusals (G1).** Fixed by the merged JSON-object mode, but **not yet checked on the 30 entry cases** | If it does worse than hoped, cards come out wrong or **Read** fails | Run the check in section 5 first |
| 2 | **An Ask question (about 10,000 tokens) does not fit one minute of `gpt-oss-20b` (8,000).** It must wait for the next minute | The owner asks about Noor and waits up to two minutes | "Ask step waits" (register); trim each call to about 2,500 tokens (task 4.3d). Unmeasured end to end |
| 3 | **Whisper may write spoken numbers as digits.** The spoken "pachpan" may come back as "55" in the transcript, and no later step can tell | A voice entry "ek doodh pachpan mein" shows "55" in the transcript with no sign it was said in words | Transcribed figures are offered for a tap, never filled; speech has never run live. Phase 5 steps 5.0 to 5.3 test it |
| 4 | **The research stopping rule fires by construction on single-table families.** The 12 development families cannot show a join error | R0 says "no room for a graph" only because no question needed a join | The 12-question probe set (R0.5, question R.2) |
| 5 | **The lab gold partly came from product code.** The lab used `reports.profit` for its profit gold, so a bug in reports would hide | The gate would say Ask agrees with profit while both are wrong | Phase 4 step 3 and Track E E8 re-derive product sales and profit gold from receipts; equality with `reports.profit` is a separate cross-check |
| 6 | **Urdu-script fuzzy matching needs a UTF-8 database.** Today's local cluster is C locale | "دودھ" finds Milk only when it equals the name or alias exactly | Packaging (Phase 6) uses a UTF-8 locale. Documented in `db/README.md`; the README does not say it yet |
| 7 | **Qwen is a Groq preview model.** It can be withdrawn at short notice. Backups (`gpt-oss-20b`, `-120b`) were checked for a working call, not for accuracy as the read | The owner wakes up and every entry fails | An unavailable model fails clearly; the owner moves the role by changing its setting (G2) |
| 8 | **The 6 to 7 million token live budget sits on one account**, at one run a day (section 10) | A run stops at a daily limit and resumes the next day. The whole programme takes weeks of calendar time | Run order, resumable harness, the owner's go-ahead |
| 9 | **Nothing has been reviewed by anyone other than the owner.** No real shopkeeper has used it. The 52 entry sentences were written by one author; no second speaker has checked them | The first real shopkeeper may type something nobody tried | Track E: a second reviewer on every case, real consented sentences (E3, E6) |
| 10 | **The accuracy of spoken-number handling relies on the models flagging that a number was said in words.** No code stands behind it, by design | "1 doodh 5 sau ka" quoted as just "5", read as 5, and the review agreeing: PKR 5 would be filled | Track E measures how often; the cost study's option 6 (remembered phrases) |
| 11 | **Entry cost.** About 2,500 tokens an entry: about 80 entries a day on one account | A busy shop runs out by mid-afternoon | 3A's package targets about 200 entries a day, only if `gpt-oss` caching is real |
| 12 | **Entries above 4 items are refused** ("split it") | A supplier delivery of 6 items | Task 3.2: about 8 items; chunks above |
| 13 | **An entry can fail on a record label.** The review sometimes wrote "Milk" for "p1". Fixed by `e1c2b10`; not seen in 12 live sentences | The entry fails after spending its tokens | Watch for it in the section 5 check |
| 14 | **`gpt-oss` models want to call tools.** Given a strict reply that looks like a tool call, `gpt-oss-20b` answered with a tool call 11 times in 20 | The entry review on `gpt-oss-120b` could fail the same way | Measure in 3A A5 and A6; check the review's schema name |
| 15 | **No cached tokens were reported in the Ask lab** (reported sporadically in the cost study) | The 200-entries-a-day target may be about 150 | Measure in 3A A2 and A6 |
| 16 | **A lost owner token cannot be reissued.** Only its digest is stored | An owner loses the token and the shop is locked | Phase 2 (accounts and API tokens) |
| 17 | **Reports and guards were never measured on a long history** | A shop with two years of entries may see slow approvals | Phase 6 |
| 18 | **JSON mode costs about 40% more tokens** than strict mode | A shop's daily allowance covers fewer entries | 3A's cost package; re-measure |

### 13.2 Phase 1's open issues ([`Phase_1_Issues.md`](Phase%201%20Docs/Phase_1_Issues.md), 14 items)

No wrong books were found by the fixtures, the invariant test or the verifier. Open:

| # | Issue | Shop example |
| --- | --- | --- |
| 1 | **A reversal counts on the day it is posted,** so an earlier day's report does not change | A 600 sale reversed today: yesterday still shows +600 and today -600. The correction card says so. Option: a report by reference date (owner: leave) |
| 2 | **A second opening debt for the same party is accepted** | Typing "Aslam owes 4,000" twice posts twice. Corrected by reversal. Option: warn |
| 3 | A receipt's `payments` shows amounts as positive whether money came in or went out | The journal beside it has signs |
| 4 | The database does not check the rounded share of a partial return | Only a writer bypassing Python could use it; Python was right in 40 randomised trials |
| 5 | Three key length limits: 128 over HTTP, 200 in `confirm()`, 180 with a replacement | The 180 rule is unreachable over HTTP |
| 6 | The API does not tell the page the shop role | A viewer sees **Return items** and gets a 403 |
| 7 | A stock count's receipt shows the absolute difference only | Shortage or surplus is visible in the journal |
| 8 | Two unresolved approvals from different cards overwrite each other's saved copy | The one-at-a-time assumption |
| 9 | A replacement opened from the old draft drops fields the form does not show | |
| 10 | A correction's unused replacement draft can never be posted or removed | Fixed by discarding drafts (Phase 2 step 24) |
| 11 | Correction radio buttons are unstyled | Cosmetic |
| 12 | A failing invariant test also reports `ObjectInUse` from teardown | Test noise |
| 13 | The browser test mock still answers 409 for "exceeds the cash available" where the API answers 422 | The mock should follow |
| 14 | Running-balance guards and reports not measured on a long history | Release work |

Not verified: the changed digital-payment message was never tried against the live model; the entry graph suite was never re-scored from saved replies in Phase 1.

### 13.3 What nobody has checked

Voice against the real service; Roman Urdu number words above 20 on anything but the 108-phrase set (the number reader scored 106 of 108; whole sentences were all right but all had one shape); real shopkeeper wording; hostile questions live; run-to-run variation; the graph's accuracy (the 15-sentence run is a smoke test).

---

## 14. Fallback register summary

The full register is [build plan section 3](../QWIKLOG_BUILD_PLAN.md#fallback-register) (it holds triggers and reasons; **update it whenever you add, change or remove one**). Ordinary settings with defaults (quota ceilings, file paths, ports) are not listed there. The entry graph adds no substitute path: a step that fails fails the entry with a clear error, and there is no fallback to the earlier single call. Removed in Phase 0: the offline rule parser, its unset-mode default, manual-entry suggestions, silent model-mode defaults, the unmarked catalogue price of the offline parser, the guessable seed token, the `gpt-oss-20b` default and model calls without a shop.

### 14.1 In the code today (on `main`)

| # | Fallback (one line) | Where |
| --- | --- | --- |
| 1 | A sale or purchase with no `payments` list counts everything paid as cash (old drafts) | `ledger/review.py` |
| 2 | A receipt or supplier payment with no tender is cash | `api_models.py`, `settlement.py` |
| 3 | Opening cash recorded before migration 009 becomes an `opening` event under the all-zero actor, hash `migration-009` | migration 009 |
| 4 | A migrated opening event takes today's date when the shop has no events | migration 009 |
| 5 | A saved draft with no `draft_type` is a sale or purchase | `ledger/drafts.py` |
| 6 | A draft of a new kind with no note gets a fixed text label ("Stock count") | `ledger/entries.py` |
| 7 | A new receipt or payment card starts with **Cash** selected | `PaymentReview.tsx` |
| 8 | An error with no message shows "Something went wrong. Please try again." | `errorMessage.ts` and others |
| 9 | A sale with no stated price takes the catalogue price, marked on the card | `capture/guard.py` |
| 10 | Cash words with no amount ("paid in full") fill the invoice total as cash, marked | `capture/guard.py`, `words.py` |
| 11 | An amount with any part said in words is not filled in: the reader offers it, the owner taps | `capture/numbers.py`, `guard.py` |
| 12 | A quantity said in words is filled in when the number reader and the entry reading agree and the review does not differ | `capture/guard.py` |
| 13 | The review gives no value for a field: counts as no objection, the reading stands | `capture/guard.py` |
| 14 | The record the review points at is chosen even when the words are not exactly its name ("dudh" for Milk), with a warning | `capture/guard.py` |
| 15 | A number counts as spelled if the reading marks it "words" or its quote has no digits | `capture/guard.py` |
| 16 | A cash phrase in which the number reader finds no amount is ignored; the cash-words rule applies | `capture/guard.py` |
| 17 | An unknown unit word with quantity 1 and no price ("painsath") is offered as a price suggestion for a tap | `capture/guard.py` |
| 18 | A question whose period the model left out takes it from the words (aaj, kal): **removed in Phase 4 step 22** | `ask/questions.py` |
| 19 | A currency word given as a money question's unit ("rupay") is ignored: **removed in step 22** | `ask/questions.py` |
| 20 | A stock or balance question with no date is answered as of now: **removed in step 22** | `ask/questions.py` |
| 21 | A unit equal to the product's own name ("3 jam") is read as no unit | `capture/guard.py` |
| 22 | No unit said: quantity and price are read in the product's base unit | `capture/guard.py` |
| 23 | With quantity exactly 1, a stated amount is accepted as the unit price | `capture/guard.py` |
| 24 | A quote the model shortened with "..." counts if its parts appear in order | `capture/guard.py` |
| 25 | An amount said in words may be offered on the check step's say-so | `capture/guard.py` |
| 26 | An entry of more than 4 items is refused with "split it": **replaced by a measured limit in 3.2** | `capture/graph.py` |
| 27 | No stated discount means zero (unless the review heard one or the words mention one) | `capture/guard.py` |
| 28 | An unreadable `Retry-After` from Groq means waiting 60 seconds | `ai/gateway.py` |
| 29 | If browser storage is blocked, the remembered party on Statements is not kept after reload | `Statements.tsx` |
| 30 | If browser storage is blocked, an unresolved approval cannot be recovered after reload (the card says to keep the tab open) | `Capture.tsx`, `PaymentReview.tsx` |
| 31 | A 16 kHz mono WAV works without FFmpeg: **removed in Phase 5 step 5.1** | `ai/audio_gateway.py` |
| 32 | The research study shrinks to 24 question families if time or quota run short (declared before the test set opens) | research protocol |
| 33 | **JSON-object mode for Qwen in every role** (one re-ask, then a clear error): **built in G1, merged 5 December**; removed when strict mode is reliable | `ai/gateway.py` |

### 14.2 Added by later phases (not built yet; added to the register when built)

| # | Fallback (one line) | Step |
| --- | --- | --- |
| 34 | Invalid Ask step re-asked: the error goes back to the model and counts toward the 6-call limit | Phase 4 step 12 |
| 35 | The SQL search when no tool fits: its figures are `u` labels with the fixed marker. Switch `QWIKLOG_ASK_SQL`, default on | step 11 |
| 36 | Ask reply re-asked once on a guard failure; the figure cards are still shown | step 14 |
| 37 | Ask uses the single exact `find_records` match and lists similar names as alternatives | steps 7 and 12 |
| 38 | Ask step waits up to 120 seconds for the per-minute window; the wait is not a call | step 12 |
| 39 | Ask SQL limit: a query with no `LIMIT`, or above 51, is rewritten to 51; 20 rows shown | step 11 |
| 40 | Follow-up re-run: a carried figure's tool is re-run with today's date | step 13 |
| 41 | Legacy bearer actors: a token made before Phase 2 works as an owner of its shop, with no session | Phase 2 step 1 |
| 42 | A posted line with no entered quantity shows the base quantity and unit | Phase 2 steps 20 to 22 |
| 43 | Remembered number phrase: the reader is skipped and the stored value is offered for a tap | Phase 2 step 28 |
| 44 | Alias, pack and unit exact match (a fixed lookup on text the owner confirmed) | Phase 2 steps 26, 27 |
| 45 | Word-list exceptions, time-limited: `qwiklog/units.py` (removed Phase 2 step 27); the `aur`/`and` count in `gateway.output_cap` (removed 3A A8); the duplicate warning by `pg_trgm` (warns, never chooses) | various |
| 46 | Ask choices: when the lookup finds nothing, the card offers the shop's first 8 records and "a new item"; nothing is chosen | 3A A10 |
| 47 | Proposal: an entry of a new kind that cannot make a complete body returns an unsaved proposal that prefills the form | 3B B3 |
| 48 | A per-item discount on one line of several is applied as a shared invoice discount, and the card says so | 3B B8 |
| 49 | No catalogue price after a clarification: the price is left empty | 3A A11 |
| 50 | Telegram at-most-once: if the bot dies mid-update, that update is lost and the user resends | 6.8 |
| 51 | Backup without the manifest copy until 6.5 (temporary) | 6.4 |
| 52 | Research value-arm code retrieval: code, not a model, ranks entity candidates from the question's tokens; frozen research only, never imported by the product | `qwiklog/research/intent.py` |

**If you find a fallback that is not on this list, tell the owner and add it.**

---

## 15. Where everything is

### 15.1 Repository map

| Path | What is in it |
| --- | --- |
| `README.md` | Product description, how to run, how entries are read, tracing, verification, repository map |
| `CLAUDE.md` | What every agent reads first: where to start, and the standing rules |
| `QWIKLOG_BUILD_PLAN.md` | **The build plan.** 19 sections |
| `docs/Current_Status_4_December_2026.md` | This page |
| `ops/` | `Makefile` (all the `make -C ops ...` commands) and `compose.yaml` (the Compose database) |
| `scripts/` | `configure.py` (makes `.env`), `local_postgres.py` and `postgres-linux/` (private PostgreSQL), `check_commits.sh` (pull-request guards) |
| `.github/workflows/ci.yml` | The one CI job |
| `db/migrations/` | `001` to `009`, append-only. `db/README.md` explains roles, provisioning and upgrades |
| `services/api/pyproject.toml`, `uv.lock` | Python project and lockfile |
| `services/api/qwiklog/main.py`, `api_models.py` | The FastAPI routes (`/api/health`, `/ready`, `/catalog`, `/products`, `/parties`, `/entries`, `/drafts`, `/settlements`, `/events`, `/reports/*`, `/summary`, `/transcribe`, `/ask`) and their bodies |
| `services/api/qwiklog/platform/` | `db.py` (sessions and roles), `manage.py` (provision, migrate, create-shop, seed-demo, purge-audit), `catalog.py` |
| `services/api/qwiklog/ledger/` | Drafts, entries, `posting/` (one handler per event kind), settlements, statements, `reports.py` |
| `services/api/qwiklog/capture/` | The entry graph: `graph.py`, `provider.py` (the read step), `numbers.py`, `review.py`, `guard.py`; and the word lists `words.py`, `vocab.py` (to be removed) |
| `services/api/qwiklog/vocabulary/` | `lookup.py`, the shared record lookup (`pg_trgm`) |
| `services/api/qwiklog/ai/` | `gateway.py` (quota, models, modes), `audio_gateway.py`, `audit.py` |
| `services/api/qwiklog/ask/`, `reporting/` | Today's Ask (to be replaced in Phase 4) |
| `services/api/qwiklog/research/` | **Frozen** research arms. Do not edit |
| `services/api/qwiklog/readiness.py`, `continuation.py` | The readiness probe; the signed follow-up token |
| `apps/web/` | The Next.js dashboard. `components/` (one per view), `lib/`, `e2e/` (Playwright specs), `tests/`, `AGENTS.md` |
| `tests/` | Backend tests by area: `ask`, `capture`, `ledger`, `platform`, `research`, `system`, `evals`, `e2e/serve.py`, `groq_stub.py`, `replies.json` |
| `evals/` | `run.py` (scorer and live recorder), `entry/`, `graph/` (15 smoke sentences), `ask/` (`dev.jsonl`, and `lab/`), `catalog/`, `replies/` (saved model replies). `README.md` |
| `evals/ask/lab/` | The tracked Ask lab (3 December): questions, fixture seed, prototype views, checks, recorded runs. Evidence and prototype, not product code |
| `research/` | The research pilot: `manifest.py`, `fixtures.py`, `pilot.py`, `results/`, and number-word experiment scripts. `README.md` |
| `refinement/` | Specifications: `bookkeeping.md` (posting rules), `language.md` (entry flow and fixtures), `retrieval.md`, `evaluation.md`, `feedback.md`, `process.md`. **Do not read `delivery.md`** |
| `genai-practice-notes/` | Course lessons applied to Enterlogue (partly stale) |
| `docs/proposals/` | Initial and refined proposals, the supervisor's analysis. Ignore milestone labels, points and deadlines |
| `docs/decisions/` | ADRs from 004 on (004 entry graph, 006 Ask). 001 and 002 are in the phase folders; 003 (accounts), 005 (research) and later are to be written |
| `docs/research/` | Design research: `ask-pipeline-report.md`, `entry-pipeline-report.md` (and notes), `entry-cost-options.md`, `number-words-experiment.md` |
| `docs/implementation/phases/` | The nine detailed plans (section 7.2) |
| `docs/Phase 0 Docs/`, `docs/Phase 1 Docs/` | The records of Phases 0 and 1 |
| `docs/course/`, `docs/assessment/` | **Do not read or update** |

### 15.2 Document map: which document answers which question

| Question | Read |
| --- | --- |
| Where are we and what next? | This page, then [build plan sections 1 to 6](../QWIKLOG_BUILD_PLAN.md) |
| What is the rule for X? | [Build plan section 3](../QWIKLOG_BUILD_PLAN.md#3-constraints-and-rules) |
| What exactly does phase N build, step by step? | Its plan in `docs/implementation/phases/` (section 7.2) |
| How does an entry become a card? | [ADR 004](decisions/004-entry-graph.md), the [pipeline report](research/entry-pipeline-report.md), README "How entries and questions are read" |
| Why is the entry so expensive, and how to cut it? | [Entry cost options](research/entry-cost-options.md) |
| Why are spoken numbers offered, not filled? | [Number-words experiment](research/number-words-experiment.md) |
| How does the ledger post each kind? What are the fixture figures? | [ADR 002](Phase%201%20Docs/002-ledger.md), [`refinement/bookkeeping.md`](../refinement/bookkeeping.md) |
| What did Phase 1 leave open? | [Phase 1 issues](Phase%201%20Docs/Phase_1_Issues.md), [decisions](Phase%201%20Docs/phase-1-decisions.md) (start with "Check these first") |
| What did Phase 0 decide without the owner? | [Phase 0 decisions](Phase%200%20Docs/phase-0-decisions.md) (53 choices) |
| What are Groq's free limits and model qualities? | [ADR 001](Phase%200%20Docs/001-groq-free-tier-measurements.md) |
| How will Ask work, and what did the lab measure? | [ADR 006](decisions/006-ask-agent.md), [Ask report](research/ask-pipeline-report.md), [Phase 4 plan](implementation/phases/phase-4-ask.md) |
| What are the help passages? | [Knowledge base plan](implementation/phases/ask-knowledge-base-plan.md) |
| How do I write or run an evaluation set? | [`evals/README.md`](../evals/README.md), [Track E plan](implementation/phases/track-e-evaluation.md) |
| What does the research study do? | [`research/README.md`](../research/README.md), [research plan](implementation/phases/research-r0-r3.md), [`refinement/evaluation.md`](../refinement/evaluation.md) |
| How are roles, migrations and the database set up? | [`db/README.md`](../db/README.md) |
| What does the product promise? | [Refined proposal](proposals/Qwiklog_Refined_Proposal.md), [supervisor's analysis](proposals/Dr.Akhtar_Analysis.md) |
| What do the course lessons say about this? | [`genai-lessons-for-qwiklog.md`](../genai-practice-notes/genai-lessons-for-qwiklog.md) (partly stale: written before the entry graph and Ask design) |

**Stale documents** (a first line says so): the [Phase 0 handoff](Phase%200%20Docs/Phase_0_Handoff.md) (describes `main` at `835cdb4`, before the graph). The Phase 1 handoff's section 2 ("the owner's new direction") predates ADR 006; the build plan is current. The two proposal PDFs are kept as submitted deliverables.

---

## 16. Glossary

| Term | Meaning |
| --- | --- |
| **Khata** | The shopkeeper's notebook of who owes what |
| **Kiryana** | A small neighbourhood grocery shop |
| **Udhaar** | Credit: goods given or taken now, paid later. Aslam's "udhaar" is what he owes |
| **Tender** | How something is paid: cash, bank, wallet (credit is not a tender) |
| **Paisa** | One hundredth of a rupee. All money is stored as whole paisa |
| **Ledger, journal, event, line** | The double-entry books. An **event** is one posted thing (a sale, a receipt). Its **lines** are the items. The **journal** holds the debits and credits. There is no stored balance: every balance is a sum over the journal |
| **Posting** | The moment an approved draft becomes a record in the books |
| **Draft, card** | What the model's reading becomes before approval; the screen showing it |
| **Reversal, replacement** | The only way to fix a posted entry: a new entry that cancels it, optionally with a corrected one |
| **Sentence entry vs posting** | A typed sentence vs a record in the books |
| **Review** | The second model look at the first reading |
| **Guard** | A code check on characters, shapes and tags. It never reads words |
| **Strict mode vs JSON-object mode** | Groq checks the reply's shape (strict), or our code checks it (JSON-object) |
| **Labels in entry** | p1 is a product, c1 a customer, offered by code |
| **Refs and labels in Ask** | r1 is a record, f1 a figure, d1 a date, u1 an unchecked figure from the SQL search (the search's rows are called **leads**), h1 a help passage |
| **Marker** | The fixed sentence code adds when an answer rests on a `u` figure: "Worked out by a search the app could not check. Open the entries to confirm." |
| **Form A and form B** | In form A the model calls tools through Groq's built-in tool feature. Form B, our own step format, is not built |
| **Gate** | The measured run (Phase 4 step 20) that confirms models and settings |
| **Silent wrong, needless, partial, leak** | A wrong figure with no warning; asked or refused when it could answer; some figures left out; another shop's figure |
| **Fixture, gold** | A test case with a known right answer |
| **ADR** | Architecture decision record: a short note of context, options, decision, consequences |
| **Track E** | The test cases and gold answers (section 15 of the plan) |
| **Stream** | One teammate's lane (A, B or C) |
| **3A, 3B, R0, G** | Cheaper entry; every kind by sentence; the research check; the gateway task |
| **Gateway** | `qwiklog/ai/gateway.py`: the only way to call a model. It counts tokens, enforces allowances, writes the audit |
| **Role (model)** | A job the gateway knows (`entry`, `numbers`, `review`, `question`, `research`; later `clarify`, `ask_step`, `ask_reply`). Not to be confused with a **database role** (`qwiklog_writer`, `qwiklog_reader`, `qwiklog_ask_reader`) or a **shop role** (owner, viewer) |
| **Allowance** | A daily or per-minute budget the gateway enforces: per model, per shop, per person, for research |
| **Number reader** | The model step that reads numbers said in words ("pachpan") |
| **Migration** | A numbered SQL file that changes the database. Applied in order, never edited after |
| **Row-level security (RLS)** | PostgreSQL rules so a shop sees only its own rows |
| **Tenant isolation** | One shop never sees another's data. The Ask lab seeded an "Other Shop" with its own Aslam owing Rs 99,000 to prove it |
| **Bearer token** | A secret string a client sends to prove who it is. Today every shop is opened with one. Phase 2 adds sign-in with a session cookie |
| **Pilot, harness** | The research code that runs the question families; the deterministic pilot calls no model |
| **Preview model** | A Groq model that may change or vanish at short notice (Qwen) |
| **Worktree** | A second checkout of the same repository in another folder. Never start the database from one |

---

## 17. How to work with the plan

How the build plan and the phase plans relate, and what to read for a task: [Start here](#start-here-how-to-find-every-other-document).

1. **Open a phase by reading its plan** in `docs/implementation/phases/` (and sections 1 to 6 of the build plan the first time). Check its entry conditions.
2. **Agree the task list with the owner** before writing code. A detailed plan is a proposal until then. Record any design decision as an ADR in `docs/decisions/NNN-title.md`: context, options, decision, consequences.
3. **Build in small, reviewable steps:** one branch and one pull request per step, about 400 lines of diff or fewer, **with its tests**. Database changes are new migrations, and their constraints get their own tests. A step is done only when its **exit check** has run, not when it should pass.
4. **Evaluate.** Run the backend tests, web tests, build, the pilot and, for language or AI changes, the relevant evaluation set. Record scores, tokens and entries (or questions) a day in the phase log.
5. **Never merge before CI is green.** Run `scripts/check_commits.sh origin/main` before every push. One author, no `Co-authored-by`.
6. **Record results in the phase log** ([build plan section 19](../QWIKLOG_BUILD_PLAN.md#19-phase-log)): started, finished, the log file, notes.
7. **Update the plan and the fallback register when something changes.** If the code and a plan disagree, the code is right: fix the document and say so in the pull request. A plan that says "next free migration number" is out of date; use the table in section 7.
8. **Stale plans are deleted, records are kept.** When a phase closes, its detailed plan is deleted (git keeps it) after what is still true has gone into the build plan. Records of what was built and measured are kept and marked (a first line saying when it was written, that it is stale, and where the current information is). A document that survives must not link to one that does not.
9. **Definition of done for a phase:** every exit check met and verified by running it; tests, build and pilot pass in CI; no regression on the frozen evaluation sets (or one explained and accepted by the owner); every new model call goes through the gateway with a versioned prompt and schema, is covered by the audit store, and has its tokens per entry (or question) recorded; nothing a model returns writes to the books or supplies a figure; the README and phase log describe the change.
10. **When you are stuck or find a problem the plan does not cover,** write it in the pull request, add it to the right "Questions for the owner" table, and carry on with the recommendation as the default.
