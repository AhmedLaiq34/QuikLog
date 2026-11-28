# RU-ShopSQL evaluation plan

Can shop-specific graph linking improve answers to Roman Urdu questions about a kiryana ledger beyond retrieving matching database values alone? Judge the answer the shopkeeper sees, including whether the system identifies a question that needs clarification. The primary comparison is graph versus value retrieval on held-out Roman Urdu intents. Plain text-to-SQL supplies a reference point.

## Budget and split

| Stage | Independent intents | Utterances | Generation calls | Use |
| --- | ---: | ---: | ---: | --- |
| Assignment 3 pilot | 12 | 48 | 144 | Exercise the three conditions end to end, report preliminary counts and measure authoring time and inference cost. Tune on this split. |
| Assignment 4 final | 48 fresh | 192 | 576 | Run each frozen condition once per utterance. Keep failures in the denominator. |
| Total | 60 | 240 | 720 | Four language variants per intent and one generated candidate per condition. |

These are planning targets. Allow 30–45 minutes of combined author and reviewer time per intent as an initial estimate, or 30–45 person-hours before resolving disagreements or reviewing predictions. Separately budget 3–6 reviewer minutes per prediction as a planning assumption. The 144 pilot predictions require about 7–14 person-hours, and independent review of all 576 held-out predictions requires about 29–58 person-hours before dispute resolution. During the pilot, log authoring and independent prediction-adjudication minutes separately, including review of disagreements by the third member. Record actual input/output tokens and latency. Estimate the remaining generation expense from the observed cost per condition multiplied by 192 utterances each. Score alternative database fixtures locally using the same generated SQL.

Before unsealing the held-out questions, compare the projected authoring, independent scoring and dispute hours with reviewers’ available hours and the measured call cost with the spending cap. If the full run exceeds either budget, drop the optional ablation first. A predeclared half-size fallback uses 24 final families, four per task, comprising 16 fully answerable, four ambiguous, two partial and two unsupported cases. Have the dataset custodian select the stratified subset using only blinded family IDs, task and answerability labels, with a fixed seed. Preserve the original pilot. Record the chosen scope and rationale before scoring.

For the fallback, publish the revised manifest and regenerate all denominators from it. The fallback has 96 utterances, 288 generations and independent reviews, 16 primary Roman Urdu pairs, 24 attempts per language per method and four final families per task. Recompute answerability and harm subgroup counts, conditional denominators, interval and cost projections from the retained cases. Any smaller scope needs a fresh documented allocation before access to test outputs. If the reviewed set cannot support the planned inference, report descriptive counts and uncertainty only.

Assign each intent family to one split before writing paraphrases. Keep literal substitutions, translated copies and rewordings of the same task template together. Use one scored intent per independent construction family in the final set. Review normalized intent specifications across splits for duplicates. Hold out test questions, expected results, annotations and test-derived aliases from prompts, retrieval indexes, demonstrations and threshold tuning. Catalog values and independently confirmed aliases on the evaluated shop snapshot remain legitimate inputs. Freeze fixture seeds, ledger rules, clocks, alias snapshot, methods and scoring rules before the final run. This evaluates a known kiryana schema.

## Sample and gold standard

For the Assignment 3 pilot, use eight fully answerable tasks drawn from the posted purchases, cash sales and credit sales (three stock, three item-sales and two customer-balance questions). Include two ambiguous tasks requiring a SKU or customer choice, one partial question asking for current stock and an unrecorded future delivery date, and one unsupported question asking when a customer promised to pay. Pilot fixtures use only operations available in Assignment 3.

For Assignment 4, allocate eight held-out intents to each of the following six primary tasks. Give each intent a single primary task and additional diagnostic tags.

| Primary task | Example of the decision being tested |
| --- | --- |
| Product or stock lookup | Distinguish a one-kilogram bag from a five-kilogram bag sharing a product name. |
| Sales, purchases or expenses | Calculate sales net of returns through a specified cutoff. |
| Customer credit | Find one customer's outstanding udhaar after a part payment. |
| Supplier payable | Establish how much the shop owes a supplier after a return. |
| Period comparison | Compare two completed weeks using the shop's local calendar. |
| Multi-part reporting | Return sales and stock for an item, identifying any unsupported part. |

Across the final rows allocate 32 fully answerable, 8 ambiguous, 4 partly answerable and 4 unsupported intents. Tag join count, aggregation, time expression, business measure, misspelling, alias collision and required answer components. Include zero as a genuinely correct answer and distinguish it from missing evidence.

1. The author specifies the party or SKU, role, metric, unit, filters, grouping, requested fields, reference date, half-open date interval, business rule and answerability. Include a shop identifier, fixture version and acceptable clarification for collisions. For partial cases, list supported and unsupported components.
2. A bilingual author writes natural English, Roman Urdu, Urdu-script and code-mixed forms. An independent bilingual reviewer reconstructs the intent of each without seeing the gold interpretation. Compare all fields including dates, units, requested components and unresolved ambiguity. Rewrite and recheck any variant that adds a clue or changes the meaning. Preserve all four versions together.
3. For each answerable component, an author writes gold SQL. A second reviewer derives expected figures directly from the ledger events or an independently calculated reconciliation, then checks the SQL against those figures. Record expected row multiplicity, ordering when requested, units and monetary rounding. For an Assignment 4 example, a PKR 1,000 credit sale, PKR 200 return and PKR 300 receipt yield PKR 500 outstanding for a customer with zero opening balance. Another customer with the same first name should leave that answer unchanged.
4. Build at least one distinguishing fixture per answerable intent by changing a relevant event or adding a plausible distractor. Include period-boundary events, another party's payment, returns and duplicate-looking line items across the suite. Check gold results on both snapshots. An independent reviewer inspects predicted tables or equivalent views, joins, filters, entity IDs, units, aggregate, date bounds and component coverage against the intent. Accept semantically equivalent rewrites. Matching a number accidentally on either snapshot cannot override a known semantic error. Resolve disputes with the third member and retain the decision and reason.

## Conditions and scoring

Use the same generator version, schema and business-rule documentation, reference clock, decoding settings, prompt/output budget, SQL guard, answer renderer, abstention policy and database permissions. Plain receives the question and documented schema. Value retrieval adds ranked shop values and aliases. Graph uses the same candidate pool and adds explicit links among mentions, entities, measures and permitted schema paths. Match context ceilings and use zero solved examples throughout. All conditions see the same metric definitions, role labels and key metadata. Record the rendered prompt, selected entities, SQL, execution status and displayed answer. Gold intent and distinguishing fixtures are offline scoring tools.

**Primary outcome.** Compare graph and value retrieval on the 32 fully answerable held-out Roman Urdu intents. Count a fully answerable intent as successful when all requested facts and units are correct, supported by semantically correct SQL and visible in the answer. Divide successes by 32. Report the paired graph-minus-value difference and counts improved, worsened and unchanged.

**Secondary outcomes.** For ambiguous intents require a question that distinguishes the candidates. For partial intents require every supported component and an explicit account of the missing components. For unsupported intents require a clear statement of the limitation. Report overall appropriate responses across all 48 held-out Roman Urdu intents. Report English, Urdu-script and code-mixed scores separately alongside their paired differences from English.

**Bookkeeping consequences.** For each method report silently wrong or incomplete answers divided by all attempts, with a second rate among answers making factual claims. Report absolute PKR error on comparable totals and balances, counts of the wrong debtor or creditor, incorrect comparison direction, wrong date window and wrong SKU selected without clarification. Identify denominators and count missing answers separately. Report coverage on fully answerable questions, appropriate clarification on ambiguous cases, correct partial disclosure and unsupported-question abstention. Also report ordinary execution-result match on fully answerable cases, semantic failures despite a matching result, and median and 95th-percentile end-to-end latency and cost per attempted answer.

**Inference.** For the primary binary paired comparison, use a two-sided exact McNemar test on discordant fully answerable Roman Urdu intents, reporting discordant counts even if there are too few for a useful test. Estimate a 95% paired difference interval by resampling whole intent families within primary task with all variants and methods attached. Label the interval approximate and conditional on this small, deliberately balanced fixture set. If review discovers related final families, collapse them into clusters and report descriptive cluster-level differences instead of an intent-level test. Treat language and task breakdowns as descriptive and provide raw numerators and denominators. Pilot measurements and final results belong in separate tables.

An optional Assignment 4 ablation replaces role- and aggregation-grain-aware traversal with ordinary shortest foreign-key paths. Keep the metadata, candidate values and every other component fixed. Running it once on the 32 fully answerable final Roman Urdu questions costs 32 additional generations. Declare the decision before opening the test set and report it as exploratory.

The original plan called for around 300 underlying intents, model sweeps and multiple candidates. This smaller design reserves review time for independent semantic checks and financial consequences. The targets above describe future work. [Original evaluation](../project-memory/research.md) · [Supervisor feedback](../docs/proposals/Dr.Akhtar_Analysis.md)
