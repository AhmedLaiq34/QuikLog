> **Stale, marked 2 December 2026.** Written 27 November 2026, last updated 28 November 2026; newer changes have since made it out of date. It summarises the initial proposal. The design has since changed: the refined proposal, no offline mode, and a LangGraph entry pipeline with a review step. For the current state, see [the refined proposal](../docs/proposals/Qwiklog_Refined_Proposal.md) and [the build plan](../QWIKLOG_BUILD_PLAN.md).

# Research and evaluation

The principal research question is how reliably a shopkeeper can query a business database in Roman Urdu, Urdu script or mixed language. The experiment varies retrieval and verification while measuring both correct answers and wrong or incomplete answers presented to the user. A second comparison evaluates models that turn bookkeeping messages into structured records. [§§7.2–7.4, pp. 6–7](../docs/proposals/Qwiklog_Initial_Proposal.pdf#page=6)

## Questions and conditions

| Question | Planned comparison |
| --- | --- |
| RQ1 (main) | Compare R0–R4 on execution accuracy and silent-failure rate, overall and by lookup, aggregation, time phrase, comparison, multi-part, misspelt item and unanswerable questions. |
| RQ2 | Compare language versions of the same question to measure the gap between English and Roman Urdu / Urdu, then measure how much graph-guided linking recovers. |
| RQ3 | Evaluate whether an alias graph updated through owner confirmations improves accuracy across repeated rounds. |
| RQ4 | Compare a small QLoRA extractor with a few-shot API model on accuracy, latency and cost. Include the untuned base model as a control. |

| Condition | What is available and how it answers |
| --- | --- |
| R0 · Plain text-to-SQL | Give the full schema and question to the LLM. Generate one SQL query. |
| R1 · Row-level RAG | Serialize table rows as text chunks, retrieve the top-k chunks and have the LLM answer directly. A retrieved subset may omit rows needed for an aggregate. |
| R2 · Value retrieval | Give R0 retrieved database values before it generates SQL. |
| R3 · Graph-guided text-to-SQL | Transliterate, resolve aliases, values and business terms, connect tables by foreign-key paths and retrieve solved examples for SQL generation. |
| R4 · Full method | Add execution-result voting, a completeness verifier and ongoing alias learning to R3. |

R3 can use an existing alias graph. Learning additional aliases from owner confirmations across use is part of R4. In proposal citations, bracketed labels such as **[R1]** refer to papers. Bare **R1** in Table 7 means the row-level RAG condition. [Table 7 and Figure 2B, p. 6](../docs/proposals/Qwiklog_Initial_Proposal.pdf#page=6)

**R4 ablations.** Disable transliteration, alias graph, join-path search, example retrieval, verifier or alias learning in turn. Compare BGE-M3 with multilingual-e5, and compare 1, 3 and 5 SQL candidates. [§7.3, p. 6](../docs/proposals/Qwiklog_Initial_Proposal.pdf#page=6)

## Planned datasets

| Asset | Planned scale and construction | Purpose |
| --- | --- | --- |
| Synthetic shop databases | Three business types with about six months of scripted, realistic transactions each | Product demo, query execution and experiments |
| RU-ShopSQL | About 300 underlying business questions, **each** expressed in English, Roman Urdu, Urdu script and code-mixed form. Gold SQL and question-type labels. | Main retrieval benchmark and paired language comparison |
| Spider-RU | About 200 Spider questions translated into Roman Urdu with the original SQL preserved. The proposal identifies Spider’s license as CC BY-SA 4.0. | Generalization beyond the Qwiklog schema |
| RU-Record | About 150 independently team-written Roman Urdu / Urdu recording utterances with gold JSON | Held-out extraction evaluation |
| Extractor training set | About 1,000–2,000 LLM-generated sentences with gold JSON. Team reviews 10%. | QLoRA training |
| Voice test clips | At least 50 clips recorded by consenting team members | Speech-to-text and end-to-end evaluation |

The 300 RU-ShopSQL figure counts underlying questions before language variants. Each RU-Record example instead targets intent and transaction fields. [Table 6, p. 4](../docs/proposals/Qwiklog_Initial_Proposal.pdf#page=4)

## Offline extractor experiment

Start from intent templates, shop vocabulary, credit phrasing, variant spellings and local units such as *aadha kilo*, *pao* and *darjan*. G4 generates utterances and gold JSON. The team reviews a 10% sample and fixes or drops bad examples. Train LoRA adapters on a 4-bit Qwen 3–4B base with Unsloth on a free Kaggle T4 GPU. Author test sentences separately and hold them out of training.

Evaluate G2 (few-shot API), untuned Qwen and G3 (QLoRA Qwen) on the same held-out set. Compare intent accuracy, field-level exact match, schema-valid rate, latency and cost. The comparison informs the production extractor choice. Resolve shop-specific products and prices at run time because catalogues differ and change. [§4.2, p. 3](../docs/proposals/Qwiklog_Initial_Proposal.pdf#page=3) · [Figure 2C and §7.3, p. 6](../docs/proposals/Qwiklog_Initial_Proposal.pdf#page=6)

## Evaluation protocol

- **Answer quality.** Report execution accuracy and silent-failure rate. A silent failure means the system gave a wrong or incomplete answer. Also measure abstention precision and recall on unanswerable questions, and linking recall.
- **Operational measures.** Report median and 95th-percentile latency, cost per question, and failure and fallback rates.
- **Annotation.** Use written guidelines for RU-ShopSQL and Spider-RU. Two members independently label 20%. Report Cohen’s kappa for labels and exact match for SQL. Keep development and test splits separate.
- **Reproducibility.** Fix and log model versions. Run each condition three times and report mean ± standard deviation. Use paired McNemar tests and bootstrap confidence intervals. Regenerate all result tables with one script.

[§7.4, p. 7](../docs/proposals/Qwiklog_Initial_Proposal.pdf#page=7)

## Hypotheses and intended contributions

| Draft hypothesis | Prediction |
| --- | --- |
| H1 | R3 beats R0 on Roman Urdu questions, with the largest gains on misspelt and code-mixed value mentions. |
| H2 | R1 fails most aggregation questions. |
| H3 | R4 yields fewer silent failures than R3. |
| H4 | Accuracy rises over usage rounds as the system learns aliases. |

Numeric targets follow a pilot. Expected outputs are a deployed voice-first product, RU-ShopSQL and Spider-RU, a graph-guided retrieval method that learns shop vocabulary, and a controlled comparison by question type. The team positions RU-ShopSQL as the first benchmark of its kind. The publication target is a low-resource or South Asian language NLP workshop at an ACL-family conference or LREC in 2027, with a future CHiPSAL edition given as an example. [§7.5, p. 7](../docs/proposals/Qwiklog_Initial_Proposal.pdf#page=7)
