# Matching noisy shop mentions to catalogue records with LLMs (entity linking / entity matching)

Scope: candidate generation and selection for a per-shop catalogue of a few hundred products and customers in PostgreSQL. Mentions are misspelled, romanized or code-mixed Urdu/Hindi/English (for example "dudh", "doodh", "دودھ" for Milk). The LLM is free-tier Groq (qwen/qwen3.8-27b): 7,000 input tokens per minute and 200k tokens per day for the whole account. Spending is zero. Owner rule: only the LLM interprets language; code may run lookups and validate IDs.

Research budget note: about 19 tool calls. Several questions have no published measured answer for this exact setting (romanized Urdu product names). These are listed as gaps rather than filled with guesses.

## 1. LLM-based entity linking / entity matching: methods and measured results

### Takeaway
The pattern with the most evidence is retrieve, then shortlist, then let an LLM choose from about 10 candidates with a "none" option. Zero-shot LLM selection matches or beats fine-tuned matchers on product benchmarks, but only for strong models. Weaker or smaller open models are much less accurate and very sensitive to the prompt.

### Cited Findings
**Peeters, Steiner & Bizer, "Entity Matching using Large Language Models" (EDBT 2025, arXiv 2310.11244 v4).** Pairwise match/no-match on product benchmarks.
- Zero-shot, best prompt per model, F1 on WDC Products / Abt-Buy:
  - GPT-4: 89.61 / 95.78
  - GPT-4o: 87.64 / 93.95
  - GPT-4o-mini: 81.15 / 91.93
  - Llama-3.1-70B: 83.67 / 89.84
  - Llama-2-70B: 69.09 / 82.03
  - Mixtral-8x7B: 53.37 / 82.20
  - Fine-tuned baselines: RoBERTa 77.53 / 91.21, Ditto 84.90 / 91.31
  - [arXiv 2310.11244v4](https://arxiv.org/html/2310.11244v4)
- Fine-tuned matchers fall apart on unseen entities: trained on Abt-Buy and tested on WDC Products, RoBERTa scores 55.52 F1 and Ditto 48.74. The abstract puts GPT-4's advantage on out-of-distribution entities at 34–57 F1 points. — [arXiv 2310.11244v4](https://arxiv.org/html/2310.11244v4); [arXiv 2310.11244v1](https://arxiv.org/pdf/2310.11244v1.pdf)
- Prompt sensitivity (mean F1 over 10 prompt designs, averaged over six datasets):
  - GPT-4: 86.80 (SD 2.26)
  - GPT-4o: 69.90 (SD 14.86)
  - GPT-4o-mini: 65.10 (SD 18.45)
  - Llama-3.1-70B: 62.77 (SD 18.54)
  - Mixtral: 46.90 (SD 13.68)
  - No single prompt was best across model/dataset pairs. Domain-specific, more complex wording helped GPT-4: 88.91 domain-complex vs 81.12 general-simple.
  - [arXiv 2310.11244v4](https://arxiv.org/html/2310.11244v4)
- In-context examples are not reliably helpful. With 10 related demonstrations:
  - GPT-4 dropped on WDC Products (89.61 → 86.45) and GPT-4o-mini collapsed (81.15 → 57.87).
  - GPT-4o improved (87.64 → 91.74).
  - Llama-2 and Mixtral got worse: Mixtral went from 53.37 to 41.93 on WDC Products and from 82.20 to 52.44 on Abt-Buy.
  - [arXiv 2310.11244v4](https://arxiv.org/html/2310.11244v4)
- Written matching rules in the prompt helped weak models most: Mixtral gained 16.44 F1 on WDC Products. — [arXiv 2310.11244v4](https://arxiv.org/html/2310.11244v4)
- Pairwise zero-shot prompts were small, about 94–166 tokens per prompt including output. — [arXiv 2310.11244v4](https://arxiv.org/html/2310.11244v4)

**ChatEL (Ding, Zeng & Weninger, LREC-COLING 2024).** Three steps:
1. Generate candidates.
2. The LLM writes auxiliary content about the mention.
3. The LLM selects from the candidates.

- Mean F1 over 10 entity-linking datasets was 0.795, against 0.773 for the previous state of the art (more than 2 points), with no fine-tuning. — [ACL Anthology 2024.lrec-main.275](https://aclanthology.org/2024.lrec-main.275.pdf); [arXiv 2402.14858](https://arxiv.org/html/2402.14858v1)
- EntGPT, a similar three-step prompting design, reports up to a 36% micro-F1 gain over vanilla prompts. That baseline is weak, so the number is not comparable to ChatEL's. — [arXiv 2402.06738](https://www.arxiv.org/pdf/2402.06738)

**OneNet (EMNLP 2024).** Fine-tuning-free few-shot entity linking with three modules:
- an Entity Reduction Processor, which summarizes and filters candidates because candidate sets with descriptions often exceed 10,000 tokens;
- a dual-perspective linker;
- an "entity consensus judger", a consistency check against hallucination.

- It reports beating the state of the art on 7 datasets. I did not retrieve exact numbers. — [ACL Anthology 2024.emnlp-main.756](https://aclanthology.org/2024.emnlp-main.756.pdf); [arXiv 2410.07549](https://arxiv.org/html/2410.07549v1)

**LELA (arXiv 2601.05192, 2026).** Zero-shot pipeline:
1. BM25 or dense retrieval (Qwen3-Embedding-4B).
2. A pointwise reranker (Qwen3-Reranker-4B).
3. The top k=10 candidates go to a selection LLM, with an optional "None of the candidates" entry at index 0.

- ZESHEL normalized macro accuracy:
  - Magistral-Small: 83.11
  - Qwen3-30B-A3B: 76.79
  - Qwen3-4B: 68.00
  - No LLM selection (retrieval ranking only): 27.15
  - Previous zero-shot best was GenDecider at 82.75. BLINK (bi-encoder + cross-encoder) scored 74.27.
  - [arXiv 2601.05192](https://arxiv.org/html/2601.05192v1)
- Removing the reranker barely affected the strongest LLM (83.10) but hurt smaller ones: Qwen3-30B-A3B fell to 72.35 and Qwen3-4B to 62.09. — [arXiv 2601.05192](https://arxiv.org/html/2601.05192v1)
- Self-consistency (majority vote over samples) plateaus at about 3 samples. — [arXiv 2601.05192](https://arxiv.org/html/2601.05192v1)
- On Wikipedia-style ZELDA, supervised systems still lead: 82.3 vs 77.5. — [arXiv 2601.05192](https://arxiv.org/html/2601.05192v1)

**GenDecider (NAACL 2024 short).** A Llama-based reranker that outputs either a candidate ID or "None". The authors argue that predicting None beats forcing a false positive when the gold entity is not in the candidate set. — [ACL Anthology 2024.naacl-short.22](https://aclanthology.org/2024.naacl-short.22.pdf)

**Fine-tuning LLMs for entity matching (Steiner, Peeters & Bizer, arXiv 2409.08185).** Reports fine-tuned hosted and open LLMs on WDC Products. Numbers were not retrieved. — [arXiv 2409.08185](https://arxiv.org/html/2409.08185v2)

**Cross-script identity judgments (Gopal et al., QpiAI India, arXiv 2610.31407, Oct 2026).** Both candidate names are given and the model judges whether they are the same person; only the script changes.
- Qwen2.5-7B same-person accuracy fell from 35.1% (Latin–Latin) to 8.5% (Devanagari–Devanagari) under Marathi prompts.
- Different-person accuracy stayed above 98%. The model is biased toward saying "not the same" for non-Latin script.
- The effect reproduced in Malayalam, where same-person accuracy was 5.3%.
- Shorter tokenization did not reliably close the gap.
- [arXiv 2610.31407](https://arxiv.org/pdf/2610.31407)

### Inferences
- For Qwen-class models, design for listwise selection from a short list (about 10) with an explicit "none / ask" option. Do not use pairwise yes/no calls: a few hundred pairwise calls per mention would far exceed the token budget.
- Prompt sensitivity is large for non-frontier models (SD 14–18 F1). The prompt for qwen3.8-27b should be tuned on a small local test set of real shop mentions. Few-shot examples should not be assumed to help.
- The cross-script result suggests that a Qwen model may wrongly reject a correct Urdu-script match (دودھ vs Milk). Storing script variants as aliases, and so presenting the candidate in the user's script, should reduce the problem. This is an inference; it was not tested for Urdu.

### Gaps
- No published benchmark covers romanized or code-mixed Urdu product or customer names. No published numbers exist for qwen3.8-27b specifically.
- I did not obtain OneNet's or GenDecider's exact numbers, nor the per-k accuracy curve in LELA's appendix.

## 2. Candidate generation: pg_trgm, fuzzystrmatch, phonetic, local embeddings, LLM query expansion

### Takeaway
I found no measured head-to-head recall comparison of these methods on misspelled or transliterated short product names. The evidence is indirect:
- Character-level methods handle typos.
- Off-the-shelf multilingual embedders (BGE-M3) are reported to do poorly on romanized Hindi.
- An LLM-rewrite-plus-catalogue-retrieval approach is the one deployed with measured gains on Indian vernacular grocery queries (Zepto).

### Cited Findings
- **pg_trgm** splits strings into trigrams, provides `similarity()`, the `%` operator and GIN/GiST index support, and has a default similarity threshold of 0.3. — [PostgreSQL docs: pg_trgm](https://postgresql.org/docs/current/pgtrgm.html)
- pg_trgm and fuzzystrmatch methods (Levenshtein, soundex, metaphone) are character-level. They catch typos but not synonyms or translations ("dudh" ≠ "milk"). This is a qualitative claim from secondary guides. — [Aiven blog](https://aiven.io/blog/different-ways-to-search-text-in-postgresql); [Towards Data Science](https://towardsdatascience.com/postgres-fuzzy-search-with-pg-trgm-smart-database-guesses-what-you-want-and-returns-cat-food-4b174d9bede8/)
- A practitioner claims "fuzzy matching catches 80% of cases instantly, embeddings handle the rest" for a pg_trgm + pgvector hybrid. This is an anecdote, not a benchmark. — [HN thread](https://hn.nuxt.dev/item/46709461)
- Thresholds (for example 0.3 for pg_trgm and 0.6 for pgvector cosine) must be tuned per dataset. — [fooqux/Rendiment article](https://fooqux.com/article/2241)
- **Romanization variability.** Roman-Urdu has no standardized spelling, which gives high spelling variability. — [arXiv 2503.21530](https://arxiv.org/html/2503.21530v1)
- Romanized Latin script is "a rough phonetic transcription … which can vary from individual to individual". — [Computational Linguistics 2024 (Kirov et al.)](https://aclanthology.org/2024.cl-2.2.pdf)
- Romanization makes Hindi and Urdu highly confusable with each other. — [Improving Informally Romanized Language ID, arXiv 2504.21540](https://arxiv.org/html/2504.21540v3)
- **Embeddings on romanized text.** Citing Chari, Ounis & MacAvaney (2025, "Lost in transliteration"), Gharami et al. state that BGE-M3 performs poorly on romanized queries, and that training on mixed native plus romanized queries gave much better retrieval. No figures are given in that paper. — [arXiv 2511.22769](https://arxiv.org/html/2511.22769v1)
- On native-script Hindi retrieval (Hindi-BEIR), average NDCG@10 was BGE-M3 47.29, mE5 39.93 and LaBSE 18.72. LaBSE is weak for retrieval even in native script. — [Hindi-BEIR, arXiv 2409.05401](https://arxiv.org/html/2409.05401v2)
- **LLM rewrite plus catalogue retrieval in production (Zepto, India quick-commerce).**
  - Setup: Llama-3-8B, prompted step by step to detect errors, correct them, then translate. Examples: "paal" → milk, "kothimbir" → coriander, "balekayi cheeps" → banana chips (Haldiram).
  - RAG retrieves product titles, brands and spelling variants from a vector DB. This replaced a static brand list in the prompt, which "increased context length and latency".
  - Prompt size fell from more than 4,500 to about 1,200–1,400 tokens.
  - Conversions on affected queries rose 7.5%.
  - User reformulation pairs ("banan chips" → "banana chips") are mined as unlabeled training signal.
  - Source is secondary trade press reporting Zepto's account. — [Analytics India Magazine](https://analyticsindiamag.com/ai-features/zeptos-spellchecker-fixes-errors-with-a-little-help-from-llms/)
- **Zomato.** Code-mixed Hinglish queries ("Dal makhni ke saath butter naan") and voice fillers break keyword matching, and an NLP intent layer is proposed. This is a secondary write-up. — [Arpit Bhayani on Zomato search](https://arpitbhayani.me/videos/zomato-search-intent-nlp-architecture)
- **Swiggy** describes neural search for conversational queries and planned support for Indian-language and voice queries. No metrics. — [Swiggy blog](https://blog.swiggy.com/?p=14845); [HasGeek talk](https://hasgeek.com/fifthelephant/2024/sub/improving-search-relevance-in-hyperlocal-food-deli-WJdfQMDtbvxJTH8v11zUTQ)
- **Amazon Science** describes dense retrieval to improve retrieval of regional-language titles (transliterated) in streaming search. — [Amazon Science PDF](https://cdn.amazon.science/31/9f/6c1f64d34ce9bb4b5633681f487a/improve-retrieval-of-regional-titles-in-streaming-services-with-dense-retrieval.pdf)

### Inferences
- Under the owner rule, the LLM does the interpretation. It turns "dudh" into the candidate search strings "milk", "doodh", "dudh" and "دودھ". Code then runs pg_trgm (and optionally Levenshtein) against both the product names and an alias table, unions the results, and caps them at about 10–20 IDs. This is the Zepto pattern adapted to Postgres. It needs no embedding infrastructure and costs one extra small LLM call, or none if extraction and expansion happen in the same call as the bookkeeping parse.
- Character trigrams work within a script but cannot connect Latin "dudh" to Urdu "دودھ" or to English "Milk". Only aliases or LLM expansion bridge scripts and languages. Embeddings could in principle, but the evidence on romanized input is negative for BGE-M3.
- Running a multilingual embedder (bge-m3, about 570M parameters; multilingual-e5) locally is possible at zero cost. At a few hundred items per shop, it adds operational weight for unproven recall on romanized Urdu. It is worth considering only if a local evaluation shows that the trigram + alias + LLM-expansion approach misses cases.
- PostgreSQL's soundex, metaphone and dmetaphone are English-oriented. To my knowledge the fuzzystrmatch docs warn they do not work well with multibyte (UTF-8) input, so they are unsuitable for Urdu script. I did not re-fetch the docs page this session, so this is unverified. Levenshtein works on characters. — [PostgreSQL docs: fuzzystrmatch](https://www.postgresql.org/docs/current/fuzzystrmatch.html)

### Gaps
- No measured recall comparison of pg_trgm, Levenshtein, phonetic codes, embeddings and LLM expansion on transliterated or misspelled short names. A small local evaluation set (a few hundred real mentions with gold IDs) is the only way to get numbers for this domain.
- I found no phonetic algorithm designed for romanized Urdu/Hindi product names with published evaluation.
- I did not obtain the numbers from Chari, Ounis & MacAvaney (2025) on BGE-M3 and romanized queries.

## 3. Full catalogue in the prompt vs shortlist

### Takeaway
Shortlisting is supported both by accuracy evidence (position effects, and larger k lowering selection accuracy) and by the Groq budget. A catalogue of a few hundred items would use most of the 7,000 tokens-per-minute limit on every message.

### Cited Findings
- **"Lost in the Middle" (Liu et al., TACL 2024)**, multi-document QA with GPT-3.5-Turbo and 20 documents:
  - gold document first: 75.8%
  - gold document in the middle (position 10): 53.8%
  - gold document last: 63.2%
  - closed book: 56.1%
  - The middle position scored below having no documents at all. With 30 documents (16K model), the scores were 73.4% / 50.9% / 63.7% (first / middle / last).
  - [arXiv 2307.03172](https://arxiv.org/html/2307.03172v3)
- LELA: a lower k "substantially reduces recall" and a higher k "lowers selection accuracy". They chose k=10 as the safe default. Larger LLMs were more robust to candidate position than smaller ones. Selection accuracy fell for all tested models as input grew. — [arXiv 2601.05192](https://arxiv.org/html/2601.05192v1); [search summary of appendix](https://arxiv.org/pdf/2601.05192)
- OneNet and OVEL both shortlist because full candidate sets exceed context or latency budgets. — [OneNet](https://arxiv.org/html/2410.07549v1); [OVEL arXiv 2403.01411](https://arxiv.org/pdf/2403.01411)
- Zepto moved from a static brand list in the prompt to retrieval, cutting prompt size from more than 4,500 to about 1,300 tokens, with lower latency. — [Analytics India Magazine](https://analyticsindiamag.com/ai-features/zeptos-spellchecker-fixes-errors-with-a-little-help-from-llms/)

### Inferences
- Token arithmetic (my estimate, not measured): a few hundred items at about 8–15 tokens each (ID, name, Urdu name, unit) comes to roughly 2,000–5,000 tokens per call. Under 7,000 TPM, that allows about one or two messages per minute account-wide. Under 200k tokens per day, it allows roughly 40–100 messages per day for all shops. A top-10 shortlist is about 150–300 tokens.
- Full-catalogue prompting could be tolerable for tiny shops (under about 50 items). For a few hundred items, both cost and position effects argue against it.

### Gaps
- No study measured entity-selection accuracy against candidate-list size for product names specifically. The LELA appendix curves were not retrieved in full.

## 4. Ambiguity: abstaining, asking, and constraining to offered IDs

### Takeaway
Include an explicit "none / ask" option among the choices, as LELA, GenDecider and MHEL-LLaMo do. Validate the returned ID in code against the offered set. Groq's guaranteed (strict) schema decoding is documented only for gpt-oss models, so for Qwen the code-side check is required.

### Cited Findings
- LELA adds "None of the candidates" as option 0. On ESCO, 813 of 1,824 test mentions are NIL, and a predict-UNK baseline (44.57) beat LELA's best (39.36). Abstention-heavy data is hard for LLM selectors. — [arXiv 2601.05192](https://arxiv.org/html/2601.05192v1)
- GenDecider outputs either a candidate ID or "None", and argues this avoids forced false positives. — [NAACL 2024 short](https://aclanthology.org/2024.naacl-short.22.pdf)
- MHEL-LLaMo frames linking as multiple-choice QA in which the LLM picks a candidate or predicts NIL. — [arXiv 2601.08500](https://www.arxiv.org/pdf/2601.08500)
- NASTyLinker is a NIL-aware linker built on clustering rather than an LLM. — [arXiv 2303.04426](https://arxiv.org/pdf/2303.04426)
- Self-consistency (several samples with a majority vote) plateaus at about 3 samples in LELA. Vote disagreement is a possible ambiguity signal, but it multiplies token cost. — [arXiv 2601.05192](https://arxiv.org/html/2601.05192v1)
- **Groq Structured Outputs.** `strict: true` (constrained decoding that guarantees schema compliance) is limited to the gpt-oss models. Other models get best-effort JSON that "may return validation errors", and retries are advised. Streaming and tool use are not supported with Structured Outputs. — [Groq docs](https://console.groq.com/docs/structured-outputs); [LangChain ChatGroq reference](https://reference.langchain.com/python/langchain-groq/chat_models/ChatGroq/with_structured_output)
- Drive-thru voice vendors warn that LLMs can invent menu items or prices and recommend verifying output against the menu database. This is vendor opinion. — [hi.auto glossary](https://hi.auto/resources/glossary/large-language-model-llm/)

### Inferences
- Put the offered IDs in a JSON-schema `enum` together with a sentinel such as `"ASK"`. With qwen this is best-effort, so code must still reject any ID that was not offered. Rejection should become a clear error or an ask-the-owner prompt, not a silent substitute.
- The cross-script bias (models under-confirm true matches in non-Latin script) means abstention rates may be higher for Urdu-script input. Track ask rate by script.

### Gaps
- I found no calibrated confidence or selective-prediction numbers (risk–coverage curves) for LLM entity selection in this kind of setting.
- Whether Groq honors `enum` for qwen models in best-effort mode was not documented in what I found. It needs a direct test.

## 5. Learned aliases and user-confirmed mappings

### Takeaway
Practitioner systems store learned variants (spelling variants, synonym lists, user reformulations) and feed them back into retrieval. I found no academic measurement of alias memory in LLM entity linking for this setting. The approach is standard practice rather than a benchmarked result.

### Cited Findings
- Zepto mines user reformulation pairs as unlabeled learning signal and keeps spelling variants in its retrieval store. — [Analytics India Magazine](https://analyticsindiamag.com/ai-features/zeptos-spellchecker-fixes-errors-with-a-little-help-from-llms/)
- A drive-thru ordering patent maps spoken variants to canonical items through synonym lists ("bacon lettuce tomato sandwich" → "BLT sandwich"). — [USPTO patent PDF](https://image-ppubs.uspto.gov/dirsearch-public/print/downloadPdf/12504949)
- Sciforce's drive-thru case study manually restructured menus and linked marketing names to internal product IDs. Vendor account. — [Sciforce case study](https://www.sciforce.solutions/case-studies/menu-aware-nlp-order-structuring)
- LELA also supports "prior-based dictionaries" (mention → entity priors) as a candidate generator. — [arXiv 2601.05192](https://arxiv.org/html/2601.05192v1)

### Inferences
- When the owner confirms "dudh" → Milk(id 42), store (shop_id, normalized mention text, product_id, count) in an alias table. Later lookups of that exact string can rank this candidate first.
- Under the owner rule, the LLM still makes the final choice, with the alias shown as evidence ("previously confirmed").
- Aliases also fix the cross-script problem by storing دودھ, doodh and dudh against the same ID.

### Gaps
- No measured gain from alias memory in LLM linking was found.

## 6. Restaurant/grocery ordering systems that map spoken item names to menus

### Takeaway
Published material is mostly patents, vendor case studies and engineering-blog summaries. I found no peer-reviewed benchmark. The common pattern has three parts: a normalized menu with synonyms, matching (embeddings, NER or LLM), and validation against the live menu before anything is committed.

### Cited Findings
- A patent embeds each menu item name with an LLM and scores streaming transcription by cosine distance to the items. — [USPTO patent PDF](https://image-ppubs.uspto.gov/dirsearch-public/print/downloadPdf/12504949)
- AWS published a drive-thru ordering reference built on Amazon Nova Sonic with dynamic menu displays. — [AWS ML blog](https://aws.amazon.com/blogs/machine-learning/voice-ai-powered-drive-thru-ordering-with-amazon-nova-sonic-and-dynamic-menu-displays)
- Sciforce's system started as rule-based NLP and is moving to an LLM pipeline. — [Sciforce](https://www.sciforce.solutions/case-studies/menu-aware-nlp-order-structuring)
- Zepto: an LLM rewrite plus catalogue RAG for vernacular grocery queries, +7.5% conversions on affected queries (numbers above). — [Analytics India Magazine](https://analyticsindiamag.com/ai-features/zeptos-spellchecker-fixes-errors-with-a-little-help-from-llms/)
- A viral Blinkit case where gibberish queries returned chocolates suggests a fallback matching path. Blinkit made no official statement. This is a cautionary note about silent fallbacks. — [ThePrint](https://theprint.in/feature/type-like-a-toddler-on-blinkit-and-it-shows-you-chocolate-is-it-a-dark-pattern/2957368/)

### Inferences
- The kiryana case is closer to Zepto's (vernacular grocery names in Latin script) than to drive-thru voice. Zepto's measured design, an LLM normalize/translate step plus catalogue retrieval of variants, is the most transferable published evidence.

### Gaps
- No primary engineering post from Swiggy, Zomato, Blinkit or Instacart with metrics on transliterated or Hinglish item matching was found in this session. The Zepto figures come from trade press, not a primary Zepto post.
