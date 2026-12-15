# LLM pipeline and agent designs for short-command form filling (Enterlogue sale drafts)

Scope: turning one Roman Urdu shopkeeper sentence into a draft sale (customer ID, product ID, quantity, unit price, cash paid) on Groq free tier, `qwen/qwen3.8-27b` (30 RPM, 1,000 RPD, 7,000 input TPM, 1,000 output TPM, 200,000 tokens/day). Today: one structured-output call (~830 tokens/entry) plus code matching. Research date: 2026-12-01. Measured results and opinion are labelled separately. The account limits above come from the brief; I did not re-check them on Groq's rate-limit page.

## 1. Single structured-output call vs multi-step pipeline vs tool-calling agent for slot filling

### Takeaway
I found no study that measures all three architectures on the same slot-filling task. The closest measured evidence (function-calling dialogue state tracking and agent benchmarks) shows two things. Framing extraction as one schema/function call per turn works well. Free-running tool-use agents are inconsistent across repeated runs and cost several calls per task. Vendor guidance says to start with the simplest fixed workflow. Under a 7,000 TPM / 200,000 TPD budget, a fixed one-call or two-step workflow is the better-supported choice over an agent loop.

### Cited Findings
**Measured**
- FnCTOD (Li et al., 2024) frames zero-shot dialogue state tracking (DST) as function calling: each domain's schema becomes a function spec, and the model fills the arguments. It improved ChatGPT's average joint goal accuracy (JGA) by 5.6% over the prior SOTA, GPT-3.5 by 4.8% and GPT-4 by 14%. 7B and 13B open models prompted in-context surpassed the earlier ChatGPT SOTA. A LLaMA2-Chat 13B fine-tuned on a small set of task-oriented dialogues reached function-calling and DST performance "comparable to ChatGPT". — [arXiv 2402.10466](https://arxiv.org/abs/2402.10466)
- ReacTOD (2026) reports zero-shot MultiWOZ 2.1 SOTA with gpt-oss-20B at 52.71% JGA, against FnCTOD with GPT-4 at 38.71%. The backbones differ, so this is not a clean architecture comparison (search-snippet level; full paper not read). — [arXiv 2605.19077](https://arxiv.org/html/2605.19077v1)
- DST-as-SRP reports SOTA strict JGA on MultiWOZ 2.1/2.4 "with up to 90% fewer requests to the LLM API" than a prior per-slot prompting method. This is measured evidence that one call for all slots beats one call per slot on cost without losing accuracy (snippet level). — [arXiv 2409.15861](https://arxiv.org/pdf/2409.15861)
- Early ChatGPT DST evaluations show high per-slot accuracy (~95%) but much lower joint goal accuracy. Getting *every* slot right in one turn is the hard metric, and it is the one that matters for a draft sale with 5 fields (snippet level). — [arXiv 2304.04256](https://arxiv.org/pdf/2304.04256.pdf)
- τ-bench (tool-agent-user benchmark, 2024): even gpt-4o, a function-calling agent, succeeds on <50% of tasks. Its pass^8 (all 8 repeated trials succeed) in retail is <25%. The authors call agents "quite inconsistent" at following domain rules. — [arXiv 2406.12045](https://arxiv.org/abs/2406.12045)
- Qwen3-family agent scores, by source:
  - Qwen3-VL report: Qwen3-32B (thinking) scores TAU2-Retail 59.6 and TAU2-Airline 38.0. — [Qwen3-VL report](https://arxiv.org/pdf/2511.21631)
  - Klear-AgentForge, an independent re-run: τ-bench Retail 48.7, Airline 28.0. — [Klear-AgentForge](https://arxiv.org/pdf/2511.05951)
  - Artificial Analysis τ²-Bench Telecom: Qwen3 32B (thinking) 30%. — via the same search results. Treat this one as secondary.
- "AI Agents That Matter" (Kapoor et al., 2024) finds that agent benchmarking which ignores cost has produced "needlessly complex and costly" state-of-the-art agents. It proposes optimizing cost and accuracy together and shows one joint optimization that "can greatly reduce cost while maintaining accuracy". I read only the abstract, so I have no specific numbers. — [arXiv 2407.01502](https://arxiv.org/abs/2407.01502)

**Opinion / guidance**
- Anthropic: "we recommend finding the simplest solution possible, and only increasing complexity when needed." It contrasts workflows, which are "orchestrated through predefined code paths", with agents, which suit cases "when flexibility and model-driven decision-making are needed at scale". It warns: "Agentic systems often trade latency and cost for better task performance" and "the autonomous nature of agents means higher costs, and the potential for compounding errors." Prompt chaining, where each call processes the previous output, is the recommended pattern for fixed decomposable tasks. — [Anthropic, Building effective agents](https://www.anthropic.com/engineering/building-effective-agents)
- Anthropic tool-design advice ("poka-yoke"): "Change the arguments so that it is harder to make mistakes". In their example they changed a tool to always require absolute file paths after the agent made relative-path errors. — [same](https://www.anthropic.com/engineering/building-effective-agents)
- Groq tool use: with local tools, "You manage the loop, which takes multiple API calls." Built-in tools run server-side, but only on gpt-oss-20b/120b. — [Groq tool use docs](https://console.groq.com/docs/tool-use)

### Inferences
- Token arithmetic from the stated limits:
  - At ~830 tokens/entry, 200,000 TPD gives ≈240 entries/day and 7,000 input TPM gives ≈8 entries/min. RPD (1,000) is not the bottleneck.
  - A ReAct/tool loop resends system prompt, tool schemas and growing history on each step. Assume 3 calls at ~1,500–2,500 input tokens each (an assumption, not measured). That is ~5–7k tokens/entry, or ≈30–40 entries/day and ~1 entry/min. For this budget an agent loop is roughly 6–8× more expensive per entry with no measured accuracy gain for a 5-slot task.
- The task has a fixed shape: always the same slots, and always the same lookups (customer by name, product by name). That is a workflow in Anthropic's terms, not an agent problem.
- A two-call pipeline needs no agent loop:
  1. The LLM extracts the mentions verbatim.
  2. Code retrieves top-k candidates with pg_trgm or Postgres full-text search.
  3. A second, small LLM call picks IDs from the shortlist, or returns "none/ambiguous".

  This matches the owner rule: the LLM interprets, code validates IDs, and PostgreSQL computes amounts. It only adds the second call when step 1 leaves ambiguity.
- Failure modes to expect from agent loops: tool-call loops, wrong tool, and inconsistency across runs (the τ-bench pass^k drop). A draft-for-approval design reduces the damage but does not reduce token cost.

### Gaps
- No head-to-head measured comparison of a single structured call vs extract→retrieve→bind vs ReAct on the same slot-filling dataset, with calls, tokens and latency reported, was found.
- No published evaluation on Roman Urdu / code-mixed Urdu-English slot filling with Qwen3 was found.
- Per-domain τ-bench numbers for gpt-4o and the failure-mode breakdown were not extracted; only the abstract was read.

## 2. Structured outputs / constrained decoding: effect on accuracy and schema design

### Takeaway
The evidence is mixed but explainable. Format restrictions hurt multi-step reasoning when the answer key comes before any reasoning or the prompt does not match the schema. They help classification-like tasks by restricting the answer space. Shop-entry extraction is closer to classification and extraction than to maths reasoning. Strict constrained decoding is available for `qwen/qwen3.8-27b` on Groq, but not in the same call as tool use.

### Cited Findings
**Measured**
- Tam et al., "Let Me Speak Freely?" (EMNLP 2024 Industry):
  - Zero-shot GSM8K, text vs JSON (FRI) prompting: GPT-3.5 76.6→49.3; Claude 3 Haiku 86.5→23.4; LLaMA 3 8B 74.7→48.9; Gemini 1.5 Flash 89.3→89.2; Gemma 2 9B 86.5→84.2.
  - Classification improved with JSON. DDXPlus: GPT-3.5 44.1→55.5; Haiku 33.8→52.0; Gemini 41.6→60.3; Gemma 22.9→53.0.
  - One exception: LLaMA 3 8B on Task280 went 65.3→39.5.

  — [arXiv 2408.02442v3](https://arxiv.org/html/2408.02442v3)
- Same paper: in JSON-mode, "100% of GPT-3.5 Turbo responses placed the 'answer' key before the 'reason' key", meaning the model answered before reasoning. The authors name key order, and decoupling reasoning from format, as important factors. A two-step "answer in natural language, then convert to format" approach was close to unrestricted performance. — [same](https://arxiv.org/html/2408.02442v3); [ACL Anthology](https://aclanthology.org/2024.emnlp-industry.91)
- Same paper, gpt-4o-mini, NL / FRI / JSON-mode / JSON-schema: GSM8K 94.57 / 87.17 / 86.95 / 91.71; Last Letter 83.11 / 84.73 / 76.00 / 86.07. With schema-constrained output the drop is small. — [same](https://arxiv.org/html/2408.02442v3)
- Limitations of the study: a 2-field schema only; no models larger than GPT-3.5-class except gpt-4o-mini; an LLM parser was used for answers (κ=0.86 with GPT-4-turbo). — [same](https://arxiv.org/html/2408.02442v3)
- Rebuttal (.txt, "Say What You Mean"), Llama 3 8B Instruct, unstructured vs structured with a prompt aligned to the schema: GSM8K 0.77 vs 0.78; Last Letter 0.73 vs 0.77; Shuffle Objects 0.41 vs 0.44. The authors attribute the original drops to prompt/schema mismatch and parsing. — [dottxt blog](https://blog.dottxt.ai/say-what-you-mean.html)
- An independent replication (Castillo) found the rebuttal holds for LLaMA3-8B but did *not* reproduce it for GPT-4o-mini. The effect is model-dependent. — [Dylan Castillo](https://dylancastillo.co/posts/say-what-you-mean-sometimes.html)
- OpenAI: on complex-schema evals, gpt-4o-2024-08-06 with Structured Outputs (constrained decoding) scored 100% schema adherence. The same model without constraints scored ~93%, and gpt-4-0613 scored <40%. Constrained decoding guarantees structure, not correct values. — [OpenAI Structured Outputs](https://openai.com/index/introducing-structured-outputs-in-the-api/)

**Platform facts (Groq)**
- Strict JSON-schema mode (`strict: true`, constrained decoding) is supported on `openai/gpt-oss-20b`, `openai/gpt-oss-120b`, `qwen/qwen3.8-27b` and `meta-models/muse-spark-open`.
  - Strict mode requires every property in `required` and `additionalProperties: false`. Optional fields are written as unions with `null`.
  - Best-effort mode "can return HTTP 400 errors or schema-invalid JSON".
  - "Streaming and tool use are not currently supported with Structured Outputs."

  — [Groq Structured Outputs](https://console.groq.com/docs/structured-outputs)
- `qwen/qwen3.8-27b` reasoning settings:
  - `reasoning_effort`: `none`/`default`/`low`/`medium`/`high`. `none` = "The model will not use any reasoning tokens".
  - With JSON mode or tool calls, `reasoning_format` must be `parsed` or `hidden`; `raw` returns 400.
  - `max_completion_tokens` defaults to 1024.

  — [Groq reasoning docs](https://console.groq.com/docs/reasoning)

**Opinion / guidance on schema design**
- Put reasoning before the answer: OpenAI's example uses `reasoning_steps` before `answer` ("It can be useful to give the model a separate field for chain of thought"). [OpenAI](https://openai.com/index/introducing-structured-outputs-in-the-api/). The .txt example likewise puts `reasoning` before `answer`. [dottxt](https://blog.dottxt.ai/say-what-you-mean.html)
- Match the prompt to the schema, show one example in the exact target structure, and state the format explicitly. — [dottxt](https://blog.dottxt.ai/say-what-you-mean.html)

### Inferences
- For Enterlogue, the fields to get right are mostly copy/normalize tasks: customer mention, product mention, quantity, price, paid. That is the regime where JSON constraints helped or were neutral in Tam et al.
- A short verbatim `evidence`/`quote` field per slot, placed before the normalized value, is a cheap form of "reason first". It also lets code check that the quoted span exists in the input, which catches hallucinated slots. This is an inference; I found no paper measuring quote fields for slot filling.
- Thinking at `reasoning_effort: default` or higher spends output tokens against the 1,000 output TPM. A few-token evidence field is cheaper than hidden reasoning. Use `none` plus evidence fields, and measure against `low` on a test set.
- Because Groq does not allow structured outputs together with tool use, a design that wants strict schemas cannot also be a function-calling agent in the same call. This pushes toward a code-orchestrated pipeline.

### Gaps
- No measured study of field order or evidence fields specifically for slot filling or form filling was found; the evidence is from reasoning and classification tasks.
- No Qwen3-specific measurement of constrained vs unconstrained accuracy was found.

## 3. Text-to-SQL vs fixed parameterized tools for retrieval

### Takeaway
For the lookups Enterlogue needs (find customer by name, find product by name, read price), fixed parameterized queries beat text-to-SQL on all three counts: safety, accuracy and tokens. Text-to-SQL accuracy for 7–32B open models on BIRD is about 42–56% zero-shot. Security guidance (OWASP, Willison, CaMeL) recommends narrow tools, least privilege, and keeping the LLM away from control flow.

### Cited Findings
**Measured**
- BIRD dev, zero-shot execution accuracy:
  - Qwen2.5-Coder-7B 42.63% and Qwen2.5-Coder-32B 54.89%; self-consistency plus self-correction brings the 32B model to 56.13% (2026 cross-family study). — [arXiv 2606.29733](https://arxiv.org/pdf/2606.29733)
  - Greedy decoding: 7B 44.1, 32B 55.0. — [Query and Conquer, arXiv 2503.24364](https://arxiv.org/pdf/2503.24364)
  - Zero-shot CoT: Qwen2.5-Coder 7B Instruct 41.8, 32B Instruct 49.4. — [BAPPA, arXiv 2511.04153](https://arxiv.org/html/2511.04153v1)
- Fine-tuned and specialised systems do better: DB-Explore's Qwen2.5-Coder-7B fine-tune reaches 65.2 (67.0 with SC@8), and Arctic-Text2SQL-R1 32B 71.83% (from search snippets). — [DB-Explore](https://arxiv.org/pdf/2503.04959); [search summary of BIRD leaderboard]
- CaMeL (Google DeepMind, 2025) extracts control and data flow from the trusted user query so that "untrusted data retrieved by the LLM can never impact the program flow". It solves 77% of AgentDojo tasks with provable security vs 84% undefended. — [arXiv 2503.18813](https://arxiv.org/abs/2503.18813)

**Opinion / guidance**
- OWASP LLM06:2025 Excessive Agency recommends four mitigations. — [OWASP](https://genai.owasp.org/llmrisk/llm062025-excessive-agency/)
  - Avoid open-ended extensions such as "run a shell command, fetch a URL"; use narrow tools instead.
  - Limit permissions to "the minimum necessary". Its example is read-only access to one table with no insert/update/delete, enforced by the DB identity.
  - Execute "in the context of that specific user".
  - Keep "human-in-the-loop control" for high-impact actions.
- Willison's dual LLM pattern:
  - A privileged LLM with tools only sees trusted input.
  - A quarantined LLM processes untrusted content, and its "unfiltered content output … is never forwarded on to the Privileged LLM".
  - The controller passes only variable names ($VAR1).
  - Admitted limits: "this isn't a 100% reliable solution", implementation complexity, worse UX. Willison later noted that CaMeL identified flaws in it and proposed an evolved design.

  — [Simon Willison, 2023](https://simonwillison.net/2023/Apr/25/dual-llm-pattern/)

### Inferences
- BIRD is far harder than "find the product named dudh" (multi-table joins, evidence knowledge). So the 42–56% figures are a pessimistic upper bound on error for Enterlogue. But the core retrieval problem here is *fuzzy matching of Roman Urdu spellings* (dudh/doodh/dood). Generated SQL with `=` or `ILIKE` does not solve that; trigram or embedding similarity in fixed queries does.
- Text-to-SQL also costs more tokens: the schema DDL goes in the prompt, plus a second call to bind results. It also opens an injection surface even under a read-only role, through cross-tenant reads unless Postgres row-level security is on, and through expensive queries.
- The owner's "translate then text-to-SQL" vision can be met safely with constrained tool arguments instead. The LLM outputs `{customer_mention, product_mention}`, and code runs fixed `search_customers(shop_id, text)` / `search_products(shop_id, text)` with `shop_id` bound by the server, never by the model. This is the poka-yoke and least-privilege pattern.
- A separate translation step (Roman Urdu→English) adds a call and can lose names ("Aslam") or local product words. Qwen3-class models can be asked to extract directly from the code-mixed sentence. This is an inference; no measured comparison was found.

### Gaps
- No Spider/BIRD-style result for *single-table lookup* queries with small models was found.
- No measured text-to-SQL accuracy on Roman Urdu questions was found.
- No source measured prompt-injection rates for text-to-SQL agents with read-only roles.

## 4. Tool-calling ability of mid-size open models and Groq tool support

### Takeaway
Qwen3 mid-size models score around 65–72 on BFCL v3 but only ~28–60 on τ-bench-style multi-turn agent tasks, depending on source. Single-shot function calling is fairly reliable; multi-turn agent policy-following is not. Groq supports local tool use (and parallel tool calls) on `qwen/qwen3.8-27b`.

### Cited Findings
**Measured**
- BFCL v3:
  - Qwen3-235B-A22B 70.8. — [Qwen3 technical report](https://arxiv.org/abs/2505.09388)
  - Qwen3-32B thinking 70.3; Qwen3-30B-A3B thinking 69.1; 30B-A3B-2507 thinking 72.4. — [Qwen3-VL report](https://arxiv.org/pdf/2511.21631)
  - Independent run: Qwen3-32B thinking 70.4. — [Klear-AgentForge](https://arxiv.org/pdf/2511.05951)
- BFCL v4 (third-party aggregator, snapshot date unclear): Qwen3 235B 52.15%, Qwen3 32B 48.71%, Qwen3 8B 42.44%. V4 adds harder agentic categories. — [benchmarklist.com](https://benchmarklist.com/benchmarks/bfcl_v4/); official board: [gorilla.cs.berkeley.edu](https://gorilla.cs.berkeley.edu/leaderboard.html)
- τ-bench / τ²-bench:
  - Qwen3-32B thinking: TAU2-Retail 59.6, TAU2-Airline 38.0 (Qwen-reported). Independent figures: Retail 48.7, Airline 28.0.
  - Qwen3-30B-A3B-2507 thinking: 67.8 retail, 48.0 airline in the independent run.

  — [Qwen3-VL report](https://arxiv.org/pdf/2511.21631); [Klear-AgentForge](https://arxiv.org/pdf/2511.05951)
- ReacTOD: gpt-oss-20B reached 52.71% zero-shot JGA on MultiWOZ 2.1 (agentic DST). — [arXiv 2605.19077](https://arxiv.org/html/2605.19077v1)

**Platform facts (Groq)**
- Tool support table:
  - All eight listed models support local and remote (MCP) tool use.
  - Parallel tool use is supported on `qwen/qwen3.8-27b` and Llama 3.x, not on the gpt-oss models.
  - Built-in tools (browser search, code execution) run only on gpt-oss-20b/120b.
  - The docs "recommend the latest models for improved tool use capabilities".

  — [Groq tool use](https://console.groq.com/docs/tool-use)

### Inferences
- I found no BFCL/τ-bench numbers for the specific `qwen3.8-27b` checkpoint. Qwen3-32B is the nearest published proxy.
- The BFCL vs τ-bench gap matches Enterlogue's choice. Asking the model for *one* well-specified call (structured extraction) uses the strong capability. A multi-turn loop leans on the weaker one.

### Gaps
- No gpt-oss BFCL v4 row was found in the sources retrieved.
- No official per-model BFCL numbers were extracted from the Berkeley page; the scraped text had no scores.

## 5. Techniques to cut tokens

### Takeaway
Groq prompt caching exists (50% discount, and cached tokens do not count toward rate limits), but only for gpt-oss-20b/120b/safeguard-20b, **not** `qwen/qwen3.8-27b`. On Qwen, token savings must come from prompt design: a shortlist instead of the full catalogue, kind-specific minimal schemas, short IDs, `reasoning_effort: none`, and few or no examples.

### Cited Findings
- Groq prompt caching:
  - Supported models are `openai/gpt-oss-20b`, `openai/gpt-oss-120b` and `openai/gpt-oss-safeguard-20b`.
  - Cached input tokens get a 50% discount at no extra fee, and the discount does not stack with batch.
  - The minimum cacheable prefix is 128–1024 tokens depending on the model.
  - The cache expires after ~2 hours unused.
  - "Cached tokens don't count toward rate limits", though they are subtracted after processing.
  - Best practice: put static content first (system prompt, tool definitions, few-shot examples, schemas) and dynamic content last. Monitor `usage.prompt_tokens_details.cached_tokens`.

  — [Groq prompt caching docs](https://console.groq.com/docs/prompt-caching); [Groq blog](https://groq.com/blog/gpt-oss-improvements-prompt-caching-and-lower-pricing)
- DST-as-SRP: one prompt for all slots used up to 90% fewer requests than per-slot prompting at higher JGA. — [arXiv 2409.15861](https://arxiv.org/pdf/2409.15861)
- Qwen 3.8 27B on Groq can disable reasoning (`reasoning_effort: none`). — [Groq reasoning](https://console.groq.com/docs/reasoning)
- Anthropic: optimize the agent-computer interface; poka-yoke arguments. — [Anthropic](https://www.anthropic.com/engineering/building-effective-agents)
- The .txt rebuttal recommends one example in the target structure, which shows a single example helps format alignment. — [dottxt](https://blog.dottxt.ai/say-what-you-mean.html)

### Inferences
- Shortlists instead of the full catalogue matter most:
  - The cost of sending N products and M customers grows with the shop's size. Code-side trigram retrieval of the top ~5 candidates per mention keeps the bind call near-constant.
  - This needs the extract→retrieve→bind split, but each call is small.
  - A design where the first call extracts mentions only, with no catalogue, would likely cost well under today's ~830 tokens. The bind call is only needed when retrieval returns more than one plausible candidate.
  - These are estimates; measure them on Enterlogue's test set.
- Kind-specific schemas: a sale-only schema avoids sending fields for purchases, expenses and so on. Send the schema per entry kind once the kind is known, or classify the kind with a tiny enum field in the same call.
- Short IDs in shortlists, such as `c1..c5` mapped by code to real UUIDs, cut tokens and stop the model copying long IDs. The server maps them back and validates. This is the poka-yoke pattern; it is not a measured result.
- Switching to `openai/gpt-oss-20b` would gain caching, so the static prefix stops counting against the 7,000 TPM / 200,000 TPD limits. It would also keep strict structured outputs. But it changes the model, and Enterlogue would need to re-run its own accuracy evaluation; gpt-oss also lacks parallel tool calls on Groq.
- Few-shot vs zero-shot: on Qwen, with no caching, every example is paid on every call. One compact example in exact schema form is the evidence-backed minimum. Beyond that, add examples only where errors show up on a test set.

### Gaps
- No measured study of short IDs vs UUIDs or shortlist size vs accuracy for LLM entity binding was found.
- Groq does not state the cache minimum prefix per model, or when (if ever) Qwen will get caching.
- No measured few-shot vs zero-shot token/accuracy trade-off for Qwen3 slot filling was found.
