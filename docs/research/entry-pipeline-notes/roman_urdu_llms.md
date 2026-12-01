# LLM understanding of Roman Urdu, Hinglish, Urdu script and code-mixed South Asian text (and pivot vs direct extraction)

Research date: 2026-12-01. About 17 searches and fetches. Most measured evidence is for **Hindi or Hinglish**, not Roman Urdu. Spoken Hindustani (Hindi and Urdu) is shared at the colloquial level, so Hinglish results are the nearest proxy. That is an inference, not a measured equivalence.

## 1. Benchmarks measuring LLMs on Roman Urdu / Hinglish understanding (NER, slot filling, intent)

### Takeaway
No benchmark measures LLMs on **Roman Urdu** NER, slot filling or intent. Roman Urdu LLM work is limited to idiom translation, transliteration and safety. The best measured proxy is COMI-LINGUA (Hinglish, 2025). Its main results:
- Zero-shot NER is mediocre for every LLM: macro F1 is about 44–67.
- One example in the prompt (one-shot) adds about 10–30 points.
- Fine-tuned 7–8B models reach about 94–95 NER F1.

### Cited Findings
- **COMI-LINGUA** (arXiv 2503.21670v3, Sep 2025) is a Hinglish dataset in both Roman and Devanagari script:
  - 125,615 instances with 3 annotators each. Tasks are language ID (LID), matrix-language ID (MLI), NER, POS tagging and MT.
  - The test set has 5,000 instances per task.
  - [COMI-LINGUA](https://arxiv.org/html/2503.21670v3)
- COMI-LINGUA NER macro F1, zero-shot → one-shot ([COMI-LINGUA](https://arxiv.org/html/2503.21670v3)):

  | Model | NER 0-shot | NER 1-shot |
  |---|---|---|
  | claude-3.5-sonnet | 56.7 | 85.0 |
  | gpt-4o | 60.1 | 76.0 |
  | gemini-1.5-Flash | 43.8 | 66.0 |
  | LLaMA-3.3-70B-instruct | 66.8 | 78.4 |
  | command-a (111B) | 66.6 | 77.3 |
  | mistral-7B-instruct | 50.2 | 52.6 |
  | Non-LLM tool "codeswitch" | 81.2 | – |

  The non-LLM tool beat every zero-shot LLM.
- COMI-LINGUA 7–8B models, NER F1 (zero-shot / one-shot / fine-tuned) ([COMI-LINGUA](https://arxiv.org/html/2503.21670v3)):

  | Model | 0-shot | 1-shot | Fine-tuned |
  |---|---|---|---|
  | Llama-3.1-8B | 64.86 | 68.54 | 95.25 |
  | Qwen2.5-7B | 57.37 | 74.04 | 94.27 |
  | aya-expanse-8b | 59.88 | 79.18 | 94.90 |

  Qwen2.5-7B zero-shot POS F1 was 9.06, a format or instruction-following collapse.
- Failure modes reported in COMI-LINGUA ([COMI-LINGUA](https://arxiv.org/html/2503.21670v3)):
  - Truncation, and copying the one-shot example into the output (gpt-4o, command-a).
  - Invented entity labels, empty outputs and code snippets from small models.
  - Qwen2.5-7B producing output in the wrong script.
  - Failures on noisy or script-mixed input.
- COMI-LINGUA MT from Romanized Hinglish (RH) to English, BLEU, zero-shot → one-shot ([COMI-LINGUA](https://arxiv.org/html/2503.21670v3)):

  | Model | 0-shot | 1-shot |
  |---|---|---|
  | LLaMA-3.3-70B | 50.5 | 54.8 |
  | claude-3.5-sonnet | 48.6 | 52.2 |
  | gpt-4o | 27.5 | 50.2 |
  | Llama-3.1-8B | 15.6 | 35.3 |
  | Qwen2.5-7B | 14.2 | 18.3 |
  | mistral-7B | 5.4 | 19.6 |
- **Urdu (native script) LLM benchmarks**:
  - "Generalists vs Specialists" (arXiv 2407.04459, 2024) tested GPT-4-Turbo and Llama-3-8B-Instruct. Best NER was 63.95 for GPT and 53.96 for Llama, both with chain-of-thought.
  - Fine-tuned Llama won 4 tasks, including NER. Specialist fine-tuned models "consistently outperform" general-purpose ones.
  - GPT sentiment reached 94.90 macro-F1 at 6-shot.
  - [Generalists vs Specialists](https://arxiv.org/html/2407.04459v2)
- **Urdu benchmark of pre-trained LLMs** (arXiv 2405.15453, v2): 7 LLMs, 17 tasks, 22 datasets, zero-shot.
  - State-of-the-art LLMs beat encoder-decoder models on most Urdu tasks.
  - Smaller models with more Urdu-specific data can beat larger models with little Urdu data.
  - [Tahir et al.](https://arxiv.org/html/2405.15453v2)
- **Roman Urdu**, the only LLM evaluations found:
  - **Urdu idioms benchmark** (arXiv 2510.17460, Findings EMNLP 2026): 4,000 pairs in both Perso-Arabic and Roman Urdu. The abstract says models are "relatively stable" on native script, and Roman Urdu is harder because it has no standard orthography. No gap size is given in the abstract. [Urdu idioms](https://arxiv.org/abs/2510.17460)
  - **Roman Urdu Adversarial Benchmark (RUAB)**, a safety benchmark: 1,200 inputs built from 400 intents. [search listing](https://aclanthology.org/2026.abjadnlp-1.37.pdf)
  - **Roman Urdu ↔ Urdu transliteration** (arXiv 2503.21530, Mar 2025): a fine-tuned m2m100 model beat RNN baselines and GPT-4o-mini. It scored Char-BLEU 97.44 for Roman Urdu→Urdu. Models trained only on Roman-Urdu-Parl "struggle significantly" on Google's Dakshina data. [Butt et al.](https://arxiv.org/html/2503.21530v1)

### Inferences
- Pakistani shop text will be Roman Urdu with English loanwords. It is closer to COMI-LINGUA's romanized Hinglish than to native-script Urdu benchmarks.
- Expect zero-shot entity and slot extraction to be noticeably imperfect on mid-size models. Few-shot examples are the single cheapest measured lever: +10 to +30 F1 on NER.
- In COMI-LINGUA, mid-size models fail mainly on format and instructions (wrong labels, empty output, wrong script), not only on comprehension. Structured-output enforcement (a JSON schema or tool calling) probably matters as much as model choice.

### Gaps
- No slot-filling or intent benchmark for Roman Urdu or Hinglish LLMs was found. LinCE, GLUECoS and IndicXTREME were not fetched; they are mostly pre-LLM, encoder-era benchmarks.
- No study on transactional or commerce utterances (sales, credit, quantities) in Roman Urdu was found.

## 2. Mid-size open models vs frontier models; is romanized input harder than native script?

### Takeaway
For off-the-shelf chat models, measured evidence says **romanized input is harder than native script** for classification. Examples:
- GPT-4o loses about 2.6 F1.
- Qwen3-80B-A3B loses about 7.7 F1, and up to 22 points on some languages.
- Hindi is the mildest case: −2.7 for GPT-4o and −4.2 for Qwen3.

Mid-size open models show larger gaps than frontier models. Romanized text is cheaper in tokens and helps models trained on it (RomanSetu). That does not carry over to off-the-shelf models reading noisy user romanization.

### Cited Findings
- **Script Gap** (arXiv 2512.10780, Dec 2025 / Mar 2026):
  - Data: real WhatsApp maternal-health triage messages, 3,153 evaluated (1,774 romanized). Languages are Hindi, Telugu, Kannada, Marathi, Punjabi and Nepali. **Urdu is not included.**
  - Romanized F1 trails native F1 by 5–12 points overall. Top-tier models lose 1–8 points.
  - [Script Gap](https://arxiv.org/html/2512.10780v2)
- Script Gap weighted F1 under direct prompting, native vs romanized ([Script Gap](https://arxiv.org/html/2512.10780v2)):

  | Model | Native | Romanized | Hindi native | Hindi romanized | Worst language |
  |---|---|---|---|---|---|
  | GPT-4o | 78.5 | 75.9 | 82.6 | 79.9 | – |
  | Qwen3-Next-80B-A3B | 78.2 | 70.5 | 82.0 | 77.8 | Kannada, 81.8 vs 59.5 |

- On HealthBench prompts with controlled content, romanized inputs average −5.4 points across five models. Claude Sonnet 4.5 drops about 3 points. [Script Gap](https://arxiv.org/html/2512.10780v2)
- Romanized inputs get lower cross-model agreement: 56.8% full agreement, vs 66.5% native and 68.2% English. They also have higher "Insufficient Information" misclassification: 25.2% vs 12.8% native. [Script Gap](https://arxiv.org/html/2512.10780v2)
- The authors say models "often correctly infer the semantic intent" of romanized queries. Their final classifications are "brittle in the presence of orthographic noise." [Script Gap abstract](https://arxiv.org/abs/2512.10780v1)
- **IndicKLAR** (arXiv 2605.29637, 2026) tested 9 open models of 1–14B: Llama 3.1 8B, Llama 3.2 1B/3B, Qwen 2.5 1.5B/7B/14B, and Gemma 3 1B/4B/12B. [IndicKLAR](https://arxiv.org/html/2605.29637)
  - Code-mixed input (with English lexical anchors) brings factual accuracy within about 0.05 of English. Native script trails by up to about 0.50.
  - Code-mixed input beats both native and romanized-only input by 10–20 points. Romanization alone gives "only modest gains."
  - Sarvam-1 on Hindi scored 0.439 native, 0.729 code-mixed and 0.737 English.
- **RomanSetu** (ACL 2024, AI4Bharat) used Llama 2 7B, continually pretrained and instruction-tuned on romanized text. This is not off-the-shelf use. [RomanSetu](https://arxiv.org/html/2401.14280v3)
  - Hindi token fertility fell from 7.36 tokens per word (native) to 2.98 (romanized) with the Llama 2 tokenizer.
  - Romanized embeddings sit closer to English (cosine 0.50 vs 0.40 for Hindi).
  - Results were mixed by task after romanized instruction tuning:

    | Task | Native | Romanized |
    |---|---|---|
    | IndicSentiment | 88.88 | 82.44 |
    | IndicXNLI | 42.3 | 38.38 |
    | BoolQ | 60.04 | 46.95 |
    | IndicCOPA | 37.3 | 45.45 |
    | En→XX MT (chrF) | 37.40 | 46.87 |
- For **off-the-shelf Llama 2 base**, 1-shot Hindi→English MT was better from native script: 40.49 vs 29.24 chrF. [RomanSetu](https://arxiv.org/html/2401.14280v3)
- Interpretability work reports that intermediate layers sometimes represent Hindi in romanized form (arXiv 2502.07424). Another paper reports that romanized and native representations are "largely isolated" inside models (arXiv 2604.05090). These come from search snippets only and were not fetched. [arXiv 2502.07424](https://arxiv.org/pdf/2502.07424.pdf); [arXiv 2604.05090](https://arxiv.org/pdf/2604.05090)
- **Frontier vs open on Hinglish** (COMI-LINGUA): LLaMA-3.3-70B was competitive with or better than GPT-4o and Claude 3.5 on NER (66.8 zero-shot) and on romanized MT (50.5 BLEU zero-shot). 7–8B models trailed badly zero-shot, for example 14–16 BLEU on romanized MT. [COMI-LINGUA](https://arxiv.org/html/2503.21670v3)
- **Transliteration benchmark** (arXiv 2505.19851, May 2025): GPT-4o, GPT-4.1 and GPT-4.5 generally outperform IndicXlit, Gemma-3-27B and Mistral-Large on Dakshina and Aksharantar across 10 Indian languages. The abstract has no numbers and the language list was not confirmed. [Beyond Specialization](https://arxiv.org/abs/2505.19851)

### Inferences
- A 27B-class open model on Groq should sit between the 7–8B and 70B results above. The Script Gap Qwen3-80B-A3B result (−7.7 F1 on romanized input) is the closest measured analogue for a Qwen mid-size model on real user romanization.
- Shopkeeper messages are heavily code-mixed with English loanwords ("milk", "cash", "udhaar", item names). Per IndicKLAR, this likely helps more than pure romanized Urdu would.
- Benchmarking candidate Groq models on a project-specific test set is necessary. No published result covers Roman Urdu transaction extraction for Qwen3, gpt-oss or Kimi.

### Gaps
- No measured results were found for gpt-oss, Kimi or Qwen3 27B-class models on Roman Urdu or Hinglish.
- The Qwen3 technical report's multilingual results (claimed coverage of 119 languages) were not fetched, so Urdu-specific Qwen3 numbers are unverified.
- The model name "qwen/qwen3.8-27b" could not be verified against any source in this research.

## 3. Numbers spoken as words in Urdu/Hindi (pachpan, dhai sau, sava, dedh)

### Takeaway
**No measured LLM accuracy was found** for Hindi or Urdu number words, romanized or native: no inverse text normalization (ITN) benchmark and no numeral-normalization benchmark. Existing Hindi ITN systems are hand-written finite-state grammars, which the owner's rule excludes. General numeracy work shows LLM accuracy drops when numbers appear in under-represented scripts or formats.

### Cited Findings
- indic-punct (AI4Bharat, 2022) does inverse text normalization for Hindi and other Indic languages with hand-written WFST grammars, not LLMs. [indic-punct](https://arxiv.org/abs/2203.16825v1)
- "1,729 vs. 1729: The Effect of Scripts and Formats on LLM Numeracy" (Findings ACL 2026) reports that accuracy "drops substantially" when numbers are rendered in under-represented scripts or formats. Its tasks are script ID, converting numerals to digits, and arithmetic. Whether Devanagari or Urdu numerals or number words are included was not confirmed: the page returned 404 and only a search snippet was seen. [search listing](https://preview.aclanthology.org/ingest-acl/2026.findings-acl.518/)
- ArabicNumBench (Feb 2026) evaluates 71 models on Arabic number reading. It is an analogous design for a different language and was seen in a search snippet only. [arXiv 2602.18776](https://arxiv.org/abs/2602.18776v1)
- A 2026 vendor white paper (HAN Digital) recommends deterministic rules for numbers and currency, with LLMs as a fallback. This is opinion without published methodology. [HAN Digital](https://www.handigital.com/wp-content/uploads/2026/05/HAN-DIGITAL-Inverse-Text-Normalization-ITN.pdf)

### Inferences
- Hindi and Urdu 1–99 number words are irregular, and fractional multipliers (sava = ×1.25, dedh = 1.5, dhai = 2.5, paune = ×0.75) are rare in training data. Treat number-word conversion as the **highest-risk field**.
- It should be explicitly tested: every 1–99 form, plus sau, hazaar and lakh compounds and the fractional forms, across spelling variants.
- Within the owner's "LLM only" rule, the cheapest measured-in-spirit levers are:
  - few-shot examples covering irregular numbers;
  - asking the model to output both the number-word span it read and the digits, so mistakes are auditable;
  - possibly a second LLM verification pass.
- These are suggestions; none has been measured for this task.

### Gaps
- No benchmark or paper measures LLM accuracy on "pachpan → 55" style conversion, romanized or native script.
- No data was found on whether translation to English preserves number words correctly. For example, "pachpan" may survive as "pachpan" or be mistranslated.

## 4. Translate-first (pivot) or transliterate-first vs direct extraction

### Takeaway
Measured evidence favours **normalising or translating before the task** for classification and QA on native-script or romanized Indic input. Two studies show this:
- In Script Gap, romanized→native normalisation recovered most of the gap, and did better than translating to English.
- In IndicKLAR, translate-then-answer added about +0.17 to +0.29 accuracy.

The evidence also shows entity damage during conversion. No study measured pivoting for **structured extraction** of names and numbers from code-mixed text, so its net effect on entity and number fidelity is unmeasured.

### Cited Findings
- **Script Gap** RQ1, weighted F1. "Native baseline" is the score on native-script messages without any conversion. [Script Gap](https://arxiv.org/html/2512.10780v2)

  | Model | Romanized, direct | Romanized→English | Romanized→native | Native baseline |
  |---|---|---|---|---|
  | GPT-4o | 75.9 | 78.9 | 80.1 | 78.5 |
  | Qwen3-80B | 70.5 | 77.1 | 78.0 | 78.2 |

  - Normalisation "degrades GPT-4o's emergency recall" and still hurts Punjabi and Kannada for Qwen3-80B.
  - Their deployed mitigation re-ran only uncertain cases with native-script normalisation plus chain-of-thought. GPT-4o romanized F1 rose from 75.9 to 82.5; Qwen3-80B rose from 70.5 to 76.4.
- **IndicKLAR** (2026), factual QA with open 1–14B models. [IndicKLAR](https://arxiv.org/html/2605.29637)
  - Two-step translate-to-English then answer: Llama 3.1 8B on Assamese rose by +0.223 from 0.475. Qwen 2.5 14B rose by +0.287 from 0.409.
  - Translate-in-Thought, a single-call variant, averaged +0.178 when translating into English and +0.165 into code-mixed text. It was faster than the baseline: 0.09 s vs 0.13 s per sample on Llama 3.1 8B.
  - Gains need scale. Llama's mean accuracy was 0.26 at 1B and 0.71 at 8B, and small models sometimes fell below baseline.
  - The error analysis found:
    - transliterated **entity names** coming out misspelled or similar-sounding;
    - partial translation, where only the subject was translated;
    - queries left barely converted.
- **Self-translate** (Etxaniz et al., NAACL 2024): a model translating its own input to English beats direct inference across 5 tasks. Gains are larger for bigger models and high-resource languages. External MT beats self-translate, but the gap narrows at scale. Exact numbers were not retrieved. [ACL Anthology](https://aclanthology.org/2024.naacl-short.46); [arXiv](https://arxiv.org/abs/2308.01223)
- **"Is Translation All You Need?"** (arXiv 2403.10258): translation is not optimal for all tasks. Culture- or language-specific tasks do better when prompted in the native language. Seen in a snippet only. [arXiv 2403.10258](https://arxiv.org/html/2403.10258v3)
- **RomanSetu** proposed multi-script prompting (romanized plus native together) as promising in v1. The v3 text has no multi-script experiments. [RomanSetu](https://arxiv.org/html/2401.14280v3)

### Inferences
- Existing pivot results are for **classification and QA**, where small wording losses don't matter. Bookkeeping extraction needs exact names ("Aslam"), item names and amounts.
- The IndicKLAR error analysis (misspelled or similar-sounding entities, partial translation) is the main measured warning that a pivot step can corrupt exactly those fields.
- A plausible design consistent with the evidence:
  - Do direct extraction with the original text kept in context.
  - Optionally have the model write an English gloss inside the same call, as in the single-call Translate-in-Thought pattern.
  - Copy entity strings verbatim from the source.
  - Avoid a separate translate call whose output replaces the original.
- This is an inference and should be A/B tested on a project set.
- Transliterating Roman Urdu into Urdu script before extraction is the Script Gap winner for classification. It is risky for a mid-size model, because Roman→Urdu transliteration is itself error-prone and Roman Urdu spelling is unstandardised.

### Gaps
- No head-to-head was found of pivot vs direct for **structured extraction or slot filling** on code-mixed or romanized Hindi or Urdu.
- No measurement was found of number preservation through translation.
- No study was found on prompt language (English instructions vs Urdu instructions) for Roman Urdu input.

## 5. Spelling variation (doodh / dudh / doodhh)

### Takeaway
Spelling variation is well documented as a cause of romanized-text failures. Script Gap attributes the romanized gap to orthography, not to comprehension or typing noise, and found that models infer intent but produce brittle final outputs. No study isolates spelling variants and measures LLM accuracy per variant for Roman Urdu or Hindi.

### Cited Findings
- Script Gap: the romanized gap is "orthographic rather than caused by typing noise or content differences." Comprehension-controlled aggregate F1 was 74.8 native vs 70.9 romanized (n = 1,527). Romanized inputs flip labels more across temperatures 0–1 (Qwen3-32B, figure only). [Script Gap](https://arxiv.org/html/2512.10780v2)
- One Hindi word has many romanizations, e.g. पानी → pani, paanee, paani, paanii. The ACL Findings 2026 transliteration paper recommends testing multiple spellings per word. Seen in a snippet only. [ACL Findings 2026](https://aclanthology.org/2026.findings-acl.1176.pdf)
- Roman Urdu has no standard orthography; both the Urdu idioms paper and the transliteration paper flag this as a core difficulty. Models trained only on Roman-Urdu-Parl degrade significantly on Dakshina, showing a domain or spelling-convention shift. [Urdu idioms](https://arxiv.org/abs/2510.17460); [Butt et al.](https://arxiv.org/html/2503.21530v1)
- Phonetic-perturbation attacks degraded BERT on Hinglish and Benglish (arXiv 2310.18155). Hinglish red-teaming uses phonetically similar misspellings to bypass LLM safety (arXiv 2505.14226). Both seen in snippets only. [arXiv 2310.18155](https://arxiv.org/pdf/2310.18155v1.pdf); [arXiv 2505.14226](https://arxiv.org/pdf/2505.14226v3)
- A LoResLM 2026 paper studies tokenizer robustness to romanization and noisy spelling in informal Hindi. Results were not fetched. [LoResLM 2026](https://aclanthology.org/2026.loreslm-1.2.pdf)

### Inferences
- An item-name mismatch is likely when the model copies the user's spelling verbatim: the same milk sale could be logged as "dudh" one day and "doodh" the next. Two LLM-only ways to make canonicalisation measurable:
  - prompting the model to map to the shop's existing item list, passed as context;
  - giving few-shot examples with variant spellings.
- Test sets should include several spellings of each item and number word.

### Gaps
- No per-variant accuracy measurement was found for LLMs on Roman Urdu.
- No study was found on whether giving the LLM a canonical entity list (customers, items) in the prompt improves robustness to spelling variants in this setting.
