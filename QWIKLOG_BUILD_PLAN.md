# Qwiklog build plan

The working agenda for building Qwiklog into a complete product and writing its research paper, phase by phase. Agreed with the repository owner on 30 November 2026. Rebuilt on 2 December 2026 from what Phase 0 and the entry graph achieved.

**How to use it.** Read sections 1 to 6, then the section of the phase you are starting. Agree that phase's detailed task list with the owner before writing code. When it finishes, tick its exit checks and record it in the phase log (section 19). Section numbers stay fixed, because other documents point at them (section 3 holds the fallback register; section 19 the log).

---

## 1. Where we are

Written on 2 December 2026. Where this and the code differ, check the code.

### Done

| Work | State | Where it is recorded |
| --- | --- | --- |
| **Phase 0:** foundations and safety net (CI, audit store, gateway allowances, no offline mode, kept partial entries, lost-approval recovery) | Merged into `main`, every exit check run | [Phase 0 docs](docs/Phase%200%20Docs/), starting with the handoff |
| **Fix pass F1 to F3:** a number checked against every number in its quote, reply limits per model, an API-key bug found by the live check | Merged into `main` (`4ac8c88`) | [Plan](docs/implementation/phases/entry-graph-and-fix-pass.md) |
| **Phase 3's core, built early: the entry graph.** read (model) → lookup (code) → numbers (model, when a number is said in words) → review (model) → guard (code), with every step recorded (migration 007) and similar-name search (migration 008) | Built, smoke-tested live and **merged into `main` on 2 December 2026** (PR 17, the graph, and PR 18, the draft card), after CI and the owner's go-ahead | [ADR 004 part 1](docs/decisions/004-entry-graph.md) |
| **Cost study:** where the graph's tokens go and how to cut them | Measured probe, options ranked | [Entry cost options](docs/research/entry-cost-options.md) |
| **Phase 1:** ledger completion. Opening balances, bank and wallet tenders, expenses, sales and supplier returns, stock counts, corrections by reversal and replacement, reports, and the web pages for them (migration 009) | **Built and merged into `main` on 2 December 2026** (PR 21, `158c5b8`). Specification fixtures, the invariant test and the full gate pass locally. CI had not started when it was merged; the runs came late and the one on `main` (`811d2b5`) passed. **The shared local `qwiklog` database is still at migration 006: 007, 008 and 009 are not applied** (a data export was taken first; 009 drops `shops.opening_cash_paisa`) | [Phase 1 docs](docs/Phase%201%20Docs/), starting with the [handoff](docs/Phase%201%20Docs/Phase_1_Handoff.md) |

No person other than the lead has reviewed any of it.

### What works on `main` now

- Typed sale and purchase drafts with review and approval, moving-average stock and cost, cash and credit, customer receipts and supplier payments, party statements and tenant isolation.
- Nothing said in words is filled in as money: the card offers the value ("Use PKR 55") and the owner taps it. A quantity in words is filled only when two readings agree and the review does not differ.
- When more than one record could be meant, the card offers them. "dudh" finds Milk and "chai" offers both teas. The whole catalogue is in a list, with a link to add a missing product.
- Every step of every entry can be reconstructed from PostgreSQL.
- Ask answers four measures: stock, quantity sold, net sales and customer receivable.
- `qwen/qwen3.8-27b` (a Groq preview model) reads through a quota gateway with per-shop, per-person and research allowances. There is no offline mode.
- 510 backend tests pass. The new card's 20 browser tests pass against a mocked API only; it has not yet been run against the real backend (task 3.4).

**On `main` since 2 December 2026 (PR 21):** every operation in `refinement/bookkeeping.md` posts and reconciles, and a wrong entry can be corrected.

- Opening stock, tender balances and old customer and supplier debts; sales and purchases split across cash, bank and wallet; paid expenses in nine fixed categories; sales returns (resalable or damaged, credit first, then refund) and supplier returns; stock counts; reversal with an optional replacement, approved once.
- Reports: profit, each tender's book, stock value, trial balance, and all entries, paged. Every figure opens the entries behind it. Ask's net sales and quantity sold are net of returns.
- Database checks for every kind and a guard against negative tenders and stock, so no writer can post wrong books.
- 950 backend tests, 12 web unit tests and 42 browser tests (15 of them against the real backend). The specification's sugar, refund, correction and milk fixtures pass through HTTP, and a seeded invariant test (6 seeds, 60 operations each, all kinds) holds.

### Measured (15 live sentences, 2 December 2026; a smoke test, not an accuracy figure)

| | Single call (`main`) | Entry graph |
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
| 1 | **Cost.** About 2,500 tokens an entry: the number reader alone is 1,900, almost all of it its lists of number words, and every step runs in Qwen's daily allowance while the other models' allowances sit unused | A busy shop would run out by mid-afternoon | Task 3.1. The [cost study](docs/research/entry-cost-options.md) shows a way to about 200 entries a day without dropping a check |
| 2 | **Long entries are refused.** More than 4 items is refused with "split it", because Qwen may write only 1,000 tokens a minute and the read and the review both write | A supplier delivery of 6 items | Task 3.2: about 8 items once the review moves; chunks above that |
| 3 | **An entry can fail on a record label.** The review sometimes writes a record's name ("Milk") instead of its label ("p1"), and the guard then fails the whole entry | Seen in a replay of smoke-08 on Qwen | Task 3.1: the schema lists the allowed labels |
| 4 | **No question in words.** When nothing matches ("chai" in a shop that sells "Lipton Yellow Label"), the owner gets a list, not a question | | Task 3.3 |
| 5 | **Spoken numbers still rely on the models** flagging that a number was said in words. Nothing in code backs that up, by design (section 3) | "1 doodh 5 sau ka" quoted as just "5", read as 5, and the review agreeing: PKR 5 would be filled | Track E measures how often; option 6 of the cost study would make repeated phrases owner-confirmed |
| 6 | **Urdu-script fuzzy matching** works only on a UTF-8 database. The local cluster is C locale | | Packaging (Phase 6) and the README set UTF-8 |

Also open: a price the model drops completely gets the marked list price; a wrong posting can be corrected since Phase 1 (an entry with later dependents is corrected newest first); word lists in code (`capture/words.py`, `capture/vocab.py`, question qualifiers) remain until Phase 3 removes them; the research experiment cannot measure a model yet (R0); speech is untested live; Groq's terms of use are unread; a lost owner token cannot be reissued; the two proposal PDFs are out of date.

### Supporting documents

| Document | Use |
| --- | --- |
| [ADR 004 part 1](docs/decisions/004-entry-graph.md), [entry graph plan](docs/implementation/phases/entry-graph-and-fix-pass.md), [contracts](docs/implementation/phases/entry-graph-contracts.md) | The entry graph: design, measured results, interfaces |
| [Entry cost options](docs/research/entry-cost-options.md) | Where the tokens go, the probe, and the ranked options (task 3.1) |
| `docs/Phase 0 Docs/` | Where Phase 0 left things. Start with the handoff |
| `docs/Phase 1 Docs/` | Phase 1: handoff, completion report, ADR 002, plan, log, decisions, issues |
| `docs/research/` | The entry pipeline research report and the number-word experiment |
| `genai-practice-notes/genai-lessons-for-qwiklog.md` | Course lecture lessons applied to Qwiklog, with a practice checklist |
| `refinement/bookkeeping.md` | Posting rules and the sugar reconciliation fixture. Read before any ledger work |
| `refinement/language.md` | Entry flow, alias rules and language acceptance fixtures |
| `refinement/retrieval.md`, `refinement/evaluation.md` | Research method and benchmark protocol |
| `docs/proposals/Qwiklog_Refined_Proposal.md`, `docs/proposals/Dr.Akhtar_Analysis.md` | Product scope and supervisor concerns |

Ignore milestone labels, points, percentages and deadlines in those documents. Do not read or update `docs/course/`, `docs/assessment/` or `refinement/delivery.md`.

## 2. The end state

**Product: complete, demonstrable, one step short of real users.** Everything in the refined proposal and the `refinement/` specifications works end to end:

- Shopkeepers register, sign in, create a shop and invite viewers. No demo seed is needed.
- The full ledger: opening balances, purchases and sales with several items, split tenders (cash, bank, wallet), credit, receipts and payments, sales and supplier returns, expenses, stock counts, pack conversions, and corrections by linked reversal.
- Entries and payments by typing or speaking in Roman Urdu, Urdu script, English or a mix, with clarification that keeps every other field.
- Questions and reports on stock, sales, purchases, expenses, customer and supplier balances, profit and period comparisons, each figure linked to its records.
- A Telegram channel using the same drafts and approval.
- Groq models interpret words, and nothing substitutes for them. If the models cannot be used, entry and questions fail with a clear error.
- Packaged to run on one host with Docker Compose, with backups and a rehearsed restore.

**Where we stop.** No paid hosting, scaling or production identity provider. Before real users, the owner plans to move to paid model APIs behind a privacy gateway. That is outside this plan.

**Research: a paper** on a question confirmed by the early check in Phase R0, with a frozen benchmark, a reproducible run and an honest analysis.

## 3. Constraints and rules

**Hard constraints**

- **Zero spend.** No paid APIs, hosting, storage or logging services.
- **All model inference goes through the Groq free tier**, rate-limited per model by the gateway. Each model has its own daily allowance, so a step may run on whichever free model measures best for it (section 10, 3.1).
- **Least privilege.** The model sees only what the authenticated shop and role allow. Posting, catalogue changes and alias learning need an explicit user action.
- **Auditable.** It must be possible to reconstruct what happened, which evidence was used and where something failed.
- **No trained prompt-injection classifier** in this plan. Input and tool-boundary controls stay.
- Sending shop sentences, including customer names, to Groq is accepted for development. It is not accepted for production.

**Engineering rules**

- **The principle stays:** the model interprets words, Python validates, PostgreSQL computes every amount, and the human approves every posting.
- **No code interprets the user's language** (owner, 1 December 2026). Reading the words, matching them to records and understanding numbers, spellings and wording belong to model steps only. Code may check the shape of a model reply, check that a quoted phrase appears in the words, check that a chosen ID was among those offered, compare two model readings, run fixed database lookups on search words the model wrote, and compute amounts. Number-word tables, spelling keys, word lists and code-based name matching are out. The Phase 0 checks in `capture/words.py`, `capture/vocab.py` and the question qualifiers break this rule; they stay until the Phase 3 pipeline matches or beats them on the evaluation sets, then they are removed. A list of number words **inside a model's instructions** is allowed (the number reader has one): the model reads, code does not. **Allowed by the owner on 2 December 2026:** code may choose which list to send by the characters' script (Roman or Urdu letters), as the digit check reads characters, never words.
- **No fallbacks unless they make sense.** The product is built around LLMs and is not expected to work without them. Every fallback that is added, kept or found is reported to the owner and listed in the register below.
- **No offline interpretation mode** (after task 0.10). Deterministic Python stays for validation and every calculation.
- **Tests and CI never call Groq.** They use recorded or stubbed model replies. Each developer uses their own free-plan key, kept in `.env`.
- **Never edit an applied migration.** Add a higher-numbered file: 006 is the audit store, 007 and 008 belong to the entry graph, and Phase 1's ledger schema is 009. A new event kind needs its own balance validator, a review of the reporting views and reader grants, and (if it moves money out) the posting-lock and cash-availability triggers.
- **Money is integer paisa, quantities are decimal strings,** the business calendar is Asia/Karachi and IDs are UUIDs.
- **Prompts, schemas and model settings are versioned.** Any change to them is re-evaluated against the evaluation sets before it is merged (Track E).
- **Product code must not change research results.** After Phase 0 the experiment code is frozen separately. Re-run the pilot whenever shared code changes.
- **Frontend:** read the relevant guide under `apps/web/node_modules/next/dist/docs/` before writing Next.js code (`apps/web/AGENTS.md`).
- **Repository:** no loose files in the root apart from this plan, the README and standard configuration. Decisions go in `docs/decisions/`, and phase logs in `docs/implementation/phases/`. Phase 0's documents, including ADR 001, are together in `docs/Phase 0 Docs/` (owner's request, 1 December 2026), and Phase 1's, including ADR 002, in `docs/Phase 1 Docs/` (3 December 2026).
- **Stale documents** (owner, 2 December 2026): when newer work makes a document out of date, its first line says when it was written, that it is stale (or partly stale) and where the current information is. PDFs get a notice page in front. Do not delete them. Marked on 2 December (Phase 1 outdates the four guides and the Phase 0 reports further, which stay as marked): the first-increment plan, log and team reports, `project-memory/`, the Phase 0 reports, the entry graph plan and contracts, the entry pipeline report, ADR 001's token figures, the number-word experiment's first section, and four PDFs (three guides and the initial proposal).
- **Git:** commit and push only when the owner asks. Commits are authored by `i230657@isb.nu.edu.pk`, the account signed in to the GitHub CLI. **Every commit has a single author: never add a `Co-authored-by` trailer**, even if a tool suggests one (`CLAUDE.md`). Check outgoing commits before pushing. Never commit `.env`, keys, `.local/`, `course-lectures/` or `PHASE_PROMPTS/`.

### Fallback register

Every fallback or silent default that changes what the product does. Update it whenever one is added, changed or removed. Ordinary settings with defaults (quota ceilings, file paths, ports, local API address) are not listed.

The entry graph (1 to 2 December 2026) adds no substitute path: a step that fails (a model call, an invalid reply, a record that was not offered, an item the review left out) fails the entry with a clear error, and there is no fallback to the earlier single call.

Removed in Phase 0: the offline rule parser and question interpreter and their unset-mode default; the error messages suggesting manual entry; `QWIKLOG_QUERY_MODE=model` silently meaning `groq`; an offline-only rule answering the balance question without a model; the unmarked catalogue price of the offline parser; the guessable seed token; the `gpt-oss-20b` model default; and model calls running without naming a shop.

| Fallback | Where | Decision |
| --- | --- | --- |
| A sale or purchase with no `payments` list: everything paid is cash | `ledger/review.py` | Keep: the entry graph reports cash only, and drafts saved before the upgrade have no list. Added in Phase 1 |
| A receipt or supplier payment with no tender is cash | `api_models.py`, `ledger/posting/settlement.py` | Keep: drafts saved before the upgrade, and API callers that do not choose. Added in Phase 1 |
| Opening cash recorded before migration 009 becomes an `opening` event under the all-zero actor ID, with payload hash `migration-009` | Migration 009 | Keep: nobody approved it, so it is not recorded under a person. Added in Phase 1 (D5) |
| A migrated opening event takes today's date when the shop has no events | Migration 009 | Keep: the date only orders it before later entries. Added in Phase 1 |
| A saved draft with no `draft_type` is a sale or purchase; `insert_draft` leaves out `replaces_event_id` when there is none | `ledger/drafts.py` | Keep: drafts saved before the upgrade, and the pre-009 schema in the upgrade tests. Added in Phase 1 |
| A draft of a new kind with no note gets a fixed text label ("Stock count") | `ledger/entries.py` | Keep: the label is only the draft's title. Added in Phase 1 |
| The expense form starts with the category **Rent** selected, so an untouched list posts rent | `apps/web/lib/entries.ts` | Open: recommended to start with no category. Added in Phase 1, found 3 Dec 2026 |
| A new receipt or payment card starts with **Cash** selected | `apps/web/components/PaymentReview.tsx` | Keep unless the owner says otherwise: the choice is on the card. Added in Phase 1, found 3 Dec 2026 |
| An error with no message shows "Something went wrong. Please try again." or "The request failed." | `apps/web/lib/errorMessage.ts`, `useApproval.ts` | Keep: wording only. The first predates Phase 1; found 3 Dec 2026 |
| A 16 kHz mono WAV works without FFmpeg, and the error suggests uploading one | `audio_gateway.py` | Remove (Phase 5): FFmpeg is required |
| A wrong transcript can be re-recorded, edited or typed instead | Voice review (Phase 5) | Keep: typing is a normal input and still uses the model |
| A sale with no stated price takes the catalogue price, marked as such. Not applied when the words hold an unexplained figure, when a price was said in words, when the review heard a price the draft lacks, or when the product is only offered | `capture/guard.py`, draft card | Keep: shown before approval. Known gap: if the reading and the review both drop a price completely (no price and no stray unit), the catalogue price still fills |
| Cash words with no amount ("cash", "paisay de diye", "paid in full"): the invoice total is filled in as cash, marked as such. Not applied when any amount is spoken, disputed by the review or heard only by the review | `capture/guard.py`, `capture/words.py`, draft card | Keep: shown before approval. Added in 0.9, tightened by the entry graph |
| An amount of money with any part said in words ("pachpan", "5 sau") is not filled in. The number reader suggests it and the owner taps to use it; the review's value is offered beside it only when it differs. If the reader gives no amount, the card asks the owner to type it. If the reader call fails, the whole entry fails with an error | `capture/numbers.py`, `capture/guard.py`, draft card | Keep: nothing said in words reaches the books as money unconfirmed. Added 1 Dec 2026, widened by the entry graph |
| A quantity said in words **is filled in** when the number reader and the entry reading give the same value and the review gives no different one. Otherwise it is blank and the readings are offered | `capture/guard.py`, draft card | Keep: two readings agree and the owner approves the card. Two calls to the same model can make the same mistake, and spelled quantities are not yet measured. Added 1 Dec 2026 (entry graph) |
| The review gives no value (null, or one that cannot be a number) for a field: it counts as no objection and the reading's value stands. A review that differs from a digit amount also leaves the reading's value, with a warning naming both | `capture/guard.py` | Keep: the review only questions the reading, it never fills. Added 1 Dec 2026 (entry graph) |
| The record the review points at **is chosen** even when the said words are not exactly its name or alias ("dudh" for Milk); a warning names both. With two or more exact records, or "ask", nothing is chosen | `capture/guard.py`, draft card | Keep: shown before approval. Added 1 Dec 2026 (entry graph) |
| A number is treated as spelled when the entry reading marks it "words" **or** its quote has no digits, whatever the reading marked | `capture/guard.py` | Keep: the safer of the two. Added 1 Dec 2026 (entry graph) |
| A cash phrase in which the number reader finds no amount ("paisay de diye") is ignored, and the cash-words rule above then applies, unless the review heard an amount | `capture/guard.py` | Keep: no amount was said. Added 1 Dec 2026, replacing a word-list check |
| A word the entry reading gave as the unit, which is not a known unit and came with no price and a quantity of 1, is taken as the price suggestion if the number reader reads an amount from it | `capture/guard.py` | Kept (G10, 2 Dec 2026): seen live ("painsath" returned as the unit). The 15-sentence smoke test has no such sentence, so it did not show whether the rule is still needed. Added 1 Dec 2026 |
| A question whose period the model left out takes it from the words (aaj, abhi, now, kal) | `ask/questions.py` | Keep: the words state it. Added in 0.9 |
| A unit equal to the product's own name ("3 jam") is read as no unit | `capture/guard.py` | Keep: the quantity is shown in the product's unit. Added in 0.9 |
| A currency word the model gives as the unit of a money question ("rupay") is ignored | `ask/questions.py` | Keep: the word names money, not a product unit. Added in 0.9, registered 1 Dec 2026 |
| No unit said: quantity and price are read in the product's base unit | `capture/guard.py` | Keep: the unit is shown on the card |
| With a quantity of exactly 1, a stated amount is accepted as the unit price without "each" or "fi" | `capture/guard.py` | Keep: for one unit the total and the price are the same |
| A quote the model shortened with "..." counts as the words if its parts appear in order | `capture/guard.py` | Keep: the field is shown for review. Added in 0.9 |
| An amount said in words may be offered on the check step's say-so: if it says an amount was spoken, or that it is per unit when the quote does not say, the value is offered for a tap | `capture/guard.py` | Keep: nothing is filled. Added 1 Dec 2026 after the first live run |
| An entry of more than 4 items is refused with "split it" on the default model | `capture/graph.py` | Replace in task 3.2 with a measured limit (target 8 items) and chunking above it. A limit, not a substitute path. Added 1 Dec 2026 |
| No stated discount means zero. Not when the review heard a discount, or the words mention one: then it is blank | `capture/guard.py` | Keep: shown before approval |
| An unreadable `Retry-After` from Groq means waiting 60 seconds | `gateway.py` | Keep |
| If browser storage is blocked, the sign-in is silently not remembered after a reload | `apps/web/app/page.tsx` | Keep until 2.1 replaces sign-in |
| If browser storage is blocked, an unresolved approval cannot be recovered after a reload. The card says to keep the tab open | `apps/web/components/Capture.tsx`, `PaymentReview.tsx`, `lib/useApproval.ts` | Keep: the person is told. Added for entries in 0.3 |
| The study shrinks to 24 question families if review time or quota runs short | Research protocol (R1, R2) | Keep: declared before the test set is opened |

## 4. Team and workstreams

Three people. The phases are ordered so that three streams can work at once with few collisions.

| Stream | Main ownership | Phases |
| --- | --- | --- |
| **A. Ledger and platform** | Migrations, posting, reports, accounts, catalogue | 1, 2, 6 (packaging) |
| **B. Language and AI** | Gateway, entry graph, vocabulary, Ask interpretation, voice, Telegram | 3, 4 (interpretation), 5, 6 (Telegram) |
| **C. Web, evaluation and research** | Dashboard, evaluation data, research harness and paper | Track E, R0 to R3, web work for every phase |

**Next work** (PR 17 is merged, so all three can start the same day):

| Stream | Work | Why now |
| --- | --- | --- |
| A | Phase 1 (ledger), starting with ADR 002 and migration 009 | Wrong postings cannot be corrected, and Phase 3's other transaction kinds need its schema |
| B | Phase 3A: the cost package, long entries and the question in words (tasks 3.1 to 3.3) | Problems 1 to 4 in section 1. Code and prompts only, no migration, so it does not collide with Phase 1 |
| C | Track E's entry development set (the decisions in 3A need it), the card against the real backend (3.4), then R0 | Every choice in 3A is decided on this data |

The research study needs three distinct roles, which map onto the three people: **author** (writes question families and gold data), **independent reviewer** (checks meaning and gold results without seeing the author's interpretation) and **adjudicator** (settles disputes). Rotate the roles across question families so nobody reviews their own work.

Voice testing needs three consenting speakers. One speaker's recordings are reserved as the held-out test speaker before any tuning (Phase 5).

## 5. How each phase is run

1. **Open.** Read sections 1 to 6 and the phase section. Check the phase's entry conditions.
2. **Plan.** Agree a task list for the phase with the owner. Record any design decision as an ADR in `docs/decisions/NNN-title.md`: context, options, decision, consequences.
3. **Build** in small, reviewable steps. Each step comes with tests. Database changes are new migrations, and their constraints get their own tests.
4. **Evaluate.** Run the backend tests, web tests, build, offline pilot and, for language or AI changes, the relevant evaluation set (Track E). Record scores, tokens and entries a day in the phase log.
5. **Review.** Run a code review of the phase diff and fix real findings. Try the main workflows in the browser against the real backend.
6. **Close.** Tick the exit checks, update the README and the phase log, and commit when the owner asks.

**Live model use.** Tests and CI never call Groq. Live runs are small and stated in advance: the smallest set that answers the question, run on the second account's research allowance, saved, and re-scored from the saved replies (owner, 1 December 2026: no exhaustive live testing).

**Definition of done for every phase**

- All exit checks are met and verified by running them, not assumed.
- Tests, build and pilot pass in CI.
- No regression on the frozen evaluation sets, or a regression explained and accepted by the owner.
- Every new model call goes through the gateway, has a versioned prompt and schema, is covered by the audit store, and has its tokens per entry recorded against the budget (section 10, 3.1).
- The README and phase log describe the change and how to use it.

## 6. Phase map

| Phase | Name | Depends on | Size | State |
| --- | --- | --- | --- | --- |
| **0** | Foundations and safety net | none | L | **Done** |
| **3, core** | The entry graph | 0 | M | **Done and merged** (PRs 17, 18) |
| **1** | Ledger completion | 0, entry graph (migration order, met) | L | **Done and merged** (2 December 2026, PR 21) |
| **3A** | Entry graph: cost, long entries, questions in words | entry graph (met), Track E dev set | M | Next (Stream B) |
| **R0** | Research harness repair and headroom check | 0 | M | Next (Stream C), alongside Phase 1 |
| **2** | Accounts, catalogue and vocabulary | 0, ledger schema from 1.1 | L | |
| **3B** | Language entry for every transaction kind | 1, 3A | L | |
| **4** | Ask and reports | 1, 2.3, 3A's design for questions | L | |
| **5** | Voice | 3B | M | |
| **6** | Telegram, packaging and release | 3B, 4 (5 for voice notes) | L | |
| **R1 to R3** | Benchmark, frozen study, paper | R0 decision, 4 | L | |
| **Track E** | Evaluation data | runs throughout | ongoing | Entry: 30 development cases; needs a second reviewer and splits |

Sizes are relative: S is a few sessions, M about a week of focused work, and L several weeks.

```
Phase 0 (done) ── entry graph (done; PRs 17, 18)
                    │
   ┌────────────────┼──────────────────┬──────────────┐
Phase 1 (ledger)   3A (cost, long,     R0 (research)  Track E (data,
   │               questions)          │              every phase)
Phase 2 (accounts) │                   │
   └───────┬───────┘                   │
     ┌─────┴──────────┐                │
  3B (every kind)  Phase 4 (Ask) ── R1 ── R2 ── R3 (paper)
     │                │
  Phase 5 (voice)     │
     └────────┬───────┘
          Phase 6 (Telegram, release)
```

Migrations are applied strictly in number order: 006 is the audit store, 007 and 008 belong to the entry graph, and Phase 1's ledger schema is 009. The entry graph's 007 and 008 are on `main`, so 009 can follow. Phases 1 and 2 can overlap once 009 is in.

---

## 7. Phase 0: Foundations and safety net (done)

**Done on 1 December 2026,** with every exit check run. The task list, decisions and evidence are in [`docs/Phase 0 Docs/`](docs/Phase%200%20Docs/): the [log](docs/Phase%200%20Docs/phase-0.md), the [decisions](docs/Phase%200%20Docs/phase-0-decisions.md), [ADR 001](docs/Phase%200%20Docs/001-groq-free-tier-measurements.md) (Groq limits and the model choice), the [completion report](docs/Phase%200%20Docs/Phase_0_Completion_Report.md) and the [handoff](docs/Phase%200%20Docs/Phase_0_Handoff.md).

What it built, in brief: CI (tests, build, pilot, lint, dependency scan); partial entries kept field by field; recovery of a lost approval; the audit store (migration 006); product Ask separated from the frozen research arms; per-shop, per-person and research allowances and a readiness check; Groq measured and Qwen chosen (provisionally); `create-shop` without demo data; the live Groq path fixed (udhaar, cash, shopkeeper's point of view, periods); offline mode removed. The fix pass F1 to F3 followed on the same day.

Left from Phase 0 for people: a second reviewer and splits for Track E, and a human review of the decisions taken.

---

## 8. Phase 1: Ledger completion

**Goal.** Every bookkeeping operation in `refinement/bookkeeping.md` posts correctly and reconciles, and a wrong entry can be corrected with history kept. This comes before the language work: wrong entries are permanent today, a real shop cannot open with the stock it already holds, and the language layer needs settled transaction types to extract.

**Entry conditions.** Phase 0 and the entry graph merged (done), so migrations 007 and 008 precede 009. Read `refinement/bookkeeping.md` in full.

### Design decisions to settle first (ADR 002)

- **Accounts.** Extend the journal account list:
  - tenders: `cash`, `bank`, `wallet`;
  - `opening_equity`, `sales_returns`, `operating_expense` (with a category), `shrinkage`, `count_gain`, `damage`, `purchase_return_variance`;
  - plus the existing `inventory`, `receivable`, `payable`, `sales` and `cogs`.
- **Event kinds.** Add `opening`, `expense`, `sales_return`, `purchase_return`, `stock_count` and `reversal`. A correction is a `reversal` event plus an ordinary replacement event, committed together.
- **Links.** Add `original_event_id`, `original_line_no` and `reason` on events and lines.
- **Opening cash.** Move `shops.opening_cash_paisa` into an `opening` event for new shops, and migrate existing shops without changing their balances.
- **Posting structure.** Refactor `ledger/posting.py` into one handler per event kind behind a common interface (validate, build lines, journal and allocations, then insert), plus one deferred database validator per kind. This stops `confirm()` from growing one branch per kind.
- **Tender availability.** Generalise the cash-availability trigger to every tender. No tender may go negative.
- **Business date.** Posting stays on the current business day. A late discovery is posted today with a `reference_date` and reason, as the spec says. Backdating is out of scope.

### Tasks

1. **Schema (migration 009):** accounts, kinds, links and per-kind validators. Review reporting views and reader grants. Constraint tests for every kind, including attempts to unbalance through raw inserts.
2. **Opening balances:** counted stock at confirmed total cost, each tender balance, and opening customer and supplier documents, offset to opening equity. Product stock without a cost needs review before posting.
3. **Tenders and split payment:** the sale or purchase draft carries `payments: [{tender, amount_paisa}]`. The payments must sum to the amount paid, and the rest is due from a named party. Receipts and supplier payments get a tender too.
4. **Expenses:** paid operating expenses with a category and tender. Unpaid expenses stay out of scope (the spec defers them).
5. **Sales returns:** linked to the original line. Returnable quantity and value are limited to what is still returnable, with cumulative rounding so several partial returns recover exactly the original totals. Credit the open invoice first, then refund through a confirmed tender. Resalable stock goes back at the original issued cost. Damaged stock is restored and written off in the same event.
6. **Supplier returns:** remove on-hand units at moving-average cost, apply the supplier credit to the open bill first, then take the rest by tender. Any difference goes to purchase-return variance.
7. **Stock counts:** counted quantity, expected quantity, reason and owner approval. A shortage goes to shrinkage at moving-average cost. A surplus goes to count gain at a confirmed value.
8. **Corrections:** preview a linked inverse of the original (amounts, lines, allocations and stock movements) plus an optional replacement, committed together under the shop lock. Refuse a second reversal of the same event. If later entries depend on it (later movements of the same product, later allocations or returns), require manual review and show the dependent entries.
9. **Reports:** profit and loss for a date range (net sales, sales returns, cost of goods sold, gross profit, expenses, shrinkage, damage, count gains, operating profit), dated party statements with a cutoff, a tender book, stock valuation, and a trial balance. Every line drills down to events.
10. **Pagination:** recent events and statements are paged instead of stopping at 20.
11. **Web:** drafts and review cards for each new kind, show "will change stock by", a corrections flow from any receipt, and report pages. Split `ShopTools.tsx` into one component per view.

### Acceptance

State on 2 December 2026: every item below passes on `main` ([ADR 002](docs/Phase%201%20Docs/002-ledger.md), [phase log](docs/Phase%201%20Docs/phase-1.md)); the verifier's findings are in [phase-1-p8-findings.md](docs/Phase%201%20Docs/phase-1-p8-findings.md).

- [x] **Sugar fixture** (`refinement/bookkeeping.md`), run through the HTTP API on a fresh shop: PKR 1,010 cash, 15 packets worth 1,650, customer due 50, supplier due 700, net sales 600, cost of goods sold 440, gross profit 160, operating profit 10. Opening equity of 2,000 plus profit of 10 balances.
- [x] **Refund branch:** cash 910, 16 units worth 1,760, customer due 0. A duplicate submission returns the same receipt. Returning four more packets is refused with totals unchanged.
- [x] **Correction branch:** cash 1,020, operating profit 20, with the original, the reversal and the replacement all visible. Replaying the confirmation changes nothing.
- [x] **Milk return fixture.** Start with PKR 1,000 cash and no stock. Buy 10 bottles of milk at 100 from Noor on credit. Sell 2 at 150 to Aslam on credit. Receive 100 from Aslam. Pay Noor 400. Credit Aslam for one returned bottle. Record a 20 expense, paid in cash. Expect 9 bottles worth 900, cash 680, receivable 50, payable 600, net sales 150, cost of goods sold 100, gross profit 50, operating profit 30.
- [x] **Invariant test:** randomised sequences of valid and invalid operations must always leave a zero trial balance, no negative stock or tender, journal inventory equal to stock value, and party totals equal to open documents. Every refused operation leaves no effect.

### Out of scope

Pack conversions (Phase 2), unpaid expenses, advances and store credit, taxes, expiry lots, multiple locations and currencies. Also put off by decision on 2 December 2026, each recorded in section 18: exchanges, owner-made expense categories, Ask's gross and returned figures, backdating.

**Implementation plan for this phase** (approved 2 December 2026): [phase-1-ledger.md](docs/Phase%201%20Docs/phase-1-ledger.md). It makes ten design decisions (D1 to D10), approved by the owner, which ADR 002 records.

---

## 9. Phase 2: Accounts, catalogue and vocabulary

**Goal.** A shopkeeper can register, set up and maintain a shop alone, and the shop's own words are stored with history.

**Entry conditions.** Phase 0 merged. Phase 1's schema migration applied, because pack conversions touch ledger lines.

### Tasks

**2.1 Accounts and sessions** (ADR 003)
- Users with email or phone and a password (Argon2 hashing), sign-in with a server-side session in an HttpOnly cookie, sign-out, and expiry.
- Shop creation, and membership with owner and viewer roles. An owner can invite and remove viewers.
- Bearer tokens remain only for API clients and Telegram linking, can be rotated and revoked, and are stored hashed as today.
- Row-level security now keys on the session's actor and shop. Keep the token-digest binding for bearer clients.
- Rate-limit sign-in attempts. Add CSRF protection for cookie requests.
- Read-only endpoints use the reader database role. Today the summary, statement and receipt endpoints use the writer role in a read-only transaction.
- Remove the "enter your shop token" screen.

**2.2 Catalogue maintenance**
- Edit product name, sale price and aliases. A unit change is allowed only before the product has any movements.
- Retire and reactivate products and parties. Retired records disappear from pickers but stay on history.
- Warn about duplicates at creation (exact and fuzzy name matches within the same role).
- Owner-made expense categories, beside Phase 1's fixed list (put off from Phase 1, 2 December 2026).
- Merging duplicate parties: decide in the phase plan whether to support it with history kept, or only retire one and redirect.
- The writer role gets narrow `UPDATE` grants (specific columns, owner only), and changes are versioned in a history table.

**2.3 Shop vocabulary (aliases)**
- An `aliases` table: entity type and ID, original phrase, normalised key, source (catalogue, user confirmation or import), state (active or retired), revision, confirmer and timestamps.
- A "remember this name in my shop" action after a pick. Never learn an alias automatically or by frequency.
- Collisions between entities of the same role are stored and disable automatic selection. The same word for different roles (customer Malik and supplier Malik) is told apart by the field being filled.
- Correcting an alias retires the old revision. Posted lines keep their original IDs. The app lists affected receipts and points to the correction flow.
- **A vocabulary snapshot ID:** entry and questions resolve against the same versioned snapshot, so research can freeze one.
- **Number phrases the owner confirmed** (cost study, option 6; **approved by the owner on 2 December 2026**): when the owner taps an offered value for a phrase said in words, the shop may keep that exact phrase and value, and later offer it without a model call. Same rules as aliases: an explicit action, revisions, retirement.
- **One shared lookup** in `qwiklog/vocabulary/` (**built early** with the entry graph, migration 008: `vocabulary.lookup.find`, `pg_trgm` over names and aliases, up to 8 records, never chooses). Still to do here: replace `intent._rank` in Ask with it, measure its recall on Track E, and the rest of this list. Originally specified as replacing both `capture/vocab.py` matching and `intent._rank` (changed 1 December 2026 under the rule in section 3). `search_products(shop, terms)` and `search_parties(shop, role, terms)` take search words written by the model (for example `milk`, `doodh`, `dudh`, `دودھ`), search names and active aliases (PostgreSQL `pg_trgm`), and return a short list of about 5 to 8 records with pack size and unit in the label. The lookup never chooses: the model picks from the list or asks, and code accepts only an offered ID. Aliases are stored in every script the shop uses. Measure the short list's recall on Track E (research report, experiment 4).

**2.4 Pack conversions**
- Per-product, versioned conversions (for example 1 carton = 12 bottles, 1 pao = 250 g).
- Each posted line stores the entered quantity and unit, the conversion used, and the base quantity. Changing a conversion never rewrites history.
- Unknown packs block the draft with a question such as "Is carton mein kitni bottles thin?"

**2.5 Drafts**
- List open drafts, resume one from the server, and discard one (new status `discarded`, revisions kept).
- Drafts older than a set age are flagged as stale, not deleted.

### Acceptance

- A new user registers, creates a shop, adds products and parties, enters opening balances and posts a sale, all from the browser with no seed. A second user is invited as viewer and cannot post or spend quota.
- Editing a product's name or price leaves past receipts showing what was posted. A retired product cannot be sold but appears in old reports.
- The `refinement/language.md` alias cases: "laal patti" for two teas forces a choice, a remembered alias resolves next time, and a retired alias stops resolving while old receipts keep their product. A change in one shop never affects another.
- "2 petiyan" with 12 bottles per case posts 24 bottles, and changing the conversion afterwards leaves that line unchanged.
- An abandoned draft can be found, resumed and posted, or discarded.

---

## 10. Phase 3: Language entry

**Goal.** Typed entries in all four language forms become correct drafts for every transaction kind, with clarification that keeps everything already understood, at a cost one free account can carry through a shop's day.

The phase is now in three parts: the **core** (the entry graph, built), **3A** (make the graph affordable and complete for sales and purchases, now, alongside Phase 1) and **3B** (every transaction kind, after Phase 1).

### Built and merged: the entry graph (1 to 2 December 2026)

[Plan](docs/implementation/phases/entry-graph-and-fix-pass.md) · [ADR 004 part 1](docs/decisions/004-entry-graph.md) · PR 17 (graph) and PR 18 (card), merged 2 December 2026

- A LangGraph pipeline for sale and purchase entries whose edges are set by code: **read** (model), **lookup** (code), **numbers** (model, only when a number is said in words), **review** (model, a different prompt, always runs), **guard** (code), then the draft card.
- The model never calls tools. Code runs the lookup on search words the model wrote and offers the results under labels (p1, c1). Code accepts only an offered label.
- Task 2.3's lookup (`qwiklog/vocabulary/`) was brought forward as migration 008. Step records are migration 007.
- The architecture research (former 3.0) is finished: [report](docs/research/entry-pipeline-report.md), [notes](docs/research/entry-pipeline-notes/), [number-word experiment](docs/research/number-words-experiment.md). The model misreads most Roman Urdu number words above 20, and a second reading often repeats the mistake, so spoken amounts are offered and never filled. Rejected, with reasons in the report: a translate-first call, model-written SQL, a tool-calling agent loop, the whole catalogue in the prompt, voting across samples.
- The review step goes beyond the research's recommendation (it sees the draft). The 15-sentence comparison kept it: it fixed two values the reading got wrong, and led the guard to blank one entry kind that was right (safe, but a loss).

### 3A: Affordable and complete for sales and purchases (now; Stream B)

**Entry conditions.** The entry graph is merged. Track E's entry development set runs through the graph's scorer (`evals.run --suite graph`); converting its 30 cases is the first task.

**3.1 Cost package** (order **approved by the owner, 2 December 2026**, including steps on `gpt-oss` models). Target: **at least 200 entries a day on one account with no loss**, against about 80 today. Design and evidence: [entry cost options](docs/research/entry-cost-options.md). In order, each measured before the next:

1. **Labels limited to those offered.** The review's schema lists, per request, the labels offered for that entry plus "ask" and "none". This removes the entry failure seen in the replay (problem 3). On every model.
2. **Number reader: send only the number words for the scripts in the phrases** (the Roman list for Roman phrases, the Urdu list for Urdu ones). Code chooses by character range, as the digit check does; it does not read the words. About 700 fewer tokens a call. Adopt if the number-reader set scores the same.
3. **Prompt trims:** no schema titles on the read, shorter examples, and each reply limit set to its measured need plus a margin.
4. **Review on `gpt-oss-120b`,** with "sau" and "mein" examples added to its prompt. It moves the review out of Qwen's daily and per-minute allowances. Adopt if, on the development set, records and kinds score at least as well as Qwen's review and wrong values shown without a warning do not rise.
5. **Number reader on `gpt-oss-20b`,** whose long fixed instructions Groq can cache (cached tokens do not count). Adopt only at Qwen's number-reader score or better.
6. **Model per step** becomes a setting (`QWIKLOG_GROQ_MODEL_<STEP>`), each step's prompt and model are versioned together, and a missing setting uses the measured default. This is the only code change the routing needs; the gateway already counts each model separately.

Not adopted unless 1 to 5 fall short: running the review only when a code check asks for it. It saves about 700 tokens on plain entries but loses their second look.

**3.2 Long entries.** Target: 8 items in one entry on the default setup, measured. With the review off Qwen and the read's reply limit sized to its measured 80 to 90 tokens an item, 8 items fit in Qwen's 1,000 output tokens a minute. Above 8, read and review in chunks of up to 8 items, each a call, or ask the owner to split, whichever the development set shows is more accurate. The current refusal at 4 items (fallback register) is replaced by the measured limit.

**3.3 A question in words, with the shop's catalogue.** When a mention matches nothing, or the right record is unclear, the card asks, for example: "What do you mean by 'chai'? Red Tea 95 g, Red Tea 190 g, Kashmiri Tea, or a new item?"

- Code builds the question and the options from the lookup: the shop's own records for that role, nearest first, taken from the session's shop. The model never supplies record names.
- When the lookup finds nothing, the options are the shop's records of that kind (paged), plus **"a new item"**, which opens the add-product form with the said name filled in and, once saved, fills the line.
- The owner taps an option or types a short reply ("Kashmiri wali"). A typed reply goes to one model call that sees only the options and the reply, and returns an offered label, "new" or "ask". This is the same pattern as Ask's clarification reply. Code accepts only an offered label.
- Every other field of the draft is kept, and a new revision is made.
- Acceptance: "1 chai udhaar di" in a shop with three teas, with one tea, and with none gives the right question each time, and the rest of the draft is unchanged.

**3.4 Finish the card and its safety cases.** Run the merged card's offers against the real backend in the browser. Add the injection cases: instructions inside an entry and inside a product or party name, with only offered labels accepted back.

**3A exit checks**
- [ ] On the entry development set: wrong values shown without a warning no higher than the graph today, records and kinds at least as good, with tokens and calls per entry recorded.
- [ ] At least 200 entries a day on one account by the measured tokens per entry, or the owner accepts a lower figure.
- [ ] An 8-item entry is read correctly, or refused by a documented, measured rule.
- [ ] The chai cases of 3.3 pass, live and with recorded replies.
- [ ] ADR 004 part 2 records the decisions, the measurements and the model for each step. The fallback register is updated.

### 3B: Every transaction kind (after Phase 1; Stream B)

**Entry conditions.** Phase 1 merged, 3A done.

1. **Transaction kinds.** Extract every kind from Phase 1, each with its own typed schema and validator: sale, purchase, customer receipt, supplier payment, expense, sales return, supplier return. The read recognises the kind first, then the matching schema is used, so each request stays small. Each new kind gets its own graph branch, not a bigger prompt.
2. **Settlement details:** split tenders, credit, discount scope (whole bill or per item, asking when unclear), the stated price basis (each, per weight or line total), and a stated bill total that differs from the computed total blocks approval.
3. **Payments by voice or text:** "Aslam ne 500 diye" becomes a receipt preview with allocations. "Ali ke khate mein paanch sau" asks whether it is a payment or a credit sale.
4. **Confirmation card:** show the business date, stock change, payments and amount due, and highlight any field the model filled that the user has not checked.
5. **Prompt and schema registry:** prompts live in versioned files with a hash, and the release manifest records them with each step's model.
6. **Remove the word lists in code** (`capture/words.py`, `capture/vocab.py`, the question qualifiers) once the graph matches or beats them on the evaluation sets (section 3).

### Acceptance (whole phase)

- Every `refinement/language.md` acceptance fixture behaves as specified with the live model.
- The Phase 0 sentences (acceptance purchase, udhaar sale, quantity without a unit) still behave as specified.
- On the Track E **validation** set, then once on the frozen **test** set (typed): at least 14 of 16 complete inputs give the exact draft before editing, all 8 ambiguous inputs are held for clarification, and no wrong quantity, amount, party or payment direction is shown without a warning. These are the spec's targets. If one is missed, publish the scores, fix on development cases and label any rerun.
- No unconfirmed or duplicate postings in the approval, cancellation, stale-card and retry checks.
- Calls, tokens, latency and entries a day per successful draft are recorded, and stay within 3A's budget.

---

## 11. Phase 4: Ask and reports

**Goal.** The shopkeeper can ask everything the refined proposal promises and gets a correct figure with its records, or a clear clarification or refusal.

**Entry conditions.** Phases 1 and 2.3 merged, and ADR 004 part 2 approved (questions use the same pattern: model reads, code looks up and validates, per-step models).

### Tasks

1. **Metric registry v2** in `qwiklog/reporting/` (it also adds gross sales, returned quantity and returned value as separate measures, put off from Phase 1): stock (quantity and value), quantity sold, net sales, sales returns, purchases, expenses by category, gross and operating profit, customer receivable, supplier payable, tender balances, and stock count differences. Each metric records its source, grain, date basis, unit and allowed groupings. The research copy stays frozen (0.5).
2. **Question shapes:** a single measure for a period or cutoff, grouped totals (top items, by customer, by expense category), period comparisons (this week against last week, with direction and difference), and multi-part questions answered per part, with unsupported parts named.
3. **Interpretation** per ADR 004: the model produces a typed plan, and code builds and validates the SQL. Supplier and customer roles are told apart ("mujhe Noor ko kitne dene hain" against "Aslam se kitne lene hain").
4. **Clarification** for measure, entity, period and role, keeping earlier constraints. Allow at most three turns, as today.
5. **Answers** show the interpretation in the shopkeeper's terms (who, what measure, which dates) next to the figure. Evidence is paged instead of capped at 8. Profit answers state that they depend on the costs and expenses entered.
6. **Reports in the dashboard:** sales, stock, credit (customers and suppliers), expenses and profit, each with drill-down to events. These share the registry with Ask, so the two can never disagree.
7. **Questions by voice** through the same transcription path once Phase 5 lands.

### Acceptance

- On the Track E question set (development, then validation, then the frozen test): correct figures, entities, units and periods, the right clarification on ambiguous questions, and refusal of unsupported ones. Report silently wrong answers separately.
- Every figure in Ask equals the same figure in the dashboard report for the same period.
- "Aslam se abhi kitne paise lene hain?" and "doodh kitna bacha hai?" answer directly, without a needless clarification.
- The sugar and milk fixtures answer correctly: "is mahine ka munafa", "Noor ko kitne dene hain", "pichlay hafte kitni cheeni biki" and "is hafte aur pichlay hafte ki sale ka farq".

---

## 12. Phase 5: Voice

**Goal.** Spoken entries and questions reach the same drafts and answers as typed ones, and transcription errors are measured, not guessed.

**Entry conditions.** Phase 3B merged. FFmpeg installed (`sudo apt install ffmpeg`), and the speakers' consent recorded.

### Tasks

1. Install FFmpeg locally and in the packaged image. Check WebM, Ogg and MP4 from Chrome, Firefox and a phone browser. Speech has never run against Groq, so start with a few real clips and check which script the transcript comes back in (Roman, Urdu or another) and whether a language setting is needed.
2. **Transcription vocabulary hints:** test passing shop names and product aliases as Whisper's `prompt` (it is sent to Groq, so it is shop data). Adopt it only if the evaluation shows fewer name errors.
3. **Review step:** show the transcript, offer re-recording or typing, and highlight numbers and names. Keep `original_transcript` separate from the edited text.
4. **Recording protocol** (`refinement/language.md`): fictional shop details, three consenting speakers, and one speaker reserved for testing before any tuning. Record quiet and mildly noisy clips. Store audio in `.local/` or an encrypted archive, never in Git, and keep the human reference transcript with each clip.
5. **Evaluation:** run every clip from both the recognised and the reference transcript to separate transcription errors from interpretation errors. Report errors in quantities, amounts, names and payment direction, how often they reach the card unflagged, and latency.
6. **Audio quota** is tracked per shop, as in 0.6.

### Acceptance

- The `refinement/language.md` voice targets are measured on the reserved speaker's held-out clips, with scores reported even if missed.
- Zero voice entries post without the transcript being shown for review.

---

## 13. Phase 6: Telegram, packaging and release

**Goal.** A linked Telegram account uses the same shop, drafts and approval as the web, and the whole system runs from one Compose file with a rehearsed restore.

**Entry conditions.** Phases 3B and 4 merged. Phase 5 merged for voice notes.

### Telegram tasks (Stream B)

1. A bot using long polling, so no public endpoint or paid hosting is needed. Check the Bot API terms.
2. **Linking:** a single-use, short-lived code generated in the signed-in web session, sent to the bot. It binds the Telegram user to one actor and shop. Unlinking and revocation are available in the web app.
3. **Messages:** text and voice notes create drafts through the same services. The draft card is shown with inline buttons. Approval is bound to the account, shop, draft and revision. A stale or forwarded button is refused.
4. **Delivery:** deduplicate on `update_id` and the callback ID. A duplicate tap returns the original receipt. A bot outage leaves the web app unaffected.
5. Ask through Telegram, with answers linking to receipts in the web app.
6. Audit records include the channel.

### Packaging and release tasks (Stream A)

1. Dockerfiles for the API and web: non-root, pinned, with `.dockerignore`. Secrets are injected at run time, and each container gets only the variables it needs. The database never sees the model key.
2. A Compose stack with the database, API, web and bot, readiness checks, an HTTPS reverse proxy configuration for a single host, and local-only ports by default.
3. **Backups:** scheduled `pg_dump` plus the `.local/` state (quota store, continuation key), with a written and **rehearsed** restore onto a clean machine.
4. **Release manifest:** commit, migration version, model IDs, prompt and schema hashes, evaluation set versions and their scores.
5. **Security review:** tenant isolation, role checks, the OWASP LLM items from the lecture notes, secret handling, and dependency scan results.
6. **Optional:** a free-tier public demo host, only if its terms, limits and sleep behaviour suit a demo. Otherwise demo from a team machine. This stops before any paid infrastructure.

### Acceptance

- The web and Telegram flows complete the same scenario against one shop. A duplicated callback posts once, and revocation stops the bot from acting.
- A clean machine goes from `git clone` to a running stack with `docker compose up` and the README alone.
- A restore from the latest backup reproduces the same report figures.

---

## 14. Research track (R0 to R3) and the paper

**Current question** (refined proposal): does giving a text-to-SQL model explicit paths linking shop words, business measures and ledger records beat giving it the matching values alone, mainly on Roman Urdu? Arms: plain, value-aware and graph-guided. The owner has agreed that R0 may change the question.

### R0: Harness repair and headroom check (alongside Phase 1)

**Problems to fix** (found by running the harness with a stubbed model):
- The offline rule parser decides what the model may answer. A correct model reply on wording the rules do not know is forced to "unsupported".
- Only the graph arm receives the rules' chosen measure and source view.
- The SQL grammar forbids joins, so paths have nothing to guide.
- Equivalent SQL is rejected, although `refinement/evaluation.md` says to accept it.
- A live run has no pacing, and quota refusals count as failures.
- The arms use JSON mode rather than strict schema mode.

**Tasks**
1. Score each model output against gold fixtures, offline. The rule parser no longer decides success. The shared guard keeps only safety: the query parses, is read-only, uses allowed relations and is bound to the tenant.
2. Equal information for every arm: either no arm gets a measure hint, or all do.
3. Pacing with retry after the stated wait. Quota refusals are logged as "not attempted", not as wrong.
4. **Headroom check on development data:** run plain and value-aware with a live model. Classify every error as language understanding, entity linking, measure, date, join or grain, or SQL form. Add an **oracle-path arm** that receives the correct path by hand.
5. **Write the stopping rule down before looking at results.** If value-aware errors are rarely join or grain errors, or the oracle path gives no clear gain, a graph cannot show a benefit.
6. **Decide with the supervisor** and record it in ADR 005:
   - **Option A (keep the graph question):** query the base ledger tables (events, lines, journal, allocations) with questions that need two or more steps, where a join or grain choice can really go wrong. Examples: "Aslam ki aakhri payment kis bill par lagi?" and "Jin gahakon ne is hafte cheeni li un mein se kis ka udhaar baqi hai?". This needs a wider SQL guard, reviewed reader grants and new gold data.
   - **Option C (what helps Roman Urdu):** plain against value-aware, plus normalisation, transliteration and alias ablations. The graph becomes exploratory or is dropped. This is cheapest and closest to the product's real failures.
   - The owner's stated preference: switch to option C if the check shows no room for a graph.

### R1: Benchmark construction (after Phase 4, because the final questions use expenses, supplier dues and comparisons)

- Splits: the existing 12 development families, a **validation** split for tuning thresholds (missing from today's plan), and 48 fresh held-out families (32 fully answerable, 8 ambiguous, 4 partial, 4 unsupported), each in four language forms.
- Gold data per family: intent specification, gold SQL, figures derived independently from the events, and at least one discriminating fixture where a wrong query gives a different answer.
- Roles: author, independent bilingual reviewer and adjudicator (section 4). Log the minutes spent.
- Freeze the code, vocabulary snapshot, metric registry, clock and prompts. Tag the commit.
- Declare the fallback (24 families) and the ablations **before** opening the test set.

### R2: Frozen run and analysis

- **Quota planning.** Research prompts have not been measured. Measure them in R0: the run takes about 576 × tokens per generation ÷ 200,000 days. At 1,000 to 1,500 tokens that is 3 to 5 days. Plan a paced multi-day run on a model the product is not using, if Groq counts usage per model. Otherwise use the 24-family fallback. Do not freeze the study on a preview model.
- Repeat a small subset to measure run-to-run variation, since temperature 0 does not guarantee identical output.
- Metrics:
  - primary: paired complete-and-correct rate on the answerable Roman Urdu intents;
  - stage metrics: candidate recall and MRR, correct path offered, semantically correct SQL;
  - silently wrong answers, coverage, appropriate clarification, and PKR error size;
  - latency and tokens.
- Statistics: an exact McNemar test with discordant counts reported, and a family-clustered bootstrap interval. State plainly when results are inconclusive. With 32 intents, p < 0.05 needs at least 6 discordant pairs, all in one direction.

### R3: The paper

- Agree the target venue and format with the supervisor early, in R0, because it sets length and style.
- **Structure:** problem and setting (kiryana bookkeeping, Roman Urdu), system (the trust boundary design, briefly), method, benchmark construction and validation, results, error analysis with bookkeeping consequences, threats to validity (synthetic shop, small sample, one model, team-authored questions) and limitations.
- **Related work:** CHESS, SchemaGraphSQL and DCG-SQL (already cited), plus a fresh literature search on Roman Urdu and code-mixed NLP, low-resource text-to-SQL and value linking. The lectures do not cover these.
- The product's entry evaluation (Phases 3 and 5) can appear as a secondary system evaluation.
- Release the benchmark, fixtures, run logs and the script that regenerates every table.

---

## 15. Track E: Evaluation data (runs from Phase 0 onwards)

Prompt, model and architecture choices cannot be made without data. This track starts in Phase 0 and grows with each phase.

**Layout:** `evals/entry/`, `evals/ask/` and `evals/voice/` (audio stays out of Git). The research benchmark stays in `research/`.

**Each case records:** the input in one of four forms (English, Roman Urdu, Urdu script, code-mixed), the catalogue snapshot ID, the expected draft or expected clarification (or the expected answer specification), and tags (transaction kind, multi-item, discount, payment, unit or pack, spelled numbers, ambiguity, injection).

**Splits:** development (free to tune on), validation (for choosing between options) and test (frozen, run once per phase that claims a result). The `refinement/language.md` acceptance fixtures and every sentence quoted in prompts are development data.

**Sources:** the team writes sentences in the way shopkeepers talk. Each sentence is reviewed by a second person for natural wording and correct expected output. **Start collecting real shopkeeper sentences now** (with consent, names changed): every published system in the research report tested on real user wording, and Phase 3's choice depends on it. Include several spellings per item (dudh, doodh, دودھ), number words from 1 to 99, sau and hazaar compounds, sawa, dedh, dhai and paune, prices per unit and as a total, sentences with no price, two-item sentences, non-transactions ("aaj kuch nahi bika") and a product named like an instruction. Score whole entries as well as fields.

**Scorer:** `python -m evals.run --suite graph` for the entry graph (`--suite entry` scores the old single call), run by hand against Groq. It reports:
- schema validity;
- correctness per field;
- exact draft match;
- whether a clarification was needed and asked;
- **wrong values shown without a warning**, the main harm measure;
- tokens, calls, latency and quota refusals.

Results are saved with the release manifest. CI scores recorded replies only. A full pass over 140 entry cases costs about 350,000 tokens on today's graph (2,500 an entry) and about 140,000 after the 3.1 package, spread across the models' allowances. So pace runs over days, save every reply and re-score from the saved replies.

**Product signal:** a report of how often each field is corrected between a draft's first revision and the posted revision, by model and prompt version.

**Sizes to reach** (adjust after measuring authoring time): entry 60 development, 40 validation and 40 test cases; questions 60, 40 and 40; voice 12 development and 24 held-out clips.

---

## 16. Target repository layout

```
services/api/qwiklog/
  main.py, api_models.py, errors.py
  platform/      db sessions, accounts, shops, catalogue, provisioning
  vocabulary/    shared normaliser and resolver, aliases, snapshots
  capture/       the entry graph (graph, read, numbers, review, guard; ADR 004), transcription
  ledger/        drafts, entries, posting/ (one handler per event kind), settlements, statements, reports
  reporting/     metric registry, SQL builder and validator, answer renderer
  ask/           product question workflow and continuations
  ai/            gateway, audio gateway, prompt and schema registry, audit
  channels/      telegram/
  research/      frozen experiment arms only
apps/web/        dashboard (one component per view)
db/migrations/   001 onwards, append-only
evals/           entry/, ask/, voice/ cases and the scorer
research/        benchmark, fixtures, pilot and study runner, results
docs/Phase 0 Docs/  Phase 0 log, decisions, ADR 001 and completion report
docs/Phase 1 Docs/  Phase 1 log, decisions, issues, ADR 002 and completion report
docs/decisions/  ADRs from 004 on (001 and 002 are in the phase folders)
docs/research/   design research reports and their source notes
docs/implementation/phases/  one log per phase
ops/             Makefile, compose, Dockerfiles, backup scripts
```

Moves happen in the phase that needs them (`reporting/` and `ask/` in 0.5, `vocabulary/` in 2.3, `ai/` in 0.4 or 0.6), each in its own commit with no behaviour change.

## 17. Decisions already made

| Date | Decision |
| --- | --- |
| 30 Nov 2026 | Build a complete product that stops short of paid infrastructure, plus a research paper. Three people |
| 30 Nov 2026 | Ledger before language. Phase order as in section 6 |
| 30 Nov 2026 | Agent architecture is not fixed. A dedicated research session proposes it (3.0, done 1 December), and the owner approves it |
| 30 Nov 2026 | Research may switch from the graph question to "what helps Roman Urdu" if R0 shows no room for a graph |
| 30 Nov 2026 | Groq free tier for development. Sending shop sentences to Groq is acceptable before production |
| 30 Nov 2026 | Commits use the `i230657@isb.nu.edu.pk` account and carry a single author |
| 30 Nov 2026 | Scope: everything in the `refinement/` specifications, including split payments, packs and Telegram |
| 30 Nov 2026 | No offline interpretation mode and no manual-entry substitute. The product is not expected to work without its models. Fallbacks only where they make sense, and always listed (section 3) |
| 30 Nov 2026 | Interpretation model: `qwen/qwen3.8-27b`, provisional (ADR 001) |
| 30 Nov 2026 | Only the shop owner uses the model: a khata is the owner's book. Whether the viewer role stays is decided in Phase 2 |
| 30 Nov 2026 | The owner builds all of Phase 0. Streams are assigned afterwards |
| 1 Dec 2026 | No code interprets the user's language: model steps read words, match records and understand numbers. Code validates, looks up and computes (section 3) |
| 1 Dec 2026 | Not "translate to English, then text-to-SQL" as separate steps: the model writes an English gloss and search words in its reading, and fixed lookups run them (research report). Final architecture in ADR 004 |
| 1 Dec 2026 | LangGraph runs the entry pipeline, with a step where a second prompt reviews the draft. This work comes before Phase 1 |
| 1 Dec 2026 | The second Groq account (`GROQ_API_KEY_2`, Free plan) is for development and evaluation, with its own gateway store file |
| 1 Dec 2026 | No MCP server, and the model does not call tools: graph edges call Python functions, the model writes search words, and the shop comes from the session |
| 1 Dec 2026 | Choosing records and reviewing amounts are one model call, which always runs. Every node goes through the gateway. No LangGraph save-points in the database |
| 1 Dec 2026 | Spelled quantities, as well as amounts, go to the number reader. Spoken amounts are offered, never filled |
| 2 Dec 2026 | Owner: the agent should know the shop's catalogue and, when a word like "chai" matches nothing clearly, ask what is meant and offer the shop's own records or a new item. Built as code-made questions and options plus one model call for a typed reply (task 3.3). The model still does not call tools |
| 1 Dec 2026 | The fix pass merges after CI. The graph and the draft card stay open for the owner's review. The comparison includes today's single call as a baseline |
| 2 Dec 2026 | Owner: entries of more than 4 items being refused is a problem to solve, not accept (task 3.2). The phased plan is rebuilt from what Phase 0 and the entry graph achieved |
| 2 Dec 2026 | Owner: documents made out of date by newer work are marked stale in their first lines with the date they were written (section 3) |
| 2 Dec 2026 | Owner approved: PRs 17 and 18 merged into `main`; the cost package's order (task 3.1) including steps on `gpt-oss` models; code may choose which number-word list to send by script; shops may remember number phrases the owner confirmed (2.3) |
| 2 Dec 2026 | Owner approved Phase 1's decisions D1 to D5 as recommended: Ask's sales figures are net of returns; nine fixed expense categories; reversal refused while a later entry depends on the entry; `shops.opening_cash_paisa` dropped in migration 009; a migrated opening entry recorded under the all-zero actor. D6 to D10 stand as recommended (exchanges deferred; a supplier's credit for a line is at most its remaining cost; opening stock for a product that moved is refused; a surplus value is typed by the owner; a database guard against negative stock) ([ADR 002](docs/Phase%201%20Docs/002-ledger.md)) |
| 2 Dec 2026 | Owner: Phase 1 was built on local branches and pushed to one branch, `phase-1/ledger`; on 2 December 2026 the owner told Claude to push, open the pull request and merge if needed, and it was merged as PR 21 |
| 2 Dec 2026 | Owner: cut the graph's cost without losing accuracy, or improve it. The lead's study recommends spreading the steps across the free models and tightening prompts before dropping any check ([cost options](docs/research/entry-cost-options.md); task 3.1) |

## 18. Open items

- **Measurements still to run for 3.1** (next working day, owner's go-ahead): the number-reader set with one list and with `gpt-oss-20b`, the review prompt with the "sau" and "mein" examples on `gpt-oss-120b`, then the Track E development set through the whole package. About 40,000 tokens in all, under 15,000 of them Qwen, on the second account. The gateway's research allowance (150,000 a day) was used up on 2 December and resets with the day.
- **Groq terms of use:** not reviewed. Read them before real shop data. Teammates need their own keys.
- **Research venue and the supervisor's agreement** to any change of question: settle during R0.
- **Spoken amounts (defect found and fixed, 1 December 2026):** a price said in words could reach the card wrong with no warning. Such amounts are now offered, not filled ([results](docs/research/number-words-experiment.md)). History: [Phase 0 pipeline issues](docs/Phase%200%20Docs/Phase_0_Pipeline_Issues.md). The entry graph closes most of it: quantities in words are filled only when two readings agree, and "5 sau" is offered. It still relies on the models flagging that a number was said in words.
- **Backup models:** reply limits are set per model (F3). On 2 December 2026 `gpt-oss-120b` and `gpt-oss-20b` answered the review on all 15 smoke inputs, and a live `gpt-oss-20b` entry worked (one HTTP 400, passed on retry, cause not captured). Their accuracy as the read is unmeasured. Qwen is a preview model; if it is withdrawn, the read moves to the best measured backup.
- **Party merging** (2.2): support it, or retire one record and redirect.
- **Put off from Phase 1** (owner, 2 December 2026; [plan](docs/Phase%201%20Docs/phase-1-ledger.md)): (1) **Exchanges**, a return and a new sale posted together, which `refinement/bookkeeping.md` mentions; until then the owner posts a return and then a sale. Decide in Phase 3B or after Phase 1. (2) **Owner-made expense categories**: Phase 1 has a fixed list of nine (rent, utilities, wages, transport, cleaning, packaging, repairs, fees, other); add owner categories in 2.2. (3) **Ask's gross and returned figures separately** (Phase 4 task 1): from Phase 1 on, Ask's net sales and quantity sold are net of returns. (4) **Backdating**: late discoveries are posted today with a reference date. (5) **Language capture of the new kinds** (opening, expense, returns, counts, corrections): Phase 3B. (6) The running-balance database checks may get slow on long histories: revisit with the release work (Phase 6).
- **The expense form starts on Rent** (found 3 December 2026): an expense approved without touching the list is recorded as rent. Recommended: start with no category.
- **From Phase 1's review** (2 December 2026; [all issues](docs/Phase%201%20Docs/Phase_1_Issues.md), [findings](docs/Phase%201%20Docs/phase-1-p8-findings.md)): (1) **A supplier return with a credit of zero** is accepted: no money moves and the whole carrying value becomes a loss. The specification says the credit amount is required. Decide: refuse it, or warn. (2) **Reversal dates:** a reversal counts on the day it is posted, so yesterday's profit still shows a sale reversed today. The correction card says so; decide whether reports should also offer a "by reference date" view. (3) **The API does not tell the page the shop role**, so "Return items" and "Correct this entry" show to a viewer and the API's refusal is shown. Add a role to the session response in Phase 2. (4) **A stock count's receipt** gives the absolute difference only; add direction, counted and expected quantities to `receipt_detail`. (5) **A correction made with "reverse and replace" can be confirmed without its replacement**, leaving a replacement draft that can never post; discarding drafts is out of scope until the draft work in 2.5. (6) **Posting sequence numbers have gaps**, because each replacement preview rolls back a real reversal. Nothing depends on them being consecutive. (7) The database checks bound a return's quantity, net and cost but do not recompute its proportional share; Python does, and 40 randomised trials recovered every line exactly. (8) **Before applying migration 009 to a database with real entries, `pg_dump` it.** (9) A key ending in `:replacement` is refused; keys are limited to 128 characters. (10) From the lead's code review: an opening debt for the same customer or supplier can be posted twice with no refusal (the specification allows several separately identified opening documents for one party, so it is not refused; a double entry is corrected by reversal); and a receipt's `payments` list shows every tender amount as positive, so a reversal's or a refund's receipt does not show the direction there (the journal on the same receipt does, and the page labels refunds).
- **A free demo host** (6): decide only if one fits the terms.

## 19. Phase log

| Phase | Started | Finished | Log | Notes |
| --- | --- | --- | --- | --- |
| 0 | 30 Nov 2026 | 1 Dec 2026 | [phase-0.md](docs/Phase%200%20Docs/phase-0.md) | All tasks and exit checks done. [Completion report](docs/Phase%200%20Docs/Phase_0_Completion_Report.md). [Handoff](docs/Phase%200%20Docs/Phase_0_Handoff.md). Review the [decisions taken](docs/Phase%200%20Docs/phase-0-decisions.md). Open: Track E review and splits. After close, 1 Dec 2026: fix pass F1 to F3 ([plan](docs/implementation/phases/entry-graph-and-fix-pass.md)): digit check, reply limits per model, section 1 rewritten. All merged. F3's live check ran on 2 Dec 2026 (it found and fixed a bug that sent the wrong API key) |
| R0 | | | | |
| 1 | 2 Dec 2026 | 2 Dec 2026 (merged, PR 21) | [phase-1.md](docs/Phase%201%20Docs/phase-1.md) | Built on `phase-1/ledger`: [ADR 002](docs/Phase%201%20Docs/002-ledger.md), migration 009, every ledger kind, corrections, reports and the web pages. Plan: [phase-1-ledger.md](docs/Phase%201%20Docs/phase-1-ledger.md). Verified by a fresh agent that built none of it ([findings](docs/Phase%201%20Docs/phase-1-p8-findings.md)). Merged. Apply migration 009 to a real database only after a `pg_dump`. Documents gathered in [Phase 1 docs](docs/Phase%201%20Docs/) on 3 December: [completion report](docs/Phase%201%20Docs/Phase_1_Completion_Report.md), [handoff](docs/Phase%201%20Docs/Phase_1_Handoff.md), [decisions](docs/Phase%201%20Docs/phase-1-decisions.md), [issues](docs/Phase%201%20Docs/Phase_1_Issues.md). PR 21 was merged before CI had run; the run on `main` passed afterwards. The shared database is at migration 006 |
| 2 | | | | |
| 3 | 1 Dec 2026 | | [entry graph plan](docs/implementation/phases/entry-graph-and-fix-pass.md) | Core built early, before Phase 1, at the owner's request: [research](docs/research/entry-pipeline-report.md), the [number-word experiment](docs/research/number-words-experiment.md), the entry graph with migrations 007 and 008, and [ADR 004 part 1](docs/decisions/004-entry-graph.md). Smoke-tested live on 2 Dec 2026 (15 sentences: no unwarned wrong value, about 2,500 tokens an entry). PR 17 (graph) and PR 18 (card) merged on 2 Dec 2026. [Cost study](docs/research/entry-cost-options.md) approved and plan rebuilt into 3A and 3B. Next: 3A |
| 4 | | | | |
| 5 | | | | |
| 6 | | | | |
| R1 to R3 | | | | |
