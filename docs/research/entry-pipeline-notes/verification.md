# Verification of LLM structured extraction: detecting omissions and hallucinations before human review

Context: Enterlogue, a Pakistani shop bookkeeping app. Known failure: "ek doodh becha pachpan mein" becomes a draft in which the model drops the spoken price "pachpan" (55), so the catalogue price (e.g. 50) fills the field and looks correct. Constraints: free-tier Groq (qwen/qwen3.8-27b, 1,000 output tokens/min, 200k tokens/day account-wide). Owner rule: only LLMs interpret language; code may compare model outputs, check that quoted evidence appears in the input, and validate IDs.

Notes on method: about 16 tool calls. Primary PDFs were read for Gero et al. 2023 (self-verification) and Dhuliawala et al. 2023 (CoVe), and the arXiv HTML for Beck et al. 2025 (Bias in the Loop). The Groq API reference was fetched directly. Several other items (SelfCheckGPT, semantic entropy, Buçinca et al., Kim et al.) come only from abstracts or search snippets and are marked as such. Most of the 2026 items are preprints or conference submissions.

---

## 1. Self-consistency, multiple sampling and agreement checks for extraction

### Takeaway
Sampling the same extraction several times and voting gives measured F1 gains on extraction: one 2026 clinical study went from 0.842 to 0.903 micro-F1 with 3 samples. Disagreement between samples is the best-supported black-box uncertainty signal, and it beats verbalized confidence. But samples from one model share blind spots. If the model systematically ignores "pachpan", all samples can agree on the catalogue price, so agreement does not guarantee correctness.

### Cited Findings
- **Self-consistency for extraction (measured):** A 2026 study extracted social-determinants-of-health events from clinical notes with reasoning LLMs. It prompted the model 3 times per note and took a majority vote. Micro-F1 rose from 0.842 to 0.903, and post-processing on top reached 0.929. Cost: 3x the calls. — [Using reasoning LLMs to extract SDOH events from clinical notes (arXiv 2604.13502)](https://arxiv.org/html/2604.13502v2); [PMC version](https://pmc.ncbi.nlm.nih.gov/articles/PMC13501414/). (Numbers are from the search summary. I did not open the full text.)
- **Consistency as an error signal (measured, QA/reasoning, not extraction):** In Xiong et al. (ICLR 2024), sampling several responses and measuring their consistency beat a single verbalized confidence for calibration and failure prediction. On GSM8K, failure-prediction AUROC rose from about chance to 92.7%. Hybrids that combine answer agreement with verbalized confidence (Avg-Conf, Pair-Rank) did best, especially with small sampling budgets. — [Can LLMs Express Their Uncertainty? (arXiv 2306.13063)](https://arxiv.org/html/2306.13063); [ICLR 2024 paper](https://proceedings.iclr.cc/paper_files/paper/2024/file/6733cf15e10e2cd1d59af033c3bb8507-Paper-Conference.pdf)
- A AAAI paper reports that sample-consistency calibration discriminates correct from incorrect predictions better than verbalized and probability-based baselines. — [Calibrating Large Language Models with Sample Consistency (AAAI)](https://ojs.aaai.org/index.php/AAAI/article/download/34120/36275)
- **SelfCheckGPT (Manakul et al., EMNLP 2023):** This is black-box hallucination detection. It samples N responses and scores each sentence by whether the other samples support it, using BERTScore, QA, n-gram, NLI or LLM-prompt variants. It reports considerably higher sentence-level AUC-PR than grey-box (probability-based) methods. I did not retrieve exact AUC-PR values. — [SelfCheckGPT (arXiv 2303.08896)](https://arxiv.org/abs/2303.08896); [EMNLP 2023](https://aclanthology.org/2023.emnlp-main.557)
- **Semantic entropy (Farquhar et al., Nature 2024, 630:625–630):** It clusters sampled answers by meaning and computes entropy over the clusters. It is evaluated by AUROC for predicting incorrect answers. I did not retrieve exact AUROC values. A later Bayesian estimator reportedly matches its AUROC with 53% of the samples. — [Nature DOI record](https://api.crossref.org/works/10.1038%2FS41586-024-07421-0); [OATML blog](https://oatml.cs.ox.ac.uk/blog/2024/06/19/detecting_hallucinations_2024.html); [arXiv 2504.03579](https://arxiv.org/pdf/2504.03579v2.pdf)
- **Caution on benchmark transfer:** On a non-standard 2026 benchmark (BEACON preprint), standalone semantic entropy reached only 0.5951 AUROC and the best SelfCheckGPT variant 0.5792, which is near chance. Performance depends strongly on the task. — [BEACON (arXiv 2606.07528)](https://arxiv.org/pdf/2606.07528)
- **Correlated errors limit agreement as a signal:** Kim et al. (ICML 2025) studied more than 350 LLMs and found "substantial correlation in model errors". On one leaderboard, two models agree 60% of the time when both are wrong. Correlation is higher for models that share a provider or architecture, and for larger, more accurate models. — [Correlated Errors in Large Language Models (arXiv 2506.07962)](https://arxiv.org/abs/2506.07962); [PMLR v267](https://proceedings.mlr.press/v267/kim25e.html)
- A 2026 preprint finds that polling-style aggregation of model answers "fails to yield a reliable truth signal" because errors are strongly correlated within and across model families. — [arXiv 2603.06612](https://arxiv.org/pdf/2603.06612)
- **Groq constraint:** The Groq chat completions API supports only `n=1`. Other values return HTTP 400. So k samples need k separate requests, and each one uses rate-limit budget. `temperature` (0–2, default 1) is supported. — [Groq API reference](https://console.groq.com/docs/api-reference)

### Inferences
- **Self-consistency is a weak detector for the "pachpan" failure.** The drop is probably systematic, caused by a prompt that lets the catalogue price fill the field or by a model that is weak on Urdu number words. Systematic errors repeat across samples at the same temperature, so k-sample agreement would often be unanimous and wrong. Agreement still catches the random part of the error rate.
- **Agreement is more useful between differently framed calls** than between identical calls, for example extraction versus a separate "list every number word you heard" call (see section 4). The comparison of their outputs is a code operation and fits the owner rule.
- **Cost on Groq (my estimate):** a draft JSON for one sale is maybe 60–150 output tokens without reasoning. qwen3 thinking tokens could add several hundred, so reasoning should be disabled or capped for extraction calls. At 1,000 output TPM, 3 samples x ~120 tokens is ~360 output tokens per entry, which caps the shop at roughly 2–3 entries per minute account-wide. The 200k tokens/day budget (input plus output) is also used up quickly by repeated long system prompts. Self-consistency at k>=3 for every entry is probably not affordable at multi-shop scale. k=2, or sampling only when another signal fires, is more realistic.

### Gaps
- I found no study measuring self-consistency specifically for **omission** errors (a field missing or defaulted) as opposed to wrong values.
- I found no study of agreement-based detection on code-mixed Urdu/Hindi (Roman Urdu) speech transcripts or number words.
- I did not obtain exact SelfCheckGPT AUC-PR and semantic-entropy AUROC figures; the primary PDFs were not read.

---

## 2. Independent second reading, verifier or critic models, and correlated errors

### Takeaway
Multi-step verification by the same model gives modest but consistent extraction gains. Self-verification raised F1 by 0.056 on average, and by more than 0.3 in one case. Verifiers mainly remove hallucinations: they raise precision and slightly reduce true positives. They do not find omissions unless explicitly asked to. Verification works better when the verifier does not see the original answer ("factored"). Same-model and even cross-model verifiers fail together much more often than independence would predict. Different models reduce, but do not remove, the correlation. Deterministic checks (code or tests) are much stronger referees.

### Cited Findings
- **Self-verification for clinical IE (Gero et al., Microsoft, 2023), primary PDF read:**
  - Pipeline: 4 calls to the same LLM with different prompts: Extract, then Omission ("find missing elements"), then Evidence (ground each element in a text span), then Prune (remove elements whose evidence does not support them).
  - Average F1 gain across models and tasks: 0.056. Large cases: GPT-4 gained more than 0.1 F1 on clinical-trial-arm extraction, and more than 0.3 on medication status. Example: GPT-4 trial arms went from 0.419 to 0.530, and GPT-3.5 trial arms from 0.512 to 0.575. Medication name with GPT-3.5 went from 0.929 to 0.935, and MIMIC-IV ICD-10 with GPT-4 from 0.487 to 0.533.
  - **Ablation:** the Omission step increases recall but lowers precision, and Prune increases precision. Medication name with GPT-3.5: recall 0.929 to 0.949 with Omission; precision 0.928 to 0.946 with Prune; full SV F1 0.935. On long inputs, the Omission step provided most of the gain.
  - **Putting all steps into one prompt** did slightly *worse* than plain extraction (Table A5). The separate calls matter.
  - The authors name "high computational cost as multiple LLM calls are chained" as the main limitation.
  - — [Self-Verification Improves Few-Shot Clinical Information Extraction (arXiv 2306.00024)](https://arxiv.org/pdf/2306.00024)
- **Chain-of-Verification (CoVe; Dhuliawala et al., Meta, ACL Findings 2024), primary PDF read:**
  - With Llama 65B on the Wikidata list task, precision rose from 0.17 to 0.36. Hallucinated entities per answer fell from 2.95 to 0.68, but *correct* entities also fell from 0.59 to 0.38. The verifier deletes some true items.
  - MultiSpanQA F1 went from 0.39 to 0.48. FActScore on longform went from 55.9 to 71.4 with factor+revise.
  - **Factored and 2-step variants beat joint**, for example FActScore 60.8 to 63.7. The authors' explanation: verification questions "should not attend to the original baseline response as they may be prone to repeating it." Plain chain-of-thought did not reduce hallucinations.
  - — [Chain-of-Verification (arXiv 2309.11495)](https://arxiv.org/pdf/2309.11495); [ACL Findings 2024](https://aclanthology.org/2024.findings-acl.212)
- **Intrinsic self-correction is unreliable:** The TACL 2024 critical survey by Kamoi et al. concludes that in general tasks "no prior work shows reliable evidence of successful self-correction with in-context learning". Self-correction works when there is **reliable external feedback**, or after large-scale fine-tuning. Huang et al. (ICLR 2024) is cited there as a negative result for GPT-4 and GPT-3.5 on GSM8K, CSQA and HotpotQA. — [Kamoi et al., TACL 2024 (arXiv 2406.01297)](https://arxiv.org/abs/2406.01297); [ACL Anthology](https://aclanthology.org/2024.tacl-1.78)
- **Common-mode failure among verifiers ("Three Agents Are Not Three Verifiers", NeurIPS 2026 submission, abstract only):**
  - A three-model cross-model trio failed together on 17.0% of candidates. That is 5.7x the 3.0% rate expected if their errors were independent.
  - In a repository study, joint failure was 19.2% with 3 models and 8.5% with a 6-model panel, still about 5x the independence estimate.
  - Routing disagreements to a **deterministic check** (pytest) accepted 8.5% of wrong and 78.9% of correct changes. Routing them to **another model** accepted 13.6% of wrong and only 45.1% of correct changes.
  - — [NeurIPS 2026 virtual page](https://neurips.cc/virtual/2026/171491)
- "A Second Judge is Not a Second Opinion" (NeurIPS 2026 submission): two open-weight judges with identical prompts produced largely redundant errors. "Verifier redundancy is only worth as much as verifier independence." Judge choice swung macro-F1 by more than 0.36. — [NeurIPS 2026 virtual page](https://neurips.cc/virtual/2026/172889)
- LLM judges favour outputs from models similar to themselves (CAPA / "AI Oversight"). The authors suggest more diverse models to reduce this. — [arXiv 2502.04313](https://web3.arxiv.org/pdf/2502.04313)
- Opinion (non-peer-reviewed preprint): self-evaluation carries correlated error "by construction". A fresh context may help partly. — [Preprints.org 202601.0892](https://www.preprints.org/manuscript/202601.0892/v3/download)

### Inferences
- **A different prompt in a fresh context** (factored, without the first answer visible) is the cheapest decorrelation available under a single free model. CoVe shows it beats a verifier that sees the draft.
- **A different model reduces correlation**, but Kim et al. and "Three Agents" show the reduction is partial. Groq's free tier does host other model families, but they share the same 200k tokens/day account limit (to be confirmed by the reader).
- **A plain "is this draft correct?" judge suits the Enterlogue failure badly.** The draft value 50 is plausible, and a judge anchored on the draft may approve it, as joint CoVe repeats its own errors. Better: ask the second call a recall question that never shows the draft, such as "what price, if any, did the speaker say?", and let code compare the answers. This matches the owner rule: LLM interprets, code compares.
- Verifiers tend to *delete* items (CoVe positives 0.59 to 0.38). For bookkeeping, a verifier that silently drops a real sale is also an omission. Verifier output should flag fields, not auto-delete them.

### Gaps
- I found no measured catch rate for an LLM judge on **numeric field errors in extraction** specifically.
- I found no direct measurement of same-model-different-prompt versus different-model correlation on the same extraction task. "Three Agents" did not report same-model rates in its abstract.
- The CRITIC (tool-interactive critiquing) and Self-Refine papers were not fetched. Kamoi et al.'s survey frames both: gains rely on external tools or feedback.

---

## 3. Evidence grounding: verbatim quotes and spans checked in code

### Takeaway
Requiring a source span for each extracted value is now standard: LangExtract has it built in, and the Gero et al. pipeline uses it. Spans can be checked in code (exact or fuzzy match) and shown to the reviewer. Measured evidence shows that model-provided spans are usually accurate: 93% overlap with human spans for GPT-4. Grounding mostly fights **hallucination** (values not in the input). It does not detect **omission**: a defaulted catalogue price has no span, so the check needs a rule that "every field must have a span, or be explicitly marked as defaulted".

### Cited Findings
- **LangExtract (Google, open source, July 2025):**
  - Every extraction is mapped to exact character offsets in the source. Extractions that cannot be located get `char_interval = None` and can be filtered out with `[e for e in result.extractions if e.char_interval]`.
  - It renders an interactive HTML view that highlights each extraction in the original text.
  - `extraction_passes=3` is described as "Improves recall through multiple passes".
  - **No accuracy or benchmark numbers are published** on the README page I fetched.
  - — [google/langextract GitHub](https://github.com/google/langextract); [Google Developers Blog](https://developers.googleblog.com/en/introducing-langextract-a-gemini-powered-information-extraction-library/); [PyPI](https://pypi.org/project/langextract/)
- **Grounding the model's own output (Gero et al. 2023):** the Evidence step asks the same LLM to give the supporting span. Evidence spans overlapped human-annotated intervention spans 93% of the time for GPT-4 (±0.02) and 84% for GPT-3.5 (±0.03). By chance, the overlap would be under 3.7% of tokens. Mean span length was about 7–8 tokens. The Evidence step improved F1 for medication status. The authors argue highlighting "enables efficient auditing by a human", and that pruned elements could be shown to a reviewer, but they did not run a user study. — [arXiv 2306.00024](https://arxiv.org/pdf/2306.00024)
- The Prune step works because it uses the evidence span to drop unsupported elements. This raised precision, for example 0.928 to 0.946 for medication name. — [arXiv 2306.00024](https://arxiv.org/pdf/2306.00024)

### Inferences
- **For Enterlogue:** require the model to return, per field, `{value, quote, source: "spoken" | "catalogue" | "not_said"}`. Code checks that `quote` is a substring of the transcript, allowing for normalisation of whitespace and case. A price with `source: "spoken"` and a quote such as "pachpan mein" is grounded. A price taken from the catalogue must say so explicitly, so the UI can mark it as not heard. This turns the silent default into a visible one. It adds only a few output tokens per field, so it is the cheapest technique here.
- **Grounding alone does not catch the failure** if the model omits "pachpan" and also labels the price as catalogue. Detecting that needs a coverage check: is there a number word in the transcript not used by any field? See section 4. Whether a token is a number word is a language judgement, so under the owner rule an LLM must make it, not a regex.
- **Quote checking catches fabricated quotes,** but not a correct quote attached to the wrong field (for example a quantity quote used as a price). The quote should be short and the field-to-quote mapping visible to the reviewer.

### Gaps
- I found no controlled study measuring how much quote requirements reduce hallucination or omission rates in extraction, compared with no-quote prompts. LangExtract publishes no benchmark.
- I found no study on grounding for code-mixed or romanized Urdu, where speech-to-text spelling varies ("pachpan", "pachpun", "55"). Fuzzy matching thresholds are unstudied for this case.

---

## 4. Omission detection specifically

### Takeaway
The strongest measured evidence is a **separate omission-finding call**, which raises recall. Gero et al. saw medication-name recall go from 0.929 to 0.949, with most of the gain on long inputs, and repeated omission passes until none are found. Putting the omission instruction into the same prompt did not help. Omission is described in the clinical literature as a blind spot of standard evaluation, and dedicated omission-recall metrics are still immature.

### Cited Findings
- **Omission step (Gero et al. 2023):** a separate prompt to the same LLM asks it to find elements missing from the first output. For long inputs the step is repeated until no new omissions appear. It raises recall at some cost in precision, so it is paired with Prune. A one-prompt version, "Before you provide your final response: (1) Find any medications ... that were missed...", performed slightly *worse* than plain extraction. — [arXiv 2306.00024](https://arxiv.org/pdf/2306.00024)
- **LangExtract** uses multiple extraction passes "for higher recall". The README does not say how passes are merged, and gives no numbers. — [google/langextract](https://github.com/google/langextract)
- **CoVe** improved both precision and recall on MultiSpanQA (F1 0.39 to 0.48), but on the Wikidata list task the correct-item count fell (0.59 to 0.38). Verification is not a recall tool by default. — [arXiv 2309.11495](https://arxiv.org/pdf/2309.11495)
- **OmitEHR (2026 preprint):** scalable omission detection in LLM-generated clinical summaries, using a learned salience model to score candidate omissions. It reports precision among surfaced candidates. The authors say **omission recall remains future work**. — [arXiv 2611.19343](https://arxiv.org/html/2611.19343)
- **Commentary (2026 preprint):** standard evaluation of LLM clinical tools mostly catches precision errors, so omitted information often goes unnoticed. It distinguishes retrieval misses from the LLM leaving information out of its output. — [arXiv 2607.24793](https://arxiv.org/pdf/2607.24793)

### Inferences
- **For Enterlogue, the most targeted check is an "enumerate first" call** that never sees the draft: "List every quantity, price, amount and item word in this utterance, with the exact words." Code then checks that every enumerated number span is used by some field of the draft. An unused number such as "pachpan" means a probable omission: flag the entry, or block auto-filling the price. This is a coverage checklist. The LLM interprets; code compares sets of quoted spans.
- It costs one extra call with short output (~30–80 tokens for a one-line utterance). That is cheaper than k-sample self-consistency and aimed at the actual failure mode.
- The Gero et al. one-prompt result suggests not merging this enumeration into the extraction prompt. A schema field like `numbers_heard` in the same call may still help, but it shares the extraction call's blind spot. I found no measurement of this variant.

### Gaps
- I found no paper measuring "enumerate entities or numbers first, then extract" (coverage-checklist prompting) against plain extraction on recall.
- I found no evaluated "missing information" detector for short transactional utterances. Existing work is on long clinical documents.

---

## 5. Confidence calibration, logprobs and selective prediction on Groq

### Takeaway
**Groq does not expose logprobs:** "not yet supported by any of our models". It also only supports `n=1`. So token-probability confidence is unavailable, and multi-sample methods cost one request per sample. Verbalized confidence is the remaining single-call signal, but recent evidence says it discriminates poorly, clusters near the base rate, and is unstable under prompt changes. Sampling consensus or structural checks are a better basis for routing fields to the human.

### Cited Findings
- **Groq API reference:** `logprobs` is "not yet supported by any of our models" (default false). `top_logprobs` has the same wording. `n`: "only n=1 is supported", and other values return 400. — [Groq API reference](https://console.groq.com/docs/api-reference)
- A Groq community feature request asked for logprobs. The thread URL now redirects to groq.com, and its status is unknown. A third-party Rust proxy strips `logprobs`, `top_logprobs`, `logit_bias` and `n`, with a comment that Groq prohibits them. — [Groq community thread (redirects)](https://community.groq.com/t/add-support-for-logprobs-in-model-api-response/193); [chronicle-proxy source](https://docs.rs/crate/chronicle-proxy/0.4.3/source/src/providers/groq.rs)
- **Verbalized versus consistency (Xiong et al., ICLR 2024):** verbalized confidence is overconfident but does track uncertainty somewhat. Consistency across samples is better for failure prediction, and hybrids are best. — [arXiv 2306.13063](https://arxiv.org/html/2306.13063)
- **2026 preprint on selective abstention:** verbal confidence can *look* calibrated while discriminating poorly, because it clusters near the base rate. It is unstable under minor prompt changes. The authors recommend against routing on verbal confidence alone and favour sampling consensus. — [arXiv 2610.25846](https://arxiv.org/pdf/2610.25846)
- Sampled verbal confidence collapses to a handful of distinct values, per a 2026 preprint proposing a deterministic readout. — [arXiv 2609.34857](https://arxiv.org/pdf/2609.34857)
- A 2026 survey: prompting alone does not consistently remove overconfidence. — [arXiv 2609.07395](https://arxiv.org/pdf/2609.07395)

### Inferences
- On Groq, field-level routing should rest on **structural signals** rather than confidence numbers:
  - a field whose quote is missing or does not appear in the transcript;
  - a price marked `catalogue` while the coverage call found an unused number;
  - disagreement between the extraction and the independent enumeration call.
- These signals are binary and cheap, and code can check them, which satisfies the owner rule.
- Verbalized per-field confidence could be logged as a secondary signal. It should not be the gate unless a local evaluation shows it separates errors on Enterlogue data.

### Gaps
- I found no evaluation of verbalized confidence or consistency at the **field level** in structured extraction. All the evidence is from QA or reasoning.
- I could not confirm whether any Groq model has added logprobs since the API reference was published. The fetched page says none.

---

## 6. Human-in-the-loop design: automation bias and UI patterns

### Takeaway
People reviewing AI pre-filled values miss many errors, and they miss plausible-looking ones the most. In a 2,784-person randomized experiment, reviewers caught 82% of spelling or hallucination errors and about 77% of wrong-cell values, but only 31% of errors that needed rule knowledge and 21% of a technically plausible wrong value. Reviewers who like AI catch fewer errors. Interventions such as highlighting uncertainty and cognitive forcing reduce overreliance in experiments, but do not eliminate it, and users dislike the most effective ones.

### Cited Findings
- **Bias in the Loop (Beck, Eckman, Kern, Kreuter; arXiv 2509.08514, 2025; HDSR 8.2, 2026), primary HTML read:**
  - Randomized experiment with 2,784 annotators reviewing AI pre-annotations of figures from corporate-report tables, with errors injected deliberately.
  - Error-detection rates: spelling or digit errors, including hallucinations, **82%**; correct value from a different cell (wrong year or scope) **~77%**; errors needing annotation-rule knowledge **31%**; a technically correct-looking but wrong pre-annotation (BlackBerry Scope 2 case) **21%**.
  - Requiring annotators to enter the corrected value when flagging an error made them *less* likely to revise: more undercorrection, accuracy 68% vs 66%.
  - Annotators with favourable attitudes to AI showed more undercorrection and lower accuracy.
  - Review time was the same for incorrect and correct pre-annotations (54 s vs 55 s): reviewers did not slow down on errors. Time did not correlate with accuracy (r < 0.04).
  - The accuracy of the first three items had no effect.
  - Performance pay had no meaningful effect.
  - No interface interventions were tested, and there was no no-AI baseline.
  - — [arXiv 2509.08514 HTML](https://arxiv.org/html/2509.08514v1); [HDSR 8.2](https://hdsr.mitpress.mit.edu/pub/nrcn4h7d)
- **Automation bias, general:** a JAMIA systematic review (Goddard, Roudsari, Wyatt) found automation bias is mediated by "workload, task complexity, and time constraint". Training and emphasising user accountability mitigate it, and the on-screen placement of advice matters. This is cited via a secondary source; the review predates 2022. — [Thematic blog summary](https://getthematic.com/insights/human-review-ai-insights-automation-bias); [e-prescribing automation bias (PMC5356416)](https://www.ncbi.nlm.nih.gov/pmc/articles/PMC5356416/)
- Radiology: readers were susceptible to automation bias from false-positive AI findings on MR angiography. — [PMC12008054](https://www.ncbi.nlm.nih.gov/pmc/articles/PMC12008054/)
- **Cognitive forcing (Buçinca, Malaya, Gajos, CSCW 2021; 199 participants, pre-2022 but foundational):**
  - Forcing functions reduced overreliance compared with simple explainable-AI displays, but did not eliminate it.
  - The most effective designs were rated least favourably by participants.
  - Benefits concentrated in people with high need for cognition.
  - Based on the abstract and snippets only.
  - — [arXiv 2102.09692](https://arxiv.org/abs/2102.09692); [Harvard page](https://www.eecs.harvard.edu/~kgajos/papers/2021/bucinca2021trust.shtml)
- 2026 preprint: an "Assumption" forcing function, which surfaces the AI's assumptions, reduced overreliance on AI-generated plans without adding cognitive load. — [arXiv 2601.18033](https://arxiv.org/abs/2601.18033)
- **Uncertainty highlighting (CHI 2025, Spatharioti et al.):** in LLM-based search, colour-coded highlighting of likely-wrong content helped users detect errors and improved decision accuracy without affecting other outcomes. It adapts earlier work that highlighted LLM-generated code by edit likelihood. — [Effects of LLM-based Search on Decision Making (CHI 2025)](https://dangoldstein.com/papers/spatharioti_rothschild_goldstein_hofman_LLM_Search_CHI25.pdf)

### Inferences
- **The Enterlogue failure is the hardest kind for humans.** A catalogue price of 50 is plausible and internally consistent, much like the 21–31% "technically correct-looking" category in Beck et al. If the shopkeeper sees only "Milk x1 — Rs 50", expect most of these errors to be approved.
- Design implications, supported by the evidence above but not measured for this app:
  1. Show the transcript with the quoted span highlighted next to each field.
  2. Visibly distinguish "price heard: 55" from "price from catalogue: 50 (no price heard)". This uses the `source` field from section 3.
  3. When the coverage check finds an unused number, show it ("you said 'pachpan' — use 55?") rather than a generic warning.
  4. Interrupt approval only on flagged entries, to avoid alert fatigue and the user dislike Buçinca et al. reported.
- Beck et al.'s finding that requiring a corrected value reduced corrections suggests that flagging should be one tap. Fixing the value should not be required to flag it.

### Gaps
- I found no measured study of highlighting **model-filled versus user-stated fields** in a data-entry form. The closest is the CHI 2025 uncertainty-highlighting search study.
- I found no automation-bias study with small-business or shopkeeper users, low-literacy users, or voice-first bookkeeping.
- I did not open the full HDSR/arXiv figures, so the exact undercorrection rates by condition are not reported here.
