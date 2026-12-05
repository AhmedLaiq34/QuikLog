# ADR 006: Ask as a reading agent

Status: **accepted in part, 4 December 2026 (owner); the gate (build plan section 11, task 4.9) confirms the model and periods**. Proposed 3 December 2026. Designed with the owner in the Ask design session and measured in a lab (`.local/ask-lab/`, git-ignored). Not built. The final choice of step format and model per step waits for the gate (build plan task 4.9).
ADR 005 stays reserved for the research decision (R0). Evidence: [Ask pipeline report](../research/ask-pipeline-report.md). Plan: [build plan, section 11](../../QWIKLOG_BUILD_PLAN.md).

## Decision

A question is answered by a small agent that **reads** the shop's books through fixed tools and writes its reply with figure labels that code fills in.

```
question (text; voice after Phase 5)          thread state (earlier turns' refs and labels, signed)
        │                                              │
        ▼                                              ▼
 ┌─────────────┐  one tool + arguments   ┌───────────────────────────┐
 │ step (model)│ ──────────────────────▶ │ run (code)                │
 │ ask_step    │ ◀────────────────────── │ fixed SQL over ask.* views│
 └─────────────┘  refs r1, figures f1,   │ as qwiklog_ask_reader,    │
        │         dates d1, or an error   │ read-only, one shop       │
        │         (invalid step)          │ query(sql): sqlglot guard │
        │  at most 6 calls                │ search_help: local index  │
        ▼                                 └───────────────────────────┘
 ┌──────────────────┐
 │ check finish     │  answered: labels a tool returned · clarify: options from refs · refuse: a reason
 │ (code)           │
 └──────────────────┘
        ▼
 ┌──────────────────┐     ┌──────────────────────────────┐     ┌────────────────────────────────┐
 │ reply (model)    │ ──▶ │ guard (code, characters only)│ ──▶ │ reply + figure cards (code):   │
 │ ask_reply: words │     │ no digit outside {f1}; known │     │ value, what, dates, entries    │
 │ in the question's│     │ labels; every chosen label   │     └────────────────────────────────┘
 │ language/script  │     └──────────────────────────────┘
 └──────────────────┘
```

1. **The model reads; tools compute.** The step model chooses one tool at a time: `find_records`, `balance`, `stock`, `sales`, `purchases`, `expenses`, `profit`, `money_in`, `ranking`, `party_entries`, `entry_detail`, `difference`, `search_help`, `query`, then `finish`. Every tool is reviewed, parameterised SQL over migration 010's `ask` views, except `query`.
2. **Guarded SQL when no tool fits** (owner, stage 1). `query(sql)` accepts one `SELECT` over `ask.*`, allowed functions only, with a row limit, run as `qwiklog_ask_reader` in a read-only transaction with a 3-second timeout. A second rejected query ends the question. On by default but never authoritative (owner, 4 December 2026): its figures are `u` labels, shown only as unverified with a code-made marker; it mainly finds which records or days matter, and fixed tools give the figures (build plan, task 4.4).
3. **Refs and labels, never raw IDs or figures.** Tools return records as `r1`, figures as `f1` and dates as `d1`. `finish` names labels; code accepts only labels a tool returned in this question.
4. **Periods are typed; code makes the dates.** Monday weeks, Asia/Karachi. Every figure's label carries the dates used, and the reply says them.
5. **The reply is the model's words with the code's figures.** The reply model sees the question, the status and each chosen label's description, not the figures. It writes in the question's language and script. Code rejects any digit of any script outside a label, then puts the figures in.
6. **Help questions** are answered from a knowledge base of English passages with Roman Urdu and Urdu `asks`, found by a local embedding model (BGE-M3 in the lab). A passage never supplies a figure.
7. **Follow-ups** ("aur Islam ka?") carry the last three turns' refs and label descriptions in the signed continuation token; the model reads the follow-up against them.
8. **Refusals:** a change to the books (there is no writing tool), the future, another shop. The model refuses with a reason from a fixed list.
9. **LangGraph is only the runner,** as for entry: no checkpointer, no LangChain models, every call through the gateway's quota and audit.

## Three questions, walked through

**"Aslam se abhi kitne paise lene hain?"** (Roman Urdu, the lab's Q01; answered correctly by every form and model.)
step → `find_records(customer, ["Aslam", "اسلم"])` → `r1: Aslam (customer, exact match)`, `r2: Islam (customer)`.
step → `balance(r1)` → `f1: Aslam owes Rs 4,160.00 now`.
step → `finish(answered, [f1])`.
reply model writes "Aslam ka udhaar {f1} hai." → guard passes → "Aslam ka udhaar Rs 4,160.00 hai." (the live reply, gpt-oss-20b and Qwen alike) with a card for `f1` linking Aslam's entries. The near-twin Islam was offered but not chosen, because the prompt says one exact match is used and similar names are alternatives (a rule added after the first pilot asked a needless question here; recorded as development-set tuning).

**"Is hafte aur pichlay hafte ki sale ka farq?"** (Q18.)
step → `sales({kind: this_week}, null, amount)` → `f1: Net sales Mon 30 Nov to Thu 3 Dec: Rs 5,600.00`.
step → `sales({kind: last_week}, null, amount)` → `f2: Net sales Mon 23 Nov to Sun 29 Nov: Rs 8,840.00`.
step → `difference(f1, f2)` → `f3: Rs -3,240.00 (f1 minus f2)`.
step → `finish(answered, [f3])`. Code computed every figure, including the difference; the model only chose which. In the live run (gpt-oss-20b, form A, these exact calls) it named only `f3`, so the reply would give the difference without the two week totals: scored **partial**, not wrong. With `[f1, f2, f3]` the reply would be "Is hafte ki sale {f1} hai, pichlay hafte {f2} thi, yaani {f3} ka farq." The agent's instructions should ask for every figure the question names.

**"November mein kis din sab se zyada sale hui?"** (S02, no fixed tool groups sales by day.)
step → `query("SELECT business_date, SUM(net_paisa) … FROM ask.sale_lines WHERE business_date BETWEEN '2026-11-01' AND '2026-11-30' GROUP BY business_date ORDER BY 2 DESC LIMIT 1")` → the guard accepts it (one SELECT, `ask.sale_lines`, allowed functions, limit) → `d1: 2026-11-06`, `f1: Rs 4,900.00` → `finish(answered, [d1])`. Correct on gpt-oss-120b. The same run's S01 (customers who bought sugar in November and still owe) used the step limit without answering: the risk the gate must measure.

## Measured

A pilot on the second Groq account, 3 December 2026, against a two-month fixture shop; full tables in the [report](../research/ask-pipeline-report.md), section 4. Small samples: read as direction, not proof.

| | Result |
| --- | --- |
| Offline checks (no model) | 60 of 60 pass: every tool gives the gold figure, no other shop's figure by tool or SQL, 27 SQL attacks rejected, the reply guard rejects digits in every script |
| Everyday questions (Q01 balance, Q22 last payment date) | Correct on every form and model tried (5 runs) |
| Agent pilot, all runs | 21 question runs: 14 correct, 1 partial (right figures, one left out), 1 silent wrong (SQL), 1 needless clarification, 3 errors (two step limits, one refused reply), 1 list read by hand and found incomplete (SQL) |
| Steps Groq refused | Form A, gpt-oss-20b: 2 of 29. Form B (strict), gpt-oss-20b: 12 of 20 (it answers with a tool call). Form B (strict), Qwen: 8 of 18 |
| Silent wrong answers | One, from the SQL tool (S04 counted credit purchases for credit bills). None from fixed tools |
| Replies | Every reply in the question's language passed the guard and was filled by code (about 400 tokens) |
| Periods (40 phrases) | gpt-oss-20b 33/40 (3 silent wrong, all date arithmetic); with a calendar in the prompt 32/40 (1 silent wrong) |
| Help retrieval (85 questions) | BGE-M3 over passages plus `asks`: right passage in the top 3 for 92%, no model call; 105 ms, 2 GB memory |
| Cost | 10,000 to 12,500 tokens and 3 to 6 calls a question: about 16 to 20 questions a day on one model's free allowance |

**Choices, with the owner's decisions of 4 December 2026 (the gate, build plan 4.9, confirms the model and periods):**

- **Step format: native tool calls (form A) only**, decided by the owner. Form B is not built; it is reconsidered only if form A fails the gate.
- **Agent model: gpt-oss-20b**, provisional until the gate. Reply model: gpt-oss-20b or Qwen (both passed the guard).
- **Periods: the typed period plus a calendar in the prompt** (v3), provisionally: fewer silent wrong dates, more refused replies.
- **SQL tool: ON by default, but never authoritative.** Its figures are `u` labels, shown only as unverified with a code-made marker: "Worked out by a search the app could not check. Open the entries to confirm." It mainly finds which records and days matter, so the fixed tools give the figures (build plan 4.4).
- **Who may ask:** Ask is for the shop owner; viewers are decided in Phase 2.
- **Help retrieval: BGE-M3 over passages plus `asks`.**

## What this reverses or replaces

- **1 December 2026, "No MCP server, and the model does not call tools"**: reversed for Ask; permitted for entry later (owner, 3 December 2026). Entry does not change now. ADR 004 carries a pointer.
- **Phase 4's method** ("the model produces a typed plan, and code builds and validates the SQL"; build plan section 11 task 3): replaced by tools and guarded SQL.
- **Today's Ask** (`ask/questions.py`, the word lists and fuzzy ranking in `reporting/language.py`, `intent._rank`, English templates in `reporting/answer.py`): removed once the new path matches or beats it (task 4.10). This also ends two code word lists that break "no code interprets the user's language".
- **The privacy line:** ledger figures and names now go to Groq with tool results. Accepted for development only (owner, stage 1).

## Fallbacks added by this decision

To be added to the build plan's register (what triggers it, what happens, why):

1. **Invalid step re-asked.** Trigger: Groq refuses the model's step (`json_validate_failed`, `tool_use_failed`, `output_parse_failed`) or the step names an unknown tool, ref or label. What happens: the error goes back to the model as that step's result; it counts toward the 6-call limit. Why: the same loop, not a substitute path; invalid steps are frequent on some forms (measured above).
2. **SQL when no tool fits.** Trigger: the model calls `query`. What happens: guarded, read-only SQL over `ask.*`. Why: the owner chose it for questions the tools cannot answer; its figures are `u` labels shown only as unverified, with the code-made marker "Worked out by a search the app could not check. Open the entries to confirm.", so a wrong SQL figure is never presented as checked.
3. **Reply re-asked once.** Trigger: the reply breaks the guard. What happens: one re-ask with the problems; a second failure is a clear error, and the figure cards (code-made) are still shown. Why: a computed figure should not be hidden by a sentence that failed a character check.
4. **JSON-object mode for Qwen, in every role, entry included.** Trigger: the model is Qwen. What happens: the schema goes in the instructions, code validates the reply's shape, a wrong shape gets one re-ask, then a clear error. Built in task G1 (branch `fix/qwen-json-mode`): a second refusal is a 502; a second wrong shape returns to the caller, whose own check fails it. Why: Groq refused Qwen's strict replies on 4 of 22 of the product's own question calls on 3 to 4 December 2026 (0 of 22 on 1 December); JSON-object mode had none refused with the same readings (report, section 4).

Found, kept from today's design: none of today's Ask fallbacks carries over; its two registered question fallbacks go with its code (task 4.10).

## Rejected

- **The whole ledger or catalogue in the prompt:** too many tokens; leaks other records.
- **Text-to-SQL as the main path:** small open models write correct SQL about half the time on BIRD (entry report); fixed tools are reviewed code. SQL is only the last resort.
- **A model judge of the reply:** the guard checks the one thing that matters for money (no figure written by a model) by characters, with no extra call.
- **MCP:** a process boundary with no capability the tools need.
- **BM25 or small embedding models alone for help:** far worse on Roman Urdu and Urdu script in the lab (report, X1).
- **gpt-oss-120b as a product model:** owner: overkill. Used in the lab only as a reference.

## Amended 5 December 2026

Part 1 covers the tools and labels. It brings this ADR into line with the build plan and the [Phase 4 plan](../implementation/phases/phase-4-ask.md) before any tool is built. Part 2 covers the model role defaults and is written when task G4a merges.

### Part 1: tools and labels

**The tool list.** These replace the list in Decision, point 1. Every tool except `query` and `search_help` is fixed, parameterised SQL over the `ask` views of migration 010, and runs as `qwiklog_ask_reader` (Phase 4 plan, section 9.2).

| Tool | What it answers |
| --- | --- |
| `find_records(kind: product \| party, search_words)` | Products, or parties of **every role**, customer and supplier. The role comes from the record found ("Noor ko kitne dene hain"). The single exact match is used, and similar names are listed as alternatives |
| `balance(party, period)` | What a customer owes, or what the shop owes a supplier, now or as of a day |
| `stock(product)` | The quantity on hand and its value at average cost |
| `sales(period, product, measure)` | Net sales by default; also gross and returned, for the whole shop or one product. Returned goods count as returned, whether resalable or damaged |
| `sales_by_day(period, top)` | **New.** Net sales per day, best first (the lab's S02, which needed SQL) |
| `sales_by_customer(period, top)` | **New.** Net sales per named customer (S03) |
| `credit_bills(period, party)` | **New.** The count, the total and the unpaid part of credit **sales** bills (S04, where the SQL counted credit purchases) |
| `purchases(period, product, party)` | Purchase bill totals before returns, net of reversals, and what was returned to suppliers |
| `expenses(period, category)` | Paid expenses, all or one category. The category is checked against the shop's own categories |
| `profit(period)` | The eleven lines of `reports.profit`, in order |
| `money_in(tender, period)` | The balance of cash, bank or wallet, now or as of a day |
| `ranking(measure, period, top)` | Top customers, suppliers or products |
| `party_entries(party, kind, period, last)` | A party's entries, newest first. Reversed entries and reversals are left out |
| `entry_detail(entry)` | One entry's lines |
| `difference(a, b)` | `a - b`, computed by PostgreSQL. A difference that uses a `u` label is a `u` label |
| `search_help(words)` | Up to three help passages. The tool exists only when a help index is configured |
| `query(sql, purpose)` | Guarded SQL when no tool fits. Its figures are unchecked (`u` labels) |
| `finish(...)` | Ends the question, and is checked by code |

**Labels.** Code makes every label, and a model only points at one. There are five kinds:
- **`r` is a record:** a product, a party, or an entry. It is also how a name with digits ("Red Tea 95 g") reaches a reply: as `{r3}`, which code fills, never as text.
- **`f` is a figure** made by a fixed tool.
- **`d` is a date.**
- **`u` is an unchecked figure** from `query`. It is shown only as unverified, with the code-made marker "Worked out by a search the app could not check. Open the entries to confirm."
- **`h` is a help passage.** A passage states no figure of the shop.

A label's description holds no digit and no figure. Every `r`, `f` and `d` label carries `from_search`. Labels live for one question and, through the signed thread token, for its follow-ups (Phase 4 plan, section 2.1).

**Corrections and the decisions of 4 December 2026, restated:**
- "What this reverses or replaces" names `intent._rank`. The function is `_rank` in `reporting/language.py`, which `ask/questions.py` imports. It goes with today's Ask (task 4.10).
- The step format is native tool calls only (form A). Form B is not built.
- The agent model is `openai/gpt-oss-20b`, provisional until the gate.
- `QWIKLOG_ASK_SQL` is on by default. Its figures are never authoritative.
- Viewers cannot ask. Ask needs `model.use`, which only owners hold (Phase 2, ADR 003 D10, which waits for the owner's answer).

**Fallbacks.** These rows are to be added to the register in build plan section 3, each when its step merges (Phase 4 plan, section 19):

| Register row | Added by |
| --- | --- |
| Invalid step re-asked (Ask). This covers Groq's three 400 codes, an unknown tool, ref or label, a name like `functions.finish`, more than one tool call, no tool call, and bad arguments. Each counts toward the six calls | Step 12 |
| SQL search when no tool fits (Ask), switch `QWIKLOG_ASK_SQL` | Step 11 |
| Ask SQL limit: no `LIMIT`, or a `LIMIT` above 51, is rewritten to `LIMIT 51`, and at most 20 rows are shown | Step 11 |
| Reply re-asked once (Ask) | Step 14 |
| Ask uses the single exact `find_records` match, and similar names are alternatives | Steps 7 and 12 |
| Ask step waits: on a 429 with `Retry-After` of 60 seconds or less, it waits and repeats, up to 120 seconds in all, and the wait is not counted as a call | Step 12 |
| Follow-up re-run: a carried figure is re-run with today's date | Step 13 |
| Legacy bearer actors: a pre-Phase-2 token asks as the owner | Step 13 (Phase 2's row) |

The three fallbacks of today's Ask are removed with `ask/questions.py`. Those are: the period taken from the words, a currency word given as a unit being ignored, and a stock or balance question with no date answered as of now.

### Part 2: role defaults

Not written yet. It is recorded when G4a merges: `ask_step` and `ask_reply` default to `openai/gpt-oss-20b`, and every other role uses `QWIKLOG_GROQ_MODEL` unless its own variable is set.

## Gate result

Left empty. Step 20 records the gate (build plan task 4.9): the model and the periods it confirms, the scores, and the owner's decision.
