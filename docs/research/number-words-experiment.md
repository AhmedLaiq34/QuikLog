> **Partly stale, marked 2 December 2026.** Written 1 December 2026; newer changes have since made parts of it out of date. Its first section, how today's product handled spoken numbers, describes the pipeline before pull request 15 and the entry graph. The measurements of how the model reads number words still stand. For the current state, see [ADR 004](../decisions/004-entry-graph.md).

# Can the model read number words? (1 December 2026)

**Answer: not reliably above 20.** In today's product a price said in words can reach the draft card wrong, with no warning.

## Today's product

Six sentences ("Aslam ko ek doodh pachpan mein becha") through the real entry prompt and checks, on `qwen/qwen3.8-27b`:

| Said | Value | On the card | Warning |
| --- | --- | --- | --- |
| pachpan | 55 | 50 | none |
| pachees | 25 | 50 | none |
| پچپن | 55 | 50 | none |
| dhai sau | 250 | 150 | none |
| painsath | 65 | blank | unrelated (unit) |
| pachaasi | 85 | blank | unrelated (unit) |

None was right. Four showed a wrong price as if the shopkeeper had said it. Code checks a number only when the quoted words contain digits.

## Wider test

168 sentences, ten per call, read twice: A extracts quantity and price, B lists every number heard. A counts as right if the number appears in either field, because the "X ka sabun" sentences are ambiguous.

| Group | Sentences | A right | B right | Both gave the same wrong number |
| --- | --- | --- | --- | --- |
| Roman Urdu 1 to 20 | 20 | 15 | 18 | 2 |
| Roman Urdu 21 to 99 | 79 | 12 | 15 | 30 |
| Urdu script 11 to 20 | 10 | 9 | 10 | 0 |
| Urdu script 21 to 99 | 23 | 12 | 11 | 4 |
| Compounds (sau, hazaar, sawa, paune) | 14 | 9 | 8 | 3 |
| Spelling variants (pachpun, chabbis) | 12 | 6 | 6 | 4 |
| Fraction quantities (aadha, dedh, paune) | 8 | 5 | 4 | 1 |
| All (with 150 and 250 in Urdu script) | 168 | 70 | 74 | 44 |

Control for batching: 20 Roman Urdu numbers from 21 to 99, one per call. `qwen/qwen3.8-27b` got 3 right, `openai/gpt-oss-120b` got 5.

## What it means

- A second reading by the same model does not catch this: it often makes the identical mistake. The two-reading design in the [entry pipeline report](entry-pipeline-report.md) can still catch a dropped number, not a misread one.
- Digits are not affected by this finding.

## Limits

One run each, temperature 0. The sentences and Roman spellings were written by the assistant, not collected from shopkeepers. Six sentences is very few for the product prompt. Not tried: a number list inside the prompt, reasoning switched on, other models beyond the one control.

## Files and cost

`research/number_words.py` (`--live`, `--single`), `research/number_words_product.py`, replies in `research/results/number-words-*.jsonl`. About 34,000 tokens from the research allowance.

## Follow-up: a 1 to 100 list in the system prompt (owner's suggestion, same day)

**It fixes most of the reading when reading numbers is the only job, and much less inside today's entry prompt.** The list is Roman Urdu 1 to 100 and adds about 680 tokens to a call.

Number-listing call, 20 numbers from 21 to 97, ten sentences per call:

| Spelling in the sentence | Without the list | With the list |
| --- | --- | --- |
| Same as the list ("sattaavan") | 4 of 20 | 20 of 20 |
| Different from the list ("satawan") | 5 of 20 | 18 of 20 (wrong: tentis read 23, sentis read 27) |

Real entry prompt and checks, one sentence per call:

| Said | Value | Without the list | With the list |
| --- | --- | --- | --- |
| pachpan | 55 | 50 | 55 |
| pachaasi | 85 | blank | 85 |
| painsath | 65 | blank | **56** |
| pachees | 25 | 50 | **50** |
| پچپن | 55 | 50 | **50** |
| dhai sau | 250 | 150 | **150** |

The list has no Urdu script and no compounds. Not tested: the number-listing call with one sentence at a time, an Urdu-script list, compounds in the list, the list's effect on other fields or on quantities. 20 numbers, one run, spellings written by the assistant. About 15,000 tokens (`research/number_words_list.py`).

## What was built (1 December 2026, branch `phase-0/15-number-reader`)

An amount of money quoted without digits is no longer filled in. A second call (`capture/numbers.py`) holds the 1 to 100 lists in Roman and Urdu script plus the sau, hazaar, sawa, paune, saadhe, dedh and dhai words, and its answer is offered on the card ("You said 'pachpan'. Use PKR 55.00"). Amounts in digits are handled as before, with no second call.

**Number reader alone** (`research/number_reader_eval.py`, ten phrases a call):

| Group | Right |
| --- | --- |
| Roman, spelled as in the list | 20 of 20 |
| Roman, spelled differently | 19 of 20 |
| Urdu script (in the list, so not held out) | 35 of 35 |
| Compounds it had no example of | 15 of 15 |
| Other spelling variants | 9 of 12 |
| Phrases that are not amounts | 6 of 6 |
| **All** | **104 of 108** |

That run used the instructions before the reply example below. Repeated on the final instructions: **106 of 108** (other spelling variants 11 of 12, all else the same; replies in `research/results/number-reader-eval-final-prompt-2026-12-01.jsonl`). The only misses were "tentis" (33 read as 35) and "pachees" (25 read as 50).

**Two defects found only by running whole sentences live**, both fixed:
1. With one phrase per call the reader wrote broken replies and returned nothing for 4 of 5 spoken prices. Its instructions never showed the reply format. Adding an example fixed 5 of 5 retried phrases.
2. The entry reading returned "painsath", "pachaasi" and "satawan" as the **unit**, so no price reached the reader. Such a unit is now sent to it.

**Whole pipeline** (`research/number_pipeline_live.py`), after both fixes: 9 of 9 spoken prices offered correctly (55, 65, 85, 25, 250, 21, 57, 125, and 55 in Urdu script), none filled by itself; a price in digits filled as before; a sentence with no price took the catalogue price. **These sentences share one shape ("Aslam ko ek doodh X mein becha") and the fixes were made after seeing them, so this is not an accuracy figure.**

**Cost:** a spoken-amount entry takes about 2,640 tokens in 2 calls (entry about 810, reader about 1,820), against about 810 with digits. On the account's limits that is about 75 spoken-price entries a day, 2 to 3 a minute, and about 38 a day within one shop's 100,000-token allowance. The gateway reserved about 25% too little input for the reader, because Urdu script takes more tokens per byte than its estimate assumes. When the reader call is refused for quota, the whole entry is refused and retrying reads the entry again.

**Not covered:** quantities said in words (still filled from the entry reading); amounts mixing digits and words ("5 sau" is left blank with "could not be verified", with no suggestion); a price the entry reading drops completely; other sentence shapes, multi-item entries, and voice.

**Effect on the saved evaluation:** entries went from 26 to 25 exact (and 23 to 22 on the earlier replies). In case 008, a cash sale priced in words, the cash total is no longer worked out, because the price is not confirmed yet. The test floors were lowered for that reason.

Today's live testing used about 165,000 of the account's 200,000 daily tokens, charged as research. The research allowance (default 50,000) was raised for these runs only by environment variable.
