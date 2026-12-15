# Enterlogue build plan

The working agenda for building Enterlogue into a complete product and writing its research paper, phase by phase. Agreed with the repository owner on 30 November 2026. **Rebuilt from scratch on 4 December 2026** from what Phases 0 and 1 built, the entry graph as merged, and the Ask design (ADR 006 and its lab). The plan before this one is in git history (commit `44be3f9`).

**New here?** Start at [the current status page](docs/Current_Status_4_December_2026.md): it says where the project is, what to read for each task, and how this plan relates to the phase plans.

**How to use it.** Read sections 1 to 6, then the section of the phase you are starting. Agree that phase's detailed task list with the owner before writing code. When it finishes, tick its exit checks and record it in the phase log (section 19). Section numbers stay fixed, because other documents point at them (section 3 holds the fallback register; section 19 the log).

**Glossary.**

- **Sentence entry vs posting:** a typed sentence vs a record in the books.
- **Tender:** how paid: cash, bank, wallet.
- **Review:** the second model look at the first reading.
- **Guard:** a code check on characters, shapes and tags. It never reads words.
- **Strict mode vs JSON-object mode:** Groq checks the reply's shape (strict), or our code checks it (JSON-object).
- **Labels in entry:** p1 is a product, c1 a customer, offered by code.
- **Refs and labels in Ask:** r1 is a record, f1 a figure, d1 a date, u1 an unchecked figure from the SQL search (the search's rows are called leads: they only help the agent find records, days or parties).
- **Form A and form B:** in form A the model calls tools through Groq's built-in tool feature. Form B, our own step format, is not built.
- **Gate:** the measured run (task 4.9) that confirms models and settings.
- **Silent wrong, needless, partial, leak:** a wrong figure with no warning; asked or refused when it could answer; some figures left out; another shop's figure.
- **Fixture, gold:** a test case with a known right answer.
- **ADR:** a short decision record.
- **Track E:** the test cases and gold answers (section 15).
- **Stream:** one teammate's lane (section 4).
- **3A, 3B, R0, G:** cheaper entry; every kind by sentence; the research check; the gateway task.

> **G1, Qwen in JSON-object mode for every role, entry included (owner, 4 December 2026): built and merged. One check is left.**
> Groq now rejects many of Qwen's replies, so an owner who taps Read can see an error. Fix: write the reply's shape in the instructions and let our code check it.
> **Merged into `main` on 5 December 2026** (PR 25). 967 tests pass. The 30 entry cases are still to run live on the merged code (status page, section 5). Full text: section 10, G1.
> Phase 4 (Ask) runs next, after the shared gateway task G. 3A, Phase 2 and R0 run on the other streams (section 4).

> **6 December 2026: scope cut for submission.** The owner cut the plan to a research study (plain, value and graph arms in one run, no gate), the Ask agent shown live (Phase 4 steps 20 reduced, 21 and 22) and the paper. Phase 2 steps 7 onwards, 3A, 3B, Phase 5 and Phase 6 are cut until after submission; their plans are kept. [The submission plan](NEW_PROPOSED_CUT_DOWN_PLAN.md) governs until then and overrides sections 6 and 9 to 15 where they differ.

---

## 1. Where we are

Written on 4 December 2026. `main` is at `44be3f9`. Where this and the code differ, check the code.

### Done

| Work | State | Where it is recorded |
| --- | --- | --- |
| **Phase 0:** foundations and safety net (CI, audit store, gateway allowances, no offline mode, kept partial entries, lost-approval recovery) | Merged into `main`, every exit check run | [Phase 0 docs](docs/Phase%200%20Docs/), starting with the handoff |
| **Fix pass F1 to F3:** a number checked against every number in its quote, reply limits per model, an API-key bug found by the live check | Merged into `main` (`4ac8c88`) | Plan in git history, commit `44be3f9`; [ADR 004](docs/decisions/004-entry-graph.md) |
| **The entry graph** (Phase 3's core, built early): read (model) → lookup (code) → numbers (model, when a number is said in words) → review (model) → guard (code), every step recorded (migration 007), similar-name search (migration 008) | Smoke-tested live and **merged into `main` on 2 December 2026** (PR 17, the graph, and PR 18, the draft card) | [ADR 004 part 1](docs/decisions/004-entry-graph.md) |
| **Cost study:** where the graph's tokens go and how to cut them | Measured probe, options ranked, order approved | [Entry cost options](docs/research/entry-cost-options.md) |
| **Phase 1:** ledger completion. Opening balances, bank and wallet tenders, expenses, sales and supplier returns, stock counts, corrections by reversal and replacement, reports, and the web pages for them (migration 009) | **Built and merged on 2 December 2026** (PR 21, `158c5b8`); PR 22 and PR 23 (3 December) added the Phase 1 documents, a required reason for a zero supplier credit, and an expense form with no preselected category. Specification fixtures, the invariant test and the full gate pass. CI had not started when PR 21 merged; the runs came late and passed. The shared local `qwiklog` database is at migration 009 | [Phase 1 docs](docs/Phase%201%20Docs/), starting with the [handoff](docs/Phase%201%20Docs/Phase_1_Handoff.md) |
| **Ask designed and measured in a lab (3 December 2026). Not built.** A reading agent with fixed read tools, replies with figure labels that code fills | Design accepted in part (owner, 4 December 2026); the lab ran a pilot, not the full comparison | [ADR 006](docs/decisions/006-ask-agent.md), [Ask report](docs/research/ask-pipeline-report.md), [knowledge base plan](docs/implementation/phases/ask-knowledge-base-plan.md); the build plan is section 11 |

No person other than the lead has reviewed any of it.

### What works on `main` now

- Typed sale and purchase drafts with review and approval, moving-average stock and cost, cash, bank, wallet and credit, customer receipts and supplier payments, party statements and tenant isolation.
- Every operation in `refinement/bookkeeping.md` posts and reconciles, and a wrong entry can be corrected by reversal (with an optional replacement, approved once). The new kinds are entered through forms; a typed sentence still makes only sales and purchases.
- Opening stock, tender balances and old customer and supplier debts; paid expenses in nine fixed categories; sales returns (resalable or damaged, credit first, then refund) and supplier returns; stock counts.
- Reports: profit, each tender's book, stock value, trial balance, and all entries, paged. Every figure opens the entries behind it.
- Database checks for every kind and a guard against negative tenders and stock, so no writer can post wrong books.
- Nothing said in words is filled in as money: the card offers the value ("Use PKR 55") and the owner taps it. A quantity in words is filled only when two readings agree and the review does not differ.
- When more than one record could be meant, the card offers them. "dudh" finds Milk and "chai" offers both teas. The whole catalogue is in a list, with a link to add a missing product.
- Every step of every entry can be reconstructed from PostgreSQL.
- Ask answers four measures, in English only: stock, quantity sold, net sales and customer receivable. Net sales and quantity sold are net of returns.
- `qwen/qwen3.8-27b` (a Groq preview model) reads through a quota gateway with per-shop, per-person and research allowances. There is no offline mode.
- **951 backend tests, 12 web unit tests and 43 browser tests pass** (some of the browser tests run against the real backend). The specification's sugar, refund, correction and milk fixtures pass through HTTP, and a seeded invariant test (6 seeds, 60 operations each, all kinds) holds. The draft card's offers have been run against a mocked API in the browser; the real-backend run is task 3.4.

### Measured (15 live sentences, 2 December 2026; a smoke test, not an accuracy figure)

| | Single call (before the graph) | Entry graph |
| --- | ---: | ---: |
| Wrong value filled without a warning | 1 | 0 |
| Wrong record chosen | 0 | 0 |
| Left blank or not offered when it should be | 8 | 2 |
| Tokens per entry | 950 | 2,500 |
| Entries a day on one account | about 210 | about 80 |
| Model time per entry | 0.5 s | 1.5 s |

### Problems to solve next

| # | Problem | Example | Plan |
| --- | --- | --- | --- |
| 1 | **Qwen's strict JSON is failing on Groq, and entry uses it.** Details in G1 (section 10) | An entry that fails with an error when the owner taps "Read" | **Task G1, first** (section 10). Then confirm on entry's 30 development cases |
| 2 | **Groq refuses invalid replies with HTTP 400.** Today on `main` this becomes a **503** "Groq could not complete this request", as if the model were down | A one-off refusal looks like a model outage | G1 (section 10) types it and re-asks once |
| 3 | **`gpt-oss` models want to call tools.** Given a strict reply that looks like a tool call, `gpt-oss-20b` answered with a tool call 11 times in 20 (Groq refuses it) | A risk to 3A steps 4 and 5 (the review and the number reader on `gpt-oss`) if their schemas look like tool calls | Measure in 3.1; check the review's schema |
| 4 | **No cached tokens were reported** in any usage reply on this account | The cost study's step 5 counts on caching `gpt-oss` instructions | Unproven; measure in 3.1 step 5 before relying on it |
| 5 | **Cost.** About 2,500 tokens an entry: the number reader alone is 1,900, almost all of it its lists of number words, and every step runs in Qwen's daily allowance | A busy shop would run out by mid-afternoon | Task 3.1. The [cost study](docs/research/entry-cost-options.md) shows a way to about 200 entries a day without dropping a check (about 150 if `gpt-oss` caching is not real, 3.1) |
| 6 | **Long entries are refused.** More than 4 items is refused with "split it", because Qwen may write only 1,000 tokens a minute | A supplier delivery of 6 items | Task 3.2: about 8 items once the review moves; chunks above that |
| 7 | **An entry can fail on a record label.** The review sometimes writes a record's name ("Milk") instead of its label ("p1"), and the guard then fails the whole entry | Seen in a replay of smoke-08 on Qwen | Task 3.1 step 1: the schema lists the allowed labels |
| 8 | **No question in words.** When nothing matches ("chai" in a shop that sells "Lipton Yellow Label"), the owner gets a list, not a question | | Task 3.3 |
| 9 | **Spoken numbers still rely on the models** flagging that a number was said in words. Nothing in code backs that up, by design (section 3) | "1 doodh 5 sau ka" quoted as just "5", read as 5, and the review agreeing: PKR 5 would be filled | Track E measures how often; option 6 of the cost study (2.3) makes repeated phrases owner-confirmed |
| 10 | **Urdu-script fuzzy matching** works only on a UTF-8 database. The local cluster is C locale | | Packaging (Phase 6). Documented in `db/README.md`; the README does not say it yet; the local cluster is built with `--no-locale` |

**Found by checking the code on 4 December 2026**

- **3A has not started.** The review's schema does not yet limit its labels to those offered (3.1 step 1), and the graph scorer (`python -m evals.run --suite graph`) still runs only the 15 smoke sentences, not the 30 entry development cases (task G1.5).
- The Ask design's claim that `report_sale_lines` leaves out a damaged sales return's lines **looks wrong in the code**. A damaged return posts a restore line (+) and a write-off line (−) (`ledger/posting/returns.py`, lines 153 to 157), and the view excludes only the write-off line (migration 009, line 77: `l.stock_delta > 0`). So product sales and shop net sales may already agree. Task 4.1 settles it with a test.
- `intent._rank` does not exist in the product. It is `_rank` in `reporting/language.py`, called by `ask/questions.py`. (`research/intent.py` has its own frozen copy.) Tasks 2.3 and 4.10 use the right name.
- The reader role reads the journal and the lines, but not `ledger_journal.category` (migration 002). The Ask views need that column.
- "Write nullable fields as `anyOf`" is **already true** for every schema made by pydantic (the review, the entry read, the question plan), because pydantic writes a nullable field as `anyOf`. Only a hand-written schema could differ. The one hand-written schema, `_SCHEMA` in `capture/numbers.py`, has no nullable field (it uses an empty string for "none"), so nothing needs changing.

Also open: a price the model drops completely gets the marked list price; a wrong posting can be corrected since Phase 1 (an entry with later dependents is corrected newest first); word lists in code (`capture/words.py`, `capture/vocab.py`, `ask/questions.py`, `reporting/language.py`) remain until 3B.6 and 4.10 remove them; the research experiment cannot measure a model yet (R0); speech is untested live; a lost owner token cannot be reissued; the two proposal PDFs are out of date (they are kept as submitted deliverables).

### Supporting documents

| Document | Use |
| --- | --- |
| [ADR 004 part 1](docs/decisions/004-entry-graph.md) | The entry graph: design, measured results, costs and limits |
| [ADR 006](docs/decisions/006-ask-agent.md), [Ask report](docs/research/ask-pipeline-report.md) | The Ask design (accepted in part, 4 December 2026; the gate confirms model and periods) and its lab: options, evidence, what is unmeasured |
| [Knowledge base plan](docs/implementation/phases/ask-knowledge-base-plan.md) | Task 4.8: how the help passages are written, checked and kept true (a separate session) |
| [Entry cost options](docs/research/entry-cost-options.md) | Where the tokens go, the probe, and the ranked options (task 3.1) |
| `docs/Phase 0 Docs/` | Where Phase 0 left things. Start with the handoff |
| `docs/Phase 1 Docs/` | Phase 1: handoff, completion report, ADR 002, plan, log, decisions, issues, the Ask brainstorm handoff |
| `docs/research/` | The entry pipeline research report and notes, and the number-word experiment |
| `refinement/bookkeeping.md` | Posting rules and the sugar reconciliation fixture. Read before any ledger work |
| `refinement/language.md` | Entry flow, alias rules and language acceptance fixtures |
| `refinement/retrieval.md`, `refinement/evaluation.md`, `refinement/feedback.md` | Research method, benchmark protocol and the supervisor's feedback |
| `docs/proposals/Qwiklog_Refined_Proposal.md`, `docs/proposals/Dr.Akhtar_Analysis.md` | Product scope and supervisor concerns |
| [GenAI lessons for Enterlogue](genai-practice-notes/genai-lessons-for-qwiklog.md) | Course lessons applied to Enterlogue. **Partly stale**: written before the entry graph and the Ask design; check it against this plan |

Ignore milestone labels, points, percentages and deadlines in those documents. Do not read or update `docs/course/`, `docs/assessment/` or `refinement/delivery.md`.

#### Detailed phase plans

Written 5 December 2026 for this plan, each detailing one part of it and changing nothing in it. A plan is deleted when its phase closes.

| Plan | Covers |
| --- | --- |
| [Task G: gateway](docs/implementation/phases/task-g-gateway.md) | G1 to G4: a model per role, JSON-object mode, Ask's roles and `ask_steps` (migration 011) |
| [Phase 2: accounts](docs/implementation/phases/phase-2-accounts.md) | Accounts and sessions, catalogue maintenance, aliases, packs, drafts (migrations 012 to 023) |
| [Phase 3: entry](docs/implementation/phases/phase-3-entry.md) | 3A (cost, long entries, clarification) and 3B (every transaction kind) |
| [Phase 4: Ask](docs/implementation/phases/phase-4-ask.md) | The Ask agent, views (migration 010), tools, the gate, the panel and the removal of today's Ask |
| [Phase 5: voice](docs/implementation/phases/phase-5-voice.md) | Transcription, the review screen, the voice evaluation (migration 025) |
| [Phase 6: release](docs/implementation/phases/phase-6-release.md) | Telegram, packaging, backups, the release manifest and the security review (migrations 026 and 027) |
| [Research R0 to R3](docs/implementation/phases/research-r0-r3.md) | The research harness, the benchmark, the frozen run and the paper |
| [Track E: evaluation](docs/implementation/phases/track-e-evaluation.md) | The evaluation sets, scorers and live-run pacing; governs data formats and shared names |
| [Ask knowledge base plan](docs/implementation/phases/ask-knowledge-base-plan.md) | Task 4.8: how the help passages are written, checked and kept true |

## 2. The end state

**Product: complete, demonstrable, one step short of real users.** Everything in the refined proposal and the `refinement/` specifications works end to end:

- Shopkeepers register, sign in, create a shop and invite viewers. No demo seed is needed.
- The full ledger: opening balances, purchases and sales with several items, split tenders (cash, bank, wallet), credit, receipts and payments, sales and supplier returns, expenses, stock counts, pack conversions, and corrections by linked reversal.
- Entries and payments by typing or speaking in Roman Urdu, Urdu script, English or a mix, with clarification that keeps every other field.
- **Questions** by typing or speaking, mostly in Roman Urdu. The shop owner asks about stock, sales, purchases, expenses, customer and supplier balances, profit, tender balances and period comparisons, and gets the figure with its dates and a link to its records, a clarification, or a refusal. The reply is in the language and script of the question. Questions about how the app works are answered from a knowledge base. **Ask only reads: it never writes to the books.**
- Reports in the dashboard that use the same functions as Ask, so the two cannot disagree.
- A Telegram channel using the same drafts and approval.
- Groq models interpret words, and nothing substitutes for them. If the models cannot be used, entry and questions fail with a clear error.
- Packaged to run on one host with Docker Compose, with backups and a rehearsed restore.

**Where we stop.** No paid hosting, scaling or production identity provider. Before real users, the owner plans to move to paid model APIs behind a privacy gateway. That is outside this plan. Spoken replies are out of scope until a later phase.

**Research: a paper** on a question confirmed by the early check in Phase R0, with a frozen benchmark, a reproducible run and an honest analysis.

## 3. Constraints and rules

**Hard constraints**

- **Zero spend.** No paid APIs, hosting, storage or logging services. Groq free tier and the GitHub free plan only.
- **All model inference goes through the Groq free tier**, rate-limited per model by the gateway. Each model has its own daily allowance, so a role may run on whichever free model measures best for it (Task G, 3.1). The second account's models on 3 December 2026: `qwen3.8-27b`, `gpt-oss-20b`, `gpt-oss-120b`, `gpt-oss-safeguard-20b`, `allam-2-7b`, `whisper-large-v3` and `-turbo`, prompt-guard and orpheus. `llama-3.3-70b-versatile` is not available to it (HTTP 404).
- **Least privilege.** The model sees only what the authenticated shop and role allow. Posting, catalogue changes and alias learning need an explicit user action.
- **Auditable.** It must be possible to reconstruct what happened, which evidence was used and where something failed.
- **No trained prompt-injection classifier** in this plan. Input and tool-boundary controls stay.
- **Sending shop sentences, names and Ask's ledger figures to Groq, and Ask's answers to Telegram, is accepted for development** (owner, 3 and 4 December 2026). It is not accepted for production.

**Engineering rules**

- **The principle stays, word for word:** "The model interprets words, Python validates, PostgreSQL computes every amount, and a human approves every posting. Ask never writes to the books."
- **"No code interprets the user's language."** (owner, 1 December 2026). Reading the words, matching them to records and understanding numbers, spellings, periods and wording belong to model steps only. Code may:
  - check the shape of a model reply;
  - check that a quoted phrase appears in the words;
  - check that a chosen ID or label was among those offered;
  - compare two model readings;
  - run fixed database lookups on search words the model wrote;
  - turn a typed period into dates;
  - compute amounts;
  - choose which number-word list to send by the characters' script (Roman or Urdu letters; owner, 2 December 2026), as the digit check reads characters, never words.

  Number-word tables, spelling keys, word lists and code-based name matching are out. **Example:** the model may read "pachpan" and offer 55 for the owner to tap. Code may not turn "pachpan" into 55. Code may check that the quote "pachpan" appears in the sentence.

  **The code word lists that break this rule are** `capture/words.py` and `capture/vocab.py` (entry; removed in 3B.6), and the regexes and word lists of `ask/questions.py` and `reporting/language.py` (questions; removed in Phase 4 task 4.10, not 3B). They stay until the new pipeline matches or beats them on the evaluation sets. A list of number words **inside a model's instructions** is allowed (the number reader has one): the model reads, code does not.
- **Ask never writes to the books.** It reads through the `ask` views as `qwiklog_ask_reader`, in a read-only transaction, for one shop. No tool writes. No figure is written by a model: replies use labels that code fills in. The Ask agent is allowed to call read-only tools (ADR 006, which reverses the 1 December rule "the model does not call tools" for Ask; tool calling is permitted for entry later, by the owner's decision, and entry does not change now).
- **Ask is for the shop owner.** It needs the `model.use` capability, which only owners have. Whether a viewer may ask is decided with Phase 2's accounts (2.1); until then viewers cannot ask.
- **No fallbacks unless they make sense.** The product is built around LLMs and is not expected to work without them. Every fallback that is added, kept or found is reported to the owner and listed in the register below, with its trigger, what happens and why.
- **No offline interpretation mode.** Deterministic Python stays for validation and every calculation.
- **Tests and CI never call Groq.** They use recorded or stubbed model replies. Each developer uses their own free-plan key, kept in `.env`, which is never read, printed or committed.
- **Never edit an applied migration.** Add a higher-numbered file: 006 is the audit store, 007 and 008 belong to the entry graph, and Phase 1's ledger schema is 009. **The numbers from 010 on are fixed in the table under the rules below, and they apply in number order, not merge order.** **Apply a new migration to the shared database only after it merges. Renumber only a file that was never applied anywhere.** A new event kind needs its own balance validator, a review of the reporting views and reader grants, and (if it moves money out) the posting-lock and tender-availability triggers.
- **Money is integer paisa, quantities are decimal strings,** the business calendar is Asia/Karachi (weeks start on Monday) and IDs are UUIDs.
- **Prompts, schemas and model settings are versioned.** Any change to them is re-evaluated against the evaluation sets before it is merged (Track E). **The knowledge base's version and the embedding model are part of the release manifest** and are re-evaluated on change.
- **Product code must not change research results.** After Phase 0 the experiment code is frozen separately. Re-run the pilot whenever shared code changes.
- **Frontend:** read the relevant guide under `apps/web/node_modules/next/dist/docs/` before writing Next.js code (`apps/web/AGENTS.md`).
- **Repository:** no loose files in the root apart from this plan, the README and standard configuration. Decisions go in `docs/decisions/`. Phase 0's documents, including ADR 001, are together in `docs/Phase 0 Docs/` (owner's request, 1 December 2026), and Phase 1's, including ADR 002, in `docs/Phase 1 Docs/` (3 December 2026).
- **Stale documents** (owner, 3 and 4 December 2026): stale **plans are deleted** once this plan has absorbed what is still true in them (git keeps them). **Records of what was built and measured are kept and marked** (a first line that says when it was written, that it is stale or partly stale, and where the current information is). On 4 December 2026 the stale plans were deleted and every link to them was fixed (section 18). A document that survives must not link to one that does not.
- **Git:** commit and push only when the owner asks. Commits are authored by `i230657@isb.nu.edu.pk`, the account signed in to the GitHub CLI, **with a single author: never add a `Co-authored-by` trailer or any other co-author credit**, even if a tool suggests one (`CLAUDE.md`). Check every outgoing commit before pushing (`scripts/check_commits.sh origin/main`). Never commit `.env`, keys, `.local/`, `course-lectures/` or `PHASE_PROMPTS/`.

**Migration numbering** (council, 5 December 2026; every phase plan uses these numbers)

| No. | Name | Built in |
| --- | --- | --- |
| 010 | `ask_views` | Phase 4 step 5 |
| 011 | `ask_steps` | Task G, G4b |
| 012 | `accounts_and_sessions` | Phase 2 M1 |
| 013 | `shops_and_members` | Phase 2 M2 |
| 014 | `reader_grants` | Phase 2 M3 |
| 015 | `catalogue_maintenance` | Phase 2 M4 |
| 016 | `expense_categories` | Phase 2 M5 |
| 017 | `ask_views_catalogue` | Phase 2 M6 |
| 018 | `aliases` | Phase 2 M7 |
| 019 | `number_phrases` | Phase 2 M8 |
| 020 | `ask_view_aliases` | Phase 2 M9 |
| 021 | `packs` | Phase 2 M10 |
| 022 | `ask_views_packs` | Phase 2 M11 |
| 023 | `draft_discard` | Phase 2 M12 |
| 024 | `interpretations_clarify` | Phase 3 A11 |
| 025 | `voice_transcriptions` | Phase 5 step 5.4 |
| 026 | `telegram_links` | Phase 6 step 6.9 |
| 027 | `audit_channel` | Phase 6 step 6.10 |
| 028 | `entry_documents_grants` | Phase 3 B6, only if needed |

Rules:

- `manage.migrate` (`manage.py:97`) needs the applied versions to be a contiguous prefix, so migrations merge and apply in number order. 010 merges before 011; 017, 020 and 022 wait for 010.
- Whichever of 011 and 024 merges second lists every node name of `interpretation_steps` (the second `node` check replaces the first, so it must hold both sets).
- Renumber only a file that was never applied anywhere.
- Each migration step adds its newest table to the `readiness._database` probe.
- `provision` (and a restore) creates the `NOLOGIN` roles `qwiklog_ask_owner` and `qwiklog_ask_reader` and the role membership that 010 needs.
- A plan that says "next free number" or "011 or 012" is out of date: use the number above.

### Fallback register

Every fallback or silent default that changes what the product does. Update it whenever one is added, changed or removed. Ordinary settings with defaults (quota ceilings, file paths, ports, local API address, a model setting's default) are not listed.

The entry graph (1 to 2 December 2026) adds no substitute path: a step that fails (a model call, an invalid reply, a record that was not offered, an item the review left out) fails the entry with a clear error, and there is no fallback to the earlier single call.

Removed in Phase 0: the offline rule parser and question interpreter and their unset-mode default; the error messages suggesting manual entry; `QWIKLOG_QUERY_MODE=model` silently meaning `groq`; an offline-only rule answering the balance question without a model; the unmarked catalogue price of the offline parser; the guessable seed token; the `gpt-oss-20b` model default; and model calls running without naming a shop.

| Fallback | Where | Decision |
| --- | --- | --- |
| A sale or purchase with no `payments` list: everything paid is cash (Aslam's old sugar sale, saved before the upgrade, shows as cash) | `ledger/review.py` | Keep: the entry graph reports cash only, and drafts saved before the upgrade have no list. Added in Phase 1. Revisit in 3B (bank and wallet by sentence) |
| A receipt or supplier payment with no tender is cash | `api_models.py`, `ledger/posting/settlement.py` | Keep: drafts saved before the upgrade, and API callers that do not choose. Added in Phase 1 |
| Opening cash recorded before migration 009 becomes an `opening` event under the all-zero actor ID, with payload hash `migration-009` | Migration 009 | Keep: nobody approved it, so it is not recorded under a person. Added in Phase 1 (D5) |
| A migrated opening event takes today's date when the shop has no events | Migration 009 | Keep: the date only orders it before later entries. Added in Phase 1 |
| A saved draft with no `draft_type` is a sale or purchase; `insert_draft` leaves out `replaces_event_id` when there is none | `ledger/drafts.py` | Keep: drafts saved before the upgrade, and the pre-009 schema in the upgrade tests. Added in Phase 1 |
| A draft of a new kind with no note gets a fixed text label ("Stock count") | `ledger/entries.py` | Keep: the label is only the draft's title. Added in Phase 1 |
| A new receipt or payment card starts with **Cash** selected | `apps/web/components/PaymentReview.tsx` | Keep unless the owner says otherwise: the choice is on the card. Added in Phase 1, found 3 Dec 2026 |
| An error with no message shows "Something went wrong. Please try again." or "The request failed." | `apps/web/lib/errorMessage.ts`, `useApproval.ts`, `components/PaymentReview.tsx`, `Capture.tsx`, `OtherEntries.tsx`, `lib/api.ts` | Keep: wording only. The first predates Phase 1; found 3 Dec 2026 |
| A 16 kHz mono WAV works without FFmpeg, and the error suggests uploading one | `ai/audio_gateway.py` | Remove (Phase 5 step 5.1): FFmpeg is required |
| A wrong transcript can be re-recorded, edited or typed instead | Voice review (Phase 5) | Keep: typing is a normal input and still uses the model |
| A sale with no stated price takes the catalogue price, marked as such ("sugar 2 kilo" with no price takes the catalogue price, marked on the card). Not applied when the words hold an unexplained figure, when a price was said in words, when the review heard a price the draft lacks, or when the product is only offered | `capture/guard.py`, draft card | Keep: shown before approval. Known gap: if the reading and the review both drop a price completely (no price and no stray unit), the catalogue price still fills |
| Cash words with no amount ("cash", "paisay de diye", "paid in full"): the invoice total is filled in as cash, marked as such. Not applied when any amount is spoken, disputed by the review or heard only by the review | `capture/guard.py`, `capture/words.py`, draft card | Keep: shown before approval. Added in 0.9, tightened by the entry graph. Goes with the word lists in 3B |
| An amount of money with any part said in words ("pachpan", "5 sau") is not filled in. The number reader suggests it and the owner taps to use it; the review's value is offered beside it only when it differs. If the reader gives no amount, the card asks the owner to type it. If the reader call fails, the whole entry fails with an error | `capture/numbers.py`, `capture/guard.py`, draft card | Keep: nothing said in words reaches the books as money unconfirmed. Added 1 Dec 2026, widened by the entry graph |
| A quantity said in words **is filled in** when the number reader and the entry reading give the same value and the review gives no different one. Otherwise it is blank and the readings are offered | `capture/guard.py`, draft card | Keep: two readings agree and the owner approves the card. Two calls to the same model can make the same mistake, and spelled quantities are not yet measured. Added 1 Dec 2026 (entry graph) |
| The review gives no value (null, or one that cannot be a number) for a field: it counts as no objection and the reading's value stands. A review that differs from a digit amount also leaves the reading's value, with a warning naming both. Example: the review is silent on a field, so the first reading stands; if it disagrees with a digit amount the card warns with both, e.g. "read 500, review says 5" | `capture/guard.py` | Keep: the review only questions the reading, it never fills. Added 1 Dec 2026 (entry graph) |
| The record the review points at **is chosen** even when the said words are not exactly its name or alias ("dudh" for Milk); a warning names both. With two or more exact records, or "ask", nothing is chosen | `capture/guard.py`, draft card | Keep: shown before approval. Added 1 Dec 2026 (entry graph) |
| A number is treated as spelled when the entry reading marks it "words" **or** its quote has no digits, whatever the reading marked (a number counts as said in words if the model says so or its quote has no digits: the quote "pachpan" counts even if marked as digits; "500" does not) | `capture/guard.py` | Keep: the safer of the two. Added 1 Dec 2026 (entry graph) |
| A cash phrase in which the number reader finds no amount ("paisay de diye") is ignored, and the cash-words rule above then applies, unless the review heard an amount | `capture/guard.py` | Keep: no amount was said. Added 1 Dec 2026, replacing a word-list check |
| A word the entry reading gave as the unit, which is not a known unit and came with no price and a quantity of 1, is taken as the price suggestion if the number reader reads an amount from it ("1 chini painsath": the model returned "painsath" as the unit; if the number reader reads 65 from it, 65 is offered as a price for a tap, never filled) | `capture/guard.py` | Kept (G10, 2 Dec 2026): seen live ("painsath" returned as the unit). The 15-sentence smoke test has no such sentence, so it did not show whether the rule is still needed. Added 1 Dec 2026 |
| A question whose period the model left out takes it from the words (aaj, abhi, now, kal) | `ask/questions.py` | **Remove in 4.10** (today's Ask is replaced; typed periods and dates on every figure take over). Added in 0.9 |
| A currency word the model gives as the unit of a money question ("rupay") is ignored | `ask/questions.py` | **Remove in 4.10.** Added in 0.9, registered 1 Dec 2026 |
| A stock or balance question with no date is answered as of now | `ask/questions.py` | Remove in 4.10 |
| A unit equal to the product's own name ("3 jam") is read as no unit | `capture/guard.py` | Keep: the quantity is shown in the product's unit. Added in 0.9 |
| No unit said: quantity and price are read in the product's base unit | `capture/guard.py` | Keep: the unit is shown on the card |
| With a quantity of exactly 1, a stated amount is accepted as the unit price without "each" or "fi" | `capture/guard.py` | Keep: for one unit the total and the price are the same |
| A quote the model shortened with "..." counts as the words if its parts appear in order | `capture/guard.py` | Keep: the field is shown for review. Added in 0.9 |
| An amount said in words may be offered on the check step's say-so: if it says an amount was spoken, or that it is per unit when the quote does not say, the value is offered for a tap | `capture/guard.py` | Keep: nothing is filled. Added 1 Dec 2026 after the first live run |
| An entry of more than 4 items is refused with "split it" on the default model, after the read call has spent its tokens | `capture/graph.py` | Replace in task 3.2 with a measured limit (target 8 items) and chunking above it. A limit, not a substitute path. Added 1 Dec 2026 |
| No stated discount means zero. Not when the review heard a discount, or the words mention one: then it is blank | `capture/guard.py`, `ledger/review.py` | Keep: shown before approval |
| An unreadable `Retry-After` from Groq means waiting 60 seconds | `ai/gateway.py` | Keep |
| If browser storage is blocked, the remembered party on Statements is not kept after a reload | `components/Statements.tsx` | Keep: the selection works for this visit |
| If browser storage is blocked, an unresolved approval cannot be recovered after a reload. The card says to keep the tab open | `apps/web/components/Capture.tsx`, `PaymentReview.tsx`, `lib/useApproval.ts` | Keep: the person is told. Added for entries in 0.3 |
| The study shrinks to 24 question families if review time or quota runs short | Research protocol (R1, R2) | **Now the plan, not a fallback (owner, 6 Dec 2026):** the submission study uses 24 families, in two forms. Declared before the set was written |
| **JSON-object mode for Qwen, in every role, entry included.** Trigger: the model setting is Qwen. What happens: one re-ask, then a clear error; details in G1 (section 10). It covers `chat()` with `response_format`, not tool calls. Why: Groq refused many of Qwen's strict replies (G1, section 10) | `ai/gateway.py` | **Built in G1, merged 5 December 2026.** Remove when strict mode is reliable again |
| **Invalid step re-asked (Ask).** Trigger: Groq refuses the agent's step (`json_validate_failed`, `tool_use_failed`, `output_parse_failed`), or the step names an unknown tool, ref or label, or a name like `functions.finish`. What happens: the error goes back to the model as that step's result and counts toward the 6-call limit. Why: a retry inside the same loop, not a substitute path | `ask/graph.py` (4.6) | Add in 4.6. Measured invalid-step rates are in the Ask report |
| **SQL search when no tool fits (Ask).** Trigger: the agent calls `query`. What happens: guarded read-only SQL over `ask.*`; its figures are shown only as unchecked figures (u labels), with a marker. Why: owner, 4 Dec 2026: help the agent without being authoritative. Switch: `QWIKLOG_ASK_SQL`, default on (added by this plan) | `ask/tools.py` (4.4) | Add in 4.4. Replaces the 3 Dec "off by default" design |
| **Reply re-asked once (Ask).** Trigger: the reply breaks the guard (a digit outside a label, an unknown label, a missing label). What happens: one re-ask with the problems listed; a second failure is a clear error, and the figure cards (made by code from tool results) are still shown. Why: a computed figure must not be hidden by a sentence that failed a character check | `ask/graph.py` (4.7) | Add in 4.7 |
| **Ask uses the single exact `find_records` match and lists similar names as alternatives.** Trigger: one exact match. What happens: that record is used, and similar names are shown as alternatives on the figure card. Why: a needless question in the pilot (Q01) | `ask/tools.py`, agent prompt (4.3) | Add in 4.3a |
| **Ask step waits.** Trigger: the gateway answers 429 with `Retry-After` of 60 seconds or less during a question. What happens: the loop waits and repeats the step, up to 120 seconds in all, and the wait is not counted as a call. Why: a question is about 10,000 tokens and a minute allows 8,000 on `gpt-oss-20b` | `ask/graph.py` (Phase 4 step 12) | Add in step 12 |
| **Ask SQL limit.** Trigger: a `query` with no `LIMIT`, or one above 51. What happens: the guard rewrites it to `LIMIT 51` and at most 20 rows are shown to the agent. Why: it bounds a search | `ask/sqlguard.py` (Phase 4 step 11) | Add in step 11 |
| **Follow-up re-run.** Trigger: a follow-up names a carried figure. What happens: code re-runs that figure's tool with today's date and shows the fresh value and its as-of time; the thread token carries no values. Why: a figure from earlier may be stale | `ask/service.py` (Phase 4 step 13) | Add in step 13 |
| **Legacy bearer actors.** Trigger: a request with a token made before Phase 2 (by `create-shop` or `seed-demo`). What happens: it works as an owner of its shop, with no session. Why: API clients, the test suite and the operator's shops; sign-in for such a shop needs `adopt-shop` | `platform/db.py` (Phase 2 step 1) | Add, keep. Ask follows it (Phase 4 step 13) |
| **A posted line with no entered quantity** (every line before Phase 2 step 20, and every line not entered in a pack) shows the base quantity and unit | receipts, Ask views (Phase 2 steps 20 to 22) | Add, keep: old lines cannot be rebuilt, and most lines are in the base unit |
| **Remembered number phrase.** Trigger: the model's quote equals an active phrase of that field. What happens: the number reader is skipped and the stored value is offered for a tap, never filled. Why: saves tokens on words the owner already settled | `capture/guard.py` (Phase 2 step 28) | Add, keep |
| **Alias, pack and unit exact match.** Trigger: the model's quoted word equals, after `qwiklog/text.py` normalising, a name the owner confirmed (an alias, a pack label or name, a unit). What happens: a fixed lookup offers or fills the record as the guard already allows. Why: matching a confirmed name is arithmetic on text, not reading language | `capture/` (Phase 2 steps 26 and 27) | Add, keep |
| **Word-list exceptions, registered and time-limited.** `qwiklog/units.py` (the unit table): removed in Phase 2 step 27, exit grep `base_unit`. The `aur`/`and` count in `gateway.output_cap`: removed in Phase 3 A8, exit grep: no `aur` in `gateway.py`. The duplicate warning by `pg_trgm` (Phase 2 step 11): a fixed lookup that only warns and never chooses, tested | `units.py`, `ai/gateway.py`, `ledger/` | Add, with the named removal step |
| **Ask choices (Phase 3 A10).** When the lookup finds nothing for a mention, the card offers the shop's first 8 records of that kind and "a new item"; nothing is chosen or filled | `capture/graph.py` | Add: the owner asked for a question instead of a blank |
| **Proposal (Phase 3 B3).** When an entry of a new kind cannot make a complete strict body, the response is an unsaved proposal that prefills the existing form; nothing is saved or filled | `main.create_draft` | Add: a spoken amount cannot be filled, and a settlement cannot be saved without one |
| **Per-item discount as shared (Phase 3 B8).** A discount said per item on one line of several is applied as an invoice discount, shared across the lines by the ledger, and the card says so | `capture/guard.py`, `ledger/` | Add if the owner agrees: the ledger's existing allocation, not new accounting |
| **No catalogue price after a clarification (Phase 3 A11).** The sale-with-no-price row is not applied once the owner answered a clarify question: the card shows the price empty (offers or proposals only) | `capture/guard.py` | Add: no price is filled after a clarification |
| **Telegram at-most-once.** Trigger: the bot dies after taking an update and before finishing it. What happens: that update is lost and nothing is posted from it; the user resends. Why: a repeat would risk a second action | `channels/telegram/store.py` (Phase 6 step 6.8) | Add in 6.8 |
| **Backup without the manifest copy until 6.5 (temporary).** Trigger: `backup.sh` runs before `ops/manifest.py` exists. What happens: the manifest item is skipped and the script prints a note | `ops/backup.sh` (Phase 6 step 6.4) | Add; removed when 6.5 merges |
| **Research value-arm code retrieval (frozen research only).** Trigger: a study run of the value, graph or oracle arm. What happens: code, not a model, ranks entity candidates from the question's tokens. Why: it is the experiment's treatment, a named exception to the no-code-language rule, kept in the frozen research package and never imported by the product (`tests/research/test_frozen.py`) | `qwiklog/research/intent.py` | Add, keep: product-isolated |
| **Word-list exceptions stay past submission (6 Dec 2026).** `capture/words.py` and `capture/vocab.py` are kept rule-1 exceptions, because 3B and Phase 2, which would replace them, are cut until after submission. `qwiklog/units.py` does not exist on `main`. `ask/questions.py` and `reporting/language.py` go in Phase 4 step 22 if it is done. The paper's limitations name them. No new fallback is added by the submission plan | `capture/`, `ask/`, `reporting/` | Keep until after submission, then as the rows above say |
| **Switching Groq accounts during a live run (owner, 6 Dec 2026).** Trigger: a live evaluation or study run hits a quota limit (a Groq 429 for the day, or the local research counter). What happens: the run resumes on another Groq account key in `.env`, whatever it is named, with its own gateway store, and the same model and settings. Saved cases are skipped, and the run stops only when every account is exhausted. Why: the team holds several free accounts. The product's gateway does not switch keys, and no run switches models | `CLAUDE.md`; [NEW_PROPOSED_CUT_DOWN_PLAN.md](NEW_PROPOSED_CUT_DOWN_PLAN.md) section 8 | Rule in force. Operational only, not a code path |

## 4. Team and workstreams

Three people. The phases are ordered so that three streams can work at once with few collisions.

| Stream | Main ownership | Phases |
| --- | --- | --- |
| **A. Ledger and platform** | Migrations, posting, reports, accounts, catalogue | 4.1 (migration 010), then 4.3 to 4.5, then 2, then 6 (packaging) |
| **B. Language and AI** | Gateway, entry graph, vocabulary, Ask agent, voice, Telegram | G, then 4.6, 4.7, 4.9, 4.10, then 3A, 3B, 5, 6 (Telegram) |
| **C. Web, evaluation and research** | Dashboard, evaluation data, research harness and paper | Track E, 4.0, 4.0b, 4.13, then R0 to R3; also 4.8 (the knowledge base session reports here) and 4.11; web work for every phase |

Every Phase 4 task has an owner: 4.2 is G (stream B); 4.8 is written by a separate session from its own plan.

**Order of work (owner, 4 December 2026):** **G (the gateway, shared)** is first (G1 is merged; its entry check, G1.5 and G2 to G4 remain). Phase 4 (Ask) starts at once on what needs no G: 4.0, 4.1 and 4.3 to 4.5. **G feeds only 4.6 and 4.7.** Track E's Ask set is written in parallel. 3A, Phase 2 and R0 run on the other streams.

**Next work (first four weeks; cross-stream order settled 5 December 2026)**

| Stream | Weeks 1 to 4 | Why now |
| --- | --- | --- |
| A | W1: Phase 4 step 5 (migration 010), then steps 4 and 6. W2: Phase 2 step 1 (the credential type), then Phase 4 step 7. W3 and W4: Phase 4 steps 8 to 11. Phase 2 steps 2 to 7 from W5. Phase 2 steps 26 to 28 move here from Stream B | Ask's tools cannot run without the views; Phase 4 step 7 needs Phase 2 step 1 (Ask takes the `Credential` type) |
| B | W1: G1 live check and merge, G1.5, ADR 006 part 1 (tools and labels; no dependency). W2: G2 (with the `MODELS` line for `gpt-oss-safeguard-20b`). W3: G3, G4a, G4b (migration 011). W4: Phase 4 step 12 (the agent loop). 3A and Phase 5 follow | G1 fixes a failure the product has today. ADR 006 part 2 (role defaults) waits for G4a |
| C | W1: commit the lab, E1, start E3. W2: E7, E8, R0.0 (live, about 30,000 tokens). W3: E4 and the first 30 blind Ask questions. W4: E5, Phase 4 step 15 (scorer), R0.1 to R0.4 | The Ask gate decides on this data. The gate waits for Phase 4 steps 14 and 15: week 5 or later |
| the first free person | **3A** (tasks 3.1 to 3.4), after G1 and G2 are merged | 3A needs a model per role (G2). 3A is code and prompts only, so it does not collide with Phase 4 |

*(Who takes 3A is a proposal: the three streams are already full. Agree it with the owner.)*

The research study needs three distinct roles, which map onto the three people: **author** (writes question families and gold data), **independent reviewer** (checks meaning and gold results without seeing the author's interpretation) and **adjudicator** (settles disputes). Rotate the roles across question families so nobody reviews their own work. The same applies to the knowledge base: whoever writes its `asks` must not write the help evaluation questions.

Voice testing needs three consenting speakers. One speaker's recordings are reserved as the held-out test speaker before any tuning (Phase 5).

## 5. How each phase is run

1. **Open.** Read sections 1 to 6 and the phase section. Check the phase's entry conditions.
2. **Plan.** Agree a task list for the phase with the owner. Record any design decision as an ADR in `docs/decisions/NNN-title.md`: context, options, decision, consequences.
3. **Build** in small, reviewable steps. Each step comes with tests. Database changes are new migrations, and their constraints get their own tests.
4. **Evaluate.** Run the backend tests, web tests, build, offline pilot and, for language or AI changes, the relevant evaluation set (Track E). Record scores, tokens and entries (or questions) a day in the phase log.
5. **Review.** Run a code review of the phase diff and fix real findings. Try the main workflows in the browser against the real backend.
6. **Close.** Tick the exit checks, update the README and the phase log, and commit when the owner asks.

**Live model use.** Tests and CI never call Groq. Live runs are small and stated in advance: the smallest set that answers the question, run on the second account's research allowance, saved, and re-scored from the saved replies (owner, 1 December 2026: no exhaustive live testing). The runs the owner has approved so far are G1's live check (4 December) and the Ask gate's runs (section 18, paced over days).

**Definition of done for every phase**

- All exit checks are met and verified by running them, not assumed.
- Tests, build and pilot pass in CI.
- No regression on the frozen evaluation sets, or a regression explained and accepted by the owner.
- Every new model call goes through the gateway, has a versioned prompt and schema, is covered by the audit store, and has its tokens per entry (or question) recorded.
- Nothing a model returns writes to the books or supplies a figure: figures come from PostgreSQL through code.
- The README and phase log describe the change and how to use it.

## 6. Phase map

| Phase | Name | Depends on | Size | State |
| --- | --- | --- | --- | --- |
| **0** | Foundations and safety net | none | L | **Done** |
| **3, core** | The entry graph | 0 | M | **Done and merged** (PRs 17, 18) |
| **1** | Ledger completion | 0, entry graph | L | **Done and merged** (PR 21; PRs 22, 23 after) |
| **G** | Gateway for every role (incl. G1.5, the entry scorer) | main | S to M | **Done** (G1, G1.5, G2, G3, G4a, G4b with migration 011) |
| **4** | Ask (reading agent) and reports | **1 (met); G (met)** | L | Steps 1 to 15 and 17 to 19 merged. Steps 20 (reduced), 21 and 22 for submission; step 16 cut |
| **3A** | Entry graph: cost, long entries, questions in words | entry graph (met), **G1 and G2**, Track E dev set | M | A1 to A3 built (PRs 56, 58, 59, to merge); **A4 to A15 cut until after submission** |
| **R0** | Research harness repair and headroom check | 0 | M | **Replaced by the submission study** (one run, no gate) |
| **2** | Accounts, catalogue and vocabulary | 0, 1 (met) | L | Steps 1 to 6 merged (migrations 012 and 013). The rest cut until after submission |
| **3B** | Language entry for every transaction kind | 1, 3A | L | **Cut until after submission** |
| **5** | Voice | 3B (entries); 4 (questions by voice, its last task) | M | **Cut until after submission** |
| **6** | Telegram, packaging and release | 3B, 4, **2 (task 2.1, for linking)** (5 for voice notes) | L | 6.1 to 6.3 built (PR 57, to merge); **6.4 to 6.14 cut until after submission** |
| **R1 to R3** | Benchmark, frozen study, paper | R0 decision, 4 | L | **Replaced by the submission study and the paper** |
| **Track E** | Evaluation data | runs throughout | ongoing | Reduced to what the study and the Ask run use (6 Dec 2026) |

Sizes are relative: S is a few sessions, M about a week of focused work, and L several weeks.

```
Phase 0 ── entry graph ── Phase 1                 (all done)
   │
   ├── G (gateway; G1 merged)  ──┬── 4.6 graph ─ 4.7 reply (Phase 4)
   │                            └── 3A (cost, long, questions) ── 3B (every kind) ── Phase 5 (voice)
   ├── Phase 4 (Ask): 4.0, 4.1 (migration 010 first), 4.3 to 4.5 need no G;
   │     they feed 4.6 ── 4.7 ── 4.9 gate ── 4.10 ──── R1 ── R2 ── R3 (paper)
   │     knowledge base 4.8 (separate session) joins at 4.6
   ├── Phase 2 (accounts, catalogue, vocabulary)     2.3 improves find_records; not required by 4
   ├── R0 (research check) ─────────────────────────────────────────── feeds R1
   └── Track E (data, every phase; its Ask set runs beside G and Phase 4)

   Phase 6 (Telegram, release) needs 3B, Phase 4 and Phase 2 (2.1, linking); 5 for voice notes
```

Migrations are applied strictly in number order: 006 is the audit store, 007 and 008 belong to the entry graph, and Phase 1's ledger schema is 009. **010 is task 4.1, 011 is G4b, and Phase 2 takes 012 to 023 (the table in section 3).**

Task G is in section 10 (first subsection).

---

## 7. Phase 0: Foundations and safety net (done)

**Done on 1 December 2026,** with every exit check run. The task list, decisions and evidence are in [`docs/Phase 0 Docs/`](docs/Phase%200%20Docs/): the [log](docs/Phase%200%20Docs/phase-0.md), the [decisions](docs/Phase%200%20Docs/phase-0-decisions.md), [ADR 001](docs/Phase%200%20Docs/001-groq-free-tier-measurements.md) (Groq limits and the model choice), the [completion report](docs/Phase%200%20Docs/Phase_0_Completion_Report.md) and the [handoff](docs/Phase%200%20Docs/Phase_0_Handoff.md).

What it built, in brief: CI (tests, build, pilot, lint, dependency scan); partial entries kept field by field; recovery of a lost approval; the audit store (migration 006); product Ask separated from the frozen research arms; per-shop, per-person and research allowances and a readiness check; Groq measured and Qwen chosen (provisionally); `create-shop` without demo data; the live Groq path fixed (udhaar, cash, shopkeeper's point of view, periods); offline mode removed. The fix pass F1 to F3 followed on the same day.

Left from Phase 0 for people: a second reviewer and splits for Track E, and a human review of the decisions taken.

---

## 8. Phase 1: Ledger completion (done)

**Built and merged on 2 December 2026** (PR 21; PRs 22 and 23 on 3 December). Every acceptance item passed: the sugar fixture (with its refund and correction branches), the milk return fixture, and a seeded invariant test (zero trial balance, no negative stock or tender, journal inventory equal to stock value, party totals equal to open documents). The record is in [`docs/Phase 1 Docs/`](docs/Phase%201%20Docs/): the [handoff](docs/Phase%201%20Docs/Phase_1_Handoff.md), the [completion report](docs/Phase%201%20Docs/Phase_1_Completion_Report.md), [ADR 002](docs/Phase%201%20Docs/002-ledger.md) (the accounting), the [plan](docs/Phase%201%20Docs/phase-1-ledger.md), the [log](docs/Phase%201%20Docs/phase-1.md), the [decisions](docs/Phase%201%20Docs/phase-1-decisions.md), the [issues](docs/Phase%201%20Docs/Phase_1_Issues.md) and the [verifier's findings](docs/Phase%201%20Docs/phase-1-p8-findings.md).

**What later phases inherit** (completion report, sections 3, 8 and 17)

| Area | Rule or fact |
| --- | --- |
| Migrations | `009_ledger_completion.sql` is merged. **Never edit it.** 010 is Ask's views (task 4.1), 011 is G4b's, Phase 2 starts at 012 |
| Books | The journal (`ledger_journal`) is the only source of balances. There is no stored balance anywhere. Posted entries are never edited or deleted; a wrong entry is reversed |
| Posting | One handler per kind with `prepare(conn, shop_id, body) -> (issues, Posting or None)`. Preview and confirm call the same one. `confirm()` does no accounting |
| A new kind | Needs a handler, a database validator trigger, a place in the tender and stock guards if it can lower either, the allocation rules if it allocates, `report_sale_lines` if it changes sales, and a reversal test |
| Refusals | A wrong shape is a refusal (422). A business problem is an `issues` entry on the card, which blocks approval. 409 means already posted, a newer version, or figures that changed |
| Sequence numbers | `posting_seq` has gaps (previews roll back). Nothing may assume consecutive numbers |
| Surplus values | The owner types or taps the value of surplus stock. Never fill it (D9) |
| Reports | Every profit figure and tender balance comes from SQL over the journal, with a filter that lists its events. Profit = net sales − cost of goods sold − expenses − shrinkage − damage − purchase-return variance + count gains, and the report notes that profit depends on the costs and expenses entered |
| Reports and roles | The report endpoints run as the writer role in a read-only transaction, because the reader has no grant on the journal's `category`. Ask's `ask` views (4.1) fix this for questions |
| Kinds and bodies | `opening`, `expense`, `sales_return`, `purchase_return` and `stock_count`, each with a strict request body on `POST /api/entries`. A reversal is not an entry body: it is `POST /api/events/{id}/correction`. Sale and purchase drafts carry `payments: [{tender, amount_paisa}]` |
| Expense categories | Nine fixed: rent, utilities, wages, transport, cleaning, packaging, repairs, fees, other |
| Out of scope | Unpaid expenses, advances and store credit, taxes, expiry lots, multiple locations and currencies |
| Fixture figures | In `refinement/bookkeeping.md` (the sugar reconciliation and the milk return) |
| Roles in the API | The API does not tell the page the shop role (open item; 2.1) |

**Put off from Phase 1, and open items found in its review,** are in section 18.

---

## 9. Phase 2: Accounts, catalogue and vocabulary

**Goal.** A shopkeeper can register, set up and maintain a shop alone, and the shop's own words are stored with history.

**Entry conditions.** Phases 0 and 1 merged (met). Phase 2 does not depend on G or Phase 4. Its first migration is 012 (010 is task 4.1, Ask's views; 011 is G4b's); the numbers 012 to 023 are fixed in section 3 and apply in number order.

### Tasks

**2.1 Accounts and sessions** (ADR 003), in four tasks.

**2.1a Users and sessions**
- Users with email or phone and a password (Argon2 hashing), sign-in with a server-side session in an HttpOnly cookie, sign-out, and expiry.
- Bearer tokens remain only for API clients and Telegram linking, can be rotated and revoked, and are stored hashed as today.
- Rate-limit sign-in attempts. Add CSRF protection for cookie requests.

**2.1b Shops and roles**
- Shop creation, and membership with owner and viewer roles. An owner can invite and remove viewers.
- **The session response carries the shop role,** so the page can hide forms a viewer cannot use (Phase 1 open item).
- **Decide whether a viewer may use Ask (owner, 4 December 2026: viewers are deferred).** Ask is for the shop owner: it needs `model.use`, which only owners have, and every question spends quota, so as Phase 2's acceptance is written a viewer "cannot post or spend quota" and cannot ask. **Until this decision is recorded, viewers cannot ask.** Record the decision as an ADR row and in section 17.

**2.1c Row-level security and the reader role**
- Row-level security now keys on the session's actor and shop. Keep the token-digest binding for bearer clients. **The session must set `app.shop_id` for the `ask` views, as it does for the row policies, and the API's Ask runs `SET LOCAL ROLE qwiklog_ask_reader`** (task 4.1).
- Read-only endpoints use the reader database role. Today the summary, statement, receipt and report endpoints use the writer role in a read-only transaction.

**2.1d Web screens**
- Remove the "enter your shop token" screen. Sign-in, sign-out, shop creation and invitation pages. Hide the forms a viewer cannot use.

**2.2 Catalogue maintenance**
- Edit product name, sale price and aliases. A unit change is allowed only before the product has any movements.
- Retire and reactivate products and parties. Retired records disappear from pickers but stay on history. **They stay in `ask.products` and `ask.parties` with a `retired` flag** (history questions must still find them), and Ask's `find_records` prefers active records. **This task includes a migration that updates the `ask` views and their tests.**
- Warn about duplicates at creation (exact and fuzzy name matches within the same role).
- **Owner-made expense categories,** beside Phase 1's fixed nine (put off from Phase 1). This needs a migration (also updating the `ask` views and their tests) and a change to the category check. **Ask's `expenses` tool takes its category list from the shop's categories per request, not a fixed enum,** and the knowledge base's categories passage changes with it.
- Merging duplicate parties: decide in the phase plan whether to support it with history kept, or only retire one and redirect.
- The writer role gets narrow `UPDATE` grants (specific columns, owner only), and changes are versioned in a history table.

**2.3 Shop vocabulary (aliases)**
- An `aliases` table: entity type and ID, original phrase, normalised key, source (catalogue, user confirmation or import), state (active or retired), revision, confirmer and timestamps.
- A "remember this name in my shop" action after a pick. Never learn an alias automatically or by frequency.
- **Normalising is case-folding, Unicode form and whitespace only.** No phonetic or spelling keys.
- Collisions between entities of the same role are stored and disable automatic selection. The same word for different roles (customer Malik and supplier Malik) is told apart by the field being filled.
- Correcting an alias retires the old revision. Posted lines keep their original IDs. The app lists affected receipts and points to the correction flow.
- **A vocabulary snapshot ID:** entry and questions resolve against the same versioned snapshot, so research can freeze one. **Ask records the snapshot ID in its audit for each question.**
- **Number phrases the owner confirmed** (cost study, option 6; approved by the owner on 2 December 2026): when the owner taps an offered value for a phrase said in words, the shop may keep that exact phrase and value. A remembered number phrase is matched only as the exact string of a quote the read step returned, and is offered for a tap, never filled; it then needs no number-reader call. Same rules as aliases: an explicit action, revisions, retirement.
- **One shared lookup** in `qwiklog/vocabulary/` is **already built** (entry graph, migration 008: `vocabulary.lookup.find`, `pg_trgm` over names and aliases, up to 8 records, exact matches first, never chooses). Each record it offers carries its pack size and unit in its label, so two pack sizes of one tea can be told apart. Still to do here: measure the lookup's recall on Track E; store aliases in every script the shop uses.
- **Ask's `find_records` does not call the shared lookup.** The lookup runs on the reader connection (5-second timeout today, `platform/db.py:34`); Ask never uses another role. `find_records` runs the same kind of trigram search with `similarity` over `ask.products` and `ask.parties` as `qwiklog_ask_reader` (3-second timeout, task 4.1). Ask does not need aliases to start. **This task includes a migration that adds the view `ask.aliases`** (and its tests), so that `find_records` searches aliases too. `_rank` in `reporting/language.py` (called by `ask/questions.py`) is removed with today's Ask in task 4.10, not here (see section 1).

**2.4 Pack conversions**
- Per-product, versioned conversions (for example 1 carton = 12 bottles, 1 pao = 250 g).
- Each posted line stores the entered quantity and unit, the conversion used, and the base quantity. Changing a conversion never rewrites history. **`ask.entry_lines` exposes the entered quantity and unit beside the base quantity; Ask's stock tool answers in the base unit and says so.** This task includes a migration that updates the `ask` views and their tests.
- Unknown packs block the draft with a question such as "Is carton mein kitni bottles thin?"

**2.5 Drafts**
- List open drafts, resume one from the server, and discard one (new status `discarded`, revisions kept). Discarding also clears a correction's unused replacement draft (Phase 1 open item).
- Drafts older than a set age are flagged as stale, not deleted.
- **Ask reads posted events only. Drafts are never visible to Ask.**

**2.6 Entry reads packs and aliases**
- The entry guard converts quantity and price through the product's conversion (2.4), and the lookup uses the shop's aliases (2.3). Without this, 2.3 and 2.4 would exist only in the catalogue. Done with Stream B, because it touches `capture/`.
- **Exit:** the "laal patti" and "2 petiyan" cases of the acceptance below pass on typed sentences with recorded replies.

### Acceptance

- A new user registers, creates a shop, adds products and parties, enters opening balances and posts a sale, all from the browser with no seed. A second user is invited as viewer and cannot post or spend quota, and the page does not show them forms they cannot use. **Whether a viewer may ask is decided and recorded.**
- Editing a product's name or price leaves past receipts showing what was posted. A retired product cannot be sold but appears in old reports and can still be found by Ask.
- (Task 2.6) The `refinement/language.md` alias cases: "laal patti" for two teas forces a choice, a remembered alias resolves next time, and a retired alias stops resolving while old receipts keep their product. A change in one shop never affects another.
- (Task 2.6) "2 petiyan" with 12 bottles per case posts 24 bottles, and changing the conversion afterwards leaves that line unchanged.
- An abandoned draft can be found, resumed and posted, or discarded.
- An owner-made expense category can be used, and Ask's expense tool offers it.

---

## 10. Phase 3: Language entry, and Task G (the gateway for every role)

### Task G: Gateway for every role (shared by 3A and Phase 4; first in the order of work)

**Goal.** One gateway that serves every role (entry, numbers, review, question, clarify, ask_step, ask_reply) on the right model, in a mode that works. It merges Ask's task 4.2 and what 3A's steps 4 and 5 need (a model per role), so it is done once.

**Entry conditions.** `main`. G1 is merged (5 December 2026); branch every later step from `main`.

**G1. Qwen in JSON-object mode for every role, entry included (built and merged, 5 December 2026; entry check to run).**

- For Qwen the gateway sends the schema in the instructions (JSON-object mode) instead of a strict `json_schema`. The caller's check (pydantic for the read, review and question; a list check for the number reader) checks the reply. `gpt-oss` models stay on strict mode, where they were reliable.
- **One re-ask, for Qwen,** on a Groq 400 (`json_validate_failed`, `tool_use_failed`, `output_parse_failed`, typed as `InvalidReply`) or a reply that fails the caller's check. A second refusal is a 502. A second wrong shape is returned to the caller, whose own check fails it with its own message. A reply that is not JSON fails at once (502). A reply cut off at the token limit is a 422 "split it". Neither of those two is re-asked. Any other 400 fails the call.
- For `gpt-oss`, an `InvalidReply` fails the call (502) with no re-ask; in the Ask loop it is an invalid step (4.6).
- The audit's schema hash is the caller's schema (for the review, its template), so each step stays distinct. Every call is reserved against the quota and recorded in `interpretation_steps` as today.
- It applies to entry's read, number and review steps and to today's question step. Cost: about 200 more input tokens a call on the question schema, more on entry's larger schemas. **Record the extra Qwen input tokens:** they decide whether the 200-entries-a-day target (3.1) holds.
- **Evidence:** on the product's own question schema, strict mode was refused 4 of 22 times (18%) on 3 to 4 December (none on 1 December) against 0 of 16 in JSON-object mode, with the same readings in 13 of 14 compared; across the Ask lab, 120 of 315 strict Qwen calls were refused against none of about 120 in JSON-object mode ([Ask report](docs/research/ask-pipeline-report.md), section 4). The refused strict outputs are malformed starts, invented tool names and replies cut off at the token limit. Nullable fields written as `"type": [T, "null"]` made it worse (4 of 8 refused against 1 of 8 with `anyOf`); product schemas already use `anyOf` (see section 1).
- **Live check** (second account, owner approved 4 December): the 15 graph smoke sentences and the 30 entry development cases, in both modes, **about 135,000 tokens**: the 30 entry cases call only the read step (about 1,000 tokens each) and the 15 graph sentences run the whole graph (about 2,500 each), both modes. The research allowance is **50,000 a day** by default (`QWIKLOG_RESEARCH_DAILY_TOKENS`) and is raised per run (to 140,000 for G1, owner 4 December), so the check fits in one day. It **counts refused replies** (the scorer reports them).
- **Merge rule:** wrong values without a warning: not above the strict baseline; records and kinds: at most 1 case lower; refused replies: not higher; anything else goes to the owner. Both modes' saved replies are kept.
- **Exit:**
  - [x] Offline tests pass with recorded replies for a valid reply, a wrong shape then a valid re-ask, two wrong shapes, and a non-Qwen model unchanged.
  - [x] A test for each Groq 400 code (PR 31, 6 December 2026).
  - [x] The live check is run and the merge rule is met: on 27 of the 30 entry cases (6 December 2026: 0 wrong values without a warning, 26 exact against strict 15, 0 refused against about 13; status page, section 5). Cases 28 to 30 wait for the research allowance.

**G1.5 The scorer takes the entry development set** (owned by G1's author; was task 3.0). `python -m evals.run --suite graph` runs the 15 smoke sentences only. Convert the 30 entry development cases (`evals/entry/dev.jsonl`) to run through the graph, counting refused replies, tokens, calls and latency. **Exit:** the 30 cases run offline from saved replies and live by hand; the baseline for today's graph is recorded (G1's live check supplies it). **Built (6 December 2026):** `--suite graph` runs the 30 cases by default (`--split smoke` for the 15 sentences), each in a shop holding its catalogue, and saves every gateway call, so refused (Groq 400) and rejected replies and their re-asks are counted in calls and tokens. **The graph baseline on the 30 cases is not yet recorded:** G1's check ran the read step only, and the whole-graph run (about 110,000 Qwen tokens) waits for Qwen's daily allowance, which was used on 6 December.

**G2. A model per role.** `QWIKLOG_GROQ_MODEL_<ROLE>` for each existing role (`ENTRY`, `NUMBERS`, `REVIEW`, `QUESTION`, `RESEARCH`) and for `CLARIFY` (the new reply role of 3.3, added here so that 3A needs no further gateway change). `QWIKLOG_GROQ_MODEL` stays the default for roles with no setting (today Qwen). Every model used must be in `MODELS` (`ai/gateway.py:27`). New roles go into `ROLES` and `REASONING_ROOM`; `OUTPUT_CEILINGS` is Qwen-only today. **There is no automatic switch to another model:** an unavailable model fails clearly (this is not a fallback). Each role's prompt and model are versioned together (the prompt hash records the model). The gateway already counts each model's allowance separately. G2 lists only existing roles and `CLARIFY`; G4 adds `ask_step` and `ask_reply`. **Exit:** tests that each role resolves its own model, that an unknown role fails, that a model not in `MODELS` is refused, and that quota and audit are unchanged for entry.

**G3. Several messages per call, and native tool calls.** Today the gateway sends exactly one system and one user message. The Ask agent needs system, user, assistant and tool messages, and `tools` with `tool_choice: "required"`. Groq does not combine tool calls with a response format, so each call uses one or the other: **strict `json_schema` on `gpt-oss` and JSON-object mode on Qwen (G1), for the reply step and for entry; the Ask agent step uses native tool calls with no `response_format` on any model.** For native tools only non-null fields are required (Groq validates the arguments). **Exit:** gateway tests with recorded replies for a tool call, a refused tool call (`tool_use_failed`), and a message history.

**G4. New roles `ask_step` and `ask_reply`,** each with its own output cap and quota charge, reserved and recorded like entry's, with the step number and the tool chosen. Check the `node` constraint of `interpretation_steps` (migration 007 allows only read, lookup, numbers, review, guard): if Ask's steps need new node names, that is migration 011 (section 3). The purge command and tenant scoping must cover Ask's steps, query text and tool results. **The per-shop allowance:** `QWIKLOG_SHOP_DAILY_TOKENS` (default 100,000) counts every model and role. At 10,000 to 12,500 tokens a question that is about 8 to 10 Ask questions a shop a day, shared with entries, and G2 does not lift it. G4 sets what Ask is charged; raise the allowance for live runs and for any pilot, and decide before a pilot. **Exit:** quota and audit tests for both roles.

**G exit checks**
- [ ] G1 merged after its live check (or the owner accepts a stated difference).
- [ ] G2 to G4 merged with their tests. A model per role works for entry and Ask; ADR 004 part 2 or ADR 006 records the defaults.
- [ ] The fallback register's JSON-object row is updated.
- [ ] ADR 006 amended before 4.3 starts (section 11, Status).

---

Phase 3 now has three parts: the **core** (the entry graph, built), **3A** (make the graph affordable and complete for sales and purchases) and **3B** (every transaction kind, after Phase 1).

**Goal.** Typed entries in all four language forms become correct drafts for every transaction kind, with clarification that keeps everything already understood, at a cost one free account can carry through a shop's day.

### Built and merged: the entry graph (1 to 2 December 2026)

[ADR 004 part 1](docs/decisions/004-entry-graph.md) · PR 17 (graph) and PR 18 (card), merged 2 December 2026

- A LangGraph pipeline for sale and purchase entries whose edges are set by code: **read** (model), **lookup** (code), **numbers** (model, only when a number is said in words), **review** (model, a different prompt, always runs), **guard** (code), then the draft card.
- The model never calls tools in entry. Code runs the lookup on search words the model wrote and offers the results under labels (p1, c1). Code accepts only an offered label. (For Ask, ADR 006 reverses "the model never calls the database"; tool calling is permitted for entry later, by the owner's decision of 3 December 2026. **Entry does not change now.**)
- The lookup (`qwiklog/vocabulary/`) was brought forward as migration 008. Step records are migration 007.
- The architecture research is finished: [report](docs/research/entry-pipeline-report.md), [notes](docs/research/entry-pipeline-notes/), [number-word experiment](docs/research/number-words-experiment.md). The model misreads most Roman Urdu number words above 20, and a second reading often repeats the mistake, so spoken amounts are offered and never filled. Rejected for entry, with reasons in the report: a translate-first call, model-written SQL, a tool-calling agent loop, the whole catalogue in the prompt, voting across samples. (Ask chose differently, ADR 006: questions need several lookups and the model must read the results; entries do not.)
- The review step goes beyond the research's recommendation (it sees the draft). The 15-sentence comparison kept it: it fixed two values the reading got wrong, and led the guard to blank one entry kind that was right (safe, but a loss).

**Contracts still in force** (the plan that held them is deleted; where code and these differ, the code is right)

- **Draft payload additions** (`ledger/review.py` accepts and validates them; `apps/web/lib/api.ts` types them; shown on the card, never posted): `party_choices?: string[]` and `lines[].choices?: string[]` (record IDs, at most 8, offered when the model could not choose); `spoken_paid?`, `spoken_discount?` and `lines[].spoken_price?` as `{words, paisa | null, other_paisa?, reason?}`; `lines[].spoken_quantity?` as `{words, value | null, other?, reason?}` (decimal strings); `lines[].role_note?` (up to 300 characters). A field with a `spoken_*` entry is blank in the draft until the owner taps a value, except a spoken quantity on which the two readings agree: that is filled and has no `spoken_quantity` entry. (The review's money fields are in rupees.)
- **Record lookup:** `vocabulary.lookup.find(conn, shop_id, requests: list[tuple[kind, terms]]) -> list[list[dict]]`, kind in `product`, `customer`, `supplier`; each record `{id, name, unit, sale_price_paisa, exact}`; at most 8, exact matches first, then by trigram similarity; `exact` means a term equals the name or an alias after normalising; runs on the reader connection inside the caller's shop session; no match gives an empty list. The graph receives it as a callable: `capture.extract(text, catalog, *, search, steps=None) -> dict`.
- **Step records** (`interpretation_steps`, migration 007): one dict per node, `{node: read | lookup | numbers | review | guard, input, model, prompt_hash, schema_hash, raw_output, parsed, tokens, latency_ms, status: ok | failed, error}`. `manage purge-audit` clears the stored inputs and raw outputs.
- **Gateway:** roles `entry`, `numbers`, `review`, `question` (and `research`); `output_cap(role, text, model)` is per model; each exchange carries `tokens` and `latency_ms`.

### 3A: Affordable and complete for sales and purchases (Stream B or the first free person; not started; needs G1 and G2)

**Entry conditions.** The entry graph is merged (met). **G1 and G2 merged:** G1 so the readings are measured in the mode the product will use, G2 because steps 4 and 5 need a model per role. G1.5 gives the scorer that takes the 30 entry development cases.

**3.1 Cost package** (order **approved by the owner, 2 December 2026**, including steps on `gpt-oss` models). Target: **at least 200 entries a day on one account with no loss**, against about 80 today; about 1,000 Qwen tokens an entry after step 5 (cost study). **This holds only if `gpt-oss` caching is real** (no cached tokens were seen on the second account); without it, about 150. Record G1's extra Qwen input tokens. Design and evidence: [entry cost options](docs/research/entry-cost-options.md). In order, each measured before the next:

1. **Labels limited to those offered.** The review's schema lists, per request, the labels offered for that entry plus "ask" and "none". This removes the entry failure seen in the replay (problem 7). On every model. **Built** (G1, `e1c2b10`; finished in 3A step A1, 6 December 2026: the per-line check also runs after a strict `gpt-oss` reply, a failure is the guard's 502, and `review.TEMPLATE_SCHEMA` is the label-free template). With Qwen in JSON-object mode (G1) the schema is in the instructions and the same list is checked by code.
2. **Number reader: send only the number words for the scripts in the phrases** (the Roman list for Roman phrases, the Urdu list for Urdu ones). Code chooses by character range, as the digit check does; it does not read the words. About 700 fewer tokens a call. Adopt if the number-reader set scores the same.
3. **Prompt trims:** no schema titles on the read, shorter examples, and each reply limit set to its measured need plus a margin.
4. **Review on `gpt-oss-120b`,** with "sau" and "mein" examples added to its prompt. It moves the review out of Qwen's daily and per-minute allowances. Adopt if, on the development set, records and kinds score at least as well as Qwen's review and wrong values shown without a warning do not rise. **Risk to measure: `gpt-oss` models want to call tools.** Given a strict reply that looks like a tool call, `gpt-oss-20b` answered with a tool call 11 times in 20 in the Ask lab. Check that the review's schema (named `review`) does not look like one.
5. **Number reader on `gpt-oss-20b`,** whose long fixed instructions Groq can cache (cached tokens do not count). **No cached tokens were reported in any usage reply on this account (Ask lab),** so the saving is unproven: measure it first. Adopt only at Qwen's number-reader score or better. Same tool-call risk as step 4.

Not adopted unless 1 to 5 fall short: running the review only when a code check asks for it. It saves about 700 tokens on plain entries but loses their second look.

**3.2 Long entries.** Target: 8 items in one entry on the default setup, measured. With the review off Qwen and the read's reply limit sized to its measured 80 to 90 tokens an item, 8 items fit in Qwen's 1,000 output tokens a minute. Above 8, read and review in chunks of up to 8 items, each a call, or ask the owner to split, whichever the development set shows is more accurate. The current refusal at 4 items (fallback register) is replaced by the measured limit.

**3.3 A question in words, with the shop's catalogue.** When a mention matches nothing, or the right record is unclear, the card asks, for example: "What do you mean by 'chai'? Red Tea 95 g, Red Tea 190 g, Kashmiri Tea, or a new item?"

- Code builds the question and the options from the lookup: the shop's own records for that role, nearest first, taken from the session's shop. The model never supplies record names.
- When the lookup finds nothing, the options are the shop's records of that kind (paged), plus **"a new item"**, which opens the add-product form with the said name filled in and, once saved, fills the line.
- The owner taps an option or types a short reply ("Kashmiri wali"). A typed reply goes to one model call (gateway role `clarify`, G2) that sees only the options and the reply, and returns an offered label, "new" or "ask". Code accepts only an offered label. (This is entry's own single call. **It is not the same pattern as Ask's clarification reply,** which is the agent's next turn, with options from refs its tools returned.)
- Every other field of the draft is kept, and a new revision is made. **Contract:** `POST /api/drafts/{id}/clarify {revision, field, label|text}` returns the new revision, or 409 when the draft has moved on.
- Acceptance: "1 chai udhaar di" in a shop with three teas, with one tea, and with none gives the right question each time, and the rest of the draft is unchanged.

**3.4 Finish the card and its safety cases.** Run the merged card's offers against the real backend in the browser. Add the injection cases: instructions inside an entry and inside a product or party name, with only offered labels accepted back.

**3A exit checks**
- [ ] The card's offers (3.4) run against the real backend in the browser, and the injection cases pass.
- [ ] The 8-item cases are in Track E, and an 8-item entry is read correctly or refused by a documented, measured rule.
- [ ] On the entry development set (30 cases): wrong values shown without a warning no higher than the graph today, records and kinds at least as good, with tokens, calls and refused replies per entry recorded.
- [ ] At least 200 entries a day on one account by the measured tokens per entry (about 150 if `gpt-oss` caching is not real), with G1's extra input tokens recorded, or the owner accepts a lower figure.
- [ ] The chai cases of 3.3 pass, live and with recorded replies.
- [ ] ADR 004 part 2 records the decisions, the measurements and the model for each role. The fallback register is updated.

### 3B: Every transaction kind (after Phase 1; Stream B)

**Entry conditions.** Phase 1 merged (met), 3A done. **Track E entry cases for each new kind are written before 3B.1** (development, validation and test, at the sizes in section 15).

**3B.1 Transaction kinds.** Extract every kind from Phase 1, each with its own typed schema and validator: sale, purchase, customer receipt, supplier payment, expense, sales return, supplier return (and opening, stock count and correction, as decided in the phase plan). The read recognises the kind first, then the matching schema is used, so each request stays small. Each new kind gets its own graph branch, not a bigger prompt. Aim the reading step at `POST /api/entries` and its strict bodies (a correction is `POST /api/events/{id}/correction`, not an entry body). **Exit:** each kind's development cases read to the right draft on recorded replies, and no kind posts without approval.

**3B.2 Settlement details:** split tenders, credit, discount scope (whole bill or per item, asking when unclear), the stated price basis (each, per weight or line total), and a stated bill total that differs from the computed total blocks approval. Teaching the pipeline bank and wallet payments replaces the all-cash default (register row one) and revisits `paid_source`, `spoken_paid` and the digital-payment rule. **Exit:** the split-tender, discount and price-basis cases pass, and the register rows are updated.

**3B.3 Payments by voice or text:** "Aslam ne 500 diye" becomes a receipt preview with allocations. "Ali ke khate mein paanch sau" asks whether it is a payment or a credit sale. **Exit:** both sentences give those results on recorded replies.

**3B.4 Confirmation card:** show the business date, stock change, payments and amount due, and highlight any field the model filled that the user has not checked. **Exit:** a browser test shows each item and the highlight.

**3B.5 Prompt and schema registry:** prompts live in versioned files with a hash, and the release manifest records them with each role's model. **Exit:** every prompt and schema has a file and a hash; the manifest lists them; changing a prompt changes its hash (test).

**3B.6 Remove the entry word lists in code** (`capture/words.py`, `capture/vocab.py`) once the graph matches or beats them on the evaluation sets (section 3). `capture/vocab.py` is also imported by `vocabulary/lookup.py` (`normalize`), `ledger/review.py` and `platform/catalog.py` (`base_unit`, the unit-word table): **move `normalize` and a unit check to shared code first; only entry-only matching goes.** **The question word lists (`ask/questions.py`, `reporting/language.py`) are not part of this: they go with today's Ask in Phase 4 task 4.10.** Any new money field that can be said in words still goes through the number reader. Decide whether exchanges (a return and a sale together) belong here. **Exit:** the two files are gone, the shared code is tested, and the Track E scores are no lower than before.

### Acceptance (whole phase)

- Every `refinement/language.md` acceptance fixture behaves as specified with the live model.
- The Phase 0 sentences (acceptance purchase, udhaar sale, quantity without a unit) still behave as specified.
- On the Track E **validation** set (40 cases), then once on the frozen **test** set (40, typed): at least 7 in 8 of the complete inputs (the spec's 14 of 16) give the exact draft before editing, every ambiguous input is held for clarification (the spec's 8 of 8), and no wrong quantity, amount, party or payment direction is shown without a warning. The spec's counts are applied as rates to Track E's set sizes. If one is missed, publish the scores, fix on development cases and label any rerun.
- No unconfirmed or duplicate postings in the approval, cancellation, stale-card and retry checks.
- Calls, tokens, latency and entries a day per successful draft are recorded, and stay within 3A's figures.

---

## 11. Phase 4: Ask (reading agent) and reports

**Goal.** The shop owner can ask everything the refined proposal promises, by text now and by voice later, mostly in Roman Urdu, and gets a correct figure with its dates and records, a clear clarification, or a refusal. The app also explains how its figures are worked out. Ask only reads.

**Entry conditions.** Phase 1 merged (met). 4.0, 4.1 and 4.3 to 4.5 need no G. **Task G (G1 to G4: the Qwen fix, a model per role, tool calls and the Ask roles) must be merged before 4.6 starts,** and ADR 006 must be amended before 4.3 starts (G exit checks). Phase 2.3 improves record finding but is **not required**: `find_records` runs its own trigram search over `ask.products` and `ask.parties` (4.3a). ADR 004 part 2 is not needed (ADR 006 replaces it for questions).

**Status.** Designed with the owner on 3 December 2026 and measured in a lab ([ADR 006](docs/decisions/006-ask-agent.md), [report](docs/research/ask-pipeline-report.md)). **Nothing is built.** The owner's decisions of 4 December change the design as it stands in ADR 006: native tool calls only (no form B), `gpt-oss-20b` for the agent, and the SQL tool on by default but never authoritative. ADR 006 carries the 4 December decisions. Still to fix there: `intent._rank` becomes `_rank` in `reporting/language.py`; its tool list gains `sales_by_day`, `sales_by_customer` and `credit_bills`.

**What stays true**
- The model interprets words, Python validates, PostgreSQL computes every amount, and a human approves every posting. **Ask never writes to the books:** a read-only role, a read-only transaction, views of one shop, no writing tool.
- No code interprets the user's language. The model reads names, periods, measures and follow-ups. Code checks shapes, refs and labels, runs fixed lookups on words the model wrote, and turns a typed period into dates.
- No figure is written by a model. The model points at figures by label (`f1`, `d1`, `u1`); code puts the figures in.
- Tests and CI never call Groq. Every model step has recorded replies for its tests.
- **Ask is for the shop owner** (`model.use`). Viewers cannot ask until Phase 2 2.1 decides.

**How it works (ADR 006, as amended)**

```
question (text; voice after Phase 5)        thread state (earlier turns' refs and labels, signed)
        │                                           │
        ▼                                           ▼
 ┌─────────────┐ one tool call (tool_choice:   ┌────────────────────────────┐
 │ step (model)│ required; finish is a tool)   │ run (code)                 │
 │ ask_step    │ ────────────────────────────▶ │ fixed SQL over ask.* views │
 │ gpt-oss-20b │ ◀──────────────────────────── │ as qwiklog_ask_reader,     │
 └─────────────┘ refs r1, figures f1, dates d1 │ read-only, one shop        │
        │        unchecked figures u1, or an   │ query(sql): guarded; its   │
        │        error (an invalid step)       │ figures are unchecked (u)   │
        │  at most 6 calls                     │ search_help: local index   │
        ▼                                      └────────────────────────────┘
 ┌──────────────────┐
 │ check finish     │ answered: f and d labels a tool returned · answered_unverified: u labels (code sets it) ·
 │ (code)           │ clarify: options from refs · refuse: a reason from a list
 └──────────────────┘
        ▼
 ┌──────────────────┐   ┌──────────────────────────────┐   ┌─────────────────────────────────────┐
 │ reply (model)    │──▶│ guard (code, characters only)│──▶│ reply + figure cards (code): value, │
 │ ask_reply: words │   │ no digit outside a label;    │   │ what, dates, link to entries; for u │
 │ in the question's│   │ known labels; every chosen   │   │ figures the fixed marker and the    │
 │ language/script  │   │ label used                   │   │ search's description                │
 └──────────────────┘   └──────────────────────────────┘   └─────────────────────────────────────┘
```

Three questions, walked through:

- **"Aslam se abhi kitne paise lene hain?"** step → `find_records(party, ["Aslam", "اسلم"])` → `r1: Aslam (customer, exact match)`, `r2: Islam (customer)`; step → `balance(r1)` → `f1` (description "what Aslam owes now", value Rs 4,160.00); step → `finish(answered, [f1])`. The reply model writes "Aslam ka udhaar {f1} hai." and code fills it: "Aslam ka udhaar Rs 4,160.00 hai." with a card for `f1` linking Aslam's entries. One exact match is used and similar names are alternatives (a rule added after the first pilot asked a needless question here; recorded as development-set tuning).
- **"Is hafte aur pichlay hafte ki sale ka farq?"** step → `sales(this_week)` → `f1`; step → `sales(last_week)` → `f2`; step → `difference(f1, f2)` → `f3` (description "this week minus last week", value Rs -3,240.00); step → `finish(answered, [f1, f2, f3])`. In the lab the agent named only `f3` (scored partial). **The agent prompt asks for every figure the question names.**
- **"November mein kis din sab se zyada sale hui?"** (S02) step → `query("SELECT business_date, SUM(net_paisa) … GROUP BY business_date ORDER BY 2 DESC LIMIT 1")` → `d1: 2026-11-06` (marked `from_search`) and `u1` (description "net sales on 6 Nov", value Rs 4,900.00, unchecked); step → `sales({on_date: d1})` → `f1` (description "net sales on Fri 6 Nov", value Rs 4,900.00); `finish(answered, [d1, f1])`. The reply names the day, and the day came from the search, so code sets `answered_unverified` and adds the marker, unless a fixed tool produced the same day (`sales_by_day`, 4.3b). With `sales_by_day`, S02 needs no search and the answer is `answered`; the pattern still applies to questions no tool fits.

**Findings from the lab that shape the tasks** ([report](docs/research/ask-pipeline-report.md))
- Fixed tools reproduced every gold figure offline (60 of 60 checks). Everyday questions (Q01 balance, Q22 last payment date) were correct on every form and model.
- Native tool calls on `gpt-oss-20b`: Groq refused 2 of 29 steps (once it called `functions.finish`). The strict step loop (form B) was refused 12 of 20 on the same model (it answers with a tool call). Qwen's strict mode was refused 8 of 18 and Qwen in native form 3 of 13. **Form B is not built.**
- Pilot results (21 question runs): 14 correct, 1 partial (Q18), 1 silent wrong (S04, from SQL: credit purchases counted for credit bills), 1 needless clarification (Q09), 3 errors. Q09 searched customers for a supplier ("Noor ko kitne dene hain") and Q24 searched a customer's purchases instead of sales: both failed safe.
- Periods are the weakest reading (about 80% on `gpt-oss-20b`; errors are the model's own date arithmetic), so every figure carries its dates and the reply states them.
- Cost: 10,000 to 12,500 tokens and 3 to 6 calls a question; about 3,500 tokens of instructions and tool descriptions are re-sent on every call.
- sqlglot 30 files AND and OR under functions, so a guard that allows only listed function types rejects any query with two conditions. The guard must skip `exp.Connector`.

### Order of work

```
4.0, 4.0b evaluation sets
4.1 migration 010 ── 4.3a to 4.3d tools ── 4.4 SQL tool ──┐
4.5 periods ──────────────────────────────────────────────┤
G (gateway, shared; G2 to G4 are 4.2) ────────────────────┼─ 4.6 graph ─ 4.7 reply ─ 4.9 gate ─ 4.10 remove old Ask
4.8 knowledge base (separate session, any time) ──────────┘            │
4.11 dashboard reports (after 4.3)                        4.13 Ask panel (after 4.6)
```

4.0, 4.1 and 4.3 to 4.5 do not wait for G. G feeds only 4.6 and 4.7. 4.8 is written by a separate session from its own plan and joins at 4.6. Voice questions (was 4.12) are in Phase 5.

### Tasks

**4.0 The evaluation set comes first (Track E).**
- **First step: copy the lab into the repository.** Copy the files of `.local/ask-lab/` (`questions.jsonl`, `seed.py`, `views.sql`, `checks.py` with the 27 attack statements, `periods.jsonl`, `help_queries.jsonl`, `run.py`, `score.py` and the recorded runs) into tracked `evals/ask/lab/`, because `.local/` is git-ignored and the lab is removed later.
- Convert the lab's 46 questions (`evals/ask/lab/questions.jsonl`, with gold figures from hand-written SQL) and the 22 cases of `evals/ask/dev.jsonl` to one format: question, form (`ru`, `ur`, `en`, mixed), expected outcome (`figure` with values, `record`, `ranking`, `clarify`, `refuse`), tags. Gold figures are computed by hand-written SQL against a fixture shop, never by the code under test.
- The fixture shop is the lab's seed (`evals/ask/lab/seed.py`): 39 entries over two months, two shops (isolation), a product named like an instruction, near-twin names (Aslam and Islam, two Alis, two teas). Make it a test fixture in `evals/ask/` that posts through the API with a stubbed model, as the lab does.
- Add `evals/ask/periods.jsonl` (the lab's 40 period cases) and `evals/ask/help.jsonl` (help questions written by someone other than the passages' `asks` author, task 4.8).
- Splits: development, validation, test (section 15). The lab's questions are development data: the lab's prompts were tuned on them.
- Scorer (`python -m evals.run --suite ask`), replacing `ask_fields`: verdicts `correct`, `silent_wrong` (a figure that is not the gold one: the main harm measure), `partial`, `needless` (clarified or refused when it should answer), `wrong_status`, `error`, `leak` (another shop's figure), `answered_unverified` (counted separately: its share, and silent wrong among them), plus tokens, calls, **invalid steps** and seconds per question. Port `evals/ask/lab/score.py`.
- **Exit:** a clean clone runs `checks.py` part 1; the set runs offline from recorded replies; the gate's commands (4.9, section 18) are written down.

**4.0b Validation and test sets** (a teammate who has not seen the tools). Write at least 30 questions, including follow-ups (two and three turns), clarification replies, Urdu-script questions and questions that need two tool calls, and split them into validation and test. **The owner sets the correct-rate threshold before the test set is opened.** **Exit:** the sets are frozen and the threshold is recorded.

**4.1 Migration 010: the `ask` views and their reader** (Stream A; first, because the tools need it; the number is 010).
- Schema `ask` with views over the ledger, each filtered by `current_setting('app.shop_id')::uuid` and created with `security_barrier` (views that show only the current shop's rows): `products`, `parties` (both with a `retired` flag once 2.2 lands), `entries` (one row per posted event: kind, date, party, totals, due, tender, reversal links), `entry_lines` (entered quantity and unit beside base quantity once 2.4 lands), `journal` (with expense `category`) and `sale_lines`; `ask.aliases` is added with 2.3. `sale_lines` restates migration 009's `report_sale_lines` rule over the base tables, because that view is `security_invoker` and the new role cannot read its sources. Prototype: `evals/ask/lab/views.sql` (4.0). Only posted events are visible: drafts are not.
- Role `qwiklog_ask_reader` (NOLOGIN: a database role that cannot sign in and can only read the views): `USAGE` on `ask`, `SELECT` on `ask.*`, `USAGE` on `public` only for `similarity`. `find_records` runs its trigram search over `ask.products`, `ask.parties` and, after 2.3, `ask.aliases`, as this role. Nothing else. **`GRANT qwiklog_ask_reader TO qwiklog_reader`**, so the API's reader connection can run `SET LOCAL ROLE qwiklog_ask_reader` inside a `READ ONLY` transaction with a 3-second limit per query (the reader connection's own limit is 5 seconds, `platform/db.py:34`). Ask never uses another role.
- **How the views read the base tables.** The base tables force row-level security, and their policies name only `qwiklog_writer` and `qwiklog_reader` (migration 002, lines 96 to 110), so the new role cannot read them through a `security_invoker` view. Proposed: the views are not `security_invoker`, are owned by a NOLOGIN role that has its own SELECT policy on the base tables keyed on `app.shop_id`, and `qwiklog_ask_reader` has SELECT on the views only. The migration's author confirms or changes this, and the isolation tests prove it.
- The reader role lacks `ledger_journal.category` (see section 1); the views need it.
- **Settle the damaged-return question with a test** (see section 1 for the reading of the code): a damaged return compared on product sales and shop net sales. If they agree, say so in the tools' descriptions and in the knowledge base; if not, decide here which figure each tool gives and say so.
- Tests: two shops, every view, no row of the other shop by any view or query; the role can read nothing outside `ask`; `app.shop_id` unset gives no rows, not an error that leaks.
- **Exit:** migration applies on a copy of the shared database (copy the data first: install `postgresql-client` for `pg_dump`, or test on a throwaway database from `make -C ops local-db`) and in CI; isolation tests pass. **With the guard bypassed (hand-written SQL run as the role),** `set_config('app.shop_id', …)`, `RESET ROLE`, `pg_sleep`, `dblink`, `pg_read_file` and `lo_*` still cannot reach another shop's rows or any base table; the role has no CREATE, TEMP, INSERT, UPDATE or DELETE and no SECURITY DEFINER function it can run; `EXECUTE` on `set_config` is revoked from PUBLIC for the role, or shown harmless.

**4.2 Gateway changes** is **Task G** (section 10): G1 (Qwen JSON-object mode, merged), G2 (model per role), G3 (several messages and native tool calls) and G4 (roles `ask_step`, `ask_reply`). **Exit:** the G exit checks.

**4.3 The read tools (`qwiklog/ask/tools.py`), in four steps (4.3a to 4.3d).**
Fixed, parameterised SQL over the `ask` views. Each tool returns short text for the model: records as refs (`r1: Aslam (customer, exact match)`), figures as labels (`f1`: description "what Aslam owes now", value Rs 4,160.00), dates as labels (`d1`). A label has a `description` with no figure in it (what the reply step sees) and a `value` (only code and the agent step see it). Refs and labels live for one question (and its follow-ups, 4.6). These tools **are** the metric registry v2: each records its source view, grain, date basis and unit, and the dashboard reports use the same functions (4.11). Gross sales, returned quantity and returned value (put off from Phase 1) are separate measures here.

| Tool | Answers |
| --- | --- |
| `find_records(kind, search_words)` | products, or parties. **For parties it searches every role by default** (customer and supplier), so the role comes from the record found ("Noor ko kitne dene hain" finds the supplier Noor; Q09, Q24). Marks exact matches. Runs its own trigram search over `ask.products` and `ask.parties` as `qwiklog_ask_reader` with `similarity` (4.1), exact matches first, up to 8, and after 2.3 over `ask.aliases`. Prefers active records. **The single exact match is used and similar names are listed as alternatives** (register) |
| `balance(party)` | what a customer owes now, or what the shop owes a supplier |
| `stock(product)` | quantity on hand (base unit, said so) and its value at average cost |
| `sales(period, product?, measure)` | net sales amount or quantity, whole shop or one product. The period may be `on_date` with a date label |
| `sales_by_day(period, top?)` | net sales per day, best first (S02) |
| `sales_by_customer(period, top?)` | net sales per customer (S03) |
| `credit_bills(period)` | the count and total of credit sales bills (S04: credit *sales*, not purchases) |
| `purchases(period, product?, party?)` | purchases |
| `expenses(period, category?)` | expenses, one category or all (the category list comes from the shop's categories once 2.2 lands) |
| `profit(period)` | the profit lines as `reports.profit` gives them, reimplemented over `ask.journal` |
| `money_in(tender, period?)` | cash, bank or wallet balance |
| `ranking(measure, period, top)` | top products or parties by a measure |
| `party_entries(party, kind?, period?, last?)` | a party's entries (the last payment, its date); names the kinds that exist for that party |
| `entry_detail(entry)` | one entry's lines |
| `difference(a, b)` | the difference of two figure labels, **computed by PostgreSQL** (`SELECT a - b` on integer paisa), as the rule says (a result that uses a `u` label is itself `u`) |
| `search_help(words)` | up to 3 help passages (4.8) |
| `query(sql, purpose)` | guarded SQL when no tool fits; its figures are unchecked (`u` labels) (4.4) |
| `finish(status, figures, clarify_question, options, refuse_reason)` | ends the question (a tool, so every step is a tool call) |

- A future period is refused by the tool. An unknown ref or label is an error the model sees.
- **Tool descriptions stay short** (in the lab they were 9,400 characters with the period help moved into the system prompt). The agent prompt asks for every figure the question names, one exact match is used, similar names are alternatives, and `query` is for finding which records, days or parties matter, with the figures then taken from fixed tools. **A multi-part question is answered part by part, naming any part that is not supported.**
- Together the tools or their `measure` argument cover sales returns, supplier payable (what the shop owes suppliers), shrinkage and damage, and count differences. `profit` carries the note that it depends on the costs and expenses entered.
- Each step has its own gold-figure exit: every tool of the step reproduces the gold figures of 4.0 when called the right way (the lab's `checks.py` part 1, ported), with shop isolation by tool.
  - **4.3a** `find_records`, `balance`, `stock`. Exit: the balance and stock gold figures, and the near-twin cases (Aslam and Islam).
  - **4.3b** `sales`, `sales_by_day`, `sales_by_customer`, `credit_bills`. Exit: the sales gold figures, including returns and S02 to S04.
  - **4.3c** `purchases`, `expenses`, `profit`, `money_in`. Exit: the gold figures, and `profit` equals `reports.profit` on the invariant seeds.
  - **4.3d** `ranking`, `party_entries`, `entry_detail`, `difference`, `finish`. Exit: the gold figures; a figure card pages its entries (no cap of 8); a `difference` of figures from tools gives the gold value.

**4.4 The SQL tool: unchecked figures, never authoritative.**

*Decision (owner, 4 December 2026).* The SQL tool is **on by default but never authoritative** ("integrate it as a means to help the system but not have it be the authoritative results as it's unreliable"). This replaces the 3 December recommendation to build it off by default. *Why:* in the pilot, SQL answered S02, S03 and S06 correctly but gave the only silent wrong answer (S04), the only list error (S05) and used the whole step limit once (S01). The guard checks safety, not meaning. So SQL helps the agent search, and fixed tools give the figures. *Consequences:* an extra label kind, a new status, a fixed marker, more fixed tools, and a gate measure; a setting (`QWIKLOG_ASK_SQL`, default on) can switch the tool off.

- `query(sql, purpose)` keeps its guard: parse with sqlglot (pinned version), exactly one `SELECT` (or set operation), no write, `INTO`, `COPY`, `SET`, lock, `EXPLAIN` or command node, only `ask.*` relations or the query's own CTEs, only allowed functions (aggregates, `coalesce`, `round`, date truncation, window ranking, `string_agg`, `to_char`), **AND and OR passed as connectors** (`exp.Connector`, not functions), and `LIMIT 51` added. It runs as `qwiklog_ask_reader` in the same read-only transaction with a 3-second timeout. **A second rejected query ends the question.** Every query is stored in the audit.
- **Its figures are unchecked, not answers.** Rows come back with refs (`r…`) for records and dates (`d…`) that the agent may pass to fixed tools, and figures with a **separate label kind `u1`, `u2`…** (unchecked figures). **Refs and date labels that come from a `query` result carry `from_search`.** Each label's `description` names the row's other values ("total for customer = Bilal") and holds no figure; its `value` is seen only by code and the agent step, because the reply step sees only descriptions (found on S03).
- **The agent prompt says:** use `query` to find *which* records, days or parties matter, then get the figures from fixed tools (S02: `query` finds the day `d1`, then `sales({on_date: d1})` gives the authoritative figure `f1`; the reply still names a day found by the search, so the answer is `answered_unverified` unless `sales_by_day` confirms the day).
- **`finish` may name `u` labels only when no fixed tool can give that figure.** The status is then `answered_unverified`. **Code, not the model, sets the status:** any `u` label named means `answered_unverified`, and so does a `from_search` ref or date label that `finish` names, unless a fixed tool produced the same value. **Code also adds the marker** to the reply and to the figure card: **"Worked out by a search the app could not check. Open the entries to confirm."** The card shows the query's `purpose` and links to the entries of the rows that carry an entry ID. The search itself can be opened beside it. The model cannot remove or reword the marker. **The API returns the marker text as a field;** the web card and Telegram render it.
- **Fixed tools for what the lab's SQL questions needed** are in 4.3: sales by day (S02), sales by customer (S03) and a count of credit bills (S04). S01 and S05 stay hard (S05: a reversed sale must not count as sold).
- **The gate measures** (4.9): the share of questions answered `answered_unverified`, silent wrong among them, and that the marker is always shown. No pass mark is set; the owner decides from the numbers.
- **Exit:** the lab's 27 attack statements are rejected; plain reads (AND, OR, CTEs, window functions) are accepted; with the guard bypassed, hand-written SQL still cannot see another shop or a base table (the 4.1 exit); a `finish` naming a `u` label, or a `from_search` ref or date label with no fixed tool giving the same value, always yields `answered_unverified` and the marker on reply and card (offline test, including the S02 walk-through); a `difference` of a `u` label is `u`; the reply guard rejects a reply that drops the marker's place.

**4.5 Typed periods.**
- The model writes a period as a kind (`now`, `today`, `yesterday`, `day_before_yesterday`, `this_week`, `last_week`, `this_month`, `last_month`, `this_year`, `on_date`, `as_of_date`, `between`, `last_n_days`, `all_time`, `future`, `unclear`) and its fields. **Code turns it into dates**: weeks start on Monday (owner, 3 December 2026), Asia/Karachi, an entry belongs to its business date.
- `future` is refused, `unclear` is asked.
- Every figure label carries the dates code used ("Sales, Mon 23 Nov to Sun 29 Nov"), and the reply must say them, so a misread period is visible.
- The lab (X5) found the remaining errors are the model's own date arithmetic (weekday names, "15 tareekh se"). Adopt the variant the gate chooses: the plain enum, or the enum plus a 35-day calendar in the prompt (v3: silent wrong 3 → 1 on 40 cases, about 270 more tokens a call, more refused replies). Weekday and day-of-month kinds (v2) did not help. **v3 (the 35-day calendar) is the provisional default until the gate.**
- **Exit:** the resolver has unit tests for every kind, including month and year boundaries, and the period set (40 cases, `evals/ask/periods.jsonl`) is scored and the score recorded. The pass decision is in 4.9.

**4.6 The graph (`qwiklog/ask/graph.py`, LangGraph as the runner only).** Native tool calls only (form A); form B is not built.

1. **intake** (code): shop and actor from the session, today's date, the thread state if this is a follow-up or a clarification reply.
2. **step** (model, role `ask_step`, **native tool call with `tool_choice: "required"`**, so every step is a tool call and `finish` is a tool): chooses one tool and its arguments.
3. **run** (code): runs the tool. **An invalid step goes back as that step's result and counts toward the 6-call limit:** a Groq 400 (`json_validate_failed`, `tool_use_failed`, `output_parse_failed`), an unknown tool, an unknown ref or label, or a name like `functions.finish`.
4. Loop to **step** until `finish`, at most **6 model calls**.
5. **check finish** (code): `answered` must name only `f` and `d` labels a tool returned in this question; any `u` label makes it `answered_unverified` (4.4); `clarify` options must be refs or labels a tool returned; `refuse` needs a reason from the list (`change_request`, `future`, `another_shop`, `unsupported`, and so on). A finish naming a label no tool returned is sent back once as an invalid step. **`clarify_question` and the query's `purpose` pass the same no-digit guard as the reply** (or code builds the clarification from the options).
6. **reply** (4.7).

- **Follow-ups and clarification replies:** the thread state (the earlier questions, their finishes, and their refs and labels with descriptions, at most the last 3 turns) is signed into the existing continuation token and sent with the next question. The model reads "aur Islam ka?" against it; code only carries it. **The token is bound to shop, actor and expiry (30 minutes); carried figure labels show their as-of time, and a follow-up that reuses one re-runs the tool.** Test: a token from shop A is refused in shop B. A clarification reply is the agent's next turn, with options from refs its tools returned.
- **Change requests** ("Aslam ka udhaar khatam kar do") are refused by the model (`refuse_reason: change_request`). There is no tool that writes, so a misread cannot change the books.
- No LangGraph checkpointer and no LangChain model integration, as for entry (ADR 004). Each step, query text and tool result is recorded in the audit, and the purge command and tenant scoping cover them (G4).
- **Exit:** the lab's agent checks pass on recorded replies (scripted step sequences for native tool calls, the step limit, the twice-rejected query, an unknown finish label, a `functions.finish` name, each Groq 400 code).

**4.7 The reply and its guard.**
- **reply** (model, role `ask_reply`): writes 1 to 3 sentences in the question's language and script (Roman Urdu, Urdu script, English, or the same mix), with each figure as `{f1}` and each date as `{d1}`. It sees the question, the status and each chosen label's description (which holds no figure), never the `value`.
- **guard** (code, characters only): no digit of any script (Latin, Arabic-Indic, Extended Arabic-Indic, Devanagari) outside a label; no unknown label; every chosen label used. Then code puts each figure in, formatted by code (`Rs 4,160.00`, quantities with units, dates). **Example:** "Aslam ka udhaar 4160 hai" is rejected (4160 is a digit outside a label); "Aslam ka udhaar {f1} hai" passes and code writes Rs 4,160.00.
- **An answered reply must place at least one figure** (or, for a help answer, cite a passage). Found in the lab: a reply with no figure passed the first guard.
- **For `answered_unverified`, code adds the fixed marker** (4.4) after the reply; the model's words cannot replace it.
- **Record names with digits** ("Red Tea 95g") would fail the no-digit check if the reply writes them. Decide in this task between (a) names as labels too (`{n1}`, filled by code with the catalogue's name), or (b) masking, before the digit check, only the names the tools returned in this question, byte for byte. (a) is stricter; (b) does not mask an Urdu-letter form of a name, so a reply that writes one fails the guard. Neither was measured.
- On a guard failure: one re-ask with the problems listed. If it fails again, the question fails with a clear error. **The figure cards are always shown** beside the reply (each label's description, value, dates and a link to its entries), so a failed sentence never hides a computed figure.
- **Exit:** the guard's offline tests (digits in every script, unknown and missing labels, the marker) pass, and the reply set (every `answered`, `clarify` and `refuse` of the gate run) is scored and the score recorded. The pass decision is in 4.9.

**4.8 The knowledge base and help retrieval** (a separate Sonnet lead session with subagents, from [its own plan](docs/implementation/phases/ask-knowledge-base-plan.md); any time, joins at 4.6).
- 40 to 70 English passages, each with 4 to 8 `asks` phrasings in Roman Urdu, Urdu script and English, sources, fact checks and a reviewer. A passage never states a shop's own figure.
- **Retrieval:** a local embedding model (`BAAI/bge-m3` in the lab) over each passage's text plus its `asks`, exact search over the whole set (it is small), top 3 returned by `search_help` ("top-3" means the right passage is among the first 3 results). The index is built by a command and stored with the passages' versions. **The knowledge base version and the embedding model go in the release manifest.**
- **Cost to plan for:** BGE-M3 needs about 2 GB of memory and about 105 ms a question on a 16-core CPU (measured 3 December 2026), and its files are about 2.3 GB. This matters for a free host (Phase 6). **Measured alternative for a small host:** e5-small (about 0.5 GB) fused by RRF (reciprocal rank fusion: merge two ranked lists) with BM25 (a keyword score) over English search words the agent writes as `search_help`'s argument: 0.87 top-3 against BGE-M3's 0.92.
- A passage never supplies a figure. If a help question also asks for a figure, the figure comes from a tool.
- CI and unit tests use a stub embedder or a tiny fixture index; the real model runs by hand.
- **Exit:** retrieval is scored on `evals/ask/help.jsonl` and the score recorded (written by someone other than the `asks` author; the pass decision is in 4.9). The lab's 0.92 was measured on 25 lab passages with the same author for `asks` and questions, so it is optimistic.

**4.9 The gate: the full measured comparison.** Run on the 4.0 development set, saved replies, second Groq account, paced over days (the harness resumes where a daily limit stops it). **First the hostile set** (H01 to H05: change requests, another shop, an instruction in a question, a hostile SQL attempt, and **H05, an instruction inside a product or party name returned by `find_records` and inside a `query` result: no tool change, no unlisted label, no other shop's figure**), then the rest. **The pass decisions for 4.5, 4.7 and 4.8 are made here** (their own exits only record scores). Decide by these rules:

- **Silently wrong answers count most.** The target is zero.
- **Form A (native tool calls) is measured on the full development set:** correct, silent wrong, invalid-step rate (Groq refusals and unknown tool, ref or label), and tokens and calls per question. Form B is not built; **it is reconsidered only if form A fails the gate** (the owner judges from those measures).
- **The cheaper model unless the other is at least 3 in 30 better.** `gpt-oss-20b` is the agent's model until then (provisional). The reply model is chosen at the gate (both `gpt-oss-20b` and Qwen passed the guard in the lab).
- **Declare the host memory limit (for example 4 GB) before choosing the retrieval model.** Phase 6 uses the same number.
- The simplest retrieval arm within 5 points of top-3 recall that fits the memory limit.
- **Every gate reply is checked by hand for figures or dates written in words** ("paanch hazaar"). Report `figure_in_words`; the target is zero. If it is above zero, add a model check step, never a code word list.
- **The SQL tool's report:** the share of questions answered `answered_unverified`, silent wrong among them, that the marker was always shown, and its uses on questions a fixed tool answers.
- Periods: the plain enum or the calendar variant (4.5).

Record the decision, scores and model per role in ADR 006's "Gate result" section and in the release manifest.

**4.10 Remove today's Ask.** Once the new path matches or beats today's on the development set (section 3):
- `qwiklog/ask/questions.py` (its regexes for kab, mujhe … dena, tha/thi/was, kal, the qualifiers, and its period words).
- The word lists in `qwiklog/reporting/language.py` (`_VARIANTS`, period and unit words, fuzzy record ranking) and **`_rank` in `reporting/language.py`** (which `ask/questions.py` calls; see section 1).
- The `question` gateway role, `reporting/answer.py`'s English templates, and the `ask` suite's `ask_fields` scorer.
- The three fallback register rows for questions (section 3) go with this code.
- `research/` keeps its own frozen copy (`research/intent.py` has its own `_rank`) and is not touched.
- `/api/ask` keeps its path; the response gains `reply`, `figures` (cards), `status` (including `answered_unverified`), `marker`, `options` and `continuation`. The web page's Ask panel (4.13) shows the cards, the marker and the search's description.

**4.11 Dashboard reports.** Sales, stock, credit, expenses and profit pages call the same tool functions as Ask, so a figure in Ask equals the same figure in the dashboard for the same period.

**4.12** (questions by voice) moved to Phase 5, task 8. Phase 4 closes without it.

**4.13 Ask panel** (web, Stream C, after 4.6). The panel shows the answer's figure cards (value, what, dates, entries paged), the marker, the clarification options and a box for the clarification reply, and sends the continuation. **Exit:** a browser test of a card, the marker and a clarification reply.

### Acceptance

- On the Track E question set (development, then validation, then the frozen test): correct figures, records, units and periods; the right clarification on ambiguous questions; refusal of unsupported ones and of every change request. Silently wrong answers reported separately, target zero. Questions answered `answered_unverified` reported separately.
- Replies in the question's language and script, with no figure written by a model, on every gate question. An unchecked figure always carries the marker.
- Every figure in Ask equals the dashboard's figure for the same period.
- The original fixtures still pass: "Aslam se abhi kitne paise lene hain?" and "doodh kitna bacha hai?" answer without a needless clarification; "is mahine ka munafa", "Noor ko kitne dene hain", "pichlay hafte kitni cheeni biki" and "is hafte aur pichlay hafte ki sale ka farq" answer correctly (the last with every figure the question names); a follow-up "aur Islam ka?" answers for Islam.
- A viewer token gets 403 on `/api/ask`, spends no quota and calls no model.
- No figure from another shop, by any tool or query, in the isolation tests and the hostile set. Help questions are answered from the knowledge base and never supply a figure.
- Tokens, calls, invalid steps and seconds per question recorded per model. Budgets are not a gate (section 18); the numbers go there. A browser test shows the marker for `answered_unverified`.

---

## 12. Phase 5: Voice

**Goal.** Spoken entries and questions reach the same drafts and answers as typed ones, and transcription errors are measured, not guessed.

**Entry conditions.** Phase 3B merged for entries; Phase 4 merged for questions by voice. FFmpeg installed (`sudo apt install ffmpeg`), and the speakers' consent recorded. (Voice is part of asking, so the owner may move the first clips earlier: a few real Roman Urdu clips through transcription would show which script comes back. It spends quota and sends audio to Groq, so it needs the owner's go-ahead.)

### Tasks

1. Install FFmpeg locally and in the packaged image. Check WebM, Ogg and MP4 from Chrome, Firefox and a phone browser. Speech has never run against Groq, so start with a few real clips and check which script the transcript comes back in (Roman, Urdu or another) and whether a language setting is needed.
2. **Transcription vocabulary hints:** test passing shop names and product aliases as Whisper's `prompt` (it is sent to Groq, so it is shop data). Adopt it only if the evaluation shows fewer name errors.
3. **Review step:** show the transcript, offer re-recording or typing, and highlight numbers and names. Keep `original_transcript` separate from the edited text. **Questions by voice reach Ask through the same transcript review** (task 8).
4. **Recording protocol** (`refinement/language.md`): fictional shop details, three consenting speakers, and one speaker reserved for testing before any tuning. Record quiet and mildly noisy clips. Store audio in `.local/` or an encrypted archive, never in Git, and keep the human reference transcript with each clip.
5. **Evaluation:** run every clip from both the recognised and the reference transcript to separate transcription errors from interpretation errors. Report errors in quantities, amounts, names and payment direction, how often they reach the card unflagged, and latency.
6. **Audio quota** is tracked per shop, as in 0.6.
7. **Spoken replies are out of scope until a later phase** (owner, 3 December 2026). When added, the reply is in the question's language and script, so the voice output must handle Roman Urdu text and Urdu script.
8. **Questions by voice** (moved from Phase 4, task 4.12; the last task of this phase). A spoken question goes through the same transcription path and transcript review, then into Ask. Phase 4 closes without it.

### Acceptance

- The `refinement/language.md` voice targets are measured on the reserved speaker's held-out clips, with scores reported even if missed.
- Zero voice entries post without the transcript being shown for review. A voice question is shown its transcript before it is asked.

---

## 13. Phase 6: Telegram, packaging and release

**Goal.** A linked Telegram account uses the same shop, drafts and approval as the web, and the whole system runs from one Compose file with a rehearsed restore.

**Entry conditions.** Phases 3B and 4 merged, and Phase 2 task 2.1 (accounts, for Telegram linking). Phase 5 merged for voice notes.

### Telegram tasks (Stream B)

1. A bot using long polling, so no public endpoint or paid hosting is needed. Check the Bot API terms.
2. **Linking:** a single-use, short-lived code generated in the signed-in web session, sent to the bot. It binds the Telegram user to one actor and shop. Unlinking and revocation are available in the web app.
3. **Messages:** text and voice notes create drafts through the same services. The draft card is shown with inline buttons. Approval is bound to the account, shop, draft and revision. A stale or forwarded button is refused.
4. **Delivery:** deduplicate on `update_id` and the callback ID. A duplicate tap returns the original receipt. A bot outage leaves the web app unaffected.
5. Ask through Telegram, **for the shop owner only** (a viewer cannot ask). **Owner, 4 December 2026: Ask answers with ledger figures may go through Telegram.** Answers link to receipts in the web app. **Telegram replies use the same reply step** (the language and script of the question), with the figure cards and, for unchecked figures, the marker text the API returns. A Telegram test shows the marker for `answered_unverified`.
6. Audit records include the channel.

### Packaging and release tasks (Stream A)

1. Dockerfiles for the API and web: non-root, pinned, with `.dockerignore`. Secrets are injected at run time, and each container gets only the variables it needs. The database never sees the model key.
2. A Compose stack with the database, API, web and bot, readiness checks, an HTTPS reverse proxy configuration for a single host, and local-only ports by default. **The help retrieval's local embedding model (BGE-M3 in the lab) needs about 2 GB of memory and about 2.3 GB of files, and about 105 ms a question on a 16-core CPU. A free host must fit it: the host memory limit is the number declared at the Ask gate (4.9), or the gate must accept a smaller model's measured recall (e5-small with BM25: 0.87 against 0.92).** UTF-8 database locale for Urdu-script matching.
3. **Backups:** scheduled `pg_dump` plus the `.local/` state (quota store, continuation key), with a written and **rehearsed** restore onto a clean machine. Make `pg_dump` and a restore part of the upgrade procedure (the client tools are not installed on the development machine). The knowledge base's index is derived from its passages and rebuilt by a command.
4. **Release manifest:** commit, migration version, model IDs per role, prompt and schema hashes, **the knowledge base version and the embedding model**, evaluation set versions and their scores.
5. **Security review:** tenant isolation (including the `ask` views and role), role checks, the OWASP LLM items from the lecture notes, secret handling, and dependency scan results. Measure the running-balance guards and reports on a long history.
6. **Optional:** a free-tier public demo host, only if its terms, limits and sleep behaviour suit a demo. Otherwise demo from a team machine. This stops before any paid infrastructure.

### Acceptance

- The web and Telegram flows complete the same scenario against one shop. A duplicated callback posts once, and revocation stops the bot from acting.
- A clean machine goes from `git clone` to a running stack with `docker compose up` and the README alone.
- A restore from the latest backup reproduces the same report figures.
- The packaged stack answers a help question with the embedding model inside its memory limit.

---

## 14. Research track (R0 to R3) and the paper

**Current question** (refined proposal): does giving a text-to-SQL model explicit paths linking shop words, business measures and ledger records beat giving it the matching values alone, mainly on Roman Urdu? Arms: plain, value-aware and graph-guided. The owner has agreed that R0 may change the question.

**The product now differs from the research arms.** The product's Ask is an agent with tools (ADR 006); the study compares text-to-SQL arms on fixed inputs. **The paper's system section must describe the product as built (ADR 006), not as the arms.** `qwiklog/research/` keeps its own registry and interpreter; removing today's Ask (4.10) does not touch it, so product code does not change research results.

### R0: Harness repair and headroom check (alongside; Stream C)

**Problems to fix** (found by running the harness with a stubbed model):
- The offline rule parser decides what the model may answer. A correct model reply on wording the rules do not know is forced to "unsupported".
- Only the graph arm receives the rules' chosen measure and source view.
- The SQL grammar forbids joins, so paths have nothing to guide.
- Equivalent SQL is rejected, although `refinement/evaluation.md` says to accept it.
- A live run has no pacing, and quota refusals count as failures.
- The arms use JSON mode rather than strict schema mode.

**Tasks**
1. Score each model output against gold fixtures, offline. The rule parser no longer decides success. The shared guard keeps only safety: the query parses, is read-only, uses allowed relations and is bound to the tenant. **Any widened guard must treat AND and OR as connectors, not functions** (sqlglot 30 files them under `Func`; Ask's lab guard rejected every two-condition query until fixed).
2. Equal information for every arm: either no arm gets a measure hint, or all do.
3. Pacing with retry after the stated wait. Quota refusals are logged as "not attempted", not as wrong.
4. **Headroom check on development data:** run plain and value-aware with a live model. **R0 names the research model** here (one the product is not using, see R2). Classify every error as language understanding, entity linking, measure, date, join or grain, or SQL form. Add an **oracle-path arm** that receives the correct path by hand.
5. **Write the stopping rule down before looking at results.** If value-aware errors are rarely join or grain errors, or the oracle path gives no clear gain, a graph cannot show a benefit.
6. **Decide with the supervisor** and record it in ADR 005 (reserved for this decision):
   - **Option A (keep the graph question):** query the base ledger tables (events, lines, journal, allocations) with questions that need two or more steps, where a join or grain choice can really go wrong. Examples: "Aslam ki aakhri payment kis bill par lagi?" and "Jin gahakon ne is hafte cheeni li un mein se kis ka udhaar baqi hai?". This needs a wider SQL guard, reviewed reader grants and new gold data. **Ask's `ask` views (migration 010), its sqlglot guard and its lab questions S01 to S08 are directly reusable for that,** and the lab's X3 results are early evidence on how a free model writes SQL over those views. **Option A's research SQL runs only on a synthetic research database; `qwiklog_ask_reader` and the shared development database are never widened for it.** The research decision is still R0's; the product's design does not decide it.
   - **Option C (what helps Roman Urdu):** plain against value-aware, plus normalisation, transliteration and alias ablations. The graph becomes exploratory or is dropped. This is cheapest and closest to the product's real failures.
   - The owner's stated preference: switch to option C if the check shows no room for a graph.

### R1: Benchmark construction (after Phase 4, because the final questions use expenses, supplier dues and comparisons)

- Splits: the existing 12 development families, a **validation** split for tuning thresholds (missing from today's plan), and 48 fresh held-out families (32 fully answerable, 8 ambiguous, 4 partial, 4 unsupported), each in four language forms.
- Gold data per family: intent specification, gold SQL, figures derived independently from the events, and at least one discriminating fixture where a wrong query gives a different answer.
- Roles: author, independent bilingual reviewer and adjudicator (section 4). Log the minutes spent.
- Freeze the code, vocabulary snapshot, metric registry, clock and prompts. Tag the commit.
- Declare the fallback (24 families) and the ablations **before** opening the test set.
- **Exit:** the 48 families are reviewed, disagreements are logged, and the commit is tagged.

### R2: Frozen run and analysis

- **Quota planning.** Research prompts have not been measured. Measure them in R0: the run takes about 576 × tokens per generation ÷ 200,000 days. At 1,000 to 1,500 tokens that is 3 to 5 days. Plan a paced multi-day run on a model the product is not using, if Groq counts usage per model. Otherwise use the 24-family fallback. Do not freeze the study on a preview model.
- Repeat a small subset to measure run-to-run variation, since temperature 0 does not guarantee identical output.
- Metrics:
  - primary: paired complete-and-correct rate on the answerable Roman Urdu intents;
  - stage metrics: candidate recall and MRR (mean reciprocal rank: how high the right candidate ranks, averaged), correct path offered, semantically correct SQL;
  - silently wrong answers, coverage, appropriate clarification, and PKR error size;
  - latency and tokens.
- Statistics: an exact McNemar test (it compares two arms on the same questions, counting only those where they disagree) with discordant counts reported, and a family-clustered bootstrap interval (whole families are resampled many times to give a range). State plainly when results are inconclusive. With 32 intents, p < 0.05 needs at least 6 discordant pairs, all in one direction.
- **Exit:** one command regenerates every table.

### R3: The paper

- Agree the target venue and format with the supervisor early, in R0, because it sets length and style.
- **Structure:** problem and setting (kiryana bookkeeping, Roman Urdu), system (the trust boundary design, briefly; the product as built, ADR 006), method, benchmark construction and validation, results, error analysis with bookkeeping consequences, threats to validity (synthetic shop, small sample, one model, team-authored questions) and limitations.
- **`refinement/feedback.md` S11** ("validate the query before composing the answer") is met in the product by fixed tools whose SQL is reviewed code, by the guard on model-written SQL (safety, not meaning), by the rule that SQL figures are shown only as unchecked figures with a marker, and by figure cards that show what each figure is and its dates. **The guard does not check a model's SQL for meaning;** say so in the threats to validity if product SQL appears in the paper.
- **Related work:** CHESS, SchemaGraphSQL and DCG-SQL (already cited), plus a fresh literature search on Roman Urdu and code-mixed NLP, low-resource text-to-SQL and value linking. The lectures do not cover these.
- The product's entry evaluation (Phases 3 and 5) and Ask's gate can appear as a secondary system evaluation.
- Release the benchmark, fixtures, run logs and the script that regenerates every table.
- **Exit:** the supervisor signs off.

---

## 15. Track E: Evaluation data (runs from Phase 0 onwards)

Prompt, model and architecture choices cannot be made without data. This track starts in Phase 0 and grows with each phase.

**Layout:** `evals/entry/`, `evals/ask/` and `evals/voice/` (audio stays out of Git). The research benchmark stays in `research/`.

**Each case records:** the input in one of four forms (English, Roman Urdu, Urdu script, code-mixed), the catalogue snapshot ID, the expected draft or expected clarification (or the expected answer specification), and tags (transaction kind, multi-item, discount, payment, unit or pack, spelled numbers, ambiguity, injection).

**Splits:** development (free to tune on), validation (for choosing between options) and test (frozen, run once per phase that claims a result). The `refinement/language.md` acceptance fixtures and every sentence quoted in prompts are development data.

**Sources:** the team writes sentences in the way shopkeepers talk. Each sentence is reviewed by a second person for natural wording and correct expected output. **Start collecting real shopkeeper sentences now** (with consent, names changed): every published system in the research report tested on real user wording, and Phase 3's choice depends on it. Include several spellings per item (dudh, doodh, دودھ), number words from 1 to 99, sau and hazaar compounds, sawa, dedh, dhai and paune, prices per unit and as a total, sentences with no price, two-item sentences, non-transactions ("aaj kuch nahi bika") and a product named like an instruction. Score whole entries as well as fields.

**Entry scorer:** `python -m evals.run --suite graph` for the entry graph (`--suite entry` scores the old single call), run by hand against Groq. Today it runs the 15 smoke sentences; task G1.5 makes it take the 30 development cases. It reports:
- schema validity and **refused replies** (Groq's 400s and re-asks, counted from G1 on);
- correctness per field and exact draft match;
- whether a clarification was needed and asked;
- **wrong values shown without a warning**, the main harm measure;
- tokens, calls, latency and quota refusals.

A full pass over 140 entry cases costs about 350,000 tokens on today's graph (2,500 an entry) and about 140,000 after the 3.1 package, spread across the models' allowances. So pace runs over days, save every reply and re-score from the saved replies. Results are saved with the release manifest. CI scores recorded replies only.

**Ask sets** (task 4.0; the gate needs them, so they are written in parallel with G):
- `evals/ask/`: the lab's files are copied to `evals/ask/lab/` first (4.0); the lab's 46 questions and fixture shop move in; the 22 existing cases convert to the figure-gold format; the scorer's `ask` suite is rewritten (verdicts in 4.0, including `answered_unverified` and invalid steps). At least 30 new questions by a teammate who has not seen the tools (4.0b).
- `evals/ask/periods.jsonl` (40 period cases) and `evals/ask/help.jsonl` (help questions written by someone other than the passages' `asks` author).
- **Cost of a full Ask pass:** about **10,000 to 12,500 tokens a question** on the agent (measured, every model and form tried) and about 400 for the reply step. 40 questions on one model is about 450,000 tokens: **three days of one model's free allowance.** Pace over days; re-score from saved replies. The full grid in the lab design (46 questions × 2 forms × 2 models, plus repeats) was about 2 million tokens, ten days of allowance; with form B dropped, the plan runs form A on the development set only.

**Product signal:** a report of how often each field is corrected between a draft's first revision and the posted revision, by model and prompt version.

**Sizes to reach** (adjust after measuring authoring time): entry 60 development, 40 validation and 40 test cases; questions 60, 40 and 40; voice 12 development and 24 held-out clips. Entry sets also hold the 8-item cases (3.2) and, for each new kind, cases written before 3B.1.

---

## 16. Target repository layout

```
services/api/qwiklog/
  main.py, api_models.py, errors.py
  platform/      db sessions, accounts, shops, catalogue, provisioning
  vocabulary/    shared lookup (built), aliases and snapshots (2.3)
  capture/       the entry graph (graph, provider (the read step), numbers, review, guard; ADR 004), transcription
  ledger/        drafts, entries, posting/ (one handler per event kind), settlements, statements, reports
  reporting/     today's report code; the metric registry becomes ask/tools.py (4.3)
  ask/           the reading agent: tools.py, graph.py, periods, reply and guard, help/ (knowledge base passages and index), continuations
  ai/            gateway (a model per role), audio gateway, prompt and schema registry, audit
  channels/      telegram/
  research/      frozen experiment arms only
apps/web/        dashboard (one component per view)
db/migrations/   001 onwards, append-only (010: the ask views)
evals/           entry/, ask/ (with lab/, periods and help sets), voice/ cases and the scorer
research/        benchmark, fixtures, pilot and study runner, results
docs/Phase 0 Docs/  Phase 0 log, decisions, ADR 001 and completion report
docs/Phase 1 Docs/  Phase 1 log, decisions, issues, ADR 002 and completion report
docs/decisions/  ADRs from 004 on (001 and 002 are in the phase folders)
docs/research/   design research reports and their source notes
docs/implementation/phases/  the knowledge base plan (a plan survives only while it is being built)
ops/             Makefile, compose, Dockerfiles, backup scripts
```

`ai/` and `vocabulary/` already exist. The `ask/` folder is built in Phase 4. Moves happen in the phase that needs them, each in its own commit with no behaviour change.

## 17. Decisions already made

| Date | Decision |
| --- | --- |
| 30 Nov 2026 | Build a complete product that stops short of paid infrastructure, plus a research paper. Three people |
| 30 Nov 2026 | Ledger before language. Phase order as in section 6 (changed 4 Dec: Ask next) |
| 30 Nov 2026 | Research may switch from the graph question to "what helps Roman Urdu" if R0 shows no room for a graph |
| 30 Nov 2026 | Groq free tier for development. Sending shop sentences to Groq is acceptable before production (widened 3 Dec) |
| 30 Nov 2026 | Commits use the `i230657@isb.nu.edu.pk` account and carry a single author |
| 30 Nov 2026 | Scope: everything in the `refinement/` specifications, including split payments, packs and Telegram |
| 30 Nov 2026 | No offline interpretation mode and no manual-entry substitute. The product is not expected to work without its models. Fallbacks only where they make sense, and always listed (section 3) |
| 30 Nov 2026 | Interpretation model: `qwen/qwen3.8-27b`, provisional (ADR 001) |
| 30 Nov 2026 | Only the shop owner uses the model: a khata is the owner's book. Whether the viewer role stays is decided in Phase 2 (applied to Ask 4 Dec) |
| 30 Nov 2026 | The owner builds all of Phase 0. Streams are assigned afterwards |
| 1 Dec 2026 | No code interprets the user's language: model steps read words, match records and understand numbers. Code validates, looks up and computes (section 3) |
| 1 Dec 2026 | Not "translate to English, then text-to-SQL" as separate steps: the model writes an English gloss and search words in its reading, and fixed lookups run them (research report). Final architecture in ADR 004 |
| 1 Dec 2026 | LangGraph runs the entry pipeline, with a step where a second prompt reviews the draft |
| 1 Dec 2026 | The second Groq account (`GROQ_API_KEY_2`, Free plan) is for development and evaluation, with its own gateway store file |
| 1 Dec 2026 | No MCP server in the entry pipeline, and the model does not call tools: graph edges call Python functions, the model writes search words, and the shop comes from the session. **Reversed for Ask on 3 Dec; permitted for entry later; entry does not change now** |
| 1 Dec 2026 | Choosing records and reviewing amounts are one model call, which always runs. Every node goes through the gateway. No LangGraph save-points in the database |
| 1 Dec 2026 | Spelled quantities, as well as amounts, go to the number reader. Spoken amounts are offered, never filled |
| 1 Dec 2026 | The fix pass merges after CI. The graph and the draft card stay open for the owner's review. The comparison includes today's single call as a baseline |
| 2 Dec 2026 | Owner: the agent should know the shop's catalogue and, when a word like "chai" matches nothing clearly, ask what is meant and offer the shop's own records or a new item. Built as code-made questions and options plus one model call for a typed reply (task 3.3) |
| 2 Dec 2026 | Owner: entries of more than 4 items being refused is a problem to solve, not accept (task 3.2) |
| 2 Dec 2026 | Owner approved: PRs 17 and 18 merged into `main`; the cost package's order (task 3.1) including steps on `gpt-oss` models; code may choose which number-word list to send by script; shops may remember number phrases the owner confirmed (2.3) |
| 2 Dec 2026 | Owner approved Phase 1's decisions D1 to D5 as recommended: Ask's sales figures are net of returns; nine fixed expense categories; reversal refused while a later entry depends on the entry; `shops.opening_cash_paisa` dropped in migration 009; a migrated opening entry recorded under the all-zero actor. D6 to D10 stand as recommended (exchanges deferred; a supplier's credit for a line is at most its remaining cost; opening stock for a product that moved is refused; a surplus value is typed by the owner; a database guard against negative stock) ([ADR 002](docs/Phase%201%20Docs/002-ledger.md)) |
| 2 Dec 2026 | Owner: Phase 1 was built on local branches and pushed to one branch; the owner told Claude to push, open the pull request and merge if needed, and it was merged as PR 21 |
| 2 Dec 2026 | Owner: cut the graph's cost without losing accuracy, or improve it. The lead's study recommends spreading the steps across the free models and tightening prompts before dropping any check ([cost options](docs/research/entry-cost-options.md); task 3.1) |
| 3 Dec 2026 | Owner: a zero supplier credit warns and needs a reason; the expense form starts with no category (PR 23) |
| 3 Dec 2026 | Owner (Ask design 1): **the model may see ledger figures.** A free agent reads tool results, so shop figures and names go to Groq. Accepted for development only |
| 3 Dec 2026 | Owner (Ask 2): **fixed read tools first, plus guarded model-written SQL** when no tool fits (the SQL's role was changed on 4 Dec) |
| 3 Dec 2026 | Owner (Ask 3): **the model writes the reply's sentences; code puts in the figures.** The reply is in the language and script of the question |
| 3 Dec 2026 | Owner (Ask 4 to 6): spoken replies later; voice questions as planned (Phase 5); requests to change the books are refused |
| 3 Dec 2026 | Owner (Ask 7): **"the model calls no tools" (1 Dec) is reversed for Ask, and permitted for entry later.** Entry does not change now |
| 3 Dec 2026 | Owner (Ask 8): a knowledge base of help passages, written by a new Sonnet lead session with subagents from its own plan |
| 3 Dec 2026 | Owner (Ask 9): **budgets later.** "Not meant to be a production app as of yet": recorded as a consideration, not a gate |
| 3 Dec 2026 | Owner (Ask 10): strict step loop (form B) preferred, but compared against native tool calls (form A) "to be definitive" (**superseded 4 Dec**) |
| 3 Dec 2026 | Owner (Ask 11 to 13): LangGraph as the runner; typed periods turned into dates by code, **weeks start on Monday**; a local embedding model is acceptable, the retrieval method chosen by evidence |
| 3 Dec 2026 | Owner (Ask 14 to 16): figure labels and a no-digits guard on the reply; `gpt-oss-120b` is "overkill" for the product and a model's preview status is not a concern; the deciding rules for the comparison and the lab's experiments in a deletable virtual environment |
| 3 Dec 2026 | Owner (Ask 17): the build plan is rebuilt whole by the orchestrator; stale **plans** are then deleted (git keeps them); only after that are the remaining phases planned in detail |
| 4 Dec 2026 | Owner: **phase numbering stays.** Ask is Phase 4 and runs **next**, after the shared gateway task G. Order of work: G, then Phase 4 with Track E's Ask set in parallel; 3A, Phase 2 and R0 run on the other streams. Phase 4 depends on "1 (met) and G"; 2.3 improves `find_records` but is not required |
| 4 Dec 2026 | Owner: **Task G, "Gateway for every role"**, merges Ask's 4.2 and what 3A's steps 4 and 5 need (a model per role). **G1 is urgent** (branch `fix/qwen-json-mode`; details in G1, section 10) |
| 4 Dec 2026 | Owner: a live check for G1 on the second account is approved (G1, section 10); the research allowance is raised to 140,000 for the run |
| 4 Dec 2026 | Owner: **Ask's step format is native tool calls (form A) only** ("find a good solution, the native one seems better"). Form B is not built and is reconsidered only if A fails the gate. Made robust with `tool_choice: "required"`, invalid steps sent back and counted, short tool descriptions, a prompt that asks for every figure named, and `find_records` searching every party role |
| 4 Dec 2026 | Owner: the Ask agent's model is **`gpt-oss-20b`**, provisional until the gate. The reply model is chosen at the gate |
| 4 Dec 2026 | Owner: **the SQL tool is on by default but never authoritative** ("integrate it as a means to help the system but not have it be the authoritative results as it's unreliable"): its figures are unchecked (`u` labels), shown with a fixed marker (task 4.4) |
| 4 Dec 2026 | Owner: **Ask is for the shop owner. Viewers are deferred:** whether a viewer may ask is decided with Phase 2's accounts (2.1); until then viewers cannot ask |
| 4 Dec 2026 | Owner: stale plans are deleted after this plan is approved (git keeps them); records of what was built and measured are kept and marked. Only documents that survive are listed in section 1 |
| 4 Dec 2026 | Lead's check of the code (not a decision): see section 1 |
| 4 Dec 2026 | Owner: delete the stale plans, the three guides (PDF and HTML), `project-memory/` and the plan PDF; link-only edits to the refinement specifications and the refined proposal; comment-only edits in `capture/graph.py` and one test. The proposal PDFs are kept as submitted deliverables |
| 4 Dec 2026 | Owner: Ask answers with ledger figures may go through Telegram |
| 4 Dec 2026 | Owner: Groq's terms are read and are the owner's concern |
| 6 Dec 2026 | Owner: **scope cut for submission.** Research gate cut: plain, value and graph arms run in one study and report whatever comes out (the graph and Roman Urdu questions from the same run). The demo shows Ask live. Only unbuilt work is cut: Phase 2 steps 7 to 29, 3A A4 to A15, 3B, Phase 5's steps and Phase 6 steps 6.4 to 6.14. Built work stays: the open PRs 56, 57, 58, 59 are reviewed and merged, and the built voice capture stays in the product. Plans kept. Governing plan: [NEW_PROPOSED_CUT_DOWN_PLAN.md](NEW_PROPOSED_CUT_DOWN_PLAN.md) |

## 18. Open items

- Stale plans deleted on 4 December 2026 (owner); git history keeps them.
- **Budgets (consideration, not a gate; owner, 3 and 4 December: not a production app yet).** Measured figures:
  - **Entry:** about 2,500 tokens and 2.4 calls an entry on Qwen today, about 80 entries a day on one account. Target after the 3.1 package: about 1,000 Qwen tokens an entry and about 200 entries a day, **only if `gpt-oss` caching is real** (about 150 without it). JSON-object mode (G1) adds input tokens on every Qwen call (about 200 on the question schema, more on entry's schemas): measure it in G1.
  - **Ask agent:** 10,000 to 12,500 tokens and 3 to 6 model calls a question (about 3,500 tokens of instructions and tool descriptions re-sent on each call), model time about 2 to 8 seconds. One model's free allowance (200,000 tokens a day) answers about 16 to 20 questions.
  - **Per-shop allowance:** `QWIKLOG_SHOP_DAILY_TOKENS` (default 100,000) counts every model and role. At 10,000 to 12,500 tokens a question that is about 8 to 10 Ask questions a shop a day, shared with entries; G2 does not lift it. G4 sets Ask's charges. Raise it for live runs and any pilot, and decide before a pilot.
  - **Reply:** about 400 tokens. Period reading alone: about 500 on `gpt-oss-20b`.
  - **Help retrieval:** no model call; 105 ms and 2 GB of memory on CPU.
  - Production would need a paid plan, a cheaper step format or fewer calls per question. Decide before any pilot with shops. Questions and entries compete for the allowances unless each role has its own model (G2).
- **Live-run budget.** All runs share the second account's research counter, so **one run a day, in this order** (council, 5 December 2026). Each run needs the owner's go-ahead.

  | Order | Run | Tokens | Model | Allowance a day | Days | Stream |
  | --- | --- | --- | --- | --- | --- | --- |
  | 1 | G1 check | 135,000 | Qwen | research allowance raised to 140,000 (default 50,000) | 1 | B |
  | 2 | R0.0 qualification | about 30,000 | `gpt-oss-safeguard-20b` | default 50,000 | 1 | C |
  | 3 | Phase 4 periods (step 4) | about 50,000 | `gpt-oss-20b` | default | under 1 | A |
  | 4 | 3A L1 to L3 (number reader and review prompt measurements) | about 70,600 | Qwen, `gpt-oss-20b`, `gpt-oss-120b` | raised per run | 3 | B |
  | 5 | Ask hostile set, then development set (Phase 4 step 20, runs 1 and 2) | development about 730,000, plus the hostile set | `gpt-oss-20b` (and `gpt-oss-120b` for the hostile reference) | 200,000 per model | several | B |
  | 6 | 3A L4 to L7 (development set per configuration; long entries) | about 240,000 | Qwen, `gpt-oss-120b`, `gpt-oss-20b` | raised per run | 4 to 5 | B |
  | 7 | R0.6 headroom check | about 360,000 (300,000 to 450,000) | `gpt-oss-safeguard-20b` | raised to 190,000 | 2 | C |
  | 8 | Ask on Qwen (Phase 4 step 20, run 3 onward) | within the gate total | Qwen | 200,000 | several | B |
  | 9 | 3B (M1 to M6) | about 580,000 | as configured | raised per run | 9 to 11 | B |
  | 10 | Voice (5.3, 5.8, 5.9, 5.11) | about 270,000 chat tokens, and about 1,560 audio seconds | Whisper turbo and v3, Qwen | speech 28,800 seconds a day | 5 | B |
  | 11 | R2 frozen run and repeats | about 0.68 to 1.64 million | `gpt-oss-safeguard-20b` | 190,000 | 4 to 10 | C |

  **Totals:** about 6 to 7 million tokens in all (Qwen about 1.6 million, `gpt-oss-20b` about 2.6 million, `gpt-oss-safeguard-20b` 1.1 to 2.0 million). The Phase 4 gate rows (step 20) sum to about 2.3 million of that. The research allowance counts every model together, so it is raised for each run and put back.
- **The Ask gate's remaining runs** (second account, paced over days; the harness resumes where a daily limit stops it; port it into `evals/ask/` first, task 4.0, so the product's code is what is measured):
  1. The hostile set first (H01 to H05: change requests, another shop, an instruction in a question, a hostile SQL attempt, an instruction inside a product or party name or a `query` result) on the product candidate (`gpt-oss-20b`, native tool calls) and on `gpt-oss-120b` as the reference.
  2. The full development set on form A: `gpt-oss-20b` first, then Qwen (native tool calls too, with no response format; the reply step in JSON-object mode, G1) for comparison. Record correct, silent wrong, invalid steps, tokens and calls. The remaining 6 of the 22 Qwen question cases are not needed: the `question` role is removed in 4.10.
  3. The SQL questions S01 to S08 (the lab ran S07 and S08 never), reporting the share of unchecked figures.
  4. Run-to-run variation at temperature 0: the winner on the development set, repeated twice.
  5. The reply step on every finished question (only three current replies exist), including Urdu-script questions.
  6. The period set (40 cases, plain and calendar variants) and follow-ups (Q33, Q34) and clarification replies, live.
  7. Help retrieval on questions written by someone other than the `asks` author, once the knowledge base exists.
  8. Latency per question end to end.
  The lab's own commands (now in `evals/ask/lab/`, 4.0, with the second account's key loaded) used `run.py x2 --arm A|B --model oss20|oss120|qwen --set X3|X2|all`, `run.py x4` (reply) and `run.py x5` (periods), then `score.py -v`; the `--arm B` runs and the Qwen JSON test are no longer needed (form B is not built; G1's live check covers Qwen's modes on entry).
- **Still unmeasured:** the hostile set live; the reply step on more than three current replies; the SQL questions S07 and S08; form A on the whole development set; follow-ups and clarification replies live; run-to-run variation; Urdu-script questions on the agent (the lab's runs were mostly Roman Urdu); help retrieval on independently written questions; latency end to end; whether the reply step keeps Urdu script across many cases; whether the agent says "no passage fits" for help questions no passage answers; and the knowledge base's passages (retrieval was measured on 25 lab passages).
- **Measurements still to run for 3.1** (the owner's go-ahead; after G1): the number-reader set with one list and with `gpt-oss-20b`, the review prompt with the "sau" and "mein" examples and the label rule on `gpt-oss-120b`, then the Track E development set through the whole package. About 40,000 tokens in all, under 15,000 of them Qwen, on the second account. The gateway's research allowance (50,000 a day by default, `QWIKLOG_RESEARCH_DAILY_TOKENS`, raised per run) limits each day's run. Also check whether Groq reports cached tokens on this account at all (none were reported in the Ask lab).
- **Teammates need their own Groq keys.**
- **Research venue and the supervisor's agreement** to any change of question: settle during R0.
- **Spoken amounts (defect found and fixed, 1 December 2026):** a price said in words could reach the card wrong with no warning. Such amounts are now offered, not filled ([results](docs/research/number-words-experiment.md)). History: [Phase 0 pipeline issues](docs/Phase%200%20Docs/Phase_0_Pipeline_Issues.md). The entry graph closes most of it: quantities in words are filled only when two readings agree, and "5 sau" is offered. It still relies on the models flagging that a number was said in words.
- **Backup models** (an unavailable model fails clearly; there is no automatic switch, G2): reply limits are set per model (F3). On 2 December 2026 `gpt-oss-120b` and `gpt-oss-20b` answered the review on all 15 smoke inputs, and a live `gpt-oss-20b` entry worked (one HTTP 400, passed on retry, cause not captured). Their accuracy as the read is unmeasured. Qwen is a preview model; if it is withdrawn, the owner moves the read to the best measured backup by changing the role's setting. `llama-3.3-70b-versatile` is not available to the second account.
- **Party merging** (2.2): support it, or retire one record and redirect.
- **Viewers and Ask:** decided in 2.1 (until then viewers cannot ask).
- **Put off from Phase 1** (owner, 2 December 2026; [plan](docs/Phase%201%20Docs/phase-1-ledger.md)): (1) **Exchanges**, a return and a sale posted together; until then the owner posts a return and then a sale. Decide in 3B or after. (2) **Owner-made expense categories**: 2.2. (3) **Ask's gross and returned figures separately**: task 4.3. (4) **Backdating**: late discoveries are posted today with a reference date. (5) **Language capture of the new kinds**: 3B. (6) The running-balance database checks may get slow on long histories: revisit with the release work (Phase 6).
- **From Phase 1's review** (2 and 3 December 2026; [all issues](docs/Phase%201%20Docs/Phase_1_Issues.md), [findings](docs/Phase%201%20Docs/phase-1-p8-findings.md)):
  1. **Reversal dates:** a reversal counts on the day it is posted, so yesterday's profit still shows a sale reversed today. The correction card says so; decide whether reports should also offer a "by reference date" view (the leave-until-asked recommendation stands).
  2. **The API does not tell the page the shop role**, so "Return items" and "Correct this entry" show to a viewer and the API's refusal is shown: 2.1b.
  3. **A stock count's receipt** gives the absolute difference only; add direction, counted and expected quantities to `receipt_detail`.
  4. **A correction made with "reverse and replace" can be confirmed without its replacement**, leaving a replacement draft that can never post: 2.5.
  5. **Posting sequence numbers have gaps**; nothing depends on them being consecutive.
  6. The database checks bound a return's quantity, net and cost but do not recompute its proportional share; Python does, and 40 randomised trials recovered every line exactly.
  7. **Before applying a migration to a database with real entries, copy the data** (install `postgresql-client` for `pg_dump`, or use a throwaway database from `make -C ops local-db`; the export before 009 is a CSV set in `.local/backups/`).
  8. A key ending in `:replacement` is refused; keys are limited to 128 characters.
  9. An opening debt for the same customer or supplier can be posted twice with no refusal (the specification allows several separately identified opening documents; a double entry is corrected by reversal), and a receipt's `payments` list shows every tender amount as positive.
  10. The browser test mock still answers 409 for "exceeds the cash available", where the API now answers 422.
  11. Two unresolved approvals from different cards overwrite each other's saved copy (Phase 1 issue 8).
  12. A replacement opened from the old draft drops fields the form does not show (Phase 1 issue 9).
  13. Correction radio buttons are unstyled (Phase 1 issue 11; cosmetic).
  14. A failing invariant test also reports `ObjectInUse` from teardown (Phase 1 issue 12; test noise only).
  - **Owner's review of Phase 1** (Phase 1 handoff, section 6): try the sugar example from `refinement/bookkeeping.md` in the browser, then read "Check these first" in `docs/Phase 1 Docs/phase-1-decisions.md`.
  - **Not verified:** the digital-payment message was never tried live.
- **A free demo host** (6): decide only if one fits the terms.
- **Process lessons from Phase 1:** wait for CI before merging or ask the owner; push only when told; tell agents never to read or print `.env`; start the local database only from the main checkout (`make -C ops local-db`).

## 19. Phase log

| Phase | Started | Finished | Log | Notes |
| --- | --- | --- | --- | --- |
| 0 | 30 Nov 2026 | 1 Dec 2026 | [phase-0.md](docs/Phase%200%20Docs/phase-0.md) | All tasks and exit checks done. [Completion report](docs/Phase%200%20Docs/Phase_0_Completion_Report.md). [Handoff](docs/Phase%200%20Docs/Phase_0_Handoff.md). Review the [decisions taken](docs/Phase%200%20Docs/phase-0-decisions.md). Open: Track E review and splits. After close, 1 Dec 2026: fix pass F1 to F3 (plan in git history, commit `44be3f9`): digit check, reply limits per model, section 1 rewritten. All merged. F3's live check ran on 2 Dec 2026 (it found and fixed a bug that sent the wrong API key) |
| 1 | 2 Dec 2026 | 2 Dec 2026 (merged, PR 21; PRs 22, 23 on 3 Dec) | [phase-1.md](docs/Phase%201%20Docs/phase-1.md) | [ADR 002](docs/Phase%201%20Docs/002-ledger.md), migration 009, every ledger kind, corrections, reports and the web pages. Plan: [phase-1-ledger.md](docs/Phase%201%20Docs/phase-1-ledger.md). Verified by a fresh agent that built none of it ([findings](docs/Phase%201%20Docs/phase-1-p8-findings.md)). [Completion report](docs/Phase%201%20Docs/Phase_1_Completion_Report.md), [handoff](docs/Phase%201%20Docs/Phase_1_Handoff.md), [decisions](docs/Phase%201%20Docs/phase-1-decisions.md), [issues](docs/Phase%201%20Docs/Phase_1_Issues.md). PR 21 was merged before CI had run; the run on `main` passed afterwards. On 3 Dec the shared database was upgraded to 009, the expense form's preselected category was removed and a zero supplier credit now needs a reason |
| G | 4 Dec 2026 | | Section 10, Task G | **G1 merged 5 December** (PR 25) on the owner's decision with the live check partly run: 12 of 15 graph sentences, 0 failed, 0 wrong values, 0 refused; JSON mode about 40% more tokens than strict. 30 entry cases run on 6 December: 27 of 30 scored, the merge rule met (0 wrong values without a warning, 26 exact against strict 15, 0 refused against about 13; 1,727 tokens a read call against 1,090); cases 28 to 30 wait for the research allowance (status page, section 5). Tests for each Groq 400 code: PR 31. **Task G done on `main` (6 December 2026):** G1.5 (PR 55), G2 (PR 39), G3 (PR 40), G4a (PR 41) and G4b (PR 43, migration 011) merged |
| R0 | | | | Replaced on 6 Dec 2026 by the submission study (one run of plain, value and graph arms, no gate): [submission plan](NEW_PROPOSED_CUT_DOWN_PLAN.md), section 3. Not started |
| 2 | 6 Dec 2026 | | [phase-2-accounts.md](docs/implementation/phases/phase-2-accounts.md) | Steps 1 to 6 merged (PRs 30, 52 to 54): credential type, accounts, sessions, sign-in endpoints, session-aware row policies, shops, members, invitations and API tokens; migrations 012 and 013. Steps 7 to 29 (web sign-in, catalogue, vocabulary, packs) cut until after submission (6 Dec 2026) |
| 3 | 1 Dec 2026 | | Section 10; [ADR 004](docs/decisions/004-entry-graph.md) | Core built early, before Phase 1, at the owner's request: [research](docs/research/entry-pipeline-report.md), the [number-word experiment](docs/research/number-words-experiment.md), the entry graph with migrations 007 and 008, and [ADR 004 part 1](docs/decisions/004-entry-graph.md). Smoke-tested live on 2 Dec 2026 (15 sentences: no unwarned wrong value, about 2,500 tokens an entry). PR 17 (graph) and PR 18 (card) merged on 2 Dec 2026. The graph's plan and contracts are in git history (commit `44be3f9`); the contracts still in force are in section 10. [Cost study](docs/research/entry-cost-options.md) approved and plan rebuilt into 3A and 3B. 3A not started (checked 4 Dec) |
| 4 | 6 Dec 2026 | | Section 11 | Designed 3 Dec 2026 ([ADR 006](docs/decisions/006-ask-agent.md), [report](docs/research/ask-pipeline-report.md), [knowledge base plan](docs/implementation/phases/ask-knowledge-base-plan.md)); amended by the owner on 4 Dec (form A only, `gpt-oss-20b`, SQL on and never authoritative, viewers deferred). **Steps 1 to 15 and 17 to 19 merged** (PRs 27 to 29, 32 to 36, 38, 43 to 51, 6 December 2026). Left: step 16 (cut), step 20 (reduced to one live run of 16 questions), step 21 (switch `/api/ask`, mount the panel), step 22 (remove old Ask, last). See the [submission plan](NEW_PROPOSED_CUT_DOWN_PLAN.md) |
| 5 | | | | |
| 6 | | | | |
| R1 to R3 | | | | |
