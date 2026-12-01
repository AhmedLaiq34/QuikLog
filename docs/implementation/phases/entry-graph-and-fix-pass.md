> **Partly stale, marked 2 December 2026.** Written 1 December 2026; newer changes have since made parts of it out of date. It is the plan that was carried out on 2 December 2026. The build differs from it in places (for example the review answers in rupees, an entry is limited to 4 items, and no trigram indexes were added). Where it differs from the code, the code and ADR 004 are right. For the current state, see [ADR 004](../../decisions/004-entry-graph.md) and [the build plan](../../../QWIKLOG_BUILD_PLAN.md).

# Entry graph and the Phase 0 fix pass

**Status:** approved by the owner on 1 December 2026; being built since the owner's "start executing" the same day. The owner allowed both API keys.
**Written:** 1 December 2026, against `main` at `7ef21c2`.
**For:** the owner, and the sessions that build it.

This plan covers two pieces of work:

- **The fix pass (F1 to F3):** gaps found by the lead's review of Phase 0.
- **The entry graph (G0 to G10):** a LangGraph pipeline that reads an entry, looks up records, reads spoken numbers, reviews the draft, and checks it in code.

The graph is the core of Phase 3, built before Phase 1 at the owner's request. Rework is expected when Phase 1 adds new transaction types.

---

## 1. Why

Found in the lead's review of Phase 0 by running the code with a stubbed model, so these show what the code lets through, not how often Qwen does it:

| Gap | Shop example | Today |
| --- | --- | --- |
| 1. Digits plus a number word | "Aslam ko 1 doodh 5 sau ka becha" | If the model drops "sau", **PKR 5** goes on the card with no warning. Same for "2 hazaar diye" as PKR 2 paid |
| 2. Digits the check does not see | "rs150", "150rs", "1,500", or a quote with two numbers ("2 doodh 150 each") | A wrong model value (999) goes on the card with no warning |
| 3. The backup models are cut off | Qwen is withdrawn and we switch to `gpt-oss-120b` | Reply limits were set for Qwen. `gpt-oss` replies measured on 30 November were often longer (questions about 130 tokens against a limit of 120), so they would be cut off and refused |
| 4. The plan describes the past | Plan section 1 | Still lists the defects Phase 0 fixed |
| 5. Names match only as saved | "dudh" for Full Cream Milk, "chai" with three teas, two customers called Aslam | Exact match only. A different spelling or a missing brand finds nothing |

Gaps 1 and 5 are fixed by the graph. Gaps 2, 3 and 4 by the fix pass.

---

## 2. Decisions

### Taken by the owner, 1 December 2026

1. **LangGraph** runs the entry pipeline. The owner wants a reason-and-act step: the model reviews its own draft against another model's result, with a different prompt so it does not simply repeat itself.
2. **The second Groq account** (`GROQ_API_KEY_2`) is for development and evaluation, so the product account keeps its quota.
3. **This work comes before Phase 1.**

### Proposed by the lead, from the design discussion

4. **No MCP server.** The graph runs inside the API. An MCP server would add a process, a connection and a second holder of database credentials. Revisit only if outside agents ever need Qwiklog's tools.
5. **The model does not call tools itself.** Every entry needs a lookup, so there is no decision to delegate. Groq does not combine tool calls with strict output, and agent loops cost several times more.
   - The graph's edges call **Python functions**.
   - The model's part is writing the search words.
   - The shop ID always comes from the signed-in session, never from the model.
6. **Choosing the record and reviewing the amounts are one model call.** They need the same inputs, so combining them saves about 700 tokens per entry.
7. **Every node goes through our gateway** (quota, per-shop allowance, audit). LangGraph's own Groq integration is not used.
8. **No LangGraph save-points in the database for now.** The graph runs inside one request, and our own audit store records each step.

### Decided on approval, 1 December 2026

- **The whole plan is built in one multi-agent session** (section 6a). This approval covers ADR 004 part 1, so G0 has no separate stop.
- **The review call always runs.** Code does not skip it on exact name matches.
- **The second account is on the Free plan** (confirmed by the owner).
- **Merging stops at milestones.** The fix steps merge after CI. The graph and the draft card stay as open pull requests for the owner's review.
- The comparison in G9 includes today's single call as a baseline.
- Spelled quantities go to the number reader as well as spelled amounts. Its instructions change from "one amount of money" to amounts or quantities.

---

## 3. The development account

The gateway's quota store counts calls by model, not by account. Each account therefore gets its **own store file**. No code change is needed.

Commands that run against the second account:

```bash
set -a; . ./.env; set +a
export GROQ_API_KEY="$GROQ_API_KEY_2" QWIKLOG_GATEWAY_DB=.local/groq-gateway-dev.sqlite3 QWIKLOG_BUDGET=research
```

- The product (`make -C ops api`) keeps using the first key and `.local/groq-gateway.sqlite3`.
- Evaluation runs use the commands above, with `QWIKLOG_RESEARCH_DAILY_TOKENS` raised for the session and reported.

**Checked on 1 December:**

- The second key works and differs from the first.
- `qwen/qwen3.8-27b`, `gpt-oss-20b`, `gpt-oss-120b` and `whisper-large-v3-turbo` are listed.
- The owner confirmed it is on the Free plan. Its limits are not yet known; the first live call records Groq's limit headers.

---

## 4. Fix pass

One pull request each. No model calls except in F3.

### F1. Plan and documents (gap 4)

- Rewrite plan section 1 to describe `main` after Phase 0, with the Phase 0 documents as its sources.
- Update plan sections 6, 10 (Phase 3), 17 and 18, and section 19's log, for this work:
  - the graph is Phase 3 built early;
  - migrations 007 and 008 are taken by this work, so **Phase 1's ledger schema becomes migration 009**.
- Fallback register: add or change entries as F2, F3 and the graph change behaviour.
- Mark ADR 004 as in progress.
- Add this file to the documents list.

**Exit:** section 1 matches `main`, and no document still names 007 as the ledger migration.

### F2. Digit check (gap 2)

In `capture/provider.py`:

- find **every** number in a quote after normalising:
  - drop thousands commas ("1,500" is 1500);
  - split digits from letters ("rs150" and "150rs" are 150);
  - Urdu digits are already converted.
- The model's value must equal one of those numbers, or the field is blanked with a warning naming the quote.
- A quote with no digits goes to the number reader, as now.
- A value equal to a **quantity** in the same quote, offered as a price, is warned about ("2 doodh 150 each" with price 2).

**Tests:** "rs150 each", "150rs each", "1,500 each" and "2 doodh 150 each" with a model value of 999 are each blanked and warned; with the right value they pass.

**Exit:** those tests pass, and the saved-reply floors hold (25 of 30, 22 of 22, no unwarned wrong values).

### F3. Reply limits per model (gap 3)

- `ai/gateway.py`: the reply limit for each role is set **per model**.
  - Qwen keeps today's limits, which are tight because of its 1,000 output tokens a minute.
  - `gpt-oss` gets room for its reasoning: about 400 for questions and 500 to 1,000 for entries, measured, not guessed.
- Check `MODELS`, `CEILINGS` and `OUTPUT_CEILINGS` against the second account.
- **Live, second account:** about 6 entries and questions on `gpt-oss-20b`, including the longest. About 10,000 tokens.

**Exit:** none of those replies is cut off. This checks the limits, not the backup model's accuracy.

---

## 5. The entry graph

### 5.1 What the shopkeeper sees

"Aslam ko do dudh aur ek chai 5 sau mein becha, udhaar", in a shop with two customers called Aslam, Full Cream Milk (aliases doodh, milk) and two teas (Red Tea 95 g, Red Tea 190 g):

- **Customer:** "Which Aslam?", with Aslam Khan and Aslam Baig to pick.
- **Line 1:** Full Cream Milk × 2. The price is the catalogue price, marked "from your list, not said".
- **Line 2:** "Which tea?", with 95 g and 190 g to pick. Then "You said '5 sau'. Use PKR 500 for this line?" The review step's reason: "500 was said after both items; it may be the bill total."
- **Cash:** 0, from "udhaar".

Nothing is filled in from spoken words without a tap. Code computes every total.

### 5.2 The graph

```
words ─► read ──► lookup ──► numbers? ──► review ──► guard ──► draft card
        (model)   (code)     (model, only   (model)    (code)
                             if an amount
                             is spelled)
```

| Node | Kind | Gets | Returns |
| --- | --- | --- | --- |
| **read** | Model, prompt A | The words | Transaction type. Each mention (party, products) with its exact quote and **search words** in several spellings and scripts. Each quantity and amount with its whole quoted phrase, value, and how it was written (`digits` or `words`, where any spelled part counts as words). Its role (price each, line total, paid, discount). Issues |
| **lookup** | Code | Search words, shop from the session | At most 8 records per mention, labelled `p1`…, `c1`…, with name, unit, pack size and sale price. Read-only queries on names and aliases using trigram matching |
| **numbers** | Model, today's number reader | Every quoted phrase marked `words`, plus any without digits | One reading per phrase |
| **review** | Model, prompt B | The words, the draft, the short lists and the readings. Not prompt A | For each mention, a label or "ask". For each amount, its value, role and basis, with a one-line reason. Each reason says whether it agrees or disagrees with the reader |
| **guard** | Code | Everything above | The draft payload (section 5.4), or an error |

**Prompt B's stance:** "You are checking another reader's draft. Look for what it got wrong: a dropped or misread number, a total treated as a price, the wrong customer or product. Copy nothing from the draft without checking it against the words." It sees the reader's result as independent evidence.

**The guard, all in code, reading no language:**

- every quote is in the words (as today);
- every chosen label was offered, and is mapped back to its record ID;
- the F2 digit check on every digit amount;
- **a spoken amount is never filled in.** If the review value and the reader's value agree, the card offers that value. If they differ, the card offers both, with the review's reason;
- a role change by the review (price each to line total) is shown, not applied silently;
- unit checks and the per-unit price rule as today;
- the schema is checked at every node. A node that fails fails the whole entry with a clear error. There is no substitute path.

### 5.3 Tools and data access

`qwiklog/vocabulary/lookup.py`:

```python
search_products(conn, shop_id, terms: list[str], limit=8) -> list[Candidate]
search_parties(conn, shop_id, role, terms: list[str], limit=8) -> list[Candidate]
```

- Run on the **reader** database role, inside the request's shop session, with the shop's row-level security. The model never supplies the shop or any SQL.
- Score: the best trigram similarity between any term and the name or any alias. An exact match ranks first. Retired records arrive with Phase 2.
- Names and aliases are untrusted text. In the prompt each candidate is one line, capped at 80 characters, inside a data block the prompt says to treat as data. The model can only return a label.
- Ask keeps its own matching (`reporting/language.py`) until Phase 4 moves it onto the same lookup.

### 5.4 Payload changes

These are additions; existing fields stay. Unknown fields are still rejected by `ledger/review.py`, so it gains these:

| Field | Where | Meaning |
| --- | --- | --- |
| `choices: [id]` | Line, and the draft for the party | Records offered for "ask". The card lists them first |
| `spoken_*.other_paisa`, `reason` | Inside `Spoken` | The review's value when it differs from the reader's, and why. See the [contracts](entry-graph-contracts.md) |
| `role_note` | Line | Shown when the review changed a role, for example "500 may be the bill total" |

The web card (`Capture.tsx`, `lib/api.ts`):

- shows choices as buttons;
- shows two offered values with the reason when they differ;
- says where each value came from: "said", "from your list" or "worked out from your words".

### 5.5 Recording each step

**Migration 007**, `interpretation_steps`:

- one row per node per entry: node name, model, prompt and schema hashes, input sent, raw reply, parsed result, tokens, latency, status, error;
- linked to the entry's `interpretations` row;
- the same row-level security, writer-only grants and write-once trigger as migration 006.

The entry's row keeps its role as the overall record.

**Migration 008:**

- `CREATE EXTENSION pg_trgm`;
- no indexes and no new grants: under forced row-level security PostgreSQL will not use a trigram index for the reader, so the lookup reads the shop's records of that kind (marked `shortcut:` in the code).

`pg_trgm` is present in the local PostgreSQL; CI's `postgres:16` image is checked in G3.

### 5.6 Cost (estimates, measured in G9)

| Entry | Calls | Tokens | Per day on one account |
| --- | --- | --- | --- |
| Usual, digits only | 2 | 1,800 to 2,300 | about 90 to 110 |
| With an amount in words | 3 | 3,600 to 4,100 | about 50 |
| Today, for comparison | 1 or 2 | about 830 or 2,640 | about 240 or 75 |

- Output limit (Qwen, 1,000 tokens a minute): about 2 to 3 entries a minute.
- This is the main price of the design. G9 shows whether it buys enough accuracy.

### 5.7 Fallbacks (register in plan section 3)

| Change | Decision |
| --- | --- |
| Removed: the "stray unit" rule (decision 46), which used the code's unit list. The read node marks spelled numbers itself | Remove in G10 if G9 shows no loss |
| Kept: no price said, so the catalogue price is shown, marked. Never for purchases | Keep |
| New: when the review and the reader disagree, both values are offered | Keep: nothing spoken is filled in |
| None: a failed node fails the entry. No fallback to today's single call | |

---

## 6. Steps

One pull request each, merged only with CI green.

| Step | What | Model calls (second account) | Exit check |
| --- | --- | --- | --- |
| **G0** | ADR 004, part 1: this graph, tools without MCP, merged review, cost, risks | None | Written (approved with this plan); results added 2 Dec 2026 |
| **G1** | Add `langgraph` (1.2.25, MIT). Today's pipeline moves into one graph node, with no behaviour change | None | All tests pass; saved replies score the same; a test shows the gateway still sees the shop inside graph nodes, otherwise calls are refused |
| **G2** | Migration 007 and step recording | None | A test reconstructs every step of an entry from PostgreSQL; another shop cannot read it |
| **G3** | Migration 008, `search_products` and `search_parties` | None | Tests on `evals/catalog/dev-1.json`: "dudh" finds milk through its alias "doodh"; "laal chai" returns both teas; "aslam" returns both Aslams; another shop's records never appear |
| **G4** | The read node with prompt A | In the smoke run | Every spelled amount in the new sentences is marked `words`; recorded replies saved |
| **G5** | The lookup and numbers nodes wired in | In the smoke run | "5 sau ka" offers PKR 500; "2 hazaar diye" offers PKR 2,000 paid |
| **G6** | The review node with prompt B | In the smoke run | Choices and reasons on the card's fields; recorded replies saved |
| **G7** | The guard and payload fields, with `ledger/review.py` | None | Stub tests for every guard rule in 5.2 |
| **G8** | The draft card | None | Browser tests: choose a record, take an offered amount, see two values when they differ |
| **G9** | Comparison and measurement (section 7) | About 90,000, all live Qwen use | Results recorded in ADR 004 |
| **G10** | Remove what the graph replaces (exact-only name matching in entry, decision 46), only if G9 shows no loss. Update the fallback register | None | Tests hold |

### Quota

Live calls are only for what stubs cannot show: whether the model does what the new prompts ask. Everything else (graph wiring, guard, lookups, card) is tested offline at no cost.

| Use | Model | Tokens (estimate) |
| --- | --- | ---: |
| Smoke run: 15 sentences through the graph | Qwen | 45,000 |
| One re-run of the failures after prompt fixes | Qwen | 20,000 |
| The same 15 sentences through today's pipeline | Qwen | 20,000 |
| Number reader on about 20 quantity phrases | Qwen | 5,000 |
| Reply-limit check (F3) | `gpt-oss-20b` | 10,000 |

About **90,000 Qwen and 10,000 `gpt-oss-20b`**, all on the second account. Hard stop at 120,000 Qwen: stop and report. The first account is not used.

The output limit of 1,000 tokens a minute still means some waiting. Every live run is reported with its token count.

## 6a. Running it in one multi-agent session

The lead (this session) orchestrates. Subagents work in separate git worktrees, each owning its files, so they do not edit the same code.

| Wave | Who | Work | Owns |
| --- | --- | --- | --- |
| 0 | Lead | Baseline checks. Set up worktrees (they lack `.env`, `.venv` and `node_modules`) and prove a worktree tests its own code. One call on the second account to read its limits. Fix the contracts: graph state, node signatures, payload fields, lookup signatures, migrations 007 and 008 | none |
| 1 | Fix agent | F1, F2, F3 code | `capture/provider.py`, `ai/gateway.py`, plan section 1 |
| 1 | Database agent | G2 and G3: migrations 007 and 008, step records, lookups | `db/`, `ai/audit.py`, `vocabulary/` |
| 1 | Data agent | The 15 smoke sentences and expected results, written before any new prompt exists; evaluation runner changes | `evals/` |
| 1 | Web agent | G8, against the payload contract | `apps/web/` |
| 2 | Graph agent | G1 and G4 to G7, on top of the merged fix steps and the database work | `capture/`, `ledger/review.py` |
| 3 | Lead | Integrate; live runs; G9 and G10; ADR 004; documents | |
| 3 | Review agent | Reviews the whole diff. It wrote none of it | read-only |

Rules for every agent:

- **Only the lead makes live model calls.** Subagents use stubs and recorded replies, so agents cannot race for quota.
- Subagents commit only on their own branches. The lead pushes, opens pull requests and merges.
- One author per commit, and never a `Co-authored-by` line, whatever a tool suggests.
- Never print `.env` or a key. Never read or update `docs/course/`, `docs/assessment/` or `refinement/delivery.md`.
- Browser tests and the local database are shared: the lead runs the browser suite.
- Report every fallback added, kept or found.

**End state of the session:** F1 to F3 merged. Two pull requests open for the owner: the graph (backend, migrations, ADR 004, results) and the draft card. CI green on both.

---

## 7. Checking it works (G9)

**15 sentences**, written before any prompt tuning: the headline sentences (udhaar sale, "chai liye" sale, quantity without a unit), a name spelled differently, a missing brand, two customers with one first name, "5 sau", "2 hazaar", "pachpan", "pachees kilo", a total against a price each, two items, a digits-only sentence that must not call the number reader, and a product named like an instruction.

**Runs:** the graph once and today's pipeline once on the same sentences.

**What the review step adds costs nothing extra to see:** the step records hold each draft before and after review. Count what review corrected and what it made wrong.

**Report:** per sentence, wrong values without a warning, wrong records chosen without asking, calls, tokens and latency, for both.

**Stop and ask the owner** if the graph shows more unwarned wrong values than today's pipeline, or review makes more values wrong than it corrects.

**Limit:** 15 sentences from one author is a smoke test. It finds broken behaviour, not accuracy. A fuller comparison waits for the Track E sets.

## 8. Testing

- No test calls Groq (as today). Each node is tested with recorded replies. The graph is tested with stubbed nodes, so every edge, including "no spelled amount, so numbers is skipped", is checked.
- The 15 smoke sentences' replies are saved and replayed by tests. The 30 old development cases are **not** re-recorded, so the graph is not scored against them. Their old replies keep testing the code checks that stay.
- The research pilot output stays byte-identical. The graph does not touch `qwiklog/research/`.

---

## 9. Risks

| Risk | Effect | What reduces it |
| --- | --- | --- |
| Two or three calls per entry | Fewer entries a day | G9 reports the cost |
| The review makes a correct value wrong | A wrong amount offered | The guard offers both values; G9 counts it, and the owner is asked if it outweighs the corrections |
| The read node does not mark a spelled amount | "5 sau" can still show PKR 5 | The review node re-checks it; the smoke run reports whether each was marked |
| The read prompt is rewritten for Phase 1's new transaction types | Rework | Accepted by building before Phase 1. Each type adds its own schema |
| LangGraph runs a node in another thread and loses the shop context | Gateway refuses the call | G1 test; the failure is loud, not silent |
| Qwen withdrawn | The graph stops | F3 makes `gpt-oss` usable; ADR 001 records its scores |
| Catalogue names carry instructions | A wrong record chosen | Labels only, capped names, data block, guard; an injection case in G9 |

---

## 10. Still out of scope

Ask's matching (Phase 4), voice (Phase 5), alias learning and history (Phase 2.3), new transaction types (Phase 1), and the research study.
