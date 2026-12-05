# ADR 004: The entry graph (part 1)

Status: built and smoke-tested on 2 December 2026. Merged into main on 2 December 2026 (PRs 17 and 18) with the owner's approval.
Part 2 (recognising every transaction kind, Phase 3) is not written yet.

## Decision

An entry is read by a LangGraph pipeline whose edges are set by code, not by a model:

1. **read** (model): the transaction, each quoted name and number, search words in Roman and Urdu script.
2. **lookup** (code): `vocabulary.lookup.find` returns up to eight of the shop's products and parties like those words, using PostgreSQL `pg_trgm`.
3. **numbers** (model, only when a number is said in words): a second reading of those numbers.
4. **review** (model, a different prompt, always runs): checks the draft against the words and points at records by label (`p1`, `c1`). It answers in rupees.
5. **guard** (code): checks quotes, digits, offered labels, agreement between the readings and arithmetic, then makes the draft card.

Why this shape:

- **Tools without MCP.** (For Ask, [ADR 006](006-ask-agent.md), 3 December 2026, reverses "the model never calls the database": the Ask agent calls read-only tools. Entry is unchanged; tool calling is permitted for it later, by the owner's decision.) The model never calls the database. Code runs the lookup between two reads and hands the result over as labelled candidates. Groq cannot combine strict structured output with tool calls, and a tool loop is slower and harder to test. MCP would add a process boundary and no capability here.
- **Nothing is guessed.** The guard never fills a spoken amount. It offers the values the readings produced and the owner taps one. A quantity said in words is filled only when the number reader and the review agree. When two records could be meant, it offers both.
- **One merged review.** The review also catches the digit, total-as-price and kind mistakes, in the same call that checks the records. A separate judge call per concern would cost another call each.
- **Each step is recorded** in `interpretation_steps` (migration 007), with the model, prompt hash, tokens and latency. `manage purge-audit` clears the stored inputs and raw outputs.
- **LangGraph is only the runner.** There is no LangChain model integration, no checkpointer, and LangSmith tracing is forced off. Every call goes through the gateway, so quota and audit are unchanged.

## Measured (live, 15 sentences, `qwen/qwen3.8-27b`, second Groq account)

A smoke test, not an accuracy figure: 15 sentences, one run. Results are saved in `evals/replies/graph-smoke-run1.jsonl`, `graph-smoke-run2.jsonl` (the seven sentences re-run after prompt fixes) and `graph-smoke-baseline.jsonl` (today's single-call pipeline on the same sentences).

| | Today (one call, `main`) | Graph |
| --- | ---: | ---: |
| Wrong value filled, no warning | 1 (25 kilo read as 50) | 0 |
| Wrong record chosen | 0 | 0 |
| Left blank or not offered when it should be | 8 | 2 |
| Right value offered for the owner to tap | 1 | 5 |
| Model calls per entry | 1.1 | 2.4 |
| Tokens per entry | 950 | 2,500 |
| Median model time per entry | 0.5 s | 1.5 s |

The review step fixed two values the reading got wrong (a spelled "pachees" and "pachpan") and gave one answer the guard did not use (a price the words did not state). The guard blanked one kind the reading had right ("diye" with "udhaar"): safe, but a loss.

## Costs and limits the owner should know

How to cut the cost without dropping a check, with a measured probe: [entry cost options](../research/entry-cost-options.md) (Phase 3 task 3.1).

- **Quota.** About 2,500 tokens an entry means about 80 entries a day on one account's Qwen allowance (200,000 tokens a day), against about 210 for the single call. The plan's estimate of 1,250 tokens was too low. Production would need a paid plan or more accounts; that remains out of scope.
- **At most 4 items per entry on Qwen.** The review's reply must fit Groq's output limit of 1,000 tokens a minute. A longer entry is refused with "Split it into entries of up to 4 items." The single-call pipeline accepted up to 4,000 characters. This is a regression and a fallback of a kind: it fails clearly rather than truncating. It is recorded in the build plan's fallback register.
- **Urdu script and fuzzy matching.** `pg_trgm` ignores Urdu script on a database with the C locale (the local cluster). Exact matches still work. CI and any UTF-8 database match fuzzily.
- **Synonyms.** The lookup finds similar spellings of the words the model writes as search words, not meanings. In the smoke test "chai" offered Red Tea 95 g and 190 g, because the model wrote "tea" among its search words and the shop had aliases ("chai 95"). A shop with no alias, or a word with no similar spelling, has not been tried. Phase 3 task 3.3 adds a question that offers the shop's own records or a new item.
- **Words said as numbers.** "5 sau" is protected only while the models flag that the amount was said in words. No code word list stands behind them, by design (code does not interpret the user's language).
- **Qwen is a Groq preview model** and may be withdrawn. The backups (`gpt-oss-20b`, `gpt-oss-120b`) were only checked for a working call, not for accuracy on this graph.
- **Latency** is about 1.5 s of model time an entry, three times today's.

## Fallbacks added by this decision

All are recorded in the build plan, section 3.

- A quantity said in words is filled in when two readings agree and the review does not differ.
- The review's price or amount is offered when the review says it was spoken in words.
- An entry of more than 4 items is refused, not shortened.

## Rejected

A translate-first call, model-written SQL, a tool-calling agent loop, the whole catalogue in the prompt, voting across samples, and a model judge on the finished draft. The research report has the reasons.
