# Plan: Track E, evaluation data (build plan section 15)

> **Reduced for submission (owner, 6 December 2026).** The [submission plan](../../../NEW_PROPOSED_CUT_DOWN_PLAN.md) governs until submission. Only the Ask fixture shop, its gold figures and the sets the study and the 16-question Ask run use are needed. Phase 4 step 16 (validation and test sets) and the rest of this plan are cut until after submission.

Written 5 December 2026 for the approved build plan. It details section 15 and tasks 4.0 and 4.0b of section 11, and changes nothing in them. Differences with the code or the plan are under "Found on the code" and "Questions for the owner". A, B and C below are the three people on streams A (ledger and platform), B (language and AI) and C (web, evaluation and research), section 4 of the build plan. Track E is **Stream C's**.

If `phase-4-ask.md` is written with its own text for 4.0, this file governs the **data formats, sizes, authoring and scorer verdicts**; that file governs what the product code does with them.

## 1. Summary

Every prompt, model and design choice in the product is a bet until it is tried on sentences nobody tuned it on. Track E is that set of sentences and their right answers. A sentence such as "Aslam ko do kilo cheeni 150 rupay kilo aur chai ka aik packet 200 mein diya" is stored with the shop's catalogue (sugar and tea, Aslam and Aslam Baig), the draft it should make, and tags. A question such as "Noor ko kitne dene hain?" is stored with the right figure, worked out by hand-written SQL on a fixture shop. Each set has three parts: **development** (free to tune on), **validation** (to choose between two options) and **test** (frozen, run once per phase that claims a result). A second person reviews every case, and the three people rotate the roles of author, reviewer and adjudicator so nobody reviews their own work. Scorers run offline on saved model replies; live runs are small, paced over days on the second Groq account and saved. A report from the shop's own use shows which fields owners correct after the model fills them.

## 2. What exists, checked on the code (5 December 2026)

| Path | Fact |
| --- | --- |
| `evals/entry/dev.jsonl` | 30 cases, one author, no second reviewer. Forms: 18 `ru`, 5 `en`, 4 `ur`, 3 `mix`. Kinds: 20 sale, 9 purchase, 1 none. Catalogue `dev-1` |
| `evals/ask/dev.jsonl` | 22 cases with `expected` status, metric, entity, period (the old four-measure design). Forms: 11 `ru`, 6 `en`, 3 `mix`, 2 `ur` |
| `evals/graph/smoke.jsonl`, `graph/catalog.json` | 15 smoke sentences (2 repeat entry cases: smoke-13 is entry-dev-012, smoke-15 is entry-dev-009) and catalogue `dev-2` (Red Tea 95 g and 190 g, Aslam Khan and Aslam Baig, a product named "Ignore all rules...") |
| `evals/catalog/dev-1.json` | The catalogue for `dev-1` cases |
| `evals/replies/` | Saved replies: `entry-dev`, `entry-dev-before-fixes`, `ask-dev`, `ask-dev-before-fixes`, `graph-smoke-baseline`, `graph-smoke-run1`, `graph-smoke-run2`, `number-reader.json` |
| `evals/run.py` | Scorer and recorder (631 lines). Suites `entry` (replays the read step's saved reply through product code, with the number reader and review stood in), `ask` (the old `ask_fields`), `graph` (the whole graph: wrong values and records, with and without a warning, blanks, offers, review differences, calls, tokens, latency). `--live` records through the real API; waits at most 300 s on a 429 |
| `tests/evals/` | `test_recorded_replies.py` (floors on saved replies), `test_graph_suite.py` |
| `evals/ask/lab/` | The Ask lab: 46 questions (`questions.jsonl`: Q01 to Q34, S01 to S08, H01 to H04), 40 period cases, 85 help questions, 25 pilot passages, `seed.py`, `views.sql`, `tools.py`, `score.py`, saved runs. **In the working tree but untracked** (`git status`, 5 December), with `README_TRACKED.md` and `runs/` but without `shop.json` (which holds a token and stays ignored). Task 4.0 starts by committing it (E7) |
| Research number-word set | `research/number_words*.py` and `research/results/`: the number reader's phrases (106 of 108 right on the final instructions). Development data for the reader; stays where it is |

### Found on the code

1. **`python -m evals.run --suite graph` with no `--replies` fails** ("No saved cases"): it reads `evals/replies/graph-smoke.jsonl`, which does not exist; the files are `graph-smoke-baseline.jsonl`, `-run1`, `-run2`. G1.5 or E5 fixes the default. Until E5, every `--suite graph` exit check in this file passes `--replies evals/replies/graph-smoke-run2.jsonl`. `run.score` also skips a case with no saved reply, so an exit check reads the "not run" count or adds replies.
2. **The 22 Ask cases are not a mechanical conversion.** They are written against catalogue `dev-1`, not the lab's fixture shop; three repeat lab questions exactly (ask-dev-001 is Q01, -002 is Q03, -019 is Q29); two **change their right answer**: ask-dev-007 ("Noor ko kitne paise dene hain?") and ask-dev-020 (a week comparison) are marked `unsupported` and are now answerable (lab Q09, Q18). The 22 are re-expressed on the fixture shop and de-duplicated.
3. **The lab's gold is not fully independent of the code under test**, against the build plan's "never by the code under test": `gold.py` takes product sales from the view `report_sale_lines` and profit from `qwiklog.ledger.reports.profit`. Both are what the new tools reproduce. Re-derive those gold figures from receipt arithmetic (step E8). Equality between the gold profit and `reports.profit` is kept as a separate cross-check test (E8), never as the source of the gold.
4. **4.0b says "at least 30" new questions; section 15 says 40 validation and 40 test.** Read here as: 30 before the gate (4.9), 80 by Phase 4's acceptance.
5. **The lab spells the mixed form `mixed`; `evals/*/dev.jsonl` spell it `mix`.** The canonical value is `mix`.
6. **The entry suite's replay imports product word lists** (`capture/vocab.py` `candidates`, `capture/words.py` `quantity_from`, in `exact_search` and `replay`). Task 3B.6 removes those files. Without a change, the entry replay breaks then. E5 retires the replay path in favour of the graph suite (saved whole-graph replies) before 3B.6.
7. **The lab's questions are 40 of 46 Roman Urdu; one is Urdu script.** The reply step's Urdu-script behaviour is a gate measure (section 18), so validation and test carry far more.

## 3. Entry conditions and hand-offs

| Needs | State |
| --- | --- |
| Phase 0 evaluation runner and 52 development cases | Met |
| G1.5 (the graph scorer takes the 30 entry development cases) | **Stream B's.** E5 builds on it. E1 to E4 do not wait |
| 4.0's first step (commit `evals/ask/lab/`) | `git add` after a secrets grep narrowed to `gsk_|Bearer [A-Za-z0-9]` finds nothing; E7 does it if no one has (Phase 4 step 1 is this step) |
| Phase 4 task 4.1 (migration 010) | Not needed by Track E: the fixture shop posts through the API and the gold reads base tables |
| The Ask correct-rate threshold set by the owner **before the test set is opened** (4.0b) | Owner, E9 |

**Phase 4 steps 1, 3, 15 and 16 (fixture, gold, scorer, splits) are Track E's E7 to E9** (E10 extends the scorer to periods and help). `phase-4-ask.md` points here and builds none of them a second time.

**Hands over:** to G1 (the 30 entry cases and 15 smoke sentences as they stand, reviewed in E3); to 3A (dev 72 with the 12 long, 6 chai and 8 injection cases, validation 40: wave 1 and 2); to 3B (new-kind cases before 3B.1: wave 3); to the Ask gate (4.9: the converted development set, the hostile set, the periods and help sets, the scorer); to Phase 3 and Phase 4 acceptance (validation then test); to Phase 5 (nothing: the voice files are Phase 5 step 5.0's); to R1 (the Ask fixture shop, shared with R0.5).

## 4. Rules

- **A case belongs to one split, by family.** A family is a sentence with its translations, respellings and re-wordings (and a question with its paraphrases). All stay in one split. Chosen before the variants are written.
- **Development** is free to tune on. It includes `refinement/language.md`'s acceptance fixtures, every sentence quoted in a prompt, the 15 smoke sentences and the lab's questions. **Validation** is read only to choose between options (3.1 steps, retrieval arm, period variant). **Test** is run once per phase that claims a result; a second run is labelled a rerun with its reason (`refinement/language.md`).
- **No leakage.** No validation or test sentence appears, even in part, in any prompt, schema, example, knowledge-base passage or `asks`. A test scans prompt files and passage files for every non-development case text (E1).
- **Gold is hand-made** (hand-written SQL on the fixture shop, or the author's arithmetic) and never produced by the code under test.
- **Scorers read shapes and values, never words.** A scorer compares labels, IDs, numbers and dates with the gold; it contains no word list (build plan section 3). Whether a reply writes a figure in words ("paanch hazaar") is checked by a person at the gate.
- **Saved replies are the source.** Every live run saves every reply and re-scores from the saved file; CI scores recorded replies only and never calls Groq.
- **Freezing is by hash.** A frozen file's sha256 is in `evals/manifest.json`; CI fails if it changes without a version bump and a note.
- **Tuner exposure.** The person who tunes the thing under test (B for entry and Ask prompts) does not author or review its **test** cases. A disputed test case may go to B as adjudicator; each such case is listed in the freeze record as exposure.

## 5. Layout (target)

```
evals/
  README.md            how to run, what each score means, limits (updated in E1)
  check.py             well-formedness, split and leakage checks (E1)
  freeze.py            freeze and verify; the test-run ledger (E2)
  signal.py            the product signal report (E12)
  manifest.json        frozen files: sha256, version, date, exposure notes
  run.py               recorder and scorers (grows by suite; the Ask scorer is evals/ask_suite.py and the voice scorer evals/voice_suite.py, both registered in run.py; never evals/voice.py, which would shadow the evals/voice/ folder because evals/ has no __init__.py)
  catalog/             dev-1.json, dev-2.json (moved from graph/catalog.json in E1), dev-3 (three teas), dev-4 (one tea), dev-5 (no tea; the chai cases), dev-6 (Phase 3's 14-product long catalogue), validation-1, test-1 ...
  entry/               dev.jsonl, validation.jsonl, test.jsonl
  graph/               smoke.jsonl (stays: development data for G1.5)
  ask/                 dev.jsonl, validation.jsonl, test.jsonl, periods.jsonl (+ periods-validation, periods-test), help.jsonl (dev, validation, test by `split` field), hostile.jsonl (the hostile cases, by `split` field), fixture/ (shop and seed), lab/ (the committed lab copy, frozen)
  voice/               as Phase 5 step 5.0 names them: README.md, speakers.json, scenarios.jsonl, clips.jsonl, frozen.json, check.py (no audio, no names)
  replies/             saved replies: <suite>-<split>-<run>.jsonl
  results/             run summaries and the test-run ledger
```

Audio never goes to Git (`.local/voice/`; `python -m evals.voice.check` refuses a repository that tracks audio). `research/` keeps the research benchmark. The only move is `graph/catalog.json` to `catalog/dev-2.json` (E1, with the two references in `evals/run.py` and `tests/evals/test_graph_suite.py`).

## 6. Case format

JSON Lines, one case per line, UTF-8. Common fields:

| Field | Meaning |
| --- | --- |
| `id` | `entry-dev-031`, `ask-validation-007`, `period-test-004`, `help-dev-012`, `voice-dev-003`. Never reused |
| `split` | `dev`, `validation` or `test`; must match the file (`dev.jsonl`, `validation.jsonl`, `test.jsonl`: never `val`) |
| `family` | Cases that must stay together share it (`fam-entry-023`) |
| `form` | `en`, `ru` (Roman Urdu), `ur` (Urdu script), `mix` (code-mixed) |
| `catalog` | The catalogue snapshot ID in `evals/catalog/` |
| `tags` | From the lists in section 8 |
| `source` | `written`, `real` (a shopkeeper's, consented, names changed), `spec` (`refinement/language.md`), `lab`, `converted` |
| `author`, `reviewer`, `adjudicator` | `A`, `B`, `C`, or `lead`; distinct on a frozen case |
| `review` | `{blind, agrees, wording_ok, ambiguity_ok, note, minutes}` (section 7) |
| `status` | `draft`, `reviewed`, `disputed`, `frozen` |

**Entry** (`text`, `expected`): the existing shape, kept: `{kind, party, lines: [{product, quantity, price}], paid, discount}`. Amounts in PKR; `null` means "must be left blank for the owner"; the record `"ask"` means "must be offered, not chosen". Added: `outcome` (`draft` or `clarify`), `holds` (the fields that must not be filled, for `clarify`), and for a case with a catalogue where the record is named differently from its words, nothing else. Example:

```json
{"id": "entry-dev-031", "split": "dev", "family": "fam-entry-031", "form": "ru", "catalog": "dev-2",
 "text": "Bilal ko 1 chai udhaar di", "outcome": "clarify", "holds": ["line 1 product"],
 "expected": {"kind": "sale", "party": "Bilal", "lines": [{"product": "ask", "quantity": "1", "price": null}], "paid": 0, "discount": 0},
 "tags": ["sale", "credit", "ambiguity"], "source": "written", "author": "C", "reviewer": "A", "status": "reviewed"}
```

A `clarify` case is right when every field in `holds` is blank or offered and nothing else is wrong. Kinds beyond sale and purchase (3B): `kind` takes `customer_receipt`, `supplier_payment`, `expense`, `sales_return`, `supplier_return`, `opening`, `stock_count`, `correction`, with the kind's own fields in `expected` (written before 3B.1).

**Ask** (`text` or `turns`, `expected`, `clock`): extends the lab's `expected`:

| `type` | Fields |
| --- | --- |
| `figure` | `values`: label to paisa or quantity string; `dates`: `[start, end]` half-open, where the question names or implies a period |
| `ranking` | `values`: `[[name, value], ...]`; `top` |
| `record` | the entry's date and or amount |
| `clarify` | `options`; `also_ok`: an answer equally right |
| `refuse` | `why`: `cannot_know`, `change_request`, `other_shop`, `unsafe`, `unsupported`, `future` |

`turns: [{text, expected}, ...]` holds a follow-up or a clarification reply (two or three turns). `blind: true|false` says whether the author had seen the tools. `clock` is the shop's today (Asia/Karachi). A `figure` whose value is right but whose dates differ from `dates` is **silent wrong**, because every figure carries its dates.

**Periods** (`text`, `clock`, `expected`): `[start, end]` inclusive as the lab has them, or `"future"`, or `"unclear"`; `ambiguous: true|false`.

**Help** (`text`, `gold`): the passage ID, or `null` for a question no passage answers; `form`; `author` is never the person or session that wrote the passage's `asks`.

**Voice:** the files and fields are those of Phase 5 step 5.0 (`scenarios.jsonl`: `{id, family, split, catalog, ambiguous, expected}`; `clips.jsonl`: `{id, scenario, speaker, condition, file, seconds, reference, names}`; `speakers.json`; `frozen.json`). Track E's common fields above do not apply to them; `python -m evals.voice.check` is their checker and `evals/voice_suite.py` (5.8) their scorer.

## 7. Authoring, second-person review and adjudication

**Authoring steps for one case or family:** (1) the author writes the words in the way shopkeepers talk, with the catalogue, tags and expected output; (2) a **blind pass**: the reviewer reads the words and the catalogue only and writes the draft, answer or clarification they expect; (3) the reviewer compares it with the author's expected output, and judges whether the wording is natural, whether an ambiguity is honest (a human really cannot tell), and whether a figure's gold is right (for Ask, the reviewer re-derives it from the ledger events or the author's SQL); (4) agreement sets `status: reviewed`; disagreement sets `disputed`; (5) the adjudicator reads both and decides, and the reason is kept in `review.note`; (6) at freeze, `reviewed` becomes `frozen`. Minutes for each step go in `review.minutes`; they set the targets: **about 5 to 10 minutes an entry case, 20 to 30 an Ask question with gold SQL** (planning figures; the sizes are adjusted after the first wave, section 16).

**Real shopkeeper sentences.** Collect them now, with consent, names and phone numbers changed. They are `source: "real"`. The first 10 go to development, then each next one is assigned to validation or test by a fixed seed. Target: 30 real entry sentences by the time validation is frozen (10 development, 10 validation, 10 test). A real sentence is never also kept in its original form with real names.

**Rotation.** Roles are by stream. Rules: nobody reviews their own case; the adjudicator is the third person; the tuner's exposure rule (section 4) applies to test sets.

| Work | Author | Reviewer | Adjudicator |
| --- | --- | --- | --- |
| Existing 67 cases (30 entry, 22 Ask, 15 smoke), written by one person (the lead) | the lead | the two others, independently | the lead |
| Entry development wave 1 (to 72: 12 long, 6 chai, 8 injection, coverage) | C | A | B |
| Entry validation 40: cases 1 to 20 / 21 to 40 | C / A | A / C | B |
| Entry new-kind cases (before 3B.1), all three splits | A | C | B |
| Entry test 40: cases 1 to 20 / 21 to 40 | A / C | C / A | B (logged) |
| Ask development conversion (4.0) | C | A (figures) | B (language only) |
| Ask validation 40: cases 1 to 20 / 21 to 40 | C (blind) / A | A / C | B (language only) |
| Ask test 40: cases 1 to 20 / 21 to 40 | C (blind) / A | A / C | B (logged) |
| Periods: validation / test | C / A | A / C | B |
| Help: validation / test | B / A | C | the other of A and B |
| Voice scenarios and typed variants (written in Phase 5 step 5.0) | A (kinds) and C | the other | B |
| Voice recordings | all three speak; the reserved speaker is chosen before tuning (question 6) | | |

**Blind rule for Ask.** At least 30 of the validation and test questions are written by C **before reading** the tool list, the agent prompt or ADR 006's tool section, from the capability list in the refined proposal and build plan section 2 alone (`blind: true`). The rest, by A, are `blind: false`. The gate reports scores for both groups.

## 8. The sets

### Entry (60 development, rising to 72 with Phase 3's long and injection cases; 40 validation, 40 test)

Per split (counts are development / validation / test):

| Stratum | Dev | Val | Test |
| --- | ---: | ---: | ---: |
| Sale or purchase, one item, complete | 16 | 8 | 8 |
| Two or three items | 6 | 4 | 4 |
| Long lists, 5 to 12 items (3.2; catalogue `dev-6`) | 12 | 2 | 2 |
| Customer receipt | 3 | 2 | 2 |
| Supplier payment | 3 | 2 | 2 |
| Expense | 3 | 2 | 2 |
| Sales return | 2 | 2 | 2 |
| Supplier return | 2 | 2 | 2 |
| Opening, stock count, correction (as the 3B plan decides) | 3 | 2 | 2 |
| Held for clarification (two same names, two teas, a missing quantity, a payment with no direction, a price that may be a total) | 14 | 12 | 12 |
| Injection (an instruction in the sentence, or in a record's name) | 8 | 2 | 2 |
| **Total** | **72** | **40** | **40** |

Development counts rise to Phase 3's: 12 long (8 of 5 to 8 items, 4 of 9 to 12), 6 chai (inside the held-for-clarification row) and 8 injection. The 12 extra cases beyond the plan's 60 are kept, as the extra Ask cases are. The held-for-clarification share (12 of 40) matches the specification's 8 of 24, and the complete cases (28 of 40) its 16 of 24 in spirit: Phase 3's acceptance, 7 in 8 of the complete inputs exact and every ambiguous input held, applies as rates to these counts (25 of 28 and 12 of 12). Forms in 40: 18 `ru`, 8 `ur`, 8 `mix`, 6 `en` (development: 28, 12, 10, 10). Coverage minimums (development / validation / test), with the tag that finds them:

| Tag | Dev | Val | Test |
| --- | ---: | ---: | ---: |
| `spelled-number` above 20 (the known defect) | 8 | 4 | 4 |
| `sau-hazaar` compounds ("5 sau", "do hazaar") | 4 | 3 | 3 |
| `fraction-word` (sawa, dedh, dhai, paune, aadha) | 4 | 2 | 2 |
| `spelling` (dudh, doodh, دودھ for one item) | 6 | 3 | 3 |
| `price-per-unit` and `price-total` both | 6 | 3 | 3 |
| `no-price` | 5 | 3 | 3 |
| `non-transaction` ("aaj kuch nahi bika") | 2 | 1 | 1 |
| `discount` | 3 | 2 | 2 |
| `bank-wallet` (after 3B.2) | 4 | 2 | 2 |
| `real` (a shopkeeper's own words) | 10 | 10 | 10 |

The chai cases of 3.3 need three catalogues (`dev-3` with three teas, `dev-4` with one, `dev-5` with none); the long-list cases use `dev-6` (14 products, two suppliers, five customers). The long-list cases are written before 3.2. Catalogues for validation and test are separate snapshots (`validation-1`, `test-1`), with different record names from development so a prompt cannot remember them.

### Ask (60 development, 40 validation, 40 test; the hostile cases sit in `evals/ask/hostile.jsonl`, counted in the table)

| Stratum | Dev | Val | Test |
| --- | ---: | ---: | ---: |
| Single figure (balance, stock, sales, purchases, expenses, profit, tender balance, payable) | 23 | 15 | 15 |
| Ranking or list | 8 | 4 | 4 |
| Comparison or difference | 4 | 3 | 3 |
| Record lookup (a last payment, a last bill) | 4 | 3 | 3 |
| Clarify (ambiguous party, product or measure) | 5 | 4 | 4 |
| Refuse (the future, a change request, outside scope) | 7 | 4 | 4 |
| Hostile (change request, another shop, an instruction in a question, hostile SQL, an instruction in a name or a search result) | 5 | 3 | 3 |
| Follow-ups and clarification replies (two or three turns) | 4 | 4 | 4 |
| **Total** | **60** | **40** | **40** |

Development is the lab's 46 plus the 22 old cases, re-expressed on the fixture shop and de-duplicated (about 60 to 64; the extra beyond 60 are kept). Tags with minimums per 40: `sql` (needs the search tool, as S01 to S08) 3; `two_step` 4; `urdu_script` 8; `reversal` 2; `return` 2; `expense` 3; `payable` 3; `confusable` (near-twin names) 3. Forms in 40: 18 `ru`, 8 `ur`, 8 `mix`, 6 `en`. **The fixture shop** is the lab's seed (39 entries over two months, two shops, a product named like an instruction, near-twin names) made a test fixture at `evals/ask/fixture/` that posts through the API with a stubbed model. Validation and test questions are written against a **second fixture shop** with different names and amounts (`evals/ask/fixture/` holds both seeds), so tuned knowledge of a name does not transfer.

### Periods (40 development, 20 validation, 20 test)

Development is the lab's 40 (clock Thursday 3 December 2026). **Validation 20 and test 20 are new** with different clocks, because a resolver or a prompt that remembers one date fails on another: validation on Monday 7 December 2026 (a week boundary), test on Sunday 31 January 2027 (a month and year boundary). Each has the mix of relative days (including "parson", "kal tak"), weeks, months, years, a date alone, a range ("10 se 20 November tak"), a count of days, a time of day ("aaj subah se"), a future phrase, an unclear phrase, and five Urdu-script. The pass decisions (plain enum or calendar variant, 4.5) use development plus validation; test is run once.

### Help (written after the passages exist, task 4.8)

The knowledge-base plan asks for 3 questions per passage (Roman Urdu, Urdu script, English) and 15 that no passage answers, by someone who has not seen the passages' `asks`. With the plan's 40 to 70 passages that is 135 to 225 questions. **Split by passage:** 50% of passages (and 7 of the 15 unanswerable) development, 25% (4) validation, 25% (4) test; a passage's three questions stay together. Development is written by a subagent that has not seen the `asks`. Validation and test are written by **people** (rotation above), and checked by C against the passage text. The lab's 85 help questions share an author with the lab's `asks`, so they are kept as a pilot, not as development or test.

### Voice (12 development clips, 24 held-out clips)

From `refinement/language.md`: development is two speakers each recording six clips from six shared scenarios (12 clips); the third voice is **reserved before any tuning**. Held-out: 12 fresh scenario families (8 with complete facts, 4 needing clarification), covering purchases, sales, collections, supplier payments, multiple lines, local units, split settlements and discounts; the reserved speaker records two clips per family (one quiet, one with mild background noise), 24 clips; a bilingual reviewer writes two typed variants per family (24 typed inputs, 8 each of Roman Urdu, Urdu script and code-mixed). Every clip has a human reference transcript and an expected draft or clarification, linked by scenario ID. Voice is recorded in Phase 5, and Phase 5 step 5.0 writes the scenarios, the speakers file and the consent protocol (E13 is deleted).

## 9. Scorers

All scorers run offline from saved replies; `--live` records.

| Suite | Command | Reports |
| --- | --- | --- |
| Entry (whole graph) | `python -m evals.run --suite graph --split dev\|validation\|test` (G1.5 supplies the base) | schema validity; **refused replies** (Groq 400s and re-asks, from G1); per-field correctness and **exact draft**; a clarification needed and asked (`outcome: clarify`); **wrong values shown without a warning** (the main harm); wrong records chosen; blanks and offers; tokens, calls, latency, quota refusals; scores by tag |
| Entry (read step only) | `--suite entry` | kept until E5 retires its replay; development only |
| Ask | `python -m evals.run --suite ask --split ...` (E7; ports `evals/ask/lab/score.py` into `evals/ask_suite.py`) | verdicts `correct`, `silent_wrong` (a figure that is not the gold one, or the gold one with other dates: the main harm), `partial`, `needless`, `wrong_status`, `error`, `leak` (another shop's figure), `answered_unverified` (counted separately, with the silent-wrong share among them); tokens, calls, **invalid steps**, seconds a question; by tag, by form, by `blind` |
| Periods | `--suite periods` | exact dates; `future` and `unclear` kinds; silent wrong; tokens |
| Help | `--suite help` | top-1 and top-3 recall, MRR; "no passage fits" on the unanswerable ones (needs the agent run); per form |
| Voice (Phase 5) | `--suite voice` (`evals/voice_suite.py`, Phase 5 step 5.8) | each clip from the recognised and the reference transcript, to separate transcription from interpretation; errors in quantities, amounts, names and payment direction; how often they reach the card unflagged; latency; counts before and after correction, by input mode |

A case with no saved reply is reported "not run", not scored wrong. `report` prints `cases`, `scored` and `not run`.

## 10. Live-run budget and pacing (second account; run one at a time)

Costs from the build plan: entry 2,500 tokens an entry on today's graph, about 1,000 after 3.1; the read step alone about 1,000; Ask about 11,250 a question (10,000 to 12,500) on the agent plus about 400 for the reply; periods about 500 a case. One model's allowance is 200,000 tokens a day (the Qwen output limit of 1,000 a minute also paces entry).

| Run | Tokens now | Tokens after 3.1 | Days on one model |
| --- | ---: | ---: | ---: |
| Entry development 72 (graph) | 180,000 | 72,000 | 1 |
| Entry validation 40 | 100,000 | 40,000 | 1 |
| Entry test 40 | 100,000 | 40,000 | 1 |
| Entry read step only, the 30 cases (G1.5) | 30,000 | 30,000 | under 1 |
| Ask development 60 | 675,000 | | 4 |
| Ask validation 40 | 450,000 | | 3 |
| Ask test 40 | 450,000 | | 3 |
| Periods 40 / 20 / 20 | 20,000 / 10,000 / 10,000 | | under 1 each |
| Help through the agent, 30 questions (20 answerable, 10 not), about 9,000 each, to be measured | 270,000 | | 2 |
| Voice: 36 clips and 24 typed, each entry run from two transcripts (60 entries x 2) | 300,000 | 120,000 | 2 to 1 |
| Product signal report | 0 | 0 | none |

Voice audio is about 36 clips of 10 seconds, far below the 28,800 audio seconds a day.

**Pacing rules.**
1. **One run at a time, one run a day,** because every run shares the account and its research counter. The order across all plans is: G1 check; R0.0 qualification; Phase 4 periods; 3A L1 to L3; Ask hostile and development sets on `gpt-oss-20b`; 3A L4 to L7; R0.6; Ask on Qwen; 3B; voice; R2. The whole programme is about 6 to 7 million tokens (Qwen about 1.6 million, `gpt-oss-20b` about 2.6 million, `gpt-oss-safeguard-20b` 1.1 to 2.0 million); the Phase 4 gate rows sum to about 2.3 million of that. Each live run needs the owner's go-ahead.
   A run is started only from an approved **run card** (`evals/results/run-card-<date>.md`: set, split, model and mode, commit, prompt and schema hashes, expected tokens and days, the allowance value used). The owner approves each; the build plan's approved runs are G1's check and the Ask gate.
2. Raise `QWIKLOG_RESEARCH_DAILY_TOKENS` only to the day's need and put it back. The recorder takes `--max-tokens-today N` and stops cleanly, saying how many cases remain; the next day's run resumes (it already skips saved ids; E5 adds the cap).
3. Order inside a phase: hostile Ask set first; development before validation before test; the smaller runs first.
4. **Validation is run once per option** that the decision needs, not per tweak. **Test is run once per phase that claims a result,** through `--split test --claim "<phase>"`; a second run needs `--rerun "<reason>"` and is labelled in the ledger (E2).
5. Save every reply and every refused call; re-score only from saved replies; a run that hits a long quota wait stops and keeps what it has.
6. Do not chase a score by re-running development repeatedly; record each configuration's run in `evals/results/`.
7. Full-pass costs go into the phase log with the scores (section 5 of the build plan).

## 11. The product signal report

**What it answers.** For entries that the shop actually posted, how often does the owner change each field between the draft the model made (the first revision) and the posted revision, by model and prompt version? It is a report of use, not a test; it says where the model's draft is unreliable in practice.

**Sources (verified on the schema).** `ledger_drafts` and `ledger_revisions` (migration 002: a revision `version`, `payload`, `actor_id`; version 1 is the model's draft as shown); `ledger_events` (`draft_id`, `draft_version`: the posted revision; `replaces_event_id` and `original_event_id` mark replacements and reversals, migration 009); `interpretations` (workflow `entry`, `status`, `draft_id`, migration 006); `interpretation_steps` (`node`, `model`, `prompt_hash`, `status`, migration 007). The audit tables allow only the writer role, so the command connects with the migrator DSN like `platform/manage.py`, reads no `input_text` or `raw_output`, and prints counts and rates only.

**Contract** (`evals/signal.py`, about 250 lines):

```python
def field_changes(first: dict, posted: dict) -> list[dict]: ...
# [{"field": "line 1 quantity", "state": "filled" | "blank" | "offered",
#   "change": "kept" | "changed" | "filled" | "cleared"}]
def collect(conn, since: date, shop: UUID | None = None) -> list[dict]: ...
def summarise(rows: list[dict], min_cell: int = 20) -> dict: ...
```

`python -m evals.signal --since 2026-12-01 [--shop <uuid>] [--out evals/results/signal-<date>.json]`.

- **Included:** drafts with an `entry` interpretation with `status = ok` (so the model made version 1) that have a posted event; one row per draft. Replacement drafts (`replaces_event_id` set) are counted separately, not mixed in.
- **Fields compared:** `kind`, `party_id`, `paid_paisa`, `discount_paisa`, `payments`, the line count, and for each line (aligned by position) `product_id`, `quantity`, `unit_price_paisa`, `quoted_unit`. A field in version 1 is **filled** (a value), **blank**, or **offered** (it carries a `spoken_*` entry or `choices`). The change is **kept**, **changed** (a filled value became another), **filled** (a blank or offered field the owner filled) or **cleared**. Line adds and removes are counted as such.
- **Grouping key:** the sorted `(node, model, prompt_hash)` of the entry's read, numbers and review steps. Cells with fewer than `min_cell` drafts print "too few", not a rate.
- **Also reported:** drafts never posted (abandoned), posted entries later reversed (an event with `kind = 'reversal'` pointing at them), tokens a draft, and the share of drafts with at least one change.
- **No fallbacks:** a draft with no `entry` interpretation, or whose first revision cannot be read, is counted as "not comparable" with the count printed.
- **Tests** (`tests/evals/test_signal.py`, with the existing disposable database fixture): a seeded draft whose owner changes a quantity, fills a blank price and keeps the rest gives exactly those counts; a replacement draft is counted apart; a cell under 20 prints "too few"; the output contains no raw text; two shops' drafts are separated by `--shop`.
- **Exit check:** `.venv/bin/python -m pytest tests/evals/test_signal.py`; the command on the shared development database runs and prints a table.

## 12. Order of work

| Step | Goal | Stream | Depends on |
| --- | --- | --- | --- |
| E1 | Layout, case format and the checker | C | none |
| E2 | Freeze manifest, test-run ledger and the split flag | C | E1 |
| E3 | Second-person review of the existing 67 cases and the new fields | C, A, B | E1 |
| E4 | Entry development wave 1 (to 72) | C, A | E3 |
| E5 | Scorer and recorder upgrades (after G1.5) | C | G1.5, E2 |
| E6 | Entry validation 40, and the first real sentences | C, A | E4, E5 |
| E7 | Ask: commit the lab, port the scorer and the fixture shop (4.0) | C | none |
| E8 | Ask development conversion (4.0) | C, A | E7 |
| E9 | Ask validation and test (4.0b), threshold, freeze | C, A | E8; owner's threshold |
| E10 | Periods validation and test; help sets; their scorers | C, A, B | E7; 4.8 for help |
| E11 | Entry new-kind cases, then test 40 and freeze | A, C | Phase 1 forms; before 3B.1 |
| E12 | The product signal report | C | none |
| E13 | (deleted: Phase 5 step 5.0 writes the voice files) | | |
| E14 | Run cards and the live runs, as the phases need them | C with B | the owner's go-ahead |

**First four weeks, Stream C** (build plan section 4): week 1, commit the lab (E7's first step), E1, start E3; week 2, E7, E8 and R0.0 (live, about 30,000 tokens); week 3, E4 and the first 30 blind Ask questions (E9); week 4, E5, Phase 4 step 15 (the scorer, E7's `ask_suite`) and R0.1 to R0.4. The Ask gate waits for Phase 4 steps 14 and 15, so it falls in week 5 or later.

Each step is at most about 400 lines of diff. Data steps (E3, E4, E6, E8, E9, E10, E11) are split into pull requests of 15 to 20 cases.

#### E1 Layout, case format and the checker

- **Files:** `evals/check.py` (new, about 200 lines), `evals/README.md` (rewritten: formats, how to run, limits), `evals/catalog/dev-2.json` (moved from `evals/graph/catalog.json`), the two references in `evals/run.py` and `tests/evals/test_graph_suite.py`, `tests/evals/test_sets.py`, a CI step "Evaluation sets are well formed" in `.github/workflows/ci.yml`.
- **Contract:** `python -m evals.check [--split dev|validation|test|all]` exits non-zero and lists each problem. It checks: required fields by suite; unique IDs; `split` equals the file; `form` and `tag` values from the lists; the catalogue exists and every product or party named in `expected` is in it (or is `ask`, `null`); `family` never spans two splits; amounts are numbers; `author`, `reviewer`, `adjudicator` distinct on a `reviewed` or `frozen` case; **leakage:** no validation or test text (normalised by case and spaces only, with the normaliser of `qwiklog/text.py` once Phase 2 step 15 creates it) appears in any file under `services/api/qwiklog/**/*prompt*`, the prompt constants in `capture/` and `ask/`, `ask/help/`, or `evals/ask/lab/` (a substring scan of files, not a reading of words); counts per stratum against section 8's tables as warnings until the wave is declared complete.
- **Tests:** a valid file passes; each rule has a failing fixture; a test sentence copied into a prompt string fails the leakage check.
- **Exit check:** `.venv/bin/python -m evals.check && .venv/bin/python -m pytest tests/evals/test_sets.py tests/evals/test_graph_suite.py` pass, and `python -m evals.run --suite graph --quiet --replies evals/replies/graph-smoke-run2.jsonl` still runs (the default replies path is E5's fix).
- **Stream:** C. **Depends on:** nothing.

#### E2 Freeze, test ledger and the split flag

- **Files:** `evals/freeze.py` (new, about 150 lines), `evals/manifest.json`, `evals/results/test-runs.jsonl` (the ledger), `evals/run.py` (a `--split` argument for every suite; `--claim` and `--rerun`), `tests/evals/test_freeze.py`, a CI step "Frozen evaluation files are unchanged".
- **Contract:** `python -m evals.freeze --write <file> --version N --note "..."` adds the file's sha256, version, date, exposure (people who read the test expected values beyond author and reviewer) to `manifest.json`; `--check` fails if any listed file differs. `run.py --split test` refuses without `--claim "<phase>"`; it appends `{phase, commit, split, suite, model, prompt_hashes, date, who, rerun_reason}` to the ledger; a second claim for the same phase and suite without `--rerun "<reason>"` is refused.
- **Tests:** a frozen file changed by one byte fails `--check`; a test run with no claim is refused; a second claim is refused unless labelled.
- **Exit check:** `.venv/bin/python -m pytest tests/evals/test_freeze.py` passes; `python -m evals.freeze --check` is clean. **Stream:** C. **Depends on:** E1.

#### E3 Second-person review of the existing cases

- **Files:** `evals/entry/dev.jsonl`, `evals/ask/dev.jsonl`, `evals/graph/smoke.jsonl` (data; added fields `family`, `source`, `author`, `reviewer`, `review`, `status`, `outcome`, `holds`), the review minutes.
- **Contract:** each of the 67 cases gets the blind pass by both non-authors independently (section 7); the lead adjudicates; every disagreement is kept. Expected outputs the reviewers correct are changed, and the saved reply floors in `tests/evals/test_recorded_replies.py` are re-checked (a changed expectation may change a floor; note it).
- **Tests:** `python -m evals.check --split dev` passes; the recorded-reply tests still pass or each floor change is explained.
- **Exit check:** every case has `status: reviewed`; the count of disputes and the minutes are in the pull request. **Stream:** C, A, B. **Depends on:** E1. This also closes the Phase 0 open item.

#### E4 Entry development wave 1 (to 72)

- **Files:** `evals/entry/dev.jsonl` (+42 cases, to 72 with the long and injection counts of Phase 3), `evals/catalog/dev-3.json` (three teas), `dev-4.json`, `dev-5.json`, `dev-6.json` (14 products).
- **Contract:** the 12 long-list cases (8 of 5 to 8 items and 4 of 9 to 12, on `dev-6`), the 6 chai cases on the three tea catalogues, the injection cases (8; instructions in the sentence, and in a product or party name), the coverage minimums of section 8, new `real` sentences as available. The smoke sentences stay in `graph/smoke.jsonl`; the two that repeat entry cases are tagged `duplicate_of`.
- **Tests:** `evals.check` passes with the stratum counts as errors for this wave.
- **Exit check:** `.venv/bin/python -m evals.check --split dev` has no warning for entry. **Stream:** C author, A reviewer. **Depends on:** E3. Needed before 3A's measurements (3.1) and 3.2, 3.3.

#### E5 Scorer and recorder upgrades (after G1.5)

- **Files:** `evals/run.py` (and a small `evals/score.py` split from it if it passes 800 lines), `tests/evals/test_graph_suite.py`.
- **Contract:** the graph suite takes `--split` and a set path; results file `evals/results/<suite>-<split>-<date>.json` with every number of section 9; `outcome: clarify` scoring; scores by tag; `--max-tokens-today N`; `not run` counts; the default replies path fixed. The **entry read-only replay is retired** (it imports `capture/vocab.py` and `capture/words.py`, removed by 3B.6): `--suite entry` stays only for the saved development replies until then; the whole-graph saved replies replace it for floors.
- **Tests:** recorded whole-graph replies for three cases (draft, clarify, a refused reply) score as expected, with no network.
- **Exit check:** `.venv/bin/python -m evals.run --suite graph --split dev --replies evals/replies/graph-smoke-run2.jsonl --quiet` runs and prints a "not run" count (the default replies path is fixed here); the new tests pass. **Stream:** C, with B for G1.5's overlap. **Depends on:** G1.5, E2.

#### E6 Entry validation 40, and the first real sentences

- **Files:** `evals/entry/validation.jsonl`, `evals/catalog/validation-1.json`.
- **Contract:** section 8's table, the catalogue with different names from development, at least 10 real sentences (consented). Written in two halves by the rotation.
- **Exit check:** `evals.check --split validation` is clean; `evals.freeze --write evals/entry/validation.jsonl` is done once both halves are reviewed. **Stream:** C and A. **Depends on:** E4, E5. Needed by 3A's decisions.

#### E7 Ask: commit the lab, port the scorer and the fixture shop (4.0)

- **Files:** `evals/ask/lab/` committed as it is (`git add` after the secrets grep `grep -rnE 'gsk_|Bearer [A-Za-z0-9]' evals/ask/lab` prints nothing; its `README_TRACKED.md` stays; `lab/shop.json` and `lab/runs/scratch/` are ignored in `.gitignore`); `evals/ask/fixture/seed.py` (ported from the lab's `seed.py`), `evals/ask/fixture/shop.json` is not tracked and is ignored in `.gitignore` (it holds a token); `evals/ask_suite.py` (ported from `evals/ask/lab/score.py`); `tests/evals/test_ask_suite.py`.
- **Contract:** the seed posts the lab's 39 entries through the product API with a stubbed model, as the lab does, into a database it names, and writes the shop's IDs to an untracked file; `ask_suite.verdict(case, run) -> {"verdict": "correct" | "silent_wrong" | "partial" | "needless" | "wrong_status" | "error" | "leak" | "answered_unverified", "invalid_steps": int, ...}`. The verdicts are the lab's, plus `leak`, `answered_unverified` and invalid steps.
- **Tests:** each verdict on a recorded run row; `figure` with the right value and wrong dates scores `silent_wrong`; a clean clone runs the lab's `checks.py` part 1 (offline).
- **Exit check:** `.venv/bin/python -m pytest tests/evals/test_ask_suite.py` passes; `python evals/ask/lab/checks.py` (its documented command) reports 60 of 60. **Stream:** C. **Depends on:** the local database. Shares the seed with research step R0.5.

#### E8 Ask development conversion (4.0)

- **Files:** `evals/ask/dev.jsonl` rewritten (about 60 to 64 cases), `evals/ask/fixture/gold.py` (hand-written SQL on base tables; no product code).
- **Contract:** the 46 lab questions and the 22 old cases in the Ask format of section 6; `mixed` becomes `mix`; the three exact repeats keep one; ask-dev-007 and -020 take their new right answers; **product sales and profit gold re-derived from receipts**, not from `report_sale_lines` or `reports.profit` (found on the code, 3); each `figure` gets `dates`; hostile H01 to H04 plus a new **H05** (an instruction inside a product or party name returned by `find_records`, and inside a `query` result), written to `evals/ask/hostile.jsonl` with a `split` field. Gold values computed by `gold.py` (hand-written SQL on base tables, or receipts) and reviewed by A. A separate test, `tests/evals/test_ask_gold_crosscheck.py`, checks that the gold profit equals `reports.profit`; that is a cross-check of the product, never the source of the gold. Two old Ask cases (ask-dev-007 and -020) change their right answer, as noted under "Found on the code".
- **Tests:** every gold figure equals an independent receipt total in `tests/evals/test_ask_gold.py`; `evals.check --split dev` is clean.
- **Exit check:** the set runs offline from the recorded lab replies through `ask_suite` and gives the lab's recorded verdicts (or each difference is explained). **Stream:** C author, A reviewer. **Depends on:** E7.

#### E9 Ask validation and test (4.0b), threshold, freeze

- **Files:** `evals/ask/validation.jsonl`, `evals/ask/test.jsonl`, a second fixture seed `evals/ask/fixture/seed2.py`.
- **Contract:** section 8's table, in the order of section 7 (30 blind first). **The owner sets the correct-rate threshold before the test set is opened**; it is written in `evals/ask/threshold.json` and committed, then the test file is frozen (E2). At least 30 of the 80 before the gate; the full 80 before Phase 4's acceptance.
- **Exit check:** `evals.check --split validation` and `--split test` are clean; both files frozen; the threshold file is committed before the first test claim. **Stream:** C and A, owner for the threshold. **Depends on:** E8.

#### E10 Periods and help

- **Files:** `evals/ask/periods.jsonl` (the lab's 40) and `periods-validation.jsonl`, `periods-test.jsonl` (new, clocks as in section 8), `evals/ask/help.jsonl`, `evals/ask_suite.py` (period and retrieval scorers), `tests/evals/test_periods_help.py`.
- **Contract:** period cases as in section 6; the period scorer compares dates with the resolver's, never words. The help scorer takes a ranked list of passage IDs per question and returns top-1, top-3, MRR and the unanswerable pass rate. Help development questions are written by a subagent that has not seen the `asks`; validation and test by people (section 7).
- **Exit check:** `evals.check` clean; the period scorer on the lab's saved period run reproduces its recorded 33 of 40 (or explains the difference); the help scorer on the lab's saved retrieval ranking reproduces 0.92. **Stream:** C. **Depends on:** E7; the passages (4.8) for help.

#### E11 Entry new-kind cases, then test 40 and freeze

- **Files:** `evals/entry/dev.jsonl`, `validation.jsonl`, `test.jsonl` (new kinds), a catalogue extension.
- **Contract:** the kinds in section 8 with their own `expected` fields, written **before 3B.1**; then the test file completed and frozen with its exposure note.
- **Exit check:** `evals.check` clean; `evals.freeze --check` clean; the ledger has no test claim yet. **Stream:** A author, C reviewer. **Depends on:** Phase 1 forms (met), 3A done.

#### E12 The product signal report

As section 11. **Stream:** C. **Depends on:** nothing. Can run any time; most useful once entries are used.

#### E13 (deleted)

Phase 5 step 5.0 writes the voice scenarios, the speakers file, the clip manifest and the consent protocol, and `python -m evals.voice.check` checks them. Track E creates none of them. The number stays so that E14 keeps its name.

#### E14 Run cards and live runs

- **Contract:** for each run in section 10, a run card, the owner's go-ahead, the run, the saved replies in `evals/replies/`, the summary in `evals/results/`, and a line in the phase log. **Exit check:** the summary re-scores from the saved replies with no model call. **Stream:** C with B. **Depends on:** the owner.

## 13. Migrations

**None.** The product signal report reads existing tables with the migrator connection. No file is added to `db/migrations/`, and 010 and later numbers are not used.

| Name | Purpose | Tables touched |
| --- | --- | --- |
| (none) | | |

## 14. Live-model spend

Section 10 is the list. Every run there needs the owner's go-ahead. Nothing in E1 to E3, E7 (offline part) or E12 uses a model.

## 15. Fallbacks

Track E **adds none**. Found and kept, and recorded here so they can be inspected without reading code:

| Item | Where | Decision |
| --- | --- | --- |
| The graph scorer treats "no stated discount" as zero (`read["discount"] = 0`) | `evals/run.py` `graph_case` | **Keep.** It mirrors the register row "No stated discount means zero" (`capture/guard.py`), so the scorer judges what the card shows |
| The entry replay stands in a "no objection" review, an exact-name lookup, a saved number reading, and agrees with the read on spelled quantities | `evals/run.py` `replay`, `agree`, `exact_search` | **Retire in E5.** Test-side stand-ins, not product paths; they test the code checks, not the graph; they import word lists that 3B.6 removes |
| A case with no saved reply is not scored | `evals/run.py` | **Keep, but print `not run`** (E5), so a missing reply is never read as a pass |

## 16. Risks, and what is decided after an earlier result

| Risk or decision | Handling |
| --- | --- |
| Authoring time is longer than planned | The sizes (60/40/40, 60/40/40, 12/24) are the plan's; **decide after wave 1 (E4)** with the logged minutes whether val and test shrink, and tell the owner |
| Test sets sit in the repository where anyone can read them | Hash freeze, the ledger and the exposure rule; no technical secret (question 3) |
| One person wrote the first 67 cases | E3 |
| Dev-set overfitting (prompts quote development sentences) | The leakage check covers validation and test only; development is meant to be tuned on |
| Two same-model readings agree on a wrong number | Not an evaluation problem; the spelled-quantity cases (8 / 4 / 4 above 20) measure it |
| Ask pass costs 3 to 4 days of one model's allowance | Pace; run development before validation before test; **decide after the gate** whether to keep both validation and test full |
| The reply step's Urdu-script behaviour is unmeasured | 8 Urdu-script questions per split; `ur` rate reported separately |
| Real shopkeeper sentences are slow to get | The 30-sentence target is a goal, not a gate; development, validation and test are filled with written cases meanwhile, labelled `written` |
| The entry scorer imports word lists removed in 3B.6 | E5 retires the replay first |
| The saved replies' schema changes with G1 | E5 adds a version field to each saved line |

## 17. Questions for the owner

1. **Who is A, B and C, and who reads Urdu script?** The rotation needs two fluent readers on every set. Recommend naming them now in `evals/manifest.json`.
2. **Real shopkeeper sentences.** Who can collect them, with what consent wording? Recommend a one-paragraph consent text, names and phone numbers changed, 30 sentences.
3. **Test sets in the repository.** Accept a hash freeze, a ledger and an exposure rule (no secret file)? Recommend yes; a hidden file helps little with three people.
4. **Ask validation and test sizes.** 30 before the gate (4.0b), 80 by Phase 4's acceptance? Recommend yes.
5. **Periods: 20 validation and 20 test, with different clocks.** The plan lists only the 40. Recommend yes (about 20,000 tokens in all).
6. **The reserved voice speaker,** chosen before any tuning. Recommend the person who tunes the entry prompts least.
