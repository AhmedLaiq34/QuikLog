> **Partly stale, marked 2 December 2026.** Written 1 December 2026; newer changes have since made parts of it out of date. It describes the single-call entry pipeline and its number reader. The entry graph replaced that pipeline on 2 December 2026. The history of what went wrong still stands. For the current state, see [ADR 004](../decisions/004-entry-graph.md).

# Phase 0 pipeline issues

What went wrong in the entry pipeline after Phase 0 closed, what was considered, and what was built. Written 1 December 2026. The fix was merged through pull request 15 (`835cdb4`). Next steps: [Phase_0_Handoff.md](Phase_0_Handoff.md).

An entry pipeline is the path from the shopkeeper's sentence to the card they approve.

## Summary

- **The problem:** a price said in words could appear wrong on the card with no warning. "Pachpan" (55) was shown as 50.
- **The fix:** when an amount holds no digits, a second model call reads only that number, with the Urdu number words in its instructions. The card offers its answer ("Use PKR 55.00"). It is never filled in by itself.
- **Not fixed:** quantities said in words, name matching for new spellings ("dudh"), and amounts mixing digits and words ("5 sau").

## Is this Phase 0 work?

**Partly.** The defect belongs to Phase 0, but the fix goes beyond it.

| | Where it belongs |
| --- | --- |
| The defect | **Phase 0.** Its goal was to fix defects that lose shop data or fail on headline sentences, and it shipped with this one. The completion report listed a gap in spotting number words, but understated it: it expected a marked list price, not an unmarked wrong price |
| The fix (a second model step that reads numbers) | **Phase 3** (Language entry): its "number handling" task and its design of a multi-step pipeline |
| The owner's rule that no code interprets the user's language | A change to the plan itself. It affects Phases 2, 3 and 4 |

Two plan gates were not followed. Phase 3 expects Phases 0 and 1 and task 2.3 to be merged first, and the owner to approve an architecture record (ADR 004) before building. Neither has happened. The owner asked for this step to be built early. ADR 004 still has to be written, and it should treat the number reader as one input, not as a settled design.

## The pipeline before and after

Before:

1. One model call reads the whole sentence.
2. Code checks the reply. A number is checked only if its quoted words contain digits.
3. Code matches names and fills gaps such as the list price.
4. The owner approves.

After, step 2 gains one branch: an amount quoted **without digits** is left blank and sent to a second model call, and the card offers the answer.

## Issues, options and decisions

### 1. Unlisted number words went unnoticed

Code used a word list to spot figures the draft had not used. A word missing from the list, such as "pachpan", passed unnoticed, so a sale could take the list price although another price was said.

| Considered | Outcome |
| --- | --- |
| Fill in only when every word in the sentence is explained | Safe, but it only notices an unknown word. It does not read the number |
| A complete number table in code, with a sound-alike key for spellings | Rejected: the owner ruled that no code may interpret the user's language |
| A separate model that translates Roman Urdu to English and repeats until sure | Rejected: a model's confidence is not reliable, and published tests show names and phrases corrupted by a translation step |

**Decision:** the owner's rule. Model steps read language. Code only checks shape, quotes, offered IDs and digits, and does the sums.

### 2. Names match only when spelled as saved

"Doodh" finds Milk; "dudh" does not.

| Considered | Outcome |
| --- | --- |
| Send the whole catalogue to the model | Too large for the free plan at a few hundred products |
| Translate, then let the model write SQL | Rejected: small models write wrong SQL often, and generated SQL does not solve spelling |
| A tool-using agent loop | Rejected: inconsistent and several times the cost |
| Model writes search words, a fixed lookup returns a short list, model picks or asks | **Recommended, not built.** Planned for Phases 2 and 3 |

**Decision:** deferred. Today's exact matching is unchanged. See the [research report](../research/entry-pipeline-report.md).

### 3. The model misreads number words above 20

Tested on the real product: "pachpan" and "pachees" were shown as 50, and "dhai sau" as 150, with no warning. In a wider test, Roman Urdu numbers from 21 to 99 were mostly wrong.

| Considered | Result |
| --- | --- |
| A second reading by the same model to catch mistakes | Often the **same** wrong number (30 of 79 sentences) |
| A different free model | 5 of 20 against 3 of 20: no real help |
| Fill a price only from digits, and offer the list price as a button | Safe, but the owner types every spoken price. Not built in this form |
| The owner's idea: a 1 to 100 list inside the entry call | Only 2 of 6 right on the real entry call |
| The same list in a call that **only reads numbers** | 18 to 20 of 20, against 4 to 5 without it |

**Decision:** the owner's design, a separate number-reading call with Roman and Urdu lists and the sau, hazaar, sawa, paune, saadhe, dedh and dhai words. Its answer is a suggestion the owner taps.

### 4. The number reader returned nothing for a single phrase

It passed its first test, which sent ten phrases at a time. In the app it gets one, and then it often wrote broken replies.

| Considered | Result |
| --- | --- |
| An answer field that could be empty | Broken replies |
| Asking it to copy the words before answering | Still broken |
| Showing an example of the reply in its instructions | Fixed |

**Decision:** the example. Retested on the final instructions: 106 of 108 phrases.

### 5. A number word read as the unit

For "ek doodh painsath mein", the entry call returned the unit as "painsath" and no price, so the number reader was never asked.

**Decision:** a unit that is not a known unit, with no price and a quantity of 1, is sent to the number reader. If it reads a number, that is offered as the price.

### 6. Faults found while building, before release

| Fault | Fix |
| --- | --- |
| The second call overwrote the entry's audit record | The reader's call is recorded apart |
| A payment said in words was never sent to the reader | The payment is now read first |
| A word list still decided whether a payment phrase held a number | Removed; the number reader decides |
| A variable name clash made quote checks fail after the first call | Renamed |

## What was built

- `services/api/qwiklog/capture/numbers.py`: the number reader.
- `capture/provider.py`: sends amounts without digits to it.
- `ledger/review.py`: accepts the suggestion fields, which are shown and never posted.
- The draft card: "You said '...'. Use PKR ...", or "Type the amount."

## Evidence

| Check | Result |
| --- | --- |
| Backend, web and browser tests | 387, 3 and 18 pass |
| Number reader alone, ten phrases a call | 106 of 108. Missed "tentis" (33 read as 35) and "pachees" (25 read as 50) |
| Whole sentences, live | 9 of 9 spoken prices offered correctly, none filled by itself |

**Treat the live result with caution.** The nine sentences share one shape, and fixes 4 and 5 were made after seeing them fail. It is not an accuracy figure. Details: [number-words experiment](../research/number-words-experiment.md).

## Costs and trade-offs

- A spoken-amount entry takes about 2,640 tokens in two calls, against about 810 with digits. That is about 75 such entries a day on the account and 38 within one shop's allowance.
- If the second call is refused for quota, the whole entry is refused, and retrying reads the entry again.
- A cash sale priced in words no longer has its cash filled in. One evaluation case scores lower, and the test floors were lowered for it.
- The quota gateway reserves about 25% too little input for the reader, because Urdu script takes more tokens than its estimate assumes.

## Fallbacks

All are in the register in section 3 of the plan. Choices made while building are decisions 42 to 53 in [phase-0-decisions.md](phase-0-decisions.md).

- The reader finds no amount in a price or discount: the card asks the owner to type it.
- It finds none in a cash phrase ("paisay de diye"): the phrase is ignored, and the cash-words total may then apply.
- A "unit" that reads as a number is offered as the price.
- The list price is not used when a price was said in words.
- A failed reader call fails the whole entry with an error. There is no substitute path.

## Still open

1. **Other sentence shapes are untested:** two items, payments, different word order, voice.
2. **Quantities said in words** are filled unchecked.
3. **"5 sau" and "2 hazaar"** are left blank with no suggestion.
4. **A price the entry call drops completely** still gets the marked list price.
5. **Name matching** (issue 2).
6. **Number-word lists in code** (`capture/words.py`) and exact matching still break the owner's rule until Phase 3 replaces them.
7. **ADR 004** is not written.
