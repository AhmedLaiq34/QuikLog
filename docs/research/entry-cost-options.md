# Cutting the entry graph's cost without losing accuracy (2 December 2026)

**Question.** The entry graph uses about 2,500 tokens an entry, so one Groq account reads about 80 entries a day, and Qwen's output limit refuses entries of more than 4 items. How do we get back to the single call's capacity, or better, while keeping all of the graph's checks?

**Short answer.** Most of the cost is not the design but where it runs and how its prompts are written. Groq gives each model its own daily allowance, and the graph puts all three calls on Qwen's. Spread the steps across models, tighten the prompts and make the review answer only with offered labels. On the measurements below, that brings capacity to about 200 entries a day and lifts the 4-item limit to about 8. It keeps every check, and the label rule removes one way an entry fails today. Two steps still need a measurement before they are adopted.

## Where the tokens go

Measured on 15 live smoke sentences (`qwen/qwen3.8-27b`, 2 December 2026), median per call:

| Step | Runs | Input | Output | Total | Share of an average entry |
| --- | --- | ---: | ---: | ---: | ---: |
| read | every entry | about 920 | about 150 | 1,074 | 42% |
| review | every entry | 597 | 109 | 706 | 28% |
| numbers | entries with a number said in words (6 of 15 here) | about 1,900 | 22 | 1,921 | 30% |

Three facts follow:

1. **The number reader is the most expensive call, and almost all of it is its instructions.** It writes 22 tokens and reads about 1,900. Most of that is the two lists of number words, 1 to 100 in Roman Urdu and in Urdu script. Urdu script costs about three times as many tokens per word.
2. **The account's limits are per model.** Qwen, `gpt-oss-120b` and `gpt-oss-20b` each have 200,000 tokens and 1,000 requests a day, and 8,000 tokens a minute ([ADR 001](../Phase%200%20Docs/001-groq-free-tier-measurements.md)). The graph uses only Qwen's pool, so two thirds of the free allowance sits idle.
3. **Cached tokens do not count toward Groq's limits,** but Groq caches only the `gpt-oss` models (prompt-caching page, read 2 December 2026). Caching needs the start of the prompt to be identical, so steps whose instructions are long and fixed gain the most on those models.

## Probe: the review on other models (2 December 2026)

The 15 saved review inputs were replayed with today's review prompt on three models. Each model saw the same words, draft and records. Data: `research/results/review-models-*.jsonl`, script `research/probes/review_models.py`. About 70,000 tokens from the second account's research allowance, 11,000 of them Qwen.

| Reviewer | Records right | Kind right | Values fixed | Wrong values suggested | Tokens per call (cached) |
| --- | ---: | ---: | ---: | ---: | ---: |
| Qwen (today) | 28 of 31 | 15 of 15 | 2 | 1 | 706 (0) |
| `gpt-oss-120b` | 2 of 31 | 15 of 15 | 2 | 2 | 1,344 (256) |
| `gpt-oss-20b` | 8 of 31 | 14 of 15 | 2 | 3 | 1,217 (51) |
| `gpt-oss-120b`, labels limited to those offered | **29 of 31** | 15 of 15 | 2 | 3 | 1,330 (444) |

What it shows:

- **Without a rule, the `gpt-oss` models write record names ("Milk") instead of labels ("p1").** The guard refuses a label it did not offer, so most of those entries would fail. **Qwen does it too:** on smoke-08 it wrote "Milk" and "Hina", which would have failed that entry with "chose a record it was not offered". In the live run Qwen happened to answer with labels.
- **Listing the allowed labels in the schema** (`enum`: the labels offered for this entry, plus "ask" and "none") fixed it: `gpt-oss-120b` then chose the right record 29 times in 31, one more than Qwen. Its two misses were cautious: "none" where the card should offer the teas, and "ask" where the party had no candidates.
- **Both reviewers fixed the same two misreadings** ("pachpan" 55, "pachees" 25). The idea that a second model family catches errors the first one repeats is plausible (the number experiment found the same model repeating its own misreading in 30 of 79 sentences), but these 15 sentences do not show it.
- **`gpt-oss-120b` suggested more wrong values:** "5 sau" as 5, "600 mein" for 4 bottles as the price, "150 ka" as a price. The guard never fills a review value, so these become extra wrong offers or warnings, not wrong books. Qwen made only the last of the three. A prompt example for "sau" and "mein" should fix the first two; this is to be measured.
- **`gpt-oss-120b` uses about twice the tokens of Qwen** (its reasoning and Groq's formatting), but a third of its input was cached and does not count. About 890 counted tokens a review, in a pool the graph does not use today.

The number reader with only the number words for the scripts present was also to be measured. The research allowance (150,000 tokens a day) ran out first, so it is still to run.

## The options

| # | Option | Saves | Accuracy | Evidence | Recommendation |
| --- | --- | --- | --- | --- | --- |
| 1 | **Labels limited to those offered,** in the review's schema | Nothing directly | **Better:** removes an entry failure seen in the replay | Probe | **Do it now**, on every model |
| 2 | **Review on `gpt-oss-120b`,** read and numbers stay on Qwen | About 700 Qwen tokens an entry, and most of Qwen's output per entry | Records as good, kind as good, more wrong suggestions until its prompt is tuned | Probe | **Do it**, after a prompt fix and a development-set run |
| 3 | **Number reader sends only the scripts used** (Roman list for a Roman phrase, Urdu for Urdu) | About 700 tokens a Roman call (estimated from prompt size) | No change expected: the missing list is for words that are not there | Not yet measured | **Do it** if the number-reader set scores the same (about 12,000 tokens) |
| 4 | **Prompt trims:** drop the schema titles on the read (the review already does), shorten the examples, tighten each reply limit to its measured need | About 100 tokens a read; reply limits decide how many items fit in a minute | None expected; the development set decides | Prompt sizes | **Do it** with option 2 |
| 5 | **Number reader on `gpt-oss-20b`** | All of its about 1,150 tokens move off Qwen, and its long fixed instructions are cacheable | Unknown: `gpt-oss-120b` read 5 of 20 numbers without the list; with the list, not measured | None | **Measure** (about 16,000 tokens, no Qwen). Adopt only at Qwen's score or better |
| 6 | **Remember owner-confirmed number phrases per shop.** When the owner taps "Use PKR 55" for "pachpan mein", store that exact phrase. Next time it is offered from the store without a model call | The number call on repeated phrases; grows with use | **Better:** the value is the owner's own | Design only | **Approved by the owner, 2 December 2026.** It is a stored lookup like an alias, not code reading language. Build with Phase 2's vocabulary (2.3) |
| 7 | Run the review only when a code check asks for it (a spelled number, an inexact or offered record, an issue, no kind) | About 700 tokens on plain entries | **A loss:** plain entries lose their second look. The review's two fixes here were on spelled numbers, but 15 sentences cannot show the rarer catches (a reversed sale or purchase, a total used as a price) | Smoke test only | **Not recommended.** Keep it in reserve if options 1 to 5 fall short |
| 8 | More Groq organisations, or a paid plan | Any amount | None | | Out of scope (zero spend; one organisation in production) |

**Owner's decision, 2 December 2026:** the order of options 1 to 6 is approved, including `gpt-oss` models for the review and the number reader; choosing the number-word list by script is allowed; option 6 is approved. The measurements below under "Next measurements" decide each step before it is adopted.

## What the recommended package gives

Capacity on one account, assuming 40% of entries have a number in words (the smoke share). "Counted" excludes cached tokens.

| | Qwen tokens an entry | `gpt-oss-120b` | `gpt-oss-20b` | Entries a day (the tightest pool) |
| --- | ---: | ---: | ---: | ---: |
| Single call (before the graph) | 950 | | | about 210 |
| Graph today | 2,550 | | | about 80 |
| Options 1, 3 and 4 | about 2,100 | | | about 95 |
| Options 1 to 4 | about 1,440 | about 890 | | about 140 |
| **Options 1 to 5** | **about 980** | **about 890** | about 560 | **about 200** |
| With option 6 | about 980 | about 890 | less, with use | about 200, and the number pool stops mattering |

**Longer entries.** Groq limits Qwen to 1,000 output tokens a minute and counts each call's reply limit when it starts. Today the read and review both write on Qwen, so 4 items is the safe maximum. With the review moved and the read's reply limit sized to its measured 80 to 90 tokens an item, about 8 items fit in a minute. The `gpt-oss` models showed no output limit (a 1,024-token reply limit was accepted). Above 8 items, the entry is read and reviewed in chunks of up to 8 items, or the owner is asked to split it. This is Phase 3 task 3.2.

**Latency.** The review on `gpt-oss-120b` took about 1.2 s against 0.7 s on Qwen. An entry would take about 2 s of model time.

## Risks

- `gpt-oss-120b`'s review values need a prompt fix, and the whole package needs a development-set run before it is adopted.
- Three models mean three ways to be withdrawn or changed. Qwen is already a preview model. Each step keeps its prompt and model under version and is re-measured when either changes (Track E).
- Groq's caching is "not guaranteed". The figures above use the share seen in the probe (about 43% of the review's input).

## Next measurements, in order (about 40,000 tokens, under 15,000 of them Qwen)

1. The number-reader set with option 3 on Qwen, and with the full list on `gpt-oss-20b` (option 5).
2. The review prompt with "sau" and "mein" examples and the label rule on `gpt-oss-120b`, replayed on the 15 saved inputs.
3. The Track E development set through the whole package. It is adopted if wrong values without a warning do not rise and records and kinds score at least as well as today.
